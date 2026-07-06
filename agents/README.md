# Agents

These files are legacy role notes. The genuine callable project skills now live under `skills/`:

- `skills/09_orchestrator_agent/SKILL.md`: coordinates blackspot ranking, intersection investigation, image analysis, and MCP tool selection.
- `skills/10_data_context_agent/SKILL.md`: explains crash, citizen report, traffic, and infrastructure evidence.
- `skills/11_image_interpreter_agent/SKILL.md`: produces `image_observations` from road or intersection imagery.
- `skills/12_risk_scoring_agent/SKILL.md`: explains deterministic risk scores and top contributors.
- `skills/13_recommendation_agent/SKILL.md`: turns risk drivers into low-cost countermeasures and cost-benefit priorities.
- `skills/14_report_generation_agent/SKILL.md`: packages council-facing Markdown, JSON, CSV, and demo summaries.

The original specialist skills in `skills/01_*` through `skills/08_*` remain reusable dependencies. The Python runtime exposes MCP tools such as `rank_blackspots`, `investigate_intersection`, and `analyze_intersection`; reports include `agent_trace` so demos can show which callable skills participated.
