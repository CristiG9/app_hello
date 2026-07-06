# Crash Data Analysis Skill

## Purpose
Summarize synthetic crash history for the selected road segment or nearby intersection.

## Inputs
- `synthetic_data/crashes.csv`
- selected segment and nearest intersection from geospatial lookup
- pandas DataFrame summaries produced by the Python data context tool

## Output
- crash count
- severity-weighted score
- recurring contributing factors
- caveat that records are synthetic demo data, not authoritative public records

## Rules
- Do not treat synthetic crashes as real-world evidence.
- Keep the output explainable enough for a local council user.
- Separate severity from frequency.
- Do not manually join or filter crash records in the agent prompt.
- Use Python/pandas for all CSV loading, segment joins, filters, severity counts, and contributing-factor aggregations.
- Only reason over structured outputs returned by the Python data context tool, such as record counts, severity distributions, and top contributing factors.
