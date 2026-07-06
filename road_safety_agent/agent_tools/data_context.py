"""Load and query synthetic road safety data."""

from __future__ import annotations

import csv
import math
from collections import defaultdict
from pathlib import Path

from road_safety_agent.core.models import SegmentContext

DATA_FILES = {
    "segments": "road_segments.csv",
    "intersections": "intersections.csv",
    "crashes": "crashes.csv",
    "traffic": "traffic_counts.csv",
    "reports": "citizen_reports.csv",
    "schools": "schools.csv",
    "stops": "public_transport_stops.csv",
    "assets": "road_assets.csv",
}

CRASH_PROXIMITY_KM = 0.05


def load_synthetic_data(data_dir: Path) -> dict[str, list[dict[str, str]]]:
    data = {name: _read_csv(data_dir / filename) for name, filename in DATA_FILES.items()}
    required = ["segments", "intersections", "crashes", "traffic", "reports"]
    missing = [name for name in required if not data.get(name)]
    if missing:
        raise ValueError(f"Missing or empty synthetic data files: {', '.join(missing)}")
    return data


def build_segment_context(
    data: dict[str, list[dict[str, str]]],
    lat: float | None,
    lon: float | None,
) -> SegmentContext:
    segment = _nearest_segment(data["segments"], lat, lon) if lat is not None and lon is not None else _highest_signal_segment(data)
    midpoint = segment_midpoint(segment)
    distance_km = haversine_km(lat, lon, midpoint[0], midpoint[1]) if lat is not None and lon is not None else None
    outside = distance_km is not None and distance_km > 25

    segment_id = segment["segment_id"]
    intersection_lat = lat if lat is not None else midpoint[0]
    intersection_lon = lon if lon is not None else midpoint[1]
    nearest_intersection = _nearest_point_row(data["intersections"], intersection_lat, intersection_lon)
    crash_rows = _relevant_crash_rows(
        data["crashes"],
        segment_id=segment_id,
        intersection_id=(nearest_intersection or {}).get("intersection_id"),
        lat=lat,
        lon=lon,
    )
    traffic_rows = [row for row in data["traffic"] if row.get("segment_id") == segment_id]
    report_rows = [row for row in data["reports"] if row.get("nearest_segment_id") == segment_id]
    school_rows = [row for row in data["schools"] if row.get("nearest_segment_id") == segment_id]
    asset_rows = [row for row in data["assets"] if row.get("segment_id") == segment_id]
    stop_rows = _nearby_point_rows(data["stops"], midpoint[0], midpoint[1], max_km=0.35)

    return SegmentContext(
        segment=segment,
        nearest_intersection=nearest_intersection,
        distance_km=distance_km,
        outside_data_coverage=outside,
        crash_rows=crash_rows,
        traffic_rows=traffic_rows,
        citizen_report_rows=report_rows,
        school_rows=school_rows,
        transport_stop_rows=stop_rows,
        asset_rows=asset_rows,
    )


def build_segment_context_by_id(
    data: dict[str, list[dict[str, str]]],
    segment_id: str,
) -> SegmentContext:
    """Build context for a concrete road segment from the synthetic data."""

    normalized_id = segment_id.strip().upper()
    segment = next(
        (row for row in data["segments"] if (row.get("segment_id") or "").upper() == normalized_id),
        None,
    )
    if segment is None:
        raise ValueError(f"Unknown segment_id: {segment_id}")

    midpoint = segment_midpoint(segment)
    nearest_intersection = _nearest_point_row(data["intersections"], midpoint[0], midpoint[1])
    nearest_intersection_id = None
    if nearest_intersection:
        intersection_distance_km = haversine_km(
            midpoint[0],
            midpoint[1],
            safe_float(nearest_intersection.get("latitude")),
            safe_float(nearest_intersection.get("longitude")),
        )
        if intersection_distance_km <= 0.15:
            nearest_intersection_id = nearest_intersection.get("intersection_id")
    crash_rows = _relevant_crash_rows(
        data["crashes"],
        segment_id=segment["segment_id"],
        intersection_id=nearest_intersection_id,
        lat=midpoint[0],
        lon=midpoint[1],
    )
    traffic_rows = [row for row in data["traffic"] if row.get("segment_id") == segment["segment_id"]]
    report_rows = [row for row in data["reports"] if row.get("nearest_segment_id") == segment["segment_id"]]
    school_rows = [row for row in data["schools"] if row.get("nearest_segment_id") == segment["segment_id"]]
    asset_rows = [row for row in data["assets"] if row.get("segment_id") == segment["segment_id"]]
    stop_rows = _nearby_point_rows(data["stops"], midpoint[0], midpoint[1], max_km=0.35)

    return SegmentContext(
        segment=segment,
        nearest_intersection=nearest_intersection,
        distance_km=0,
        outside_data_coverage=False,
        crash_rows=crash_rows,
        traffic_rows=traffic_rows,
        citizen_report_rows=report_rows,
        school_rows=school_rows,
        transport_stop_rows=stop_rows,
        asset_rows=asset_rows,
    )


def empty_segment_context() -> SegmentContext:
    return SegmentContext(
        segment={
            "segment_id": "image_only",
            "segment_name": "Image-only analysis; no geospatial segment selected",
        },
        nearest_intersection=None,
        distance_km=None,
        outside_data_coverage=False,
        crash_rows=[],
        traffic_rows=[],
        citizen_report_rows=[],
        school_rows=[],
        transport_stop_rows=[],
        asset_rows=[],
    )


def summarize_synthetic_data(context: SegmentContext) -> dict[str, object]:
    severity_counts: dict[str, int] = {}
    factor_counts: dict[str, int] = {}
    report_counts: dict[str, int] = {}
    for crash in context.crash_rows:
        severity = crash.get("severity") or "unknown"
        severity_counts[severity] = severity_counts.get(severity, 0) + 1
        for factor in (crash.get("contributing_factors") or "").split("|"):
            if factor:
                factor_counts[factor] = factor_counts.get(factor, 0) + 1
    for report in context.citizen_report_rows:
        report_type = report.get("report_type") or "unknown"
        report_counts[report_type] = report_counts.get(report_type, 0) + 1

    vehicle_counts = [safe_float(row.get("vehicle_count")) for row in context.traffic_rows if row.get("vehicle_count")]
    pedestrian_counts = [safe_float(row.get("pedestrian_count")) for row in context.traffic_rows if row.get("pedestrian_count")]

    return {
        "source_folder": "synthetic_data",
        "source_files": [
            "crashes.csv",
            "citizen_reports.csv",
            "traffic_counts.csv",
            "road_segments.csv",
            "road_assets.csv",
            "schools.csv",
            "public_transport_stops.csv",
        ],
        "crash_agent": {
            "records": len(context.crash_rows),
            "severity_counts": severity_counts,
            "top_contributing_factors": _top_counts(factor_counts),
        },
        "citizen_report_agent": {
            "records": len(context.citizen_report_rows),
            "report_type_counts": report_counts,
        },
        "traffic_context": {
            "records": len(context.traffic_rows),
            "avg_vehicle_count": _avg(vehicle_counts),
            "avg_pedestrian_count": _avg(pedestrian_counts),
        },
        "infrastructure_context": {
            "asset_records": len(context.asset_rows),
            "nearby_schools": len(context.school_rows),
            "nearby_transport_stops": len(context.transport_stop_rows),
        },
    }


def segment_midpoint(segment: dict[str, str]) -> tuple[float, float]:
    return (
        (safe_float(segment.get("start_lat")) + safe_float(segment.get("end_lat"))) / 2,
        (safe_float(segment.get("start_lon")) + safe_float(segment.get("end_lon"))) / 2,
    )


def safe_float(value: object, default: float = 0.0) -> float:
    try:
        if value in (None, ""):
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def safe_int(value: object, default: int = 0) -> int:
    return int(round(safe_float(value, default)))


def boolish(value: object) -> bool:
    return str(value or "").strip().lower() in {"yes", "true", "1", "y"}


def haversine_km(lat1: float | None, lon1: float | None, lat2: float, lon2: float) -> float:
    if lat1 is None or lon1 is None:
        return 0.0
    radius_km = 6371.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    return radius_km * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _nearest_segment(segments: list[dict[str, str]], lat: float, lon: float) -> dict[str, str]:
    return min(
        segments,
        key=lambda row: haversine_km(lat, lon, *segment_midpoint(row)),
    )


def _highest_signal_segment(data: dict[str, list[dict[str, str]]]) -> dict[str, str]:
    valid_segment_ids = {row["segment_id"] for row in data["segments"]}
    scores: dict[str, int] = defaultdict(int)
    for crash in data["crashes"]:
        segment_id = crash.get("segment_id")
        if segment_id in valid_segment_ids:
            scores[segment_id] += {"minor": 1, "serious": 3, "fatal": 6}.get(crash.get("severity"), 1)
    for report in data["reports"]:
        segment_id = report.get("nearest_segment_id")
        if segment_id in valid_segment_ids:
            scores[segment_id] += {"low": 1, "medium": 2, "high": 4}.get(report.get("severity_reported"), 1)
    if not scores:
        return data["segments"][0]
    segment_id = max(scores, key=scores.get)
    return next(row for row in data["segments"] if row["segment_id"] == segment_id)


def _nearest_point_row(rows: list[dict[str, str]], lat: float, lon: float) -> dict[str, str] | None:
    if not rows:
        return None
    return min(rows, key=lambda row: haversine_km(lat, lon, safe_float(row.get("latitude")), safe_float(row.get("longitude"))))


def _nearby_point_rows(rows: list[dict[str, str]], lat: float, lon: float, max_km: float) -> list[dict[str, str]]:
    return [
        row
        for row in rows
        if haversine_km(lat, lon, safe_float(row.get("latitude")), safe_float(row.get("longitude"))) <= max_km
    ]


def _relevant_crash_rows(
    rows: list[dict[str, str]],
    *,
    segment_id: str,
    intersection_id: str | None,
    lat: float | None,
    lon: float | None,
) -> list[dict[str, str]]:
    matched: list[dict[str, str]] = []
    seen_ids: set[str] = set()
    for row in rows:
        crash_id = row.get("crash_id") or f"{row.get('segment_id')}:{row.get('intersection_id')}:{row.get('latitude')}:{row.get('longitude')}"
        same_segment = row.get("segment_id") == segment_id
        same_intersection = bool(intersection_id) and row.get("intersection_id") == intersection_id
        nearby_point = (
            lat is not None
            and lon is not None
            and haversine_km(lat, lon, safe_float(row.get("latitude")), safe_float(row.get("longitude"))) <= CRASH_PROXIMITY_KM
        )
        if (same_segment or same_intersection or nearby_point) and crash_id not in seen_ids:
            matched.append(row)
            seen_ids.add(crash_id)
    return matched


def _top_counts(counts: dict[str, int], limit: int = 5) -> list[dict[str, object]]:
    return [
        {"name": name, "count": count}
        for name, count in sorted(counts.items(), key=lambda item: item[1], reverse=True)[:limit]
    ]


def _avg(values: list[float]) -> float:
    return round(sum(values) / len(values), 1) if values else 0.0
