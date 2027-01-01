"""Local administrator recovery. Always validate/dry-run before using --apply."""
import argparse
import json
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from uuid import UUID

from sqlalchemy import Date, DateTime, Numeric, Uuid, func, select

from app import models as m
from app.core.database import SessionLocal
from app.core.errors import DomainError
from app.core.owner import OWNER_ID
from app.modules.domain import validate_set
from app.modules.service import lock_owner
from app.responses import Backup
from app.schemas import (
    ExerciseInput,
    GoalInput,
    MeasurementInput,
    PlannedSet,
    ProgramInput,
    SetValues,
)


def record(model, values):
    parsed = {}
    for column in model.__table__.columns:
        key = column.key
        if key not in values or values[key] is None:
            continue
        value = values[key]
        if isinstance(column.type, Uuid):
            value = UUID(str(value))
        elif isinstance(column.type, DateTime) and isinstance(value, str):
            value = datetime.fromisoformat(value)
        elif isinstance(column.type, Date) and isinstance(value, str):
            value = date.fromisoformat(value)
        elif isinstance(column.type, Numeric):
            value = Decimal(str(value))
            if not value.is_finite():
                raise DomainError('Backup contains a non-finite measurement')
        parsed[key] = value
    if parsed.get('owner_id', OWNER_ID) != OWNER_ID:
        raise DomainError('Backup owner does not match the internal profile')
    return model(**parsed)


def restore_backup(db, payload, apply=False):
    backup = Backup.model_validate(payload)
    if backup.profile.id != OWNER_ID:
        raise DomainError('Unsupported backup owner')
    lock_owner(db)
    models = (m.Program, m.Workout, m.Measurement, m.Goal, m.Archive, m.PlanSlot, m.FrequencyTarget)
    if any(db.scalar(select(func.count()).select_from(model)) for model in models):
        raise DomainError('Recovery requires a fresh, migrated and seeded fitness database')
    if db.scalar(
            select(func.count()).select_from(m.Exercise).where(m.Exercise.owner_id == OWNER_ID)):
        raise DomainError('Recovery requires an empty personal catalog')
    values = backup.model_dump(mode='python')
    counts = {}
    with db.begin_nested() as savepoint:
        profile = db.get(m.Profile, OWNER_ID)
        for key, value in backup.profile.model_dump(exclude={'id'}).items():
            setattr(profile, key, value)
        for exercise in values['exercises']:
            if exercise['owner_id'] is None:
                existing = db.get(m.Exercise, exercise['id'])
                if not existing or existing.owner_id is not None:
                    raise DomainError('Backup requires an unavailable built-in catalog entry')
                continue
            ExerciseInput.model_validate({
                k: v
                for k, v in exercise.items() if k in dict(ExerciseInput.model_fields)
            })
            db.add(record(m.Exercise, exercise))
        db.flush()
        for program in values['programs']:
            ProgramInput.model_validate({
                'name':
                program['name'],
                'mode':
                program['mode'],
                'weekly_target':
                program['weekly_target'],
                'templates': [{
                    'name':
                    t['name'],
                    'weekdays':
                    t['weekdays'],
                    'exercises': [{
                        'exercise_id': e['exercise_id'],
                        'rest_sec': e['rest_sec'],
                        'group_id': e['group_id'],
                        'notes': e['notes'],
                        'sets': e['sets']
                    } for e in t['exercises']]
                } for t in program['templates']]
            })
            parent = record(m.Program, program)
            for template in program['templates']:
                child = record(m.Template, template)
                for exercise in template['exercises']:
                    item = record(m.TemplateExercise, exercise)
                    for position, targets in enumerate(exercise['sets']):
                        PlannedSet.model_validate(targets)
                        catalog = db.get(m.Exercise, exercise['exercise_id'])
                        if catalog is None:
                            raise DomainError('Backup contains an unknown exercise reference')
                        validate_set(catalog.tracking_mode, targets)
                        item.sets.append(m.TemplateSet(position=position, targets=targets))
                    child.exercises.append(item)
                parent.templates.append(child)
            db.add(parent)
        db.flush()
        for workout in values['workouts']:
            parent = record(m.Workout, workout)
            for exercise in workout['exercises']:
                child = record(m.SessionExercise, exercise)
                for item in exercise['sets']:
                    SetValues.model_validate({
                        k: v
                        for k, v in item.items() if k in dict(SetValues.model_fields)
                    })
                    validate_set(exercise['tracking_mode'], item, item['completed'])
                    child.sets.append(record(m.WorkoutSet, item))
                parent.exercises.append(child)
            db.add(parent)
        for entry in values['measurements']:
            MeasurementInput.model_validate({
                k: v
                for k, v in entry.items() if k in dict(MeasurementInput.model_fields)
            })
        for entry in values['goals']:
            GoalInput.model_validate({
                k: v
                for k, v in entry.items() if k in dict(GoalInput.model_fields)
            })
        for key, model in [('measurements', m.Measurement), ('goals', m.Goal),
                           ('archive', m.Archive), ('plan_slots', m.PlanSlot),
                           ('frequency_targets', m.FrequencyTarget)]:
            for entry in values[key]:
                db.add(record(model, entry))
        db.flush()
        counts = {
            key: len(values[key])
            for key in ('programs', 'workouts', 'measurements', 'goals', 'archive', 'plan_slots')
        }
        if not apply:
            savepoint.rollback()
    return {'dry_run': not apply, 'counts': counts}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('backup', type=Path)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    if args.backup.stat().st_size > 50_000_000:
        raise SystemExit('Backup exceeds the 50 MB local recovery limit')
    payload = json.loads(args.backup.read_text(encoding='utf-8'))
    with SessionLocal() as db, db.begin():
        result = restore_backup(db, payload, args.apply)
    print(json.dumps(result))


if __name__ == '__main__':
    main()
