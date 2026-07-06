"""Local CLI for smoke testing the road safety agent."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from road_safety_agent.agent_tools.infrastructure_safety import (
    investigate_intersection,
    prioritize_intersections,
    rank_blackspots,
)
from road_safety_agent.core.models import project_root
from road_safety_agent.orchestrator import analyze_intersection


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze a road safety intersection image.")
    subparsers = parser.add_subparsers(dest="command", required=True)
    analyze = subparsers.add_parser("analyze")
    analyze.add_argument("--image-url-or-path", default=None)
    analyze.add_argument("--coordinates", default=None, help='Coordinate pair such as "47.126256,27.632341".')
    analyze.add_argument("--location-query", default=None, help="Place, zone, or intersection name to geocode.")
    analyze.add_argument("--locality", default=None)
    analyze.add_argument("--lat", type=float, default=None)
    analyze.add_argument("--lon", type=float, default=None)
    analyze.add_argument("--observations-file", default=None)
    analyze.add_argument("--no-artifacts", action="store_true")
    analyze.add_argument("--zoom", type=int, default=19)
    analyze.add_argument("--size", default="640x640")
    analyze.add_argument("--maptype", default="satellite")

    investigate = subparsers.add_parser("investigate", help="Run the Infrastructure Safety Agent workflow.")
    investigate.add_argument("--intersection-id", default=None)
    investigate.add_argument("--lat", type=float, default=None)
    investigate.add_argument("--lon", type=float, default=None)
    investigate.add_argument("--radius-meters", type=int, default=250)
    investigate.add_argument("--include-satellite", action="store_true")

    prioritize = subparsers.add_parser("prioritize", help="Rank intersections by aggregated safety risk.")
    prioritize.add_argument("--limit", type=int, default=5)
    prioritize.add_argument("--radius-meters", type=int, default=250)
    prioritize.add_argument("--near-school-only", action="store_true")

    blackspots = subparsers.add_parser("blackspots", help="Rank the top risky road segments for a locality.")
    blackspots.add_argument("--locality", default="Iasi")
    blackspots.add_argument("--sector", default=None)
    blackspots.add_argument("--limit", type=int, default=10)
    blackspots.add_argument("--no-artifacts", action="store_true")
    blackspots.add_argument("--output-dir", default=None)
    args = parser.parse_args()

    if args.command == "analyze":
        result = analyze_intersection(
            image_url_or_path=args.image_url_or_path,
            coordinates=args.coordinates,
            location_query=args.location_query,
            locality=args.locality,
            lat=args.lat,
            lon=args.lon,
            image_observations=_load_json(args.observations_file),
            options={
                "write_artifacts": not args.no_artifacts,
                "zoom": args.zoom,
                "size": args.size,
                "maptype": args.maptype,
            },
        )
        print(json.dumps(result, indent=2, ensure_ascii=False))
    elif args.command == "investigate":
        root = project_root()
        result = investigate_intersection(
            root / "synthetic_data",
            root,
            intersection_id=args.intersection_id,
            lat=args.lat,
            lon=args.lon,
            radius_meters=args.radius_meters,
            include_satellite=args.include_satellite,
        )
        print(json.dumps(result, indent=2, ensure_ascii=False))
    elif args.command == "prioritize":
        root = project_root()
        result = prioritize_intersections(
            root / "synthetic_data",
            root,
            limit=args.limit,
            radius_meters=args.radius_meters,
            near_school_only=args.near_school_only,
        )
        print(json.dumps(result, indent=2, ensure_ascii=False))
    elif args.command == "blackspots":
        root = project_root()
        result = rank_blackspots(
            root / "synthetic_data",
            root,
            locality=args.locality,
            sector=args.sector,
            limit=args.limit,
            write_artifacts=not args.no_artifacts,
            output_dir=args.output_dir,
        )
        print(json.dumps(result, indent=2, ensure_ascii=False))


def _load_json(path: str | None) -> dict | None:
    if not path:
        return None
    return json.loads(Path(path).read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
