"""Google Maps image acquisition from coordinates or a place query."""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from road_safety_agent.core.security import redact_url_secrets

STATIC_MAPS_URL = "https://maps.googleapis.com/maps/api/staticmap"
GEOCODE_URL = "https://maps.googleapis.com/maps/api/geocode/json"
DEFAULT_ZOOM = 19
DEFAULT_SIZE = "640x640"
DEFAULT_MAPTYPE = "roadmap"


@dataclass(frozen=True)
class MapAcquisitionResult:
    image_reference: str
    lat: float | None
    lon: float | None
    locality: str | None
    source_query: str
    static_maps_url: str
    downloaded_path: str | None = None
    warnings: list[str] = field(default_factory=list)


def acquire_static_map_from_location(
    location_query: str,
    root: Path,
    locality: str | None = None,
    zoom: int = DEFAULT_ZOOM,
    size: str = DEFAULT_SIZE,
    maptype: str = DEFAULT_MAPTYPE,
    api_key: str | None = None,
    timeout_seconds: int = 20,
) -> MapAcquisitionResult:
    query = location_query.strip()
    if not query:
        raise ValueError("location_query must contain coordinates or a place/intersection name.")

    key = api_key or os.environ.get("GOOGLE_MAPS_API_KEY")
    lat, lon = parse_coordinate_pair(query)
    warnings: list[str] = []

    if lat is None or lon is None:
        if not key:
            warnings.append("google_maps_api_key_missing_geocoding_skipped")
            static_url = build_static_maps_url(query, zoom, size, maptype, key=None)
            safe_url, redaction_warnings = redact_url_secrets(static_url)
            return MapAcquisitionResult(
                image_reference=safe_url,
                lat=None,
                lon=None,
                locality=locality,
                source_query=query,
                static_maps_url=safe_url,
                warnings=warnings + redaction_warnings,
            )
        lat, lon, formatted = geocode_location(query, key, timeout_seconds)
        locality = locality or formatted

    static_url = build_static_maps_url(f"{lat},{lon}", zoom, size, maptype, key=key)
    safe_url, redaction_warnings = redact_url_secrets(static_url)
    warnings.extend(redaction_warnings)

    if not key:
        warnings.append("google_maps_api_key_missing_static_map_download_skipped")
        return MapAcquisitionResult(
            image_reference=safe_url,
            lat=lat,
            lon=lon,
            locality=locality,
            source_query=query,
            static_maps_url=safe_url,
            warnings=warnings,
        )

    cache_dir = root / "samples" / "cache" / "google_static_maps"
    cache_dir.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(f"{lat},{lon}|{zoom}|{size}|{maptype}".encode("utf-8")).hexdigest()[:16]
    target = cache_dir / f"static_map_{digest}.png"
    if not target.exists():
        download_binary(static_url, target, timeout_seconds)

    return MapAcquisitionResult(
        image_reference=str(target.relative_to(root)),
        lat=lat,
        lon=lon,
        locality=locality,
        source_query=query,
        static_maps_url=safe_url,
        downloaded_path=str(target),
        warnings=warnings,
    )


def parse_coordinate_pair(value: str) -> tuple[float | None, float | None]:
    normalized = value.strip().replace(" ", "")
    if "," not in normalized:
        return None, None
    raw_lat, raw_lon = normalized.split(",", 1)
    try:
        lat = float(raw_lat)
        lon = float(raw_lon)
    except ValueError:
        return None, None
    if not -90 <= lat <= 90 or not -180 <= lon <= 180:
        raise ValueError("Coordinates must be valid latitude and longitude values.")
    return lat, lon


def build_static_maps_url(
    center: str,
    zoom: int = DEFAULT_ZOOM,
    size: str = DEFAULT_SIZE,
    maptype: str = DEFAULT_MAPTYPE,
    key: str | None = None,
) -> str:
    query = {
        "center": center,
        "zoom": str(zoom),
        "size": size,
        "maptype": maptype,
    }
    if key:
        query["key"] = key
    return f"{STATIC_MAPS_URL}?{urlencode(query)}"


def geocode_location(query: str, key: str, timeout_seconds: int) -> tuple[float, float, str]:
    url = f"{GEOCODE_URL}?{urlencode({'address': query, 'key': key})}"
    payload = json.loads(download_text(url, timeout_seconds))
    status = payload.get("status")
    results = payload.get("results") or []
    if status != "OK" or not results:
        raise ValueError(f"Google Geocoding did not resolve location_query: {status or 'NO_RESULTS'}.")
    first = results[0]
    location = first["geometry"]["location"]
    return float(location["lat"]), float(location["lng"]), first.get("formatted_address", query)


def download_text(url: str, timeout_seconds: int) -> str:
    request = Request(url, headers={"User-Agent": "road-safety-agent/0.1"})
    with urlopen(request, timeout=timeout_seconds) as response:
        return response.read().decode("utf-8")


def download_binary(url: str, target: Path, timeout_seconds: int) -> None:
    request = Request(url, headers={"User-Agent": "road-safety-agent/0.1"})
    with urlopen(request, timeout=timeout_seconds) as response:
        target.write_bytes(response.read())
