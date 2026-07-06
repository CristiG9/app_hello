"""Stdio MCP server exposing road safety orchestration and agentic lookup tools."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Callable

from road_safety_agent.agent_tools.infrastructure_safety import (
    investigate_intersection,
    prioritize_intersections,
    rank_blackspots,
)
from road_safety_agent.core.agentic_mcp_tools import (
    fetch_satellite_image,
    get_citizen_reports,
    get_crash_history,
    get_infrastructure_context,
    get_intersection_details,
    get_traffic_data,
    list_intersections,
)
from road_safety_agent.orchestrator import analyze_intersection

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "synthetic_data"


def _analyze_intersection(arguments: dict[str, Any]) -> dict[str, Any]:
    return analyze_intersection(**arguments)


def _list_intersections(arguments: dict[str, Any]) -> dict[str, Any]:
    return list_intersections(DATA_DIR)


def _get_intersection_details(arguments: dict[str, Any]) -> dict[str, Any]:
    return get_intersection_details(DATA_DIR, intersection_id=str(arguments["intersection_id"]))


def _fetch_satellite_image(arguments: dict[str, Any]) -> dict[str, Any]:
    return fetch_satellite_image(
        ROOT,
        lat=float(arguments["lat"]),
        lon=float(arguments["lon"]),
        zoom=int(arguments.get("zoom", 19)),
        size=str(arguments.get("size", "640x640")),
        maptype=str(arguments.get("maptype", "satellite")),
    )


def _get_crash_history(arguments: dict[str, Any]) -> dict[str, Any]:
    return get_crash_history(
        DATA_DIR,
        lat=float(arguments["lat"]),
        lon=float(arguments["lon"]),
        radius_meters=int(arguments.get("radius_meters", 150)),
    )


def _get_citizen_reports(arguments: dict[str, Any]) -> dict[str, Any]:
    return get_citizen_reports(
        DATA_DIR,
        lat=float(arguments["lat"]),
        lon=float(arguments["lon"]),
        radius_meters=int(arguments.get("radius_meters", 150)),
    )


def _get_traffic_data(arguments: dict[str, Any]) -> dict[str, Any]:
    return get_traffic_data(
        DATA_DIR,
        lat=float(arguments["lat"]),
        lon=float(arguments["lon"]),
        radius_meters=int(arguments.get("radius_meters", 150)),
    )


def _get_infrastructure_context(arguments: dict[str, Any]) -> dict[str, Any]:
    return get_infrastructure_context(
        DATA_DIR,
        lat=float(arguments["lat"]),
        lon=float(arguments["lon"]),
        radius_meters=int(arguments.get("radius_meters", 250)),
    )


def _investigate_intersection(arguments: dict[str, Any]) -> dict[str, Any]:
    return investigate_intersection(
        DATA_DIR,
        ROOT,
        intersection_id=arguments.get("intersection_id"),
        lat=float(arguments["lat"]) if arguments.get("lat") is not None else None,
        lon=float(arguments["lon"]) if arguments.get("lon") is not None else None,
        radius_meters=int(arguments.get("radius_meters", 250)),
        include_satellite=bool(arguments.get("include_satellite", False)),
    )


def _prioritize_intersections(arguments: dict[str, Any]) -> dict[str, Any]:
    return prioritize_intersections(
        DATA_DIR,
        ROOT,
        limit=int(arguments.get("limit", 5)),
        radius_meters=int(arguments.get("radius_meters", 250)),
        near_school_only=bool(arguments.get("near_school_only", False)),
    )


def _rank_blackspots(arguments: dict[str, Any]) -> dict[str, Any]:
    return rank_blackspots(
        DATA_DIR,
        ROOT,
        locality=arguments.get("locality"),
        sector=arguments.get("sector"),
        limit=int(arguments.get("limit", 10)),
        write_artifacts=bool(arguments.get("write_artifacts", True)),
        output_dir=arguments.get("output_dir"),
    )


ToolHandler = Callable[[dict[str, Any]], dict[str, Any]]

TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "analyze_intersection",
        "description": "Analyze an intersection image or Static Maps URL and return road safety risks, evidence, and low-cost countermeasures.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "image_url_or_path": {
                    "type": "string",
                    "description": "Optional HTTP(S) image URL or project-local image path. If omitted, provide coordinates or location_query.",
                },
                "coordinates": {
                    "type": "string",
                    "description": "Optional coordinate pair such as '47.126256,27.632341'. The server builds and downloads a Google Static Maps image when GOOGLE_MAPS_API_KEY is set.",
                },
                "location_query": {
                    "type": "string",
                    "description": "Optional place, zone, or intersection name to geocode before fetching a Google Static Maps image. Requires GOOGLE_MAPS_API_KEY.",
                },
                "locality": {
                    "type": "string",
                    "description": "Optional locality label. The included demo data is synthetic Iasi data.",
                },
                "lat": {"type": "number", "description": "Optional latitude override."},
                "lon": {"type": "number", "description": "Optional longitude override."},
                "image_observations": {
                    "type": "object",
                    "description": "Structured output from the image_interpreter_agent. Use this when the image itself has no metadata.",
                    "additionalProperties": True,
                },
                "options": {
                    "type": "object",
                    "description": "Optional runtime settings such as write_artifacts and output_dir.",
                    "additionalProperties": True,
                },
            },
            "required": [],
            "additionalProperties": False,
        },
    },
    {
        "name": "list_intersections",
        "description": "Return a lightweight index of all known intersections for discovery and agent planning.",
        "inputSchema": {"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    },
    {
        "name": "get_intersection_details",
        "description": "Return the coordinates and nearby context counts for a single intersection ID.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "intersection_id": {"type": "string", "description": "Intersection identifier such as INT004."}
            },
            "required": ["intersection_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "fetch_satellite_image",
        "description": "Download or reuse a cached Google Static Maps satellite image for the provided coordinates.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "lat": {"type": "number"},
                "lon": {"type": "number"},
                "zoom": {"type": "integer", "default": 19},
                "size": {"type": "string", "default": "640x640"},
                "maptype": {"type": "string", "default": "satellite"},
            },
            "required": ["lat", "lon"],
            "additionalProperties": False,
        },
    },
    {
        "name": "get_crash_history",
        "description": "Return crash rows that fall within a meter radius of the supplied point.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "lat": {"type": "number"},
                "lon": {"type": "number"},
                "radius_meters": {"type": "integer", "default": 150},
            },
            "required": ["lat", "lon", "radius_meters"],
            "additionalProperties": False,
        },
    },
    {
        "name": "get_citizen_reports",
        "description": "Return citizen reports and complaints within a meter radius of the supplied point.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "lat": {"type": "number"},
                "lon": {"type": "number"},
                "radius_meters": {"type": "integer", "default": 150},
            },
            "required": ["lat", "lon", "radius_meters"],
            "additionalProperties": False,
        },
    },
    {
        "name": "get_traffic_data",
        "description": "Return traffic count rows near the supplied point using the closest intersection or segment midpoint as reference.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "lat": {"type": "number"},
                "lon": {"type": "number"},
                "radius_meters": {"type": "integer", "default": 150},
            },
            "required": ["lat", "lon", "radius_meters"],
            "additionalProperties": False,
        },
    },
    {
        "name": "get_infrastructure_context",
        "description": "Return nearby road segments, road assets, schools, and public transport stops around the supplied point.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "lat": {"type": "number"},
                "lon": {"type": "number"},
                "radius_meters": {"type": "integer", "default": 250},
            },
            "required": ["lat", "lon", "radius_meters"],
            "additionalProperties": False,
        },
    },
    {
        "name": "investigate_intersection",
        "description": "Run the Infrastructure Safety Agent workflow for one intersection or coordinate pair, aggregating crash, citizen, traffic, infrastructure, and intervention signals.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "intersection_id": {
                    "type": "string",
                    "description": "Optional intersection identifier such as INT004. Provide this or lat/lon.",
                },
                "lat": {"type": "number", "description": "Optional latitude when no intersection_id is supplied."},
                "lon": {"type": "number", "description": "Optional longitude when no intersection_id is supplied."},
                "radius_meters": {"type": "integer", "default": 250},
                "include_satellite": {
                    "type": "boolean",
                    "default": False,
                    "description": "Fetch a satellite image through Google Static Maps when an API key is configured.",
                },
            },
            "required": [],
            "additionalProperties": False,
        },
    },
    {
        "name": "prioritize_intersections",
        "description": "Rank known intersections by aggregated infrastructure safety risk for city or sector triage.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "default": 5},
                "radius_meters": {"type": "integer", "default": 250},
                "near_school_only": {
                    "type": "boolean",
                    "default": False,
                    "description": "Only include intersections with a nearby school in the aggregated context.",
                },
            },
            "required": [],
            "additionalProperties": False,
        },
    },
    {
        "name": "rank_blackspots",
        "description": "Rank the top dangerous road segments for a locality or sector and export Markdown/CSV blackspot reports.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "locality": {
                    "type": "string",
                    "default": "Iasi",
                    "description": "Locality label for the report. The included demo data covers the synthetic Iasi area.",
                },
                "sector": {
                    "type": "string",
                    "description": "Optional sector label recorded in the report. No sector filtering is applied unless the dataset includes sector fields.",
                },
                "limit": {"type": "integer", "default": 10},
                "write_artifacts": {
                    "type": "boolean",
                    "default": True,
                    "description": "Write Markdown, CSV, and JSON reports under reports/ or output_dir.",
                },
                "output_dir": {
                    "type": "string",
                    "description": "Optional project-relative or absolute output directory for generated reports.",
                },
            },
            "required": [],
            "additionalProperties": False,
        },
    },
]

TOOL_SCHEMAS = {tool["name"]: tool for tool in TOOL_DEFINITIONS}
TOOL_HANDLERS: dict[str, ToolHandler] = {
    "analyze_intersection": _analyze_intersection,
    "list_intersections": _list_intersections,
    "get_intersection_details": _get_intersection_details,
    "fetch_satellite_image": _fetch_satellite_image,
    "get_crash_history": _get_crash_history,
    "get_citizen_reports": _get_citizen_reports,
    "get_traffic_data": _get_traffic_data,
    "get_infrastructure_context": _get_infrastructure_context,
    "investigate_intersection": _investigate_intersection,
    "prioritize_intersections": _prioritize_intersections,
    "rank_blackspots": _rank_blackspots,
}

# Backwards-compatible alias used in older tests.
TOOL_SCHEMA = TOOL_SCHEMAS["analyze_intersection"]


def handle_request(request: dict[str, Any]) -> dict[str, Any]:
    method = request.get("method")
    request_id = request.get("id")
    try:
        if method == "initialize":
            result = {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "romania-road-safety-agent", "version": "0.2.0"},
            }
        elif method == "tools/list":
            result = {"tools": TOOL_DEFINITIONS}
        elif method == "tools/call":
            params = request.get("params") or {}
            tool_name = params.get("name")
            handler = TOOL_HANDLERS.get(str(tool_name))
            if handler is None:
                raise ValueError(f"Unknown tool: {tool_name}")
            args = params.get("arguments") or {}
            output = handler(args)
            result = {
                "content": [
                    {
                        "type": "text",
                        "text": json.dumps(output, ensure_ascii=False, indent=2),
                    }
                ],
                "isError": False,
            }
        else:
            raise ValueError(f"Unsupported method: {method}")
        return {"jsonrpc": "2.0", "id": request_id, "result": result}
    except Exception as exc:
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "error": {"code": -32000, "message": str(exc)},
        }


def main() -> None:
    for line in sys.stdin:
        if not line.strip():
            continue
        response = handle_request(json.loads(line))
        sys.stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
