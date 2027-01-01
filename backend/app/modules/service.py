from datetime import timedelta
from decimal import Decimal
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi.encoders import jsonable_encoder
from sqlalchemy import inspect, select
from sqlalchemy.dialects.postgresql import insert

from app import models as m
from app.core.errors import DomainError
from app.core.owner import OWNER_ID
from app.modules.domain import FIELDS, FINAL, metrics, recommendation, validate_set
from app.schemas import SetValues


def lock_owner(db):
    return db.query(m.Profile).filter_by(id=OWNER_ID).with_for_update().one()


def row(obj):
    return {col.key: getattr(obj, col.key) for col in inspect(obj).mapper.column_attrs}


def json_row(obj):
    return jsonable_encoder(row(obj))


def profile(db):
    return db.get(m.Profile, OWNER_ID)


def today(db):
    return m.now().astimezone(ZoneInfo(profile(db).timezone)).date()


def cutoff(db):
    return today(db) - timedelta(days=89)


def check_date(db, value):
    if value < cutoff(db) or value > today(db):
        raise DomainError('Date must be within the retained 90 days and not in the future', 422)


def owned(db, model, key):
    result = db.get(model, key)
    if result is None or getattr(result, 'owner_id', OWNER_ID) != OWNER_ID:
        raise DomainError('Resource not found', 404, 'not_found')
    return result


def catalog(db, key):
    item = db.get(m.Exercise, key)
    if not item or item.owner_id not in (None, OWNER_ID):
        raise DomainError('Exercise not found', 404, 'not_found')
    return item


def version(obj, expected):
    if obj.version != expected:
        raise DomainError('This item changed. Reload before saving.', 409, 'stale_version')


def editable(db, workout):
    if workout.state in FINAL:
        check_date(db, workout.activity_date)


def operation(db, resource, payload):
    data = payload.model_dump(mode='json')
    request_id = payload.client_request_id
    prior = db.scalar(
        select(m.Operation).where(m.Operation.resource_id == resource,
                                  m.Operation.request_id == request_id))
    if prior:
        if prior.payload != data:
            raise DomainError('Idempotency key reused with a different request', 409)
        return True
    db.add(m.Operation(resource_id=resource, request_id=request_id, payload=data))
    return False


def program_view(program):
    return {
        **row(program), 'templates': [{
            **row(t), 'exercises': [{
                **row(e), 'sets': [s.targets for s in e.sets]
            } for e in t.exercises]
        } for t in program.templates]
    }


def sync_frequency_target(db, program, effective=None):
    start = effective or today(db)
    current = db.scalar(
        select(m.FrequencyTarget).where(m.FrequencyTarget.owner_id == OWNER_ID,
                                        m.FrequencyTarget.end_date.is_(None)))
    enabled = program.active and not program.archived and program.mode == 'ROTATION' and program.weekly_target
    if current and enabled and current.program_key == program.id and current.weekly_target == program.weekly_target:
        return
    if current:
        if current.start_date >= start:
            db.delete(current)
        else:
            current.end_date = start - timedelta(days=1)
        db.flush()
    if enabled:
        db.add(
            m.FrequencyTarget(program_key=program.id,
                              weekly_target=program.weekly_target,
                              start_date=start,
                              timezone=profile(db).timezone))
        db.flush()


def materialize_slots(db, program, through=None):
    if program.mode != 'WEEKLY' or not program.active or program.archived:
        return
    for template in program.templates:
        # Persist future expectations at creation; past slots remain after plan edits.
        for offset in range(90):
            day = today(db) + timedelta(days=offset)
            if through and day > through:
                break
            if day >= template.effective_from and day.weekday() in template.weekdays:
                db.execute(
                    insert(m.PlanSlot).values(id=uuid4(),
                                              owner_id=OWNER_ID,
                                              template_key=template.id,
                                              program_key=program.id,
                                              due_date=day,
                                              timezone=profile(db).timezone,
                                              name=template.name).on_conflict_do_nothing(
                                                  index_elements=['template_key', 'due_date']))


def build_program(db, data, existing=None):
    program = existing or m.Program(name=data.name, mode=data.mode)
    if existing:
        version(program, data.expected_version)
        # Future unfulfilled expectations may change; due/past slots are immutable.
        db.query(m.PlanSlot).filter(m.PlanSlot.program_key == program.id, m.PlanSlot.due_date
                                    > today(db), m.PlanSlot.fulfilled_by.is_(None)).delete()
        program.templates.clear()
        db.flush()
        program.version += 1
    program.name, program.mode, program.weekly_target = data.name, data.mode, data.weekly_target
    for position, template_data in enumerate(data.templates):
        template = m.Template(name=template_data.name,
                              position=position,
                              weekdays=sorted(set(template_data.weekdays)),
                              effective_from=today(db) +
                              timedelta(days=1) if existing and program.active else today(db))
        for e_position, exercise_data in enumerate(template_data.exercises):
            exercise = catalog(db, exercise_data.exercise_id)
            if exercise.archived:
                raise DomainError('Archived exercise cannot be added')
            child = m.TemplateExercise(exercise_id=exercise.id,
                                       position=e_position,
                                       rest_sec=exercise_data.rest_sec,
                                       group_id=exercise_data.group_id,
                                       notes=exercise_data.notes)
            for s_position, planned in enumerate(exercise_data.sets):
                values = planned.model_dump(mode='json', exclude_none=True)
                validate_set(exercise.tracking_mode, values)
                child.sets.append(m.TemplateSet(position=s_position, targets=values))
            template.exercises.append(child)
        program.templates.append(template)
    db.add(program)
    db.flush()
    materialize_slots(db, program)
    if existing and program.active:
        sync_frequency_target(db, program, today(db) + timedelta(days=1))
    return program


def next_workout(db):
    program = db.scalar(
        select(m.Program).where(m.Program.owner_id == OWNER_ID, m.Program.active,
                                ~m.Program.archived))
    if not program or not program.templates:
        return None
    materialize_slots(db, program)
    if program.mode == 'ROTATION':
        template = program.templates[program.rotation_cursor % len(program.templates)]
        return {
            'program_id': program.id,
            'template_id': template.id,
            'name': template.name,
            'mode': program.mode
        }
    slots = db.scalars(
        select(m.PlanSlot).where(m.PlanSlot.program_key == program.id, m.PlanSlot.due_date
                                 >= today(db), m.PlanSlot.fulfilled_by.is_(None)).order_by(
                                     m.PlanSlot.due_date, m.PlanSlot.id).limit(1)).all()
    if not slots:
        return None
    slot = slots[0]
    return {
        'program_id': program.id,
        'template_id': slot.template_key,
        'name': slot.name,
        'due_date': slot.due_date,
        'mode': program.mode
    }


def workout_view(workout):
    return {
        **row(workout), 'server_time': m.now(),
        'exercises': [{
            **row(e), 'sets': [row(s) for s in e.sets]
        } for e in workout.exercises]
    }


def previous_exercise(db, exercise_id, exclude_session=None):
    query = select(m.SessionExercise).join(m.Workout).where(
        m.Workout.owner_id == OWNER_ID, m.Workout.state == 'COMPLETED',
        m.SessionExercise.exercise_id == exercise_id)
    if exclude_session:
        query = query.where(m.Workout.id != exclude_session)
    return db.scalar(query.order_by(m.Workout.started_at.desc()).limit(1))


def session_exercise(db, exercise, position, template=None):
    result = m.SessionExercise(exercise_id=exercise.id,
                               name=exercise.name,
                               name_he=exercise.name_he,
                               tracking_mode=exercise.tracking_mode,
                               muscle=exercise.muscle,
                               position=position,
                               group_id=template.group_id if template else None)
    previous = previous_exercise(db, exercise.id)
    planned_sets = template.sets if template else [None]
    for pos, planned in enumerate(planned_sets):
        targets = planned.targets if planned else {}
        values = {
            key: value
            for key, value in targets.items() if key in dict(SetValues.model_fields)
        }
        if 'reps' not in values and targets.get('reps_min'):
            values['reps'] = targets['reps_min']
        prior = previous.sets[pos] if previous and pos < len(previous.sets) else None
        previous_values = {}
        if prior and prior.completed and previous.tracking_mode == exercise.tracking_mode:
            previous_values = json_row(prior)
            previous_values['date'] = db.get(m.Workout,
                                             previous.session_id).activity_date.isoformat()
            for key in FIELDS[exercise.tracking_mode]:
                values[key] = getattr(prior, key)
        result.sets.append(
            m.WorkoutSet(position=pos, planned_targets=targets, previous=previous_values, **values))
    return result


def start_workout(db, data):
    prior = db.scalar(
        select(m.Workout).where(m.Workout.client_request_id == data.client_request_id,
                                m.Workout.owner_id == OWNER_ID))
    if prior:
        if prior.source_template_id != data.template_id:
            raise DomainError('Request key belongs to another workout', 409)
        return prior
    active = db.scalar(
        select(m.Workout).where(m.Workout.owner_id == OWNER_ID,
                                m.Workout.state.in_(['ACTIVE', 'PAUSED'])))
    if active:
        raise DomainError('Resume, finish partial, or discard the current workout first', 409,
                          'workout_in_progress')
    result = m.Workout(client_request_id=data.client_request_id,
                       name=data.name,
                       activity_date=today(db),
                       timezone_snapshot=profile(db).timezone)
    if data.template_id:
        template = db.get(m.Template, data.template_id)
        if not template:
            raise DomainError('Template not found', 404)
        program = owned(db, m.Program, template.program_id)
        if program.archived:
            raise DomainError('Program is archived')
        result.name, result.source_program_id = template.name, program.id
        result.source_template_id = template.id
        for item in template.exercises:
            result.exercises.append(
                session_exercise(db, catalog(db, item.exercise_id), item.position, item))
    db.add(result)
    db.flush()
    return result


def accumulate_time(workout):
    if workout.active_since:
        workout.active_duration_sec += max(0, int((m.now() - workout.active_since).total_seconds()))
        workout.active_since = None


def transition(db, workout, action, payload):
    if operation(db, workout.id, payload):
        return workout
    version(workout, payload.expected_version)
    if workout.state not in ('ACTIVE', 'PAUSED'):
        raise DomainError('Finalized sessions cannot resume or finish again', 409)
    if action == 'pause':
        if workout.state != 'ACTIVE':
            raise DomainError('Only active sessions may pause', 409)
        accumulate_time(workout)
        workout.state = 'PAUSED'
    elif action == 'resume':
        if workout.state != 'PAUSED':
            raise DomainError('Only paused sessions may resume', 409)
        workout.active_since, workout.state = m.now(), 'ACTIVE'
    else:
        all_sets = [s for e in workout.exercises for s in e.sets]
        if payload.status == 'COMPLETED' and (not all_sets or any(not s.completed
                                                                  for s in all_sets)):
            raise DomainError('Unperformed sets remain. Finish as partial or complete them.')
        accumulate_time(workout)
        workout.state, workout.finished_at = payload.status, m.now()
        if workout.source_program_id:
            program = owned(db, m.Program, workout.source_program_id)
            if program.mode == 'ROTATION' and (payload.status == 'COMPLETED'
                                               or payload.advance_rotation):
                templates = program.templates
                current = templates[program.rotation_cursor % len(templates)] if templates else None
                if current and current.id == workout.source_template_id:
                    program.rotation_cursor += 1
                    program.version += 1
            if payload.status == 'COMPLETED':
                slot = db.scalar(
                    select(m.PlanSlot).where(m.PlanSlot.template_key == workout.source_template_id,
                                             m.PlanSlot.due_date == workout.activity_date,
                                             m.PlanSlot.fulfilled_by.is_(None)))
                if slot:
                    slot.fulfilled_by = workout.id
    workout.version += 1
    db.flush()
    return workout


def save_set(db, workout, exercise, set_id, data):
    editable(db, workout)
    if operation(db, set_id, data):
        return workout
    item = next((s for s in exercise.sets if s.id == set_id), None)
    if item:
        version(item, data.expected_version)
    elif data.expected_version != 0:
        raise DomainError('Set not found', 404)
    values = data.model_dump(exclude={'id', 'expected_version', 'client_request_id', 'position'})
    validate_set(exercise.tracking_mode, values, data.completed)
    if item is None:
        if db.get(m.WorkoutSet, set_id):
            raise DomainError('Set ID already exists', 409)
        item = m.WorkoutSet(id=set_id,
                            position=max((s.position for s in exercise.sets), default=-1) + 1,
                            version=0)
        exercise.sets.append(item)
    for key, value in values.items():
        setattr(item, key, value)
    if data.position is not None:
        siblings = [s for s in exercise.sets if s is not item]
        siblings.insert(min(data.position, len(siblings)), item)
        for pos, sibling in enumerate(siblings):
            sibling.position = pos
    item.completed_at = m.now() if item.completed else None
    item.version += 1
    workout.version += 1
    db.flush()
    return workout


def workout_summary(workout):
    all_sets = [s for e in workout.exercises for s in e.sets]
    volumes: dict[str, Decimal] = {}
    for exercise in workout.exercises:
        for item in exercise.sets:
            values = metrics(exercise.tracking_mode, row(item))
            if 'volume_kg' in values:
                key = exercise.tracking_mode
                volumes[key] = volumes.get(key, Decimal(0)) + values['volume_kg']
    return {
        'id': workout.id,
        'name': workout.name,
        'state': workout.state,
        'duration_sec': workout.active_duration_sec,
        'completed_sets': sum(s.completed for s in all_sets),
        'planned_sets': len(all_sets),
        'volume_by_mode': volumes
    }


def recommendations(db, workout):
    result = []
    for exercise in workout.exercises:
        previous = previous_exercise(db, exercise.exercise_id, workout.id)
        if not previous:
            continue
        suggestion = recommendation(exercise.tracking_mode, [json_row(s) for s in previous.sets],
                                    catalog(db, exercise.exercise_id).increment_kg)
        if suggestion:
            result.append({'session_exercise_id': exercise.id, **suggestion})
    return result


def seed(db):
    db.execute(
        insert(m.Profile).values(id=OWNER_ID,
                                 display_name='Athlete',
                                 language='en',
                                 theme='dark',
                                 timezone='Asia/Jerusalem',
                                 onboarding_completed=False).on_conflict_do_nothing())
    items = [
        ('Bench press', 'לחיצת חזה', 'chest', 'barbell', 'WEIGHT_REPS'),
        ('Squat', 'סקוואט', 'legs', 'barbell', 'WEIGHT_REPS'),
        ('Deadlift', 'דדליפט', 'back', 'barbell', 'WEIGHT_REPS'),
        ('Overhead press', 'לחיצת כתפיים', 'shoulders', 'dumbbell', 'WEIGHT_REPS'),
        ('Dumbbell row', 'חתירה במשקולת', 'back', 'dumbbell', 'WEIGHT_REPS'),
        ('Biceps curl', 'כפיפת מרפקים', 'arms', 'dumbbell', 'WEIGHT_REPS'),
        ('Pull-up', 'מתח', 'back', 'bodyweight', 'BODYWEIGHT_REPS'),
        ('Push-up', 'שכיבות סמיכה', 'chest', 'bodyweight', 'BODYWEIGHT_REPS'),
        ('Dips', 'מקבילים', 'arms', 'bodyweight', 'BODYWEIGHT_REPS'),
        ('Weighted pull-up', 'מתח עם משקל', 'back', 'bodyweight', 'ADDED_WEIGHT_REPS'),
        ('Assisted pull-up', 'מתח בסיוע', 'back', 'machine', 'ASSISTED_REPS'),
        ('Plank', 'פלאנק', 'core', 'none', 'TIMED'),
        ('Running', 'ריצה', 'legs', 'none', 'DISTANCE_TIME'),
        ('Cycling', 'רכיבה', 'legs', 'bike', 'DISTANCE_TIME'),
        ('Hip mobility', 'תנועתיות ירך', 'legs', 'none', 'MOBILITY'),
    ]
    from uuid import NAMESPACE_URL, uuid5  # pylint: disable=import-outside-toplevel
    for name, name_he, muscle, equipment, mode in items:
        db.execute(
            insert(m.Exercise).values(id=uuid5(NAMESPACE_URL, 'fitness/' + name),
                                      owner_id=None,
                                      name=name,
                                      name_he=name_he,
                                      muscle=muscle,
                                      equipment=equipment,
                                      tracking_mode=mode,
                                      instructions='',
                                      notes='',
                                      increment_kg=Decimal('2.5'),
                                      secondary_muscles=[],
                                      archived=False).on_conflict_do_nothing())


if __name__ == '__main__':
    from app.core.database import SessionLocal  # pylint: disable=import-outside-toplevel
    with SessionLocal() as session, session.begin():
        seed(session)
    print('Catalog and internal profile ready.')
