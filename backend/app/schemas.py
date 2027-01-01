from datetime import date
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator, model_validator

Mode = Literal['WEIGHT_REPS', 'BODYWEIGHT_REPS', 'ADDED_WEIGHT_REPS', 'ASSISTED_REPS', 'TIMED',
               'DISTANCE_TIME', 'MOBILITY']
Positive = Annotated[Decimal, Field(ge=0, le=100000, allow_inf_nan=False, decimal_places=4)]
Load = Annotated[Decimal, Field(ge=0, le=100000, allow_inf_nan=False, decimal_places=3)]
Distance = Annotated[Decimal, Field(gt=0, le=2000, allow_inf_nan=False, decimal_places=3)]
Effort = Annotated[Decimal, Field(ge=1, le=10, allow_inf_nan=False, decimal_places=1)]
Name = Annotated[str, Field(min_length=1, max_length=120)]


class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)


class ProfileInput(Strict):
    display_name: Annotated[str, Field(min_length=1, max_length=100)] = 'Athlete'
    language: Literal['en', 'he'] = 'en'
    theme: Literal['light', 'dark'] = 'dark'
    timezone: str = 'Asia/Jerusalem'

    @field_validator('timezone')
    @classmethod
    def timezone_exists(cls, value):
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError('Unknown IANA timezone') from exc
        return value


class ExerciseInput(Strict):
    name: Name
    name_he: Annotated[str, Field(max_length=120)] = ''
    muscle: Annotated[str, Field(min_length=1, max_length=50)]
    secondary_muscles: list[Annotated[str, Field(max_length=50)]] = Field(default_factory=list,
                                                                          max_length=10)
    equipment: Annotated[str, Field(min_length=1, max_length=50)]
    tracking_mode: Mode
    instructions: Annotated[str, Field(max_length=5000)] = ''
    notes: Annotated[str, Field(max_length=2000)] = ''
    video_url: HttpUrl | None = None
    increment_kg: Annotated[Decimal, Field(gt=0, le=100, decimal_places=2)] = Decimal('2.5')

    @field_validator('video_url')
    @classmethod
    def https_only(cls, value):
        if value and value.scheme != 'https':
            raise ValueError('Use an HTTPS video URL')
        return value


class SetValues(Strict):
    external_load_kg: Load | None = None
    added_load_kg: Load | None = None
    assistance_kg: Load | None = None
    reps: Annotated[int, Field(strict=True, ge=0, le=10000)] | None = None
    duration_sec: Annotated[int, Field(strict=True, ge=0, le=86400)] | None = None
    distance_km: Distance | None = None
    rest_sec: Annotated[int, Field(ge=0, le=3600)] | None = None
    rpe: Effort | None = None
    rir: Annotated[int, Field(ge=0, le=100)] | None = None
    notes: Annotated[str, Field(max_length=2000)] = ''
    set_type: Literal['NORMAL', 'WARMUP', 'DROP', 'FAILURE'] = 'NORMAL'
    group_id: Annotated[str, Field(max_length=50)] | None = None
    drop_stage: Annotated[int, Field(ge=0, le=20)] | None = None


class PlannedSet(SetValues):
    reps_min: Annotated[int, Field(ge=1, le=10000)] | None = None
    reps_max: Annotated[int, Field(ge=1, le=10000)] | None = None

    @model_validator(mode='after')
    def rep_range(self):
        if (self.reps_min is None) != (self.reps_max is None):
            raise ValueError('Both rep range limits are required')
        if self.reps_min and self.reps_max and self.reps_min > self.reps_max:
            raise ValueError('Minimum exceeds maximum')
        return self


class TemplateExerciseInput(Strict):
    exercise_id: UUID
    rest_sec: Annotated[int, Field(ge=0, le=3600)] = 90
    group_id: Annotated[str, Field(max_length=50)] | None = None
    notes: Annotated[str, Field(max_length=2000)] = ''
    sets: list[PlannedSet] = Field(min_length=1, max_length=100)


class TemplateInput(Strict):
    name: Name
    weekdays: list[Annotated[int, Field(ge=0, le=6)]] = Field(default_factory=list, max_length=7)
    exercises: list[TemplateExerciseInput] = Field(default_factory=list, max_length=50)


class ProgramInput(Strict):
    name: Name
    mode: Literal['WEEKLY', 'ROTATION']
    weekly_target: Annotated[int, Field(ge=1, le=21)] | None = None
    templates: list[TemplateInput] = Field(min_length=1, max_length=30)


class ProgramUpdate(ProgramInput):
    expected_version: int


class StartWorkout(Strict):
    client_request_id: UUID
    mode: Literal['FREE', 'TEMPLATE'] = 'FREE'
    template_id: UUID | None = None
    name: Name = 'Free workout'

    @model_validator(mode='after')
    def template_required(self):
        if (self.mode == 'TEMPLATE') != (self.template_id is not None):
            raise ValueError('Template mode requires template_id; FREE mode excludes it')
        return self


class Versioned(Strict):
    expected_version: Annotated[int, Field(ge=1)]
    client_request_id: UUID


class SetInput(SetValues):
    expected_version: Annotated[int, Field(ge=0)] = 0
    client_request_id: UUID
    id: UUID | None = None
    completed: bool = False
    position: Annotated[int, Field(ge=0, le=999)] | None = None


class AddExercise(Versioned):
    id: UUID
    exercise_id: UUID


class EditExercise(Versioned):
    position: Annotated[int, Field(ge=0, le=999)] | None = None
    group_id: Annotated[str, Field(max_length=50)] | None = None
    notes: Annotated[str, Field(max_length=2000)] | None = None
    exercise_id: UUID | None = None


class FinishInput(Versioned):
    status: Literal['COMPLETED', 'PARTIAL']
    advance_rotation: bool = False


class WorkoutEdit(Versioned):
    name: Name
    notes: Annotated[str, Field(max_length=2000)] = ''


MEASUREMENT_FIELDS = ('weight_kg', 'body_fat_pct', 'waist_cm', 'chest_cm', 'left_arm_cm',
                      'right_arm_cm', 'left_leg_cm', 'right_leg_cm')


class MeasurementInput(Strict):
    activity_date: date
    weight_kg: Annotated[Decimal, Field(gt=0, le=700, decimal_places=3)] | None = None
    body_fat_pct: Annotated[Decimal, Field(gt=0, lt=100, decimal_places=3)] | None = None
    waist_cm: Annotated[Decimal, Field(gt=0, le=400, decimal_places=3)] | None = None
    chest_cm: Annotated[Decimal, Field(gt=0, le=400, decimal_places=3)] | None = None
    left_arm_cm: Annotated[Decimal, Field(gt=0, le=200, decimal_places=3)] | None = None
    right_arm_cm: Annotated[Decimal, Field(gt=0, le=200, decimal_places=3)] | None = None
    left_leg_cm: Annotated[Decimal, Field(gt=0, le=200, decimal_places=3)] | None = None
    right_leg_cm: Annotated[Decimal, Field(gt=0, le=200, decimal_places=3)] | None = None
    notes: Annotated[str, Field(max_length=2000)] = ''

    @model_validator(mode='after')
    def has_value(self):
        if not any(getattr(self, key) is not None for key in MEASUREMENT_FIELDS):
            raise ValueError('At least one measurement is required')
        return self


class MeasurementUpdate(MeasurementInput):
    expected_version: int


class GoalInput(Strict):
    name: Name
    exercise_id: UUID | None = None
    metric: Literal['external_load_kg', 'added_load_kg', 'assistance_kg', 'reps', 'duration_sec',
                    'distance_km', 'pace_min_km', 'workouts_per_week', 'weight_kg', 'body_fat_pct',
                    'waist_cm', 'chest_cm', 'left_arm_cm', 'right_arm_cm', 'left_leg_cm',
                    'right_leg_cm']
    direction: Literal['increase', 'decrease']
    baseline_value: Positive
    target_value: Positive
    unit: Literal['kg', 'reps', 'sec', 'km', 'min/km', 'workouts/week', '%', 'cm']
    start_date: date
    target_date: date | None = None

    @model_validator(mode='after')
    def target_direction(self):
        if self.baseline_value == self.target_value:
            raise ValueError('Target must differ from baseline')
        if (self.target_value > self.baseline_value) != (self.direction == 'increase'):
            raise ValueError('Target must follow the selected direction')
        if self.target_date and self.target_date < self.start_date:
            raise ValueError('Deadline precedes start date')
        body = self.metric in MEASUREMENT_FIELDS
        if not body and self.metric != 'workouts_per_week' and self.exercise_id is None:
            raise ValueError('Select an exercise for this metric')
        if (body or self.metric == 'workouts_per_week') and self.exercise_id:
            raise ValueError('This metric does not use an exercise')
        units = {
            'reps': 'reps',
            'duration_sec': 'sec',
            'distance_km': 'km',
            'pace_min_km': 'min/km',
            'workouts_per_week': 'workouts/week',
            'body_fat_pct': '%'
        }
        expected = units.get(self.metric, 'cm' if self.metric.endswith('_cm') else 'kg')
        if self.unit != expected:
            raise ValueError(f'Expected unit: {expected}')
        return self


class GoalUpdate(GoalInput):
    expected_version: int
