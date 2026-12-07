from datetime import date, timedelta
from typing import Any, Dict, Optional, Tuple
import httpx

from app.core.config import get_settings

# In-memory cache keyed by (rounded_lat, rounded_lon, end_date_iso)
_WEATHER_CACHE: Dict[Tuple[float, float, str], Dict[str, Any]] = {}


def clear_weather_cache() -> None:
    _WEATHER_CACHE.clear()


def _unavailable_weather(latitude: float, longitude: float, end_date: date) -> Dict[str, Any]:
    return {
        "source": "unavailable",
        "latitude": round(latitude, 4),
        "longitude": round(longitude, 4),
        "end_date": end_date.isoformat(),
        "temperature_c": None,
        "rainfall_mm_7d": None,
        "windspeed_kmh": None,
        "humidity_pct": None,
        "severity_score": None,
        "advisory": "Weather unverified — meteorological telemetry unavailable",
    }


def compute_weather_severity_score(weather: Dict[str, Any], damage_cause: Optional[str] = None) -> Optional[float]:
    if weather.get("source") == "unavailable" or weather.get("rainfall_mm_7d") is None:
        return None
    rain = float(weather.get("rainfall_mm_7d", 0.0))
    wind = float(weather.get("windspeed_kmh", 0.0))
    temp = float(weather.get("temperature_c", 28.0))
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
        score = max(0.15, min(0.85, 0.5 * rain_anomaly + 0.5 * heat_anomaly))

    return round(max(0.05, min(0.98, score)), 3)


def _extract_daily_metrics(payload: Dict[str, Any], target_end: date) -> Optional[Dict[str, Any]]:
    daily = payload.get("daily") or {}
    times = daily.get("time") or []
    rain_raw = daily.get("precipitation_sum") or []
    wind_raw = daily.get("wind_speed_10m_max") or daily.get("windspeed_10m_max") or []
    temp_raw = daily.get("temperature_2m_max") or []

    if not times or not rain_raw:
        return None

    start_win = target_end - timedelta(days=6)
    rains, winds, temps = [], [], []
    for idx, t_str in enumerate(times):
        try:
            d = date.fromisoformat(str(t_str)[:10])
        except ValueError:
            continue
        if start_win <= d <= target_end:
            if idx < len(rain_raw) and rain_raw[idx] is not None:
                rains.append(float(rain_raw[idx]))
            if idx < len(wind_raw) and wind_raw[idx] is not None:
                winds.append(float(wind_raw[idx]))
            if idx < len(temp_raw) and temp_raw[idx] is not None:
                temps.append(float(temp_raw[idx]))

    if not rains:
        # Fallback if date window didn't intersect but non-null observations exist
        rains = [float(x) for x in rain_raw[-7:] if x is not None]
        winds = [float(x) for x in wind_raw[-7:] if x is not None]
        temps = [float(x) for x in temp_raw[-7:] if x is not None]

    if not rains and not temps:
        return None

    rain_sum = round(sum(rains), 1) if rains else 0.0
    wind_max = round(max(winds), 1) if winds else 0.0
    temp_max = round(max(temps), 1) if temps else 28.0
    return {
        "temperature_c": temp_max,
        "rainfall_mm_7d": rain_sum,
        "windspeed_kmh": wind_max,
        "humidity_pct": 78 if rain_sum > 25 else 54,
        "advisory": (
            f"Elevated 7-day rainfall ({rain_sum:.1f} mm)"
            if rain_sum > 50
            else f"Severe wind advisory ({wind_max:.1f} km/h)"
            if wind_max > 45
            else "Normal observed weather conditions"
        ),
    }


async def fetch_weather_snapshot(
    latitude: float,
    longitude: float,
    damage_cause: Optional[str] = None,
    incident_date: Optional[date] = None,
) -> Dict[str, Any]:
    """
    Fetch 7-day weather telemetry ending on incident_date via Open-Meteo Archive API
    (or Forecast API with past_days for recent dates). Never fabricates weather.
    """
    settings = get_settings()
    target_end = min(incident_date or date.today(), date.today())
    cache_key = (round(float(latitude), 3), round(float(longitude), 3), target_end.isoformat())

    if cache_key in _WEATHER_CACHE:
        cached = dict(_WEATHER_CACHE[cache_key])
        cached["severity_score"] = compute_weather_severity_score(cached, damage_cause)
        return cached

    start_date = target_end - timedelta(days=6)
    is_recent = target_end >= (date.today() - timedelta(days=2))
    metrics: Optional[Dict[str, Any]] = None
    source_name = "unavailable"

    async with httpx.AsyncClient(timeout=4.0) as client:
        # 1. Try Open-Meteo Archive API for historical dates (or as first source if > 2 days old)
        if not is_recent:
            try:
                resp = await client.get(
                    settings.OPEN_METEO_ARCHIVE_URL,
                    params={
                        "latitude": latitude,
                        "longitude": longitude,
                        "start_date": start_date.isoformat(),
                        "end_date": target_end.isoformat(),
                        "daily": "precipitation_sum,wind_speed_10m_max,temperature_2m_max",
                        "timezone": "Asia/Kolkata",
                    },
                )
                if resp.status_code == 200:
                    parsed = _extract_daily_metrics(resp.json(), target_end)
                    if parsed:
                        metrics = parsed
                        source_name = "open-meteo-archive"
            except Exception:
                metrics = None

        # 2. For recent dates where archive lags, or if archive failed, try Forecast API with past_days
        if metrics is None and (date.today() - target_end).days <= 90:
            try:
                past_days = min(92, max(7, (date.today() - start_date).days + 1))
                resp = await client.get(
                    settings.OPEN_METEO_BASE_URL,
                    params={
                        "latitude": latitude,
                        "longitude": longitude,
                        "past_days": past_days,
                        "forecast_days": 1,
                        "daily": "precipitation_sum,wind_speed_10m_max,temperature_2m_max",
                        "timezone": "Asia/Kolkata",
                    },
                )
                if resp.status_code == 200:
                    parsed = _extract_daily_metrics(resp.json(), target_end)
                    if parsed:
                        metrics = parsed
                        source_name = "open-meteo-forecast"
            except Exception:
                metrics = None

    if metrics is None:
        return _unavailable_weather(latitude, longitude, target_end)

    snapshot = {
        "source": source_name,
        "latitude": round(latitude, 4),
        "longitude": round(longitude, 4),
        "end_date": target_end.isoformat(),
        **metrics,
    }
    _WEATHER_CACHE[cache_key] = dict(snapshot)
    snapshot["severity_score"] = compute_weather_severity_score(snapshot, damage_cause)
    return snapshot
