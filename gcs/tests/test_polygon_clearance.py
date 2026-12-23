"""Native polygon contact is a hard failure for validation and search edges."""
import unittest

from shared.clearance import validate_route
from shared.course import Course
from shared.geometry import to_gps, to_local
from shared.navigation import NavigationCourse


class PolygonClearanceTests(unittest.TestCase):
    origin = {'latitude': 40.0, 'longitude': -86.0}

    def gps(self, point):
        return to_gps(*point, self.origin)

    def check_leg(self, start, end, valid, *, clearance=0, override=False):
        polygon = {'id': 'rock', 'type': 'polygon', 'height_m': 1, 'centre': self.origin,
                   'footprint': [self.gps(p) for p in [(-1, -1), (1, -1), (1, 1), (-1, 1)]]}
        world = {'schema_version': 2, 'scene_id': 's', 'run_id': 'r', 'alignment': {'outcome': 'passed'},
                 'geographic_reference': self.origin, 'buoys': [], 'obstacles': [polygon], 'stations': [],
                 'start_pose': {'position': self.gps(start), 'heading_deg': 0}}
        draft = {'speed_m_s': 1, 'clearance_m': clearance, 'start': self.gps(start),
                 'waypoints': [self.gps(end)], 'finish': self.gps(end), 'finish_radius_m': 0.1}
        if override:
            polygon['object_type'] = 'detector'
            draft['tower_avoidance'] = {'hard_m': clearance, 'soft_m': clearance,
                                        'overrides': {'rock': {'hard_m': 0, 'soft_m': 0}}}
        for course_class in (Course, NavigationCourse):
            course = course_class(world, draft)
            a, b = (to_local(self.gps(p), self.origin) for p in (start, end))
            self.assertEqual(course.edge(a, b, 0) is not None, valid)
        result = validate_route(world, draft, transit_finish=True)
        self.assertEqual(result['valid'], valid, result)
        if not valid:
            self.assertTrue(any('rock' in e['reason'] for e in result['errors']), result)

    def test_crossing_and_containment(self):
        for start, end in [((-5, 0), (5, 0)), ((0, 0), (0.5, 0)), ((-5, 0), (0, 0))]:
            with self.subTest(start=start, end=end):
                self.check_leg(start, end, False)

    def test_boundary_contact(self):
        for start, end in [((-5, 1), (5, 1)), ((-5, -3), (3, 5)), ((-5, 0), (-1, 0))]:
            with self.subTest(start=start, end=end):
                self.check_leg(start, end, False)

    def test_noncontact_obeys_buffer_and_detector_override(self):
        self.check_leg((-5, 1.1), (5, 1.1), True)
        self.check_leg((-5, 1.1), (5, 1.1), False, clearance=0.2)
        self.check_leg((-5, 1.1), (5, 1.1), True, clearance=0.2, override=True)
        self.check_leg((-5, 0), (5, 0), False, clearance=0.2, override=True)
        self.check_leg((-5, 1), (5, 1), False, clearance=0.2, override=True)
