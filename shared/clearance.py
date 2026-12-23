"""Static point-route validation with an operator-selected total buffer."""
import math
from .geometry import finite, to_local
from .object_map import validate_map
from .course import gap, validate_course, violates_gap
from .avoidance import tower_policy, zones


def validate_route(object_map, draft, *, transit_finish=False):
    if draft.get('planning_mode') == 'run':
        from .run_builder import validate_run
        return validate_run(object_map, draft)
    if draft.get('planning_mode') == 'competition':
        from .competition import validate_run
        return validate_run(object_map, draft)
    # Only composite block callers authorize a transit endpoint. An ordinary
    # draft cannot disable its stopped finish by adding a JSON field.
    draft = {**draft, 'transit_finish': transit_finish}
    validate_map(object_map)
    errors = []
    def reject(reason, location=None):
        errors.append({'reason': reason, 'location': location})
    if object_map.get('schema_version') not in (1,2,3):
        reject('unsupported object map version')
    if object_map['schema_version'] != 3 and (not isinstance(object_map.get('alignment'), dict) or object_map['alignment'].get('outcome') != 'passed'):
        reject('scene geographic alignment is unverified')
    if object_map['schema_version']==3 and not draft.get('sizes_confirmed'):
        reject('review the GPS object map and total centre-based buffers before planning')
    reference = object_map['geographic_reference']
    points = [to_local(point, reference) for point in draft['waypoints']]
    if not 1 <= len(points) <= 500:
        reject('route requires 1..500 waypoints')
    speed, clearance = finite(draft['speed_m_s']), finite(draft['clearance_m'])
    if speed <= 0:
        reject('target speed must be positive')
    if clearance < 0:
        reject('total clearance buffer must be nonnegative')
    radius = clearance
    policy = tower_policy(draft)
    start = to_local(draft['start'], reference)
    route = [start, *points]
    obstacles = [*object_map['buoys'], *object_map.get('obstacles', [])]
    def gap_to_object(obj, a, b):
        return gap(obj, a, b, reference)

    for index, (a, b) in enumerate(zip(route, route[1:])):
        for obj in obstacles:
            distance = gap_to_object(obj, a, b)
            hard = zones(obj, draft, policy)[0]
            if violates_gap(obj, distance, hard, tolerance=1e-7):
                location = list(to_local(obj['centre'], reference))
                if obj['type'] == 'polygon' and distance == 0:
                    reject(f'leg {index} intersects or touches polygon {obj["id"]}', location)
                else:
                    reject(f'leg {index} violates clearance buffer at {obj["id"]} by {hard-distance:.3f} m', location)
    finish = to_local(draft['finish'], reference)
    if not points or math.dist(points[-1], finish) > 0.001:
        reject('final waypoint must equal the selected finish centre', list(finish))
    finish_radius = finite(draft['finish_radius_m'])
    if not 0 < finish_radius <= 1:
        reject('finish radius must be in (0, 1] m')
    for obj in obstacles:
        if violates_gap(obj, gap_to_object(obj, finish, finish),
                        zones(obj, draft, policy)[0] + (0 if transit_finish else finish_radius)):
            reject('finish area violates clearance at ' + obj['id'], list(to_local(obj['centre'],reference)))
    course_errors, sections = validate_course(object_map, draft)
    errors.extend(course_errors)
    task = draft.get('task', 'custom')
    if task in ('gate_only','slalom'):
        kinds = [p.get('kind') for p in draft.get('passages', [])]
        expected = ['gate'] if task == 'gate_only' else ['gate','turn','turn','turn','turn','gate']
        if kinds != expected:
            reject('select the complete ordered '+task+' passage list')
    elif task != 'custom':
        reject('unsupported course task')
    return {'tower_shortfalls': [{'leg':i,'object_id':obj['id'],'clearance_m':gap_to_object(obj,a,b),'preferred_m':zones(obj,draft,policy)[1]} for i,(a,b) in enumerate(zip(route,route[1:])) for obj in obstacles if policy is not None and obj.get('object_type')=='detector' and gap_to_object(obj,a,b)<zones(obj,draft,policy)[1]], 'preferred_shortfalls': sections, 'map_verification': 'live / unverified' if object_map['schema_version']==3 else 'simulator alignment passed', 'valid': not errors, 'errors': errors, 'swept_radius_m': radius,
            'bound_scope': 'operator-selected total buffer; hull size and tracking error are not inferred'}
