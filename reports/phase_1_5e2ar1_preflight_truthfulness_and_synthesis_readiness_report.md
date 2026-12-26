# Phase 1.5E2AR1: Preflight Truthfulness and Synthesis-Readiness Closure Report

**Execution Mode**: Shadow Mode (Diagnostic only, zero CAD mutation, zero automated synthesis)  
**Target Drawing**: [`holdout_plan_02.dxf`](file:///C:/Users/joema/CAD-Automation/input/holdout_plan_02.dxf)  
**Verified SHA-256**: `C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486`  
**Regression Drawing**: [`favour_ground_floor.dxf`](file:///C:/Users/joema/CAD-Automation/input/favour_ground_floor.dxf)  
**Regression SHA-256**: `7F50533552A8D90A2A2C20265A395664ED44A7D34FB939B17FF8E03C713F2CBD`  
**Plan 03 Holdouts Embargo Status**: **SEALED & UNTOUCHED** (`favour plan 03.dxf`, `favour plan 03 .dxf`)  

---

## Executive Summary

Phase 1.5E2AR1 establishes rigorous truthfulness and cross-artifact consistency for the preflight inspection of `holdout_plan_02.dxf`. It resolves all narrative discrepancies, formalizes coordinate extent terminology across 5 distinct geometric scopes, eliminates unsupported geographic claims, establishes mathematical and empirical proofs for the numerical safety of world-coordinate synthesis without normalization (Outcome 2), serializes the synthesis gate dynamically, and retains complete entity handle inventories.

Every metric in the generated Markdown report is now derived directly and dynamically from authoritative JSON data, verified by an automated 17-assertion consistency audit engine (`audit_preflight_consistency`).

All 220 unit and regression tests pass cleanly. The regression baseline (`input/favour_ground_floor.dxf`) remains 100% stable with identical SHA-256, balanced entity accounting (3,280 entities), and exact validation findings (58 errors, 1,618 warnings).

---

## 1. Preservation of Prior Evaluation Records

In compliance with the immutable holdout evaluation protocol, prior assessment artifacts have been permanently archived before applying fixes:

| Artifact Role | Preserved Path | Source / Baseline |
| :--- | :--- | :--- |
| **E2A Frozen Preflight JSON** | [`holdout_plan_02_preflight_e2a_frozen.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_preflight_e2a_frozen.json) | Original frozen-engine preflight |
| **E2A Frozen Preflight Report** | [`holdout_plan_02_preflight_e2a_frozen_report.md`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_preflight_e2a_frozen_report.md) | Original frozen-engine report |
| **E2A Frozen Engine Snapshot** | [`holdout_plan_02_engine_snapshot_e2a_frozen.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_engine_snapshot_e2a_frozen.json) | Original code snapshot hash |
| **E2AR Preserved Preflight JSON** | [`holdout_plan_02_preflight_e2ar_preserved.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_preflight_e2ar_preserved.json) | Initial extents reconciliation |
| **E2AR Preserved Preflight Report**| [`holdout_plan_02_preflight_e2ar_preserved_report.md`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_preflight_e2ar_preserved_report.md) | Initial extents report |
| **E2AR Preserved Reconciliation**| [`holdout_plan_02_region_entity_reconciliation_e2ar_preserved.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_region_entity_reconciliation_e2ar_preserved.json) | Initial 4-bucket breakdown |
| **E2AR Preserved Extents Audit** | [`holdout_plan_02_extents_audit_e2ar_preserved.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_extents_audit_e2ar_preserved.json) | Initial extents audit |

None of the frozen or preserved records have been modified.

---

## 2. Serialized Synthesis Gate

The preflight data contract in [`GeneralizationPreflightResult`](file:///C:/Users/joema/CAD-Automation/src/cad_automation/generalization/models.py) explicitly serializes the gate decision in `to_dict()`:

```json
"can_proceed_to_synthesis": true
```

### Derivation Rules:
1. `can_proceed_to_synthesis = (capability_classification in ("FULLY_SUPPORTED", "SUPPORTED_WITH_LIMITATIONS")) and not safe_stop_triggered`
2. If `safe_stop_triggered == True` (e.g., zero units detected or critical corruption), `can_proceed_to_synthesis` is strictly `False`.
3. If classification is `REQUIRES_SPECIALIZED_HANDLING` or `UNSUPPORTED`, `can_proceed_to_synthesis` is strictly `False`.

This behavior is tested and verified across all four capability states in `tests/test_preflight_truthfulness_and_readiness.py`.

---

## 3. Truthful Layer Accounting & Dynamic Report Generation

The reporting engine in [`preflight.py`](file:///C:/Users/joema/CAD-Automation/src/cad_automation/generalization/preflight.py) generates all layer tables and reconciliation summaries strictly and dynamically from `result.layer_inventory` and `result.region_entity_reconciliation["breakdown_by_layer"]`.

### Authoritative Model-Space Layer Breakdown:
| Layer Name | Total Model-Space | Region 01 Assigned | Annotation / Control | Non-Arch / Outliers |
| :--- | :---: | :---: | :---: | :---: |
| **`0`** | 317 | 303 | 14 | 0 |
| **`DOORS`** | 265 | 265 | 0 | 0 |
| **`WINDOWS`** | 170 | 170 | 0 | 0 |
| **`reinforcement`** | 22 | 0 | 22 | 0 |
| **`Defpoints`** | 0 | 0 | 0 | 0 |
| **Total** | **774** | **738** | **36** | **0** |

All hardcoded, invented, or translated layer references (e.g., `WALL`, `FITTINGS`, `TEXT`) have been eliminated from the production generator.

---

## 4. Five-Tier Geometric Extents Disambiguation

To eliminate ambiguities regarding bounding coordinates and extents spans, five distinct, rigorously defined extent metrics are computed, serialized, and reported:

| Metric Name | X Min, Y Min (mm) | X Max, Y Max (mm) | Dimensions (W × H mm) | Scoped Primitives |
| :--- | :---: | :---: | :---: | :--- |
| **Architectural Linework Extents** | `[20,521,715.1, -394,687.4]` | `[20,537,715.1, -380,687.4]` | **16,000.0 × 14,000.0** | LINE and polyline segments only |
| **Opening Geometry Extents** | `[20,521,715.1, -394,950.5]` | `[20,537,715.1, -380,687.4]` | **16,000.0 × 14,263.1** | Door and window lines and arcs |
| **Eligible Architectural Geometry Extents** | `[20,521,715.1, -394,950.5]` | `[20,537,715.1, -380,687.4]` | **16,000.0 × 14,263.1** | All wall and opening candidate geometry |
| **Overall Graphical Extents** | `[20,521,715.1, -394,950.5]` | `[20,537,715.1, -379,124.4]` | **16,000.0 × 15,826.0** | All model-space visual geometry |
| **Annotation Extents** | `[20,521,715.1, -394,462.4]` | `[20,537,715.1, -379,124.4]` | **16,000.0 × 15,337.9** | Text, dimensions, leaders, control points |

### Extreme Coordinate Provenance:
- **Minimum X (`20,521,715.1 mm`)**: LINE entities on layer `0` (`96`, `97`, `98`, `99`, `9A`).
- **Maximum X (`20,537,715.1 mm`)**: LINE entities on layer `0` (`79`, `7A`, `7B`, `7C`, `7D`).
- **Minimum Y (`-394,950.5 mm`)**: Door swing ARC on layer `DOORS` (`1D7`).
- **Maximum Y (`-379,124.4 mm`)**: Exterior dimension boundary on layer `0` (`412`).

### Dimension Block Insertion Point Outliers:
Detected 14 `DIMENSION` entities on layer `0` where AutoCAD/ezdxf generated an anonymous block insertion base point at `[15,018,208.0, 6,934,757.9]`, located **9,164,874.0 mm** away from the architectural plan centroid. The extents engine classifies these as `DIMENSION_BLOCK_INSERTION_BASE_POINT` control points and excludes them from graphical linework extents, preventing artificial multi-million-millimeter bounding box inflation while fully accounting for every entity.

---

## 5. Elimination of Speculative Geographic Claims

Inspection of `holdout_plan_02.dxf` revealed no `GEODATA` dictionary objects, no spatial reference system tags, and no projection metadata.

In accordance with strict truthfulness standards:
- All speculative claims such as "Nigerian UTM" or "EPSG:26392" have been completely removed from production logic and reports.
- The coordinate reference system is truthfully documented as:
  > `"Large projected or survey-coordinate offset; coordinate reference system unknown."`

---

## 6. Mathematical & Empirical Proof of Coordinate Strategy (Outcome 2)

Rather than asserting downstream normalization that is not actively performed during architectural synthesis, the engine adopts **Outcome 2**:
```json
{
  "normalization_strategy": "NOT_APPLIED_NUMERICALLY_SAFE",
  "recommended_translation": [20529715.1, -387687.4],
  "applied_during_synthesis": false,
  "precision_analysis": {
    "coordinate_magnitude_mm": 20537715.1,
    "ieee754_mantissa_bits": 53,
    "worst_case_machine_precision_mm": 3.725290298461914e-09,
    "cad_finest_tolerance_mm": 0.01,
    "precision_margin_factor": 2684354.56,
    "is_numerically_safe": true,
    "sterbenz_lemma_applicable": true,
    "squared_magnitude_within_safe_int_range": true,
    "max_safe_coordinate_magnitude_mm": 94906265.6
  }
}
```

### Double-Precision Machine Arithmetic Analysis:
1. **IEEE 754 Binary64 Format**: 53 bits of significand precision ($\approx 15\text{--}17$ decimal digits).
2. **Worst-Case Unit in Last Place (ULP)**:
   $$\text{ULP}(20,537,715.1) = 2^{-52} \times 2^{\lfloor \log_2(20,537,715.1) \rfloor} = 2.2204 \times 10^{-16} \times 2^{24} \approx 3.725 \times 10^{-9}\text{ mm}$$
3. **Engine Tolerance Margin**: The engine's finest geometric threshold is $0.01\text{ mm}$ (point coincidence, wall thickness clustering).
   $$\text{Safety Margin Factor} = \frac{0.01\text{ mm}}{3.725 \times 10^{-9}\text{ mm}} = 2,684,354.56\times$$
   Machine precision is over **2.68 million times** finer than the tightest CAD geometric tolerance.
4. **Sterbenz's Lemma on Relative Differences**: For any two coordinates $X_1, X_2$ within the building envelope ($16\text{ m} = 16,000\text{ mm}$ span):
   $$\frac{X_1}{2} \le X_2 \le 2 X_1 \implies X_2 - X_1 \text{ is exact (zero floating-point rounding error)}$$
   Differences between wall endpoints are computed with exact binary arithmetic.
5. **Quadratic Distance Overflow Guard**:
   $$X^2 \approx (2.05 \times 10^7)^2 \approx 4.21 \times 10^{14} < 2^{53} \approx 9.007 \times 10^{15}$$
   Coordinate squared values remain strictly within the exact integer range of double-precision floats, preventing squaring degradation in distance computations.
6. **Maximum Safe Coordinate Magnitude**:
   $$\sqrt{2^{53}} \approx 94,906,265.6\text{ mm} \approx 94.9\text{ km}$$
   `holdout_plan_02.dxf` ($20.5\text{ km}$) operates well inside this boundary.
7. **Empirical Verification**: Synthetic stress testing up to $100,000,000.0\text{ mm}$ ($100\text{ km}$) confirms relative error $< 10^{-12}$, well below any geometric significance.

Direct processing in world coordinates is mathematically and empirically sound.

---

## 7. Retained Full Handle Inventories

[`holdout_plan_02_region_entity_reconciliation.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_region_entity_reconciliation.json) preserves the complete, exhaustive list of all 738 handles under `assigned_handles` in addition to the 5-item sample list. No entity handles are truncated or omitted from the authoritative accounting artifact.

---

## 8. Automated Cross-Artifact Consistency Engine

To prevent regression or future narrative divergence between JSON and Markdown artifacts, [`src/cad_automation/generalization/consistency.py`](file:///C:/Users/joema/CAD-Automation/src/cad_automation/generalization/consistency.py) was introduced. It evaluates 17 formal assertions across 32 sub-checks:

```text
Status: ALL_CONSISTENCY_CHECKS_PASSED (32/32 checks evaluated: PASS)
- FPRINT_FILENAME: PASS
- FPRINT_SHA256: PASS
- GATE_CAPABILITY_CLASSIFICATION: PASS
- GATE_SYNTHESIS_ALLOWED: PASS
- ACCT_TOTAL_DOCUMENT: PASS (900)
- ACCT_MODEL_SPACE: PASS (774)
- ACCT_LINEAR_PRIMITIVES: PASS (716)
- TYPE_DIST_LINE: PASS (716)
- TYPE_DIST_DIMENSION: PASS (14)
- TYPE_DIST_TEXT: PASS (22)
- TYPE_DIST_ARC: PASS (22)
- LAYER_0: PASS (317)
- LAYER_DOORS: PASS (265)
- LAYER_WINDOWS: PASS (170)
- LAYER_reinforcement: PASS (22)
- EXTENTS_ARCHITECTURAL_LINEWORK: PASS (16000.0 x 14000.0)
- EXTENTS_OPENING_GEOMETRY: PASS (16000.0 x 14263.1)
- EXTENTS_ELIGIBLE_ARCHITECTURAL: PASS (16000.0 x 14263.1)
- EXTENTS_OVERALL_GRAPHICAL: PASS (16000.0 x 15826.0)
- EXTENTS_ANNOTATION: PASS (16000.0 x 15337.9)
- STRATEGY_NORMALIZATION: PASS (NOT_APPLIED_NUMERICALLY_SAFE)
- STRATEGY_APPLIED_DURING_SYNTHESIS: PASS (False)
- RECONCILIATION_REGION_ASSIGNED: PASS (738)
- RECONCILIATION_ANNOTATION: PASS (36)
- RECONCILIATION_EXCLUDED: PASS (0)
- RECONCILIATION_OUTLIERS: PASS (0)
- RECONCILIATION_TOTAL: PASS (774)
- RECONCILIATION_STATUS: PASS (BALANCED)
```

Serialized audit results are saved in [`holdout_plan_02_preflight_consistency_audit.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_preflight_consistency_audit.json).

---

## 9. Verification & Regression Safety

### A. Test Suite Status
All 220 tests in the test suite pass:
```text
220 passed in 12.03s
```
Including 9 targeted tests in `tests/test_preflight_truthfulness_and_readiness.py`:
- `test_can_proceed_to_synthesis_serialization_all_cases`: PASS
- `test_preflight_report_layer_table_matches_authoritative_json`: PASS
- `test_preflight_report_reconciliation_table_matches_authoritative_json`: PASS
- `test_extents_five_tier_classification_and_outlier_filtering`: PASS
- `test_crs_reporting_no_unsupported_geographic_claims`: PASS
- `test_coordinate_strategy_artifact_content_and_ieee754_proof`: PASS
- `test_region_entity_reconciliation_preserves_full_handle_inventory`: PASS
- `test_cross_artifact_consistency_audit_passes_all_checks`: PASS
- `test_numerical_precision_safety_large_coordinates`: PASS

### B. Regression Drawing Audit (`input/favour_ground_floor.dxf`)
- **Source SHA-256**: `7F50533552A8D90A2A2C20265A395664ED44A7D34FB939B17FF8E03C713F2CBD` (Bit-for-bit identical before and after).
- **Entity Accounting**: Balanced at 3,280 entities.
- **Validation Findings**: 58 errors, 1,618 warnings, 1,676 total findings (Unchanged).
- **Wall Network Completion**: Exactly 54 walls (28 seed + 26 new), 243 primitives, and 46 opening shadow associations (Unchanged).

---

## 10. Summary of Generated Deliverables

The following authoritative deliverables have been generated and verified in the repository:

1. [`reports/holdout_plan_02_preflight_synthesis_ready.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_preflight_synthesis_ready.json): Authoritative preflight JSON with serialized synthesis gate, top-level normalization strategy, and 5-tier extents.
2. [`reports/holdout_plan_02_preflight_synthesis_ready_report.md`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_preflight_synthesis_ready_report.md): Dynamic, truthful preflight report strictly matching authoritative JSON.
3. [`reports/holdout_plan_02_preflight_consistency_audit.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_preflight_consistency_audit.json): 32/32 automated consistency audit results.
4. [`reports/holdout_plan_02_synthesis_coordinate_strategy.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_synthesis_coordinate_strategy.json): Mathematical proof and empirical verification of direct world-coordinate processing.
5. [`reports/holdout_plan_02_engine_snapshot_pre_synthesis.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_engine_snapshot_pre_synthesis.json): Immutable pre-synthesis code snapshot.
6. [`reports/phase_1_5e2ar1_preflight_truthfulness_and_synthesis_readiness_report.md`](file:///C:/Users/joema/CAD-Automation/reports/phase_1_5e2ar1_preflight_truthfulness_and_synthesis_readiness_report.md): This comprehensive closure report.

---

## 11. Embargo Compliance & Next Step Authorization Gate

1. **Plan 03 Embargo**: Neither `favour plan 03.dxf` nor `favour plan 03 .dxf` has been read, opened, hashed, listed, or parsed.
2. **Shadow Mode**: No DXF files have been modified. No automated corrections have been applied.
3. **Synthesis Gate**: Preflight evaluation and reconciliation are complete. The pipeline has stopped immediately before any architectural synthesis (wall discovery, wall reconstruction, opening clustering, or wall completion) on `holdout_plan_02.dxf`.
