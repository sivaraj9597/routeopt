"""Distance/time matrices and geocoding.

Distances are haversine * ROAD_FACTOR (a typical urban detour multiplier). To use real road
distances, replace `build_matrices` with a call to OSRM / Google Distance Matrix; the solver
only needs two integer matrices (metres, minutes).
"""
import math
import os

import httpx

ROAD_FACTOR = 1.3


class GeocodeError(Exception):
    pass


def haversine_m(lat1, lng1, lat2, lng2) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 6_371_000 * 2 * math.asin(math.sqrt(a))


def build_matrices(coords, speed_kmh):
    n = len(coords)
    dist = [[0] * n for _ in range(n)]
    tmin = [[0] * n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            if i != j:
                d = int(haversine_m(*coords[i], *coords[j]) * ROAD_FACTOR)
                dist[i][j] = d
                tmin[i][j] = max(1, round(d / 1000 / speed_kmh * 60))
    return dist, tmin


def geocode(query: str):
    """Return {'lat','lng','display'} or None. Uses Google if GOOGLE_MAPS_API_KEY is set, else Nominatim (OSM)."""
    try:
        key = os.getenv("GOOGLE_MAPS_API_KEY")
        if key:
            r = httpx.get("https://maps.googleapis.com/maps/api/geocode/json",
                          params={"address": query, "key": key}, timeout=8)
            r.raise_for_status()
            res = r.json().get("results", [])
            if not res:
                return None
            loc = res[0]["geometry"]["location"]
            return {"lat": loc["lat"], "lng": loc["lng"], "display": res[0]["formatted_address"]}
        r = httpx.get("https://nominatim.openstreetmap.org/search",
                      params={"q": query, "format": "json", "limit": 1},
                      headers={"User-Agent": "RouteOpt/1.0"}, timeout=8)
        r.raise_for_status()
        res = r.json()
        if not res:
            return None
        return {"lat": float(res[0]["lat"]), "lng": float(res[0]["lon"]), "display": res[0]["display_name"]}
    except httpx.HTTPError as exc:
        raise GeocodeError(f"Geocoding service unavailable: {exc}") from exc
