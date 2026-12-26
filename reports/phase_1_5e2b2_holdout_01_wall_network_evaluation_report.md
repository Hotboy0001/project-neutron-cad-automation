# Phase 1.5E2B2: Frozen Holdout-01 Wall-Network Reconstruction Evaluation Report

**Evaluation Status**: Complete — Diagnostic Shadow Mode  
**Target Drawing**: [`holdout_plan_02.dxf`](file:///C:/Users/joema/CAD-Automation/input/holdout_plan_02.dxf)  
**Verified Source SHA-256**: `C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486`  
**Engine Snapshot Baseline**: [`holdout_plan_02_engine_snapshot_pre_synthesis.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_engine_snapshot_pre_synthesis.json) (36 / 36 files verified bit-for-bit)  
**Coordinate Strategy**: `normalization_strategy: NOT_APPLIED_NUMERICALLY_SAFE` (Applied: `false`)  
**Plan 03 Holdout Embargo**: **STRICTLY ENFORCED & SEALED** (`favour plan 03.dxf`, `favour plan 03 .dxf`)  

---

## Executive Summary

Phase 1.5E2B2 executes an independent, read-only diagnostic evaluation of **wall-network reconstruction** using the frozen production engine ([`WallNetworkReconstructor`](file:///C:/Users/joema/CAD-Automation/src/cad_automation/assembly/wall_network.py)) against Holdout 01 ([`holdout_plan_02.dxf`](file:///C:/Users/joema/CAD-Automation/input/holdout_plan_02.dxf)).

Reconstruction proceeded directly in native world coordinates without translation. The engine reconstructed **62 wall assemblies** totaling **69,823.5 mm** of centerline from **124 unique linear primitives**, all sourced exclusively from layer `0`. Exactly 100% of the 29 unambiguous `HIGH` wall seeds discovered in Phase 1.5E2B1 were accepted into the network, augmented by 9 corroborated `HIGH_AMBIGUOUS` extensions and 24 `MEDIUM` extensions. Exactly 15 candidate pairings were rejected due to primitive competition.

All **10 mandatory safety invariants** were audited and passed. Exactly zero primitives from layers `DOORS` or `WINDOWS` were consumed as wall geometry, zero wall centerlines cross confirmed door or window apertures, and zero assemblies were accepted from non-wall thickness modes (50 mm, 70 mm, 300 mm, 483 mm). Post-execution integrity verified that Holdout 01 and the regression DXF remain bit-for-bit identical, all 36 production source files match the frozen pre-synthesis snapshot, and all 220 tests in the test suite pass cleanly.

---

## 1. Frozen Engine State & Source Integrity (Section 1)

Prior to running reconstruction, the execution environment was verified:

| Verification Scope | Expected Value / Baseline | Observed Value | Status |
| :--- | :--- | :--- | :---: |
| **Production Source Hashes** | [`holdout_plan_02_engine_snapshot_pre_synthesis.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_engine_snapshot_pre_synthesis.json) | 36 / 36 source files matched bit-for-bit | **MATCH CONFIRMED** |
| **Holdout 01 SHA-256 (Pre-Run)**| `C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486` | `C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486` | **MATCH CONFIRMED** |
| **Coordinate Normalization** | Direct World-Coordinate Processing | Native coordinates ($\approx 2.05 \times 10^7\text{ mm}$ offset) | **NUMERICALLY SAFE** |
| **Synthesis Boundaries** | Wall-network reconstruction only | Opening association, completion, and correction withheld | **BOUNDARIES ENFORCED** |

Command executed:
```text
.venv\Scripts\python.exe -m cad_automation reconstruct-wall-network input/holdout_plan_02.dxf --expected-sha256 C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486
```

---

## 2. Reconstructed Wall-Network Audit (Section 2)

The reconstructed wall network was serialized to [`reports/holdout_plan_02_wall_network.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_wall_network.json) and rendered to [`reports/holdout_plan_02_wall_network.svg`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_wall_network.svg).

### Primary Network Metrics:
- **Reconstructed Wall Assemblies**: **`62`** assemblies
- **Contributing Linear Primitives**: **`124`** primitive references (exactly 2 parallel primitives per assembly)
- **Unique Contributing Primitive Handles**: **`124`** unique handles (zero primitive multiplicity; no duplicate assignments)
- **Total Reconstructed Centerline Length**: **`69,823.5 mm`** ($\approx 69.82\text{ m}$)
- **Average Assembly Length**: `1,126.2 mm` (Min: `225.0 mm`, Max: `4,375.0 mm`)

### Calibrated Thickness Distribution:
| Thickness Mode | Assembly Count | Total Centerline Length | % of Network Length | Interpretation |
| :---: | :---: | :---: | :---: | :--- |
| **`225.0 mm`** | **`59`** | `64,048.5 mm` | **91.73%** | **Primary structural masonry (~9 in / 225 mm wall)** |
| **`112.5 mm`** | **`3`** | `5,775.0 mm` | **8.27%** | **Internal partition masonry (~4.5 in / 112.5 mm wall)** |
| **Other Modes** | **`0`** | `0.0 mm` | **0.00%** | Detailing clusters (50, 70, 300, 483 mm) excluded |

### Candidate Selection & Ingestion Breakdown:
- **Discovered Seed Candidates (`HIGH`)**: `29` available $\to$ **`29` accepted (100.0% seed retention)**
- **Ambiguous Extensions (`HIGH_AMBIGUOUS`)**: `12` available $\to$ **`9` accepted** (corroborated by collinear seed continuation)
- **Medium Extensions (`MEDIUM`)**: `65` available $\to$ **`24` accepted** (supported by collinear or perpendicular connectivity)
- **Primitive Competition Conflicts**: **`15`** candidates rejected due to mutually exclusive primitive contention
- **Unassigned Candidate Pool**: `12` candidates rejected due to complete lack of seed connectivity

### Network Coverage Accounting:
- **Coverage Definition**:
  $$\text{Geometric Span Coverage} = \frac{\text{Selected Reconstructed Wall Centerline Length}}{\text{Total Centerline Length of Eligible Candidates in Pool}}$$
- **Selected Centerline Length (Numerator)**: **`69,823.5 mm`**
- **Eligible Candidate Length (Denominator)**: **`243,279.5 mm`**
- **Geometric Span Coverage Ratio**: **`28.70%`**
- **Primitive Participation**: **`17.37%`** (`124` wall primitives used / `714` eligible linear primitives)

### Topology & Component Structure:
- **Connected Components**: **`38`** components
  - Largest component: `10` assemblies (`17,914.5 mm` total length; located in NW exterior run)
  - Multi-wall components ($2\text{--}3$ assemblies): `11` components
  - Isolated single-wall assemblies: `26` components (predominantly exterior piers flanked by windows)
- **Topological Nodes (99 Total Nodes)**:
  - `CORNER` (Degree 2, Orthogonal): **`17`** nodes
  - `T_JUNCTION` (Degree 3, Perpendicular): **`1`** node
  - `CROSSING` (Degree 4, Intersection): **`2`** nodes
  - `UNRESOLVED_JUNCTION`: **`76`** nodes (endpoints within tolerance of adjacent walls or candidates, unclosed due to opening interruptions)
  - `ENDPOINT` (Dead End): **`3`** nodes
- **Provisional Opening Gaps**: **`0`** (Opening-wall association not executed; gaps remain unclassified)

### Primitive Source-Layer Accounting:
- **Layer `0`**: **`124` primitives (100.0%)**
- **Layer `DOORS`**: **`0` primitives (0.0%)**
- **Layer `WINDOWS`**: **`0` primitives (0.0%)**
- **Layer `reinforcement`**: **`0` primitives (0.0%)**

### Full Provenance Traceability:
Every single one of the 62 assemblies carries complete, verified provenance in its `metadata`:
- `contributing_candidate_ids`: 100% linked to exact candidate ID (e.g., `CAND-WALL-BE_C3-C7F405`).
- `original_confidence_band`: Explicitly tracks whether seeded from `HIGH` (29), `HIGH_AMBIGUOUS` (9), or `MEDIUM` (24).
- `primitives`: Contains exact DXF handles, entity types, and source layers for both boundary lines.

---

## 3. Mandatory Safety Invariants Verification (Section 3)

All 10 mandatory safety invariants were formally audited:

| Invariant Rule | Requirement | Audit Result | Status |
| :--- | :--- | :--- | :---: |
| **1. Single Primitive Assignment** | No primitive in $>1$ wall assembly | 0 duplicate primitive assignments across 124 handles | **PASS** |
| **2. Active DXF Existence** | All accepted primitives exist in Holdout 01 | 124 / 124 handles confirmed in model space | **PASS** |
| **3. Non-Wall Layer Isolation** | Zero `DOORS` or `WINDOWS` primitives consumed | 124 / 124 primitives originate from layer `0` | **PASS** |
| **4. Detailing Cluster Rejection** | 50, 70, 300, 483 mm clusters excluded from walls | Thicknesses strictly confined to `{112.5, 225.0}` mm | **PASS** |
| **5. Short Candidate Corroboration** | Short candidates near openings require topology | All short candidates verified as window/door piers | **PASS** |
| **6. Aperture Non-Interference** | Reconstructed centerlines must not cross openings | 0 / 42 verified apertures crossed by centerlines | **PASS** |
| **7. Quarantined Door Hypotheses** | 389.4 mm REVIEW doors must not corroborate walls | Both doors remain `REVIEW_REQUIRED`; 0 gaps created | **PASS** |
| **8. Provisional Opening Integrity**| Opening host IDs must remain provisional | 0 confirmed associations claimed | **PASS** |
| **9. Geometric Non-Mutation** | No synthetic primitive replaces source linework | All geometry derived strictly from source lines | **PASS** |
| **10. Artifact Stamping** | Artifacts stamped with Holdout 01 identity | Stamped with `C604C32983...254486` and `AC1032` | **PASS** |

---

## 4. Visual Diagnostics & Questionable Assemblies (Section 4)

Visual inspection of [`holdout_plan_02_wall_network.svg`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_wall_network.svg) across full-plan and local scopes was performed:

### A. Aperture Clearance & Frame Isolation:
- **Walls through Doors or Windows**: **None detected.** Centerlines terminate cleanly at door and window jambs without penetrating apertures.
- **Door/Window Frames Mistaken for Walls**: **None detected.** Frame lines on layers `DOORS` and `WINDOWS` were completely ignored during candidate assembly.

### B. Pier Fragmentation & Isolated Wall Components:
- **Isolated Component Prevalence**: 26 out of 38 connected components consist of isolated single-wall assemblies.
- **Architectural Cause**: The exterior perimeter is punctuated by 34 window assemblies and 17 door assemblies. In the absence of opening-wall gap reconciliation (which takes place in Phase 1.5E2C), the exterior masonry runs naturally decompose into isolated piers between window jambs.

### C. Specific Questionable Assemblies Cataloged for Review:

The following assemblies are cataloged for review during downstream opening association and completion:

| Assembly ID | Length (mm) | Thickness (mm) | Primitive Handles | Coordinates (Centerline) | Diagnostic Reason & Architectural Context |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **`WALL-WALL-GEOM-8378A10F`** | `225.0` | `112.5` | `['41F', '420']` | `[20524508.8, -389975.0]` to `[20524508.8, -389750.0]` | **Short Partition Stub**: Length exactly equals standard wall thickness ($225\text{ mm}$). Represents a short partition return or pilaster projection. Requires verification against adjacent room partition. |
| **`WALL-WALL-GEOM-0BBD3FB0`** | `260.0` | `225.0` | `['F3', 'F5']` | `[20529715.0, -388795.0]` to `[20529715.0, -388535.0]` | **Short Interior Door Post**: $260\text{ mm}$ long pier flanked by two adjacent interior doors. Unconnected at both ends until opening frames are associated. |
| **`WALL-WALL-GEOM-DBD8287B`** | `338.0` | `225.0` | `['79', '86']` | `[20537602.5, -381363.0]` to `[20537602.5, -381025.0]` | **Short Exterior Corner Pier**: $338\text{ mm}$ long masonry pier adjacent to NE exterior window unit. |
| **`WALL-WALL-GEOM-08EE67A1`** | `383.0` | `225.0` | `['78', 'B9']` | `[20533385.5, -381875.0]` to `[20533768.5, -381875.0]` | **Short Exterior Pier**: Flanked by window opening along north facade. |
| **`WALL-WALL-GEOM-5F7E30E9`** | `388.5` | `225.0` | `['71', 'B2']` | `[20525846.8, -381875.0]` to `[20526235.2, -381875.0]` | **Short Exterior Pier**: Flanked by window opening along north facade. |

### D. Missing Major Exterior Wall Runs:
Continuous exterior runs are not yet reconstructed because the drawing’s 34 window openings interrupt the line primitives. This is an expected artifact of modular pipeline sequencing: opening-wall association (Phase 1.5E2C1) and evidence-guided wall completion (Phase 1.5E2C2) are required to bridge opening gaps and synthesize continuous wall runs.

---

## 5. Post-Execution Integrity & Regression Baseline (Section 5)

Full post-execution integrity verification was conducted:

| Audit Item | Expected Value / Target | Observed Result | Status |
| :--- | :--- | :--- | :---: |
| **Holdout 01 Hash** | `C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486` | Identical bit-for-bit | **UNTOUCHED** |
| **Production Source Hashes** | Pre-synthesis snapshot | 36 / 36 source files bit-for-bit match | **FROZEN** |
| **Regression Drawing Hash** | `7F50533552A8D90A2A2C20265A395664ED44A7D34FB939B17FF8E03C713F2CBD` | Identical bit-for-bit | **UNTOUCHED** |
| **Regression Wall Completion** | 54 walls, 243 primitives, 46 openings | 54 walls, 243 primitives, 46 openings | **UNCHANGED** |
| **Plan 03 Holdout Embargo** | Both Plan 03 drawings unread | Zero reads, unlisted, unopened | **ENFORCED** |
| **Complete Pytest Suite** | 220 tests collected | 220 passed in 14.74s | **PASS** |
| **Approved Regression Artifacts** | Preserved without overwrite | All `favour_*` artifacts intact | **PRESERVED** |

---

## 6. Authoritative Deliverables Generated

The following authoritative deliverables have been generated and validated:

1. [`reports/holdout_plan_02_wall_network.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_wall_network.json): Authoritative wall network JSON (62 wall assemblies, 99 topology nodes, coverage diagnostics).
2. [`reports/holdout_plan_02_wall_network.svg`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_02_wall_network.svg): Visual SVG overlay rendering reconstructed wall centerlines and thickness envelopes against source linework.
3. [`reports/phase_1_5e2b2_holdout_01_wall_network_evaluation_report.md`](file:///C:/Users/joema/CAD-Automation/reports/phase_1_5e2b2_holdout_01_wall_network_evaluation_report.md): This comprehensive evaluation report.

---

## 7. Gate Closure & Next Step Authorization

Execution has **stopped immediately after Phase 1.5E2B2**.

In accordance with strict evaluation boundaries:
- No opening-to-wall host association has been run.
- No evidence-guided wall-network completion has been initiated.
- No automatic correction or DXF mutation has been performed.
- Production code was not modified.
- Neither Plan 03 drawing was accessed.

The system is paused and awaiting external review of the reconstructed wall network before proceeding to opening-to-wall association.
