# Phase 1.5E2B1: Frozen Holdout-01 Wall and Opening Discovery Evaluation Report

**Evaluation Status**: Complete — Diagnostic Shadow Mode  
**Target Drawing**: [`holdout_plan_02.dxf`](file:///C:/Users/joema/CAD-Automation/input/holdout_plan_02.dxf)  
**Verified Source SHA-256**: `C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486`  
**Engine Snapshot Baseline**: [`holdout_plan_02_engine_snapshot_pre_synthesis.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_engine_snapshot_pre_synthesis.json)  
**Preflight Synthesis Gate**: `can_proceed_to_synthesis: true` (Classification: `SUPPORTED_WITH_LIMITATIONS`)  
**Coordinate Strategy**: `normalization_strategy: NOT_APPLIED_NUMERICALLY_SAFE` (Applied: `false`)  
**Plan 03 Holdout Embargo**: **STRICTLY ENFORCED & SEALED** (`favour plan 03.dxf`, `favour plan 03 .dxf`)  

---

## Executive Summary

Phase 1.5E2B1 executes an independent, read-only diagnostic evaluation of the **frozen production engine** against Holdout 01 ([`holdout_plan_02.dxf`](file:///C:/Users/joema/CAD-Automation/input/holdout_plan_02.dxf)). This phase is strictly evaluative and diagnostic; **zero production code, algorithms, tolerances, or heuristics were tuned or modified**.

All discovery operations executed directly in native world coordinates ($\approx 2.05 \times 10^7\text{ mm}$ offset) without translation, empirically confirming the double-precision numerical stability established in Phase 1.5E2AR1. Visual viewports across all 9 generated SVG overlays successfully cropped to the core architectural envelope ($\approx 19.0 \times 16.8\text{ m}$, aspect ratio $\approx 1.12:1$), completely isolating the remote dimension block insert points ($9.16\text{ km}$ away) and preventing viewport distortion.

Post-execution integrity verified that Holdout 01 and the regression drawing remained 100% bit-for-bit identical, all 36 production source files exactly matched the frozen pre-synthesis snapshot, and all 220 unit and regression tests in the test suite passed cleanly.

---

## 1. Frozen Engine State & Integrity Verification (Section A)

Prior to running discovery, the engine environment was audited against authoritative baselines:

| Verification Scope | Expected Value / Baseline | Observed Value | Status |
| :--- | :--- | :--- | :---: |
| **Production Source Hashes** | [`holdout_plan_02_engine_snapshot_pre_synthesis.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_engine_snapshot_pre_synthesis.json) | 36 / 36 source files matched bit-for-bit | **MATCH CONFIRMED** |
| **Holdout 01 SHA-256** | `C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486` | `C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486` | **MATCH CONFIRMED** |
| **Preflight Gate Status** | `can_proceed_to_synthesis = true` | Serialized Boolean `true` | **GATE OPEN** |
| **Safe-Stop Status** | `safe_stop_triggered = false` | `false` | **VERIFIED** |
| **Capability Classification** | `SUPPORTED_WITH_LIMITATIONS` | `SUPPORTED_WITH_LIMITATIONS` | **VERIFIED** |
| **Coordinate Normalization** | `NOT_APPLIED_NUMERICALLY_SAFE` | `NOT_APPLIED_NUMERICALLY_SAFE` (Applied: `false`) | **VERIFIED** |
| **Artifact Stamping** | Stamped with Holdout 01 identity | SHA-256 and filename propagated to all JSON outputs | **VERIFIED** |

All processing proceeded directly in world coordinates without modifying the DXF or applying coordinate translation.

---

## 2. Ordinary Validation Baseline (Section B)

Ordinary validation was executed in diagnostic mode to capture the uncorrected rule-based baseline:

- **Diagnostic Artifacts**: [`holdout_plan_02_validation.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_validation.json) | [`holdout_plan_02_validation.html`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_validation.html)
- **Validation Score**: `0.0 / 100` (`FAIL`)
- **Total Entities Counted**: `774` | **Accounting Status**: `BALANCED` (Counted: 774, Reported: 774, Discrepancy: 0)

### Uncorrected Semantic Entity Breakdown:
- **Walls**: `0`
- **Doors**: `265`
- **Windows**: `170`
- **Unknown Entities**: `303` (LINE entities on layer `0`) + `36` (non-line annotation/control entities)

### Issue Findings (1,055 total):
- **Errors**: `84` (Zero validated walls error `VAL-ERR-001`, plus 83 exact collinear duplicates `DUP-001`)
- **Warnings**: `970` (Collinear overlaps, unassociated door frame lines, unknown semantic layer warnings)
- **Info**: `1`

> [!NOTE]
> **Observation on Layer-Driven Semantic Inflation**:
> Uncorrected ordinary validation relies strictly on source layer names. It naively classified all 265 primitives on layer `DOORS` as doors and all 170 primitives on layer `WINDOWS` as windows, while recognizing **0 walls** because the wall-linework resides on layer `0`. This establishes the baseline proof that geometric clustering and architectural reconstruction are necessary to discern real assemblies from raw linework.

---

## 3. Frozen Wall-Candidate Discovery Evaluation (Section C)

Wall-candidate discovery was run independently using the frozen [`WallCandidateDiscovery`](file:///C:/Users/joema/CAD-Automation/src/cad_automation/assembly/wall_candidate.py) engine.

- **Diagnostic Artifacts**:
  - Authoritative JSON: [`holdout_plan_02_wall_candidates.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_wall_candidates.json)
  - Visual Overview SVG: [`holdout_plan_02_wall_candidates.svg`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_wall_candidates.svg)
  - HIGH Confidence SVG: [`holdout_plan_02_wall_candidates_high.svg`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_wall_candidates_high.svg)
  - HIGH + MEDIUM SVG: [`holdout_plan_02_wall_candidates_high_medium.svg`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_wall_candidates_high_medium.svg)
  - Rejected Candidates SVG: [`holdout_plan_02_wall_candidates_rejected.svg`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_wall_candidates_rejected.svg)
  - Labeled Detail SVG: [`holdout_plan_02_wall_candidates_labeled.svg`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_wall_candidates_labeled.svg)

### Linear Primitive Accounting:
- **Total Document Model-Space Entities**: `774`
- **Eligible Linear Primitives**: `714`
- **Excluded Primitives**: `60`
  - `ARC`: 22 (Door swings on layer `DOORS`)
  - `TEXT`: 22 (Annotations on layer `reinforcement`)
  - `DIMENSION`: 14 (Dimensions on layer `0`)
  - Zero-length / Degenerate lines: `2` (handles `186`, `187`)

### Discovered Thickness Modes & Offset Clusters:
| Nominal Offset | Support Frequency | Assigned Candidates | Architectural Interpretation |
| :---: | :---: | :---: | :--- |
| **`225.0 mm`** | 138 pairs | 165 | **Primary wall-face separation (~9 in / 225 mm masonry)** |
| **`115.5 mm`** | 118 pairs | 131 | **Partition wall separation (~4.5 in / 115 mm half-brick)** |
| **`50.0 mm`** | 116 pairs | 152 | Door/window frame and casing detailing (non-wall) |
| **`70.0 mm`** | 63 pairs | 81 | Partition/panel offset (unconfirmed) |
| **`300.0 mm`** | 38 pairs | 63 | Structural return / column offset |
| **`483.1 mm`** | 21 pairs | 29 | Peripheral architectural return |

### Candidate Confidence Distribution (878 Total Candidates):
- **HIGH (Unambiguous)**: **`29`** (Span ratio: `2.37` to `24.67`, Lengths: `533.5 mm` to `4,375.0 mm`, `58` unique primitives participating)
- **HIGH_AMBIGUOUS**: **`12`** (Supported geometry with competing parallel partners)
- **MEDIUM**: **`65`** (Moderate aspect ratio or partial opening proximity)
- **LOW / Rejected**: **`772`** (Short transverse segments, door frames, or thin non-wall clusters)

### Candidate Distribution by Layer Combination:
- Layer `0 + DOORS`: `306` (Cross-layer pairs between wall lines and door frame lines)
- Layer `0` (internal): `201` (Core wall-to-wall parallel pairs)
- Layer `DOORS` (internal): `191` (Parallel lines within door assemblies)
- Layer `WINDOWS` (internal): `153` (Parallel mullions / sills within window assemblies)
- Layer `DOORS + WINDOWS`: `14`
- Layer `0 + WINDOWS`: `13`

> [!IMPORTANT]
> **Evaluation Honesty — Epistemic Distinction**:
> None of the 878 candidates are classified as confirmed walls. They represent **pure geometric hypotheses** generated by parallel-pairing heuristics. Final wall confirmation remains strictly deferred until subsequent topological network reconstruction.

---

## 4. Frozen Opening-Cluster Discovery Evaluation (Section D)

Opening clustering was executed independently using the frozen [`OpeningClusterer`](file:///C:/Users/joema/CAD-Automation/src/cad_automation/assembly/opening_clustering.py) without relying on reconstructed wall networks.

- **Diagnostic Artifacts**:
  - Authoritative JSON: [`holdout_plan_02_opening_clusters.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_opening_clusters.json)
  - Combined Openings SVG: [`holdout_plan_02_opening_clusters.svg`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_opening_clusters.svg)
  - Doors Only SVG: [`holdout_plan_02_doors.svg`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_doors.svg)
  - Windows Only SVG: [`holdout_plan_02_windows.svg`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_windows.svg)
  - Door Collision Audit SVG: [`holdout_plan_02_door_collision_audit.svg`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_door_collision_audit.svg)

### Opening Primitive Accounting:
| Source Layer | Input Primitives | Assigned to Assemblies | Unassigned Primitives | Unassigned Category |
| :--- | :---: | :---: | :---: | :--- |
| **`DOORS`** | 265 (243 lines, 22 arcs) | 249 | 16 | `WALL_REVEAL_TICK` (100%) |
| **`WINDOWS`** | 170 (170 lines) | 170 | 0 | None (100% assigned) |
| **Total** | **435** | **419** | **16** | Fully reconciled |

### Door Assembly Findings (17 Assemblies):
- **Leaf Breakdown**: `16` Single-leaf doors | `1` Multi-leaf door assembly
- **Confidence Distribution**:
  - `HIGH (>= 0.90)`: **8** assemblies
  - `MEDIUM (0.70 - 0.89)`: **7** assemblies
  - `REVIEW (< 0.70)`: **2** assemblies
- **Inferred Widths**: `14` standard doors ($600\text{--}899\text{ mm}$), `2` narrow entries ($<600\text{ mm}$), `1` double-wide entrance ($\ge 1800\text{ mm}$)
- **Inferred Frame Depth**: All 17 assemblies exhibit frame depths in the $200\text{--}299\text{ mm}$ range (consistent with $225\text{ mm}$ walls)
- **Geometric Invariant Failures**: `0`
- **Door Collision Audit**:
  - `NO_CONFLICT`: 127 pairings
  - `VALID_ADJACENT_DOORS`: 7 pairings (distinct hinges, valid clearances)
  - `REVIEW_REQUIRED`: 2 pairings (close proximity swing arcs requiring visual verification)

### Window Assembly Findings (34 Assemblies):
- **Detected Assemblies**: **`34`** window units
- **Confidence Distribution**: `100.0% HIGH (>= 0.90)` (34 / 34 assemblies)
- **Cluster Consistency**: Every assembly consists of exactly `5` primitives (2 frame returns + 3 glazed panes)
- **Narrow Window Audit**: All 34 classified as `CONFIRMED_INDEPENDENT_WITH_FRAME_RETURNS`
- **Frame Depth**: `100.0%` in the $200\text{--}299\text{ mm}$ band (conforming to $225\text{ mm}$ exterior walls)
- **Provisional Wall Links**: `26` assemblies spatially register against collinear exterior wall-face candidates
- **Membership Conflicts**: `0` | **Geometric Invariant Failures**: `0`

---

## 5. Viewport Geometry & Coordinate Integrity (Section E)

All discovery artifacts operated directly on native coordinates:

```text
Centroid: [20,529,715.1 mm, -387,687.4 mm]
Primary Architectural Bounds: [20,521,715.1, -394,687.4] to [20,537,715.1, -380,687.4]
Inferred Building Viewport Bounds: [20,520,215.0, -395,962.5] to [20,539,215.0, -379,187.5]
Viewport Width: 19,000.0 mm | Viewport Height: 16,775.0 mm
Aspect Ratio: 1.1326 : 1
```

- **Remote Outlier Immunity**: The 14 dimension base points located at `(15018208.0, 6934757.9)` ($9.16\text{ km}$ away) were completely excluded by the spatial core detector.
- **SVG ViewBox**: SVG overlays use calibrated viewports (`viewBox="0 0 1600.0 1438.5"` and `viewBox="0 0 1600 1412"`), perfectly framing the $16\text{ m} \times 14\text{ m}$ architectural floor plan without distortion.

---

## 6. Post-Execution Integrity & Regression Baseline (Section G)

Following discovery generation, full integrity verification was conducted:

| Audit Check | Target / Expected | Observed Result | Status |
| :--- | :--- | :--- | :---: |
| **Holdout 01 Hash** | `C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486` | Identical bit-for-bit | **UNTOUCHED** |
| **Production Source Hashes** | Pre-synthesis snapshot | 36 / 36 files match bit-for-bit | **FROZEN** |
| **Regression Drawing Hash** | `7F50533552A8D90A2A2C20265A395664ED44A7D34FB939B17FF8E03C713F2CBD` | Identical bit-for-bit | **UNTOUCHED** |
| **Regression Validation** | 58 errors, 1,618 warnings | 58 errors, 1,618 warnings | **UNCHANGED** |
| **Regression Wall Completion** | 54 walls, 243 primitives, 46 openings | 54 walls, 243 primitives, 46 openings | **UNCHANGED** |
| **Plan 03 Holdout Embargo** | Both Plan 03 drawings unread | Zero reads, unlisted, unopened | **ENFORCED** |
| **Complete Pytest Suite** | 220 tests collected | 220 passed in 21.05s | **PASS** |
| **Artifact Stamping** | Stamped with Holdout 01 fingerprint | All 3 JSON artifacts verified | **PASS** |

---

## 7. Authoritative Deliverables Generated (Section H)

All 14 required Phase 1.5E2B1 deliverables are generated and verified on disk:

### Ordinary Validation Baseline:
1. [`reports/holdout_plan_02_validation.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_validation.json)
2. [`reports/holdout_plan_02_validation.html`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_validation.html)

### Wall Candidate Discovery:
3. [`reports/holdout_plan_02_wall_candidates.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_wall_candidates.json)
4. [`reports/holdout_plan_02_wall_candidates.svg`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_wall_candidates.svg)
5. [`reports/holdout_plan_02_wall_candidates_high.svg`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_wall_candidates_high.svg)
6. [`reports/holdout_plan_02_wall_candidates_high_medium.svg`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_wall_candidates_high_medium.svg)
7. [`reports/holdout_plan_02_wall_candidates_rejected.svg`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_wall_candidates_rejected.svg)
8. [`reports/holdout_plan_02_wall_candidates_labeled.svg`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_wall_candidates_labeled.svg)

### Opening Cluster Discovery:
9. [`reports/holdout_plan_02_opening_clusters.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_opening_clusters.json)
10. [`reports/holdout_plan_02_opening_clusters.svg`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_opening_clusters.svg)
11. [`reports/holdout_plan_02_doors.svg`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_doors.svg)
12. [`reports/holdout_plan_02_windows.svg`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_windows.svg)
13. [`reports/holdout_plan_02_door_collision_audit.svg`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_door_collision_audit.svg)

### Comprehensive Evaluation Records:
14. [`reports/holdout_plan_02_discovery_evaluation.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_discovery_evaluation.json)
15. [`reports/phase_1_5e2b1_holdout_01_discovery_evaluation_report.md`](file:///C:/Users/joema/CAD-Automation/reports/phase_1_5e2b1_holdout_01_discovery_evaluation_report.md)

---

## 8. Gate Closure & Next Step Authorization

Execution has **stopped immediately after Phase 1.5E2B1**.

In accordance with strict evaluation boundaries:
- No wall-network reconstruction was initiated.
- No opening-to-wall host associations were performed.
- No wall-network completion was run.
- No automatic corrections were applied.
- Production code was not modified.
- Neither Plan 03 drawing was accessed.

The system is paused and awaiting external review of the discovery results before proceeding to topological reconstruction.
