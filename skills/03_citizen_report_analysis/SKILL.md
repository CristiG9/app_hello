# Citizen Report Analysis Skill

## Purpose
Turn citizen reports into risk signals for the selected road segment.

## Inputs
- `synthetic_data/citizen_reports.csv`
- nearest segment and intersection ids
- pandas DataFrame summaries produced by the Python data context tool

## Output
- weighted report signal
- top report themes such as speeding, signage, lighting, dangerous crossing
- status notes for duplicate, resolved, validated, or new reports

## Rules
- Do not count duplicate reports as independent proof.
- Use reports as early-warning signals, not final engineering conclusions.
- Quote report themes, not private user data.
- Do not manually join, deduplicate, group, or filter citizen reports in the agent prompt.
- Use Python/pandas for all joins against selected segments, duplicate handling, status counts, severity weighting, and theme aggregation.
- Only interpret structured Python outputs such as report counts, theme counts, duplicate flags, validation status, and unresolved high-severity signals.
