# Phase 1.5E2C1: Frozen Holdout-01 Opening-to-Wall Association Evaluation Report

## 1. Executive Summary & Boundaries

Phase 1.5E2C1 executes the frozen-engine architectural evaluation of opening-to-wall host associations and gap reconciliations on Holdout 01 (`input/holdout_plan_02.dxf`).

The engine was frozen at `reports/holdout_plan_02_engine_snapshot_post_e2b2r.json`. All 36 production source files in `src/cad_automation` were cryptographically verified before and after execution with zero modifications.

### Strict Boundary Enforcement
- **Zero DXF Mutations**: Source DXF files remain 100% bit-for-bit identical to their intake baselines.
- **Strict Plan 03 Embargo**: Neither sealed Plan 03 file (`favour plan 03.dxf` / `favour plan 03 .dxf`) was accessed, listed, hashed, opened, or parsed.
- **Strict Shadow Mode**: No opening-to-wall associations were integrated into validation scoring; no wall-network completion or extension was performed; no automatic corrections were executed.
- **Zero Production Code Changes**: The production engine operated under strict read-only evaluation.

---

## 2. Cryptographic Integrity Baseline

Before and after execution, SHA-256 fingerprints were verified against the authoritative source manifest and engine snapshot:

| File Role | Relative Path | Verified SHA-256 Fingerprint | Status |
| :--- | :--- | :--- | :--- |
| **Diagnostic Holdout 01** | `input/holdout_plan_02.dxf` | `C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486` | **VERIFIED UNTOUCHED** |
| **Regression Baseline** | `input/favour_ground_floor.dxf` | `7F50533552A8D90A2A2C20265A395664ED44A7D34FB939B17FF8E03C713F2CBD` | **VERIFIED UNTOUCHED** |
| **Engine Snapshot** | `reports/holdout_plan_02_engine_snapshot_post_e2b2r.json` | 36 / 36 Production Source Files Match Bit-for-Bit | **FROZEN UNTOUCHED** |
| **Sealed Plan 03** | `favour plan 03.dxf` | Embargo Active | **SEALED (ZERO ACCESS)** |
| **Sealed Plan 03 (Alt)** | `favour plan 03 .dxf` | Embargo Active | **SEALED (ZERO ACCESS)** |

---

## 3. Dependency Verification Baseline

Before launching association inference, input artifact integrity was verified:

### A. Wall Network Artifact (`reports/holdout_plan_02_wall_network.json`)
- `source_filename`: `holdout_plan_02.dxf` (VERIFIED)
- `source_sha256`: `C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486` (VERIFIED)
- Wall assembly count: **61** (59 at 225.0 mm, 2 at 112.5 mm; zero at 110.0 mm)
- Unique Layer `0` wall primitives: **122** (zero duplicate assignments; zero opening primitives absorbed)
- Centerline length: **69,598.5 mm**
- Demoted stub candidate: `CAND-WALL-41F_420-22A97D` excluded from network and retained as `REVIEW_REQUIRED`.

### B. Opening Clusters Artifact (`reports/holdout_plan_02_opening_clusters.json`)
- `source_filename`: `holdout_plan_02.dxf` (VERIFIED)
- `source_sha256`: `C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486` (VERIFIED)
- Door assemblies: **17** (265 input primitives)
- Window assemblies: **34** (170 input primitives)
- Total openings: **51**
- Assigned opening primitives: **419**
- Unassigned reveal/tick primitives: **16**
- Membership conflicts: **0**

---

## 4. Opening-to-Wall Host Association Diagnostic Results

All 51 opening assemblies were evaluated individually against the 61 reconstructed wall assemblies.

### Association Summary Matrix

| Association Status Category | Total Count | Doors (17) | Windows (34) | Architectural & Topological Meaning |
| :--- | :---: | :---: | :---: | :--- |
| **`CONFIRMED_HOST`** | **0** | 0 | 0 | Requires full aperture projection supported by physical wall on both sides. Conservative seed network has zero pre-formed double-sided gaps. |
| **`PROVISIONAL_HOST`** | **9** | 5 | 4 | Credible longitudinal alignment and jamb endpoint contact, but wall segment terminates before opening center / projects outside span. |
| **`AMBIGUOUS_HOST`** | **26** | 1 | 25 | Opening bridges collinear wall segments or faces competing parallel walls with close score margins ($\le 0.15$). |
| **`UNHOSTED_NETWORK_COVERAGE`** | **1** | 1 | 0 | Located in floor plan sector without reconstructed wall assemblies ($>1,500$ mm to nearest wall). |
| **`REJECTED_OPENING_REVIEW`** | **2** | 2 | 0 | Both non-standard 389.4 mm door hypotheses quarantined in `REVIEW` band; zero hosts confirmed. |
| **`REJECTED_GEOMETRIC_MISMATCH`** | **13** | 8 | 5 | Wall nearby ($\le 800$ mm), but transverse offset exceeds corridor ($>225$ mm) or longitudinal offset exceeds tolerance ($>600$ mm). |
| **Total Openings Evaluated** | **51** | **17** | **34** | **100% of openings accounted for; zero duplicate evaluations.** |

---

## 5. Mandatory Special Handling Compliance

1. **Quarantine of 389.4 mm Door Hypotheses**:
   - `OBJ-DOOR-GEOM-0739E530`: Quarantined as `REJECTED_OPENING_REVIEW` (`confidence: 0.50`, `host_wall_id: null`).
   - `OBJ-DOOR-GEOM-B8BB1F66`: Quarantined as `REJECTED_OPENING_REVIEW` (`confidence: 0.50`, `host_wall_id: null`).
   - Neither received a confirmed or provisional host; neither produced accepted wall gaps.
2. **16 Door Reveal/Tick Primitives**:
   - All 16 primitives (`1B8`, `1BE`, `1CA`, `1D0`, `1D6`, `1E0`, `1E2`, `1E4`, `1E9`, `1EF`, `207`, `21D`, `22D`, `233`, `242`, `248`) remain strictly unassigned. Zero migration into assemblies.
3. **Individual Narrow Window Evaluation**:
   - All 34 narrow (300.0 mm) windows were evaluated individually with dedicated geometric projection checks.
   - 25 were classified as `AMBIGUOUS_HOST` due to bridging collinear segments.
   - 4 were classified as `PROVISIONAL_HOST` due to dominant endpoint contact.
   - 5 were classified as `REJECTED_GEOMETRIC_MISMATCH` due to excessive distance from wall endpoints.
4. **Demoted Stub Candidate Isolation**:
   - `CAND-WALL-41F_420-22A97D` remained excluded from the wall network throughout inference; zero openings attempted or established association with it.
5. **Single Selected Host Invariant**:
   - No opening has more than one selected host (`host_wall_id`).
   - All 26 ambiguous openings have `host_wall_id = null`, strictly rejecting arbitrary tie-breaking.

---

## 6. Gap Reconciliation Results

The reconstructed seed wall network contains exactly **zero** provisional opening gaps:
- Total provisional gaps: **0**
- Matched doors: **0**
- Matched windows: **0**
- Ambiguous openings: **0**
- Unmatched gaps: **0**

Because the seed wall network segments stop at opening jambs rather than bridging across openings, zero opening gaps were formed during initial network construction. The association engine truthfully reports zero gaps rather than synthesizing false gap records without continuous wall support on both sides.

Zero wall assemblies were split, extended, merged, or mutated during Phase 1.5E2C1.

---

## 7. Complete Primitive Accounting Reconciliation

Primitive accounting remains balanced with zero discrepancy across all stages:

| Component | Source Primitives | Assigned to Assemblies | Unassigned Primitives | Difference | Accounting Status |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **DOORS Layer** | 265 | 249 | 16 (Reveals) | 0 | **BALANCED** |
| **WINDOWS Layer** | 170 | 170 | 0 | 0 | **BALANCED** |
| **Opening Total** | **435** | **419** | **16** | **0** | **BALANCED** |
| **WALLS (Layer 0)**| 122 | 122 | 0 | 0 | **BALANCED** |
| **Total In Scope** | **557** | **541** | **16** | **0** | **BALANCED** |

- Zero primitives transferred between opening and wall assemblies.
- Zero wall geometry synthesized or modified.

---

## 8. Visual Review & Questionable Association Catalogue

Detailed visual inspection of [`holdout_plan_02_opening_wall_associations.svg`](holdout_plan_02_opening_wall_associations.svg) and [`holdout_plan_02_opening_gap_reconciliation.svg`](holdout_plan_02_opening_gap_reconciliation.svg) was conducted. Every opening exhibiting geometric ambiguity, endpoint projection, or rejection is catalogued below:

### Category A: Host Selected Beyond Wall Endpoint (`PROVISIONAL_HOST`: 9 Openings)
In these cases, a single dominant wall assembly exists within transverse corridor tolerance, but the opening aperture projects beyond the wall's longitudinal endpoint because the wall terminates at the jamb:

1. **`OBJ-DOOR-GEOM-A1170F42`** (DOOR) at `(20526952.5, -384055.0)`:
   - Selected Host: `WALL-WALL-GEOM-D8761520` (score: 0.73, normal dist: 47.5 mm).
   - Competitor: `WALL-WALL-GEOM-165EFD5B` (score: 0.57).
   - Reason: Aperture projects 443.0 mm before wall start; wall terminates before opening center.
2. **`OBJ-DOOR-GEOM-4B076DB4`** (DOOR) at `(20535745.5, -384739.8)`:
   - Selected Host: `WALL-WALL-GEOM-C0432B66` (score: 0.76, normal dist: 42.2 mm).
   - Reason: Aperture projects 367.8 mm before wall start; wall terminates before opening center.
3. **`OBJ-DOOR-GEOM-A501534D`** (DOOR) at `(20535745.5, -387410.0)`:
   - Selected Host: `WALL-WALL-GEOM-BBE37633` (score: 0.76, normal dist: 42.5 mm).
   - Reason: Aperture projects 367.8 mm before wall start; wall terminates before opening center.
4. **`OBJ-DOOR-GEOM-076784C2`** (DOOR) at `(20523572.5, -384739.8)`:
   - Selected Host: `WALL-WALL-GEOM-42C81967` (score: 0.76, normal dist: 42.2 mm).
   - Reason: Aperture projects 368.0 mm after wall end; wall terminates before opening center.
5. **`OBJ-DOOR-GEOM-7E0FF0B6`** (DOOR) at `(20523572.5, -387405.0)`:
   - Selected Host: `WALL-WALL-GEOM-C7C0E5A8` (score: 0.75, normal dist: 47.5 mm).
   - Reason: Aperture projects 368.0 mm after wall end; wall terminates before opening center.
6. **`OBJ-WINDOW-GEOM-30C81545`** (WINDOW) at `(20521827.5, -387316.5)`:
   - Selected Host: `WALL-WALL-GEOM-42265DD6` (score: 0.77, normal dist: 0.0 mm).
   - Competitors: `WALL-WALL-GEOM-05880D8D` (score: 0.75), `WALL-WALL-GEOM-C7C0E5A8` (score: 0.40).
   - Reason: Aperture projects 546.0 mm after wall end.
7. **`OBJ-WINDOW-GEOM-B551C293`** (WINDOW) at `(20521827.5, -384868.0)`:
   - Selected Host: `WALL-WALL-GEOM-1516D15E` (score: 0.76, normal dist: 0.0 mm).
   - Competitors: `WALL-WALL-GEOM-42C81967` (score: 0.38), `WALL-WALL-GEOM-70733BA4` (score: 0.35).
   - Reason: Aperture projects 580.5 mm before wall start.
8. **`OBJ-WINDOW-GEOM-6B98BD54`** (WINDOW) at `(20536177.5, -392892.5)`:
   - Selected Host: `WALL-WALL-GEOM-73DAF65E` (score: 0.94, normal dist: 0.0 mm).
   - Competitors: `WALL-WALL-GEOM-68161AE0` (score: 0.75), `WALL-WALL-GEOM-3797F7FD` (score: 0.50).
   - Reason: Aperture projects 150.0 mm before wall start.
9. **`OBJ-WINDOW-GEOM-1D07D297`** (WINDOW) at `(20537602.5, -387318.0)`:
   - Selected Host: `WALL-WALL-GEOM-6B6440D3` (score: 0.77, normal dist: 0.0 mm).
   - Competitors: `WALL-WALL-GEOM-09FC79A7` (score: 0.75), `WALL-WALL-GEOM-BBE37633` (score: 0.40).
   - Reason: Aperture projects 544.5 mm before wall start.

---

### Category B: Competing Walls with Close Score Margin (`AMBIGUOUS_HOST`: 26 Openings)
All 26 openings bridge collinear wall segments along outer boundaries or sit between two equally credible wall segments ($\Delta \text{score} \le 0.15$). In accordance with strict safety gates, `host_wall_id` was set to `null`:

1. **`OBJ-DOOR-GEOM-42F973A0`** (DOOR) at `(20529602.5, -382219.8)`:
   - Competing Hosts: `WALL-WALL-GEOM-074F3CFD` (score: 0.96) vs `WALL-WALL-GEOM-827543E8` (score: 0.95), margin: **0.01**.
   - Reason: Door bridges collinear vertical spine walls.
2. **`OBJ-WINDOW-GEOM-F2371A8F`** (WINDOW) at `(20521827.5, -390855.5)`:
   - Competing Hosts: `WALL-WALL-GEOM-357E35A2` (0.94) vs `WALL-WALL-GEOM-F561A209` (0.94), margin: **0.00**.
3. **`OBJ-WINDOW-GEOM-DEDFFA5F`** (WINDOW) at `(20521827.5, -390080.5)`:
   - Competing Hosts: `WALL-WALL-GEOM-7B7BE9B5` (0.94) vs `WALL-WALL-GEOM-357E35A2` (0.94), margin: **0.00**.
4. **`OBJ-WINDOW-GEOM-37B9A689`** (WINDOW) at `(20521827.5, -389305.5)`:
   - Competing Hosts: `WALL-WALL-GEOM-7B7BE9B5` (0.94) vs `WALL-WALL-GEOM-05880D8D` (0.94), margin: **0.00**.
5. **`OBJ-WINDOW-GEOM-E9BB7AC3`** (WINDOW) at `(20521827.5, -388530.5)`:
   - Competing Hosts: `WALL-WALL-GEOM-05880D8D` (0.94) vs `WALL-WALL-GEOM-42265DD6` (0.94), margin: **0.00**.
6. **`OBJ-WINDOW-GEOM-01CBCC90`** (WINDOW) at `(20521827.5, -383120.0)`:
   - Competing Hosts: `WALL-WALL-GEOM-F94DA166` (0.94) vs `WALL-WALL-GEOM-1516D15E` (0.94), margin: **0.00**.
7. **`OBJ-WINDOW-GEOM-26F26F7C`** (WINDOW) at `(20521827.5, -381734.5)`:
   - Competing Hosts: `WALL-WALL-GEOM-F94DA166` (0.94) vs `WALL-WALL-GEOM-0FE9B1C5` (0.94), margin: **0.00**.
8. **`OBJ-WINDOW-GEOM-0C0B350A`** (WINDOW) at `(20523067.5, -393162.5)`:
   - Competing Hosts: `WALL-WALL-GEOM-C1CD5047` (0.94) vs `WALL-WALL-GEOM-A3ED55C9` (0.94), margin: **0.00**.
9. **`OBJ-WINDOW-GEOM-8C469EE7`** (WINDOW) at `(20523067.5, -392415.5)`:
   - Competing Hosts: `WALL-WALL-GEOM-51E693B5` (0.94) vs `WALL-WALL-GEOM-C1CD5047` (0.94), margin: **0.00**.
10. **`OBJ-WINDOW-GEOM-55DE6E94`** (WINDOW) at `(20522965.0, -380575.0)`:
    - Competing Hosts: `WALL-WALL-GEOM-D683902F` (0.94) vs `WALL-WALL-GEOM-C5A1A218` (0.94), margin: **0.00**.
11. **`OBJ-WINDOW-GEOM-0B85F3FB`** (WINDOW) at `(20524345.0, -380575.0)`:
    - Competing Hosts: `WALL-WALL-GEOM-D683902F` (0.94) vs `WALL-WALL-GEOM-31B339BA` (0.94), margin: **0.00**.
12. **`OBJ-WINDOW-GEOM-E160CBE7`** (WINDOW) at `(20536327.5, -392415.5)`:
    - Competing Hosts: `WALL-WALL-GEOM-68161AE0` (0.94) vs `WALL-WALL-GEOM-73DAF65E` (0.94), margin: **0.00**.
13. **`OBJ-WINDOW-GEOM-55AEFD9A`** (WINDOW) at `(20533265.0, -381687.5)`:
    - Competing Hosts: `WALL-WALL-GEOM-2BEE5FB8` (0.94) vs `WALL-WALL-GEOM-08EE67A1` (0.94), margin: **0.00**.
14. **`OBJ-WINDOW-GEOM-0CB69AF7`** (WINDOW) at `(20526270.0, -381687.5)`:
    - Competing Hosts: `WALL-WALL-GEOM-85DC4767` (0.94) vs `WALL-WALL-GEOM-5F7E30E9` (0.94), margin: **0.00**.
15. **`OBJ-WINDOW-GEOM-DF21EEA7`** (WINDOW) at `(20527660.0, -381687.5)`:
    - Competing Hosts: `WALL-WALL-GEOM-85DC4767` (0.94) vs `WALL-WALL-GEOM-4DB8E6EC` (0.94), margin: **0.00**.
16. **`OBJ-WINDOW-GEOM-6F1C88EB`** (WINDOW) at `(20531875.0, -381687.5)`:
    - Competing Hosts: `WALL-WALL-GEOM-2BEE5FB8` (0.94) vs `WALL-WALL-GEOM-B2C25587` (0.94), margin: **0.00**.
17. **`OBJ-WINDOW-GEOM-BFA02254`** (WINDOW) at `(20535085.0, -380575.0)`:
    - Competing Hosts: `WALL-WALL-GEOM-AA098096` (0.94) vs `WALL-WALL-GEOM-002AC60D` (0.94), margin: **0.00**.
18. **`OBJ-WINDOW-GEOM-AF16C778`** (WINDOW) at `(20537602.5, -390855.5)`:
    - Competing Hosts: `WALL-WALL-GEOM-B897C92C` (0.94) vs `WALL-WALL-GEOM-F55488CC` (0.94), margin: **0.00**.
19. **`OBJ-WINDOW-GEOM-E87C77AE`** (WINDOW) at `(20537602.5, -390080.5)`:
    - Competing Hosts: `WALL-WALL-GEOM-377BAEBC` (0.94) vs `WALL-WALL-GEOM-B897C92C` (0.94), margin: **0.00**.
20. **`OBJ-WINDOW-GEOM-AD7B880E`** (WINDOW) at `(20537602.5, -389305.5)`:
    - Competing Hosts: `WALL-WALL-GEOM-09FC79A7` (0.94) vs `WALL-WALL-GEOM-377BAEBC` (0.94), margin: **0.00**.
21. **`OBJ-WINDOW-GEOM-C68F5E2B`** (WINDOW) at `(20537602.5, -388530.5)`:
    - Competing Hosts: `WALL-WALL-GEOM-6B6440D3` (0.94) vs `WALL-WALL-GEOM-09FC79A7` (0.94), margin: **0.00**.
22. **`OBJ-WINDOW-GEOM-A115ED81`** (WINDOW) at `(20537602.5, -383726.0)`:
    - Competing Hosts: `WALL-WALL-GEOM-260A8B0E` (0.94) vs `WALL-WALL-GEOM-2DD648BA` (0.94), margin: **0.00**.
23. **`OBJ-WINDOW-GEOM-6C51F132`** (WINDOW) at `(20537602.5, -382941.5)`:
    - Competing Hosts: `WALL-WALL-GEOM-5824FF67` (0.94) vs `WALL-WALL-GEOM-260A8B0E` (0.94), margin: **0.00**.
24. **`OBJ-WINDOW-GEOM-E646856A`** (WINDOW) at `(20537602.5, -382078.0)`:
    - Competing Hosts: `WALL-WALL-GEOM-5824FF67` (0.94) vs `WALL-WALL-GEOM-0BC08B09` (0.94), margin: **0.00**.
25. **`OBJ-WINDOW-GEOM-3531B032`** (WINDOW) at `(20537602.5, -381303.0)`:
    - Competing Hosts: `WALL-WALL-GEOM-0BC08B09` (0.94) vs `WALL-WALL-GEOM-DBD8287B` (0.94), margin: **0.00**.
26. **`OBJ-WINDOW-GEOM-DBE3FAEC`** (WINDOW) at `(20536480.0, -380575.0)`:
    - Competing Hosts: `WALL-WALL-GEOM-AA098096` (0.94) vs `WALL-WALL-GEOM-AB8C3DDD` (0.94), margin: **0.00**.

---

### Category C: Rejected Geometric Mismatches (`REJECTED_GEOMETRIC_MISMATCH`: 13 Openings)
These openings are situated near walls, but their aperture axes or transverse offsets fail geometric safety rules:

1. **`OBJ-DOOR-GEOM-229EF39F`** (DOOR) at `(20535492.5, -393860.0)`:
   - Nearest Wall: `WALL-WALL-GEOM-73DAF65E`.
   - Reason: Normal distance outside wall corridor (392.0 mm $> 225.0$ mm corridor limit).
2. **`OBJ-DOOR-GEOM-EF062A62`** (DOOR) at `(20523712.5, -393860.0)`:
   - Nearest Wall: `WALL-WALL-GEOM-C1CD5047`.
   - Reason: Normal distance outside wall corridor (392.5 mm $> 225.0$ mm).
3. **`OBJ-DOOR-GEOM-8FC583F2`** (DOOR) at `(20524437.5, -387405.0)`:
   - Nearest Wall: `WALL-WALL-GEOM-C7C0E5A8`.
   - Reason: Normal distance outside wall corridor (392.0 mm $> 225.0$ mm).
4. **`OBJ-DOOR-GEOM-F9FB128E`** (DOOR) at `(20524437.5, -384739.8)`:
   - Nearest Wall: `WALL-WALL-GEOM-8F0B4756`.
   - Reason: Normal distance outside wall corridor (392.0 mm $> 225.0$ mm).
5. **`OBJ-DOOR-GEOM-8C3A4986`** (DOOR) at `(20530867.5, -384744.8)`:
   - Nearest Wall: `WALL-WALL-GEOM-F3AD826A`.
   - Reason: Normal distance outside wall corridor (392.0 mm $> 225.0$ mm).
6. **`OBJ-DOOR-GEOM-01B8B3C1`** (DOOR) at `(20532252.5, -384055.0)`:
   - Nearest Wall: `WALL-WALL-GEOM-0698E3D2`.
   - Reason: Normal distance outside wall corridor (392.5 mm $> 225.0$ mm).
7. **`OBJ-DOOR-GEOM-C742A61B`** (DOOR) at `(20525015.0, -384055.0)`:
   - Nearest Wall: `WALL-WALL-GEOM-D8761520`.
   - Reason: Longitudinal distance too far from wall endpoints (757.0 mm $> 600.0$ mm limit).
8. **`OBJ-DOOR-GEOM-9A125212`** (DOOR) at `(20534415.0, -384055.0)`:
   - Nearest Wall: `WALL-WALL-GEOM-C0432B66`.
   - Reason: Normal distance outside wall corridor (392.5 mm $> 225.0$ mm).
9. **`OBJ-WINDOW-GEOM-A7294099`** (WINDOW) at `(20521827.5, -386565.0)`:
   - Nearest Wall: `WALL-WALL-GEOM-42265DD6`.
   - Reason: Longitudinal distance too far from wall endpoints (1297.5 mm $> 600.0$ mm).
10. **`OBJ-WINDOW-GEOM-71EA4883`** (WINDOW) at `(20521827.5, -385619.5)`:
    - Nearest Wall: `WALL-WALL-GEOM-1516D15E`.
    - Reason: Longitudinal distance too far from wall endpoints (1332.0 mm $> 600.0$ mm).
11. **`OBJ-WINDOW-GEOM-8B2BF596`** (WINDOW) at `(20537602.5, -386566.5)`:
    - Nearest Wall: `WALL-WALL-GEOM-6B6440D3`.
    - Reason: Longitudinal distance too far from wall endpoints (1296.0 mm $> 600.0$ mm).
12. **`OBJ-WINDOW-GEOM-C0DA836B`** (WINDOW) at `(20537602.5, -385645.5)`:
    - Nearest Wall: `WALL-WALL-GEOM-2DD648BA`.
    - Reason: Longitudinal distance too far from wall endpoints (1358.0 mm $> 600.0$ mm).
13. **`OBJ-WINDOW-GEOM-276C810B`** (WINDOW) at `(20537602.5, -384894.0)`:
    - Nearest Wall: `WALL-WALL-GEOM-260A8B0E`.
    - Reason: Longitudinal distance too far from wall endpoints (1283.5 mm $> 600.0$ mm).

---

### Category D: Quarantined Review Hypotheses (`REJECTED_OPENING_REVIEW`: 2 Openings)
1. **`OBJ-DOOR-GEOM-0739E530`** (DOOR) at `(20535988.2, -393447.5)`:
   - Width: 389.4 mm.
   - Reason: Non-standard aperture width ($< 600$ mm); material cross-assembly bbox collision ($42,245.0 \text{ mm}^2$) with adjacent door `OBJ-DOOR-GEOM-229EF39F`; hinge inside neighbor aperture.
2. **`OBJ-DOOR-GEOM-B8BB1F66`** (DOOR) at `(20523216.8, -394277.5)`:
   - Width: 389.4 mm.
   - Reason: Non-standard aperture width ($< 600$ mm); material cross-assembly collision with `OBJ-DOOR-GEOM-EF062A62`; hinge inside neighbor aperture.

---

### Category E: Unhosted Region (`UNHOSTED_NETWORK_COVERAGE`: 1 Opening)
1. **`OBJ-DOOR-GEOM-68E6D92E`** (DOOR) at `(20534415.0, -388094.8)`:
   - Reason: Reconstructed conservative wall network has an unextended gap in this central sector; nearest wall is $>1,500$ mm away.

---

## 9. Verification & Invariant Audit

Following execution of Phase 1.5E2C1:
1. **Holdout 01 Integrity**: SHA-256 verified untouched:
   `C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486`
2. **Post-E2B2R Engine Snapshot**: All 36 production source files verified identical bit-for-bit.
3. **Regression Baseline Integrity**: `input/favour_ground_floor.dxf` verified untouched:
   `7F50533552A8D90A2A2C20265A395664ED44A7D34FB939B17FF8E03C713F2CBD`
4. **Complete Automated Test Suite**: **229 / 229 tests passing** in 17.50s.
5. **Zero Mutation of Approved Regression Artifacts**: Preserved strictly.

---

## 10. Deliverables Registry

The following authoritative deliverables document Phase 1.5E2C1:
- Diagnostic JSON: `reports/holdout_plan_02_opening_wall_associations.json`
- Associations SVG Overlay: `reports/holdout_plan_02_opening_wall_associations.svg`
- Gap Reconciliation SVG Overlay: `reports/holdout_plan_02_opening_gap_reconciliation.svg`
- Association Markdown Report: `reports/holdout_plan_02_opening_wall_associations_report.md`
- Phase Evaluation Report: `reports/phase_1_5e2c1_holdout_01_opening_wall_association_evaluation_report.md`
