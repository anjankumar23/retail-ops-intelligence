# WeatherPulse — End-to-End Data Engineering Pipeline

A portfolio-ready project that ingests hourly forecasts for five cities, stores raw API payloads, validates and transforms the data, loads analytics-ready records into PostgreSQL, and displays results in Streamlit.

## Skills demonstrated
- Python API ingestion and error handling
- PostgreSQL, SQL, JSONB, indexes and upserts
- Bronze/raw and analytics-ready data layers
- Data validation and idempotent loading
- Pipeline execution logging
- Docker Compose
- Unit testing with pytest
- Streamlit + Plotly dashboard

**Source:** Open-Meteo Forecast API (no API key required). This project processes forecasts, not historical observations.

## Architecture

```text
Open-Meteo API -> Python Extract -> PostgreSQL raw_api_responses (Bronze)
                                      |
                                      v
                              Transform + Validate
                                      |
                                      v
                         PostgreSQL weather_forecasts (Gold)
                                      |
                                      +--> pipeline_runs (monitoring)
                                      |
                                      v
                              Streamlit Dashboard
```

## Quick start (Docker Desktop recommended)

1. Install Docker Desktop and VS Code.
2. Extract this ZIP and open the project folder in VS Code.
3. Copy `.env.example` to `.env`:

Windows PowerShell:
```powershell
Copy-Item .env.example .env
```

Mac/Linux:
```bash
cp .env.example .env
```

4. Start PostgreSQL:
```bash
docker compose up -d db
```

5. Run the data pipeline:
```bash
docker compose run --rm pipeline
```

6. Start the dashboard:
```bash
docker compose up -d dashboard
```

7. Open `http://localhost:8501`.

To rerun ingestion, execute step 5 again, then press **Refresh data** in the dashboard.

Stop:
```bash
docker compose down
```

Delete the local database volume (permanently deletes stored project data):
```bash
docker compose down -v
```

## Run without Docker (optional)

Requires Python 3.11+ and a PostgreSQL server. Create a virtual environment, install `requirements.txt`, configure `.env`, then run:

```bash
python -m src.pipeline
streamlit run dashboard/app.py
```

On Windows, you can also double-click `run_app.bat`. It starts the dashboard at `http://127.0.0.1:8501` and opens the browser automatically.

## Tables

| Table | Purpose |
|---|---|
| `raw_api_responses` | Raw API JSON payloads with city and ingestion timestamp |
| `weather_forecasts` | One row per city and forecast timestamp |
| `pipeline_runs` | Status, duration, record counts and errors for each run |

`weather_forecasts` has a unique key on `(city, forecast_time)`. The loader uses `ON CONFLICT DO UPDATE`, so rerunning the pipeline does not create duplicate forecast rows.

## Data quality checks
1. Timestamps must exist and parse.
2. Numeric fields must be numeric or null.
3. Humidity must be between 0 and 100.
4. Precipitation and wind speed cannot be negative.
5. Empty batches fail instead of silently succeeding.
6. Duplicate city/timestamp rows are removed.

## Useful SQL

```sql
-- Average forecast temperature per city
SELECT city, ROUND(AVG(temperature_c)::numeric, 1) AS avg_temp_c
FROM weather_forecasts
GROUP BY city
ORDER BY avg_temp_c DESC;

-- Latest forecast per city
SELECT DISTINCT ON (city) city, forecast_time, temperature_c
FROM weather_forecasts
ORDER BY city, forecast_time DESC;

-- Recent pipeline runs
SELECT started_at, status, records_extracted, records_loaded, duration_seconds
FROM pipeline_runs
ORDER BY started_at DESC
LIMIT 10;
```

## Interview explanation

**Problem:** External APIs provide useful data, but applications need structured, validated, queryable data and a repeatable ingestion process.

**Solution:** I built a batch pipeline that fetches hourly forecasts for multiple cities, stores the original JSON payloads for traceability, transforms and validates records, and loads them into PostgreSQL with an idempotent upsert.

**Engineering decisions:** I separated extract/transform/load modules, preserved raw data for reprocessing, added validation before loading, used a unique key to prevent duplicates, and logged each pipeline run.

## Suggested next upgrades
- Apache Airflow for scheduling, retries and dependency management
- dbt for versioned SQL transformations and documentation
- Great Expectations or Soda for advanced data quality
- Kafka for streaming ingestion
- Cloud deployment and CI

## Notes
Forecast values may change as Open-Meteo updates its models. This is an educational portfolio project, not a production weather service. Never commit `.env` or credentials to GitHub.
