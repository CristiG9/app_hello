# Testing Guide

This project can be tested at three levels:

1. Unit tests
2. CLI smoke tests
3. MCP server tests with MCP Inspector

All commands below assume you are in:

```text
C:\Users\cghiuta\Desktop\Vibe-Coding
```

## Prerequisites

- Python 3.10+
- `py` available on Windows
- Optional: `GOOGLE_MAPS_API_KEY` for live Google Static Maps downloads

Install dependencies if needed:

```powershell
py -3 -m pip install -e .
```

If you do not want to install the package, most commands still work as long as you run them from the repo root.

## 1. Unit Tests

Run the full test suite:

```powershell
py -3 -m unittest discover -s tests
```

What this covers:

- MCP tool registration
- high-level Infrastructure Safety Agent workflows
- observation-driven analysis flow
- deterministic scoring
- local image validation
- Google Static Maps fallback behavior
- secret redaction
- new specialist MCP tools such as `list_intersections` and `get_crash_history`

## 2. CLI Smoke Tests

### Offline sample-image test

This is the fastest end-to-end smoke test because it does not require live map downloads:

```powershell
py -3 -m road_safety_agent.cli analyze --image-url-or-path samples/img2.png --locality Iasi --observations-file samples/observations/img2.observations.json
```

Expected result:

- JSON printed to the terminal
- `status` should usually be `ok`
- `risk_score`, `recommendations`, and `evidence` should be present

### Coordinate-based test

This uses coordinates and can download a Google Static Maps image if `GOOGLE_MAPS_API_KEY` is set:

```powershell
$env:GOOGLE_MAPS_API_KEY="your-google-maps-key"
py -3 -m road_safety_agent.cli analyze --coordinates "47.126256,27.632341" --locality Iasi
```

### Named location test

This uses Google Geocoding first, then attempts Static Maps download:

```powershell
$env:GOOGLE_MAPS_API_KEY="your-google-maps-key"
py -3 -m road_safety_agent.cli analyze --location-query "Podu Ros Iasi" --locality Iasi
```

### Disable artifacts

If you only want terminal output and do not want report files written under `reports/`:

```powershell
py -3 -m road_safety_agent.cli analyze --image-url-or-path samples/img2.png --locality Iasi --observations-file samples/observations/img2.observations.json --no-artifacts
```

### Infrastructure Safety Agent workflow

Run a single-intersection investigation:

```powershell
py -3 -m road_safety_agent.cli investigate --intersection-id INT004 --radius-meters 250
```

Expected result:

- `workflow` should be `infrastructure_safety_agent`
- `skill_outputs` should include citizen report, risk scoring, and cost-benefit sections
- `aggregation` should include pedestrian, vehicle, and combined risk scores
- `tool_trace` should show MCP-backed data gathering

Rank known intersections:

```powershell
py -3 -m road_safety_agent.cli prioritize --limit 5 --radius-meters 250
```

## 3. Manual MCP Server Smoke Test

Start the stdio MCP server:

```powershell
py -3 -m road_safety_agent.mcp_server
```

This is expected to sit and wait. It is not stuck. It is waiting for JSON-RPC input on `stdin`.

To test it with a one-shot request:

```powershell
'{"jsonrpc":"2.0","id":1,"method":"tools/list"}' | py -3 -m road_safety_agent.mcp_server
```

You should get a JSON response listing the available tools.

## 4. MCP Inspector

This server uses `stdio`, not HTTP.

Use this configuration in MCP Inspector:

- `Transport Type`: `STDIO`
- `Command`: `py`
- `Arguments`: `-3 -m road_safety_agent.mcp_server`

Required environment variable:

```text
PYTHONPATH=C:\Users\cghiuta\Desktop\Vibe-Coding
```

Optional environment variable:

```text
GOOGLE_MAPS_API_KEY=your-google-maps-key
```

If MCP Inspector supports a working directory field, set it to:

```text
C:\Users\cghiuta\Desktop\Vibe-Coding
```

### First MCP Inspector calls

After connecting, test these tools in order.

`list_intersections`

```json
{}
```

`get_intersection_details`

```json
{"intersection_id":"INT004"}
```

`get_crash_history`

```json
{"lat":47.174378,"lon":27.551596,"radius_meters":150}
```

`get_citizen_reports`

```json
{"lat":47.174378,"lon":27.551596,"radius_meters":150}
```

`get_traffic_data`

```json
{"lat":47.174378,"lon":27.551596,"radius_meters":150}
```

`get_infrastructure_context`

```json
{"lat":47.174378,"lon":27.551596,"radius_meters":250}
```

`fetch_satellite_image`

```json
{"lat":47.174378,"lon":27.551596}
```

`investigate_intersection`

```json
{"intersection_id":"INT004","radius_meters":250}
```

`prioritize_intersections`

```json
{"limit":5,"radius_meters":250}
```

## 5. What "Good" Looks Like

You are in a healthy state if:

- `py -3 -m unittest discover -s tests` passes
- the CLI sample-image run returns a valid JSON analysis
- `tools/list` works through the MCP server
- MCP Inspector can connect and call the tools successfully

## 6. Common Problems

### `ModuleNotFoundError: No module named 'road_safety_agent'`

Fix:

- launch from the repo root, or
- set `PYTHONPATH=C:\Users\cghiuta\Desktop\Vibe-Coding`

### MCP Inspector cannot connect

Check:

- `Transport Type` is `STDIO`, not HTTP
- `Command` is `py`
- `Arguments` are `-3 -m road_safety_agent.mcp_server`
- `PYTHONPATH` is set correctly

### Server appears blank after start

That is normal for a stdio MCP server. It waits for requests.

### Google image download does not work

Check:

- `GOOGLE_MAPS_API_KEY` is set
- the key is valid
- network access is available in the environment you are testing from

## 7. Security Note

Do not commit live API keys in `.mcp.json`, screenshots, or shared docs. Prefer environment variables in local tooling.
