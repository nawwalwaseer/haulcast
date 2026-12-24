"""Finds places when the user types in the search box.
It remembers each search for a day, so the same search is fast next time.
"""

from django.core.cache import cache

from .http import fetch_json

SEARCH_URL = "https://photon.komoot.io/api/"
NORTH_AMERICA = "-170,14,-50,72"


def search(text: str) -> list[dict]:
    """Return up to 6 places that match the text."""
    key = "places:" + "".join(c if c.isalnum() else "_" for c in text.lower())
    places = cache.get(key)
    if places is None:
        params = {"q": text, "limit": 8, "lang": "en", "bbox": NORTH_AMERICA}
        found = fetch_json("GET", SEARCH_URL, params=params, timeout=8).get("features", [])
        places = list({p["label"]: p for p in map(_parse, reversed(found))}.values())[::-1][:6]
        cache.set(key, places, 24 * 3600)
    return places


def _parse(feature: dict) -> dict:
    """Take one search result and keep only the name, address and location."""
    info = feature["properties"]
    lon, lat = feature["geometry"]["coordinates"]
    street = " ".join(filter(None, (info.get("housenumber"), info.get("street"))))
    name = info.get("name") or street or info.get("city") or "Unnamed place"
    detail = [street, info.get("city"), info.get("state"), info.get("country")]
    detail = [d for d in dict.fromkeys(detail) if d and d != name]
    return {
        "label": ", ".join([name, *detail]),
        "name": name,
        "detail": ", ".join(detail),
        "lat": round(lat, 5),
        "lon": round(lon, 5),
    }
