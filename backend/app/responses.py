"""Validated output contracts; actual NUMERIC measurements serialize as JSON numbers."""
from datetime import date, datetime
from typing import Generic, Literal, TypeVar
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas import Mode


class ReadModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


T = TypeVar('T')


class Page(ReadModel, Generic[T]):  # noqa: UP046 - YAPF 0.43 requires legacy generic syntax
    items: list[T]
    next_offset: int | None


class Profile(ReadModel):
    id: UUID
    display_name: str
    language: Literal['en', 'he']
    theme: Literal['dark', 'light']
    timezone: str
    onboarding_completed: bool


class Exercise(ReadModel):
    id: UUID
    owner_id: UUID | None
    name: str
    name_he: str
    muscle: str
    secondary_muscles: list[str]
    equipment: str
    tracking_mode: Mode
    instructions: str
    notes: str
    video_url: str | None
    increment_kg: float
    archived: bool


class Set(ReadModel):
    id: UUID
    session_exercise_id: UUID
    position: int
    set_type: str
    completed: bool
    completed_at: datetime | None
    external_load_kg: float | None
    added_load_kg: float | None
    assistance_kg: float | None
    reps: int | None
    duration_sec: int | None
    distance_km: float | None
    rest_sec: int | None
    rpe: float | None
    rir: int | None
    group_id: str | None
    drop_stage: int | None
    notes: str
    planned_targets: dict
    previous: dict
    version: int


class SessionExercise(ReadModel):
    id: UUID
    session_id: UUID
    exercise_id: UUID
    name: str
    name_he: str
    muscle: str
    tracking_mode: Mode
    position: int
    group_id: str | None
    notes: str
    sets: list[Set]


class Workout(ReadModel):
    id: UUID
    owner_id: UUID
    client_request_id: UUID
    source_program_id: UUID | None
    source_template_id: UUID | None
    name: str
    state: Literal['ACTIVE', 'PAUSED', 'COMPLETED', 'PARTIAL']
    started_at: datetime
    finished_at: datetime | None
    active_since: datetime | None
    active_duration_sec: int
    activity_date: date
    timezone_snapshot: str
    notes: str
    version: int
    server_time: datetime
    exercises: list[SessionExercise]


class TemplateExercise(ReadModel):
    id: UUID
    template_id: UUID
    exercise_id: UUID
    position: int
    rest_sec: int
    group_id: str | None
    notes: str
    sets: list[dict]


class Template(ReadModel):
    id: UUID
    program_id: UUID
    name: str
    position: int
    effective_from: date
    weekdays: list[int]
    exercises: list[TemplateExercise]


class Program(ReadModel):
    id: UUID
    owner_id: UUID
    name: str
    mode: Literal['WEEKLY', 'ROTATION']
    active: bool
    archived: bool
    rotation_cursor: int
    weekly_target: int | None
    version: int
    templates: list[Template]


class Measurement(ReadModel):
    id: UUID
    owner_id: UUID
    measured_at: datetime
    activity_date: date
    timezone_snapshot: str
    weight_kg: float | None
    body_fat_pct: float | None
    waist_cm: float | None
    chest_cm: float | None
    left_arm_cm: float | None
    right_arm_cm: float | None
    left_leg_cm: float | None
    right_leg_cm: float | None
    notes: str
    version: int


class Goal(ReadModel):
    id: UUID
    owner_id: UUID
    name: str
    exercise_id: UUID | None
    metric: str
    direction: str
    baseline_value: float
    target_value: float
    observed_value: float | None
    progress_pct: float | None
    currently_achieved: bool
    unit: str
    start_date: date
    target_date: date | None
    state: str
    achieved_at: datetime | None
    version: int


class Backup(ReadModel):
    schema_version: int = Field(ge=1, le=1)
    exported_at: datetime
    profile: Profile
    exercises: list[Exercise]
    programs: list[Program]
    workouts: list[Workout]
    measurements: list[dict]
    goals: list[dict]
    archive: list[dict]
    plan_slots: list[dict]
    frequency_targets: list[dict] = Field(default_factory=list)
    detail_cutoff: date
    notice: str
