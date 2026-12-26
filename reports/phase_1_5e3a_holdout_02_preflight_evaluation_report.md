# Phase 1.5E3A: Frozen-Engine Intake & Preflight Evaluation of Real Holdout 02

**Phase**: Phase 1.5E3A (Frozen-Engine Intake and Preflight Evaluation of Real Holdout 02)  
**Execution Timestamp**: 2026-10-25T17:50:00Z  
**Status**: Completed, Verified & Ready for Independent Review  
**Authorized Source**: `C:\Users\joema\Documents\favour plan 03.dxf`  
**Canonical Input**: `input/holdout_plan_03.dxf`  
**Source SHA-256**: `9956A3BAF1EEACCAA6AF1ABF440117F59836CC4A81323687BA4C557D5B0C11F2`  
**Execution Mode**: Strict Shadow Mode (Non-destructive, read-only intake & preflight evaluation)  
**Embargo Status**: 100% Preserved (All non-authorized Plan 03 paths strictly sealed and unreferenced)  

---

## 1. Executive Summary

Phase 1.5E3A performs frozen-engine intake and preflight evaluation of real Holdout 02 (`holdout_plan_03.dxf`), following the explicit user authorization of `C:\Users\joema\Documents\favour plan 03.dxf`. In strict accordance with evaluation invariants:
1. The production engine was frozen and fingerprinted across all 38 production files before any drawing evaluation.
2. The authorized DXF was copied into `input/holdout_plan_03.dxf` and verified byte-identical (`9956A3BAF1EEACCAA6AF1ABF440117F59836CC4A81323687BA4C557D5B0C11F2`).
3. Only intake and `generalization-preflight` were executed. No wall candidate discovery, opening clustering, reconstruction, host association, completion, semantic integration, or automatic correction was performed.
4. The drawing evaluated to **`SUPPORTED_WITH_LIMITATIONS`** with **`Safe-Stop: NO`** and **`Can Proceed to Synthesis: YES`**.
5. All 334 existing tests passed with zero regression drift against `favour_ground_floor.dxf` and `holdout_plan_02.dxf`.

---

## 2. Engine-Freeze Verification & Fingerprint Ledger

Before evaluating Holdout 02, the production engine state was snapshotted into [`reports/holdout_plan_03_engine_snapshot_pre_evaluation.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_engine_snapshot_pre_evaluation.json):

- **Total Production Source Files**: 38 files under `src/cad_automation/**/*.py`
- **Engine State Comparison with Post-R3R1 Baseline**:
  - **Identical Files**: 34 files (100% hash match)
  - **Modified Files**: 4 files (strictly corresponding to Phase 1.5E2C2R3R1 / R3R1A documentation-truthfulness closure):
    - `src/cad_automation/assembly/completion_audits.py` (+62 lines: dynamic readiness label formatting and fail-closed qualification invariant enforcement)
    - `src/cad_automation/assembly/virtual_junctions.py` (+0 lines, 50 bytes whitespace cleanup)
    - `src/cad_automation/assembly/wall_network_completion.py` (+9 lines: host-segmented opening gap bracketing propagation)
    - `src/cad_automation/cli.py` (+6 lines: authoritative readiness label printing)
- **Engine Freeze Invariants**:
  - Threshold modifications: **FORBIDDEN (None made)**
  - Production code changes for Holdout 02: **FORBIDDEN (None made)**
  - Automatic correction: **DISABLED**
  - Cross-drawing data leaks: **PREVENTED**

---

## 3. Holdout 02 Intake & Source Authentication

- **Authorized Source Path**: `C:\Users\joema\Documents\favour plan 03.dxf`
- **Canonical Input Path**: `input/holdout_plan_03.dxf`
- **File Size**: 924,242 bytes
- **DXF Version**: `AC1032` (AutoCAD 2018)
- **SHA-256 Fingerprint**: `9956A3BAF1EEACCAA6AF1ABF440117F59836CC4A81323687BA4C557D5B0C11F2`
- **Byte Identity**: Pre-intake, post-intake, and canonical copies are byte-identical.
- **Manifest Registration**: Registered to [`source_manifest.json`](file:///C:/Users/joema/CAD-Automation/source_manifest.json) and [`evaluation_manifest.json`](file:///C:/Users/joema/CAD-Automation/evaluation_manifest.json).

---

## 4. Preflight Generalization Evaluation Findings

### 4.1 Units, Scale & Coordinate Extents

| Attribute | Value | Assessment / Technical Evidence |
| :--- | :--- | :--- |
| **Detected Units** | `millimetres` | Conversion Scale: `1.0x` |
| **Unit Confidence** | **`HIGH`** | `$INSUNITS`: `4` (mm), `$MEASUREMENT`: `1` (metric), `$LUNITS`: `2` (decimal) |
| **Overall Model-Space Extents** | `[20,542,050.1, -396,021.3]` to `[20,549,717.0, -379,016.9]` | Width: `7,666.9 mm`, Height: `17,004.4 mm` |
| **Architectural Linework Extents** | `[20,542,779.5, -395,291.9]` to `[20,549,717.0, -379,016.9]` | Width: `6,937.5 mm`, Height: `16,275.0 mm` (396 linear primitives) |
| **Primary Region Centroid** | `[20,546,248.3, -387,154.4]` | Architectural plan center |
| **Primary Origin Offset** | `20,549,895.5 mm` (~20.55 km) | Large projected/survey coordinate offset |
| **Numerical Precision Safety** | **`SAFE`** | IEEE 754 64-bit float resolution is 3.725e-09 mm at 20.55m magnitude; safety margin factor is **`>2,684,355x`** over 0.01 mm engine tolerance |
| **Normalization Strategy** | `NOT_APPLIED_NUMERICALLY_SAFE` | Recommended translation `dx=20,546,248.3, dy=-387,154.4` available if needed |

### 4.2 Entity Accounting & Scoped Support

- **Total Document Entities**: `624`
- **Model Space Entities**: `443`
- **Paper Space Layout Entities**: `0` across 1 layout
- **Block Definitions**: `21` blocks (`181` sub-entities)
- **Linear CAD Primitives**: `396` (lines and polyline segments)
- **Model Space Entity Support**: **`100.0%`** (443/443 supported)
- **Eligible Architectural Primitives**: **`100.0%`** (411/411 supported)
- **Annotation & Control Elements**: **`100.0%`** (32/32 supported)
- **Block Definition Sub-entities**: `141/181` (77.9% supported; 40 `SOLID` entities are decorative/fill inside blocks and non-blocking)

### 4.3 Model Space Entity Type Distribution

| Entity Type | Count | % of Model Space | Role |
| :--- | :---: | :---: | :--- |
| **`LINE`** | 391 | 88.3% | Architectural walls, openings, and jambs |
| **`DIMENSION`** | 20 | 4.5% | Dimension annotations |
| **`ARC`** | 18 | 4.1% | Door swing symbols |
| **`TEXT`** | 12 | 2.7% | Room and door labels |
| **`LWPOLYLINE`** | 2 | 0.5% | Multi-segment wall/boundary linework |
| **Total** | **443** | **100.0%** | Exact model-space inventory balance |

### 4.4 Source Layer Breakdown (Model Space)

| Layer Name | Entity Count | Color Index | Frozen / Locked | Semantic Interpretation |
| :--- | :---: | :---: | :---: | :--- |
| **`0`** | 198 | 7 (White/Black) | NO / NO | Base architectural wall linework and dimensions |
| **`DOORS`** | 183 | 5 (Blue) | NO / NO | Door assemblies (leaves, swings, jambs) |
| **`WINDOWS`** | 48 | 174 (Cyan) | NO / NO | Window linework and sills |
| **`reinforcement`**| 11 | 1 (Red) | NO / NO | Structural annotation linework |
| **`A520`** | 2 | 6 (Magenta) | NO / NO | Specialized boundary / feature linework |
| **`text`** | 1 | 7 (White/Black) | NO / NO | Room text label |
| **`Defpoints`** | 0 | 7 | NO / NO | Empty dimension definition points |
| **Total** | **443** | — | — | Exact layer-entity reconciliation |

### 4.5 Geometric Orientations & Recurring Wall Offsets

- **Dominant Angles**: `90.0°` (136,224.8 mm linework), `0.0°` (86,585.0 mm linework), `27.0°` (1,330.5 mm), `153.0°` (1,330.5 mm)
- **Principal Orthogonal Axes**: `90.0°, 0.0°`
- **Plan Rotation**: `0.00°` (No unrotated grid skew)
- **Orthogonality Index**: **`0.988`** (High orthogonality, highly suitable for Manhattan-style inference)
- **Discovered Recurring Parallel-Offset Clusters**:
  1. **`112.5 mm`** (283 support pairs, span 100.5–124.5 mm) — Dominant candidate wall thickness (~113 mm)
  2. **`56.0 mm`** (196 support pairs, span 50.0–69.2 mm) — Secondary component / jamb offset (~56 mm)
  3. **`198.3 mm`** (7 support pairs, span 188.3–200.0 mm) — Structural / thick wall candidate (~200 mm)
  4. **`234.2 mm`** (6 support pairs, span 231.9–238.3 mm) — Cavity / double-brick candidate (~234 mm)
  5. **`574.0 mm`** (4 support pairs, span 569.5–575.8 mm) — Corridor / shaft candidate (~574 mm)

### 4.6 Probable Drawing Regions & Balanced 4-Bucket Reconciliation

- **Detected Regions**: `1` primary region (`REGION-01`: `PRIMARY_ARCHITECTURAL_PLAN`, 6,938 × 16,275 mm)
- **4-Bucket Spatial Entity Reconciliation**:
  1. *Assigned to Drawing Regions*: **411** entities (92.8% of MSP; active architectural walls and openings)
  2. *Annotation & Control Geometry*: **32** entities (7.2% of MSP; dimensions and text)
  3. *Excluded Non-Architectural Geometry*: **0** entities (0.0%; no title blocks or drawing borders)
  4. *Unresolved Outliers*: **0** entities (0.0%; zero orphan entities)
  - **Total Reconciled**: **443 / 443** (**`BALANCED, Discrepancy: 0`**)

### 4.7 Detected Risks & Mitigation

1. **`[MEDIUM] LARGE_COORDINATE_OFFSET`**:
   - *Risk*: Primary region centroid is at `[20,546,248.3, -387,154.4]` (~20.55 km from origin).
   - *Assessment*: IEEE-754 double precision maintains 3.725e-09 mm resolution at this magnitude, providing a safety factor of 2.68M over the 0.01 mm tolerance. Evaluated as numerically safe without translation.
2. **`[LOW] REMOTE_CONTROL_POINTS_PRESENT`**:
   - *Risk*: 20 dimension insertion base points located at `[15,018,208.0, 6,934,757.9]` (~9.17 km from plan).
   - *Assessment*: Extents engine successfully decoupled these control points from the architectural plan extents, preventing bounding-box inflation.

---

## 5. Preflight Consistency Audit & Cross-Artifact Validation

Automated consistency audit ([`reports/holdout_plan_03_preflight_consistency_audit.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_preflight_consistency_audit.json)) was executed to verify 100% agreement between the diagnostic JSON and Markdown reports:
- **Status**: **`ALL_CONSISTENCY_CHECKS_PASSED`**
- **Total Checks Evaluated**: 35
- **Discrepancies**: **0**

---

## 6. Regression Protection & Test Verification

After preflight evaluation of Holdout 02:
- **Full Test Suite Execution**: `pytest -q`
  - **334 passed** in 25.21s (0 failed, 0 warnings, 0 regressions)
- **Authoritative SHA-256 Hashes of Existing Baselines**:
  - `input/holdout_plan_02.dxf`: `C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486` (UNTOUCHED)
  - `input/favour_ground_floor.dxf`: `7F50533552A8D90A2A2C20265A395664ED44A7D34FB939B17FF8E03C713F2CBD` (UNTOUCHED)
- **Zero Artifact Drift**: No pre-existing completion, audit, or SVG artifacts were regenerated, overwritten, or modified.

---

## 7. Capability Classification & Synthesis Eligibility

| Metric / Check | Value | Status |
| :--- | :--- | :--- |
| **Capability Classification** | `SUPPORTED_WITH_LIMITATIONS` | Compatible with frozen production pipeline |
| **Safe-Stop Triggered** | **`NO`** | All preflight safety gates passed |
| **Safe-Stop Reason** | `null` | None |
| **Can Proceed to Synthesis** | **`YES`** | Eligible for downstream inference |
| **Linear Primitives Available** | 396 primitives | Sufficient geometric linework |
| **Orthogonality Index** | 0.988 | Highly compatible with Manhattan assumptions |
| **Units Confidence** | HIGH (`millimetres`) | Exact 1.0 scale to mm |

### Gate Verdict
Holdout 02 (`holdout_plan_03.dxf`) meets all entry criteria to proceed to frozen wall candidate discovery in Phase 1.5E3B, subject to independent Codex verification approval.

Stopping here for independent Codex verification.
