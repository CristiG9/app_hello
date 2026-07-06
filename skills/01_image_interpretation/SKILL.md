# Image Interpretation Skill

## Purpose
Inspect a raw satellite or map image of an intersection and extract visual road-safety signals. Do not use crash CSVs or citizen reports here.

## Inputs
- `image_url_or_path`: image file or Static Maps URL.
- Optional user context: locality, road name, coordinates.

## Output
Return an `image_observations` object:

```json
{
  "location": {"lat": 47.169722, "lon": 27.576522},
  "visual_findings": [
    {
      "signal": "multi_lane_weaving",
      "confidence": 0.88,
      "evidence": "Several approach lanes merge into a large roundabout.",
      "risk_weight": 5,
      "limitation": "Single satellite image; field validation required."
    }
  ]
}
```

## What To Look For
- road geometry: roundabout, crossroad, T-junction, skewed approach, slip lane
- vulnerable users: visible pedestrian crossings, bus stops, schools, bike lanes
- conflict cues: multi-lane weaving, wide crossing distance, unclear lane arrows, parking near conflict area
- infrastructure gaps visible from imagery: faded markings, missing refuge island, obstructed sight lines
- evidence and uncertainty for every finding

## Rules
- Never claim night lighting quality from a daytime satellite image.
- Never infer crash history from the image.
- Use `risk_weight` from 0 to 12, where 0 is contextual and 12 is severe visual conflict.
- If the image is unclear, return fewer findings and explicit limitations.
