from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.owner import OWNER_ID

Base.metadata = MetaData(schema="fitness")


def now():
    return datetime.now(UTC)


class Identity:
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)


class Owned(Identity):
    owner_id: Mapped[UUID] = mapped_column(ForeignKey("fitness.profiles.id"),
                                           default=OWNER_ID,
                                           index=True)


class Profile(Identity, Base):
    __tablename__ = "profiles"
    __table_args__ = (CheckConstraint(f"id = '{OWNER_ID}'", name="singleton_profile"), )
    display_name: Mapped[str] = mapped_column(String(100), default="Athlete")
    language: Mapped[str] = mapped_column(String(2), default="en")
    theme: Mapped[str] = mapped_column(String(10), default="dark")
    timezone: Mapped[str] = mapped_column(String(100), default="Asia/Jerusalem")
    onboarding_completed: Mapped[bool] = mapped_column(default=False)


class Exercise(Identity, Base):
    __tablename__ = "exercises"
    owner_id: Mapped[UUID | None] = mapped_column(ForeignKey("fitness.profiles.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    name_he: Mapped[str] = mapped_column(String(120), default="")
    muscle: Mapped[str] = mapped_column(String(50))
    secondary_muscles: Mapped[list] = mapped_column(JSONB, default=list)
    equipment: Mapped[str] = mapped_column(String(50))
    tracking_mode: Mapped[str] = mapped_column(String(30))
    instructions: Mapped[str] = mapped_column(Text, default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    video_url: Mapped[str | None] = mapped_column(Text)
    increment_kg: Mapped[Decimal] = mapped_column(Numeric(8, 2), default=Decimal("2.5"))
    archived: Mapped[bool] = mapped_column(default=False, index=True)


class Program(Owned, Base):
    __tablename__ = "programs"
    __table_args__ = (Index("one_active_program",
                            "owner_id",
                            unique=True,
                            postgresql_where=text("active AND NOT archived")), )
    name: Mapped[str] = mapped_column(String(120))
    mode: Mapped[str] = mapped_column(String(10))
    active: Mapped[bool] = mapped_column(default=False)
    archived: Mapped[bool] = mapped_column(default=False)
    rotation_cursor: Mapped[int] = mapped_column(default=0)
    weekly_target: Mapped[int | None] = mapped_column(Integer)
    version: Mapped[int] = mapped_column(default=1)
    templates: Mapped[list["Template"]] = relationship(cascade="all, delete-orphan",
                                                       order_by="Template.position")


class Template(Identity, Base):
    __tablename__ = "templates"
    program_id: Mapped[UUID] = mapped_column(ForeignKey("fitness.programs.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    position: Mapped[int] = mapped_column(Integer)
    effective_from: Mapped[date] = mapped_column(Date)
    weekdays: Mapped[list] = mapped_column(JSONB, default=list)
    exercises: Mapped[list["TemplateExercise"]] = relationship(cascade="all, delete-orphan",
                                                               order_by="TemplateExercise.position")


class TemplateExercise(Identity, Base):
    __tablename__ = "template_exercises"
    template_id: Mapped[UUID] = mapped_column(ForeignKey("fitness.templates.id"), index=True)
    exercise_id: Mapped[UUID] = mapped_column(ForeignKey("fitness.exercises.id"))
    position: Mapped[int] = mapped_column(Integer)
    rest_sec: Mapped[int] = mapped_column(default=90)
    group_id: Mapped[str | None] = mapped_column(String(50))
    notes: Mapped[str] = mapped_column(Text, default="")
    sets: Mapped[list["TemplateSet"]] = relationship(cascade="all, delete-orphan",
                                                     order_by="TemplateSet.position")


class TemplateSet(Identity, Base):
    __tablename__ = "template_sets"
    template_exercise_id: Mapped[UUID] = mapped_column(ForeignKey("fitness.template_exercises.id"),
                                                       index=True)
    position: Mapped[int] = mapped_column(Integer)
    targets: Mapped[dict] = mapped_column(JSONB, default=dict)


class PlanSlot(Owned, Base):
    __tablename__ = "plan_slots"
    __table_args__ = (UniqueConstraint("template_key", "due_date"), )
    template_key: Mapped[UUID] = mapped_column(index=True)
    program_key: Mapped[UUID] = mapped_column(index=True)
    due_date: Mapped[date] = mapped_column(Date, index=True)
    timezone: Mapped[str] = mapped_column(String(100))
    name: Mapped[str] = mapped_column(String(120))
    fulfilled_by: Mapped[UUID | None] = mapped_column(unique=True)


class FrequencyTarget(Owned, Base):
    __tablename__ = 'frequency_targets'
    __table_args__ = (
        CheckConstraint('weekly_target BETWEEN 1 AND 21'),
        Index('one_open_frequency_target',
              'owner_id',
              unique=True,
              postgresql_where=text('end_date IS NULL')),
    )
    program_key: Mapped[UUID] = mapped_column(index=True)
    weekly_target: Mapped[int] = mapped_column(Integer)
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    archived_through: Mapped[date | None] = mapped_column(Date)
    timezone: Mapped[str] = mapped_column(String(100))


class Workout(Owned, Base):
    __tablename__ = "workouts"
    __table_args__ = (
        Index("one_resumable_workout",
              "owner_id",
              unique=True,
              postgresql_where=text("state IN ('ACTIVE','PAUSED')")),
        Index("workouts_owner_date", "owner_id", "activity_date"),
        CheckConstraint("state IN ('ACTIVE','PAUSED','COMPLETED','PARTIAL')"),
    )
    client_request_id: Mapped[UUID] = mapped_column(unique=True)
    source_program_id: Mapped[UUID | None] = mapped_column(ForeignKey("fitness.programs.id"))
    source_template_id: Mapped[UUID | None] = mapped_column()
    name: Mapped[str] = mapped_column(String(120))
    state: Mapped[str] = mapped_column(String(12), default="ACTIVE")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    active_since: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=now)
    active_duration_sec: Mapped[int] = mapped_column(default=0)
    activity_date: Mapped[date] = mapped_column(Date, index=True)
    timezone_snapshot: Mapped[str] = mapped_column(String(100))
    notes: Mapped[str] = mapped_column(Text, default="")
    version: Mapped[int] = mapped_column(default=1)
    exercises: Mapped[list["SessionExercise"]] = relationship(cascade="all, delete-orphan",
                                                              order_by="SessionExercise.position")


class SessionExercise(Identity, Base):
    __tablename__ = "session_exercises"
    session_id: Mapped[UUID] = mapped_column(ForeignKey("fitness.workouts.id"), index=True)
    exercise_id: Mapped[UUID] = mapped_column(ForeignKey("fitness.exercises.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    name_he: Mapped[str] = mapped_column(String(120), default="")
    tracking_mode: Mapped[str] = mapped_column(String(30))
    muscle: Mapped[str] = mapped_column(String(50))
    position: Mapped[int] = mapped_column(Integer)
    group_id: Mapped[str | None] = mapped_column(String(50))
    notes: Mapped[str] = mapped_column(Text, default="")
    sets: Mapped[list["WorkoutSet"]] = relationship(cascade="all, delete-orphan",
                                                    order_by="WorkoutSet.position")


class WorkoutSet(Identity, Base):
    __tablename__ = "workout_sets"
    __table_args__ = (UniqueConstraint("session_exercise_id",
                                       "position",
                                       deferrable=True,
                                       initially="DEFERRED"),
                      CheckConstraint("reps IS NULL OR reps >= 0"),
                      CheckConstraint("duration_sec IS NULL OR duration_sec >= 0"),
                      CheckConstraint("external_load_kg IS NULL OR external_load_kg >= 0"),
                      CheckConstraint("added_load_kg IS NULL OR added_load_kg >= 0"),
                      CheckConstraint("assistance_kg IS NULL OR assistance_kg >= 0"),
                      CheckConstraint("distance_km IS NULL OR distance_km > 0"))
    session_exercise_id: Mapped[UUID] = mapped_column(ForeignKey("fitness.session_exercises.id"),
                                                      index=True)
    position: Mapped[int] = mapped_column(Integer)
    set_type: Mapped[str] = mapped_column(String(10), default="NORMAL")
    group_id: Mapped[str | None] = mapped_column(String(50))
    drop_stage: Mapped[int | None] = mapped_column(Integer)
    completed: Mapped[bool] = mapped_column(default=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    external_load_kg: Mapped[Decimal | None] = mapped_column(Numeric(10, 3))
    added_load_kg: Mapped[Decimal | None] = mapped_column(Numeric(10, 3))
    assistance_kg: Mapped[Decimal | None] = mapped_column(Numeric(10, 3))
    reps: Mapped[int | None] = mapped_column(Integer)
    duration_sec: Mapped[int | None] = mapped_column(Integer)
    distance_km: Mapped[Decimal | None] = mapped_column(Numeric(10, 3))
    rest_sec: Mapped[int | None] = mapped_column(Integer)
    rpe: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))
    rir: Mapped[int | None] = mapped_column(Integer)
    notes: Mapped[str] = mapped_column(Text, default="")
    planned_targets: Mapped[dict] = mapped_column(JSONB, default=dict)
    previous: Mapped[dict] = mapped_column(JSONB, default=dict)
    version: Mapped[int] = mapped_column(default=1)


class Measurement(Owned, Base):
    __tablename__ = "measurements"
    measured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    activity_date: Mapped[date] = mapped_column(Date, index=True)
    timezone_snapshot: Mapped[str] = mapped_column(String(100))
    weight_kg: Mapped[Decimal | None] = mapped_column(Numeric(8, 3))
    body_fat_pct: Mapped[Decimal | None] = mapped_column(Numeric(6, 3))
    waist_cm: Mapped[Decimal | None] = mapped_column(Numeric(8, 3))
    chest_cm: Mapped[Decimal | None] = mapped_column(Numeric(8, 3))
    left_arm_cm: Mapped[Decimal | None] = mapped_column(Numeric(8, 3))
    right_arm_cm: Mapped[Decimal | None] = mapped_column(Numeric(8, 3))
    left_leg_cm: Mapped[Decimal | None] = mapped_column(Numeric(8, 3))
    right_leg_cm: Mapped[Decimal | None] = mapped_column(Numeric(8, 3))
    notes: Mapped[str] = mapped_column(Text, default="")
    version: Mapped[int] = mapped_column(default=1)


class Goal(Owned, Base):
    __tablename__ = "goals"
    name: Mapped[str] = mapped_column(String(120))
    exercise_id: Mapped[UUID | None] = mapped_column(ForeignKey("fitness.exercises.id"))
    metric: Mapped[str] = mapped_column(String(40))
    direction: Mapped[str] = mapped_column(String(10))
    baseline_value: Mapped[Decimal] = mapped_column(Numeric(14, 4))
    target_value: Mapped[Decimal] = mapped_column(Numeric(14, 4))
    unit: Mapped[str] = mapped_column(String(20))
    start_date: Mapped[date] = mapped_column(Date)
    target_date: Mapped[date | None] = mapped_column(Date)
    state: Mapped[str] = mapped_column(String(10), default="active")
    achieved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = mapped_column(default=1)


class Operation(Owned, Base):
    __tablename__ = "operations"
    __table_args__ = (UniqueConstraint("resource_id", "request_id"), )
    resource_id: Mapped[UUID] = mapped_column(index=True)
    request_id: Mapped[UUID] = mapped_column()
    payload: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Archive(Owned, Base):
    __tablename__ = "archive"
    __table_args__ = (UniqueConstraint("owner_id", "month", "scope", "metric"), )
    month: Mapped[date] = mapped_column(Date)
    scope: Mapped[str] = mapped_column(String(200))
    metric: Mapped[str] = mapped_column(String(60))
    count: Mapped[int] = mapped_column(Integer)
    total: Mapped[Decimal] = mapped_column(Numeric(20, 5))
    minimum: Mapped[Decimal] = mapped_column(Numeric(20, 5))
    maximum: Mapped[Decimal] = mapped_column(Numeric(20, 5))
    first_value: Mapped[Decimal] = mapped_column(Numeric(20, 5))
    last_value: Mapped[Decimal] = mapped_column(Numeric(20, 5))
    first_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    best_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    minimum_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class RetentionRun(Identity, Base):
    __tablename__ = "retention_runs"
    cutoff: Mapped[date] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    counts: Mapped[dict] = mapped_column(JSONB)
