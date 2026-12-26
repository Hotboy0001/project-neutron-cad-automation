# Shadow Verification Summary: Local Interior Pier & Two-Flank Window Gap (holdout_plan_03)

> Readiness: `REVIEW_REQUIRED` (Shadow mode only; frozen inputs, completion baseline, 28-record opening baseline, and production behavior preserved unmodified).

## Primary Drawing Metrics Across Stages

| Metric Category | Baseline Frozen | Prior Shadow (R1+R2) | Candidate Shadow (+Local Pier +Win Gap) |
|---|---:|---:|---:|
| Walls / Length (mm) / Unique Primitives | 29 / 43838.5 / 73 | 34 / 52472.5 / 88 | 35 / 53110.0 / 90 |
| Physical Endpoints (Resolved / Unresolved / Total) | 0 / 58 / 58 | 0 / 68 / 68 | 0 / 70 / 70 |
| Virtual Attachments (Resolved / Unresolved / Total) | 23 / 35 / 58 | 29 / 39 / 68 | 32 / 38 / 70 |
| Virtual Junctions (`CORNER_L` / `T_JUNCTION` / Components) | 9 / 5 / 15 | 10 / 9 / 15 | 11 / 10 / 14 |
| Full-Network Aperture Interference | — | — | `PASSED_ZERO_NEW_WALL_INTERFERENCE` |

## Rule 1: Local Interior Paired-Face Wall Reconstruction

- Evaluated candidates: `1`, accepted: `1`, newly assigned handles: `['AA', 'AC']`, newly added length: `637.5` mm.
- Virtual endpoints newly resolved: `[('WALL-WALL-GEOM-782B091C', 'END')]` (plus both endpoints of the newly accepted interior wall attached via `CORNER_L` and `T_JUNCTION`).
- **WALL-WALL-GEOM-2F50495F**: handles `['AA', 'AC']`, length `637.5` mm, thickness `112.5` mm, start=WALL-WALL-GEOM-782B091C (`CORNER_L`, returns `['C1', 'C2']`), end=WALL-WALL-GEOM-6CABDE16 (`T_JUNCTION`, returns `['90', '8F']`).

## Rule 2: Two-Flank Window Gap Shadow Annotation

- Evaluated ambiguous window gaps: `4`, accepted: `4`, rejected: `0` (`creates_wall_or_graph_edge=False`, `single_host_associations_modified=False`).
- **OBJ-WINDOW-GEOM-10D7B59F**: `SUPPORTED_TWO_FLANK_WINDOW_GAP`, width `1204.0` mm, single_host=`None` (`AMBIGUOUS_HOST`), flanks=(`WALL-WALL-GEOM-35D1B693`, `WALL-WALL-GEOM-123E3377`), max_intrusion=`4.0` mm, reversible=`True`.
- **OBJ-WINDOW-GEOM-AFE6CD09**: `SUPPORTED_TWO_FLANK_WINDOW_GAP`, width `1200.0` mm, single_host=`None` (`AMBIGUOUS_HOST`), flanks=(`WALL-WALL-GEOM-EF5B561F`, `WALL-WALL-GEOM-354B21E2`), max_intrusion=`0.0` mm, reversible=`True`.
- **OBJ-WINDOW-GEOM-7952E1A3**: `SUPPORTED_TWO_FLANK_WINDOW_GAP`, width `1200.0` mm, single_host=`None` (`AMBIGUOUS_HOST`), flanks=(`WALL-WALL-GEOM-354B21E2`, `WALL-WALL-GEOM-23602D5F`), max_intrusion=`0.0` mm, reversible=`True`.
- **OBJ-WINDOW-GEOM-709122E9**: `SUPPORTED_TWO_FLANK_WINDOW_GAP`, width `604.0` mm, single_host=`None` (`AMBIGUOUS_HOST`), flanks=(`WALL-WALL-GEOM-3A3FD284`, `WALL-WALL-GEOM-5C32BCF2`), max_intrusion=`4.0` mm, reversible=`True`.

## Synthetic Negative Controls (Fail-Closed Checks)

- `missing_flank`: rejected_cleanly=`True`, status=`REJECTED_MISSING_FLANK`
- `out_of_tolerance_intrusion`: rejected_cleanly=`True`, status=`REJECTED_APERTURE_INTERFERENCE`
- `transverse_aperture_crossing`: rejected_cleanly=`True`, status=`REJECTED_APERTURE_INTERFERENCE`
- `angled_30deg_interior_crossing`: rejected_cleanly=`True`, status=`REJECTED_APERTURE_INTERFERENCE`
- `metadata_only_30deg_crossing`: rejected_cleanly=`True`, status=`REJECTED_APERTURE_INTERFERENCE`
- `competing_same_side_flank`: rejected_cleanly=`True`, status=`REJECTED_COMPETING_FLANK_PAIRS`
- `non_distinct_flanks`: rejected_cleanly=`True`, status=`REJECTED_APERTURE_INTERFERENCE`

## Benchmark Zero-Drift Verification

- **regression**: zero_drift_vs_baseline=`True`, zero_drift_vs_prior_shadow=`True`, walls=`56`, length=`115883.0` mm, local_pier_evaluated=`26`, local_pier_accepted=`0`, window_gap_evaluated=`0`, window_gap_accepted=`0`, aperture_audit=`PASSED_ZERO_NEW_WALL_INTERFERENCE`.
- **holdout_01**: zero_drift_vs_baseline=`True`, zero_drift_vs_prior_shadow=`True`, walls=`65`, length=`95798.5` mm, local_pier_evaluated=`5`, local_pier_accepted=`0`, window_gap_evaluated=`0`, window_gap_accepted=`0`, aperture_audit=`PASSED_ZERO_NEW_WALL_INTERFERENCE`.
