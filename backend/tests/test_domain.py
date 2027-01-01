from decimal import Decimal
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.core.errors import DomainError
from app.modules.domain import FIELDS, goal_progress, metrics, recommendation, validate_set
from app.modules.exports import safe_cell
from app.schemas import GoalInput, MeasurementInput, ProfileInput, SetInput
from migrations.schema_filter import include_schema


@pytest.mark.parametrize('mode,values', [
    ('WEIGHT_REPS', {
        'external_load_kg': 0,
        'reps': 8
    }),
    ('BODYWEIGHT_REPS', {
        'reps': 5
    }),
    ('ADDED_WEIGHT_REPS', {
        'added_load_kg': 5,
        'reps': 6
    }),
    ('ASSISTED_REPS', {
        'assistance_kg': 15,
        'reps': 8
    }),
    ('TIMED', {
        'duration_sec': 30
    }),
    ('DISTANCE_TIME', {
        'distance_km': 5,
        'duration_sec': 1500
    }),
    ('MOBILITY', {
        'reps': 10
    }),
])
def test_tracking_modes_validate_and_keep_units_separate(mode, values):
    validate_set(mode, values, True)
    result = metrics(mode, {**values, 'completed': True, 'set_type': 'NORMAL'})
    if mode not in ('WEIGHT_REPS', 'ADDED_WEIGHT_REPS'):
        assert 'volume_kg' not in result and 'estimated_1rm_kg' not in result
    if mode == 'DISTANCE_TIME':
        assert result['pace_min_km'] == 5


@pytest.mark.parametrize('mode', list(FIELDS))
def test_incomplete_actuals_are_not_completed(mode):
    with pytest.raises(DomainError):
        validate_set(mode, {}, True)
    assert metrics(mode, {'completed': False, 'set_type': 'NORMAL'}) == {}


def test_invalid_mixed_fields_and_drop_stage_rejected():
    with pytest.raises(DomainError):
        validate_set('TIMED', {'duration_sec': 30, 'reps': 1}, True)
    with pytest.raises(DomainError):
        validate_set('WEIGHT_REPS', {'set_type': 'DROP', 'reps': 8, 'external_load_kg': 10}, True)


def test_estimated_max_eligibility_and_warmup_exclusion():
    values = {'completed': True, 'set_type': 'NORMAL', 'external_load_kg': 60, 'reps': 10}
    assert metrics('WEIGHT_REPS', values)['estimated_1rm_kg'] == 80
    assert metrics('WEIGHT_REPS', {**values, 'reps': 11}).get('estimated_1rm_kg') is None
    assert metrics('WEIGHT_REPS', {**values, 'set_type': 'WARMUP'}) == {}
    assert metrics('WEIGHT_REPS', {**values, 'reps': 1})['estimated_1rm_kg'] == 60


def test_progression_requires_all_working_sets_and_respects_effort():
    item = {
        'completed': True,
        'set_type': 'NORMAL',
        'external_load_kg': 60,
        'reps': 10,
        'planned_targets': {
            'reps_min': 8,
            'reps_max': 10
        }
    }
    assert recommendation('WEIGHT_REPS', [item, item], Decimal('2.5'))['proposed_value'] == 62.5
    assert recommendation('WEIGHT_REPS', [item, {
        **item, 'reps': 9
    }], Decimal('2.5'))['action'] == 'maintain'
    assert recommendation('WEIGHT_REPS', [{
        **item, 'rpe': 9
    }], Decimal('2.5'))['action'] == 'maintain'
    assert recommendation('WEIGHT_REPS', [{**item, 'completed': False}], Decimal('2.5')) is None
    assert recommendation('TIMED', [item], Decimal('2.5')) is None


def test_goal_direction_and_missing_observations():
    assert goal_progress(Decimal(90), Decimal(80), Decimal(85)) == 50
    assert goal_progress(Decimal(90), Decimal(80), Decimal(75)) == 100
    assert goal_progress(Decimal(90), Decimal(80), None) is None
    with pytest.raises(ValidationError):
        GoalInput(name='weight',
                  metric='weight_kg',
                  direction='increase',
                  baseline_value=90,
                  target_value=80,
                  unit='kg',
                  start_date='2026-12-23')


@pytest.mark.parametrize('values', [{
    'reps': -1
}, {
    'reps': 1.5
}, {
    'external_load_kg': 'NaN'
}, {
    'rpe': 11
}, {
    'owner_id': str(uuid4())
}])
def test_strict_payload_bounds(values):
    with pytest.raises(ValidationError):
        SetInput(client_request_id=uuid4(), **values)


def test_profile_timezone_and_measurement_require_valid_values():
    with pytest.raises(ValidationError):
        ProfileInput(timezone='not/a/zone')
    with pytest.raises(ValidationError):
        MeasurementInput(activity_date='2026-12-23')


@pytest.mark.parametrize('value', ['=SUM(A1)', ' +cmd', '-formula', '@test', '\t=1'])
def test_csv_formula_injection(value):
    assert safe_cell(value).startswith("'")
    assert safe_cell(20) == 20


def test_schema_filter_handles_role_named_like_schema_without_reading_poker():
    assert include_schema(None, 'schema', 'fitness')
    assert include_schema('fitness', 'schema', 'public')
    assert not include_schema(None, 'schema', 'public')
    assert not include_schema('poker_night', 'schema', 'fitness')
    assert not include_schema('public', 'schema', 'fitness')


def test_decimal_values_match_database_precision():
    with pytest.raises(ValidationError):
        SetInput(client_request_id=uuid4(), external_load_kg='12.3456')
    with pytest.raises(ValidationError):
        SetInput(client_request_id=uuid4(), distance_km='0.0001')
    with pytest.raises(ValidationError):
        SetInput(client_request_id=uuid4(), rpe='8.25')
    with pytest.raises(ValidationError):
        MeasurementInput(activity_date='2026-12-23', weight_kg='80.1234')
    valid = SetInput(client_request_id=uuid4(), external_load_kg='12.345', rpe='8.5')
    assert valid.external_load_kg == Decimal('12.345')
    assert valid.rpe == Decimal('8.5')
