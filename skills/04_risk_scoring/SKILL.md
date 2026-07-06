# Risk Scoring Skill

## Purpose
Combine visual observations, crash history, citizen reports, traffic exposure, and infrastructure gaps into an interpretable risk score.

## Inputs
- `image_observations.visual_findings`
- crash summary produced by Python/pandas
- citizen report summary produced by Python/pandas
- traffic exposure proxy produced by Python/pandas
- road segment attributes and assets produced by Python/pandas

## Output
- `risk_score`: 0-100
- `risk_level`: low, medium, high, critical
- component scores
- top risk drivers

## Rules
- Explain every major score contribution.
- Do not hide low data coverage. If data is sparse, say so.
- Keep score deterministic once upstream observations are fixed.
- Do not perform joins, groupby operations, nearest-segment lookups, record filtering, or arithmetic over raw CSV rows in the agent prompt.
- Use only the structured summaries returned by Python tools for crash, citizen-report, traffic, and infrastructure data.
- If required data is missing from the Python output, mark the component as low-confidence instead of estimating it from raw records.
