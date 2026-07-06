"""Cost-benefit analysis skill adapter."""

from __future__ import annotations

from road_safety_agent.core.models import Recommendation, ScoreResult


def estimate_cost_benefit(recommendations: list[Recommendation], score: ScoreResult) -> list[dict[str, object]]:
    level_multiplier = {"low": 1, "medium": 2, "high": 3, "critical": 4}.get(score.risk_level, 1)
    cost_penalty = {"low": 1, "medium": 2, "high": 4}.get
    rows = []
    for recommendation in recommendations:
        benefit = min(10, level_multiplier * 2 + _impact_bonus(recommendation.expected_impact))
        cost = cost_penalty(recommendation.cost_level, 2)
        rows.append(
            {
                "action": recommendation.action,
                "cost_level": recommendation.cost_level,
                "benefit_score": benefit,
                "cost_score": cost,
                "benefit_cost_ratio": round(benefit / cost, 2),
            }
        )
    return sorted(rows, key=lambda item: item["benefit_cost_ratio"], reverse=True)


def _impact_bonus(text: str) -> int:
    lowered = text.lower()
    if "pedestrian" in lowered:
        return 2
    if "speed" in lowered:
        return 2
    return 1
