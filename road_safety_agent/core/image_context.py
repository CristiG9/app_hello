"""Acquire safe image references and URL-derived context."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import parse_qs, urlparse

from road_safety_agent.core.models import ImageContext
from road_safety_agent.core.security import validate_image_reference


def acquire_image_context(image_url_or_path: str, root: Path) -> ImageContext:
    safe_ref, source_type, local_path, warnings = validate_image_reference(
        image_url_or_path,
        root,
    )

    lat = lon = None
    zoom = None
    maptype = None
    if source_type == "url":
        parsed = urlparse(image_url_or_path)
        query = parse_qs(parsed.query)
        center = query.get("center", [""])[0]
        if "," in center:
            raw_lat, raw_lon = center.split(",", 1)
            lat = _safe_float(raw_lat)
            lon = _safe_float(raw_lon)
        zoom = _safe_int(query.get("zoom", [""])[0])
        maptype = query.get("maptype", [""])[0] or None
        if "maps.googleapis.com" in parsed.netloc and "staticmap" in parsed.path:
            warnings.append("google_static_maps_url_used_as_metadata_only")

    return ImageContext(
        original_reference=image_url_or_path,
        safe_reference=safe_ref,
        source_type=source_type,
        local_path=local_path,
        lat=lat,
        lon=lon,
        zoom=zoom,
        maptype=maptype,
        warnings=warnings,
    )


def _safe_float(value: object) -> float | None:
    try:
        if value in (None, ""):
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def _safe_int(value: object) -> int | None:
    try:
        if value in (None, ""):
            return None
        return int(float(value))
    except (TypeError, ValueError):
        return None
