CREATE TABLE IF NOT EXISTS raw_api_responses (
    raw_id BIGSERIAL PRIMARY KEY,
    source_name TEXT NOT NULL,
    city TEXT NOT NULL,
    fetched_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    payload JSONB NOT NULL
);

CREATE TABLE IF NOT EXISTS weather_forecasts (
    forecast_id BIGSERIAL PRIMARY KEY,
    city TEXT NOT NULL,
    country TEXT NOT NULL,
    latitude DOUBLE PRECISION,
    longitude DOUBLE PRECISION,
    forecast_time TIMESTAMPTZ NOT NULL,
    temperature_c DOUBLE PRECISION,
    relative_humidity_pct INTEGER,
    precipitation_mm DOUBLE PRECISION,
    wind_speed_kmh DOUBLE PRECISION,
    weather_code INTEGER,
    ingested_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_city_forecast_time UNIQUE (city, forecast_time),
    CONSTRAINT chk_humidity CHECK (relative_humidity_pct IS NULL OR (relative_humidity_pct >= 0 AND relative_humidity_pct <= 100)),
    CONSTRAINT chk_precipitation CHECK (precipitation_mm IS NULL OR precipitation_mm >= 0),
    CONSTRAINT chk_wind CHECK (wind_speed_kmh IS NULL OR wind_speed_kmh >= 0)
);

CREATE INDEX IF NOT EXISTS idx_weather_city_time ON weather_forecasts (city, forecast_time);

CREATE TABLE IF NOT EXISTS pipeline_runs (
    run_id UUID PRIMARY KEY,
    started_at TIMESTAMPTZ NOT NULL,
    finished_at TIMESTAMPTZ,
    status TEXT NOT NULL,
    cities_processed INTEGER NOT NULL DEFAULT 0,
    records_extracted INTEGER NOT NULL DEFAULT 0,
    records_loaded INTEGER NOT NULL DEFAULT 0,
    duration_seconds DOUBLE PRECISION,
    error_message TEXT
);
