# Infrastructure Recommendation Skill

## Purpose
Generate practical interventions for a local council based on the top risk drivers.

## Inputs
- top risks
- risk level
- cost-benefit estimates
- visual and data evidence
- structured Python/pandas evidence summaries

## Output
- 2-5 recommended actions
- priority
- cost level
- rationale
- expected impact

## Rules
- Recommendations must be low-cost or medium-cost for the hackathon MVP.
- Tie every recommendation to evidence.
- Include field-validation language when the input is only a satellite image.
- Do not inspect raw CSV rows or perform joins inside the agent prompt.
- Use only normalized evidence from the Python data context and risk scoring tools.
- If evidence conflicts, surface the conflict instead of resolving it through ad hoc prompt reasoning.
