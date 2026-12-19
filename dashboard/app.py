import os
from datetime import datetime

import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st

st.set_page_config(page_title="WeatherPulse", page_icon="", layout="wide")

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
AIR_QUALITY_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"

WEATHER_CODES = {
    0: ("Clear sky", "☀️"),
    1: ("Mainly clear", "🌤️"),
    2: ("Partly cloudy", "⛅"),
    3: ("Overcast", "☁️"),
    45: ("Fog", "🌫️"),
    48: ("Depositing rime fog", "🌫️"),
    51: ("Light drizzle", "🌦️"),
    53: ("Moderate drizzle", "🌦️"),
    55: ("Dense drizzle", "🌦️"),
    61: ("Light rain", "🌧️"),
    63: ("Moderate rain", "🌧️"),
    65: ("Heavy rain", "🌧️"),
    71: ("Light snow", "🌨️"),
    73: ("Moderate snow", "🌨️"),
    75: ("Heavy snow", "🌨️"),
    80: ("Rain showers", "🌦️"),
    81: ("Rain showers", "🌦️"),
    82: ("Heavy rain showers", "🌧️"),
    95: ("Thunderstorm", "⛈️"),
    96: ("Thunderstorm with hail", "⛈️"),
    99: ("Thunderstorm with hail", "⛈️"),
}


@st.cache_data(ttl=600)
def geocode_city(city_name: str):
    response = requests.get(
        GEOCODING_URL,
        params={"name": city_name, "count": 1, "language": "en", "format": "json"},
        timeout=30,
    )
    response.raise_for_status()
    results = response.json().get("results", [])
    return results[0] if results else None


@st.cache_data(ttl=300)
def fetch_weather(latitude: float, longitude: float):
    response = requests.get(
        FORECAST_URL,
        params={
            "latitude": latitude,
            "longitude": longitude,
            "current": "temperature_2m,relative_humidity_2m,apparent_temperature,is_day,precipitation,rain,weather_code,wind_speed_10m,wind_gusts_10m,cloud_cover,surface_pressure,dew_point_2m",
            "hourly": "temperature_2m,relative_humidity_2m,precipitation_probability,precipitation,weather_code,wind_speed_10m,wind_gusts_10m,uv_index,visibility,cloud_cover",
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max,precipitation_sum,sunrise,sunset,uv_index_max",
            "timezone": "auto",
            "forecast_days": 7,
        },
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


@st.cache_data(ttl=600)
def fetch_air_quality(latitude: float, longitude: float):
    response = requests.get(
        AIR_QUALITY_URL,
        params={
            "latitude": latitude,
            "longitude": longitude,
            "current": "us_aqi,pm2_5,pm10,carbon_monoxide,nitrogen_dioxide,ozone",
            "timezone": "auto",
        },
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


def format_time(value: str, include_date: bool = True):
    dt = datetime.fromisoformat(value)
    return dt.strftime("%d %b, %I:%M %p" if include_date else "%I:%M %p")


st.markdown("""
<style>
.block-container { max-width: 1180px; padding-top: 2rem; }
.weather-card { background: #f7f8fa; border: 1px solid #e4e7ec; border-radius: 10px; padding: 22px; }
.metric-card { background: white; border: 1px solid #e4e7ec; border-radius: 8px; padding: 18px; min-height: 112px; }
.metric-card h4 { color: #667085; font-size: 14px; margin: 0 0 8px 0; }
.metric-card p { color: #101828; font-size: 24px; font-weight: 700; margin: 0; }
.location-title { font-size: 32px; font-weight: 750; margin: 0; }
.local-time { color: #667085; font-size: 15px; }
.temperature { font-size: 64px; line-height: 1; font-weight: 750; }
.condition { color: #667085; font-size: 18px; }
</style>
""", unsafe_allow_html=True)

header_left, header_right = st.columns([3, 1])
with header_left:
    st.markdown("## WeatherPulse")
with header_right:
    if st.button("Refresh", use_container_width=True):
        st.cache_data.clear()

search_col, button_col = st.columns([5, 1])
with search_col:
    city_name = st.text_input("City", placeholder="Enter city name", label_visibility="collapsed")
with button_col:
    search = st.button("Search", type="primary", use_container_width=True)

if "selected_city" not in st.session_state:
    st.session_state.selected_city = "Kolkata"

if search:
    if city_name.strip():
        st.session_state.selected_city = city_name.strip()
    else:
        st.warning("Please enter a city name.")

try:
    place = geocode_city(st.session_state.selected_city)
    if place is None:
        st.error(f"Could not find '{st.session_state.selected_city}'. Try another city name.")
        st.stop()

    weather = fetch_weather(place["latitude"], place["longitude"])
    air_quality = fetch_air_quality(place["latitude"], place["longitude"])
    current = weather["current"]
    timezone_name = weather.get("timezone_abbreviation", "Local")
    code = current.get("weather_code")
    condition, icon = WEATHER_CODES.get(code, ("Weather data available", "🌡️"))

    location = place["name"]
    country = place.get("country", "")
    admin = place.get("admin1", "")

    st.markdown("<div style='height: 8px'></div>", unsafe_allow_html=True)
    top_left, top_right = st.columns([2, 1])
    with top_left:
        st.markdown(f"<p class='location-title'>{location}", unsafe_allow_html=True)
        place_detail = ", ".join(part for part in (admin, country) if part)
        st.markdown(f"<span class='local-time'>{place_detail} · {timezone_name} · {format_time(current['time'])}</span></p>", unsafe_allow_html=True)
    with top_right:
        st.markdown(f"<div style='text-align:right'><span style='font-size:48px'>{icon}</span></div>", unsafe_allow_html=True)

    temp = current.get("temperature_2m")
    humidity = current.get("relative_humidity_2m")
    feels = current.get("apparent_temperature")
    wind = current.get("wind_speed_10m")
    gust = current.get("wind_gusts_10m")
    precipitation = current.get("precipitation")
    pressure = current.get("surface_pressure")
    cloud = current.get("cloud_cover")
    dew_point = current.get("dew_point_2m")

    metrics = [
        ("Temperature", f"{temp:.1f}°C" if temp is not None else "—"),
        ("Feels like", f"{feels:.1f}°C" if feels is not None else "—"),
        ("Humidity", f"{humidity}%" if humidity is not None else "—"),
        ("Wind", f"{wind:.1f} km/h" if wind is not None else "—"),
        ("Wind gust", f"{gust:.1f} km/h" if gust is not None else "—"),
        ("Precipitation", f"{precipitation:.1f} mm" if precipitation is not None else "—"),
        ("Pressure", f"{pressure:.0f} hPa" if pressure is not None else "—"),
        ("Cloud cover", f"{cloud}%" if cloud is not None else "—"),
    ]
    for row_index in range(2):
        metric_row = st.columns(4)
        for column_index, (label, value) in enumerate(metrics[row_index * 4:(row_index + 1) * 4]):
            with metric_row[column_index]:
                st.markdown(f"<div class='metric-card'><h4>{label}</h4><p>{value}</p></div>", unsafe_allow_html=True)

    dew_row = st.columns(4)
    with dew_row[0]:
        st.markdown(f"<div class='metric-card'><h4>Dew point</h4><p>{dew_point:.1f}°C</p></div>" if dew_point is not None else "<div class='metric-card'><h4>Dew point</h4><p>—</p></div>", unsafe_allow_html=True)

    st.markdown("<div style='height: 20px'></div>", unsafe_allow_html=True)
    forecast_tab, next_hours_tab, hourly_tab, air_quality_tab = st.tabs([
        "7-day forecast", "Next 12 hours", "Hourly prediction", "Air quality"
    ])

    daily = weather.get("daily", {})
    dates = daily.get("time", [])
    daily_max = daily.get("temperature_2m_max", [])
    daily_min = daily.get("temperature_2m_min", [])
    rain_probability = daily.get("precipitation_probability_max", [])
    precipitation_sum = daily.get("precipitation_sum", [])
    daily_uv = daily.get("uv_index_max", [])
    sunrise_values = daily.get("sunrise", [])
    sunset_values = daily.get("sunset", [])

    with forecast_tab:
        if dates:
            cols = st.columns(len(dates))
            for index, date in enumerate(dates):
                day_name = datetime.fromisoformat(date).strftime("%a")
                max_temp = daily_max[index] if index < len(daily_max) else None
                min_temp = daily_min[index] if index < len(daily_min) else None
                rain_chance = rain_probability[index] if index < len(rain_probability) else None
                rain_sum = precipitation_sum[index] if index < len(precipitation_sum) else None
                uv_value = daily_uv[index] if index < len(daily_uv) else None
                with cols[index]:
                    st.markdown(f"**{day_name}**")
                    st.markdown(f"### {max_temp:.0f}°" if max_temp is not None else "### —")
                    st.caption(f"{min_temp:.0f}° low" if min_temp is not None else "No data")
                    st.caption(f"Rain {rain_chance if rain_chance is not None else 0}%")
                    st.caption(f"{rain_sum:.1f} mm" if rain_sum is not None else "— mm")
                    st.caption(f"UV {uv_value:.1f}" if uv_value is not None else "UV —")
                    if index < len(sunrise_values):
                        st.caption(f"Rise {format_time(sunrise_values[index], False)}")
                    if index < len(sunset_values):
                        st.caption(f"Set {format_time(sunset_values[index], False)}")

    with next_hours_tab:
        hourly = weather.get("hourly", {})
        times = hourly.get("time", [])
        temperatures = hourly.get("temperature_2m", [])
        rain_probabilities = hourly.get("precipitation_probability", [])
        hourly_codes = hourly.get("weather_code", [])
        current_hour = datetime.fromisoformat(current["time"])
        future_indexes = [i for i, value in enumerate(times) if datetime.fromisoformat(value) > current_hour]

        if future_indexes:
            strip_columns = st.columns(min(12, len(future_indexes)))
            for column, hour_index in enumerate(future_indexes[:12]):
                forecast_time = datetime.fromisoformat(times[hour_index])
                hour_temp = temperatures[hour_index] if hour_index < len(temperatures) else None
                hour_rain = rain_probabilities[hour_index] if hour_index < len(rain_probabilities) else None
                hour_code = hourly_codes[hour_index] if hour_index < len(hourly_codes) else None
                _, hour_icon = WEATHER_CODES.get(hour_code, ("Weather data available", "🌡️"))
                with strip_columns[column]:
                    st.markdown(f"**{forecast_time.strftime('%I %p')}**")
                    st.markdown(f"## {hour_icon}")
                    st.caption(f"{hour_temp:.1f}°" if hour_temp is not None else "—")
                    st.caption(f"{hour_rain if hour_rain is not None else 0}% rain")

    with air_quality_tab:
        aq_current = air_quality.get("current", {})
        us_aqi = aq_current.get("us_aqi")
        pm25 = aq_current.get("pm2_5")
        pm10 = aq_current.get("pm10")
        co = aq_current.get("carbon_monoxide")
        no2 = aq_current.get("nitrogen_dioxide")
        ozone = aq_current.get("ozone")

        if us_aqi is not None:
            if us_aqi <= 50:
                aq_label, aq_color = "Good", "#16a34a"
            elif us_aqi <= 100:
                aq_label, aq_color = "Moderate", "#ca8a04"
            elif us_aqi <= 150:
                aq_label, aq_color = "Unhealthy for sensitive groups", "#ea580c"
            elif us_aqi <= 200:
                aq_label, aq_color = "Unhealthy", "#dc2626"
            else:
                aq_label, aq_color = "Very unhealthy", "#7e22ce"
        else:
            aq_label, aq_color = "No data", "#667085"

        st.markdown(f"<div class='metric-card'><h4>US AQI</h4><p style='color:{aq_color}'>{us_aqi if us_aqi is not None else '—'} · {aq_label}</p></div>", unsafe_allow_html=True)
        aq_columns = st.columns(5)
        pollutants = [
            ("PM2.5", pm25, "µg/m³"),
            ("PM10", pm10, "µg/m³"),
            ("Carbon monoxide", co, "µg/m³"),
            ("Nitrogen dioxide", no2, "µg/m³"),
            ("Ozone", ozone, "µg/m³"),
        ]
        for column, (label, value, unit) in zip(aq_columns, pollutants):
            with column:
                display = "—" if value is None else f"{value:.1f} {unit}"
                st.markdown(f"<div class='metric-card'><h4>{label}</h4><p>{display}</p></div>", unsafe_allow_html=True)

    with hourly_tab:
        hourly = weather.get("hourly", {})
        times = hourly.get("time", [])
        temperatures = hourly.get("temperature_2m", [])
        humidities = hourly.get("relative_humidity_2m", [])
        precipitation_values = hourly.get("precipitation", [])
        hourly_codes = hourly.get("weather_code", [])
        wind_values = hourly.get("wind_speed_10m", [])

        if times:
            hour_df = pd.DataFrame({
                "Time": [datetime.fromisoformat(t) for t in times],
                "Temperature (°C)": temperatures,
                "Humidity (%)": humidities,
            })

            prediction_options = list(range(1, 25))
            selected_hours = st.selectbox(
                "Weather prediction after",
                prediction_options,
                index=0,
                format_func=lambda hours: f"{hours} hour{'s' if hours != 1 else ''}",
            )

            current_hour = datetime.fromisoformat(current["time"])
            future_index = max(
                (i for i, forecast_time in enumerate(hour_df["Time"])
                 if forecast_time > current_hour),
                key=lambda i: -i,
                default=None,
            )
            prediction_index = None
            if future_index is not None:
                target_index = future_index + selected_hours - 1
                if target_index < len(hour_df):
                    prediction_index = target_index

            if prediction_index is not None:
                predicted_time = hour_df.iloc[prediction_index]["Time"]
                predicted_temp = temperatures[prediction_index] if prediction_index < len(temperatures) else None
                predicted_humidity = humidities[prediction_index] if prediction_index < len(humidities) else None
                predicted_rain = precipitation_values[prediction_index] if prediction_index < len(precipitation_values) else None
                predicted_wind = wind_values[prediction_index] if prediction_index < len(wind_values) else None
                predicted_code = hourly_codes[prediction_index] if prediction_index < len(hourly_codes) else None
                predicted_condition, predicted_icon = WEATHER_CODES.get(predicted_code, ("Weather data available", "🌡️"))

                st.markdown(f"#### Prediction for {format_time(predicted_time.isoformat())}")
                p1, p2, p3, p4 = st.columns(4)
                p1.metric("Condition", f"{predicted_icon} {predicted_condition}")
                p2.metric("Temperature", "—" if predicted_temp is None else f"{predicted_temp:.1f} °C")
                p3.metric("Humidity", "—" if predicted_humidity is None else f"{predicted_humidity}%")
                p4.metric("Wind", "—" if predicted_wind is None else f"{predicted_wind:.1f} km/h")

                st.caption("Expected precipitation: " + ("—" if predicted_rain is None else f"{predicted_rain:.1f} mm"))
            else:
                st.info("The selected hour is outside the available forecast range.")

            fig = go.Figure()
            fig.add_trace(go.Scatter(x=hour_df["Time"], y=hour_df["Temperature (°C)"], mode="lines+markers", name="Temperature", line=dict(color="#ef4444", width=3)))
            fig.update_layout(height=340, margin=dict(l=20, r=20, t=20, b=20), xaxis_title=None, yaxis_title="Temperature (°C)", hovermode="x unified")
            st.plotly_chart(fig, use_container_width=True)

except requests.RequestException as exc:
    st.error(f"Could not load live weather data: {exc}")

st.caption("Data source: Open-Meteo. Weather values update every few minutes.")
