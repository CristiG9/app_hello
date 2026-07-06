"""Shared data models for the road safety agent."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class VisualFinding:
    signal: str
    confidence: float
    evidence: str
    risk_weight: int
    limitation: str = ""


@dataclass(frozen=True)
class DataSignal:
    name: str
    value: Any
    contribution: int
    evidence: str


@dataclass(frozen=True)
class Recommendation:
    action: str
    priority: str
    cost_level: str
    rationale: str
    expected_impact: str


@dataclass(frozen=True)
class ImageContext:
    original_reference: str
    safe_reference: str
    source_type: str
    local_path: str | None = None
    lat: float | None = None
    lon: float | None = None
    zoom: int | None = None
    maptype: str | None = None
    warnings: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class SegmentContext:
    segment: dict[str, str]
    nearest_intersection: dict[str, str] | None
    distance_km: float | None
    outside_data_coverage: bool
    crash_rows: list[dict[str, str]]
    traffic_rows: list[dict[str, str]]
    citizen_report_rows: list[dict[str, str]]
    school_rows: list[dict[str, str]]
    transport_stop_rows: list[dict[str, str]]
    asset_rows: list[dict[str, str]]


@dataclass(frozen=True)
class ScoreResult:
    risk_score: int
    risk_level: str
    components: dict[str, int]
    data_signals: list[DataSignal]
    top_risks: list[str]


@dataclass(frozen=True)
class AnalysisReport:
    status: str
    input: dict[str, Any]
    risk_score: int
    risk_level: str
    visual_findings: list[VisualFinding]
    data_signals: list[DataSignal]
    top_risks: list[str]
    recommendations: list[Recommendation]
    evidence: dict[str, Any]
    limitations: list[str]
    artifacts: dict[str, str]
    markdown: str
    security_warnings: list[str]
    agent_trace: list[dict[str, str]]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def project_root() -> Path:
    return Path(__file__).resolve().parents[2]
