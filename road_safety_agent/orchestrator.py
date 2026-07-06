"""Orchestrator behind the Antigravity MCP tool."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Any

from road_safety_agent.agent_tools.cost_benefit import estimate_cost_benefit
from road_safety_agent.agent_tools.data_context import build_segment_context, empty_segment_context, load_synthetic_data, segment_midpoint, summarize_synthetic_data
from road_safety_agent.agent_tools.image_interpretation import interpret_image
from road_safety_agent.agent_tools.recommendations import recommend_countermeasures
from road_safety_agent.agent_tools.report_generation import build_markdown, write_artifacts
from road_safety_agent.agent_tools.risk_scoring import score_image_only, score_segment
from road_safety_agent.agents.registry import agent_trace, assert_skill_files_exist
from road_safety_agent.core.image_context import acquire_image_context
from road_safety_agent.core.map_acquisition import acquire_static_map_from_location
from road_safety_agent.core.models import AnalysisReport, project_root


def analyze_intersection(
    image_url_or_path: str | None = None,
    location_query: str | None = None,
    coordinates: str | None = None,
    locality: str | None = None,
    lat: float | None = None,
    lon: float | None = None,
    image_observations: dict[str, Any] | None = None,
    options: dict[str, Any] | None = None,
) -> dict[str, Any]:
    report = RoadSafetyOrchestrator().analyze(
        image_url_or_path=image_url_or_path,
        location_query=location_query,
        coordinates=coordinates,
        locality=locality,
        lat=lat,
        lon=lon,
        image_observations=image_observations,
        options=options or {},
    )
    return report.to_dict()


class RoadSafetyOrchestrator:
    def __init__(self, root: Path | None = None) -> None:
        self.root = root or project_root()
        self.data_dir = self.root / "synthetic_data"

    def analyze(
        self,
        image_url_or_path: str | None = None,
        location_query: str | None = None,
        coordinates: str | None = None,
        locality: str | None = None,
        lat: float | None = None,
        lon: float | None = None,
        image_observations: dict[str, Any] | None = None,
        options: dict[str, Any] | None = None,
    ) -> AnalysisReport:
        options = options or {}
        assert_skill_files_exist(self.root)
        acquisition = None
        resolved_reference = image_url_or_path
        requested_location = coordinates or location_query
        if not resolved_reference and requested_location:
            acquisition = acquire_static_map_from_location(
                requested_location,
                self.root,
                locality=locality,
                zoom=int(options.get("zoom", 19)),
                size=str(options.get("size", "640x640")),
                maptype=str(options.get("maptype", "satellite")),
            )
            resolved_reference = acquisition.image_reference
            locality = locality or acquisition.locality
            lat = lat if lat is not None else acquisition.lat
            lon = lon if lon is not None else acquisition.lon
        if not resolved_reference:
            raise ValueError("Provide image_url_or_path or location_query/coordinates.")

        image_context = acquire_image_context(resolved_reference, self.root)
        observation_lat = _nested_float(image_observations, "location", "lat")
        observation_lon = _nested_float(image_observations, "location", "lon")
        analysis_lat = lat if lat is not None else observation_lat if observation_lat is not None else image_context.lat
        analysis_lon = lon if lon is not None else observation_lon if observation_lon is not None else image_context.lon

        findings = interpret_image(image_context, image_observations)
        has_coordinates = analysis_lat is not None and analysis_lon is not None
        if has_coordinates:
            data = load_synthetic_data(self.data_dir)
            segment_context = build_segment_context(data, analysis_lat, analysis_lon)
            score = score_segment(segment_context, findings)
        else:
            segment_context = empty_segment_context()
            score = score_image_only(findings)
        recommendations = recommend_countermeasures(segment_context, score)
        cost_benefit = estimate_cost_benefit(recommendations, score)
        limitations = self._limitations(
            image_context,
            segment_context,
            locality,
            analysis_lat,
            analysis_lon,
        )
        if not image_observations:
            limitations.append("No image_observations supplied; visual risk scoring is limited until image_interpreter_agent runs.")
        if not has_coordinates:
            limitations.append("No coordinates supplied; synthetic_data was not joined and the result is image-only.")
        markdown = build_markdown(
            segment_context,
            score,
            findings,
            recommendations,
            limitations,
            cost_benefit,
        )

        midpoint = segment_midpoint(segment_context.segment) if has_coordinates else None
        needs_image_interpretation = any(item.signal == "image_interpretation_required" for item in findings)
        report = AnalysisReport(
            status="needs_image_interpretation" if needs_image_interpretation and not image_observations else "ok",
            input={
                "image_reference": image_context.safe_reference,
                "location_query": requested_location,
                "locality": locality or "Iasi synthetic demo area",
                "lat": analysis_lat,
                "lon": analysis_lon,
            },
            risk_score=score.risk_score,
            risk_level=score.risk_level,
            visual_findings=findings,
            data_signals=score.data_signals,
            top_risks=score.top_risks,
            recommendations=recommendations,
            evidence={
                "segment": segment_context.segment,
                "segment_midpoint": {"lat": midpoint[0], "lon": midpoint[1]} if midpoint else None,
                "nearest_intersection": segment_context.nearest_intersection,
                "distance_from_input_km": segment_context.distance_km,
                "component_scores": score.components,
                "cost_benefit": cost_benefit,
                "synthetic_data_analysis": summarize_synthetic_data(segment_context),
                "record_counts": {
                    "crashes": len(segment_context.crash_rows),
                    "traffic_counts": len(segment_context.traffic_rows),
                    "citizen_reports": len(segment_context.citizen_report_rows),
                    "schools": len(segment_context.school_rows),
                    "transport_stops": len(segment_context.transport_stop_rows),
                    "assets": len(segment_context.asset_rows),
                },
                "image_acquisition": {
                    "source_query": acquisition.source_query,
                    "static_maps_url": acquisition.static_maps_url,
                    "downloaded_path": acquisition.downloaded_path,
                }
                if acquisition
                else None,
            },
            limitations=limitations,
            artifacts={},
            markdown=markdown,
            security_warnings=image_context.warnings + (acquisition.warnings if acquisition else []),
            agent_trace=agent_trace(),
        )

        if options.get("write_artifacts", True):
            output_dir = Path(options.get("output_dir") or self.root / "reports")
            if not output_dir.is_absolute():
                output_dir = self.root / output_dir
            stem = f"analysis_{segment_context.segment.get('segment_id', 'segment').lower()}"
            artifacts = write_artifacts(report, output_dir, stem)
            report = replace(report, artifacts=artifacts)
        return report

    def _limitations(
        self,
        image_context,
        segment_context,
        locality: str | None,
        analysis_lat: float | None,
        analysis_lon: float | None,
    ) -> list[str]:
        limitations = [
            "Synthetic data is for hackathon demo use only and is not an authoritative safety audit.",
            "Recommendations require field validation by qualified road safety staff before implementation.",
        ]
        if image_context.source_type == "url":
            limitations.append("URL coordinates can locate data context, but visual facts require image_observations from the image_interpreter_agent.")
        if image_context.source_type == "local_file" and analysis_lat is None and analysis_lon is None:
            limitations.append("Local image has no coordinates unless lat/lon or image_observations.location is supplied.")
        if segment_context.outside_data_coverage:
            limitations.append("Input coordinates are outside the Iasi synthetic data coverage; nearest synthetic segment is used for demo context.")
        if locality and "iasi" not in locality.lower() and "iași" not in locality.lower():
            limitations.append("Requested locality differs from the included Iasi synthetic dataset.")
        return limitations


def _nested_float(source: dict[str, Any] | None, *keys: str) -> float | None:
    current: Any = source
    for key in keys:
        if not isinstance(current, dict):
            return None
        current = current.get(key)
    try:
        if current in (None, ""):
            return None
        return float(current)
    except (TypeError, ValueError):
        return None
