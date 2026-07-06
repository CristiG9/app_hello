"""Image interpretation adapter.

The actual image understanding is expected to be done by the Antigravity
image_interpretation skill/agent. This module only validates and normalizes that
agent's observations for downstream scoring.
"""

from __future__ import annotations

from road_safety_agent.core.models import ImageContext, VisualFinding


def interpret_image(context: ImageContext, image_observations: dict | None = None) -> list[VisualFinding]:
    if image_observations:
        findings = [
            _finding_from_observation(item)
            for item in image_observations.get("visual_findings", [])
            if isinstance(item, dict) and item.get("signal")
        ]
        if findings:
            return findings

    if context.source_type == "url":
        base = [
            VisualFinding(
                signal="image_interpretation_required",
                confidence=1.0,
                evidence="No image_observations were supplied. The Antigravity image_interpreter_agent must inspect the image.",
                risk_weight=0,
                limitation="Do not infer pedestrians, vehicles, markings, or signs without a vision observation.",
            )
        ]
        if context.zoom and context.zoom >= 18:
            base.append(
                VisualFinding(
                    signal="high_zoom_intersection_context",
                    confidence=0.6,
                    evidence=f"Static map zoom={context.zoom} is suitable for intersection-level review.",
                    risk_weight=0,
                    limitation="Zoom metadata is not a substitute for visual detection.",
                )
            )
        return base

    return [
        VisualFinding(
            signal="image_interpretation_required",
            confidence=1.0,
            evidence="Local image is available, but no image_observations were supplied.",
            risk_weight=0,
            limitation="Run the image_interpreter_agent first or pass its observations to analyze_intersection.",
        )
    ]


def _finding_from_observation(item: dict) -> VisualFinding:
    return VisualFinding(
        signal=str(item["signal"]),
        confidence=_clamp_float(item.get("confidence", 0.5)),
        evidence=str(item.get("evidence", "reported by image_interpreter_agent")),
        risk_weight=max(0, min(12, int(item.get("risk_weight", 0)))),
        limitation=str(item.get("limitation", "")),
    )


def _clamp_float(value: object) -> float:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        parsed = 0.5
    return max(0.0, min(1.0, parsed))
