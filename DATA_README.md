# Romania Road Safety Synthetic Data

This repository contains mock CSV inputs for a Romania road safety agent demo focused on Iasi and its peri-urban area.

## Disclaimer

All records in `synthetic_data/` are synthetic and generated for demo, testing, and hackathon use only. They do not represent real crashes, real people, or authoritative infrastructure inventories.

## Scope

- Geography: Iasi municipality plus nearby neighborhoods and communes
- Bounding box: latitude `47.15` to `47.20`, longitude `27.55` to `27.65`
- Date range: `2023-01-01` through `2026-06-29`
- Random seed: `42`

## Deliverables

- `synthetic_data/locations.csv`
- `synthetic_data/roads.csv`
- `synthetic_data/road_segments.csv`
- `synthetic_data/intersections.csv`
- `synthetic_data/crashes.csv`
- `synthetic_data/traffic_counts.csv`
- `synthetic_data/weather.csv`
- `synthetic_data/schools.csv`
- `synthetic_data/public_transport_stops.csv`
- `synthetic_data/citizen_reports.csv`
- `synthetic_data/inspection_photos.csv`
- `synthetic_data/road_assets.csv`
- `synthetic_data/data_dictionary.csv`
- `synthetic_data/validation_report.txt`

## Design Notes

- Romanian road names, authorities, and neighborhood names are used to keep the data locally recognizable.
- The generator seeds 10 blackspots with higher crash density, weaker asset coverage, and stronger pedestrian exposure.
- Weather is produced on a 3-hour cadence across the full analysis window to support crash-to-weather joins.
- Citizen reports include Romanian descriptions, duplicates, and early-warning signals ahead of some crashes.
- Foreign keys, coordinate bounds, date windows, and several realism constraints are checked in the validation report.

## Runtime Use

The checked-in CSVs are consumed by the road safety data agents during analysis. The current MCP runtime does not regenerate these files; it treats `synthetic_data/` as stable demo input.
