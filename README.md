# Romania Road Safety Agent

Codex-ready prototype for the Kaggle AI Agents capstone. The agent helps a local council inspect crossroads and urban areas, combine synthetic crash/infrastructure/citizen data, rank risk, and propose low-cost countermeasures.

The main runtime is Codex or another MCP-capable agent platform using a local Python stdio MCP server. Codex acts as the conversational layer, while the MCP server provides the structured road safety tools.

```text
rank_blackspots(locality?, sector?, limit?, write_artifacts?, output_dir?)
investigate_intersection(intersection_id?, lat?, lon?, radius_meters?, include_satellite?)
prioritize_intersections(limit?, radius_meters?, near_school_only?)
analyze_intersection(image_url_or_path, locality?, lat?, lon?, image_observations?, options?)
```

The image itself is not expected to come with metadata. The intended Antigravity flow is:

1. `image_interpreter_agent` inspects the raw image using `skills/01_image_interpretation/SKILL.md`.
2. It returns `image_observations` with visual findings, evidence, confidence, and limitations.
3. `analyze_intersection` combines those observations with synthetic crash/report/traffic/context data.

Static Maps URLs may provide coordinates, but API keys are redacted from outputs. Three PNG test images are included under `samples/`, and observation fixtures under `samples/observations/` show the shape expected from the image skill.

## Architecture

```text
Codex conversation
  -> Infrastructure Safety Agent skill
  -> MCP server as data/tool hub
  -> parallel specialist workflows
      -> citizen_report_analyzer
      -> risk_scoring
      -> cost_benefit
  -> aggregate results
  -> infrastructure recommendations
```

Course concepts demonstrated:

- Agent / multi-agent design through specialist agents coordinated by Codex and high-level MCP workflows.
- MCP server for the public tool surface used by Codex, MCP Inspector, Antigravity, or another MCP client.
- Agent skills in `skills/` for image interpretation, crash analysis, citizen report analysis, scoring, cost-benefit, recommendations, and reporting.
- Hub-and-spoke architecture where the MCP server centralizes synthetic data access and specialist skills request structured outputs.
- Security features for path validation, URL scheme validation, secret redaction, and deterministic no-key fallback.
- Deployability through a local Python package with CLI and stdio MCP entrypoints.

## Run Locally

From this folder:

```powershell
py -m road_safety_agent.cli blackspots --locality Iasi --limit 10
```

This is the main RFC demo flow: select locality/sector, rank the top risky road segments, explain risk drivers, recommend low-cost countermeasures, and export Markdown/CSV/JSON under `reports/`.

```powershell
$env:GOOGLE_MAPS_API_KEY="your-google-maps-key"
py -m road_safety_agent.cli analyze --coordinates "47.126256,27.632341" --locality Iasi
```

You can also ask for a named zone or intersection. This uses Google Geocoding first, then downloads the satellite image:

```powershell
py -m road_safety_agent.cli analyze --location-query "Podu Ros Iasi" --locality Iasi
```

For offline smoke tests, use one of the included sample images and observation fixtures:

```powershell
py -m road_safety_agent.cli analyze --image-url-or-path samples/img2.png --locality Iasi --observations-file samples/observations/img2.observations.json
```

For the Codex-facing Infrastructure Safety Agent workflow:

```powershell
py -m road_safety_agent.cli investigate --intersection-id INT004 --radius-meters 250
```

To rank candidate intersections for a city or sector triage demo:

```powershell
py -m road_safety_agent.cli prioritize --limit 5 --radius-meters 250
```

You can smoke-test the stdio MCP server manually:

```powershell
py -m road_safety_agent.mcp_server
```

If your environment maps `python` directly to Python 3, the same commands also work with `python -m ...`.

For Antigravity or another MCP client, use the local config in `.mcp.json`. The client starts the Python MCP process locally; this is stdio MCP, not an HTTP server listening on a port.

```json
{
  "mcpServers": {
    "road-safety-agent": {
      "command": "py",
      "args": ["-m", "road_safety_agent.mcp_server"],
      "cwd": "C:\\Users\\comoga\\Documents\\KaggleDay4\\Vibe-Coding"
    }
  }
}
```

`GOOGLE_MAPS_API_KEY` is optional for sample-image tests, but required for live Google Geocoding and Static Maps downloads. Do not put keys in code or committed config. If a Static Maps URL includes a `key` query parameter, the agent redacts it in all reports.

A dedicated testing walkthrough is available in [TESTING.md](C:/Users/cghiuta/Desktop/Vibe-Coding/TESTING.md). Codex-specific setup and demo prompts are available in [CODEX_USAGE.md](C:/Users/cghiuta/Desktop/Vibe-Coding/CODEX_USAGE.md). The technical architecture is summarized in [SYSTEM_ARCHITECTURE.md](C:/Users/cghiuta/Desktop/Vibe-Coding/SYSTEM_ARCHITECTURE.md).

## Data

The `synthetic_data/` folder is not used for interpreting the image. It is used by data agents after the visual pass:

- crash history context from `crashes.csv`
- citizen complaints from `citizen_reports.csv`
- traffic exposure proxies from `traffic_counts.csv`
- road attributes and assets from `road_segments.csv` and `road_assets.csv`

It is deterministic mock data for Iasi and peri-urban areas. It is not authoritative and must be described as synthetic in the Kaggle writeup and demo.

Important inputs:

- `road_segments.csv`
- `intersections.csv`
- `crashes.csv`
- `traffic_counts.csv`
- `citizen_reports.csv`
- `schools.csv`
- `public_transport_stops.csv`
- `road_assets.csv`

## Output

The MCP tool returns a JSON object with:

- `risk_score` and `risk_level`
- `visual_findings`
- `data_signals`
- `top_risks`
- `recommendations`
- `evidence`
- `limitations`
- `artifacts` pointing to generated JSON and Markdown reports when enabled

The high-level `investigate_intersection` MCP tool returns:

- `architecture` describing the Codex plus MCP hub-and-spoke setup
- `skill_outputs` for citizen reports, risk scoring, and cost-benefit ranking
- `aggregation` with pedestrian, vehicle, and combined risk scores
- `recommendations` ranked by benefit-cost ratio
- `evidence` with crash, report, traffic, and infrastructure records
- `tool_trace` showing the visible tool execution path

The `rank_blackspots` MCP tool returns:

- `top_segments`, the ranked road-segment blackspot list
- `top_risk_factors` for lightweight explainability
- `evidence_counts` for crashes, reports, traffic, schools, stops, and assets
- `recommendations` and `cost_benefit`
- `artifacts` pointing to CSV, Markdown, and JSON reports when enabled

Generated reports are written under `reports/`, which is ignored by Git.

## Tests

```powershell
py -m unittest discover -s tests
```

The tests cover the MCP schema, top-10 blackspot ranking, skill file presence, observation-based image flow, deterministic scoring after observations, no-key Google Maps fallback, invalid path guardrails, and secret redaction.

For CLI smoke tests, MCP Inspector setup, and manual stdio MCP checks, see [TESTING.md](C:/Users/cghiuta/Desktop/Vibe-Coding/TESTING.md).
