from __future__ import annotations

import json
import unittest
from pathlib import Path
from unittest.mock import patch

from road_safety_agent.agents.registry import AGENTS, assert_skill_files_exist
from road_safety_agent.mcp_server import TOOL_DEFINITIONS, TOOL_SCHEMA, handle_request
from road_safety_agent.orchestrator import analyze_intersection
from road_safety_agent.core.security import SecurityError


SAMPLE_IMAGE = "samples/img1.png"
OBSERVATIONS_DIR = Path("samples/observations")


def _load_observations(name: str) -> dict:
    path = OBSERVATIONS_DIR / f"{name}.observations.json"
    return json.loads(path.read_text(encoding="utf-8"))


class RoadSafetyAgentTests(unittest.TestCase):
    def test_mcp_tool_schema(self) -> None:
        self.assertEqual(TOOL_SCHEMA["name"], "analyze_intersection")
        self.assertIn("coordinates", TOOL_SCHEMA["inputSchema"]["properties"])
        self.assertIn("location_query", TOOL_SCHEMA["inputSchema"]["properties"])
        self.assertIn("image_observations", TOOL_SCHEMA["inputSchema"]["properties"])

        response = handle_request({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        tool_names = {tool["name"] for tool in response["result"]["tools"]}
        self.assertIn("analyze_intersection", tool_names)
        self.assertIn("list_intersections", tool_names)
        self.assertIn("get_crash_history", tool_names)
        self.assertIn("investigate_intersection", tool_names)
        self.assertIn("prioritize_intersections", tool_names)
        self.assertIn("rank_blackspots", tool_names)
        rank_schema = next(tool for tool in response["result"]["tools"] if tool["name"] == "rank_blackspots")
        rank_properties = rank_schema["inputSchema"]["properties"]
        self.assertIn("locality", rank_properties)
        self.assertIn("sector", rank_properties)
        self.assertIn("limit", rank_properties)
        self.assertIn("write_artifacts", rank_properties)
        self.assertEqual(len(TOOL_DEFINITIONS), len(response["result"]["tools"]))

    def test_list_intersections_tool(self) -> None:
        response = handle_request(
            {
                "jsonrpc": "2.0",
                "id": 10,
                "method": "tools/call",
                "params": {"name": "list_intersections", "arguments": {}},
            }
        )
        payload = json.loads(response["result"]["content"][0]["text"])
        self.assertGreater(payload["count"], 0)
        self.assertEqual(payload["intersections"][0]["intersection_id"], "INT001")

    def test_get_intersection_details_tool(self) -> None:
        response = handle_request(
            {
                "jsonrpc": "2.0",
                "id": 11,
                "method": "tools/call",
                "params": {"name": "get_intersection_details", "arguments": {"intersection_id": "INT004"}},
            }
        )
        payload = json.loads(response["result"]["content"][0]["text"])
        self.assertEqual(payload["intersection_id"], "INT004")
        self.assertAlmostEqual(payload["latitude"], 47.174378)
        self.assertIn("nearby_asset_count", payload)

    def test_crash_history_tool_filters_by_radius(self) -> None:
        response = handle_request(
            {
                "jsonrpc": "2.0",
                "id": 12,
                "method": "tools/call",
                "params": {
                    "name": "get_crash_history",
                    "arguments": {"lat": 47.1539, "lon": 27.6995, "radius_meters": 120},
                },
            }
        )
        payload = json.loads(response["result"]["content"][0]["text"])
        self.assertGreaterEqual(payload["record_count"], 1)
        self.assertTrue(all(row["distance_meters"] <= 120 for row in payload["rows"]))

    def test_citizen_reports_tool_filters_by_radius(self) -> None:
        response = handle_request(
            {
                "jsonrpc": "2.0",
                "id": 13,
                "method": "tools/call",
                "params": {
                    "name": "get_citizen_reports",
                    "arguments": {"lat": 47.1537, "lon": 27.6999, "radius_meters": 80},
                },
            }
        )
        payload = json.loads(response["result"]["content"][0]["text"])
        self.assertGreaterEqual(payload["record_count"], 1)
        self.assertIn("signage", payload["report_type_counts"])

    def test_traffic_data_tool_uses_segment_midpoints(self) -> None:
        response = handle_request(
            {
                "jsonrpc": "2.0",
                "id": 14,
                "method": "tools/call",
                "params": {
                    "name": "get_traffic_data",
                    "arguments": {"lat": 47.154, "lon": 27.6995, "radius_meters": 200},
                },
            }
        )
        payload = json.loads(response["result"]["content"][0]["text"])
        self.assertGreaterEqual(payload["record_count"], 1)
        self.assertIn("reference_latitude", payload["rows"][0])

    def test_infrastructure_context_tool_returns_grouped_context(self) -> None:
        response = handle_request(
            {
                "jsonrpc": "2.0",
                "id": 15,
                "method": "tools/call",
                "params": {
                    "name": "get_infrastructure_context",
                    "arguments": {"lat": 47.174378, "lon": 27.551596, "radius_meters": 250},
                },
            }
        )
        payload = json.loads(response["result"]["content"][0]["text"])
        self.assertIn("summary", payload)
        self.assertIn("road_segments", payload)
        self.assertIn("road_assets", payload)

    def test_fetch_satellite_image_tool_uses_existing_map_acquisition(self) -> None:
        def fake_download_binary(url: str, target: Path, timeout_seconds: int) -> None:
            target.write_bytes(b"fake-png")

        with patch.dict("os.environ", {"GOOGLE_MAPS_API_KEY": "test-secret"}, clear=True):
            with patch("road_safety_agent.core.map_acquisition.download_binary", side_effect=fake_download_binary):
                response = handle_request(
                    {
                        "jsonrpc": "2.0",
                        "id": 16,
                        "method": "tools/call",
                        "params": {
                            "name": "fetch_satellite_image",
                            "arguments": {"lat": 47.174378, "lon": 27.551596},
                        },
                    }
                )

        payload = json.loads(response["result"]["content"][0]["text"])
        self.assertTrue(payload["downloaded"])
        self.assertTrue(payload["downloaded_path"].endswith(".png"))
        self.assertNotIn("test-secret", json.dumps(payload))
        Path(payload["downloaded_path"]).unlink(missing_ok=True)

    def test_investigate_intersection_aggregates_parallel_skill_outputs(self) -> None:
        response = handle_request(
            {
                "jsonrpc": "2.0",
                "id": 17,
                "method": "tools/call",
                "params": {
                    "name": "investigate_intersection",
                    "arguments": {"intersection_id": "INT004", "radius_meters": 250},
                },
            }
        )
        payload = json.loads(response["result"]["content"][0]["text"])
        self.assertEqual(payload["workflow"], "infrastructure_safety_agent")
        self.assertEqual(payload["architecture"]["pattern"], "hub_and_spoke")
        self.assertEqual(payload["location"]["intersection_id"], "INT004")
        self.assertIn("citizen_report_analyzer", payload["skill_outputs"])
        self.assertIn("risk_scoring", payload["skill_outputs"])
        self.assertIn("cost_benefit", payload["skill_outputs"])
        self.assertIn("combined_risk_score", payload["aggregation"])
        self.assertGreaterEqual(len(payload["tool_trace"]), 4)

    def test_prioritize_intersections_returns_ranked_candidates(self) -> None:
        response = handle_request(
            {
                "jsonrpc": "2.0",
                "id": 18,
                "method": "tools/call",
                "params": {
                    "name": "prioritize_intersections",
                    "arguments": {"limit": 3, "radius_meters": 200},
                },
            }
        )
        payload = json.loads(response["result"]["content"][0]["text"])
        self.assertEqual(payload["workflow"], "prioritize_intersections")
        self.assertLessEqual(len(payload["top_intersections"]), 3)
        self.assertGreaterEqual(payload["candidate_count"], len(payload["top_intersections"]))
        scores = [item["combined_risk_score"] for item in payload["top_intersections"]]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_rank_blackspots_returns_top_10_segments(self) -> None:
        response = handle_request(
            {
                "jsonrpc": "2.0",
                "id": 19,
                "method": "tools/call",
                "params": {
                    "name": "rank_blackspots",
                    "arguments": {
                        "locality": "Iasi",
                        "sector": "all",
                        "limit": 10,
                        "write_artifacts": False,
                    },
                },
            }
        )
        payload = json.loads(response["result"]["content"][0]["text"])
        self.assertEqual(payload["workflow"], "rank_blackspots")
        self.assertEqual(len(payload["top_segments"]), 10)
        scores = [item["risk_score"] for item in payload["top_segments"]]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_rank_blackspots_segment_output_is_actionable(self) -> None:
        response = handle_request(
            {
                "jsonrpc": "2.0",
                "id": 20,
                "method": "tools/call",
                "params": {
                    "name": "rank_blackspots",
                    "arguments": {"locality": "Iasi", "limit": 1, "write_artifacts": False},
                },
            }
        )
        payload = json.loads(response["result"]["content"][0]["text"])
        item = payload["top_segments"][0]
        self.assertIn("segment_id", item)
        self.assertIn("segment_name", item)
        self.assertIn("midpoint", item)
        self.assertIsInstance(item["risk_score"], int)
        self.assertGreaterEqual(len(item["top_risk_factors"]), 1)
        self.assertIn("crashes", item["evidence_counts"])
        self.assertGreaterEqual(len(item["recommendations"]), 1)
        self.assertGreaterEqual(len(item["cost_benefit"]), 1)

    def test_mcp_tool_call_accepts_image_observations(self) -> None:
        response = handle_request(
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {
                    "name": "analyze_intersection",
                    "arguments": {
                        "image_url_or_path": "samples/img2.png",
                        "locality": "Iasi",
                        "image_observations": _load_observations("img2"),
                        "options": {"write_artifacts": False},
                    },
                },
            }
        )
        self.assertFalse(response["result"]["isError"])
        payload = json.loads(response["result"]["content"][0]["text"])
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["input"]["lat"], 47.169722)

    def test_skill_files_exist(self) -> None:
        assert_skill_files_exist()

    def test_agent_role_skills_have_callable_frontmatter(self) -> None:
        for agent in AGENTS:
            path = Path(agent.skill)
            content = path.read_text(encoding="utf-8")
            self.assertTrue(content.startswith("---\n"), path)
            frontmatter = content.split("---", 2)[1]
            self.assertIn("name:", frontmatter, path)
            self.assertIn("description:", frontmatter, path)
            self.assertIn("Use when", frontmatter, path)

    def test_agent_registry_points_to_project_agent_skills(self) -> None:
        expected_skill_paths = {
            "skills/09_orchestrator_agent/SKILL.md",
            "skills/10_data_context_agent/SKILL.md",
            "skills/11_image_interpreter_agent/SKILL.md",
            "skills/12_risk_scoring_agent/SKILL.md",
            "skills/13_recommendation_agent/SKILL.md",
            "skills/14_report_generation_agent/SKILL.md",
        }
        self.assertEqual({agent.skill for agent in AGENTS}, expected_skill_paths)

    def test_data_skills_require_python_pandas_not_prompt_joins(self) -> None:
        for path in [
            Path("skills/README.md"),
            Path("skills/02_crash_data_analysis/SKILL.md"),
            Path("skills/03_citizen_report_analysis/SKILL.md"),
            Path("skills/04_risk_scoring/SKILL.md"),
        ]:
            content = path.read_text(encoding="utf-8").lower()
            self.assertIn("pandas", content, path)
            self.assertIn("join", content, path)
            self.assertTrue("do not" in content or "must not" in content, path)

    def test_image_observations_output_complete(self) -> None:
        temp_dir = Path("reports") / "test-output"
        result = analyze_intersection(
            SAMPLE_IMAGE,
            locality="Iasi",
            image_observations=_load_observations("img1"),
            options={"output_dir": str(temp_dir)},
        )

        self.assertEqual(result["status"], "ok")
        self.assertIsInstance(result["risk_score"], int)
        self.assertIn(result["risk_level"], {"low", "medium", "high", "critical"})
        self.assertGreaterEqual(len(result["visual_findings"]), 1)
        self.assertGreaterEqual(len(result["data_signals"]), 1)
        self.assertGreaterEqual(len(result["recommendations"]), 1)
        self.assertIn("markdown_report", result["artifacts"])
        self.assertIn("# Road Safety Intersection Analysis", result["markdown"])
        self.assertTrue(any("Local image has no coordinates" in item for item in result["limitations"]))
        self.assertGreaterEqual(len(result["agent_trace"]), 1)

    def test_scoring_is_deterministic(self) -> None:
        observations = _load_observations("img2")
        first = analyze_intersection(
            "samples/img2.png",
            locality="Iasi",
            image_observations=observations,
            options={"write_artifacts": False},
        )
        second = analyze_intersection(
            "samples/img2.png",
            locality="Iasi",
            image_observations=observations,
            options={"write_artifacts": False},
        )
        self.assertEqual(first["risk_score"], second["risk_score"])
        self.assertEqual(first["top_risks"], second["top_risks"])

    def test_observation_coordinates_are_used(self) -> None:
        result = analyze_intersection(
            "samples/img2.png",
            locality="Iasi",
            image_observations=_load_observations("img2"),
            options={"write_artifacts": False},
        )
        self.assertEqual(result["input"]["lat"], 47.169722)
        self.assertEqual(result["input"]["lon"], 27.576522)
        self.assertFalse(any("Local image has no coordinates" in item for item in result["limitations"]))

    def test_raw_image_without_observations_requests_image_skill(self) -> None:
        result = analyze_intersection(SAMPLE_IMAGE, locality="Iasi", options={"write_artifacts": False})
        self.assertEqual(result["status"], "needs_image_interpretation")
        self.assertEqual(result["visual_findings"][0]["signal"], "image_interpretation_required")
        self.assertEqual(result["evidence"]["segment"]["segment_id"], "image_only")
        self.assertEqual(result["risk_score"], 0)
        self.assertTrue(any("No image_observations supplied" in item for item in result["limitations"]))

    def test_google_maps_url_works_without_api_key(self) -> None:
        url = "https://maps.googleapis.com/maps/api/staticmap?center=44.4355,26.1028&zoom=19&size=640x640&maptype=satellite"
        result = analyze_intersection(url, locality="Bucharest", options={"write_artifacts": False})
        self.assertEqual(result["status"], "needs_image_interpretation")
        self.assertIn("google_static_maps_url_used_as_metadata_only", result["security_warnings"])
        self.assertTrue(any("outside the Iasi synthetic data coverage" in item for item in result["limitations"]))

    def test_coordinates_build_static_maps_reference_without_api_key(self) -> None:
        with patch.dict("os.environ", {}, clear=True):
            result = analyze_intersection(
                coordinates="47.126256,27.632341",
                locality="Iasi",
                options={"write_artifacts": False},
            )
        self.assertEqual(result["status"], "needs_image_interpretation")
        self.assertEqual(result["input"]["lat"], 47.126256)
        self.assertEqual(result["input"]["lon"], 27.632341)
        self.assertIn("google_maps_api_key_missing_static_map_download_skipped", result["security_warnings"])
        self.assertIn("maps.googleapis.com/maps/api/staticmap", result["input"]["image_reference"])
        self.assertEqual(result["evidence"]["nearest_intersection"]["intersection_id"], "INT056")
        self.assertEqual(result["evidence"]["record_counts"]["crashes"], 3)

    def test_coordinates_download_static_map_when_api_key_exists(self) -> None:
        def fake_download_binary(url: str, target: Path, timeout_seconds: int) -> None:
            target.write_bytes(b"fake-png")

        with patch.dict("os.environ", {"GOOGLE_MAPS_API_KEY": "test-secret"}, clear=True):
            with patch("road_safety_agent.core.map_acquisition.download_binary", side_effect=fake_download_binary):
                result = analyze_intersection(
                    coordinates="47.126256,27.632341",
                    locality="Iasi",
                    options={"write_artifacts": False},
                )
        self.assertTrue(result["input"]["image_reference"].startswith("samples"))
        self.assertEqual(result["input"]["lat"], 47.126256)
        self.assertEqual(result["input"]["lon"], 27.632341)
        self.assertNotIn("test-secret", json.dumps(result))
        self.assertEqual(result["evidence"]["image_acquisition"]["downloaded_path"].endswith(".png"), True)
        Path(result["evidence"]["image_acquisition"]["downloaded_path"]).unlink(missing_ok=True)

    def test_url_secret_is_redacted(self) -> None:
        url = "https://maps.googleapis.com/maps/api/staticmap?center=44.4355,26.1028&zoom=19&key=SECRET123"
        result = analyze_intersection(url, options={"write_artifacts": False})
        serialized = json.dumps(result)
        self.assertNotIn("SECRET123", serialized)
        self.assertIn("key_redacted_from_url", result["security_warnings"])

    def test_invalid_local_path_is_rejected(self) -> None:
        with self.assertRaises(SecurityError):
            analyze_intersection("../outside.png", options={"write_artifacts": False})

    def test_intersection_crashes_are_joined_even_when_segment_id_is_empty(self) -> None:
        result = analyze_intersection(
            coordinates="47.126256,27.632341",
            locality="Iasi",
            options={"write_artifacts": False},
        )
        self.assertEqual(result["evidence"]["nearest_intersection"]["intersection_id"], "INT056")
        self.assertEqual(result["evidence"]["record_counts"]["crashes"], 3)
        self.assertGreater(result["risk_score"], 0)
        self.assertTrue(any(signal["name"] == "crash_count" and signal["value"] == 3 for signal in result["data_signals"]))


if __name__ == "__main__":
    unittest.main()
