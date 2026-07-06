"""Interpretable risk scoring skill."""

from __future__ import annotations

from collections import Counter

from road_safety_agent.agent_tools.data_context import boolish, safe_float, safe_int
from road_safety_agent.core.models import DataSignal, ScoreResult, SegmentContext, VisualFinding

SEVERITY_WEIGHTS = {"minor": 1, "serious": 3, "fatal": 6}
REPORT_WEIGHTS = {"low": 1, "medium": 2, "high": 4}


def score_segment(context: SegmentContext, findings: list[VisualFinding]) -> ScoreResult:
    severity_score = sum(SEVERITY_WEIGHTS.get(row.get("severity", ""), 1) for row in context.crash_rows)
    crash_count = len(context.crash_rows)
    report_score_raw = sum(REPORT_WEIGHTS.get(row.get("severity_reported", ""), 1) for row in context.citizen_report_rows)

    avg_vehicle = _average(context.traffic_rows, "vehicle_count")
    avg_pedestrian = _average(context.traffic_rows, "pedestrian_count")
    avg_bicycle = _average(context.traffic_rows, "bicycle_count")
    avg_heavy = _average(context.traffic_rows, "heavy_vehicle_percentage")

    segment = context.segment
    lanes = safe_int(segment.get("lanes"))
    speed = safe_int(segment.get("speed_limit_kph"))
    no_sidewalk = not boolish(segment.get("has_sidewalk"))
    no_lighting = not boolish(segment.get("has_street_lighting"))
    missing_assets = [row for row in context.asset_rows if row.get("asset_type", "").lower() in {"missing_warning_sign", "damaged_sign"}]

    components = {
        "crashes": min(35, severity_score * 4 + crash_count * 2),
        "citizen_reports": min(20, report_score_raw * 4),
        "exposure": min(20, int(avg_vehicle / 140 + avg_pedestrian / 35 + avg_bicycle / 25 + avg_heavy)),
        "infrastructure": min(
            18,
            (8 if no_sidewalk else 0)
            + (7 if no_lighting else 0)
            + (5 if speed >= 50 else 0)
            + (4 if lanes >= 4 else 0)
            + (4 if missing_assets else 0),
        ),
        "visual": min(12, sum(max(0, item.risk_weight) for item in findings)),
    }
    total = min(100, sum(components.values()))
    level = _risk_level(total)

    signals = [
        DataSignal("crash_count", crash_count, components["crashes"], f"{crash_count} synthetic crashes near the selected segment/intersection"),
        DataSignal("severity_score", severity_score, components["crashes"], "Weighted minor=1, serious=3, fatal=6"),
        DataSignal("citizen_report_weight", report_score_raw, components["citizen_reports"], "Citizen reports near segment"),
        DataSignal("average_vehicle_count", round(avg_vehicle, 1), components["exposure"], "Traffic count exposure proxy"),
        DataSignal("average_pedestrian_count", round(avg_pedestrian, 1), components["exposure"], "Pedestrian exposure proxy"),
        DataSignal("infrastructure_gaps", _infra_gap_names(no_sidewalk, no_lighting, speed, lanes, missing_assets), components["infrastructure"], "Road segment attributes and assets"),
    ]

    top_risks = _top_risks(context, findings, no_sidewalk, no_lighting, speed, lanes)
    return ScoreResult(total, level, components, signals, top_risks)


def score_image_only(findings: list[VisualFinding]) -> ScoreResult:
    visual_score = min(60, sum(max(0, item.risk_weight) for item in findings) * 3)
    components = {
        "crashes": 0,
        "citizen_reports": 0,
        "exposure": 0,
        "infrastructure": 0,
        "visual": visual_score,
    }
    signals = [
        DataSignal(
            "data_context",
            "not_available_without_coordinates",
            0,
            "No lat/lon was supplied, so synthetic crash/report/traffic data was not joined.",
        )
    ]
    top_risks = [
        item.signal
        for item in findings
        if item.signal != "image_interpretation_required" and item.risk_weight > 0
    ][:6]
    return ScoreResult(visual_score, _risk_level(visual_score), components, signals, top_risks)


def _average(rows: list[dict[str, str]], field: str) -> float:
    values = [safe_float(row.get(field)) for row in rows if row.get(field) not in (None, "")]
    return sum(values) / len(values) if values else 0.0


def _risk_level(score: int) -> str:
    if score >= 75:
        return "critical"
    if score >= 55:
        return "high"
    if score >= 35:
        return "medium"
    return "low"


def _infra_gap_names(no_sidewalk: bool, no_lighting: bool, speed: int, lanes: int, missing_assets: list[dict[str, str]]) -> list[str]:
    gaps = []
    if no_sidewalk:
        gaps.append("missing_or_unknown_sidewalk")
    if no_lighting:
        gaps.append("missing_or_unknown_street_lighting")
    if speed >= 50:
        gaps.append("higher_speed_limit")
    if lanes >= 4:
        gaps.append("wide_multilane_road")
    if missing_assets:
        gaps.append("asset_issue")
    return gaps


def _top_risks(
    context: SegmentContext,
    findings: list[VisualFinding],
    no_sidewalk: bool,
    no_lighting: bool,
    speed: int,
    lanes: int,
) -> list[str]:
    risks: list[str] = []
    factors = Counter()
    for crash in context.crash_rows:
        for item in crash.get("contributing_factors", "").split("|"):
            if item:
                factors[item] += 1
    for report in context.citizen_report_rows:
        if report.get("report_type"):
            factors[report["report_type"]] += 1
    risks.extend([factor for factor, _count in factors.most_common(3)])
    if no_lighting:
        risks.append("poor_lighting")
    if no_sidewalk:
        risks.append("pedestrian_exposure")
    if speed >= 50:
        risks.append("speed_management")
    if lanes >= 4:
        risks.append("crossing_complexity")
    risks.extend(item.signal for item in findings if item.risk_weight >= 4)
    return list(dict.fromkeys(risks))[:6]
