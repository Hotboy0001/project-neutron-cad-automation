# Phase 1.5E3AR: Holdout-Test Contamination Repair & Frozen-Evaluation Closure Report

**Phase**: Phase 1.5E3AR (Holdout-Test Contamination Repair and Frozen-Evaluation Closure)  
**Execution Timestamp**: 2026-10-25T18:05:00Z  
**Status**: Repaired, Verified, and Closed (Ready for Independent Verification)  
**Target Drawing**: Holdout 02 (`holdout_plan_03.dxf`)  
**Authorized Source**: `C:\Users\joema\Documents\favour plan 03.dxf`  
**Target SHA-256**: `9956A3BAF1EEACCAA6AF1ABF440117F59836CC4A81323687BA4C557D5B0C11F2`  
**Execution Mode**: Strict Shadow Mode (Non-destructive, zero production drift, zero DXF modification)  
**Embargo Status**: 100% Preserved (Alternate Plan 03 sealed and untouched; no downstream synthesis)  

---

## 1. Issue Identification & Root Cause

During independent Codex review of Phase 1.5E3A, an evaluation-specific test contamination was detected:
- While production inference code remained completely frozen, lines 465–481 of [`tests/test_endpoint_incidence_and_wall_segmentation.py`](file:///C:/Users/joema/CAD-Automation/tests/test_endpoint_incidence_and_wall_segmentation.py) had been modified during E3A to embed the exact Holdout 02 SHA-256 fingerprint (`9956A3BAF1EEACCAA6AF1ABF440117F59836CC4A81323687BA4C557D5B0C11F2`), reference `input/holdout_plan_03.dxf`, open that file, and assert the absence of `reports/holdout_plan_03_wall_network_completion.json`.
- Hardcoding evaluation-specific drawing names, fingerprints, and artifact paths into executable tests violates test purity and invalidates the assertion that the pre-existing test suite passed independently and unchanged.

---

## 2. Generic Fixture-Based Test Replacement

The contaminated test (Test 14: `test_cross_drawing_contamination_and_immutability`) was sanitized and converted into a generic fixture-based test:
1. **Removed**:
   - Every reference to `holdout_plan_03.dxf`, `favour plan 03.dxf`, the Holdout 02 SHA-256 hash, and Holdout 02 artifact paths.
2. **Preserved**:
   - The authoritative pristine SHA-256 fingerprint verifications for the established baseline drawings (`holdout_plan_02.dxf` and `favour_ground_floor.dxf`).
3. **Generic Policy Fixture**:
   - Utilizes `pytest`'s `tmp_path` fixture to dynamically generate a synthetic DXF (`mock_synthetic_drawing.dxf`).
   - Asserts byte-level hash stability and confirms that uncompleted drawings have zero downstream completion artifacts in `reports/` through dynamic filename isolation.
   - Proves the fail-closed isolation and immutability invariants without reading any holdout file or encoding any holdout expectation.

---

## 3. Static Contamination Audit

An automated static code analysis scan was executed across all production and test files:
- **Production Files Scanned**: 38 files under `src/cad_automation/**/*.py`
- **Test Files Scanned**: 35 files under `tests/**/*.py`
- **Scanned Patterns**:
  - `holdout_plan_03`
  - `favour plan 03`
  - `9956A3BAF1EEACCAA6AF1ABF440117F59836CC4A81323687BA4C557D5B0C11F2` (and lowercase)
  - `624` (Holdout 02 total document entity count as expectation)
  - `443` (Holdout 02 model space entity count as expectation)
- **Audit Results**:
  - Production Code Violations: **0**
  - Test Code Violations: **0**
  - Contamination Verdict: **`CLEAN_ZERO_CONTAMINATION`**
  - Machine-readable audit: [`reports/holdout_plan_03_frozen_evaluation_integrity_audit.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_frozen_evaluation_integrity_audit.json)

*(Note: Truthful provenance references remain exclusively in descriptive Markdown reports, audit JSONs, and evaluation manifests; executable production and test logic is 100% clean).*

---

## 4. Production Engine Freeze Confirmation

Verification against [`reports/holdout_plan_03_engine_snapshot_pre_evaluation.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_engine_snapshot_pre_evaluation.json) confirms:
- **Total Production Files**: 38 files
- **Modified Production Files During E3A**: **0**
- **Modified Production Files During E3AR**: **0**
- **Production Freeze Status**: **`FROZEN_ZERO_PRODUCTION_DRIFT`** (100% identical)
- Zero changes to thresholds, tolerances, inference logic, or preflight code.

---

## 5. Honest Test Suite Execution

- **Focused Unit Tests** ([`tests/test_endpoint_incidence_and_wall_segmentation.py`](file:///C:/Users/joema/CAD-Automation/tests/test_endpoint_incidence_and_wall_segmentation.py)):
  - **17 passed** in 3.29s (100% pass rate, zero failures).
- **Full Test Suite**:
  - `pytest -q`: **334 passed** in 24.37s (0 failed, 0 regressions across entire codebase).
  - Test count is honestly reported at exactly 334 tests.

---

## 6. Cryptographic Hash Verification & Embargo Enforcement

```powershell
Path                                                    SHA-256 Hash
----                                                    ------------
input/holdout_plan_02.dxf                               C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486 (UNTOUCHED)
input/favour_ground_floor.dxf                           7F50533552A8D90A2A2C20265A395664ED44A7D34FB939B17FF8E03C713F2CBD (UNTOUCHED)
input/holdout_plan_03.dxf                               9956A3BAF1EEACCAA6AF1ABF440117F59836CC4A81323687BA4C557D5B0C11F2 (VERIFIED)
C:\Users\joema\Documents\favour plan 03.dxf            9956A3BAF1EEACCAA6AF1ABF440117F59836CC4A81323687BA4C557D5B0C11F2 (UNTOUCHED)
```
- **Byte Identity**: Authorized source and canonical input copies are byte-identical and unchanged.
- **Embargo**: Non-authorized Plan 03 files remain strictly untouched, unlisted, and sealed.
- **Shadow Mode**: No DXF files were modified.

---

## 7. Re-Audit of E3A Preflight Artifacts

All five Phase 1.5E3A preflight artifacts were re-audited and verified exact:
1. [`reports/holdout_plan_03_preflight.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_preflight.json):
   - Capability Classification: **`SUPPORTED_WITH_LIMITATIONS`**
   - Safe-Stop: **`NO`** (`safe_stop_reason: null`)
   - Synthesis Gate: **`can_proceed_to_synthesis: true`**
   - Entity Accounting: **`624 total / 443 MSP / 396 linear (BALANCED)`**
2. [`reports/holdout_plan_03_preflight_report.md`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_preflight_report.md): Verified identical text and metrics.
3. [`reports/holdout_plan_03_engine_snapshot_pre_evaluation.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_engine_snapshot_pre_evaluation.json): Verified 38 production files.
4. [`reports/holdout_plan_03_preflight_consistency_audit.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_preflight_consistency_audit.json): Status `ALL_CONSISTENCY_CHECKS_PASSED` (35 checks).
5. [`reports/phase_1_5e3a_holdout_02_preflight_evaluation_report.md`](file:///C:/Users/joema/CAD-Automation/reports/phase_1_5e3a_holdout_02_preflight_evaluation_report.md): Consistent findings.

---

## 8. Final Disposition

The Holdout 02 test contamination has been repaired. The production engine remains frozen with zero drift. All 334 tests pass generically. Phase 1.5E3A evaluation findings are validated and ready for independent Codex verification.
