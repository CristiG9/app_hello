"""Hub-and-spoke infrastructure safety workflows for Codex-driven use."""

from __future__ import annotations

import csv
import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path
from typing import Any

from road_safety_agent.agent_tools.cost_benefit import estimate_cost_benefit
from road_safety_agent.agent_tools.data_context import (
    build_segment_context_by_id,
    load_synthetic_data,
    safe_int,
    segment_midpoint,
    summarize_synthetic_data,
)
from road_safety_agent.agent_tools.recommendations import recommend_countermeasures
from road_safety_agent.agent_tools.risk_scoring import score_segment
from road_safety_agent.core.agentic_mcp_tools import (
    fetch_satellite_image,
    get_citizen_reports,
    get_crash_history,
    get_infrastructure_context,
    get_intersection_details,
    get_traffic_data,
    list_intersections,
)


DEFAULT_RADIUS_METERS = 250


def rank_blackspots(
    data_dir: Path,
    root: Path,
    locality: str | None = None,
    sector: str | None = None,
    limit: int = 10,
    write_artifacts: bool = True,
    output_dir: Path | str | None = None,
) -> dict[str, Any]:
    """Rank the most dangerous road segments for the RFC top-10 workflow."""

    data = load_synthetic_data(data_dir)
    selected_limit = max(1, min(int(limit), 25))
    ranked: list[dict[str, Any]] = []
    for segment in data["segments"]:
        context = build_segment_context_by_id(data, str(segment["segment_id"]))
        score = score_segment(context, findings=[])
        recommendations = recommend_countermeasures(context, score)
        cost_benefit = estimate_cost_benefit(recommendations, score)
        midpoint_lat, midpoint_lon = segment_midpoint(context.segment)
        synthetic_summary = summarize_synthetic_data(context)
        ranked.append(
            {
                "segment_id": context.segment.get("segment_id"),
                "segment_name": context.segment.get("segment_name"),
                "midpoint": {"lat": round(midpoint_lat, 6), "lon": round(midpoint_lon, 6)},
                "risk_score": score.risk_score,
                "risk_level": score.risk_level,
                "top_risk_factors": _explain_score(score.components, score.data_signals),
                "top_risks": score.top_risks[:3],
                "evidence_counts": {
                    "crashes": len(context.crash_rows),
                    "citizen_reports": len(context.citizen_report_rows),
                    "traffic_counts": len(context.traffic_rows),
                    "schools": len(context.school_rows),
                    "transport_stops": len(context.transport_stop_rows),
                    "road_assets": len(context.asset_rows),
                },
                "recommendations": [asdict(item) for item in recommendations],
                "cost_benefit": cost_benefit,
                "nearest_intersection": context.nearest_intersection,
                "synthetic_data_analysis": synthetic_summary,
            }
        )

    ranked = sorted(
        ranked,
        key=lambda item: (
            item["risk_score"],
            item["evidence_counts"]["crashes"],
            item["evidence_counts"]["citizen_reports"],
        ),
        reverse=True,
    )
    top_segments = []
    for index, item in enumerate(ranked[:selected_limit], start=1):
        with_rank = dict(item)
        with_rank["rank"] = index
        top_segments.append(with_rank)

    result = {
        "status": "ok",
        "workflow": "rank_blackspots",
        "locality": locality or "Iasi synthetic demo area",
        "sector": sector,
        "limit": selected_limit,
        "candidate_count": len(ranked),
        "top_segments": top_segments,
        "artifacts": {},
        "tool_trace": [
            {
                "agent": "data_ingest",
                "tool": "load_synthetic_data",
                "status": "completed",
                "segment_count": len(data["segments"]),
            },
            {
                "agent": "geospatial",
                "tool": "build_segment_context_by_id",
                "status": "completed",
                "candidate_count": len(ranked),
            },
            {
                "agent": "ranking_explainability",
                "tool": "score_segment",
                "status": "completed",
                "result_count": len(top_segments),
            },
        ],
        "limitations": [
            "Ranking is based on synthetic demo data and should be treated as planning support.",
            "The locality and sector inputs are recorded for the demo; the included dataset covers the synthetic Iasi area.",
            "Recommendations require field validation by qualified road safety staff before implementation.",
        ],
    }
    if write_artifacts:
        artifact_dir = Path(output_dir) if output_dir is not None else root / "reports"
        if not artifact_dir.is_absolute():
            artifact_dir = root / artifact_dir
        result["artifacts"] = _write_blackspot_artifacts(result, artifact_dir)
    return result


def prioritize_segments(
    data_dir: Path,
    root: Path,
    locality: str | None = None,
    sector: str | None = None,
    limit: int = 10,
    write_artifacts: bool = True,
    output_dir: Path | str | None = None,
) -> dict[str, Any]:
    """Backward-friendly alias for the RFC blackspot ranking workflow."""

    return rank_blackspots(
        data_dir,
        root,
        locality=locality,
        sector=sector,
        limit=limit,
        write_artifacts=write_artifacts,
        output_dir=output_dir,
    )


def investigate_intersection(
    data_dir: Path,
    root: Path,
    intersection_id: str | None = None,
    lat: float | None = None,
    lon: float | None = None,
    radius_meters: int = DEFAULT_RADIUS_METERS,
    include_satellite: bool = False,
) -> dict[str, Any]:
    """Run the diagrammed Infrastructure Safety Agent workflow for one location."""

    tool_trace: list[dict[str, Any]] = []
    location = _resolve_location(data_dir, intersection_id, lat, lon, tool_trace)
    resolved_lat = float(location["latitude"])
    resolved_lon = float(location["longitude"])

    tool_calls = {
        "get_crash_history": lambda: get_crash_history(data_dir, resolved_lat, resolved_lon, radius_meters),
        "get_citizen_reports": lambda: get_citizen_reports(data_dir, resolved_lat, resolved_lon, radius_meters),
        "get_traffic_data": lambda: get_traffic_data(data_dir, resolved_lat, resolved_lon, radius_meters),
        "get_infrastructure_context": lambda: get_infrastructure_context(data_dir, resolved_lat, resolved_lon, radius_meters),
    }
    if include_satellite:
        tool_calls["fetch_satellite_image"] = lambda: fetch_satellite_image(root, resolved_lat, resolved_lon)

    results: dict[str, Any] = {}
    with ThreadPoolExecutor(max_workers=len(tool_calls)) as executor:
        futures = {name: executor.submit(call) for name, call in tool_calls.items()}
        for name, future in futures.items():
            results[name] = future.result()
            tool_trace.append(
                {
                    "agent": "mcp_server",
                    "tool": name,
                    "mode": "parallel",
                    "status": "completed",
                    "radius_meters": radius_meters if name != "fetch_satellite_image" else None,
                }
            )

    citizen_analysis = _analyze_citizen_reports(results["get_citizen_reports"])
    risk_scoring = _score_risks(
        results["get_crash_history"],
        results["get_citizen_reports"],
        results["get_traffic_data"],
        results["get_infrastructure_context"],
    )
    recommendations = _rank_interventions(citizen_analysis, risk_scoring, results["get_infrastructure_context"])
    aggregation = _aggregate_outputs(citizen_analysis, risk_scoring, recommendations, results["get_infrastructure_context"])

    return {
        "status": "ok",
        "workflow": "infrastructure_safety_agent",
        "architecture": {
            "pattern": "hub_and_spoke",
            "conversational_layer": "Codex",
            "data_hub": "MCP server",
            "parallel_skills": [
                "citizen_report_analyzer",
                "risk_scoring",
                "cost_benefit",
            ],
        },
        "location": location,
        "radius_meters": radius_meters,
        "skill_outputs": {
            "citizen_report_analyzer": citizen_analysis,
            "risk_scoring": risk_scoring,
            "cost_benefit": {"ranked_options": recommendations},
        },
        "aggregation": aggregation,
        "recommendations": recommendations,
        "evidence": {
            "crashes": results["get_crash_history"],
            "citizen_reports": results["get_citizen_reports"],
            "traffic": results["get_traffic_data"],
            "infrastructure": results["get_infrastructure_context"],
            "satellite_image": results.get("fetch_satellite_image"),
        },
        "tool_trace": tool_trace,
        "limitations": [
            "Synthetic data is demo data and is not an authoritative municipal safety record.",
            "Scores are interpretable planning heuristics; field validation is required before implementation.",
            "Codex should use this bundle as evidence for conversation, not invent additional records.",
        ],
    }


def prioritize_intersections(
    data_dir: Path,
    root: Path,
    limit: int = 5,
    radius_meters: int = DEFAULT_RADIUS_METERS,
    near_school_only: bool = False,
) -> dict[str, Any]:
    """Rank intersections so Codex can answer city or sector prioritization prompts."""

    intersections = list_intersections(data_dir)["intersections"]
    ranked: list[dict[str, Any]] = []
    tool_trace: list[dict[str, Any]] = [
        {
            "agent": "infrastructure_safety_agent",
            "tool": "list_intersections",
            "status": "completed",
            "candidate_count": len(intersections),
        }
    ]

    with ThreadPoolExecutor(max_workers=6) as executor:
        futures = [
            executor.submit(
                investigate_intersection,
                data_dir,
                root,
                intersection_id=str(row["intersection_id"]),
                radius_meters=radius_meters,
                include_satellite=False,
            )
            for row in intersections
        ]
        for future in futures:
            investigation = future.result()
            summary = investigation["aggregation"]
            if near_school_only and summary["context_counts"]["schools"] == 0:
                continue
            ranked.append(
                {
                    "intersection_id": investigation["location"].get("intersection_id"),
                    "intersection_name": investigation["location"].get("intersection_name"),
                    "latitude": investigation["location"].get("latitude"),
                    "longitude": investigation["location"].get("longitude"),
                    "combined_risk_score": summary["combined_risk_score"],
                    "pedestrian_risk_score": summary["pedestrian_risk_score"],
                    "vehicle_risk_score": summary["vehicle_risk_score"],
                    "risk_level": summary["risk_level"],
                    "top_risk_signals": summary["top_risk_signals"],
                    "top_recommendation": investigation["recommendations"][0] if investigation["recommendations"] else None,
                    "context_counts": summary["context_counts"],
                }
            )

    ranked = sorted(ranked, key=lambda item: item["combined_risk_score"], reverse=True)
    selected = ranked[: max(1, min(limit, 25))]

    return {
        "status": "ok",
        "workflow": "prioritize_intersections",
        "radius_meters": radius_meters,
        "near_school_only": near_school_only,
        "candidate_count": len(ranked),
        "top_intersections": selected,
        "tool_trace": tool_trace
        + [
            {
                "agent": "infrastructure_safety_agent",
                "tool": "investigate_intersection",
                "mode": "parallel",
                "status": "completed",
                "result_count": len(ranked),
            }
        ],
        "limitations": [
            "Ranking is based on synthetic demo data and should be treated as planning support.",
            "The current sector filter is represented by available synthetic Iasi intersections.",
        ],
    }


def _resolve_location(
    data_dir: Path,
    intersection_id: str | None,
    lat: float | None,
    lon: float | None,
    tool_trace: list[dict[str, Any]],
) -> dict[str, Any]:
    if intersection_id:
        details = get_intersection_details(data_dir, intersection_id)
        tool_trace.append(
            {
                "agent": "infrastructure_safety_agent",
                "tool": "get_intersection_details",
                "status": "completed",
                "intersection_id": details["intersection_id"],
            }
        )
        return {
            "intersection_id": details["intersection_id"],
            "intersection_name": details["intersection_name"],
            "latitude": details["latitude"],
            "longitude": details["longitude"],
            "nearby_segment_ids": details["nearby_segment_ids"],
        }
    if lat is None or lon is None:
        raise ValueError("Provide intersection_id or both lat and lon.")
    return {
        "intersection_id": None,
        "intersection_name": "Custom coordinate point",
        "latitude": lat,
        "longitude": lon,
        "nearby_segment_ids": [],
    }


def _explain_score(components: dict[str, int], data_signals: list[Any]) -> list[dict[str, Any]]:
    evidence_by_component = {
        "crashes": "Crash count and severity history",
        "citizen_reports": "Citizen reports and reported severity",
        "exposure": "Vehicle, pedestrian, bicycle, and heavy-vehicle exposure",
        "infrastructure": "Sidewalk, lighting, speed, lane, and asset gaps",
        "visual": "Visual findings supplied by image analysis",
    }
    values_by_signal_name = {signal.name: signal.value for signal in data_signals}
    explanations = []
    for component, contribution in sorted(components.items(), key=lambda item: item[1], reverse=True):
        if contribution <= 0:
            continue
        explanations.append(
            {
                "factor": component,
                "contribution": contribution,
                "evidence": evidence_by_component.get(component, "Scoring component"),
                "supporting_value": _supporting_value(component, values_by_signal_name),
            }
        )
    return explanations[:3]


def _supporting_value(component: str, values_by_signal_name: dict[str, Any]) -> Any:
    if component == "crashes":
        return {
            "crash_count": values_by_signal_name.get("crash_count"),
            "severity_score": values_by_signal_name.get("severity_score"),
        }
    if component == "citizen_reports":
        return values_by_signal_name.get("citizen_report_weight")
    if component == "exposure":
        return {
            "average_vehicle_count": values_by_signal_name.get("average_vehicle_count"),
            "average_pedestrian_count": values_by_signal_name.get("average_pedestrian_count"),
        }
    if component == "infrastructure":
        return values_by_signal_name.get("infrastructure_gaps")
    return None


def _write_blackspot_artifacts(result: dict[str, Any], output_dir: Path) -> dict[str, str]:
    output_dir.mkdir(parents=True, exist_ok=True)
    stem = f"top_{result['limit']}_blackspots"
    csv_path = output_dir / f"{stem}.csv"
    markdown_path = output_dir / f"{stem}.md"
    json_path = output_dir / f"{stem}.json"

    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "rank",
                "segment_id",
                "segment_name",
                "midpoint_lat",
                "midpoint_lon",
                "risk_score",
                "risk_level",
                "top_risk_factors",
                "evidence_counts",
                "top_recommendation",
                "benefit_cost_ratio",
            ],
        )
        writer.writeheader()
        for item in result["top_segments"]:
            top_recommendation = item["recommendations"][0] if item["recommendations"] else {}
            top_cost_benefit = item["cost_benefit"][0] if item["cost_benefit"] else {}
            writer.writerow(
                {
                    "rank": item["rank"],
                    "segment_id": item["segment_id"],
                    "segment_name": item["segment_name"],
                    "midpoint_lat": item["midpoint"]["lat"],
                    "midpoint_lon": item["midpoint"]["lon"],
                    "risk_score": item["risk_score"],
                    "risk_level": item["risk_level"],
                    "top_risk_factors": "; ".join(factor["factor"] for factor in item["top_risk_factors"]),
                    "evidence_counts": json.dumps(item["evidence_counts"], ensure_ascii=False),
                    "top_recommendation": top_recommendation.get("action", ""),
                    "benefit_cost_ratio": top_cost_benefit.get("benefit_cost_ratio", ""),
                }
            )

    markdown_path.write_text(_build_blackspot_markdown(result), encoding="utf-8")
    json_path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    return {
        "csv_report": str(csv_path),
        "markdown_report": str(markdown_path),
        "json_report": str(json_path),
    }


def _build_blackspot_markdown(result: dict[str, Any]) -> str:
    lines = [
        "# Top Road Safety Blackspots",
        "",
        f"Locality: {result['locality']}",
        f"Sector: {result['sector'] or 'all synthetic demo sectors'}",
        f"Candidates scored: {result['candidate_count']}",
        "",
        "## Ranked Segments",
    ]
    for item in result["top_segments"]:
        recommendation = item["recommendations"][0]["action"] if item["recommendations"] else "Run field inspection"
        factors = ", ".join(factor["factor"] for factor in item["top_risk_factors"]) or "limited evidence"
        lines.extend(
            [
                "",
                f"### {item['rank']}. {item['segment_id']} - {item['segment_name']}",
                f"- Risk: {item['risk_score']}/100 ({item['risk_level']})",
                f"- Main factors: {factors}",
                f"- Evidence: {item['evidence_counts']['crashes']} crashes, {item['evidence_counts']['citizen_reports']} citizen reports, {item['evidence_counts']['traffic_counts']} traffic counts",
                f"- Recommended first action: {recommendation}",
            ]
        )
    lines.extend(["", "## Limitations"])
    lines.extend(f"- {item}" for item in result["limitations"])
    return "\n".join(lines) + "\n"


def _analyze_citizen_reports(reports: dict[str, Any]) -> dict[str, Any]:
    rows = reports["rows"]
    high_severity = [row for row in rows if str(row.get("severity_reported", "")).lower() == "high"]
    unresolved = [row for row in rows if str(row.get("status", "")).lower() != "resolved"]
    risk_signals = [
        {
            "signal": report_type,
            "count": count,
            "evidence": f"{count} citizen report(s) tagged as {report_type}",
        }
        for report_type, count in sorted(
            reports["report_type_counts"].items(),
            key=lambda item: item[1],
            reverse=True,
        )
    ]
    return {
        "focus": "citizen and crash report risk patterns at crossroads",
        "record_count": reports["record_count"],
        "high_severity_count": len(high_severity),
        "unresolved_count": len(unresolved),
        "risk_signals": risk_signals,
    }


def _score_risks(
    crashes: dict[str, Any],
    reports: dict[str, Any],
    traffic: dict[str, Any],
    infrastructure: dict[str, Any],
) -> dict[str, Any]:
    crash_rows = crashes["rows"]
    report_rows = reports["rows"]
    road_segments = infrastructure["road_segments"]
    infra_summary = infrastructure["summary"]

    severity_weight = sum({"minor": 1, "serious": 3, "fatal": 6}.get(str(row.get("severity", "")), 1) for row in crash_rows)
    vehicle_to_vehicle = [
        row
        for row in crash_rows
        if _looks_vehicle_to_vehicle(str(row.get("vehicle_types_involved", "")))
    ]
    pedestrian_crashes = [
        row
        for row in crash_rows
        if "pedestrian" in str(row.get("vehicle_types_involved", "")).lower()
    ]
    dangerous_crossing_reports = sum(
        1
        for row in report_rows
        if str(row.get("report_type", "")).lower() in {"dangerous_crossing", "lighting", "signage"}
    )

    avg_vehicle = safe_int(traffic.get("avg_vehicle_count"))
    avg_pedestrian = safe_int(traffic.get("avg_pedestrian_count"))
    avg_bicycle = safe_int(traffic.get("avg_bicycle_count"))

    segment_penalty = 0
    for segment in road_segments:
        segment_penalty += 8 if str(segment.get("has_sidewalk", "")).lower() != "yes" else 0
        segment_penalty += 7 if str(segment.get("has_street_lighting", "")).lower() != "yes" else 0
        segment_penalty += 5 if safe_int(segment.get("speed_limit_kph")) >= 50 else 0
        segment_penalty += 4 if safe_int(segment.get("lanes")) >= 4 else 0

    pedestrian_score = min(
        100,
        len(pedestrian_crashes) * 14
        + dangerous_crossing_reports * 7
        + int(avg_pedestrian / 25)
        + int(avg_bicycle / 20)
        + infra_summary["school_count"] * 8
        + infra_summary["transport_stop_count"] * 5
        + segment_penalty,
    )
    vehicle_score = min(
        100,
        severity_weight * 5
        + len(vehicle_to_vehicle) * 10
        + int(avg_vehicle / 80)
        + segment_penalty,
    )
    combined = min(100, int(round(pedestrian_score * 0.55 + vehicle_score * 0.45)))

    top_signals = _top_signals(crashes, reports, traffic, infrastructure, pedestrian_score, vehicle_score)
    return {
        "pedestrian_risk_score": pedestrian_score,
        "vehicle_risk_score": vehicle_score,
        "combined_risk_score": combined,
        "risk_level": _risk_level(combined),
        "components": {
            "severity_weight": severity_weight,
            "vehicle_to_vehicle_crashes": len(vehicle_to_vehicle),
            "pedestrian_crashes": len(pedestrian_crashes),
            "avg_vehicle_count": avg_vehicle,
            "avg_pedestrian_count": avg_pedestrian,
            "avg_bicycle_count": avg_bicycle,
            "infrastructure_penalty": min(40, segment_penalty),
        },
        "top_risk_signals": top_signals,
    }


def _rank_interventions(
    citizen_analysis: dict[str, Any],
    risk_scoring: dict[str, Any],
    infrastructure: dict[str, Any],
) -> list[dict[str, Any]]:
    options = []
    signals = set(risk_scoring["top_risk_signals"])
    asset_counts = infrastructure["summary"]["asset_type_counts"]

    if risk_scoring["pedestrian_risk_score"] >= 35 or {"dangerous_crossing", "pedestrian_exposure"} & signals:
        options.append(_intervention("Refresh crossings and add reflective pedestrian signs", "crossing", "low", 8))
    if "poor_lighting" in signals or asset_counts.get("damaged_light", 0):
        options.append(_intervention("Improve lighting at crossings and conflict points", "lighting", "medium", 7))
    if "speed_management" in signals:
        options.append(_intervention("Install speed calming and advance warning signs", "traffic_calming", "medium", 8))
    if "signage" in signals or "inadequate_signage" in signals:
        options.append(_intervention("Audit and replace missing or obstructed signs", "signage", "low", 6))
    if infrastructure["summary"]["school_count"] or infrastructure["summary"]["transport_stop_count"]:
        options.append(_intervention("Mark a protected pedestrian zone near schools or stops", "vulnerable_users", "low", 7))
    if not options:
        options.append(_intervention("Run a field inspection and refresh basic markings", "inspection", "low", 4))

    unresolved = citizen_analysis["unresolved_count"]
    level_bonus = {"low": 0, "medium": 1, "high": 2, "critical": 3}[risk_scoring["risk_level"]]
    for option in options:
        cost_penalty = {"low": 1, "medium": 2, "high": 4}[option["cost_level"]]
        option["benefit_score"] = min(10, option["base_benefit"] + level_bonus + min(2, unresolved))
        option["benefit_cost_ratio"] = round(option["benefit_score"] / cost_penalty, 2)
        option["uncertainty"] = "medium" if risk_scoring["combined_risk_score"] < 35 else "low"
        option.pop("base_benefit")

    return sorted(options, key=lambda item: item["benefit_cost_ratio"], reverse=True)


def _aggregate_outputs(
    citizen_analysis: dict[str, Any],
    risk_scoring: dict[str, Any],
    recommendations: list[dict[str, Any]],
    infrastructure: dict[str, Any],
) -> dict[str, Any]:
    return {
        "combined_risk_score": risk_scoring["combined_risk_score"],
        "pedestrian_risk_score": risk_scoring["pedestrian_risk_score"],
        "vehicle_risk_score": risk_scoring["vehicle_risk_score"],
        "risk_level": risk_scoring["risk_level"],
        "top_risk_signals": risk_scoring["top_risk_signals"],
        "citizen_report_signal_count": len(citizen_analysis["risk_signals"]),
        "top_recommendation": recommendations[0] if recommendations else None,
        "context_counts": {
            "citizen_reports": citizen_analysis["record_count"],
            "schools": infrastructure["summary"]["school_count"],
            "transport_stops": infrastructure["summary"]["transport_stop_count"],
        },
    }


def _top_signals(
    crashes: dict[str, Any],
    reports: dict[str, Any],
    traffic: dict[str, Any],
    infrastructure: dict[str, Any],
    pedestrian_score: int,
    vehicle_score: int,
) -> list[str]:
    signals: list[str] = []
    signals.extend(
        report_type
        for report_type, _count in sorted(
            reports["report_type_counts"].items(),
            key=lambda item: item[1],
            reverse=True,
        )[:3]
    )
    if crashes["record_count"]:
        signals.append("crash_history")
    if pedestrian_score >= vehicle_score:
        signals.append("pedestrian_exposure")
    else:
        signals.append("vehicle_conflict")
    if traffic["avg_vehicle_count"] >= 900:
        signals.append("high_vehicle_volume")
    if traffic["avg_pedestrian_count"] >= 150:
        signals.append("high_pedestrian_volume")
    if infrastructure["summary"]["school_count"] or infrastructure["summary"]["transport_stop_count"]:
        signals.append("vulnerable_user_context")
    if any(str(row.get("has_street_lighting", "")).lower() != "yes" for row in infrastructure["road_segments"]):
        signals.append("poor_lighting")
    if any(safe_int(row.get("speed_limit_kph")) >= 50 for row in infrastructure["road_segments"]):
        signals.append("speed_management")
    return list(dict.fromkeys(signals))[:8]


def _intervention(action: str, intervention_type: str, cost_level: str, base_benefit: int) -> dict[str, Any]:
    return {
        "action": action,
        "intervention_type": intervention_type,
        "priority": "high" if base_benefit >= 7 else "medium",
        "cost_level": cost_level,
        "base_benefit": base_benefit,
        "rationale": "Selected from aggregated crash, report, exposure, and infrastructure signals.",
        "expected_impact": "Reduce conflict likelihood and improve clarity for vulnerable road users.",
    }


def _looks_vehicle_to_vehicle(vehicle_types: str) -> bool:
    values = [item for item in vehicle_types.lower().split("|") if item]
    motorized = {"car", "truck", "bus", "motorcycle", "van", "heavy_vehicle"}
    return sum(1 for value in values if value in motorized) >= 2


def _risk_level(score: int) -> str:
    if score >= 75:
        return "critical"
    if score >= 55:
        return "high"
    if score >= 35:
        return "medium"
    return "low"
