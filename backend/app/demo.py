"""Public demo. Never register owner routes or read the personal tracker schema."""
from datetime import UTC, date, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.database import get_db

router = APIRouter(prefix='/api/v1')
DB = Annotated[Session, Depends(get_db)]


def today():
    return datetime.now(UTC).date()


@router.get('/health')
def health():
    return {'status': 'ok'}


@router.get('/profile')
def profile():
    return {'demo': True, 'language': 'en', 'theme': 'dark', 'timezone': 'UTC'}


@router.get('/workouts')
def workouts(db: DB, visit: Annotated[date, Depends(today)]):
    db.execute(text('SET TRANSACTION READ ONLY'))
    rows = db.execute(
        text("""
        SELECT days_ago, session_name, exercise, sets, reps, kg
        FROM fitness_demo.samples ORDER BY days_ago, exercise
    """))
    sessions: dict[int, dict] = {}
    for age, name, exercise, sets, reps, kg in rows:
        session = sessions.setdefault(age, {
            'date': visit - timedelta(days=age),
            'name': name,
            'exercises': [],
            'volume': 0
        })
        session['exercises'].append({'name': exercise, 'sets': sets, 'reps': reps, 'kg': kg})
        session['volume'] += sets * reps * kg
    if not sessions:
        raise HTTPException(status_code=503, detail='Demo data unavailable')
    return {'today': visit, 'items': list(sessions.values())}


@router.get('/ready')
def ready(db: DB, visit: Annotated[date, Depends(today)]):
    workouts(db, visit)
    return {'status': 'ready'}
