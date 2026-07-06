# Cost-Benefit Analysis Skill

## Purpose
Estimate which low-cost interventions are most attractive for the current risk profile.

## Inputs
- ranked recommendations
- risk level
- expected impact text
- structured score components and evidence returned by Python tools

## Output
- cost level
- benefit score
- cost score
- benefit/cost ratio

## Rules
- Prefer quick municipal actions: markings, signs, lighting fixes, speed calming.
- Do not recommend major construction in the hackathon MVP.
- Explain uncertainty where field inspection is required.
- Do not recompute data joins, exposure counts, crash counts, or citizen-report aggregates in the prompt.
- Use Python-produced score components and evidence summaries as the only quantitative inputs.
