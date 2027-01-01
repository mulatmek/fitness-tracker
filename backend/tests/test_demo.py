from datetime import date
from importlib import reload

import pytest
from fastapi.testclient import TestClient

from app import demo, main
from app.core.config import settings
from app.core.database import get_db


@pytest.fixture
def public_client(monkeypatch):

    class Samples:

        def execute(self, statement):
            if str(statement) == 'SET TRANSACTION READ ONLY':
                return []
            assert 'FROM fitness_demo.samples' in str(statement)
            return [(1, 'Upper body', 'Bench press', 3, 8, 60), (1, 'Upper body', 'Row', 3, 10, 48),
                    (8, 'Upper body', 'Bench press', 3, 8, 58)]

    with monkeypatch.context() as patch:
        patch.setattr(settings, 'public_demo', True)
        reload(main)
        main.app.dependency_overrides[get_db] = Samples
        with TestClient(main.app) as client:
            yield client
    reload(main)


def test_demo_isolated_from_owner(public_client):
    assert public_client.get('/api/v1/profile').json()['demo']
    assert public_client.get('/api/v1/ready').status_code == 200
    assert public_client.get('/api/v1/exports/json').status_code == 404
    for method in ('POST', 'PUT', 'PATCH', 'DELETE'):
        assert public_client.request(method, '/api/v1/workouts/1/sets/1').status_code == 403


def test_demo_dates_roll_together(public_client):
    visits = iter([date(2026, 2, 28), date(2026, 3, 7)])
    main.app.dependency_overrides[demo.today] = lambda: next(visits)
    for expected in [['2026-02-27', '2026-02-20'], ['2026-03-06', '2026-02-27']]:
        items = public_client.get('/api/v1/workouts').json()['items']
        assert [item['date'] for item in items] == expected
        assert items[0]['volume'] == 2880
        assert len(items[0]['exercises']) == 2
