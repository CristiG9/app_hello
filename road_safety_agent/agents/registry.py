"""Agent and skill registry used by the orchestrator and documentation."""

from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any

from road_safety_agent.core.models import project_root


@dataclass(frozen=True)
class AgentSpec:
    name: str
    skill: str
    role: str
    output: str
    dependencies: tuple[str, ...] = ()


AGENTS = [
    AgentSpec(
        name="image_interpreter_agent",
        skill="skills/11_image_interpreter_agent/SKILL.md",
        role="Inspect the raw intersection image and produce visual risk observations.",
        output="image_observations.visual_findings",
        dependencies=("skills/01_image_interpretation/SKILL.md",),
    ),
    AgentSpec(
        name="data_context_agent",
        skill="skills/10_data_context_agent/SKILL.md",
        role="Summarize synthetic crash, citizen report, traffic, and infrastructure context.",
        output="structured evidence counts, distributions, and context summaries",
        dependencies=(
            "skills/02_crash_data_analysis/SKILL.md",
            "skills/03_citizen_report_analysis/SKILL.md",
        ),
    ),
    AgentSpec(
        name="risk_scoring_agent",
        skill="skills/12_risk_scoring_agent/SKILL.md",
        role="Combine visual, crash, report, traffic, and infrastructure signals.",
        output="risk_score, risk_level, top_risks",
        dependencies=("skills/04_risk_scoring/SKILL.md",),
    ),
    AgentSpec(
        name="recommendation_agent",
        skill="skills/13_recommendation_agent/SKILL.md",
        role="Produce municipal infrastructure recommendations and cost-benefit priorities.",
        output="ranked recommendations with cost-benefit signals",
        dependencies=(
            "skills/05_cost_benefit_analysis/SKILL.md",
            "skills/06_infrastructure_recommendation/SKILL.md",
        ),
    ),
    AgentSpec(
        name="report_generation_agent",
        skill="skills/14_report_generation_agent/SKILL.md",
        role="Assemble the final JSON and Markdown report for a council stakeholder.",
        output="Markdown, CSV, JSON, and council-ready summaries",
        dependencies=("skills/07_report_generation/SKILL.md",),
    ),
    AgentSpec(
        name="infrastructure_safety_agent",
        skill="skills/09_orchestrator_agent/SKILL.md",
        role="Codex-facing orchestrator for city, sector, and intersection safety conversations.",
        output="aggregated risk scores, tool trace, and prioritized infrastructure recommendations",
        dependencies=("skills/08_infrastructure_safety_orchestrator/SKILL.md",),
    ),
]


def agent_trace() -> list[dict[str, Any]]:
    root = project_root()
    trace = []
    for agent in AGENTS:
        item: dict[str, Any] = asdict(agent)
        item["skill_exists"] = str((root / agent.skill).exists()).lower()
        item["dependencies_exist"] = str(all((root / skill).exists() for skill in agent.dependencies)).lower()
        trace.append(item)
    return trace


def assert_skill_files_exist(root: Path | None = None) -> None:
    base = root or project_root()
    required = [agent.skill for agent in AGENTS]
    required.extend(skill for agent in AGENTS for skill in agent.dependencies)
    missing = [skill for skill in required if not (base / skill).exists()]
    if missing:
        raise FileNotFoundError(f"Missing skill files: {', '.join(missing)}")
