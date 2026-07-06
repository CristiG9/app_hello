# Infrastructure Safety Recommendation System

## Overview

This project implements an AI-agent driven road safety recommendation system for crossroads and urban areas. Codex provides the conversational agent layer, and the Python MCP server provides the central tool hub for structured data retrieval, scoring, and recommendation generation.

The system is designed for the Kaggle AI Agents capstone as an `Agents for Good` project: it helps local councils quickly inspect risky locations, understand evidence, and prioritize low-cost interventions.

## Architecture

The runtime follows a hub-and-spoke pattern:

- Codex conversation: user-facing planner and synthesis layer.
- Infrastructure Safety Agent skill: road safety investigation playbook for Codex.
- MCP server: central data hub and tool registry.
- Specialist workflows: citizen report analysis, risk scoring, and cost-benefit ranking.
- Aggregation layer: merges specialist outputs into final recommendations.
- Synthetic data layer: demo crash, report, traffic, infrastructure, school, and transport-stop data.

## Core MCP Tools

- `list_intersections`: lightweight discovery index.
- `get_intersection_details`: coordinates and nearby context counts.
- `fetch_satellite_image`: Google Static Maps satellite image retrieval and caching.
- `get_crash_history`: nearby crash records.
- `get_citizen_reports`: nearby citizen complaints and reports.
- `get_traffic_data`: vehicle, pedestrian, and bicycle exposure data.
- `get_infrastructure_context`: road segments, assets, schools, and public transport stops.
- `rank_blackspots`: ranked top road segments for the locality/sector RFC workflow with Markdown/CSV/JSON artifacts.
- `investigate_intersection`: high-level hub-and-spoke investigation for one location.
- `prioritize_intersections`: ranked city/sector triage across known intersections.
- `analyze_intersection`: image-oriented analysis flow using visual observations.

## Workflow

1. User selects a locality or sector, such as the synthetic Iasi demo area.
2. Codex uses the Infrastructure Safety Agent skill to choose `rank_blackspots` for the RFC top-10 workflow.
3. The MCP server loads synthetic crash, report, traffic, and infrastructure data.
4. The geospatial layer builds a context for each road segment.
5. The scoring and explainability layer ranks the highest-risk segments.
6. The recommendation layer attaches low-cost countermeasures and cost-benefit signals.
7. The reporting layer returns JSON and can write Markdown/CSV/JSON artifacts for judges or council users.

## Skill Outputs

`citizen_report_analyzer` emits:

- report type signals;
- high-severity report counts;
- unresolved report counts;
- citizen-observed risk themes.

`risk_scoring` emits:

- pedestrian risk score;
- vehicle risk score;
- combined risk score;
- top risk signals;
- interpretable scoring components.

`cost_benefit` emits:

- ranked intervention options;
- cost level;
- benefit score;
- benefit-cost ratio;
- uncertainty label.

## Success Metrics

- Recommendation relevance for municipal safety users.
- End-to-end processing time for investigation and prioritization.
- Traceability of evidence through `tool_trace` and structured outputs.
- Clarity of explanations in Codex conversation.
- User feedback from demo reviewers and local-policy stakeholders.

## Future Enhancements

- Real crash and infrastructure API integrations.
- Persistent database storage with PostgreSQL.
- Redis-backed caching for map imagery and repeated location analysis.
- More advanced pedestrian and vehicle risk models.
- Computer vision preprocessing for imagery.
- Event queue for long-running city-scale analysis.
- Continuous model calibration and policy A/B testing.
