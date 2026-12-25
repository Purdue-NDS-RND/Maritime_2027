"""Convert drone report snapshots into unverified, operator-reviewed GPS maps."""
from datetime import datetime, timezone
from functools import lru_cache
import json
from pathlib import Path
import re

from jsonschema import Draft202012Validator
from shared.object_map import validate_map
from shared.run_builder import digest
from .survey_review import check_track


@lru_cache(maxsize=1)
def report_validator():
    app_dir = Path(__file__).resolve().parent
    schema = app_dir / 'track_report_v1.schema.json'
    if not schema.is_file():
        schema = app_dir.parents[1] / 'drone/maritime_perception/schemas' / schema.name
    return Draft202012Validator(json.loads(schema.read_text()))


def observation_time(value):
    # The producer uses fixed-width UTC nanoseconds, so text ordering is exact.
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{9}Z', value):
        raise ValueError('Drone report timestamps must be UTC with nine fractional digits')
    datetime.fromisoformat(value)
    return value


def gps(position):
    return {'latitude': position['latitude_deg'], 'longitude': position['longitude_deg']}


def track_report_map(report):
    error = next(report_validator().iter_errors(report), None)
    if error is not None:
        path = '.'.join(map(str, error.absolute_path)) or 'report'
        raise ValueError(f'Invalid drone track report at {path}: {error.message}')
    json.dumps(report, allow_nan=False)

    state_at = observation_time(report['state_at'])
    if observation_time(report['published_at']) < state_at:
        raise ValueError('Drone report publication precedes its state')
    if not report['tracks']:
        raise ValueError('Drone track report needs at least one track')

    synthetic = report['synthetic']
    if not synthetic and report['source_mode'] in ('synthetic', 'gazebo'):
        raise ValueError('Drone track report has contradictory synthetic provenance')

    if synthetic and report['source_mode']=='hardware':
        raise ValueError('Synthetic hardware provenance')
    points = []
    observed = []
    for track in report['tracks']:
        if (track['quality']['status'] == 'synthetic_only') != synthetic:
            raise ValueError('Drone track report has contradictory track provenance')
        first = observation_time(track['first_observed_at'])
        last = observation_time(track['last_observed_at'])
        if not first <= last <= state_at or track['state_at'] != state_at:
            raise ValueError(f'Inconsistent observation times for {track["id"]}')
        check_track(track,report["frame"]["origin"],state_at)
        observed.append(last)
        points.append({'id': track['id'], 'type': 'point', 'centre': gps(track['position_wgs84']),
                       'object_type': 'unknown', 'category': 'unknown'})

    return validate_map({
        'schema_version': 3, 'source': 'live', 'name': 'Synthetic drone survey' if synthetic else 'Drone survey',
        'survey_time_source': 'source', 'captured_at': max(observed),
        'imported_at': datetime.now(timezone.utc).isoformat(),
        'geographic_reference': gps(report['frame']['origin']),
        'buoys': points, 'obstacles': [], 'stations': [], 'track_report': report, 'survey_digest': digest(report),
    })
