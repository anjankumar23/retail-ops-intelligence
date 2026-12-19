from sqlalchemy import create_engine, text
from src.config import DATABASE_URL

engine = create_engine(DATABASE_URL, pool_pre_ping=True, future=True)

def ensure_schema() -> None:
    if engine.dialect.name == "sqlite":
        statements = [
            """
            CREATE TABLE IF NOT EXISTS raw_api_responses (
                raw_id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_name TEXT NOT NULL,
                city TEXT NOT NULL,
                fetched_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                payload TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS weather_forecasts (
                forecast_id INTEGER PRIMARY KEY AUTOINCREMENT,
                city TEXT NOT NULL,
                country TEXT NOT NULL,
                latitude REAL,
                longitude REAL,
                forecast_time TEXT NOT NULL,
                temperature_c REAL,
                relative_humidity_pct INTEGER,
                precipitation_mm REAL,
                wind_speed_kmh REAL,
                weather_code INTEGER,
                ingested_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                CONSTRAINT uq_city_forecast_time UNIQUE (city, forecast_time),
                CONSTRAINT chk_humidity CHECK (relative_humidity_pct IS NULL OR (relative_humidity_pct >= 0 AND relative_humidity_pct <= 100)),
                CONSTRAINT chk_precipitation CHECK (precipitation_mm IS NULL OR precipitation_mm >= 0),
                CONSTRAINT chk_wind CHECK (wind_speed_kmh IS NULL OR wind_speed_kmh >= 0)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS pipeline_runs (
                run_id TEXT PRIMARY KEY,
                started_at TEXT NOT NULL,
                finished_at TEXT,
                status TEXT NOT NULL,
                cities_processed INTEGER NOT NULL DEFAULT 0,
                records_extracted INTEGER NOT NULL DEFAULT 0,
                records_loaded INTEGER NOT NULL DEFAULT 0,
                duration_seconds REAL,
                error_message TEXT
            )
            """,
        ]
    else:
        statements = [
            """
            CREATE TABLE IF NOT EXISTS raw_api_responses (
                raw_id BIGSERIAL PRIMARY KEY, source_name TEXT NOT NULL,
                city TEXT NOT NULL, fetched_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                payload JSONB NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS weather_forecasts (
                forecast_id BIGSERIAL PRIMARY KEY, city TEXT NOT NULL,
                country TEXT NOT NULL, latitude DOUBLE PRECISION, longitude DOUBLE PRECISION,
                forecast_time TIMESTAMPTZ NOT NULL, temperature_c DOUBLE PRECISION,
                relative_humidity_pct INTEGER, precipitation_mm DOUBLE PRECISION,
                wind_speed_kmh DOUBLE PRECISION, weather_code INTEGER,
                ingested_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                CONSTRAINT uq_city_forecast_time UNIQUE (city, forecast_time)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS pipeline_runs (
                run_id UUID PRIMARY KEY, started_at TIMESTAMPTZ NOT NULL,
                finished_at TIMESTAMPTZ, status TEXT NOT NULL,
                cities_processed INTEGER NOT NULL DEFAULT 0,
                records_extracted INTEGER NOT NULL DEFAULT 0,
                records_loaded INTEGER NOT NULL DEFAULT 0,
                duration_seconds DOUBLE PRECISION, error_message TEXT
            )
            """,
        ]
    with engine.begin() as conn:
        for statement in statements:
            conn.execute(text(statement))
