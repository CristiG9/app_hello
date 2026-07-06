"""Geospatial MCP helpers for discovery, drill-down, and satellite image fetches."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path

from road_safety_agent.agent_tools.data_context import (
    DATA_FILES,
    haversine_km,
    load_synthetic_data,
    safe_float,
    safe_int,
    segment_midpoint,
)
from road_safety_agent.core.map_acquisition import (
    DEFAULT_MAPTYPE,
    DEFAULT_SIZE,
    DEFAULT_ZOOM,
    acquire_static_map_from_location,
)


@dataclass(frozen=True)
class NearbyRow:
    row: dict[str, object]
    distance_meters: int


def list_intersections(data_dir: Path) -> dict[str, object]:
    data = load_synthetic_data(data_dir)
    intersections = sorted(data["intersections"], key=lambda row: row.get("intersection_id", ""))
    return {
        "count": len(intersections),
        "intersections": [
            {
                "intersection_id": row.get("intersection_id"),
                "intersection_name": row.get("intersection_name"),
            }
            for row in intersections
        ],
    }


def get_intersection_details(data_dir: Path, intersection_id: str) -> dict[str, object]:
    normalized_id = intersection_id.strip().upper()
    if not normalized_id:
        raise ValueError("intersection_id is required.")

    data = load_synthetic_data(data_dir)
    match = next(
        (row for row in data["intersections"] if (row.get("intersection_id") or "").upper() == normalized_id),
        None,
    )
    if not match:
        raise ValueError(f"Unknown intersection_id: {intersection_id}")

    lat = safe_float(match.get("latitude"))
    lon = safe_float(match.get("longitude"))
    nearby_segments = _nearby_segments(data["segments"], lat, lon, radius_meters=150)
    nearby_assets = _nearby_point_rows(data["assets"], lat, lon, radius_meters=100)
    nearby_stops = _nearby_point_rows(data["stops"], lat, lon, radius_meters=250)
    nearby_schools = _nearby_point_rows(data["schools"], lat, lon, radius_meters=400)

    return {
        "intersection_id": match.get("intersection_id"),
        "intersection_name": match.get("intersection_name"),
        "latitude": lat,
        "longitude": lon,
        "nearby_segment_ids": [item["segment_id"] for item in nearby_segments],
        "nearby_asset_count": len(nearby_assets),
        "nearby_school_count": len(nearby_schools),
        "nearby_transport_stop_count": len(nearby_stops),
        "source_files": [
            DATA_FILES["intersections"],
            DATA_FILES["segments"],
            DATA_FILES["assets"],
            DATA_FILES["schools"],
            DATA_FILES["stops"],
        ],
    }


def fetch_satellite_image(
    root: Path,
    lat: float,
    lon: float,
    zoom: int = DEFAULT_ZOOM,
    size: str = DEFAULT_SIZE,
    maptype: str = DEFAULT_MAPTYPE,
) -> dict[str, object]:
    result = acquire_static_map_from_location(
        location_query=f"{lat},{lon}",
        root=root,
        zoom=zoom,
        size=size,
        maptype=maptype,
    )
    payload = asdict(result)
    payload["downloaded"] = bool(result.downloaded_path)
    return payload


def get_crash_history(data_dir: Path, lat: float, lon: float, radius_meters: int) -> dict[str, object]:
    data = load_synthetic_data(data_dir)
    matches = _nearby_point_rows(data["crashes"], lat, lon, radius_meters)
    severity_counts: dict[str, int] = {}
    for item in matches:
        severity = str(item.row.get("severity") or "unknown")
        severity_counts[severity] = severity_counts.get(severity, 0) + 1
    return {
        "center": {"lat": lat, "lon": lon},
        "radius_meters": radius_meters,
        "record_count": len(matches),
        "severity_counts": severity_counts,
        "rows": [item.row for item in matches],
    }


def get_citizen_reports(data_dir: Path, lat: float, lon: float, radius_meters: int) -> dict[str, object]:
    data = load_synthetic_data(data_dir)
    matches = _nearby_point_rows(data["reports"], lat, lon, radius_meters)
    report_type_counts: dict[str, int] = {}
    for item in matches:
        report_type = str(item.row.get("report_type") or "unknown")
        report_type_counts[report_type] = report_type_counts.get(report_type, 0) + 1
    return {
        "center": {"lat": lat, "lon": lon},
        "radius_meters": radius_meters,
        "record_count": len(matches),
        "report_type_counts": report_type_counts,
        "rows": [item.row for item in matches],
    }


def get_traffic_data(data_dir: Path, lat: float, lon: float, radius_meters: int) -> dict[str, object]:
    data = load_synthetic_data(data_dir)
    intersections_by_id = {row.get("intersection_id"): row for row in data["intersections"]}
    segments_by_id = {row.get("segment_id"): row for row in data["segments"]}
    matches: list[NearbyRow] = []
    for row in data["traffic"]:
        point = _traffic_reference_point(row, intersections_by_id, segments_by_id)
        if point is None:
            continue
        distance_meters = _distance_meters(lat, lon, point[0], point[1])
        if distance_meters <= radius_meters:
            enriched = dict(row)
            enriched["reference_latitude"] = point[0]
            enriched["reference_longitude"] = point[1]
            enriched["distance_meters"] = distance_meters
            matches.append(NearbyRow(row=enriched, distance_meters=distance_meters))

    vehicle_counts = [safe_int(item.row.get("vehicle_count")) for item in matches]
    pedestrian_counts = [safe_int(item.row.get("pedestrian_count")) for item in matches]
    bicycle_counts = [safe_int(item.row.get("bicycle_count")) for item in matches]

    return {
        "center": {"lat": lat, "lon": lon},
        "radius_meters": radius_meters,
        "record_count": len(matches),
        "avg_vehicle_count": _avg_int(vehicle_counts),
        "avg_pedestrian_count": _avg_int(pedestrian_counts),
        "avg_bicycle_count": _avg_int(bicycle_counts),
        "rows": [item.row for item in matches],
    }


def get_infrastructure_context(data_dir: Path, lat: float, lon: float, radius_meters: int) -> dict[str, object]:
    data = load_synthetic_data(data_dir)
    segment_matches = _nearby_segments(data["segments"], lat, lon, radius_meters)
    asset_matches = _nearby_point_rows(data["assets"], lat, lon, radius_meters)
    school_matches = _nearby_point_rows(data["schools"], lat, lon, radius_meters)
    stop_matches = _nearby_point_rows(data["stops"], lat, lon, radius_meters)

    asset_type_counts: dict[str, int] = {}
    for item in asset_matches:
        asset_type = str(item.row.get("asset_type") or "unknown")
        asset_type_counts[asset_type] = asset_type_counts.get(asset_type, 0) + 1

    return {
        "center": {"lat": lat, "lon": lon},
        "radius_meters": radius_meters,
        "summary": {
            "road_segment_count": len(segment_matches),
            "road_asset_count": len(asset_matches),
            "school_count": len(school_matches),
            "transport_stop_count": len(stop_matches),
            "asset_type_counts": asset_type_counts,
        },
        "road_segments": segment_matches,
        "road_assets": [item.row for item in asset_matches],
        "schools": [item.row for item in school_matches],
        "transport_stops": [item.row for item in stop_matches],
    }


def _distance_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> int:
    return int(round(haversine_km(lat1, lon1, lat2, lon2) * 1000))


def _nearby_point_rows(
    rows: list[dict[str, str]],
    lat: float,
    lon: float,
    radius_meters: int,
) -> list[NearbyRow]:
    matches: list[NearbyRow] = []
    for row in rows:
        row_lat = safe_float(row.get("latitude"))
        row_lon = safe_float(row.get("longitude"))
        distance_meters = _distance_meters(lat, lon, row_lat, row_lon)
        if distance_meters <= radius_meters:
            enriched = dict(row)
            enriched["distance_meters"] = distance_meters
            matches.append(NearbyRow(row=enriched, distance_meters=distance_meters))
    return sorted(matches, key=lambda item: item.distance_meters)


def _nearby_segments(rows: list[dict[str, str]], lat: float, lon: float, radius_meters: int) -> list[dict[str, object]]:
    matches: list[dict[str, object]] = []
    for row in rows:
        midpoint_lat, midpoint_lon = segment_midpoint(row)
        distance_meters = _distance_meters(lat, lon, midpoint_lat, midpoint_lon)
        if distance_meters <= radius_meters:
            enriched = dict(row)
            enriched["midpoint_latitude"] = midpoint_lat
            enriched["midpoint_longitude"] = midpoint_lon
            enriched["distance_meters"] = distance_meters
            matches.append(enriched)
    return sorted(matches, key=lambda item: int(item["distance_meters"]))


def _traffic_reference_point(
    row: dict[str, str],
    intersections_by_id: dict[str | None, dict[str, str]],
    segments_by_id: dict[str | None, dict[str, str]],
) -> tuple[float, float] | None:
    intersection_id = row.get("intersection_id")
    if intersection_id and intersection_id in intersections_by_id:
        intersection = intersections_by_id[intersection_id]
        return safe_float(intersection.get("latitude")), safe_float(intersection.get("longitude"))

    segment_id = row.get("segment_id")
    segment = segments_by_id.get(segment_id)
    if not segment:
        return None
    return segment_midpoint(segment)


def _avg_int(values: list[int]) -> int:
    return int(round(sum(values) / len(values))) if values else 0
