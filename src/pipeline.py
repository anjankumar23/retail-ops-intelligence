import logging
import time
import uuid
from datetime import datetime, timezone
from sqlalchemy import text
from src.config import CITIES
from src.db import engine, ensure_schema
from src.extract import fetch_city_forecast
from src.transform import transform_batch
from src.load import save_raw_response, upsert_forecasts

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger("weatherpulse")

def run_pipeline() -> dict:
    run_id = uuid.uuid4()
    started_at = datetime.now(timezone.utc)
    db_run_id = str(run_id)
    db_started_at = started_at.isoformat() if engine.dialect.name == "sqlite" else started_at
    clock_start = time.perf_counter()
    extracted = 0
    loaded = 0
    city_payloads = []

    ensure_schema()
    with engine.begin() as conn:
        conn.execute(text("""
            INSERT INTO pipeline_runs (run_id, started_at, status)
            VALUES (:run_id, :started_at, 'RUNNING')
        """), {"run_id": db_run_id, "started_at": db_started_at})

    try:
        for city in CITIES:
            logger.info("Fetching forecast for %s", city["city"])
            payload = fetch_city_forecast(city)
            save_raw_response(city["city"], payload)
            city_payloads.append((city, payload))
            extracted += len(payload["hourly"]["time"])

        rows = transform_batch(city_payloads)
        loaded = upsert_forecasts(rows)
        duration = round(time.perf_counter() - clock_start, 2)

        with engine.begin() as conn:
            conn.execute(text("""
                UPDATE pipeline_runs
                SET finished_at=:finished_at, status='SUCCESS',
                    cities_processed=:cities, records_extracted=:extracted,
                    records_loaded=:loaded, duration_seconds=:duration
                WHERE run_id=:run_id
            """), {
                "finished_at": datetime.now(timezone.utc).isoformat() if engine.dialect.name == "sqlite" else datetime.now(timezone.utc),
                "cities": len(CITIES),
                "extracted": extracted, "loaded": loaded,
                "duration": duration, "run_id": db_run_id,
            })

        result = {
            "run_id": str(run_id), "status": "SUCCESS",
            "cities_processed": len(CITIES), "records_extracted": extracted,
            "records_loaded": loaded, "duration_seconds": duration,
        }
        logger.info("Pipeline completed: %s", result)
        return result

    except Exception as exc:
        duration = round(time.perf_counter() - clock_start, 2)
        with engine.begin() as conn:
            conn.execute(text("""
                UPDATE pipeline_runs
                SET finished_at=:finished_at, status='FAILED',
                    cities_processed=:cities, records_extracted=:extracted,
                    records_loaded=:loaded, duration_seconds=:duration,
                    error_message=:error
                WHERE run_id=:run_id
            """), {
                "finished_at": datetime.now(timezone.utc).isoformat() if engine.dialect.name == "sqlite" else datetime.now(timezone.utc),
                "cities": len(city_payloads),
                "extracted": extracted, "loaded": loaded, "duration": duration,
                "error": str(exc)[:2000], "run_id": db_run_id,
            })
        logger.exception("Pipeline failed")
        raise

if __name__ == "__main__":
    run_pipeline()
