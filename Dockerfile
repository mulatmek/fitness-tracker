FROM node:22-alpine AS frontend
WORKDIR /src
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM ghcr.io/astral-sh/uv:0.11.14 AS uv
FROM python:3.12-slim AS runtime
COPY --from=uv /uv /usr/local/bin/uv
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_LINK_MODE=copy
WORKDIR /app/backend
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --locked --no-dev
COPY backend/ ./
COPY --from=frontend /src/dist /app/static
RUN useradd --create-home fitness && chown -R fitness:fitness /app
USER fitness
ENV STATIC_DIR=/app/static APP_ENV=production
EXPOSE 8001
CMD ["sh", "-c", "uv run --no-dev --locked uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8001}"]
