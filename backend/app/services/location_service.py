import math
from typing import Any

import httpx

from app.config.settings import settings


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 2)


def mask_location_for_public(donation: dict[str, Any]) -> dict[str, Any]:
    """Never expose exact private addresses before an NGO/volunteer assignment is confirmed."""
    masked = dict(donation)
    lat = float(donation.get("latitude", 13.0827))
    lon = float(donation.get("longitude", 80.2707))
    # Approximate neighborhood-level coordinates (~350m coarse grid)
    masked["latitude"] = round(lat, 2)
    masked["longitude"] = round(lon, 2)
    masked["pickup_address"] = f"{donation.get('area_zone', 'Local Zone')}, {donation.get('city', 'Chennai')} (Exact address shared after confirmation)"
    masked["address_masked"] = True
    return masked


async def calculate_route(
    origin_lat: float,
    origin_lon: float,
    dest_lat: float,
    dest_lon: float,
) -> dict[str, Any]:
    straight_km = haversine_km(origin_lat, origin_lon, dest_lat, dest_lon)
    road_km = round(max(0.4, straight_km * 1.28), 2)
    est_minutes = max(4, round((road_km / 24.0) * 60))

    if settings.GOOGLE_MAPS_API_KEY:
        try:
            async with httpx.AsyncClient(timeout=6.0) as client:
                resp = await client.get(
                    "https://maps.googleapis.com/maps/api/directions/json",
                    params={
                        "origin": f"{origin_lat},{origin_lon}",
                        "destination": f"{dest_lat},{dest_lon}",
                        "mode": "driving",
                        "key": settings.GOOGLE_MAPS_API_KEY,
                    },
                )
                data = resp.json()
                if data.get("status") == "OK" and data.get("routes"):
                    leg = data["routes"][0]["legs"][0]
                    return {
                        "provider": "google_maps",
                        "distance_km": round(leg["distance"]["value"] / 1000.0, 2),
                        "duration_minutes": max(1, round(leg["duration"]["value"] / 60.0)),
                        "distance_text": leg["distance"]["text"],
                        "duration_text": leg["duration"]["text"],
                        "waypoints": [
                            {"lat": origin_lat, "lng": origin_lon},
                            {"lat": dest_lat, "lng": dest_lon},
                        ],
                        "google_maps_url": f"https://www.google.com/maps/dir/?api=1&origin={origin_lat},{origin_lon}&destination={dest_lat},{dest_lon}",
                    }
        except Exception:
            pass

    # Fallback: realistic urban road estimation + curved midpoint for map rendering
    mid_lat = round((origin_lat + dest_lat) / 2 + 0.0025, 6)
    mid_lon = round((origin_lon + dest_lon) / 2 - 0.002, 6)
    return {
        "provider": "openstreetmap_fallback",
        "distance_km": road_km,
        "duration_minutes": est_minutes,
        "distance_text": f"{road_km} km",
        "duration_text": f"{est_minutes} mins",
        "waypoints": [
            {"lat": origin_lat, "lng": origin_lon},
            {"lat": mid_lat, "lng": mid_lon},
            {"lat": dest_lat, "lng": dest_lon},
        ],
        "google_maps_url": f"https://www.google.com/maps/dir/?api=1&origin={origin_lat},{origin_lon}&destination={dest_lat},{dest_lon}",
    }
