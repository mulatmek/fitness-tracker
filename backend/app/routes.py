from datetime import date, timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app import models as m
from app import responses as v
from app import schemas as p
from app.core.database import get_db
from app.core.errors import DomainError
from app.core.owner import OWNER_ID
from app.modules import analytics as a
from app.modules import exports as ex
from app.modules import service as s
from app.modules.domain import FIELDS

router = APIRouter(prefix='/api/v1')


def owner_db(db: Annotated[Session, Depends(get_db, scope='function')]):
    s.lock_owner(db)
    yield db
    db.flush()
    for goal in db.scalars(
            select(m.Goal).where(m.Goal.owner_id == OWNER_ID, m.Goal.state != 'archived')):
        a.goal_view(db, goal)


DB = Annotated[Session, Depends(owner_db, scope='function')]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]


def page(db, query, limit, offset, mapper=s.row):
    items = db.scalars(query.offset(offset).limit(limit + 1)).all()
    return {
        'items': [mapper(x) for x in items[:limit]],
        'next_offset': offset + limit if len(items) > limit else None
    }


@router.get('/health')
def health():
    return {'status': 'ok', 'version': '0.1.0'}


@router.get('/ready')
def ready(db: Annotated[Session, Depends(get_db)]):
    db.execute(text('SELECT 1 FROM fitness.profiles LIMIT 1'))
    return {'status': 'ready'}


@router.get('/profile', response_model=v.Profile)
def get_profile(db: DB):
    return s.row(s.profile(db))


@router.patch('/profile', response_model=v.Profile)
def update_profile(data: p.ProfileInput, db: DB):
    result = s.profile(db)
    for key, value in data.model_dump().items():
        setattr(result, key, value)
    return s.row(result)


@router.post('/onboarding/complete', response_model=v.Profile)
def onboarding(data: p.ProfileInput, db: DB):
    result = update_profile(data, db)
    s.profile(db).onboarding_completed = True
    return {**result, 'onboarding_completed': True}


@router.get('/exercises', response_model=v.Page[v.Exercise])
def exercises(db: DB,
              q: str = '',
              muscle: str = '',
              equipment: str = '',
              tracking_mode: str = '',
              archived: bool = False,
              limit: Limit = 25,
              offset: Offset = 0):
    query = select(m.Exercise).where((m.Exercise.owner_id.is_(None))
                                     | (m.Exercise.owner_id == OWNER_ID))
    query = query.where(m.Exercise.archived == archived)
    if q:
        query = query.where(
            m.Exercise.name.ilike('%' + q + '%') | m.Exercise.name_he.ilike('%' + q + '%'))
    for key, value in [('muscle', muscle), ('equipment', equipment),
                       ('tracking_mode', tracking_mode)]:
        if value:
            query = query.where(getattr(m.Exercise, key) == value)
    return page(db, query.order_by(m.Exercise.name, m.Exercise.id), limit, offset)


@router.post('/exercises', response_model=v.Exercise, status_code=201)
def create_exercise(data: p.ExerciseInput, db: DB):
    values = data.model_dump()
    values['video_url'] = str(data.video_url) if data.video_url else None
    item = m.Exercise(owner_id=OWNER_ID, **values)
    db.add(item)
    db.flush()
    return s.row(item)


@router.get('/exercises/{key}', response_model=v.Exercise)
def exercise_detail(key: UUID, db: DB):
    return s.row(s.catalog(db, key))


def custom(db, key):
    item = s.catalog(db, key)
    if item.owner_id is None:
        raise DomainError('Built-in exercises are read-only. Create a custom copy.')
    return item


@router.patch('/exercises/{key}', response_model=v.Exercise)
def edit_exercise(key: UUID, data: p.ExerciseInput, db: DB):
    item = custom(db, key)
    if item.tracking_mode != data.tracking_mode:
        raise DomainError('Create a new exercise to change tracking mode')
    for field, value in data.model_dump().items():
        setattr(item, field, str(value) if field == 'video_url' and value else value)
    return s.row(item)


@router.delete('/exercises/{key}', status_code=204)
def archive_exercise(key: UUID, db: DB):
    custom(db, key).archived = True


@router.get('/programs/next-workout')
def next_workout(db: DB):
    return s.next_workout(db)


@router.get('/programs', response_model=v.Page[v.Program])
def programs(db: DB, archived: bool = False, limit: Limit = 25, offset: Offset = 0):
    return page(
        db,
        select(m.Program).where(m.Program.owner_id == OWNER_ID,
                                m.Program.archived == archived).order_by(
                                    m.Program.name, m.Program.id), limit, offset, s.program_view)


@router.post('/programs', response_model=v.Program, status_code=201)
def create_program(data: p.ProgramInput, db: DB):
    return s.program_view(s.build_program(db, data))


@router.get('/programs/{key}', response_model=v.Program)
def program_detail(key: UUID, db: DB):
    return s.program_view(s.owned(db, m.Program, key))


@router.patch('/programs/{key}', response_model=v.Program)
def edit_program(key: UUID, data: p.ProgramUpdate, db: DB):
    return s.program_view(s.build_program(db, data, s.owned(db, m.Program, key)))


@router.post('/programs/{key}/clone', response_model=v.Program, status_code=201)
def clone_program(key: UUID, db: DB):
    source = s.owned(db, m.Program, key)
    data = {
        'name':
        source.name + ' (copy)',
        'mode':
        source.mode,
        'weekly_target':
        source.weekly_target,
        'templates': [{
            'name':
            t.name,
            'weekdays':
            t.weekdays,
            'exercises': [{
                'exercise_id': e.exercise_id,
                'rest_sec': e.rest_sec,
                'group_id': e.group_id,
                'notes': e.notes,
                'sets': [v.targets for v in e.sets]
            } for e in t.exercises]
        } for t in source.templates]
    }
    return create_program(p.ProgramInput.model_validate(data), db)


@router.post('/programs/{key}/activate', response_model=v.Program)
def activate_program(key: UUID, db: DB):
    item = s.owned(db, m.Program, key)
    if item.archived:
        raise DomainError('Archived programs cannot be activated')
    for program in db.scalars(select(m.Program).where(m.Program.owner_id == OWNER_ID)):
        if program.active and program.id != key:
            program.active = False
            program.version += 1
            db.query(m.PlanSlot).filter(m.PlanSlot.program_key == program.id, m.PlanSlot.due_date
                                        > s.today(db), m.PlanSlot.fulfilled_by.is_(None)).delete()
    db.flush()
    item.active = True
    item.version += 1
    s.materialize_slots(db, item)
    s.sync_frequency_target(db, item)
    return s.program_view(item)


@router.delete('/programs/{key}', status_code=204)
def archive_program(key: UUID, db: DB):
    item = s.owned(db, m.Program, key)
    item.archived, item.active = True, False
    s.sync_frequency_target(db, item, s.today(db) + timedelta(days=1))
    item.version += 1
    db.query(m.PlanSlot).filter(m.PlanSlot.program_key == key, m.PlanSlot.due_date > s.today(db),
                                m.PlanSlot.fulfilled_by.is_(None)).delete()


@router.post('/workouts', response_model=v.Workout, status_code=201)
def start_workout(data: p.StartWorkout, db: DB):
    return s.workout_view(s.start_workout(db, data))


@router.get('/workouts/active', response_model=v.Workout | None)
def active_workout(db: DB):
    item = db.scalar(
        select(m.Workout).where(m.Workout.owner_id == OWNER_ID,
                                m.Workout.state.in_(('ACTIVE', 'PAUSED'))))
    return s.workout_view(item) if item else None


@router.get('/workouts/history')
def history(db: DB,
            state: str = '',
            start: date | None = None,
            end: date | None = None,
            limit: Limit = 25,
            offset: Offset = 0):
    query = select(m.Workout).where(m.Workout.owner_id == OWNER_ID)
    if state:
        query = query.where(m.Workout.state == state)
    if start:
        query = query.where(m.Workout.activity_date >= start)
    if end:
        query = query.where(m.Workout.activity_date <= end)
    return page(db, query.order_by(m.Workout.started_at.desc(), m.Workout.id), limit, offset,
                lambda w: {
                    **s.row(w), 'summary': s.workout_summary(w)
                })


@router.get('/workouts/{key}', response_model=v.Workout)
def workout_detail(key: UUID, db: DB):
    return s.workout_view(s.owned(db, m.Workout, key))


@router.patch('/workouts/{key}', response_model=v.Workout)
def edit_workout(key: UUID, data: p.WorkoutEdit, db: DB):
    item = s.owned(db, m.Workout, key)
    s.editable(db, item)
    if not s.operation(db, key, data):
        s.version(item, data.expected_version)
        item.name, item.notes = data.name, data.notes
        item.version += 1
    return s.workout_view(item)


@router.delete('/workouts/{key}', status_code=204)
def delete_workout(key: UUID, db: DB):
    item = s.owned(db, m.Workout, key)
    s.editable(db, item)
    db.query(m.PlanSlot).filter(m.PlanSlot.fulfilled_by == key).update({'fulfilled_by': None})
    db.delete(item)


@router.post('/workouts/{key}/exercises', response_model=v.Workout, status_code=201)
def add_session_exercise(key: UUID, data: p.AddExercise, db: DB):
    workout = s.owned(db, m.Workout, key)
    s.editable(db, workout)
    if not s.operation(db, key, data):
        s.version(workout, data.expected_version)
        if db.get(m.SessionExercise, data.id):
            raise DomainError('Exercise ID already exists', 409)
        exercise = s.catalog(db, data.exercise_id)
        child = s.session_exercise(db, exercise, len(workout.exercises))
        child.id = data.id
        workout.exercises.append(child)
        workout.version += 1
        db.flush()
    return s.workout_view(workout)


def nested_exercise(workout, key):
    result = next((e for e in workout.exercises if e.id == key), None)
    if not result:
        raise DomainError('Session exercise not found', 404)
    return result


@router.patch('/workouts/{key}/exercises/{exercise_key}', response_model=v.Workout)
def edit_session_exercise(key: UUID, exercise_key: UUID, data: p.EditExercise, db: DB):
    workout = s.owned(db, m.Workout, key)
    s.editable(db, workout)
    item = nested_exercise(workout, exercise_key)
    if not s.operation(db, key, data):
        s.version(workout, data.expected_version)
        if data.exercise_id:
            if any(v.completed for v in item.sets):
                raise DomainError('Remove completed sets before replacing an exercise')
            exercise = s.catalog(db, data.exercise_id)
            item.exercise_id, item.name, item.name_he = exercise.id, exercise.name, exercise.name_he
            item.tracking_mode, item.muscle = exercise.tracking_mode, exercise.muscle
            item.sets.clear()
        if data.position is not None:
            siblings = [e for e in workout.exercises if e is not item]
            siblings.insert(min(data.position, len(siblings)), item)
            for position, sibling in enumerate(siblings):
                sibling.position = position
        for field in ('notes', 'group_id'):
            if field in data.model_fields_set:
                setattr(item, field, getattr(data, field))
        workout.version += 1
        db.flush()
    return s.workout_view(workout)


@router.delete('/workouts/{key}/exercises/{exercise_key}', status_code=204)
def delete_session_exercise(key: UUID, exercise_key: UUID, db: DB, expected_version: int):
    workout = s.owned(db, m.Workout, key)
    s.editable(db, workout)
    s.version(workout, expected_version)
    workout.exercises.remove(nested_exercise(workout, exercise_key))
    workout.version += 1


@router.post('/workouts/{key}/exercises/{exercise_key}/sets',
             response_model=v.Workout,
             status_code=201)
def add_set(key: UUID, exercise_key: UUID, data: p.SetInput, db: DB):
    if data.id is None:
        raise DomainError('A stable set id is required', 422)
    workout = s.owned(db, m.Workout, key)
    return s.workout_view(
        s.save_set(db, workout, nested_exercise(workout, exercise_key), data.id, data))


@router.patch('/workouts/{key}/sets/{set_key}', response_model=v.Workout)
def patch_set(key: UUID, set_key: UUID, data: p.SetInput, db: DB):
    workout = s.owned(db, m.Workout, key)
    exercise = next((e for e in workout.exercises if any(v.id == set_key for v in e.sets)), None)
    if not exercise:
        raise DomainError('Set not found', 404)
    return s.workout_view(s.save_set(db, workout, exercise, set_key, data))


@router.delete('/workouts/{key}/sets/{set_key}', status_code=204)
def delete_set(key: UUID, set_key: UUID, db: DB, expected_version: int):
    workout = s.owned(db, m.Workout, key)
    s.editable(db, workout)
    s.version(workout, expected_version)
    for exercise in workout.exercises:
        item = next((v for v in exercise.sets if v.id == set_key), None)
        if item:
            exercise.sets.remove(item)
            workout.version += 1
            return
    raise DomainError('Set not found', 404)


@router.post('/workouts/{key}/pause', response_model=v.Workout)
def pause(key: UUID, data: p.Versioned, db: DB):
    return s.workout_view(s.transition(db, s.owned(db, m.Workout, key), 'pause', data))


@router.post('/workouts/{key}/resume', response_model=v.Workout)
def resume(key: UUID, data: p.Versioned, db: DB):
    return s.workout_view(s.transition(db, s.owned(db, m.Workout, key), 'resume', data))


@router.post('/workouts/{key}/finish', response_model=v.Workout)
def finish(key: UUID, data: p.FinishInput, db: DB):
    return s.workout_view(s.transition(db, s.owned(db, m.Workout, key), 'finish', data))


@router.get('/workouts/{key}/summary')
def summary(key: UUID, db: DB):
    workout = s.owned(db, m.Workout, key)
    signature = {(e.exercise_id, e.tracking_mode) for e in workout.exercises}
    candidates = db.scalars(
        select(m.Workout).where(m.Workout.owner_id == OWNER_ID, m.Workout.state == 'COMPLETED',
                                m.Workout.started_at < workout.started_at).order_by(
                                    m.Workout.started_at.desc()).limit(25)).all()
    prior = next((w for w in candidates if {(e.exercise_id, e.tracking_mode)
                                            for e in w.exercises} == signature), None)
    return {
        **s.workout_summary(workout), 'previous': s.workout_summary(prior) if prior else None,
        'personal_records': [r for r in a.records(db) if r['date'] == workout.started_at]
    }


@router.get('/workouts/{key}/recommendations')
def recommendations(key: UUID, db: DB):
    return s.recommendations(db, s.owned(db, m.Workout, key))


@router.post('/workouts/{key}/save-template', response_model=v.Program, status_code=201)
def save_template(key: UUID, db: DB):
    workout = s.owned(db, m.Workout, key)
    data = p.ProgramInput.model_validate({
        'name':
        workout.name,
        'mode':
        'ROTATION',
        'templates': [{
            'name':
            workout.name,
            'exercises': [{
                'exercise_id':
                e.exercise_id,
                'group_id':
                e.group_id,
                'sets': [{
                    k: v
                    for k, v in s.row(item).items() if k in dict(p.PlannedSet.model_fields)
                } for item in e.sets]
            } for e in workout.exercises if e.sets]
        }]
    })
    return create_program(data, db)


@router.get('/measurements', response_model=v.Page[v.Measurement])
def measurements(db: DB, limit: Limit = 25, offset: Offset = 0):
    return page(
        db,
        select(m.Measurement).where(m.Measurement.owner_id == OWNER_ID).order_by(
            m.Measurement.measured_at.desc(), m.Measurement.id), limit, offset)


@router.post('/measurements', response_model=v.Measurement, status_code=201)
def add_measurement(data: p.MeasurementInput, db: DB):
    s.check_date(db, data.activity_date)
    item = m.Measurement(timezone_snapshot=s.profile(db).timezone, **data.model_dump())
    db.add(item)
    db.flush()
    return s.row(item)


@router.patch('/measurements/{key}', response_model=v.Measurement)
def edit_measurement(key: UUID, data: p.MeasurementUpdate, db: DB):
    item = s.owned(db, m.Measurement, key)
    s.check_date(db, item.activity_date)
    s.check_date(db, data.activity_date)
    s.version(item, data.expected_version)
    for field, value in data.model_dump(exclude={'expected_version'}).items():
        setattr(item, field, value)
    item.version += 1
    return s.row(item)


@router.delete('/measurements/{key}', status_code=204)
def delete_measurement(key: UUID, db: DB):
    item = s.owned(db, m.Measurement, key)
    s.check_date(db, item.activity_date)
    db.delete(item)


@router.get('/goals', response_model=v.Page[v.Goal])
def goals(db: DB, limit: Limit = 25, offset: Offset = 0):
    return page(
        db,
        select(m.Goal).where(m.Goal.owner_id == OWNER_ID, m.Goal.state
                             != 'archived').order_by(m.Goal.start_date, m.Goal.id), limit, offset,
        lambda g: a.goal_view(db, g))


def validate_goal(db, data):
    if data.exercise_id:
        exercise = s.catalog(db, data.exercise_id)
        allowed = set(FIELDS[exercise.tracking_mode]) | ({'pace_min_km'} if exercise.tracking_mode
                                                         == 'DISTANCE_TIME' else set())
        if data.metric not in allowed:
            raise DomainError('Metric does not match the exercise tracking mode', 422)


@router.post('/goals', response_model=v.Goal, status_code=201)
def create_goal(data: p.GoalInput, db: DB):
    validate_goal(db, data)
    item = m.Goal(**data.model_dump())
    db.add(item)
    db.flush()
    return a.goal_view(db, item)


@router.patch('/goals/{key}', response_model=v.Goal)
def edit_goal(key: UUID, data: p.GoalUpdate, db: DB):
    item = s.owned(db, m.Goal, key)
    s.version(item, data.expected_version)
    validate_goal(db, data)
    for field, value in data.model_dump(exclude={'expected_version'}).items():
        setattr(item, field, value)
    item.version += 1
    return a.goal_view(db, item)


@router.delete('/goals/{key}', status_code=204)
def archive_goal(key: UUID, db: DB):
    s.owned(db, m.Goal, key).state = 'archived'


@router.get('/analytics/dashboard')
def dashboard(db: DB):
    result = a.dashboard(db)
    result['latest_measurement'] = s.row(
        result['latest_measurement']) if result['latest_measurement'] else None
    return result


@router.get('/analytics/progress')
def progress(db: DB,
             exercise_id: UUID,
             metric: str = 'external_load_kg',
             days: Annotated[int, Query(ge=1, le=90)] = 30):
    return a.progress(db, exercise_id, metric, days)


@router.get('/analytics/monthly')
def monthly(db: DB, limit: Limit = 25, offset: Offset = 0, scope: str = '', metric: str = ''):
    items = [
        item for item in reversed(a.monthly(db))
        if (not scope or item['scope'] == scope) and (not metric or item['metric'] == metric)
    ]
    return {
        'items': items[offset:offset + limit],
        'next_offset': offset + limit if len(items) > offset + limit else None
    }


@router.get('/analytics/records')
def records(db: DB):
    return a.records(db)


@router.get('/analytics/adherence')
def adherence(db: DB, days: Annotated[int, Query(ge=1, le=90)] = 30):
    return a.adherence(db, days)


@router.get('/analytics/muscles')
def muscles(db: DB, days: Annotated[int, Query(ge=1, le=90)] = 30):
    values: dict[str, int] = {}
    for fact in a.live_facts(db, days):
        if fact['scope'].startswith('muscle:') and fact['metric'] == 'work_sets':
            name = fact['scope'].split(':', 1)[1]
            values[name] = values.get(name, 0) + int(fact['value'])
    return [{'muscle': key, 'sets': value} for key, value in values.items()]


@router.get('/exports/json', response_model=v.Backup)
def export_json(db: DB):
    return ex.backup(db)


@router.get('/exports/csv')
def export_csv(db: DB,
               dataset: str = 'workouts',
               start: date | None = None,
               end: date | None = None):
    return Response(
        ex.csv_export(db, dataset, start, end),
        media_type='text/csv; charset=utf-8',
        headers={'Content-Disposition': f'attachment; filename="fitness-{dataset}.csv"'})
