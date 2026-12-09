from fastapi import APIRouter, Query
from app.services.weather import fetch_weather_snapshot

router = APIRouter(prefix="/weather", tags=["Weather"])


@router.get("/current")
async def get_current_weather(
    latitude: float = Query(20.2961, ge=-90, le=90),
    longitude: float = Query(85.8245, ge=-180, le=180),
    damage_cause: str = Query(default=""),
):
    snapshot = await fetch_weather_snapshot(latitude, longitude, damage_cause or None)
    alerts = []
    rainfall = snapshot.get("rainfall_mm_7d")
    windspeed = snapshot.get("windspeed_kmh")
    temperature = snapshot.get("temperature_c")
    if rainfall is not None and rainfall >= 50:
        alerts.append({
            "severity": "WARNING",
            "title": "Heavy Rainfall Advisory",
            "message": f"Cumulative rainfall {rainfall} mm forecast. Ensure field drainage is clear.",
        })
    if windspeed is not None and windspeed >= 40:
        alerts.append({
            "severity": "CRITICAL",
            "title": "High Wind / Storm Alert",
            "message": f"Peak wind speeds up to {windspeed} km/h expected.",
        })
    if temperature is not None and temperature >= 38:
        alerts.append({
            "severity": "WARNING",
            "title": "Heat & Moisture Stress Alert",
            "message": f"High temperature ({temperature}°C) detected. Monitor soil moisture.",
        })
    return {"weather": snapshot, "alerts": alerts}
