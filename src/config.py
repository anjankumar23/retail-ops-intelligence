import os
from dotenv import load_dotenv

load_dotenv()

CITIES = [
    {"city": "Kolkata", "country": "India", "latitude": 22.5726, "longitude": 88.3639},
    {"city": "Patna", "country": "India", "latitude": 25.5941, "longitude": 85.1376},
    {"city": "Delhi", "country": "India", "latitude": 28.6139, "longitude": 77.2090},
    {"city": "Mumbai", "country": "India", "latitude": 19.0760, "longitude": 72.8777},
    {"city": "Bengaluru", "country": "India", "latitude": 12.9716, "longitude": 77.5946},
    {"city": "Chennai", "country": "India", "latitude": 13.0827, "longitude": 80.2707},
]

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:///weatherpulse.db",
)
FORECAST_DAYS = int(os.getenv("FORECAST_DAYS", "3"))
API_URL = "https://api.open-meteo.com/v1/forecast"
