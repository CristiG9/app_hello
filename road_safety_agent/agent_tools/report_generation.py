"""Report generation for JSON and Markdown artifacts."""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

from road_safety_agent.core.models import AnalysisReport, Recommendation, ScoreResult, SegmentContext, VisualFinding


def build_markdown(
    segment_context: SegmentContext,
    score: ScoreResult,
    findings: list[VisualFinding],
    recommendations: list[Recommendation],
    limitations: list[str],
    cost_benefit: list[dict[str, object]] | None = None,
) -> str:
    segment = segment_context.segment
    intersection = segment_context.nearest_intersection or {}
    lines = [
        "# Road Safety Intersection Analysis",
        "",
        f"Segment: {segment.get('segment_id')} - {segment.get('segment_name')}",
        f"Nearest intersection: {intersection.get('intersection_name', 'unknown')}",
        f"Risk: {score.risk_score}/100 ({score.risk_level})",
        "",
        "## Top Risks",
    ]
    lines.extend(f"- {item}" for item in score.top_risks)
    lines.extend(["", "## Visual Findings"])
    lines.extend(
        f"- {item.signal}: confidence {item.confidence:.2f}; {item.evidence}"
        for item in findings
    )
    lines.extend(["", "## Data Signals"])
    lines.extend(
        f"- {item.name}: {item.value} (contribution {item.contribution})"
        for item in score.data_signals
    )
    lines.extend(["", "## Recommendations"])
    lines.extend(
        f"- [{item.priority}/{item.cost_level}] {item.action}: {item.rationale}"
        for item in recommendations
    )
    lines.extend(["", "## Cost-Benefit"])
    rows = cost_benefit or []
    if rows:
        lines.extend(
            f"- {item['action']}: benefit/cost {item['benefit_cost_ratio']}"
            for item in rows
        )
    else:
        lines.append("- Not computed.")
    lines.extend(["", "## Limitations"])
    lines.extend(f"- {item}" for item in limitations)
    return "\n".join(lines) + "\n"


def write_artifacts(report: AnalysisReport, output_dir: Path, stem: str) -> dict[str, str]:
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / f"{stem}.json"
    markdown_path = output_dir / f"{stem}.md"
    json_path.write_text(json.dumps(report.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
    markdown_path.write_text(report.markdown, encoding="utf-8")
    return {
        "json_report": str(json_path),
        "markdown_report": str(markdown_path),
    }


def dataclass_list(items: list) -> list[dict]:
    return [asdict(item) for item in items]
