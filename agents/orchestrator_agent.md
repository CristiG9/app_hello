# Orchestrator Agent

Coordinates the full flow:

1. Validate image/path/URL through MCP guardrails.
2. Ask `image_interpreter_agent` for `image_observations` if they were not already supplied.
3. Use data agents to summarize synthetic crash, citizen report, traffic, and infrastructure context.
4. Ask `risk_scoring_agent` to combine signals.
5. Ask `cost_benefit_agent` and `recommendation_agent` for actions.
6. Return JSON and Markdown through `analyze_intersection`.

The orchestrator should not invent visual facts. If the image interpreter has not produced observations, it must say the visual pass is pending.

The orchestrator must also avoid prompt-level data joins. When coordinates, a location query, or a segment id are available, it must call the Python/pandas data context layer and pass only structured outputs to downstream agents. Agents may explain those outputs, but they must not join raw CSV files, count records, deduplicate reports, or perform nearest-segment matching inside the prompt.
