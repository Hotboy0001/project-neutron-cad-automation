# Wall Network Completion Report

**File**: `holdout_plan_03.dxf`  
**Phase**: Phase 1.5E3D2 / E3D2R2 (Strict Shadow Mode — Evidence-Guided Wall-Network Completion & Truthful Audits)  
**Status**: SHADOW_COMPLETION_GEOMETRY_PASSED — Downstream Semantic Synthesis: REVIEW_REQUIRED (35/58 unresolved endpoints [0.6034], 15 virtual connected components, 5 isolated single-wall components require manual/visual topology review; not a geometry collision failure)  

---

## Executive Summary

Evidence-guided shadow completion preserves strict, non-circular host-wall provenance closure and genuine longitudinal bracketing verification for all accepted gaps in the completed wall network. Operating strictly in shadow mode, post-completion opening association is executed against the completed wall network with zero synthesized gap hypotheses. Every candidate gap is evaluated against strict longitudinal bracketing predicates: parallel orientation (<=15°), host-corridor proximity (<=150mm), signed longitudinal bounds on opposite sides of the aperture interval, non-overlap with the aperture interior (<=5mm), distinct flanking wall geometry, and association-status gating. Openings lacking verified two-sided bracketing or bearing ambiguous host associations are truthfully classified as `REVIEW_GAP` or `AMBIGUOUS_GAP`, completely eliminating manufactured gap provenance.

### Key Constraints & Operational Invariants
- **Strict Shadow Mode**: Zero source DXF modification, zero semantic reclassification, zero validation rule or scoring alterations. Approved dependency artifacts remain untouched.
- **Pre-Completion Association Baseline**: 28 records preserved verbatim (canonical hash `2D9CE9E711C82946...`, dependency SHA-256 `D37B2B13CD66488C...`).
- **Virtual Junction Hypothesis Pruning**: 317 candidate virtual-junction hypotheses were pruned pre-acceptance due to predicted aperture intersection; this is a hypothesis-pruning count, NOT a final completed-network wall-aperture collision count.
- **Immutable Seeds**: All 20 approved wall assemblies and their 42 primitives are preserved verbatim.
- **Gap Invariants Enforced**: 2 accepted gaps (CONFIRMED_GAP or PROVISIONAL_GAP). All 26 evaluated gap records enforce strict provenance and genuine bracketing predicates.
- **Multi-Candidate DOOR Review Zone**: Competing door openings (`OBJ-DOOR-GEOM-5DD0CD64`, `OBJ-DOOR-GEOM-6264E427`) (2 DOOR) preserved as review zone `GAP-EXP-REVZONE-E6A278AC`.
- **Multi-Candidate DOOR Review Zone**: Competing door openings (`OBJ-DOOR-GEOM-B286295C`, `OBJ-DOOR-GEOM-D0EB6D75`) (2 DOOR) preserved as review zone `GAP-EXP-REVZONE-0257BACA`.
- **Primitive Exclusivity**: Each wall-face primitive is assigned to at most one accepted wall assembly.

---

## 1. Repaired Wall-Network Metrics

| Metric Description | Original Seeds (Phase 1.5C2R) | Newly Added Walls | Completed Network | Expansion Factor |
| :--- | :---: | :---: | :---: | :---: |
| **Wall Assemblies Count** | **20** | **9** (1 High, 8 Prov) | **29** | **1.45x** |
| **Centerline Length (mm)** | **19,038.5 mm** | **24,800.0 mm** | **43,838.5 mm** | **2.30x** |
| **Contributing Primitives** | **42** | **31** | **73** | **1.74x** |
| **Candidate Selection Ratio** | **13.06%** | — | **30.08%** | **2.30x** |
| **Geometric Span Coverage** | NOT_AVAILABLE | — | NOT_AVAILABLE | (Spatial union unavailable) |
| **Primitive Participation** | **23.86%** | — | **41.48%** | **1.74x** |
| **Assembly Connected Components** | 12 | — | **15** (≤ 29) | Bounded assembly graph |
| **Topological Nodes / Edges** | 8 / 8 | — | **14 Nodes / 14 Edges** | Full planar graph |
| **Corners / T-Junctions** | 8 / 0 | — | **9 Corners / 5 T-Junction** | Distinct node degrees |
| **Cross-Junctions / Unresolved Endpoints** | 0 / 24 | — | **0 Cross / 35 Unresolved Endpoints** | Distinct node degrees |
| **Preserved Opening Gaps** | 0 | — | **2 Valid (26 Total Records)** | True projected apertures with host provenance |

### Applied Calibrated Bracketing Tolerances

| Parameter | Applied Value | Derivation Provenance |
| :--- | :---: | :--- |
| **Angular Alignment Tolerance** | `15.0°` | calibration.tolerances.opening_wall_angle_tolerance_deg (bounded [5.0, 25.0] deg) |
| **Host Corridor Tolerance** | `75.6 mm` | Derived from active wall thickness band ((2/3) * 113.4mm, bounded [75.0, 250.0]mm) |
| **Max Flank Endpoint Distance** | `200.0 mm` | Derived from active wall thickness band (1.5 * 113.4mm + 12.5mm, bounded [200.0, 500.0]mm) |
| **Aperture Interior Overlap Tolerance** | `5.0 mm` | Derived from drafting alignment threshold (max(5.0mm, 0.022*113.4mm), bounded <= 15.0mm) |
| **Min Usable Flank Length** | `25.0 mm` | Derived from minimum wall fragment threshold (max(25.0mm, 0.1*113.4mm), bounded <= 100.0mm) |
| **Unit Scale / Detected Unit** | `1.0` / `millimetres` | Drawing unit normalization |
| **Wall Thickness Band Used** | `113_PRIMARY` | `113.4 mm` nominal |

### Coverage Metric Denominator Definitions
1. **Primitive Participation Coverage**: `41.48%` = `73` unique wall primitives / `176 eligible non-excluded linear CAD entities in drawing (participation: 73/176)`.
2. **Candidate Hypothesis Length Selection Ratio**: `30.08%` = `43,838.5 mm` non-overlapping unified centerline / `Cumulative candidate hypothesis length selection ratio: 43,838.5 mm / 145,732.5 mm (Note: Denominator is cumulative sum of candidate hypothesis lengths, not deduplicated physical wall span)`.
3. **Geometric Wall-Face Span Coverage**: `NOT_AVAILABLE`. Deduplicated spatial-union linework denominator is not computed for this drawing.

---

## 2. Opening Gap Invariants & Reconstruction Audit

Opening gaps are rebuilt from exact `aperture_segment_wkt` projected longitudinally onto host wall centerlines:

| Gap Status Classification | Count | Geometric & Operational Status |
| :--- | :---: | :--- |
| **`CONFIRMED_GAP`** | **0** | Passes all invariants; perpendicular distance ≤ 150mm, alignment diff ≤ 5°, verified host-wall bracketing. |
| **`PROVISIONAL_GAP`** | **2** | Passes all invariants; distance ≤ 350mm, alignment diff ≤ 15°, verified host-wall bracketing. |
| **`AMBIGUOUS_GAP`** | **1** | Aperture segment length discrepancy exceeds tolerance max(25mm, 0.02×W). |
| **`REVIEW_GAP`** | **13** | Multi-candidate aperture review zones, unbracketed network coverage openings, or crossing centerline. |
| **`REJECTED_INVALID_GEOMETRY`** | **10** | Outside wall network proximity (>350mm) or missing host wall alignment. |
| **Total Evaluated Gap Records** | **26** | **26 Records (2 Multi-Candidate Review Zones + 24 Individual Openings)** |

### Verified Invariants:
- **Host-Wall Provenance & Bracketing**: All confirmed and provisional gaps require validated host wall IDs, non-empty contributing primitive provenance, distinct flanking wall geometry, and verified two-sided longitudinal bracketing. Valid accepted gaps: 2.
- **Endpoints on Centerline**: 100% of candidate gap endpoints lie directly on host centerlines.
- **Direction Alignment**: Longitudinal orientation collinear with host wall.
- **Width Consistency & Invariants**: Gap span equals aperture width directly measured from serialized endpoints (observed maximum discrepancy: 0.00 mm, mean discrepancy: 0.000 mm vs minimum tolerance: 25.0 mm).
- **No Crossing Centerlines**: Zero accepted wall centerlines cross confirmed or provisional gap interiors.
- **Multi-Candidate DOOR Review Zone**: Review zone `GAP-EXP-REVZONE-E6A278AC` represents 2 competing door candidates (2 DOOR).
- **Multi-Candidate DOOR Review Zone**: Review zone `GAP-EXP-REVZONE-0257BACA` represents 2 competing door candidates (2 DOOR).

---

## 3. Proposal Evidence & Aspect-Ratio Audit

Short non-elongated proposals were audited against the criterion `length / thickness < 3.0`:
- **Demoted Non-Elongated Proposals**: 167 square/sub-3.0 proposal(s) (`PROP-WALL-0003`, `PROP-WALL-0004`, `PROP-WALL-0005`, `PROP-WALL-0007`, `PROP-WALL-0008`, `PROP-WALL-0009`, `PROP-WALL-0010`, `PROP-WALL-0011`, `PROP-WALL-0012`, `PROP-WALL-0013`, `PROP-WALL-0015`, `PROP-WALL-0016`, `PROP-WALL-0017`, `PROP-WALL-0018`, `PROP-WALL-0019`, `PROP-WALL-0020`, `PROP-WALL-0021`, `PROP-WALL-0022`, `PROP-WALL-0023`, `PROP-WALL-0024`, `PROP-WALL-0025`, `PROP-WALL-0026`, `PROP-WALL-0027`, `PROP-WALL-0028`, `PROP-WALL-0029`, `PROP-WALL-0031`, `PROP-WALL-0032`, `PROP-WALL-0033`, `PROP-WALL-0034`, `PROP-WALL-0035`, `PROP-WALL-0036`, `PROP-WALL-0037`, `PROP-WALL-0038`, `PROP-WALL-0041`, `PROP-WALL-0042`, `PROP-WALL-0043`, `PROP-WALL-0045`, `PROP-WALL-0046`, `PROP-WALL-0047`, `PROP-WALL-0048`, `PROP-WALL-0049`, `PROP-WALL-0050`, `PROP-WALL-0051`, `PROP-WALL-0052`, `PROP-WALL-0053`, `PROP-WALL-0054`, `PROP-WALL-0056`, `PROP-WALL-0057`, `PROP-WALL-0059`, `PROP-WALL-0060`, `PROP-WALL-0062`, `PROP-WALL-0063`, `PROP-WALL-0064`, `PROP-WALL-0065`, `PROP-WALL-0066`, `PROP-WALL-0067`, `PROP-WALL-0068`, `PROP-WALL-0069`, `PROP-WALL-0071`, `PROP-WALL-0072`, `PROP-WALL-0073`, `PROP-WALL-0075`, `PROP-WALL-0076`, `PROP-WALL-0077`, `PROP-WALL-0078`, `PROP-WALL-0079`, `PROP-WALL-0080`, `PROP-WALL-0081`, `PROP-WALL-0082`, `PROP-WALL-0084`, `PROP-WALL-0085`, `PROP-WALL-0086`, `PROP-WALL-0087`, `PROP-WALL-0088`, `PROP-WALL-0089`, `PROP-WALL-0091`, `PROP-WALL-0092`, `PROP-WALL-0093`, `PROP-WALL-0094`, `PROP-WALL-0095`, `PROP-WALL-0097`, `PROP-WALL-0098`, `PROP-WALL-0099`, `PROP-WALL-0101`, `PROP-WALL-0102`, `PROP-WALL-0103`, `PROP-WALL-0104`, `PROP-WALL-0105`, `PROP-WALL-0106`, `PROP-WALL-0107`, `PROP-WALL-0108`, `PROP-WALL-0110`, `PROP-WALL-0111`, `PROP-WALL-0112`, `PROP-WALL-0113`, `PROP-WALL-0115`, `PROP-WALL-0116`, `PROP-WALL-0117`, `PROP-WALL-0119`, `PROP-WALL-0120`, `PROP-WALL-0121`, `PROP-WALL-0122`, `PROP-WALL-0124`, `PROP-WALL-0125`, `PROP-WALL-0126`, `PROP-WALL-0127`, `PROP-WALL-0128`, `PROP-WALL-0130`, `PROP-WALL-0131`, `PROP-WALL-0132`, `PROP-WALL-0133`, `PROP-WALL-0134`, `PROP-WALL-0135`, `PROP-WALL-0136`, `PROP-WALL-0137`, `PROP-WALL-0138`, `PROP-WALL-0139`, `PROP-WALL-0140`, `PROP-WALL-0141`, `PROP-WALL-0142`, `PROP-WALL-0143`, `PROP-WALL-0144`, `PROP-WALL-0145`, `PROP-WALL-0146`, `PROP-WALL-0147`, `PROP-WALL-0148`, `PROP-WALL-0149`, `PROP-WALL-0150`, `PROP-WALL-0151`, `PROP-WALL-0152`, `PROP-WALL-0153`, `PROP-WALL-0154`, `PROP-WALL-0155`, `PROP-WALL-0156`, `PROP-WALL-0157`, `PROP-WALL-0158`, `PROP-WALL-0159`, `PROP-WALL-0160`, `PROP-WALL-0161`, `PROP-WALL-0162`, `PROP-WALL-0163`, `PROP-WALL-0164`, `PROP-WALL-0165`, `PROP-WALL-0166`, `PROP-WALL-0167`, `PROP-WALL-0168`, `PROP-WALL-0169`, `PROP-WALL-0170`, `PROP-WALL-0171`, `PROP-WALL-0172`, `PROP-WALL-0173`, `PROP-WALL-0174`, `PROP-WALL-0175`, `PROP-WALL-0176`, `PROP-WALL-0177`, `PROP-WALL-0178`, `PROP-WALL-0179`, `PROP-WALL-0180`, `PROP-WALL-0181`, `PROP-WALL-0182`, `PROP-WALL-0183`, `PROP-WALL-0184`, `PROP-WALL-0185`, `PROP-WALL-0186`, `PROP-WALL-0187`, `PROP-WALL-0188`, `PROP-WALL-0190`) lacked seed-continuation and junction topology; classified as `REVIEW_REQUIRED` / non-wall detailing.
- **Elongated Accepted Walls**: All remaining 9 accepted proposals possess aspect ratios from 11.56 to 50.89 and lengths from 1,300.0 mm to 5,725.0 mm.
- **Evidence-Sensitive Dynamic Confidence**: Provisional proposals replaced fixed 0.80 confidence with dynamic scoring:
  - **Min Score**: `0.650`
  - **Max Score**: `0.900`
  - **Mean Score**: `0.688`
  - **Median Score**: `0.650`

---

## 4. Shadow Opening Association Impact Comparison

Running the approved D2R association evaluator against the repaired completed network:

| Association Diagnostic Status | Original Seeds (Phase 1.5D2R) | Repaired Completed Network | Net Delta | Structural Interpretation |
| :--- | :---: | :---: | :---: | :--- |
| **`UNHOSTED_NETWORK_COVERAGE`** | **6** | **2** | **-4** | **Massive reduction**; 4 previously unhosted openings now hosted. |
| **`CONFIRMED_HOST`** | **0** | **0** | **+0** | Openings fully hosted by verified wall assemblies with high confidence. |
| **`PROVISIONAL_HOST`** | **10** | **13** | **+3** | Openings hosted by provisional wall assemblies. |
| **`AMBIGUOUS_HOST`** | **1** | **1** | **0** | Openings bridging collinear wall segments or competing parallel walls (net delta: +0). |
| **`REJECTED_OPENING_REVIEW`** | **1** | **1** | **0** | Multi-candidate aperture review zones preserved with `host_wall_id = null`. |
| **`REJECTED_GEOMETRIC_MISMATCH`** | **10** | **11** | **+1** | Nearby reconstructed walls evaluated and properly rejected due to orientation or corridor offset. |
| **Total Openings Evaluated** | **28** | **28** | **0** | **100% Reconciled Across All Categories** |

---

## 5. Generated Review Artifacts

- [**Diagnostic JSON**](holdout_plan_03_wall_network_completion.json)
- [**Completed Network SVG**](holdout_plan_03_wall_network_completion.svg)
- [**Newly Added Walls SVG**](holdout_plan_03_wall_network_completion_added.svg)
- [**Opening Gap Geometry SVG**](holdout_plan_03_wall_network_completion_gaps.svg)
- [**Rejected Candidates SVG**](holdout_plan_03_wall_network_completion_rejected.svg)
- [**Opening Impact Overlay SVG**](holdout_plan_03_wall_network_completion_opening_impact.svg)

---

## 6. Baseline Invariant Preservation

Running `cad-automation validate holdout_plan_03.dxf` confirms strict baseline preservation:
- Baseline validation checks confirmed zero regression.
- **Zero drift or regression**.

---

## 7. Source-File Integrity Verification

- **Source File**: `input/holdout_plan_03.dxf`
- **Expected SHA-256**: `9956A3BAF1EEACCAA6AF1ABF440117F59836CC4A81323687BA4C557D5B0C11F2`
- **Pre-Process SHA-256**: `9956A3BAF1EEACCAA6AF1ABF440117F59836CC4A81323687BA4C557D5B0C11F2` (Verified)
- **Post-Process SHA-256**: `9956A3BAF1EEACCAA6AF1ABF440117F59836CC4A81323687BA4C557D5B0C11F2` (Untouched)
- **Integrity Status**: **PASSED**