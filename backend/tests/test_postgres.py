import os
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.engine import make_url

from app import models as m
from app.core.database import SessionLocal, engine
from app.main import app
from app.modules import analytics, service


@pytest.fixture(autouse=True)
def isolated_database():
    url = os.getenv('TEST_DATABASE_URL')
    if not url:
        pytest.skip('Set TEST_DATABASE_URL to an isolated PostgreSQL database')
    name = make_url(url).database or ''
    if not name.startswith('fitness_') or not name.endswith('_test'):
        pytest.fail('Integration database must be named fitness_*_test')
    with engine.begin() as connection:
        connection.execute(text('DROP SCHEMA IF EXISTS fitness CASCADE'))
    command.upgrade(Config('alembic.ini'), 'head')
    with SessionLocal.begin() as db:
        service.seed(db)
        service.seed(db)
    yield


@pytest.fixture
def client():
    with TestClient(app) as value:
        yield value


def start(client, template=None):
    payload = {'client_request_id': str(uuid4()), 'mode': 'TEMPLATE' if template else 'FREE'}
    if template:
        payload['template_id'] = template
    response = client.post('/api/v1/workouts', json=payload)
    assert response.status_code == 201, response.text
    return response.json(), payload


def add_exercise(client, workout, exercise_id):
    body = {
        'expected_version': workout['version'],
        'client_request_id': str(uuid4()),
        'id': str(uuid4()),
        'exercise_id': exercise_id
    }
    response = client.post(f"/api/v1/workouts/{workout['id']}/exercises", json=body)
    assert response.status_code == 201, response.text
    return response.json()


def save(client, workout, values):
    item = workout['exercises'][0]['sets'][0]
    body = {
        'client_request_id': str(uuid4()),
        'expected_version': item['version'],
        'set_type': 'NORMAL',
        'completed': True,
        **values
    }
    path = f"/api/v1/workouts/{workout['id']}/sets/{item['id']}"
    response = client.patch(path, json=body)
    assert response.status_code == 200, response.text
    assert client.patch(path, json=body).status_code == 200
    stale = {**body, 'client_request_id': str(uuid4()), 'reps': 12}
    assert client.patch(path, json=stale).status_code in (409, 422)
    return response.json()


def test_seed_profile_routes_and_snapshot_workflow(client):
    assert client.get('/api/v1/profile').json()['onboarding_completed'] is False
    with SessionLocal() as db:
        assert len(db.scalars(select(m.Profile)).all()) == 1
        assert len(db.scalars(select(m.Exercise)).all()) == 15
    assert client.get('/api/v1/unknown').status_code == 404
    assert client.get('/assets/missing.js').status_code == 404
    exercises = client.get('/api/v1/exercises?limit=100').json()['items']
    bench = next(e for e in exercises if e['name'] == 'Bench press')
    assert client.delete('/api/v1/exercises/' + bench['id']).status_code == 400
    program = client.post('/api/v1/programs',
                          json={
                              'name':
                              'Strength',
                              'mode':
                              'ROTATION',
                              'templates': [{
                                  'name':
                                  'A',
                                  'weekdays': [],
                                  'exercises': [{
                                      'exercise_id':
                                      bench['id'],
                                      'sets': [{
                                          'external_load_kg': 60,
                                          'reps': 8,
                                          'reps_min': 8,
                                          'reps_max': 10
                                      }]
                                  }]
                              }]
                          })
    assert program.status_code == 201, program.text
    program = program.json()
    assert client.post(f"/api/v1/programs/{program['id']}/activate").status_code == 200
    workout, payload = start(client, program['templates'][0]['id'])
    assert client.post('/api/v1/workouts', json=payload).json()['id'] == workout['id']
    assert client.post('/api/v1/workouts', json={
        'mode': 'FREE',
        'client_request_id': str(uuid4())
    }).status_code == 409
    assert workout['exercises'][0]['sets'][0]['completed'] is False
    workout = save(client, workout, {'external_load_kg': 60, 'reps': 10})
    finish = {
        'client_request_id': str(uuid4()),
        'expected_version': workout['version'],
        'status': 'COMPLETED'
    }
    path = f"/api/v1/workouts/{workout['id']}/finish"
    assert client.post(path, json=finish).status_code == 200
    assert client.post(path, json=finish).status_code == 200
    assert client.get(f"/api/v1/programs/{program['id']}").json()['rotation_cursor'] == 1
    clone = client.post(f"/api/v1/programs/{program['id']}/clone")
    assert clone.status_code == 201
    assert clone.json()['templates'][0]['id'] != program['templates'][0]['id']
    progress = client.get(
        f"/api/v1/analytics/progress?exercise_id={bench['id']}&metric=volume_kg").json()
    assert progress['points'][0]['value'] == 600
    assert client.get('/api/v1/exports/json').json()['schema_version'] == 1
    assert client.get('/api/v1/exports/csv?dataset=workouts').status_code == 200
    assert client.get(
        f"/api/v1/workouts/{workout['id']}").json()['exercises'][0]['name'] == 'Bench press'
    assert client.delete(f"/api/v1/workouts/{workout['id']}").status_code == 204
    assert client.get(f"/api/v1/analytics/progress?exercise_id={bench['id']}&metric=volume_kg"
                      ).json()['points'] == []


@pytest.mark.parametrize('mode,values', [
    ('WEIGHT_REPS', {
        'external_load_kg': 25,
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
        'duration_sec': 20
    }),
])
def test_all_modes_survive_new_connection_and_pause_resume(client, mode, values):
    exercises = client.get('/api/v1/exercises?limit=100').json()['items']
    exercise = next(e for e in exercises if e['tracking_mode'] == mode)
    workout, _ = start(client)
    workout = add_exercise(client, workout, exercise['id'])
    workout = save(client, workout, values)
    with TestClient(app) as second:
        restored = second.get('/api/v1/workouts/active').json()
        assert restored['exercises'][0]['sets'][0]['completed'] is True
    for action in ('pause', 'resume'):
        response = client.post(f"/api/v1/workouts/{workout['id']}/{action}",
                               json={
                                   'expected_version': workout['version'],
                                   'client_request_id': str(uuid4())
                               })
        assert response.status_code == 200, response.text
        workout = response.json()


def test_retention_boundary_idempotence_weighted_average_and_rollback(client):
    with SessionLocal.begin() as db:
        today = service.today(db)
        boundary = today - timedelta(days=89)
        for offset, value in [(-2, 80), (-1, 90), (0, 100)]:
            db.add(
                m.Measurement(activity_date=boundary + timedelta(days=offset),
                              timezone_snapshot='Asia/Jerusalem',
                              weight_kg=value))
        db.flush()
        before = analytics.monthly(db)
        dry = db.execute(text('SELECT fitness.archive_expired(true)')).scalar()
        assert dry['measurements'] == 2
    with engine.connect() as connection:
        transaction = connection.begin()
        connection.execute(text('SELECT fitness.archive_expired(false)'))
        transaction.rollback()
    with SessionLocal.begin() as db:
        assert len(db.scalars(select(m.Measurement)).all()) == 3
        db.execute(text('SELECT fitness.archive_expired(false)'))
        once = analytics.monthly(db)
        db.execute(text('SELECT fitness.archive_expired(false)'))
        twice = analytics.monthly(db)
        assert [(x['count'], x['total'], x['average'])
                for x in once] == [(x['count'], x['total'], x['average']) for x in twice]
        assert sum(x['total'] for x in before) == sum(x['total'] for x in once) == Decimal(270)
        assert len(db.scalars(select(m.Measurement)).all()) == 1


def test_measurements_goals_and_input_owner_restriction(client):
    with SessionLocal() as db:
        day = service.today(db).isoformat()
    response = client.post('/api/v1/measurements', json={'activity_date': day, 'weight_kg': 85})
    assert response.status_code == 201
    goal = client.post('/api/v1/goals',
                       json={
                           'name': 'Example',
                           'metric': 'weight_kg',
                           'direction': 'decrease',
                           'baseline_value': 90,
                           'target_value': 80,
                           'unit': 'kg',
                           'start_date': day
                       })
    assert goal.status_code == 201, goal.text
    assert goal.json()['progress_pct'] == 50
    rejected = client.post('/api/v1/measurements',
                           json={
                               'activity_date': day,
                               'weight_kg': 85,
                               'owner_id': str(uuid4())
                           })
    assert rejected.status_code == 422


def test_retention_failure_rolls_back_aggregation_and_details():
    with SessionLocal.begin() as db:
        db.add(
            m.Measurement(activity_date=service.today(db) - timedelta(days=100),
                          timezone_snapshot='Asia/Jerusalem',
                          weight_kg=80))
        db.execute(
            text("""CREATE FUNCTION fitness.fail_delete() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN RAISE EXCEPTION 'synthetic deletion failure'; END $$"""))
        db.execute(
            text('CREATE TRIGGER reject_delete BEFORE DELETE ON fitness.measurements '
                 'FOR EACH ROW EXECUTE FUNCTION fitness.fail_delete()'))
    with pytest.raises(Exception, match='synthetic deletion failure'), SessionLocal.begin() as db:
        db.execute(text('SELECT fitness.archive_expired(false)'))
    with SessionLocal() as db:
        assert len(db.scalars(select(m.Measurement)).all()) == 1
        assert len(db.scalars(select(m.Archive)).all()) == 0


def test_frequency_target_history_and_weekly_schedule_effective_dates(client):
    program = client.post('/api/v1/programs',
                          json={
                              'name': 'Rotation',
                              'mode': 'ROTATION',
                              'weekly_target': 3,
                              'templates': [{
                                  'name': 'A',
                                  'exercises': []
                              }]
                          }).json()
    assert client.post(f"/api/v1/programs/{program['id']}/activate").status_code == 200
    current = client.get(f"/api/v1/programs/{program['id']}").json()
    updated = client.patch(f"/api/v1/programs/{program['id']}",
                           json={
                               'name': 'Rotation',
                               'mode': 'ROTATION',
                               'weekly_target': 5,
                               'expected_version': current['version'],
                               'templates': [{
                                   'name': 'A',
                                   'exercises': []
                               }]
                           })
    assert updated.status_code == 200, updated.text
    with SessionLocal() as db:
        targets = db.scalars(select(m.FrequencyTarget).order_by(m.FrequencyTarget.start_date)).all()
        assert [t.weekly_target for t in targets] == [3, 5]
        assert targets[0].end_date == service.today(db)
        assert targets[1].start_date == service.today(db) + timedelta(days=1)
    program = client.post('/api/v1/programs',
                          json={
                              'name':
                              'Weekly',
                              'mode':
                              'WEEKLY',
                              'templates': [{
                                  'name': 'Today',
                                  'weekdays': list(range(7)),
                                  'exercises': []
                              }]
                          }).json()
    assert client.post(f"/api/v1/programs/{program['id']}/activate").status_code == 200
    with SessionLocal() as db:
        assert len(
            db.scalars(select(
                m.PlanSlot).where(m.PlanSlot.due_date == service.today(db))).all()) == 1
    current = client.get(f"/api/v1/programs/{program['id']}").json()
    edited = client.patch(f"/api/v1/programs/{program['id']}",
                          json={
                              'name':
                              'Weekly new',
                              'mode':
                              'WEEKLY',
                              'expected_version':
                              current['version'],
                              'templates': [{
                                  'name': 'Changed',
                                  'weekdays': list(range(7)),
                                  'exercises': []
                              }]
                          })
    assert edited.status_code == 200, edited.text
    client.get('/api/v1/programs/next-workout')
    with SessionLocal() as db:
        assert len(
            db.scalars(select(
                m.PlanSlot).where(m.PlanSlot.due_date == service.today(db))).all()) == 1


def test_admin_recovery_is_validated_dry_run_and_rejects_duplicate_import(client):
    from app.modules.exports import backup
    from app.restore import restore_backup
    with SessionLocal.begin() as db:
        db.add(
            m.Measurement(activity_date=service.today(db),
                          timezone_snapshot='Asia/Jerusalem',
                          weight_kg=85))
        db.flush()
        payload = backup(db)
        db.query(m.Measurement).delete()
    with SessionLocal.begin() as db:
        assert restore_backup(db, payload)['dry_run'] is True
        assert db.scalars(select(m.Measurement)).all() == []
        restore_backup(db, payload, apply=True)
    with SessionLocal() as db:
        assert len(db.scalars(select(m.Measurement)).all()) == 1
        with pytest.raises(Exception, match='fresh'):
            restore_backup(db, payload, apply=True)


def test_configured_development_origin_is_allowed_and_untrusted_origin_is_rejected(
        client, monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, 'frontend_origin', 'http://127.0.0.1:5184')
    profile = {
        'display_name': 'Demo',
        'timezone': 'Asia/Jerusalem',
        'theme': 'dark',
        'language': 'en'
    }
    accepted = client.post('/api/v1/onboarding/complete',
                           json=profile,
                           headers={'Origin': 'http://127.0.0.1:5184'})
    assert accepted.status_code == 200
    rejected = client.patch('/api/v1/profile',
                            json={
                                **profile, 'display_name': 'Changed'
                            },
                            headers={'Origin': 'https://untrusted.example'})
    assert rejected.status_code == 403
    assert client.get('/api/v1/profile').json()['display_name'] == 'Demo'


def test_public_samples_allow_only_reader_selects():
    # The fixture database is disposable. Roll back the role and schema together.
    script = (Path(__file__).parents[1] / 'demo.sql').read_text(encoding='utf-8')
    script = script.replace('fitness_demo_reader', 'fitness_test_reader')
    with engine.connect() as connection:
        connection.exec_driver_sql(script.split('BEGIN;', 1)[1].split('COMMIT;', 1)[0])
        connection.execute(text('SET LOCAL ROLE fitness_test_reader'))
        assert not connection.scalar(
            text("SELECT has_table_privilege('fitness_demo.samples', 'UPDATE')"))
        assert not connection.scalar(text("SELECT has_schema_privilege('fitness', 'USAGE')"))
        assert connection.scalar(text('SELECT count(*) FROM fitness_demo.samples')) == 24
