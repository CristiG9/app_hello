"""Rule-based low-cost countermeasure recommendation skill."""

from __future__ import annotations

from road_safety_agent.core.models import Recommendation, ScoreResult, SegmentContext


def recommend_countermeasures(context: SegmentContext, score: ScoreResult) -> list[Recommendation]:
    risks = set(score.top_risks)
    recommendations: list[Recommendation] = []

    if {"poor_lighting", "lighting"} & risks:
        recommendations.append(
            Recommendation(
                action="Improve lighting at the crossing and conflict points",
                priority=_priority(score.risk_level),
                cost_level="medium",
                rationale="Night or low-visibility signals appear in crashes, reports, or infrastructure gaps.",
                expected_impact="Improve pedestrian visibility and reduce night-time conflict risk.",
            )
        )

    if {"speeding", "speed_management"} & risks:
        recommendations.append(
            Recommendation(
                action="Add low-cost speed calming and advance warning signs",
                priority=_priority(score.risk_level),
                cost_level="medium",
                rationale="Speeding or higher-speed road context is a recurring risk driver.",
                expected_impact="Lower approach speeds and improve driver reaction time.",
            )
        )

    if {"dangerous_crossing", "faded_crossing", "pedestrian_exposure", "crossing_complexity"} & risks:
        recommendations.append(
            Recommendation(
                action="Refresh crossing markings and add reflective pedestrian signs",
                priority=_priority(score.risk_level),
                cost_level="low",
                rationale="Pedestrian exposure and crossing complexity need immediate visual guidance.",
                expected_impact="Make crossing priority clearer for drivers and pedestrians.",
            )
        )

    if {"inadequate_signage", "signage"} & risks:
        recommendations.append(
            Recommendation(
                action="Audit and replace missing or obstructed signs",
                priority="high" if score.risk_level in {"high", "critical"} else "medium",
                cost_level="low",
                rationale="Reports or crash factors indicate signage quality problems.",
                expected_impact="Reduce ambiguity at decision points.",
            )
        )

    if context.school_rows or context.transport_stop_rows:
        recommendations.append(
            Recommendation(
                action="Mark a short protected pedestrian zone near schools or stops",
                priority="medium",
                cost_level="low",
                rationale="Nearby schools or public transport stops increase vulnerable road user exposure.",
                expected_impact="Channel pedestrian movement to safer crossing points.",
            )
        )

    if not recommendations:
        recommendations.append(
            Recommendation(
                action="Run a field inspection and refresh basic markings",
                priority="medium",
                cost_level="low",
                rationale="The model found limited evidence, so a low-cost inspection is the safest first action.",
                expected_impact="Improve data quality before committing larger budget.",
            )
        )

    return recommendations[:5]


def _priority(level: str) -> str:
    if level == "critical":
        return "critical"
    if level == "high":
        return "high"
    return "medium"
