# Holdout-02 Shadow Topology Repair Summary

> **Downstream Synthesis Readiness:** `REVIEW_REQUIRED` (Shadow evaluation only; pending independent Codex verification. All frozen Holdout-02, Regression, Holdout-01 baselines, association baselines, and source DXF files remain unmodified.)

## 1. Authoritative E01–E35 Case Dispositions

| Target Case | Status | Evidence & Metrics |
|---|---|---|
| **E26 / `VJ-NODE-013`** (`WALL-WALL-GEOM-6CABDE16` `START` / `WALL-WALL-GEOM-7C4A8F80` `START`) | **PASSED** (`T_JUNCTION -> CORNER_L`) | Coordinate `[20546448.2, -384398.2]`; bounded overshoot `56.2 mm <= 66.25 mm`; two independent CAD source-face turns (`2B2`/`8F` at outer `[20546391.95, -384341.95]`, snap `0.07 mm`; `C5`/`91` at inner `[20546504.45, -384454.45]`, snap `0.07 mm`); zero through-face continuation; aperture-safe path. Zero extra edge added (`edges_count`: `14 -> 14`), zero component merge (`connected_components_count`: `15 -> 15`), physical endpoint accounting untouched (`58` physical `UNRESOLVED_ENDPOINT` nodes). |
| **E29** (`WALL-WALL-GEOM-6CABDE16` `END`, East perimeter) | **PASSED** (`ACCEPTED_LOCAL_HOST_SPAN`) | Reconstructed host wall `WALL-WALL-GEOM-3A3FD284` (`1045.0 mm`, `112.5 mm` thickness), continuous outer face `9A`, two-sided inner flanks `32B` + `32C` accounting for `112.5 mm` T-mouth, virtual `T_JUNCTION` at `[20549660.8, -384398.2]`, zero aperture interference. |
| **E30** (`WALL-WALL-GEOM-BE28653A` `END`, East perimeter) | **PASSED** (`ACCEPTED_LOCAL_HOST_SPAN`) | Reconstructed host wall `WALL-WALL-GEOM-887C937C` (`1450.0 mm`, `112.5 mm` thickness), continuous outer face `9D`, two-sided inner flanks `A5` + `A6` accounting for `112.5 mm` T-mouth, virtual `T_JUNCTION` at `[20549660.8, -390123.2]`, zero aperture interference. |
| **E32** (`WALL-WALL-GEOM-68DE941F` `END`, East perimeter) | **PASSED** (`ACCEPTED_LOCAL_HOST_SPAN`) | Reconstructed host wall `WALL-WALL-GEOM-5C32BCF2` (`1667.5 mm`, `112.5 mm` thickness), continuous outer face `99`, two-sided inner flanks `A1` + `A2` accounting for `112.5 mm` T-mouth, virtual `T_JUNCTION` at `[20549660.8, -382785.8]`, zero aperture interference. |
| **E25** (`WALL-WALL-GEOM-865BFF69` `START`, West) & **E28** (`WALL-WALL-GEOM-DE475995` `START`, North) | **PASSED** (`ACCEPTED_LOCAL_HOST_SPAN`, additional generic matches) | Same generic local perimeter host rule reconstructed West pier `WALL-WALL-GEOM-35D1B693` (`83` + `79`/`7A`, `2288.0 mm`) across `E25` and North pier `WALL-WALL-GEOM-354B21E2` (`76` + `72`/`73`, `2183.5 mm`) across `E28` with exclusive primitive ownership (`88` unique wall handles total) and zero aperture interference. (Note: `E04` = `FBF175A4 START` and `E20` = `72889112 START` are unrelated and remain untouched unresolved endpoints.) |
| **E35** (`WALL-WALL-GEOM-6049A2A4` `START`, interior `C9`) | **FLAGGED UNCERTAIN (NOT ACCEPTED)** | Classified `UNCERTAIN_NON_PERIMETER_INTERIOR` (`512.5 mm`) because exterior-corridor visibility detects walls/openings beyond `C9`. |
| **E16/E22 (`WALL-WALL-GEOM-423565B4` `START` / `WALL-WALL-GEOM-4181C0FB` `END`, single line `FF`) & Existing Gaps (`GAP-EXP-018`, `GAP-EXP-025`)** | **PRESERVED INTACT (PROVEN FROM SHADOW ARTIFACTS)** | Both `E16` (`WALL-WALL-GEOM-423565B4` `START`, physical `PHYS-NODE-025` at `[20544948.25, -393292.0]`) and `E22` (`WALL-WALL-GEOM-4181C0FB` `END`, physical `PHYS-NODE-038` at `[20544948.25, -391443.0]`) remain unresolved in **both** physical endpoint accounting and `remaining_unresolved_virtual_endpoints_combined`. DXF handle `FF` (`1,849.0 mm` single axial line) is excluded from all `88` `completed_wall_primitive_handles` and has `0` synthesized spans crossing `[20544948.25, -391443.0..-393292.0]`. `E04` (`FBF175A4 START`), `E20` (`72889112 START`), `GAP-EXP-018` (`PROVISIONAL_GAP`, `1204.0 mm`), and `GAP-EXP-025` (`PROVISIONAL_GAP`, `1204.0 mm`) also remain untouched. |

## 2. Physical vs. Virtual Before / After Accounting (Holdout-02)

| Metric Category | Baseline Frozen (`97269B95...`) | Repair 1 Only (Overshoot Corner Rule) | Repair 1 + Repair 2 (Shadow Combined) |
|---|---:|---:|---:|
| Completed Walls / Centerline Length (mm) | 29 / 43,838.5 | 29 / 43,838.5 | 34 (+5 host piers) / 52,472.5 (+8,634.0) |
| Unique Wall Primitives / Duplicate Ownership | 73 / False | 73 / False | 88 (+15 exclusive handles) / False |
| **Physical Endpoint Accounting** (Resolved / Unresolved / Total) | **0 / 58 / 58** | **0 / 58 / 58** | **0 / 68 / 68** |
| **Physical Nodes / Physical Components** | **58 / 29** | **58 / 29** | **68 / 34** |
| **Virtual Attachment Topology** (Resolved / Unresolved / Total) | **23 / 35 / 58** | **24 / 34 / 58** | **29 / 39 / 68** |
| Virtual Junction Nodes (`CORNER_L` / `T_JUNCTION` / `CROSS`) | 14 (9 / 5 / 0) | 14 (10 / 4 / 0) | 19 (10 / 9 / 0) |
| Virtual Graph Edges / Connected Components / Isolated | 14 / 15 / 5 | 14 / 15 / 5 | 19 / 15 / 4 |
| Full-Network Aperture Interference | `PASSED_ZERO_NEW_WALL_INTERFERENCE` | `PASSED_ZERO_NEW_WALL_INTERFERENCE` | `PASSED_ZERO_NEW_WALL_INTERFERENCE` (0 crossings, 0 interior overlaps, 24 permitted jamb contacts) |

- **Unchanged 28-Opening Pre-Completion Association Baseline** (`reports/holdout_plan_03_opening_wall_associations.json`, SHA-256 `D37B2B13CD66488CA0CFEBF1BCA3F28ADB3BF0833F2A507A5DE69A23B4423334`):
  - `total_openings_evaluated = 28`: `PROVISIONAL_HOST: 10`, `AMBIGUOUS_HOST: 1`, `UNHOSTED_NETWORK_COVERAGE: 6`, `REJECTED_GEOMETRIC_MISMATCH: 10`, `REJECTED_OPENING_REVIEW: 1`.
- **Non-Circular Post-Completion Opening Association Shift (Without Synthesizing New Gaps):**
  - Before (`post_gap_diagnostic_association`): `PROVISIONAL_HOST: 13`, `AMBIGUOUS_HOST: 1`, `UNHOSTED_NETWORK_COVERAGE: 2`, `REJECTED_GEOMETRIC_MISMATCH: 11`, `REJECTED_OPENING_REVIEW: 1`.
  - After (Shadow R1+R2, preserved gaps only): `PROVISIONAL_HOST: 14`, `AMBIGUOUS_HOST: 5`, `UNHOSTED_NETWORK_COVERAGE: 1`, `REJECTED_GEOMETRIC_MISMATCH: 7`, `REJECTED_OPENING_REVIEW: 1`.

## 3. Regression & Holdout-01 Drift Parity

- **Regression (`favour_ground_floor.dxf`)**: **Zero drift** across physical and virtual metrics (`56` walls, `115,883.0 mm`, `214` unique primitives; physical `0/112` resolved/unresolved of `112`, `56` components; virtual `23/89` of `112`, `7` corners, `9` T-junctions, `40` components). Repair 1 rejected `VJ-NODE-016` (`FF3` continues straight through); Repair 2 flagged all `15` candidates as uncertain/rejected.
- **Holdout-01 (`holdout_plan_02.dxf`)**: **Zero drift** across physical and virtual metrics (`65` walls, `95,798.5 mm`, `153` unique primitives; physical `0/130` resolved/unresolved of `130`, `65` components; virtual `37/93` of `130`, `16` corners, `5` T-junctions, `44` components). Repair 1 rejected `VJ-NODE-025`/`026` (`B0`/`B1` overruns inner corner by `112.5 mm`); Repair 2 flagged `WALL-WALL-GEOM-B34E0A4E` (`UNCERTAIN_DUPLICATE_INNER_FACES`) and `WALL-WALL-GEOM-70733BA4` (`UNCERTAIN_SHORT_FLANK_STUB`).

## 4. Persisted Generic Evaluator, Rerun Parity & Recomputed Hashes

- **Persisted Generic Entry Point**: [shadow_topology_repair_evaluator.py](file:///C:/Users/joema/CAD-Automation/scratch/shadow_topology_repair_evaluator.py) (SHA-256 `C3AF6BEA06F062117F6E03E7B28D0101286986FDB6C7BEC45EEC3B471A63DBF4`) — accepts explicit read-only `--dxf`, `--completion-json`, `--openings-json`, `--associations-json`, repeatable `--benchmark`, and `--output-dir` paths with zero hardcoded IDs or production side effects.
- **Rerun Parity (`reports/holdout_02_topology_shadow_repair_rerun/`)**: Exact semantic parity verified against `reports/holdout_02_topology_shadow_repair/` (one E26 `CORNER_L` replacing `T_JUNCTION`, five aperture-safe exclusive hosts `E25/E28/E29/E30/E32`, `0/68` physical vs `29/39` virtual of `68`, zero Regression/Holdout-01 drift, exact 28-opening association baseline `10/1/6/10/1`, `REVIEW_REQUIRED`).
- **Frozen Baselines Verified Unmodified**:
  - `holdout_plan_03.dxf`: `9956A3BAF1EEACCAA6AF1ABF440117F59836CC4A81323687BA4C557D5B0C11F2`
  - `holdout_plan_03_wall_network_completion.json`: `97269B9563C3D92840273D86EE314A9097554192DEE8488366A4073D4AFC5CD4`
  - `holdout_plan_03_opening_wall_associations.json`: `D37B2B13CD66488CA0CFEBF1BCA3F28ADB3BF0833F2A507A5DE69A23B4423334`
  - `favour_ground_floor.dxf`: `7F50533552A8D90A2A2C20265A395664ED44A7D34FB939B17FF8E03C713F2CBD`
  - `holdout_plan_02.dxf`: `C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486`
- **Shadow Artifacts (`reports/holdout_02_topology_shadow_repair/`, SHA-256 recomputed)**:
  - [verification.json](file:///C:/Users/joema/CAD-Automation/reports/holdout_02_topology_shadow_repair/verification.json) (`59B96AA3075F08F8D2DD0AF76558C6A51CBB8055B3742CBDA419F17749F28543`)
  - [holdout_plan_03_shadow_comparison.json](file:///C:/Users/joema/CAD-Automation/reports/holdout_02_topology_shadow_repair/holdout_plan_03_shadow_comparison.json) (`23799B9FBE179375884D086CFEB5C47C86C44B2453768DEF491C543DBE8236EA`)
  - [regression_and_holdout01_drift_comparison.json](file:///C:/Users/joema/CAD-Automation/reports/holdout_02_topology_shadow_repair/regression_and_holdout01_drift_comparison.json) (`C3D2380E2FA0BB93916EFF3F980599D04CD53A901808572DE3D0B21F840BB440`)
  - [holdout_plan_03_shadow_before_after_overlay.svg](file:///C:/Users/joema/CAD-Automation/reports/holdout_02_topology_shadow_repair/holdout_plan_03_shadow_before_after_overlay.svg) (`6F8EBB277703D141AB3F47CF4C847463A2CD7E04673342B6E02DEA466B56BC5A`)
  - [holdout_plan_03_shadow_virtual_junctions.svg](file:///C:/Users/joema/CAD-Automation/reports/holdout_02_topology_shadow_repair/holdout_plan_03_shadow_virtual_junctions.svg) (`33B194F15C43CE59EE1FFDCED1B68E2FD467976563E6BA56039A0F0810DB4FA4`)
- **Rerun Artifacts (`reports/holdout_02_topology_shadow_repair_rerun/`)**:
  - [verification.json](file:///C:/Users/joema/CAD-Automation/reports/holdout_02_topology_shadow_repair_rerun/verification.json) (`1F47DC6AD645D7DB0E58694B465F4E15DB2CCB447F0A5BD61F5125E2AA0F2A96`)
  - [holdout_plan_03_shadow_comparison.json](file:///C:/Users/joema/CAD-Automation/reports/holdout_02_topology_shadow_repair_rerun/holdout_plan_03_shadow_comparison.json) (`B0676880D47C9A2DA5C69F6A03E5B3BC7D53FE5E5436A00E03CBEC4632FBD7A2`)
  - [benchmarks_drift_comparison.json](file:///C:/Users/joema/CAD-Automation/reports/holdout_02_topology_shadow_repair_rerun/benchmarks_drift_comparison.json) (`F98FF7D997347F3773FCFAD7EDBE34FB523CBBAF5A3C5D0BB41A4E8E05C2DC35`)
  - [holdout_plan_03_shadow_before_after_overlay.svg](file:///C:/Users/joema/CAD-Automation/reports/holdout_02_topology_shadow_repair_rerun/holdout_plan_03_shadow_before_after_overlay.svg) (`D75BF5895B9624F61CD907458036A5EED0688CFA40DE78E098C69807B8F819C2`)
  - [holdout_plan_03_shadow_virtual_junctions.svg](file:///C:/Users/joema/CAD-Automation/reports/holdout_02_topology_shadow_repair_rerun/holdout_plan_03_shadow_virtual_junctions.svg) (`33B194F15C43CE59EE1FFDCED1B68E2FD467976563E6BA56039A0F0810DB4FA4`)
  - [summary.md](file:///C:/Users/joema/CAD-Automation/reports/holdout_02_topology_shadow_repair_rerun/summary.md) (`7ED249D88AB9D18DE7696B6899D7D6C2A82C1A6A0722A681A801088243EE6DB0`)
