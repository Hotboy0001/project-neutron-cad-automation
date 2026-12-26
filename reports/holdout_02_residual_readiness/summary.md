# Holdout-02 Residual Readiness Audit (`holdout_plan_03.dxf`)

> **Readiness Verdict:** `REVIEW_REQUIRED` (Shadow audit only; `production_readiness_flags_unchanged = true`; verified evaluator, code, tests, DXFs, frozen reports, and alternate Plan 03 untouched.)

- **Authoritative Shadow Input:** `reports/holdout_02_window_gate_fix_codex_verify/holdout_plan_03_shadow_comparison.json` (`A2BECE1A0AC7DC18A3B98791A02CC609316A1717150D6B7C41BFED3AC4C9AEA4`)
- **Prior Dispositions Baseline:** `reports/holdout_02_readiness_review/verification.json` (`D2D5B814682F02DA48823FF4F89DFF5BCBEF3D0D44B0F08424E5F1F9C47467D7`)
- **Authorized DXF:** `input/holdout_plan_03.dxf` (`9956A3BAF1EEACCAA6AF1ABF440117F59836CC4A81323687BA4C557D5B0C11F2`)
- **Immutable 28-Record Associations:** `reports/holdout_plan_03_opening_wall_associations.json` (`D37B2B13CD66488CA0CFEBF1BCA3F28ADB3BF0833F2A507A5DE69A23B4423334`)

## 1. Exact Endpoint Identity & Physical/Virtual Accounting Reconciliation

| Metric | Frozen Baseline (`97269B95...`) | Prior Shadow R1+R2 (`1B3ACA4D...`) | Authoritative Shadow R1+R2+R3 (`A2BECE1A...`) |
|---|---:|---:|---:|
| Walls / Centerline Length (mm) / Unique Prims | 29 / 43838.5 / 73 | 34 / 52472.5 / 88 | 35 / 53110.0 / 90 |
| **Physical Endpoints Attached** | **0/58 (unresolved: 58)** | **0/68 (unresolved: 68)** | **0/70 (unresolved: 70)** |
| **Virtual Endpoints Attached** | **23/58 (unattached: 35)** | **29/68 (unattached: 39)** | **32/70 (unattached: 38)** |
| Virtual Junctions (`CORNER_L` / `T_JUNCTION` / `CROSS`) | 9 / 5 / 0 | 10 / 9 / 0 | 11 / 10 / 0 |
| Virtual Graph Edges / Components | 14 / 15 | 19 / 15 | 21 / 14 |

- **Exact Set Reconciliation:** Removing resolved `E34` (`WALL-WALL-GEOM-782B091C END`) from the prior `39` leaves **exactly the `38`** current `remaining_unresolved_virtual_endpoints` (`unexpected_newly_unattached = []`).
- **Two New E34 Physical Endpoints (`WALL-WALL-GEOM-2F50495F`, handles `AA`/`AC`, `637.5 mm`, `112.5 mm`):** Both remain physically unattached (`0/70`), while both attach virtually with `CONFIRMED` status (`START_ENDPOINT` at `VJ-NODE-010` `CORNER_L` with `782B091C END`, returns `C1/C2`; `END_ENDPOINT` at `VJ-NODE-021` `T_JUNCTION` with `6CABDE16 SEGMENT_INTERIOR`, returns `90/8F`), moving virtual attachments `29 -> 32` and components `15 -> 14`.
- **38 Remaining Dispositions:** `protected opening boundary = 32`, `source-backed intentional end = 1` (`E33`), `evidence-backed connection candidate = 0`, `unresolved evidence = 5` (`E16`, `E22`, `E20`, `E21`, `E35`).
- **Four No-Host Two-Flank Window Annotations:** Independently corroborate `8` of the `32` protected-opening-boundary endpoints (`NEW-E28-H2` & `E14` at `AFE6CD09`; `NEW-E28-H1` & `E13` at `7952E1A3`; `NEW-E25-H1` & `E11` at `10D7B59F`; `NEW-E29-H2` & `NEW-E32-H1` at `709122E9`) as two-sided opening gaps while `creates_wall_or_graph_edge=False` and `single_host_associations_modified=False`.
- **E16/E22 (`423565B4 START` / `4181C0FB END` / `FF`):** Both remain present in the `38` unattached endpoints; `FF` (`1,849.0 mm`, single un-paired line) has zero primitive ownership and zero synthesized span.

## 2. Re-Examination of Remaining Potentially Material Cases (`E16/E22`, `E20`, `E21`, `E35`)

| Marker(s) | Wall / End | Independent DXF Faces & Extent | Ownership / Blocking Evidence | Nearest Aperture Clearance | Assessment & Scope |
|---|---|---|---|---|---|
| `E16`, `E22` | `423565B4 START`, `4181C0FB END` | Caps `225`, `223` across single `1,849.0 mm` axial line `FF` (`0.25 mm` offset), **0 paired face** | `FF` unowned (`PROP-WALL-0040/0058/0134/0135` rejected) | `1,217.8 mm` (`9D7CB3FA`), `2,112.5 mm` (`B87BE43E`) | Preserve unsupported span; no repair in scope |
| `E20` | `72889112 START` | Owned `7E` (`469.5 mm`) + `86` (`1,148.5 mm`) vs unassigned inner face `7F` (`1,148.5 mm`) at `112.5 mm`; caps `300` (north, `327.5 mm` past START) & `173` (south, `351.5 mm` past END) | `86` already owned by `72889112` (`PROP-WALL-0002` conflict); skips R2/R3 exclusivity | `0.0 mm` ap / `4.01 mm` bbox to `4FA42B65` (north); `0.0 mm` ap / `0.25 mm` bbox to `B87BE43E` (south) | **Genuine shared-outer-face continuation defect** (minimal experiment only: opt-in partial continuation along `86/7F` up to `300`/`173` within `REVIEW_REQUIRED` shadow) |
| `E21` | `BBE37633 START` | Owned `DF` (`2,000.0 mm`) + `E1` (`800.0 mm`) vs unassigned `E0` (`1,200.0 mm`) + `202` (`112.5 mm`); SW vertical `(80, 87)` (`1,561.0 mm` overlap) unowned | `DF` owned (`PROP-WALL-0123` conflict); `(80, 87)` stuck in `PROP-WALL-0002` & unanchored SW corner | `DF/E0` box is `0.0 mm` bbox / `50.0 mm` ap (`106.25 mm` cl) to `DOOR 9D7CB3FA` (`1F2/1F3/1F5`); `(80,87)` touches `WIN B87BE43E` at `0.0 mm` | Honest uncertainty: behind-door framing + SW corner policy required; do not auto-synthesize |
| `E35` | `6049A2A4 START` | Owned `D5`/`D7` facing unassigned T-header: `C9` (`512.5 mm`), stubs `CD`/`CE` (`200.0 mm` each), caps `228/D6` (dup) & `24E` | R2 `UNCERTAIN_NON_PERIMETER_INTERIOR`; R3 blocked (`39%` stub overlap, dup `228/D6`) | West `0.0 mm` bbox / `36.0 mm` box (`52.89 mm` cl) to `A5A1281C`; East `0.0 mm` bbox / `36.0 mm` box (`52.53 mm` cl) to `216C7A8A` | Honest uncertainty: dual-door header (`-1 + 2 = +1` net unattached); no defect urgency |

## 3. Opening Status Transition Reconciliation & Newly Provisional Audit (28 Openings)

- **Immutable Pre-Completion 28-Record Baseline (`D37B2B13...`):** `{'REJECTED_OPENING_REVIEW': 1, 'PROVISIONAL_HOST': 10, 'UNHOSTED_NETWORK_COVERAGE': 6, 'REJECTED_GEOMETRIC_MISMATCH': 10, 'AMBIGUOUS_HOST': 1}` — unchanged.
- **Preserved Provisional Gaps:** `GAP-EXP-018` (`B29710D2`, `PROVISIONAL_GAP`) and `GAP-EXP-025` (`E9B1A295`, `PROVISIONAL_GAP`) — unchanged.
- **Frozen Post-Gap (`fpg`):** `{'PROVISIONAL_HOST': 13, 'REJECTED_GEOMETRIC_MISMATCH': 11, 'REJECTED_OPENING_REVIEW': 1, 'AMBIGUOUS_HOST': 1, 'UNHOSTED_NETWORK_COVERAGE': 2}`
- **Prior Shadow R1+R2 (`r2`):** `{'PROVISIONAL_HOST': 14, 'REJECTED_GEOMETRIC_MISMATCH': 7, 'REJECTED_OPENING_REVIEW': 1, 'AMBIGUOUS_HOST': 5, 'UNHOSTED_NETWORK_COVERAGE': 1}`
- **Current Authoritative Shadow R1+R2+R3 (`r3`, matching `A2BECE1A...`):** `{'PROVISIONAL_HOST': 15, 'REJECTED_GEOMETRIC_MISMATCH': 6, 'REJECTED_OPENING_REVIEW': 1, 'AMBIGUOUS_HOST': 5, 'UNHOSTED_NETWORK_COVERAGE': 1}`
- **Corrections vs Earlier Summary Claims:**
  1. Adding E34 (`WALL-WALL-GEOM-2F50495F`) transitioned **`OBJ-DOOR-GEOM-B286295C`** (`r2 -> r3`) from `REJECTED_GEOMETRIC_MISMATCH` (`None`) to **`PROVISIONAL_HOST`** (`WALL-WALL-GEOM-2F50495F`, `score=0.51`, `margin=0.018` over `68DE941F`, collision dispute, bbox `112.5 mm` / ap `234.62 mm`), explaining `PROVISIONAL_HOST 14 -> 15` and `REJECTED_GEOMETRIC_MISMATCH 7 -> 6`.
  2. Auditing all **4 newly `PROVISIONAL_HOST` windows** (`r2/r3` vs `fpg`) reveals two distinct sub-cases, **none eligible as a unique host wall**:
     - **2 are 600mm-Cutoff Boundary Artifacts With Independent Two-Sided Bracketing (`F5C2DE6F`, `05E20792`):** Both actually pass `evaluate_aperture_longitudinal_bracketing` (`bracketing_predicate_passed=True`, `distinct_flanks=True`, `max_interior_overlap=4.0 mm <= 5.0 mm`, margins `0.001`). They received `PROVISIONAL_HOST` (`887C937C` & `3A3FD284`) solely because a `4.0 mm` endpoint overlap yields `longitudinal_offset = 598.0 mm <= 600.0 mm` while the opposing `0.0 mm`-gap seed jamb sits at `602.0 mm > 600.0 mm` (`REJECTED_DISTANCE`). Including the `4` `AMBIGUOUS_HOST` windows, **6** post-completion windows (not just 4) actually have two-sided gap evidence.
     - **2 are True One-Sided Provisional Associations (`61774476`, `8C98AF93`):** Both fail two-sided bracketing (`bracketing_predicate_passed=False`) because the opposite jamb pier is unreconstructed in the wall network — `61774476` faces unassigned `32D` (`440.5 mm`) paired with owned `9C` (`E559F80D`) at `4.0 mm` cap `169`; `8C98AF93` faces `LWPOLYLINE` entities `32A` (`677.5 mm`) / `329` (`2,456.5 mm`) at `0.0 mm` south jamb.

## 4. Genuine Unresolved Decisions & Production Gate Disposition

- **Production Gate:** **`REVIEW_REQUIRED`** (unchanged; zero automatic repair recommended for production).
- **Genuine Unresolved Decisions Requiring Explicit Engineering Disposition:**
  1. Two-flank window gap & host-selection policy across `4` `AMBIGUOUS_HOST` windows + `2` `600 mm`-cutoff-affected `PROVISIONAL_HOST` windows (`F5C2DE6F`, `05E20792`) + `2` legacy provisional gaps (`GAP-EXP-018`, `GAP-EXP-025`).
  2. Shared-face wall continuation policy (`E20` `86/7F` north/south extensions; `61774476` north `9C/32D`).
  3. `LWPOLYLINE` extraction (`32A/329` south of `8C98AF93`) & behind-door framing (`E21` `DF/E0/202` + west vertical `80/87`).
  4. Dual-door interior short header policy (`E35` `C9/CD/CE`) & low-margin door `B286295C` provisional host dispute on `2F50495F`.
  5. Physical-to-virtual junction promotion contract before downstream structural synthesis.

## 5. Verified Output Hashes (`reports/holdout_02_residual_readiness/`)

- `reports/holdout_02_residual_readiness/verification.json`: `34573D8F7580C64D59044BDA0D3D88E25A57926BFC2C92C11B8FB6130235A433`
