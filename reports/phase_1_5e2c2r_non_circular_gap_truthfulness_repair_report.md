# Phase 1.5E2C2R: Holdout-01 Non-Circular Opening-Gap and Bracketing Truthfulness Repair Report

**Date**: 2026-10-23  
**Status**: Repaired, Verified, and Concluded  
**Execution Context**: Strict Shadow Mode (Zero Source DXF Modification, Zero Semantic Reclassification, Plan 03 Fully Sealed)  
**Target Drawing**: `input/holdout_plan_02.dxf`  
- Expected SHA-256: `C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486`  
- Actual SHA-256: `C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486` (Bit-for-Bit Identical, Untouched)  
**Regression Drawing**: `input/favour_ground_floor.dxf`  
- Expected SHA-256: `7F50533552A8D90A2A2C20265A395664ED44A7D34FB939B17FF8E03C713F2CBD`  
- Actual SHA-256: `7F50533552A8D90A2A2C20265A395664ED44A7D34FB939B17FF8E03C713F2CBD` (Bit-for-Bit Identical, Untouched)  

---

## 1. Executive Summary & Defect Root Causes

Phase 1.5E2C2 evaluated Holdout-01 wall network completion and reported 65 completed walls, but also manufactured 40 accepted gaps (35 confirmed, 5 provisional) despite post-completion associations containing zero confirmed hosts and only 11 provisional hosts.

Rigorous independent inspection identified four fundamental defects in the prior implementation:
1. **Circularity**: Gap hypotheses were synthesized first and then passed as provisional gap evidence into `OpeningWallAssociator`, allowing proposed gap hypotheses to influence the association results used to justify them.
2. **Artificial Bracketing**: `best_before` and `best_after` wall portions were selected solely by minimum Euclidean distance across any wall within 800 mm. This resulted in perpendicular walls (e.g., `GAP-EXP-020`, `GAP-EXP-044`) or identical wall segments (e.g., `GAP-EXP-003`, `GAP-EXP-004`, `GAP-EXP-008`, `GAP-EXP-013`, `GAP-EXP-014`, `GAP-EXP-021`, `GAP-EXP-022`, `GAP-EXP-042`, `GAP-EXP-043`) being assigned as flanking evidence, with `evidence_wall_continues_both_sides = True`.
3. **Status Promotion**: Twenty-six baseline `AMBIGUOUS_HOST` openings were promoted to `CONFIRMED_GAP` because the dummy flanking assignments allowed them to fall through to the confirmed gap branch.
4. **Restricted Aperture Collision Audit Scope**: Previous aperture collision checks evaluated only the 4 newly accepted walls rather than the complete 65-wall network.

### Repaired Execution Sequence
The pipeline has been re-architected into a strict, non-circular workflow:
1. Construct the completed wall network (65 walls).
2. Execute the expanded opening-to-wall association against the completed network with zero synthesized gap hypotheses (`provisional_opening_gaps = []`).
3. Persist this result as the authoritative non-circular association baseline (`post_completion_association_without_synthesized_gaps`).
4. Construct gap records strictly from completed wall geometry, aperture geometry, and the non-circular association result, enforcing mathematical longitudinal bracketing and association-status gating.
5. Execute an optional diagnostic post-gap association (`post_gap_diagnostic_association`) for comparison, without allowing it to retroactively justify gap synthesis.

---

## 2. Repaired Opening Association & Gap Reconstruction Metrics

### A. Authoritative Non-Circular Association (51 Openings)
Evaluating all 51 opening apertures against the completed 65-wall network without synthesized gaps yields:
- **`CONFIRMED_HOST`**: **0**
- **`PROVISIONAL_HOST`**: **11** (7 doors, 4 windows)
- **`AMBIGUOUS_HOST`**: **26** (1 door, 25 windows)
- **`REJECTED_GEOMETRIC_MISMATCH`**: **12** (7 doors, 5 windows)
- **`REJECTED_OPENING_REVIEW`**: **2** (2 multi-candidate review zones)
- **`UNHOSTED_NETWORK_COVERAGE`**: **0**
- **Total Openings Evaluated**: **51** (100% accounted for)

### B. Genuine Longitudinal Bracketing Evaluation
Every opening was evaluated against mathematical longitudinal bracketing predicates along its projected gap axis:
- Parallelism tolerance: $\le 15.0^\circ$
- Host-corridor proximity: $\le 150.0$ mm
- Negative longitudinal placement for before flank: $t_{\max} \le 5.0$ mm, $|t_{\max}| \le 350.0$ mm
- Positive longitudinal placement for after flank: $t_{\min} \ge W - 5.0$ mm, $|t_{\min} - W| \le 350.0$ mm
- Distinct flanking wall geometry: $Q_{\text{before}} \ne Q_{\text{after}}$, distinct assembly IDs/segments
- Non-overlap with aperture interior: $\le 5.0$ mm

**Bracketing Results**:
- All 11 `PROVISIONAL_HOST` openings fail two-sided bracketing: exactly 9 have no wall geometry on either side within tolerance, 1 has a wall on the before side only (`OBJ-DOOR-GEOM-A1170F42`), and 1 has a wall on the after side only (`OBJ-WINDOW-GEOM-6B98BD54`). None possess two-sided flanking walls.
- All 26 `AMBIGUOUS_HOST` openings are gated against gap acceptance per Section 5 and preserved truthfully as `AMBIGUOUS_GAP`.
- All 2 multi-candidate review zones remain quarantined as `REVIEW_GAP`.
- The remaining 12 openings are rejected for geometric mismatch or lack of host proximity.

### C. Repaired Gap Status Breakdown (49 Gap Records covering 51 Openings)
- **`CONFIRMED_GAP`**: **0**
- **`PROVISIONAL_GAP`**: **0**
- **`AMBIGUOUS_GAP`**: **26**
- **`REVIEW_GAP`**: **13** (2 multi-candidate review zones + 11 unbracketed provisional host openings)
- **`REJECTED_INVALID_GEOMETRY`**: **10** (10 individual openings outside proximity/alignment)
- **Valid Preserved Gaps Total**: **0** (truthful, unmanufactured count)
- **Total Gap Records**: **49** (covers 2 multi-candidate review zones + 47 individual openings = 51 openings)

---

## 3. Full-Network Aperture Interference Audit

All 65 completed wall assemblies were audited against all 51 opening apertures (3,315 wall-opening pairs).
Every pair was classified into one of four mutually exclusive interaction types:

| Interaction Classification | Pair Count | Geometric & Operational Evaluation |
| :--- | :---: | :--- |
| **`proper centerline crossing`** | **0** | Zero wall centerlines cross the interior of any opening aperture. |
| **`collinear aperture-interior overlap`** | **1** | Exactly 1 overlap detected: immutable seed wall `WALL-WALL-GEOM-D683902F` overlaps aperture `OBJ-WINDOW-GEOM-55DE6E94` by 12.0 mm at jamb coordinate `[20523222.0, -380800.0]`. |
| **`permitted endpoint contact at a jamb`** | **50** | Wall endpoints terminate directly at opening jambs (permitted structural contact). |
| **`safe/no contact`** | **3,264** | No contact or distance exceeds threshold. |
| **Total Evaluated Pairs** | **3,315** | $65 \times 51 = 3,315$ pairs evaluated. |

**Newly Accepted Walls Conclusion**: All 4 newly accepted walls exhibit **zero** centerline crossings and **zero** collinear overlaps with any opening aperture. Zero newly accepted wall violations exist.

---

## 4. Preserved Completed Wall-Network Geometry

The wall acceptance and candidate discovery logic was kept strictly frozen. The completed wall network geometry is preserved bit-for-bit:
- **Seed Walls Preserved**: 61 assemblies (69,598.5 mm, 122 primitives)
- **Newly Accepted Walls**: 4 assemblies (26,200.0 mm, 31 primitives)
  - `ACCEPTED_HIGH`: 2 assemblies (19,950.0 mm)
  - `ACCEPTED_PROVISIONAL`: 2 assemblies (6,250.0 mm)
- **Completed Network Total**: 65 assemblies (95,798.5 mm non-overlapping centerline, 153 unique primitives)
- **Proposal Dispositions**: 2 ACCEPTED_HIGH, 2 ACCEPTED_PROVISIONAL, 1 REVIEW_REQUIRED, 21 REJECTED_PRIMITIVE_CONFLICT, 31 REJECTED_GEOMETRIC_MISMATCH (52 rejected, 1 review, 4 accepted)
- **Primitive Exclusivity**: 153 unique wall primitives; 0 overlaps between seed and new walls, 0 overlaps with opening primitives; all 16 unassigned primitives remain strictly quarantined.
- **Coverage Metrics**:
  - `candidate_hypothesis_length_selection_ratio`: 39.38% (was 28.61% seed)
  - `geometric_span_coverage_status`: `NOT_AVAILABLE` (`geometric_span_coverage_pct`: `null`)
  - `primitive_participation_coverage_pct`: 50.83% (was 40.53% seed)

---

## 5. Regression Baseline Preservation (`input/favour_ground_floor.dxf`)

Wall network completion was evaluated against the regression baseline drawing:
- **Completed Walls**: 54 assemblies
- **Completed Centerline Length**: 131,551.5 mm
- **Unique Wall Primitives**: 243
- **Preservation Status**: Verified identical to established baseline.

---

## 6. Verification and Test Results

The complete test suite was executed:
- **Total Tests Collected**: **267**
- **Total Tests Passed**: **267**
- **Failures / Errors**: **0**
- **Pass Rate**: **100.0%**
- **Production Source Files**: 36 files tracked in snapshot; exactly 1 file modified (`src/cad_automation/assembly/wall_network_completion.py`), 35 files bit-for-bit unchanged.
- **Plan 03 Embargo**: Strictly maintained. Zero access, listing, hashing, or inspection of Plan 03 files.

---

## 7. Generated Deliverables

The following artifacts have been generated in `reports/` and mirrored to the brain artifact directory:
1. `reports/holdout_plan_02_wall_network_completion.json` — Authoritative completion JSON with non-circular associations and repaired gap statuses.
2. `reports/holdout_plan_02_wall_network_completion.svg` — Completed network SVG.
3. `reports/holdout_plan_02_wall_network_completion_added.svg` — Newly accepted walls SVG.
4. `reports/holdout_plan_02_wall_network_completion_rejected.svg` — Rejected candidates SVG.
5. `reports/holdout_plan_02_wall_network_completion_gaps.svg` — Color-coded opening gaps SVG distinguishing all 6 categories.
6. `reports/holdout_plan_02_wall_network_completion_opening_impact.svg` — Association impact overlay SVG.
7. `reports/holdout_plan_02_wall_network_completion_report.md` — Authoritative narrative report.
8. `reports/holdout_plan_02_full_network_aperture_interference_audit.json` — 3,315-pair full network aperture collision audit.
9. `reports/holdout_plan_02_gap_bracketing_geometry_audit.json` — Independent geometric bracketing audit from serialized coordinates.
10. `reports/holdout_plan_02_wall_network_completion_consistency_audit.json` — Rebuilt comprehensive consistency audit.
11. `reports/holdout_plan_02_engine_snapshot_post_e2c2r.json` — Post-repair 36-file production source manifest.
12. `reports/phase_1_5e2c2r_non_circular_gap_truthfulness_repair_report.md` — This summary evaluation report.
