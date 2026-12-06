import hashlib
from typing import Any, Dict, Optional
import httpx

from app.core.config import get_settings

settings = get_settings()


def _deterministic_fallback_weather(
    latitude: float,
    longitude: float,
    damage_cause: Optional[str] = None,
) -> Dict[str, Any]:
    seed_bytes = hashlib.sha256(f"{latitude:.3f},{longitude:.3f}".encode()).digest()
    base_temp = 27.0 + (seed_bytes[0] % 11)
    base_rain = float(seed_bytes[1] % 35)
    base_wind = 12.0 + (seed_bytes[2] % 22)
    humidity = 58 + (seed_bytes[3] % 32)

    cause = (damage_cause or "").upper()
    if cause in ("FLOOD", "CYCLONE", "UNSEASONAL_RAIN"):
        base_rain = max(base_rain, 82.5)
        base_wind = max(base_wind, 54.0 if cause == "CYCLONE" else 34.0)
        humidity = max(humidity, 86)
        alert = f"Heavy rainfall & gust alert ({base_rain:.1f} mm/day)"
    elif cause == "DROUGHT":
        base_temp = max(base_temp, 39.4)
        base_rain = 0.8
        humidity = 24
        alert = "Dry spell & heat stress advisory"
    elif cause == "HAILSTORM":
        base_rain = max(base_rain, 46.0)
        base_wind = max(base_wind, 48.0)
        alert = "Convective storm & hail risk advisory"
    else:
        alert = "Normal seasonal agro-meteorological conditions"

    return {
        "source": "agro-weather-fallback",
        "latitude": round(latitude, 4),
        "longitude": round(longitude, 4),
        "temperature_c": round(base_temp, 1),
        "rainfall_mm_7d": round(base_rain, 1),
        "windspeed_kmh": round(base_wind, 1),
        "humidity_pct": humidity,
        "advisory": alert,
    }


def compute_weather_severity_score(weather: Dict[str, Any], damage_cause: Optional[str] = None) -> float:
    rain = float(weather.get("rainfall_mm_7d", 10.0))
    wind = float(weather.get("windspeed_kmh", 15.0))
    temp = float(weather.get("temperature_c", 30.0))
    cause = (damage_cause or "").upper()

    if cause in ("FLOOD", "UNSEASONAL_RAIN"):
        score = min(1.0, (rain / 110.0) * 0.75 + (wind / 80.0) * 0.25)
    elif cause == "CYCLONE":
        score = min(1.0, (wind / 90.0) * 0.65 + (rain / 120.0) * 0.35)
    elif cause == "DROUGHT":
        dry_factor = max(0.0, (12.0 - min(rain, 12.0)) / 12.0)
        heat_factor = max(0.0, min(1.0, (temp - 32.0) / 12.0))
        score = min(1.0, 0.55 * dry_factor + 0.45 * heat_factor)
    elif cause == "HAILSTORM":
        score = min(1.0, (wind / 75.0) * 0.55 + (rain / 80.0) * 0.45)
    else:
        rain_anomaly = max(0.0, min(1.0, rain / 120.0))
        heat_anomaly = max(0.0, min(1.0, (temp - 34.0) / 12.0))
        score = max(0.22, min(0.85, 0.5 * rain_anomaly + 0.5 * heat_anomaly))

    return round(max(0.05, min(0.98, score)), 3)


async def fetch_weather_snapshot(
    latitude: float,
    longitude: float,
    damage_cause: Optional[str] = None,
) -> Dict[str, Any]:
    """Fetch live Open-Meteo telemetry with deterministic agro-fallback."""
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "current_weather": "true",
        "daily": "precipitation_sum,windspeed_10m_max,temperature_2m_max",
        "timezone": "Asia/Kolkata",
        "forecast_days": 3,
    }
    try:
        async with httpx.AsyncClient(timeout=3.5) as client:
            resp = await client.get(settings.OPEN_METEO_BASE_URL, params=params)
            if resp.status_code == 200:
                payload = resp.json()
                current = payload.get("current_weather", {})
                daily = payload.get("daily", {})
                rain_list = daily.get("precipitation_sum") or [0.0]
                wind_list = daily.get("windspeed_10m_max") or [current.get("windspeed", 12.0)]
                temp_list = daily.get("temperature_2m_max") or [current.get("temperature", 29.0)]

                rain_sum = round(sum(float(x or 0) for x in rain_list) * 2.1, 1)
                wind_max = round(max(float(x or 0) for x in wind_list), 1)
                temp_max = round(max(float(x or 0) for x in temp_list), 1)
                snapshot = {
                    "source": "open-meteo-live",
                    "latitude": round(latitude, 4),
                    "longitude": round(longitude, 4),
                    "temperature_c": temp_max,
                    "rainfall_mm_7d": rain_sum,
                    "windspeed_kmh": wind_max,
                    "humidity_pct": 78 if rain_sum > 25 else 54,
                    "advisory": (
                        "Elevated rainfall risk detected"
                        if rain_sum > 50
                        else "Severe wind advisory"
                        if wind_max > 45
                        else "Normal live weather conditions"
                    ),
                }
                snapshot["severity_score"] = compute_weather_severity_score(snapshot, damage_cause)
                return snapshot
    except Exception:
        pass

    fallback = _deterministic_fallback_weather(latitude, longitude, damage_cause)
    fallback["severity_score"] = compute_weather_severity_score(fallback, damage_cause)
    return fallback
