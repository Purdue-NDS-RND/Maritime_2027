"""Versioned observation/assignment interchange, with no execution inputs."""
from copy import deepcopy
import json
import os
from datetime import datetime, timezone
from pathlib import Path
import uuid
from .imports import import_points, point_map
from .course_profile import identity
from .survey_review import validate_evidence
from .course_compiler import validate_hints, validate_assignments

FORMAT = 'maritime-reviewed-course'


def save_labeled_recording(state, directory=None):
    """Explicit map export only; never persist routes or execution authority."""
    if not state['map']:
        raise ValueError('Import a map first')
    directory = Path(directory or os.getenv('GCS_RECORDINGS', str(Path(__file__).resolve().parents[1]/'recordings')))
    directory.mkdir(parents=True, exist_ok=True)
    name = 'labeled-map-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+uuid.uuid4().hex[:8]+'.json'
    content = json.dumps(state['map'], indent=2, allow_nan=False)+'\n'
    with (directory/name).open('x') as handle:
        handle.write(content)
    return {'filename': name, 'objects': len(state['map']['buoys'])+len(state['map'].get('obstacles', []))}


def load_course(content, format='json'):
    raw = json.loads(content) if format == 'json' else None
    if not isinstance(raw, dict) or raw.get('format') != FORMAT:
        object_map = import_points(content, format)
        original = deepcopy(object_map)
        # A labeled-map export contains edits and its embedded source report.
        # Recover the observations when loading it outside a reviewed course.
        if 'track_report' in object_map and isinstance(raw, dict) and 'buoys' in raw:
            from .track_reports import track_report_map
            original = track_report_map(object_map['track_report'])
            original['imported_at'] = object_map['imported_at']
            if 'distance_fit' in object_map:
                original['distance_fit'] = deepcopy(object_map['distance_fit'])
        return {'map': object_map, 'original_map': original, 'hints': {}, 'assignments': {}}
    if raw.get('version') != 1 or raw.get('profile') != identity():
        raise ValueError('Unsupported course file or profile version')
    object_map = point_map(raw['cleaned_map'])
    original = point_map(raw['original_observations'])
    validate_evidence(original, original=True)
    for key in ('track_report','distance_fit','survey_digest'):
        if object_map.get(key) != original.get(key):
            raise ValueError('Conflicting original survey evidence')
    hints = validate_hints(object_map, raw.get('hints', {}))
    assignments = validate_assignments(object_map, raw.get('selected_assignments', {}), hints)
    return {'map': object_map, 'original_map': original, 'hints': hints,
            'assignments': {task: {'roles': roles, 'status': 'review_required'} for task, roles in assignments.items()}}


def save_course(state):
    if not state['map']:
        raise ValueError('Import a map first')
    return {'format': FORMAT, 'version': 1, 'profile': identity(),
            'original_observations': deepcopy(state['original_map']), 'cleaned_map': deepcopy(state['map']),
            'hints': deepcopy(state['compiler_hints']),
            'selected_assignments': {task: deepcopy(value['roles']) for task, value in state['course_assignments'].items()}}
