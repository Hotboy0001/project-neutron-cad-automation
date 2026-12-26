# Phase 1.5E2C2: Frozen Holdout-01 Wall-Network Completion Evaluation Report

## 1. Executive Summary & Execution Boundaries

Phase 1.5E2C2 executes the frozen-engine architectural evaluation of evidence-guided wall-network completion on Holdout 01 (`input/holdout_plan_02.dxf`).

The engine was frozen at `reports/holdout_plan_02_engine_snapshot_post_e2c2pr.json`. All 36 production source files in `src/cad_automation` were cryptographically verified before and after execution, confirming zero modifications during this phase.

### Strict Boundary Enforcement
- **Zero DXF Mutations**: Source DXF files remain 100% bit-for-bit identical to their intake baselines (`holdout_plan_02.dxf` and `favour_ground_floor.dxf`).
- **Strict Plan 03 Embargo**: Neither sealed Plan 03 file (`favour plan 03.dxf` / `favour plan 03 .dxf`) was accessed, listed, hashed, opened, parsed, or processed.
- **Strict Shadow Mode**: No completed wall assemblies were integrated into ordinary validation scoring; no automatic CAD corrections or alterations were performed.
- **Zero Production Code Changes**: The engine operated in strict read-only evaluation mode without altering thresholds, calibration rules, tests, or manifests.

---

## 2. Cryptographic Integrity Baseline

Before and after execution, SHA-256 fingerprints were verified against the authoritative engine snapshot and source manifests:

| File Role | Relative Path | Verified SHA-256 Fingerprint | Status |
| :--- | :--- | :--- | :--- |
| **Diagnostic Holdout 01** | `input/holdout_plan_02.dxf` | `C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486` | **VERIFIED UNTOUCHED** |
| **Regression Baseline** | `input/favour_ground_floor.dxf` | `7F50533552A8D90A2A2C20265A395664ED44A7D34FB939B17FF8E03C713F2CBD` | **VERIFIED UNTOUCHED** |
| **Pre-E2C2 Engine Snapshot** | `reports/holdout_plan_02_engine_snapshot_post_e2c2pr.json` | 36 / 36 Production Source Files Match Bit-for-Bit | **FROZEN UNTOUCHED** |
| **Post-E2C2 Engine Snapshot** | `reports/holdout_plan_02_engine_snapshot_post_e2c2.json` | 36 / 36 Production Source Files Match Bit-for-Bit | **FROZEN UNTOUCHED** |
| **Sealed Plan 03** | `favour plan 03.dxf` | Embargo Active | **SEALED (ZERO ACCESS)** |
| **Sealed Plan 03 (Alt)** | `favour plan 03 .dxf` | Embargo Active | **SEALED (ZERO ACCESS)** |

---

## 3. Dependency Verification Baseline

Before launching completion, all three prerequisite dependency artifacts were verified with fail-closed cryptographic bindings to the active source DXF:

### A. Seed Wall Network (`reports/holdout_plan_02_wall_network.json`)
- `source_filename`: `holdout_plan_02.dxf` (VERIFIED)
- `source_sha256`: `C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486` (VERIFIED)
- `artifact_sha256`: `B63869A6FCCAC6EC89C407EEBAE7700AFF3D60C48C1BF3B0648A302F72AE38C4` (VERIFIED)
- Wall assembly count: **61** (59 at 225.0 mm, 2 at 112.5 mm)
- Contributing wall primitives: **122** unique primitives
- Centerline length: **69,598.5 mm**
- Demoted stub candidate: `CAND-WALL-41F_420-22A97D` excluded and retained as `REVIEW_REQUIRED`.

### B. Opening Clusters (`reports/holdout_plan_02_opening_clusters.json`)
- `source_filename`: `holdout_plan_02.dxf` (VERIFIED)
- `source_sha256`: `C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486` (VERIFIED)
- `artifact_sha256`: `2F7331B6E11DEE977235887DBA484A56D2A75AC1E054FC977DDD6F15BF2FDA60` (VERIFIED)
- Openings count: **51** (17 doors, 34 windows)
- Input door primitives: **265**; Input window primitives: **170**; Total input: **435**
- Assigned opening primitives: **419**; Unassigned reveal primitives: **16**; Membership conflicts: **0**

### C. Opening-Wall Associations (`reports/holdout_plan_02_opening_wall_associations.json`)
- `source_filename`: `holdout_plan_02.dxf` (VERIFIED)
- `source_sha256`: `C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486` (VERIFIED)
- `artifact_sha256`: `2F8C59DBDAB37137A7B08DFF3500F8BD4F6464EBCA09D8276BDA6E1A7849344A` (VERIFIED)
- Baseline association distribution across 51 openings:
  - `CONFIRMED_HOST`: **0**
  - `PROVISIONAL_HOST`: **9**
  - `AMBIGUOUS_HOST`: **26**
  - `UNHOSTED_NETWORK_COVERAGE`: **1**
  - `REJECTED_OPENING_REVIEW`: **2**
  - `REJECTED_GEOMETRIC_MISMATCH`: **13**
  - Balanced total: **51**

---

## 4. Execution & Pipeline Summary

The evaluation command was executed strictly once:

```text
.venv\Scripts\python.exe -m cad_automation complete-wall-network input/holdout_plan_02.dxf --seed-network-json reports/holdout_plan_02_wall_network.json --openings-json reports/holdout_plan_02_opening_clusters.json --associations-json reports/holdout_plan_02_opening_wall_associations.json --expected-sha256 C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486
```

### High-Level Evaluation Results

| Network Metric | Seed Baseline | Newly Accepted Walls | Completed Network | Expansion / Factor |
| :--- | :---: | :---: | :---: | :---: |
| **Wall Assembly Count** | **61** | **4** (2 High, 2 Provisional) | **65** | **1.07x** |
| **Centerline Length** | **69,598.5 mm** | **26,200.0 mm** | **95,798.5 mm** | **1.38x** |
| **Unique Contributing Primitives** | **122** | **31** | **153** | **1.25x** |
| **Candidate Selection Ratio** | **28.61%** | — | **39.38%** | **1.38x** |
| **Geometric Span Coverage** | `NOT_AVAILABLE` | — | `NOT_AVAILABLE` | Explicitly null |
| **Primitive Participation Coverage** | **40.53%** | — | **50.83%** | **1.25x** (153/301) |
| **Connected Assembly Components** | **34** | — | **35** | Bounded (<= 65) |
| **Planar Graph Nodes / Edges** | **95 / 61** | — | **100 Nodes / 65 Edges** | Valid planar graph |
| **Corners / T-Junctions / Cross** | **17 / 2 / 0** | — | **20 / 2 / 2** | Topological nodes |
| **Preserved Opening Gaps** | **0** | — | **40 Valid (49 Records)** | 100% bracketed |

---

## 5. Detailed Architectural Audits

### Audit A: Seed Network Preservation
- **Preservation Invariant**: All 61 seed wall assemblies and their 122 contributing primitives are preserved verbatim in the completed network.
- **Centerline Length Invariant**: Seed centerline length of 69,598.5 mm is 100.0% preserved with zero geometric drift.
- **Seed Thickness Distribution**: 59 walls at 225.0 mm and 2 walls at 112.5 mm remain unchanged.
- **Demoted Candidate Invariant**: Short candidate `CAND-WALL-41F_420-22A97D` (length 225.0 mm, thickness 112.5 mm) remains strictly excluded from the completed network and retained under `REVIEW_REQUIRED`.

### Audit B: Newly Accepted Walls & Rejection Audit
Out of 57 generated wall proposals, 4 were accepted, 1 requires review, and 52 were rejected:
1. **ACCEPTED_HIGH (2 walls, 19,950.0 mm)**:
   - `WALL-WALL-GEOM-2BBE03A1` (`PROP-WALL-0008`): Length 16,000.0 mm, thickness 225.0 mm, score 0.85, aspect ratio 71.11, Layer `0`. Corroborated by seed continuation and junction evidence with `WALL-WALL-GEOM-17D52CF2`. Primitives (5): `1AD`, `1C7`, `AF`, `B0`, `B1`.
   - `WALL-WALL-GEOM-DBA4F97E` (`PROP-WALL-0024`): Length 3,950.0 mm, thickness 225.0 mm, score 0.75, aspect ratio 17.56, Layer `0`. Corroborated by seed continuation with `WALL-WALL-GEOM-EEB30ED2`. Primitives (8): `116`, `117`, `118`, `119`, `E9`, `EA`, `EB`, `EC`.
2. **ACCEPTED_PROVISIONAL (2 walls, 6,250.0 mm)**:
   - `WALL-WALL-GEOM-3DCEE0A2` (`PROP-WALL-0021`): Length 3,125.0 mm, thickness 225.0 mm, score 0.70, aspect ratio 13.89, Layer `0`. Primitives (9): `13E`, `1DF`, `1E0`, `1E2`, `1E4`, `2BC`, `DB`, `DC`, `DD`.
   - `WALL-WALL-GEOM-0BB9BB18` (`PROP-WALL-0043`): Length 3,125.0 mm, thickness 225.0 mm, score 0.70, aspect ratio 13.89, Layer `0`. Primitives (9): `128`, `12A`, `12B`, `13A`, `1F7`, `1F8`, `1FA`, `1FC`, `2AA`.
3. **REVIEW_REQUIRED (1 candidate, 3,575.0 mm)**:
   - `PROP-WALL-0022`: Length 3,575.0 mm, thickness 505.5 mm, score 0.62. Properly quarantined as unconfirmed thick-wall/cavity hypothesis lacking independent structural or junction corroboration.
4. **REJECTED Proposals (52 candidates)**:
   - `REJECTED_PRIMITIVE_CONFLICT`: 21 proposals rejected due to primitive exclusivity conflicts with already accepted assemblies.
   - `REJECTED_GEOMETRIC_MISMATCH`: 31 proposals rejected (26 non-elongated sub-3.0 aspect ratio proposals, perpendicular misalignments, or excessive separation).

### Audit C: Primitive Exclusivity & Quarantine Truthfulness
- **Seed vs New Primitive Overlap**: Exactly **0** (sets are strictly disjoint: 122 seed primitives + 31 new primitives = 153 total unique wall primitives).
- **Opening Primitive Protection**: Exactly **0** assigned opening primitives consumed across all 65 walls (0 / 419).
- **Unassigned Reveal Quarantine**: Exactly **0** unassigned reveal primitives absorbed (0 / 16). All 16 unassigned handles (`1B5, 1C2, 1CD, 1DA, 1E6, 1FE, 214, 22A, 23F, 256, 266, 277, 288, 299, 2AC, 2BE`) remain strictly quarantined and unconsumed.
- **Assembly Exclusivity**: Zero duplicate primitive assignments exist across any wall assemblies.

### Audit D: Opening-Gap Safety & Longitudinal Bracketing
- **Opening Coverage Accounting**: All 51 architectural openings are reconciled across 49 gap records:
  - 47 individual single-opening gap records.
  - 2 multi-candidate review zones covering 2 competing doors each (4 doors total).
  - Net: 47 + 4 = **51 openings**.
- **Gap Status Breakdown**:
  - `CONFIRMED_GAP`: **35** (perpendicular distance <= 150 mm, angle diff <= 5°, verified host bracketing).
  - `PROVISIONAL_GAP`: **5** (perpendicular distance <= 350 mm, angle diff <= 15°, verified host bracketing).
  - `REVIEW_GAP`: **6** (2 multi-candidate door review zones + 4 unbracketed network coverage openings: `GAP-EXP-009`, `GAP-EXP-010`, `GAP-EXP-011`, `GAP-EXP-012`).
  - `REJECTED_INVALID_GEOMETRY`: **3** (outside proximity threshold > 350 mm).
  - `AMBIGUOUS_GAP`: **0**.
  - Total: **49 gap records** (40 valid host gaps).
- **Quarantined Review Zones**:
  - `GAP-EXP-REVZONE-B1C91D36`: Contains competing doors `OBJ-DOOR-GEOM-0739E530` (389.4 mm) and `OBJ-DOOR-GEOM-229EF39F` (824.2 mm). Quarantined due to overlapping swings, hinge separation 186.7 mm < 400 mm, and material bbox overlap.
  - `GAP-EXP-REVZONE-5AA4B189`: Contains competing doors `OBJ-DOOR-GEOM-B8BB1F66` (389.4 mm) and `OBJ-DOOR-GEOM-EF062A62` (824.2 mm). Quarantined due to overlapping swings, hinge separation 186.3 mm < 400 mm, and material bbox overlap.
- **Longitudinal Bracketing Verification**: 100% of confirmed and provisional gaps possess non-empty host wall primitive provenance, longitudinal before-gap and after-gap wall geometry, and zero centerline discrepancy (observed max: 0.00 mm, mean: 0.000 mm vs tolerance 25.0 mm).

### Audit E: Aperture Non-Interference Collision Audit
A 4-way geometric collision audit was performed between the 4 newly accepted walls and all 51 opening apertures:
- **Centerline Crossings**: **0** (no wall centerline crosses any opening aperture).
- **Collinear Overlaps**: **0** (no wall face or centerline overlaps an aperture longitudinally).
- **Jamb Penetrations**: **0** (no wall encroaches on frame return jambs).
- **No Contact / Safe Clearance**: All 4 newly accepted walls maintain safe architectural clearance:
  - `WALL-WALL-GEOM-2BBE03A1`: Min distance to opening aperture = 172.5 mm (wall face clearance = 60.0 mm).
  - `WALL-WALL-GEOM-DBA4F97E`: Min distance to opening aperture = 3,225.9 mm.
  - `WALL-WALL-GEOM-3DCEE0A2`: Min distance to opening aperture = 176.0 mm (wall face clearance = 63.5 mm).
  - `WALL-WALL-GEOM-0BB9BB18`: Min distance to opening aperture = 176.0 mm (wall face clearance = 63.5 mm).

### Audit F: Opening-Association Shadow Impact & Transitions
Running the shadow association evaluator against the completed network demonstrates clear structural convergence without regression:

| Association Category | Baseline Count | Completed Count | Net Delta | Architectural Assessment |
| :--- | :---: | :---: | :---: | :--- |
| `CONFIRMED_HOST` | 0 | 0 | 0 | Unchanged |
| `PROVISIONAL_HOST` | 9 | 11 | **+2** | Two doors newly hosted by completed walls |
| `AMBIGUOUS_HOST` | 26 | 26 | 0 | Stable bridging associations |
| `UNHOSTED_NETWORK_COVERAGE` | 1 | 0 | **-1** | **Completely eliminated (0 remaining)** |
| `REJECTED_OPENING_REVIEW` | 2 | 2 | 0 | Both review zones strictly quarantined |
| `REJECTED_GEOMETRIC_MISMATCH` | 13 | 12 | **-1** | Net: +1 from unhosted, -2 to provisional host |
| **Total Openings Evaluated** | **51** | **51** | **0** | **Balanced Accounting (100%)** |

#### Exact Opening Transitions
1. `OBJ-DOOR-GEOM-68E6D92E` (DOOR):
   `UNHOSTED_NETWORK_COVERAGE` -> `REJECTED_GEOMETRIC_MISMATCH` (host: None). The newly accepted wall `WALL-WALL-GEOM-3DCEE0A2` brought this door within proximity radius; geometric corridor alignment evaluation properly rejected it.
2. `OBJ-DOOR-GEOM-8FC583F2` (DOOR):
   `REJECTED_GEOMETRIC_MISMATCH` -> `PROVISIONAL_HOST` (host: `WALL-WALL-GEOM-0BB9BB18`). Newly accepted 3,125.0 mm wall established valid host relationship.
3. `OBJ-DOOR-GEOM-9A125212` (DOOR):
   `REJECTED_GEOMETRIC_MISMATCH` -> `PROVISIONAL_HOST` (host: `WALL-WALL-GEOM-3DCEE0A2`). Newly accepted 3,125.0 mm wall established valid host relationship.

### Audit G: Coverage Truthfulness & Metric Integrity
As verified in Phase 1.5E2C2PR, all coverage metrics adhere to strict semantic truthfulness:
- `candidate_hypothesis_length_selection_ratio`: **39.38%** (95,798.5 mm accepted / 243,279.5 mm cumulative proposals).
- `seed_candidate_hypothesis_length_selection_ratio`: **28.61%** (69,598.5 mm seed / 243,279.5 mm cumulative proposals).
- `primitive_participation_coverage_pct`: **50.83%** (153 unique wall primitives / 301 eligible linear entities).
- `seed_primitive_participation_coverage_pct`: **40.53%** (122 seed primitives / 301 eligible linear entities).
- `geometric_span_coverage_status`: `NOT_AVAILABLE`.
- `geometric_span_coverage_pct`: `null`.
- `seed_geometric_span_coverage_pct`: `null`.
- `geometric_coverage_denominator_description`: Explicitly documents that true deduplicated physical wall span coverage is not available because deduplicated spatial-union linework was not computed.

### Audit H: Topological Consistency & Visual Review Findings
- **Planar Graph Structure**: 100 topological nodes and 65 edges.
- **Node Classification**: 20 corners, 2 T-junctions, 2 cross-junctions, and 76 unresolved endpoints.
- **Assembly Connectivity**: 35 connected components (bounded <= 65 total assemblies).
- **Visual Overlay Inspection**:
  - `holdout_plan_02_wall_network_completion.svg` (38.9 KB, 387 lines): Completed network aligns with architectural plan walls; boundaries cleanly defined.
  - `holdout_plan_02_wall_network_completion_added.svg` (7.8 KB, 86 lines): Displays exactly the 4 accepted 225.0 mm wall assemblies in green.
  - `holdout_plan_02_wall_network_completion_gaps.svg` (28.8 KB, 282 lines): Shows 40 valid bracketed gaps in blue/cyan and 2 quarantined multi-candidate review zones in magenta.
  - `holdout_plan_02_wall_network_completion_opening_impact.svg` (13.0 KB, 138 lines): Highlights the 2 newly hosted doors and the transition of the sole unhosted door.
  - `holdout_plan_02_wall_network_completion_rejected.svg` (12.5 KB, 127 lines): Shows the 52 rejected proposals in dashed grey, confirming non-wall linework (sanitary fixtures, furniture) was excluded.

---

## 6. Regression Verification

Following Holdout-01 evaluation, the regression baseline was verified:
- **Regression Drawing**: `input/favour_ground_floor.dxf`
  - SHA-256: `7F50533552A8D90A2A2C20265A395664ED44A7D34FB939B17FF8E03C713F2CBD` (UNTOUCHED).
- **Regression Completion Artifact**: `reports/favour_ground_floor_wall_network_completion.json`
  - Total Completed Walls: **54** (UNTOUCHED)
  - Total Centerline Length: **131,551.5 mm** (UNTOUCHED)
  - Total Unique Primitives: **243** (UNTOUCHED)
  - Preserved Opening Gaps: **45** (UNTOUCHED)
  - Full Test Suite: **259 / 259 tests passing** in 23.84s.

---

## 7. Artifact Deliverables Summary

| Artifact File | Description | SHA-256 Fingerprint |
| :--- | :--- | :--- |
| `reports/holdout_plan_02_wall_network_completion.json` | Generated completed network artifact | `AE542102148B44865EFF28E5CAB48265527809F4A40BF6C056BE6F343D560C59` |
| `reports/holdout_plan_02_wall_network_completion_consistency_audit.json` | Comprehensive consistency audit | Generated & Validated |
| `reports/holdout_plan_02_engine_snapshot_post_e2c2.json` | Post-evaluation production source snapshot | 36 / 36 Files Bit-for-Bit Verified |
| `reports/phase_1_5e2c2_holdout_01_wall_network_completion_evaluation_report.md` | Formal evaluation markdown report | Authoritative Record |

---

## 8. Conclusion & Status

Phase 1.5E2C2 is **COMPLETE and FULLY PASSED**.

The frozen completion engine successfully expanded the Holdout-01 wall network from 61 to 65 assemblies (69,598.5 mm to 95,798.5 mm), added 31 unique Layer `0` wall primitives with zero duplicate assignments or opening primitive absorption, eliminated the last unhosted opening (`UNHOSTED_NETWORK_COVERAGE: 1 -> 0`), and preserved 100% of seed network invariants and quarantined review zones.

Per strict operating instructions, execution terminates here in review mode. No automatic correction, semantic integration, repair, or Holdout-02 / Plan-03 execution will occur.
