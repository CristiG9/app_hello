# Codex Conversational Setup

This project is designed so Codex can act as the conversational layer while the local Python MCP server acts as the structured road safety tool hub.

## Runtime Roles

- Codex: conversation, planning, follow-up questions, tool selection, and final explanation.
- Infrastructure Safety Agent skill: Codex-facing playbook for road safety investigations.
- MCP server: deterministic data hub for synthetic data, satellite imagery, risk signals, and recommendation bundles.
- Specialist tools: crash history, citizen reports, traffic counts, infrastructure context, risk scoring, and cost-benefit ranking.

## Recommended MCP Setup

Use the stdio MCP server:

```powershell
py -3 -m road_safety_agent.mcp_server
```

For MCP Inspector or Codex MCP configuration, use:

```json
{
  "command": "py",
  "args": ["-3", "-m", "road_safety_agent.mcp_server"],
  "env": {
    "PYTHONPATH": "C:\\Users\\cghiuta\\Desktop\\Vibe-Coding",
    "GOOGLE_MAPS_API_KEY": "optional-local-key"
  }
}
```

Keep live API keys out of committed files.

## Best Conversational Prompts

Use these prompts in Codex after the MCP server is connected.

```text
Investigate INT004 and explain the top pedestrian and vehicle risk drivers.
```

```text
Prioritize the top 5 intersections for low-cost infrastructure fixes.
```

```text
Find intersections near schools and recommend the first three interventions.
```

```text
Compare INT001 and INT004. Which should the city inspect first, and why?
```

```text
Show me the evidence behind the recommendation for INT004.
```

## Tool Selection Guide

- Single known intersection: call `investigate_intersection`.
- Unknown location or discovery: call `list_intersections`, then ask a clarifying question or call `get_intersection_details`.
- City or sector triage: call `prioritize_intersections`.
- Evidence drill-down: call the specialist tools directly.
- Satellite imagery: call `fetch_satellite_image` only when imagery is relevant.

## Expected Answer Shape

Codex should answer with:

- the concise recommendation;
- the top risk drivers;
- the tool-backed evidence counts;
- the first low-cost intervention;
- relevant limitations.

Codex should rely on visible tool outputs such as `tool_trace`, `skill_outputs`, and `aggregation`, not invented data.
