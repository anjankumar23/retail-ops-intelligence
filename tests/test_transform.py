import pytest
from src.transform import transform_forecast, transform_batch

CITY = {"city": "Test City", "country": "Test Country", "latitude": 1.0, "longitude": 2.0}
PAYLOAD = {
    "hourly": {
        "time": ["2026-01-01T00:00", "2026-01-01T01:00"],
        "temperature_2m": [20.5, 21.0],
        "relative_humidity_2m": [60, 62],
        "precipitation": [0.0, 0.2],
        "wind_speed_10m": [8.0, 9.0],
        "weather_code": [1, 2],
    }
}

def test_transform_creates_one_row_per_timestamp():
    rows = transform_forecast(CITY, PAYLOAD)
    assert len(rows) == 2
    assert rows[0]["city"] == "Test City"
    assert rows[0]["temperature_c"] == 20.5
    assert rows[0]["relative_humidity_pct"] == 60

def test_transform_rejects_invalid_humidity():
    bad = {"hourly": {**PAYLOAD["hourly"], "relative_humidity_2m": [120, 62]}}
    with pytest.raises(ValueError, match="Humidity out of range"):
        transform_forecast(CITY, bad)

def test_transform_batch_rejects_empty_input():
    with pytest.raises(ValueError, match="empty batch"):
        transform_batch([])
