import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from simulation.scripts.survey_results import motion_rows


class SurveyResultsTests(unittest.TestCase):
    def test_refused_upload_is_distinct_from_missing_evidence(self):
        with TemporaryDirectory() as root:
            path = Path(root) / "motion" / "gate"
            path.mkdir(parents=True)
            report = path / "report.json"
            report.write_text(
                json.dumps(dict(actual_motion="inconclusive", reason="timeout"))
            )
            (row,) = motion_rows(Path(root))
            self.assertEqual(row["outcome"], "inconclusive")
            detail = dict(detail=dict(errors=[dict(reason="start moved")]))
            report.write_text(
                json.dumps(
                    dict(
                        actual_motion="inconclusive",
                        reason="upload 409: " + json.dumps(detail),
                    )
                )
            )
            (row,) = motion_rows(Path(root))
            self.assertEqual(row["outcome"], "operation_rejected")
            self.assertEqual(row["upload"], "refused")
            self.assertEqual(row["issues"], "start moved")
            self.assertEqual(row["start"], "no result")
            self.assertIsNone(row["clearance_m"])
            self.assertNotIn("contacts", row)

    def test_completed_vehicle_cannot_mask_a_reversal(self):
        with TemporaryDirectory() as root:
            path = Path(root) / "motion" / "slalom"
            path.mkdir(parents=True)
            (path / "session.json").write_text(
                json.dumps(dict(status=dict(state="complete")))
            )
            (path / "report.json").write_text(json.dumps(dict(actual_motion="failed")))
            (path / "evaluation.json").write_text(
                json.dumps(
                    dict(
                        physics_samples=12, failures=["reversed cleared passage: exit"]
                    )
                )
            )
            (row,) = motion_rows(Path(root))
            self.assertEqual(row["vehicle"], "complete")
            self.assertEqual(row["outcome"], "failed")
            self.assertTrue(row["stern_reversal"])
