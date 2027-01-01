import os
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel

load_dotenv(Path(__file__).resolve().parents[3] / '.env')


class Settings(BaseModel):
    database_url: str = os.getenv(
        'DATABASE_URL', 'postgresql+psycopg://fitness:fitness@localhost:5432/fitness').replace(
            'postgresql://', 'postgresql+psycopg://', 1)
    public_demo: bool = bool(os.getenv('RENDER')) or os.getenv('PUBLIC_DEMO', 'false') != 'false'
    app_env: str = os.getenv('APP_ENV', 'development')
    log_level: str = os.getenv('LOG_LEVEL', 'INFO')
    frontend_origin: str = os.getenv('FRONTEND_ORIGIN', 'http://127.0.0.1:5174')
    retention_enabled: bool = os.getenv('RETENTION_ENABLED', 'false').lower() == 'true'
    static_dir: Path = Path(
        os.getenv('STATIC_DIR', str(Path(__file__).resolve().parents[3] / 'frontend' / 'dist')))


settings = Settings()
