import json
from sqlalchemy import text
from src.db import engine

INSERT_RAW_SQL = text("""
    INSERT INTO raw_api_responses (source_name, city, payload)
    VALUES (:source_name, :city, :payload)
""")

UPSERT_FORECAST_SQL = text("""
    INSERT INTO weather_forecasts (
        city, country, latitude, longitude, forecast_time,
        temperature_c, relative_humidity_pct, precipitation_mm,
        wind_speed_kmh, weather_code
    )
    VALUES (
        :city, :country, :latitude, :longitude, :forecast_time,
        :temperature_c, :relative_humidity_pct, :precipitation_mm,
        :wind_speed_kmh, :weather_code
    )
    ON CONFLICT (city, forecast_time) DO UPDATE SET
        country = EXCLUDED.country,
        latitude = EXCLUDED.latitude,
        longitude = EXCLUDED.longitude,
        temperature_c = EXCLUDED.temperature_c,
        relative_humidity_pct = EXCLUDED.relative_humidity_pct,
        precipitation_mm = EXCLUDED.precipitation_mm,
        wind_speed_kmh = EXCLUDED.wind_speed_kmh,
        weather_code = EXCLUDED.weather_code,
        ingested_at = CURRENT_TIMESTAMP
""")

def save_raw_response(city_name: str, payload: dict) -> None:
    with engine.begin() as conn:
        conn.execute(INSERT_RAW_SQL, {
            "source_name": "Open-Meteo Forecast API",
            "city": city_name,
            "payload": json.dumps(payload),
        })

def upsert_forecasts(rows: list[dict]) -> int:
    if not rows:
        return 0
    db_rows = rows
    if engine.dialect.name == "sqlite":
        db_rows = []
        for row in rows:
            db_row = row.copy()
            forecast_time = db_row["forecast_time"]
            db_row["forecast_time"] = (
                forecast_time.isoformat()
                if hasattr(forecast_time, "isoformat")
                else str(forecast_time)
            )
            db_rows.append(db_row)
    with engine.begin() as conn:
        conn.execute(UPSERT_FORECAST_SQL, db_rows)
    return len(db_rows)
