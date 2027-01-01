import csv
import io
import json
from typing import Any

from fastapi.encoders import jsonable_encoder
from sqlalchemy import select

from app import models as m
from app.core.errors import DomainError
from app.core.owner import OWNER_ID
from app.modules import analytics as a
from app.modules import service as s


def backup(db):
    models: list[tuple[str, Any]] = [("measurements", m.Measurement), ("goals", m.Goal),
                                     ("archive", m.Archive), ("plan_slots", m.PlanSlot),
                                     ("frequency_targets", m.FrequencyTarget)]
    # Owner lock also acquired by writes/retention: one consistent logical snapshot.
    programs = db.scalars(select(m.Program).where(m.Program.owner_id == OWNER_ID)).all()
    workouts = db.scalars(select(m.Workout).where(m.Workout.owner_id == OWNER_ID)).all()
    return jsonable_encoder({
        'schema_version':
        1,
        'exported_at':
        m.now(),
        'profile':
        s.row(s.profile(db)),
        'exercises': [
            s.row(e) for e in db.scalars(
                select(m.Exercise).where((m.Exercise.owner_id == OWNER_ID)
                                         | m.Exercise.owner_id.is_(None)))
        ],
        'programs': [s.program_view(p) for p in programs],
        'workouts': [s.workout_view(w) for w in workouts],
        **{
            key: [s.row(v) for v in db.scalars(select(model).where(model.owner_id == OWNER_ID))]
            for key, model in models
        }, 'detail_cutoff':
        s.cutoff(db),
        'notice':
        'Expired raw details cannot be recovered from summaries.'
    })


def safe_cell(value):
    if isinstance(value, (dict, list)):
        value = json.dumps(value, ensure_ascii=False, default=str)
    if isinstance(value, str) and value.lstrip().startswith(('=', '+', '-', '@', '\t', '\r')):
        return "'" + value
    return value


def csv_export(db, dataset, start=None, end=None):
    if dataset == 'workouts':
        rows = []
        for workout in db.scalars(select(m.Workout).where(m.Workout.owner_id == OWNER_ID)):
            if (start and workout.activity_date < start) or (end and workout.activity_date > end):
                continue
            for exercise in workout.exercises:
                for item in exercise.sets:
                    rows.append({
                        'session_id': workout.id,
                        'date': workout.activity_date,
                        'status': workout.state,
                        'exercise_id': exercise.exercise_id,
                        'exercise': exercise.name,
                        'tracking_mode': exercise.tracking_mode,
                        **s.row(item)
                    })
    elif dataset == 'monthly':
        rows = a.monthly(db)
    elif dataset == 'records':
        rows = a.records(db)
    elif dataset in ('measurements', 'goals'):
        model = m.Measurement if dataset == 'measurements' else m.Goal
        rows = [s.row(v) for v in db.scalars(select(model).where(model.owner_id == OWNER_ID))]
        if dataset == 'measurements':
            rows = [
                r for r in rows if (not start or r['activity_date'] >= start) and (
                    not end or r['activity_date'] <= end)
            ]
    else:
        raise DomainError('Unknown export dataset', 422)
    stream = io.StringIO()
    keys = list(dict.fromkeys(key for item in rows for key in item)) or ['no_data']
    writer = csv.DictWriter(stream, fieldnames=keys)
    writer.writeheader()
    for item in rows:
        writer.writerow({key: safe_cell(value) for key, value in item.items()})
    return '\ufeff' + stream.getvalue()
