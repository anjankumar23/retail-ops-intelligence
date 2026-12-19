from datetime import datetime, timezone

HOURLY_FIELDS = {
    "temperature_2m": "temperature_c",
    "relative_humidity_2m": "relative_humidity_pct",
    "precipitation": "precipitation_mm",
    "wind_speed_10m": "wind_speed_kmh",
    "weather_code": "weather_code",
}

def _as_number(value, field_name):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field_name} must be numeric or null; got {value!r}")
    return value

def transform_forecast(city: dict, payload: dict) -> list[dict]:
    hourly = payload.get("hourly", {})
    times = hourly.get("time", [])
    if not times:
        raise ValueError(f"No hourly timestamps for {city['city']}")

    rows = []
    for index, timestamp in enumerate(times):
        parsed_time = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        if parsed_time.tzinfo is None:
            parsed_time = parsed_time.replace(tzinfo=timezone.utc)

        row = {
            "city": city["city"], "country": city["country"],
            "latitude": city["latitude"], "longitude": city["longitude"],
            "forecast_time": parsed_time,
        }
        for api_field, output_field in HOURLY_FIELDS.items():
            values = hourly.get(api_field, [])
            value = values[index] if index < len(values) else None
            row[output_field] = _as_number(value, api_field)

        humidity = row["relative_humidity_pct"]
        if humidity is not None and not 0 <= humidity <= 100:
            raise ValueError(f"Humidity out of range for {city['city']}: {humidity}")
        for field in ("precipitation_mm", "wind_speed_kmh"):
            value = row[field]
            if value is not None and value < 0:
                raise ValueError(f"{field} cannot be negative for {city['city']}")
        rows.append(row)

    unique = {(row["city"], row["forecast_time"]): row for row in rows}
    return list(unique.values())

def transform_batch(city_payloads: list[tuple[dict, dict]]) -> list[dict]:
    result = []
    for city, payload in city_payloads:
        result.extend(transform_forecast(city, payload))
    if not result:
        raise ValueError("Transformation produced an empty batch")
    return result
