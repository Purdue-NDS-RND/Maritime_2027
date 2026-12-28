"""Import boundary checks using synthetic data from the drone analytic encoder."""
from copy import deepcopy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from gcs.app import main


FIXTURE = Path(__file__).parent / 'fixtures/drone-track-report-v1-synthetic.json'


class TrackReportImportTests(unittest.TestCase):
    def setUp(self):
        self.report = json.loads(FIXTURE.read_text())
        self.client = TestClient(main.app)
        self.addCleanup(self.client.close)
        session = self.client.post('/api/session').json()
        self.client.headers['X-Planner-Session'] = session['session_id']
        self.workspace = main.sessions[session['session_id']]
        self.addCleanup(main.sessions.pop, session['session_id'], None)

    def submit(self, report):
        return self.client.post('/api/import', json={'format': 'json', 'content': json.dumps(report),
                                                     'revision': self.workspace.read()['revision']})

    def test_synthetic_report_round_trip_preserves_evidence_and_separates_execution(self):
        response = self.submit(self.report)
        self.assertEqual(response.status_code, 200, response.text)
        workspace = response.json()
        object_map = workspace['map']
        self.assertEqual(object_map['schema_version'], 3)
        self.assertEqual(object_map['track_report'], self.report)
        self.assertEqual(workspace['original_map']['track_report'], self.report)
        self.assertEqual(object_map['captured_at'], '2026-11-04T15:00:01.250000000Z')
        self.assertNotEqual(object_map['captured_at'], self.report['published_at'])
        self.assertNotEqual(object_map['captured_at'], object_map['imported_at'])
        self.assertEqual(object_map['geographic_reference'], {'latitude': 40.0, 'longitude': -86.0})
        self.assertEqual([p['id'] for p in object_map['buoys']], ['object_0001', 'object_0002', 'object_0003'])
        for point, track in zip(object_map['buoys'], self.report['tracks']):
            coords = track['position_wgs84']
            self.assertEqual(point, {'id': track['id'], 'type': 'point', 'object_type': 'unknown',
                                     'category': 'unknown', 'centre': {'latitude': coords['latitude_deg'],
                                                                      'longitude': coords['longitude_deg']}})
        self.assertFalse(workspace['run_draft']['waypoints'])

        edited = deepcopy(object_map)
        edited.pop('track_report')
        edited['buoys'][0]['category'] = 'red'
        reply = self.client.put('/api/workspace', json={'revision': workspace['revision'], 'map': edited})
        self.assertEqual(reply.status_code, 200, reply.text)
        self.assertEqual(reply.json()['map']['track_report'], self.report)
        self.assertEqual(reply.json()['original_map']['buoys'][0]['category'], 'unknown')

        saved = self.client.get('/api/course/file').json()
        restored = self.submit(saved)
        self.assertEqual(restored.status_code, 200, restored.text)
        self.assertEqual(restored.json()['map']['track_report'], self.report)
        with patch.object(self.workspace, 'approved', return_value={'inputs': {'map': object_map}}):
            with patch.object(main, 'boat') as boat:
                for action in ('upload', 'start'):
                    response = self.client.post('/api/' + action)
                    self.assertEqual(response.status_code, 409, response.text)
                    self.assertIn('offline planning only', response.text)
                boat.assert_not_called()

    def test_last_observation_uses_tracks_even_when_report_state_is_later(self):
        report = self.report
        report['state_at'] = '2026-11-04T15:00:01.350000000Z'
        report['source_mode'] = 'recorded'  # Mock recording of synthetic samples.
        for track in report['tracks']:
            track.update(state_at=report['state_at'], age_s=0.1, estimate_status='predicted')
        report['tracks'][0]['association_status'] = 'ambiguous'
        response = self.submit(report)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()['map']['captured_at'], '2026-11-04T15:00:01.250000000Z')
        self.assertEqual(response.json()['map']['track_report'], report)

    def test_bad_reports_are_rejected_without_replacing_current_map(self):
        baseline = self.submit(self.report).json()
        for change in ('duplicate', 'invalid_coordinate', 'time_order', 'nonfinite', 'uncertainty', 'mixed', 'empty', 'version'):
            with self.subTest(change=change):
                report = deepcopy(self.report)
                track = report['tracks'][0]
                if change == 'duplicate':
                    report['tracks'].append(track)
                elif change == 'invalid_coordinate':
                    track['position_wgs84']['latitude_deg'] = 91
                elif change == 'time_order':
                    track['last_observed_at'] = report['published_at']
                elif change == 'nonfinite':
                    track['uncertainty']['covariance_en_m2'][0][0] = float('nan')
                elif change == 'uncertainty':
                    track.pop('uncertainty')
                elif change == 'mixed':
                    report.update(source_mode='recorded', synthetic=False)
                elif change == 'empty':
                    report['tracks'] = []
                else:
                    report['schema_version'] = 2
                response = self.submit(report)
                self.assertEqual(response.status_code, 422, response.text)
                self.assertEqual(self.workspace.read(), baseline)

    def test_geodesy_age_uncertainty_and_provenance_are_checked(self):
        for mutate in (
            lambda t: t["position_enu_m"].__setitem__(0,t["position_enu_m"][0]+100),
            lambda t: t.update(age_s=20),
            lambda t: t["uncertainty"]["ellipse_en"].update(semi_major_m=.001),
            lambda t: t["uncertainty"]["covariance_en_m2"][0].__setitem__(0,0),
            lambda t: t["uncertainty"].update(shared_factors={"bad":[[1],[2,3]]}),
        ):
            report=deepcopy(self.report)
            mutate(report["tracks"][0])
            self.assertEqual(self.submit(report).status_code,422)
        self.submit(self.report)
        saved=self.client.get("/api/course/file").json()
        saved["cleaned_map"].pop("track_report")
        self.assertEqual(self.submit(saved).status_code,422)
        self.assertEqual(self.submit(saved["cleaned_map"]).status_code,422)
        self.assertEqual(self.client.put("/api/workspace",json=dict(new_import=True,revision=1,map=saved["cleaned_map"])).status_code,422)

    def test_nonsynthetic_is_still_unqualified_at_all_three_boundaries(self):
        report=deepcopy(self.report)
        report.update(synthetic=False,source_mode="recorded")
        for t in report["tracks"]:
            t["quality"]["status"]="unvalidated"
        state=self.submit(report).json()
        ref=state["map"]["geographic_reference"]
        draft=dict(start=ref,waypoints=[ref],speed_m_s=1)
        with patch.object(self.workspace,"validate",return_value={"valid":True}):
            self.workspace.state["run_draft"]=draft
            with self.assertRaisesRegex(ValueError,"offline planning"):
                self.workspace.approve()
        with patch.object(self.workspace,'approved',return_value={"inputs":{"map":state["map"],"draft":draft}}):
            with patch.object(main,"boat") as boat:
                for action in ("upload","start"):
                    self.assertEqual(self.client.post("/api/"+action).status_code,409)
                boat.assert_not_called()

    def test_delay_between_upload_and_start(self):
        from datetime import datetime,timedelta
        from gcs.app.survey_review import passage_issues
        from shared.geometry import to_gps
        m=self.submit(self.report).json()["map"]
        ref=m["geographic_reference"]
        run=dict(start=ref,waypoints=[to_gps(5,0,ref)],speed_m_s=1)
        uploaded=datetime.fromisoformat(m["captured_at"])
        with patch.dict("os.environ",{"GCS_SURVEY_MAX_AGE_S":"10"}):
            self.assertFalse(any("passage age" in x for x in passage_issues(m,run,uploaded)))
            self.assertTrue(any("passage age" in x for x in passage_issues(m,run,uploaded+timedelta(seconds=6))))

    def test_fit_round_trip(self):
        points=[dict(id=t["id"],raw_enu_m=t["position_enu_m"],raw_wgs84=t["position_wgs84"],
                     adjusted_enu_m=t["position_enu_m"],adjusted_wgs84=t["position_wgs84"],displacement_en_m=[0,0])
                for t in self.report["tracks"]]
        fit=dict(schema="maritime.distance_fit",report=self.report,applied=False,conflicts=["unknown match"],
                 matches=[],points=points,specification=dict(source="test",distances=[],survey_id=self.report["survey_id"],revision=self.report["revision"]))
        state=self.submit(fit).json()
        edited=deepcopy(state["map"])
        edited.pop("distance_fit")
        edited["buoys"][0]["centre"]["latitude"]+=.000001
        saved=self.client.put("/api/workspace",json=dict(revision=state["revision"],map=edited))
        self.assertEqual(saved.json()["map"]["distance_fit"],fit)
        course=self.client.get("/api/course/file").json()
        self.assertEqual(self.submit(course).json()["original_map"]["distance_fit"],fit)
        labeled=self.submit(course["cleaned_map"]).json()
        self.assertEqual(labeled["original_map"]["buoys"],state["original_map"]["buoys"])
        self.assertEqual(labeled["map"]["buoys"],edited["buoys"])
        restored=self.submit(self.client.get("/api/course/file").json()).json()
        self.assertEqual(restored["map"]["distance_fit"],fit)
        self.assertEqual(restored["original_map"]["track_report"],self.report)
        fit["points"][0]["displacement_en_m"]=[0,1]
        self.assertEqual(self.submit(fit).status_code,422)
