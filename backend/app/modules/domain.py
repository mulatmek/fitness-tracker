from decimal import Decimal

from app.core.errors import DomainError

FIELDS = {
    'WEIGHT_REPS': ('external_load_kg', 'reps'),
    'BODYWEIGHT_REPS': ('reps', ),
    'ADDED_WEIGHT_REPS': ('added_load_kg', 'reps'),
    'ASSISTED_REPS': ('assistance_kg', 'reps'),
    'TIMED': ('duration_sec', ),
    'DISTANCE_TIME': ('distance_km', 'duration_sec'),
    'MOBILITY': ('duration_sec', 'reps'),
}
ACTUAL_FIELDS = set().union(*FIELDS.values())
FINAL = ('COMPLETED', 'PARTIAL')
UNITS = {
    'external_load_kg': 'kg',
    'added_load_kg': 'kg',
    'assistance_kg': 'kg',
    'reps': 'reps',
    'duration_sec': 'sec',
    'distance_km': 'km',
    'volume_kg': 'kg·reps',
    'estimated_1rm_kg': 'kg (estimated)',
    'pace_min_km': 'min/km'
}


def validate_set(mode, values, completed=False):
    allowed = FIELDS[mode]
    for key in ACTUAL_FIELDS - set(allowed):
        if values.get(key) is not None:
            raise DomainError(f'{key} is not valid for {mode}', 422, 'invalid_tracking_field')
    if values.get('set_type') == 'DROP':
        if not values.get('group_id') or values.get('drop_stage') is None:
            raise DomainError('Drop stages require a group and stage number', 422)
    elif values.get('drop_stage') is not None:
        raise DomainError('Only drop sets have stages', 422)
    if completed:
        required = allowed if mode != 'MOBILITY' else ()
        if any(values.get(key) is None for key in required):
            raise DomainError('Complete all required actual fields', 422, 'missing_actuals')
        if mode == 'MOBILITY' and not (values.get('reps') or values.get('duration_sec')):
            raise DomainError('Mobility requires reps or duration', 422)
        if mode in ('TIMED', 'DISTANCE_TIME') and not values.get('duration_sec'):
            raise DomainError('Duration must be positive', 422)


def metrics(mode, values):
    if not values.get('completed') or values.get('set_type') == 'WARMUP':
        return {}
    result = {key: Decimal(str(values[key])) for key in FIELDS[mode] if values.get(key) is not None}
    load = result.get('external_load_kg', result.get('added_load_kg'))
    reps = result.get('reps')
    if load is not None and reps is not None:
        result['volume_kg'] = load * reps
        if 1 <= reps <= 10:
            result['estimated_1rm_kg'] = load if reps == 1 else load * (30 + reps) / 30
    if mode == 'DISTANCE_TIME' and result.get('distance_km') and result.get('duration_sec'):
        result['pace_min_km'] = result['duration_sec'] / 60 / result['distance_km']
    return result


def goal_progress(baseline, target, observed):
    if observed is None:
        return None
    return max(0, min(100, float((observed - baseline) / (target - baseline) * 100)))


def recommendation(mode, sets, increment):
    if mode not in ('WEIGHT_REPS', 'ADDED_WEIGHT_REPS'):
        return None
    working = [s for s in sets if s['set_type'] == 'NORMAL']
    if not working or any(not s.get('completed') or not s.get('planned_targets', {}).get('reps_max')
                          for s in working):
        return None
    key = 'external_load_kg' if mode == 'WEIGHT_REPS' else 'added_load_kg'
    loads = {Decimal(str(s[key])) for s in working if s.get(key) is not None}
    if len(loads) != 1:
        return None
    previous = loads.pop()
    upper = all(s['reps'] >= s['planned_targets']['reps_max'] for s in working)
    difficult = any((s.get('rpe') is not None and float(s['rpe']) >= 9) or (
        s.get('rir') is not None and s['rir'] == 0) for s in working)
    return {
        'action': 'increase' if upper and not difficult else 'maintain',
        'field': key,
        'previous_value': float(previous),
        'proposed_value': float(previous + increment if upper and not difficult else previous),
        'reason': 'All normal working sets reached the upper target.'
        if upper and not difficult else 'Keep this load and review rep targets and effort.',
        'algorithm_version': 'double-progression-v1'
    }
