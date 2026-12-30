import logging
import time
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import IntegrityError, OperationalError

from app import demo
from app.core.config import settings
from app.core.errors import DomainError
from app.routes import router

app = FastAPI(title='Fitness Tracker', version='0.1.0')
app.include_router(demo.router if settings.public_demo else router)
logger = logging.getLogger('fitness.requests')


def error(request, code, message, status):
    return JSONResponse(
        {
            'code': code,
            'message': message,
            'request_id': getattr(request.state, 'request_id', '')
        },
        status_code=status)


@app.middleware('http')
async def request_context(request: Request, call_next):
    request.state.request_id = str(uuid4())
    start = time.monotonic()
    if settings.public_demo and request.method not in ("GET", "HEAD", "OPTIONS"):
        return error(request, "read_only", "This demo is read-only.", 403)
    if request.method in ('POST', 'PATCH', 'DELETE', 'PUT'):
        origin = request.headers.get('origin')
        allowed = {str(request.base_url).rstrip('/')}
        if settings.app_env == 'development':
            allowed.update({'http://localhost:5174', 'http://127.0.0.1:5174'})
            allowed.add(settings.frontend_origin)
        if origin and origin not in allowed:
            return error(request, 'origin_rejected', 'Use the application origin.', 403)
        length = request.headers.get('content-length', '0')
        if not length.isdigit() or int(length) > 1_000_000:
            return error(request, 'payload_too_large', 'Request is too large.', 413)
    response = await call_next(request)
    response.headers['X-Request-ID'] = request.state.request_id
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Referrer-Policy'] = 'same-origin'
    response.headers['X-Frame-Options'] = 'DENY'
    if request.url.path.startswith('/api/'):
        response.headers['Cache-Control'] = 'no-store'
    logger.info('request_id=%s method=%s status=%s duration_ms=%.1f', request.state.request_id,
                request.method, response.status_code, (time.monotonic() - start) * 1000)
    return response


@app.exception_handler(DomainError)
async def domain_error(request: Request, exc: DomainError):
    return error(request, exc.code, exc.message, exc.status)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    details = '; '.join('.'.join(str(v) for v in e['loc']) + ': ' + e['msg'] for e in exc.errors())
    return error(request, 'validation_error', details, 422)


@app.exception_handler(OperationalError)
async def database_error(request: Request, _exc: OperationalError):
    return error(request, 'database_unavailable', 'Database unavailable. Retry shortly.', 503)


@app.exception_handler(IntegrityError)
async def integrity_error(request: Request, _exc: IntegrityError):
    return error(request, 'conflict', 'Conflicting data. Reload before retrying.', 409)


if (settings.static_dir / 'assets').is_dir():
    app.mount('/assets', StaticFiles(directory=settings.static_dir / 'assets'), name='assets')


@app.get('/{path:path}', include_in_schema=False)
def frontend(path: str):
    if path == 'api' or path.startswith(('api/', 'assets/')) or Path(path).suffix:
        return JSONResponse({'code': 'not_found', 'message': 'Not found'}, status_code=404)
    index = settings.static_dir / 'index.html'
    if index.is_file():
        return FileResponse(index)
    return JSONResponse({'message': 'Frontend not built. Run npm run dev in frontend.'},
                        status_code=503)
