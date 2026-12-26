# Holdout-02 Shadow Readiness Contract Trial (`holdout_plan_03.dxf`)

> **Readiness Gate:** `REVIEW_REQUIRED` (Shadow policy contract trial only via `scratch/shadow_readiness_contract_evaluator.py`; production source, tests, DXFs, `600 mm` cutoff, frozen reports, and alternate Plan 03 untouched.)

## 1. Two-Flank Window Shadow Contract Trial & False-Positive Controls

- **Existing Default Ambiguous-Only Annotator:** `{'evaluated_count': 4, 'accepted_count': 4, 'rejected_count': 0}` (unchanged).
- **Exercised Transitioned + Ambiguous Policy Scope (`10` evaluated):** `6` admitted (`['OBJ-WINDOW-GEOM-10D7B59F', 'OBJ-WINDOW-GEOM-F5C2DE6F', 'OBJ-WINDOW-GEOM-05E20792', 'OBJ-WINDOW-GEOM-AFE6CD09', 'OBJ-WINDOW-GEOM-7952E1A3', 'OBJ-WINDOW-GEOM-709122E9']`), `4` rejected (`creates_wall=False`, `creates_graph_edge=False`, `implies_wall_continuity_through_aperture=False`, `association_records_mutated=False`, `shadow_evidence_unique_host_wall_id=None`).
- **Unscoped Generic Sweep Across All 28 Openings (`28` evaluated):** `7` admitted (`['OBJ-WINDOW-GEOM-10D7B59F', 'OBJ-WINDOW-GEOM-F5C2DE6F', 'OBJ-WINDOW-GEOM-05E20792', 'OBJ-WINDOW-GEOM-851A3F7D', 'OBJ-WINDOW-GEOM-AFE6CD09', 'OBJ-WINDOW-GEOM-7952E1A3', 'OBJ-WINDOW-GEOM-709122E9']`) — automatically includes the identical 3rd `600 mm`-cutoff-affected window `OBJ-WINDOW-GEOM-851A3F7D` (`5C32BCF2 @ 602 mm` vs `C4BFABDA @ 598 mm`, caps `15F`/`15E`, `0.0/4.0 mm`), while still admitting **`0`** false positives on Regression (`favour_ground_floor.dxf`) and Holdout-01 (`holdout_plan_02.dxf`).

| Opening ID | Type | Existing Assoc Status / Host | Shadow Contract Verdict | Shadow Unique Host | Reason / Flanks & CAD Caps |
|---|---|---|---|---|---|
| `OBJ-WINDOW-GEOM-10D7B59F` | `WINDOW` | `AMBIGUOUS_HOST` (`None`) | **VERIFIED_TWO_FLANK_WINDOW_GAP_SHADOW** | `None` | before=`WALL-WALL-GEOM-35D1B693` (d=4.0mm, cap=['15D']) | after=`WALL-WALL-GEOM-123E3377` (d=4.0mm, cap=['15C']) | max_ov=4.0mm |
| `OBJ-WINDOW-GEOM-F5C2DE6F` | `WINDOW` | `PROVISIONAL_HOST` (`WALL-WALL-GEOM-887C937C`) | **VERIFIED_TWO_FLANK_WINDOW_GAP_SHADOW** | `None` | before=`WALL-WALL-GEOM-2E745B7D` (d=0.0mm, cap=['176']) | after=`WALL-WALL-GEOM-887C937C` (d=4.0mm, cap=['175']) | max_ov=4.0mm |
| `OBJ-WINDOW-GEOM-05E20792` | `WINDOW` | `PROVISIONAL_HOST` (`WALL-WALL-GEOM-3A3FD284`) | **VERIFIED_TWO_FLANK_WINDOW_GAP_SHADOW** | `None` | before=`WALL-WALL-GEOM-F923B338` (d=0.0mm, cap=['16E']) | after=`WALL-WALL-GEOM-3A3FD284` (d=4.0mm, cap=['16D']) | max_ov=4.0mm |
| `OBJ-WINDOW-GEOM-AFE6CD09` | `WINDOW` | `AMBIGUOUS_HOST` (`None`) | **VERIFIED_TWO_FLANK_WINDOW_GAP_SHADOW** | `None` | before=`WALL-WALL-GEOM-EF5B561F` (d=0.0mm, cap=['151']) | after=`WALL-WALL-GEOM-354B21E2` (d=0.0mm, cap=['152']) | max_ov=0.0mm |
| `OBJ-WINDOW-GEOM-7952E1A3` | `WINDOW` | `AMBIGUOUS_HOST` (`None`) | **VERIFIED_TWO_FLANK_WINDOW_GAP_SHADOW** | `None` | before=`WALL-WALL-GEOM-354B21E2` (d=0.0mm, cap=['153']) | after=`WALL-WALL-GEOM-23602D5F` (d=0.0mm, cap=['154']) | max_ov=0.0mm |
| `OBJ-WINDOW-GEOM-709122E9` | `WINDOW` | `AMBIGUOUS_HOST` (`None`) | **VERIFIED_TWO_FLANK_WINDOW_GAP_SHADOW** | `None` | before=`WALL-WALL-GEOM-3A3FD284` (d=0.0mm, cap=['168']) | after=`WALL-WALL-GEOM-5C32BCF2` (d=4.0mm, cap=['167']) | max_ov=4.0mm |
| `OBJ-DOOR-GEOM-B286295C` | `DOOR` | `PROVISIONAL_HOST` (`WALL-WALL-GEOM-2F50495F`) | **REJECTED_NON_WINDOW_OPENING** | `None` | Opening type DOOR excluded from two-flank window-gap shadow contract |
| `OBJ-WINDOW-GEOM-8C98AF93` | `WINDOW` | `PROVISIONAL_HOST` (`WALL-WALL-GEOM-35D1B693`) | **REJECTED_ONE_SIDED_OR_MISSING_FLANK** | `None` | Flanking wall present on after-gap side (WALL-WALL-GEOM-35D1B693) only; missing before-gap flanking wall. |
| `OBJ-WINDOW-GEOM-581C2A07` | `WINDOW` | `AMBIGUOUS_HOST` (`None`) | **EXCLUDED_EXISTING_PROTECTED_GAP** | `None` | Protected by existing preserved gap {'gap_id': 'GAP-EXP-017', 'gap_status': 'AMBIGUOUS_GAP', 'is_quarantined': False} |
| `OBJ-WINDOW-GEOM-61774476` | `WINDOW` | `PROVISIONAL_HOST` (`WALL-WALL-GEOM-887C937C`) | **REJECTED_ONE_SIDED_OR_MISSING_FLANK** | `None` | Flanking wall present on before-gap side (WALL-WALL-GEOM-887C937C) only; missing after-gap flanking wall. |

- **Additional Discovered Unscoped Candidate (`OBJ-WINDOW-GEOM-851A3F7D`):** Legacy `PROVISIONAL_HOST(WALL-WALL-GEOM-C4BFABDA)` preserved unchanged (`score=0.751`, `margin=0.001`); shadow contract admits as `VERIFIED_TWO_FLANK_WINDOW_GAP_SHADOW` with `unique_host=None` (`5C32BCF2` cap `15F` at `0.0 mm`, `C4BFABDA` cap `15E` at `4.0 mm`).
- **Synthetic Fail-Closed Controls:** `non_independent_shared_primitive_flanks` -> `REJECTED_NON_INDEPENDENT_FLANK_PROVENANCE`; `missing_cad_end_cap_provenance` -> `REJECTED_MISSING_CAD_END_CAP_PROVENANCE`.

## 2. Machine-Checkable Downstream Input Inventory (`35` Walls / `70` Physical Endpoints)

- **Physical Connections:** **`0/70`** attached (`70` physically unresolved).
- **Virtual Junction Shadow Evidence:** **`32/70`** endpoint virtual attachments + `10` interior contacts across **`21`** junctions (`11 CORNER_L`, `10 T_JUNCTION`) and **`14`** virtual components (`4` isolated) — strictly `LABELED_SHADOW_VIRTUAL_ONLY`, `promoted_to_physical_attachment=False`.
- **Unattached Endpoints (`38`):** `32` protected opening boundaries + `1` source-backed intentional end (`E33`) + `5` residual uncertainties (`E16`, `E22`, `E20`, `E21`, `E35`).
- **Preserved Decisions:** `E16/E22` (`FF`) unsupported span preserved; `E34` (`2F50495F`, `AA/AC`, `637.5 mm`) attached virtually via `VJ-NODE-010` / `VJ-NODE-021`; `E20` kept at no-promotion per `e20_shadow_sensitivity.md`; `E21`/`E35` kept unresolved.

## 3. Benchmark Parity, Adoptable Scope & Approval Required

- **regression**: `zero_wall_drift=True` (`56/56`), `default_ambiguous_annotator={'evaluated_count': 0, 'accepted_count': 0, 'rejected_count': 0}`, `unscoped_downstream_contract={'evaluated_count': 46, 'admitted_count': 0, 'rejected_count': 46, 'admitted_ids': []}`.
- **holdout_01**: `zero_wall_drift=True` (`65/65`), `default_ambiguous_annotator={'evaluated_count': 0, 'accepted_count': 0, 'rejected_count': 0}`, `unscoped_downstream_contract={'evaluated_count': 51, 'admitted_count': 0, 'rejected_count': 51, 'admitted_ids': []}`.

- **Can Be Adopted Strictly as Labeled Shadow Evidence Contract:** Two-flank window-gap shadow evidence (`unique_host=None`, zero edge/wall/continuity inference) and labeled virtual-junction connectivity (`VIRTUAL_ONLY`, zero physical promotion).
- **Remains `REVIEW_REQUIRED` (Authority Needed):** Overall Holdout-02 readiness promotion, host-selection across two-flank piers, shared-face `E20` / behind-door `E21` / header `E35` / door `B286295C` policy, and any production/validator integration.

## 4. Verified Output Artifacts (`reports/holdout_02_shadow_readiness_contract/`)

- `verification.json`: `DA19C809FE712679F7A5BC4EC762624B447254964D9469A2E82087454933D3E4`
