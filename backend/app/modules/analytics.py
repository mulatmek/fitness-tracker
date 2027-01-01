from collections import defaultdict
from datetime import timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import select, text

from app import models as m
from app.core.owner import OWNER_ID
from app.modules import service as s
from app.modules.domain import UNITS, goal_progress
from app.schemas import MEASUREMENT_FIELDS


def live_facts(db, days=90):
    if days is None:
        return db.execute(text('SELECT * FROM fitness.facts WHERE owner_id=:owner'), {
            'owner': OWNER_ID
        }).mappings().all()
    return db.execute(
        text('SELECT * FROM fitness.facts WHERE owner_id=:owner AND activity_date>=:start'), {
            'owner': OWNER_ID,
            'start': s.today(db) - timedelta(days=days - 1)
        }).mappings().all()


def monthly(db):
    result: dict[Any, Any] = {}
    for item in db.scalars(select(m.Archive).where(m.Archive.owner_id == OWNER_ID)):
        key = (item.month.isoformat(), item.scope, item.metric)
        result[key] = {**s.row(item), 'coverage': 'archived', 'month': item.month.isoformat()}
    for fact in live_facts(db, None):
        month = fact['activity_date'].replace(day=1).isoformat()
        key = (month, fact['scope'], fact['metric'])
        value = fact['value']
        if key not in result:
            result[key] = {
                'month': month,
                'scope': fact['scope'],
                'metric': fact['metric'],
                'count': 0,
                'total': Decimal(0),
                'minimum': value,
                'maximum': value,
                'first_value': value,
                'last_value': value,
                'first_at': fact['occurred_at'],
                'last_at': fact['occurred_at'],
                'best_at': fact['occurred_at'],
                'minimum_at': fact['occurred_at'],
                'coverage': 'live'
            }
        aggregate = result[key]
        if aggregate['coverage'] == 'archived':
            aggregate['coverage'] = 'archived+live'
        aggregate['count'] += 1
        aggregate['total'] += value
        if value > aggregate['maximum']:
            aggregate['maximum'], aggregate['best_at'] = value, fact['occurred_at']
        if value < aggregate['minimum']:
            aggregate['minimum'], aggregate['minimum_at'] = value, fact['occurred_at']
        if fact['occurred_at'] < aggregate['first_at']:
            aggregate['first_value'], aggregate['first_at'] = value, fact['occurred_at']
        if fact['occurred_at'] >= aggregate['last_at']:
            aggregate['last_value'], aggregate['last_at'] = value, fact['occurred_at']
    return [{
        **value, 'average': value['total'] / value['count']
    } for _, value in sorted(result.items())]


def records(db):
    result: dict[Any, Any] = {}
    for item in monthly(db):
        if not item['scope'].startswith('exercise:') or item['metric'] in ('work_sets',
                                                                           'volume_kg'):
            continue
        key = (item['scope'], item['metric'])
        lower = item['metric'] in ('assistance_kg', 'pace_min_km')
        value = item['minimum'] if lower else item['maximum']
        if key not in result or (value < result[key]['value']
                                 if lower else value > result[key]['value']):
            result[key] = {
                'scope': item['scope'],
                'metric': item['metric'],
                'value': value,
                'unit': UNITS.get(item['metric'], ''),
                'coverage': item['coverage'],
                'date': item['minimum_at'] if lower else item['best_at']
            }
    return list(result.values())


def progress(db, exercise_id, metric, days):
    scope_prefix = f'exercise:{exercise_id}:'
    points: dict[str, list[Decimal]] = defaultdict(list)
    previous: dict[str, list[Decimal]] = defaultdict(list)
    boundary = s.today(db) - timedelta(days=days - 1)
    for fact in live_facts(db, min(90, days * 2)):
        if fact['scope'].startswith(scope_prefix) and fact['metric'] == metric:
            target = points if fact['activity_date'] >= boundary else previous
            target[fact['activity_date'].isoformat()].append(fact['value'])
    lower = metric in ('assistance_kg', 'pace_min_km')
    additive = metric in ('volume_kg', 'distance_km', 'work_sets')

    def series(data):
        return [{
            'date': day,
            'value': sum(vals) if additive else min(vals) if lower else max(vals),
            'sample_count': len(vals)
        } for day, vals in sorted(data.items())]

    return {
        'metric': metric,
        'unit': UNITS.get(metric, ''),
        'timezone': s.profile(db).timezone,
        'granularity': 'day',
        'points': series(points),
        'previous_points': series(previous),
        'coverage': {
            'from': max(s.cutoff(db), boundary),
            'to': s.today(db),
            'detail_days': 90,
            'missing_values': 'omitted'
        }
    }


def adherence(db, days=30):
    facts = live_facts(db, days)
    expected = sum(f['value'] for f in facts if f['metric'] == 'expected_workouts')
    completed = sum(f['value'] for f in facts if f['metric'] == 'fulfilled_workouts')
    total = sum(f['value'] for f in facts if f['metric'] == 'completed_sessions')
    return {
        'expected': expected or None,
        'completed': completed,
        'percentage': min(100, float(completed / expected * 100)) if expected else None,
        'extra_workouts': max(0, total - completed)
    }


def goal_view(db, goal):
    observed = None
    if goal.metric in MEASUREMENT_FIELDS:
        values = [f for f in live_facts(db) if f['scope'] == 'body' and f['metric'] == goal.metric]
        if values:
            observed = max(values, key=lambda f: f['occurred_at'])['value']
        else:
            values = [a for a in monthly(db) if a['scope'] == 'body' and a['metric'] == goal.metric]
            if values:
                observed = max(values, key=lambda a: a['last_at'])['last_value']
    elif goal.metric == 'workouts_per_week':
        observed = Decimal(
            sum(1 for w in db.scalars(
                select(m.Workout).where(
                    m.Workout.owner_id == OWNER_ID, m.Workout.state.in_((
                        'COMPLETED',
                        'PARTIAL')), m.Workout.activity_date >= s.today(db) - timedelta(days=6)))))
    else:
        candidates = [
            r for r in monthly(db) if r['scope'].startswith(f'exercise:{goal.exercise_id}:')
            and r['metric'] == goal.metric and r['last_at'].date() >= goal.start_date
        ]
        if candidates:
            observed = max(candidates, key=lambda r: r['last_at'])['last_value']
    percentage = goal_progress(goal.baseline_value, goal.target_value, observed)
    if percentage == 100 and goal.achieved_at is None:
        goal.achieved_at = m.now()
    return {
        **s.row(goal), 'observed_value': observed,
        'progress_pct': percentage,
        'currently_achieved': percentage == 100
    }


def dashboard(db):
    facts = live_facts(db, 7)
    sums: dict[str, Decimal] = defaultdict(Decimal)
    for fact in facts:
        if fact['scope'] == 'training':
            sums[fact['metric']] += fact['value']
    return {
        'week':
        dict(sums),
        'next_workout':
        s.next_workout(db),
        'adherence':
        adherence(db, 7),
        'records':
        records(db)[:6],
        'latest_measurement':
        next(
            iter(
                db.scalars(
                    select(m.Measurement).where(m.Measurement.owner_id == OWNER_ID).order_by(
                        m.Measurement.measured_at.desc()).limit(1))), None)
    }
