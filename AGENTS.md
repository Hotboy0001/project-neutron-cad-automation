# CAD-Automation working instructions

## Objective

Build and verify a non-destructive civil/architectural CAD analysis pipeline. For Holdout-02, turn source-backed wall and opening evidence into a reviewable result while keeping uncertain geometry and policy decisions visible. Do not call the drawing production-ready until the engineering review and all verification gates are complete.

## Current verified state (2026-12-04)

- Authorized Holdout-02 source: `input/holdout_plan_03.dxf`, SHA-256 `9956A3BAF1EEACCAA6AF1ABF440117F59836CC4A81323687BA4C557D5B0C11F2`. Its authorized original is `C:\Users\joema\Documents\favour plan 03.dxf`. Do not access the alternate Plan 03 file.
- The frozen Holdout-02 completion has 29 base walls. The read-only shadow review network has 35 walls (29 base, 5 R2, 1 R3), 70 physical endpoints, 0 physically attached endpoints, 32 virtually attached endpoints, 21 virtual junctions, and 14 virtual components. Keep physical and virtual accounting separate.
- The 28 frozen opening associations and 2 legacy provisional gaps remain intact. The opt-in two-flank shadow evaluation admits 9 distinct evidence records: 7 unprotected windows and 2 independently corroborated legacy gaps. Every admitted record has no promoted unique host, graph edge, physical attachment, or wall continuity through an aperture.
- The generic opt-in exporter is `src/cad_automation/reporting/two_flank_aperture_shadow.py`, exposed by `python -m cad_automation export-two-flank-shadow`. Its verified output is `reports/holdout_02_two_flank_engine_evaluation_v2/`. An independent full test run passed 376 tests after the association-ID provenance fix. The ground-floor and Holdout-01 benchmark runs admitted 0 openings and retained their frozen wall metrics.
- All three authorized benchmark DXF hashes were verified: ground floor `7F50533552A8D90A2A2C20265A395664ED44A7D34FB939B17FF8E03C713F2CBD`; Holdout-01 `C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486`; Holdout-02 as above.
- Production readiness remains `REVIEW_REQUIRED`. The current map is `reports/holdout_02_manual_review_packet_v2/overview_review_map.svg`; the panel-by-panel questions are in `reports/holdout_02_manual_review_packet_v2/decision_sheet.md` and `panels/P01.svg` through `P14.svg`.
- A read-only proposed disposition for every panel, with direct DXF handle checks for P01-P05 and the nine verified two-flank records for P06-P14, is in `reports/holdout_02_codex_review_proposal_2026-12-04.md`. It is a proposal, not human sign-off.
- A hash-bound, pending human-review intake is in `reports/holdout_02_review_decision_intake_v1/`. Keep `decision_ledger.json` unchanged and use `response_template.json` as the response form. The opt-in validator is `scratch/validate_review_decision_intake.py`; it reports `PENDING_HUMAN_REVIEW` for all 14 current entries and never promotes readiness. Three focused tests and the full 379-test suite passed on 2026-12-05.

## Next work, in order

1. The read-only panel review and proposed dispositions are complete in `reports/holdout_02_codex_review_proposal_2026-12-04.md`. Treat SVGs and screenshots as generated review aids, not independent CAD ground truth.
2. Obtain the irreducible engineering visual or policy decisions identified in that proposal. Record the user's explicit choices against panel IDs in a response file based on `reports/holdout_02_review_decision_intake_v1/response_template.json`; validate it against the pinned ledger before changing any promotion rule. Do not infer approval from viewing a screenshot or from a passing test.
3. For authorized decisions, first implement and evaluate generic rules in a fresh read-only shadow output. Keep frozen baselines and source DXFs intact. Recheck provenance hashes, all 28 opening records, gap and primitive accounting, aperture interference, physical versus virtual endpoint incidence, truthful readiness labels, full tests, and ground-floor/Holdout-01 metric parity.
4. Only propose production promotion after the engineering decisions and independent gate audit agree. Report the remaining blockers plainly if they do not.

## Operating boundaries

- Never modify a DXF. Never access the alternate Plan 03 source. Never enable automatic correction, semantic integration, or production promotion without the user's explicit authority.
- Use the existing Antigravity conversation `8cea8e88-203b-4876-afc4-de6fd44e4d61` for focused continuation work when useful. Verify its outputs independently; an Antigravity claim or exit code alone is not a completed gate. Preserve completed workspace changes when retrying a clear network failure.
- Keep output versioned or in a fresh directory. Do not overwrite frozen artifacts. Use source SHA-256 and dependency hashes to bind every report to its inputs.
- Keep the user informed of meaningful changes. Stay concise during healthy runs, but report genuine manual decisions and verified completion gates.

## Resumption check

Before new work, inspect this file, the latest relevant output and manifests, the active Antigravity process/log state, and the authorization boundaries. If evidence has changed since this snapshot, update this file with the new verified state and date rather than assuming these counts still hold.
