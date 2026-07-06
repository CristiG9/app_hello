# Skills

The skill folders are ordered by the intended Antigravity flow:

1. `01_image_interpretation`: inspect the raw image and produce `image_observations`.
2. `02_crash_data_analysis`: read synthetic crash records for the selected segment.
3. `03_citizen_report_analysis`: read synthetic citizen reports and extract risk themes.
4. `04_risk_scoring`: combine visual and data signals into an interpretable score.
5. `05_cost_benefit_analysis`: compare low-cost interventions.
6. `06_infrastructure_recommendation`: produce practical council actions.
7. `07_report_generation`: assemble JSON and Markdown output.
8. `08_infrastructure_safety_orchestrator`: guide Codex as the conversational layer over the MCP hub-and-spoke workflow.

The image skill is the only place where visual facts should be inferred. The data skills use `synthetic_data/` after coordinates or a segment are available.

## Data Handling Rule

Agents must not perform joins, grouping, nearest-segment matching, aggregation, or record filtering in natural language. Any operation over `synthetic_data/` must be executed by Python code using pandas DataFrames or by an approved Python tool that returns structured results.

The agent's role is to:

- choose which skill/tool should run;
- inspect the structured output returned by Python;
- explain the findings, assumptions, and limitations.
- use high-level MCP workflows such as `investigate_intersection` and `prioritize_intersections` when the user asks conversational safety questions.

The Python/pandas layer's role is to:

- load CSV files;
- validate schemas;
- perform joins, filters, groupby operations, distance calculations, and aggregations;
- return deterministic summaries for risk scoring and reporting.
