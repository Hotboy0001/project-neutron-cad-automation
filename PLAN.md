# Project Neutron continuation plan

This repository contains the non-destructive CAD automation pipeline and the verified Holdout-02 shadow review state. Continue from the evidence below; do not restart the investigation or assume that a passing test means architectural approval.

## Current state

- Authorized Holdout-02 drawing: `input/holdout_plan_03.dxf`.
- Keep the alternate Plan 03 file sealed. Never modify any DXF.
- The production readiness gate is `REVIEW_REQUIRED`.
- Holdout-02 has 29 frozen base walls and a 35-wall read-only shadow network. The 28 frozen opening associations and 2 legacy provisional gaps are preserved.
- The generic opt-in two-flank exporter is `src/cad_automation/reporting/two_flank_aperture_shadow.py`, exposed as `python -m cad_automation export-two-flank-shadow`.
- Verified Holdout-02 output: `reports/holdout_02_two_flank_engine_evaluation_v2/`.
- That output contains 9 read-only evidence records: 7 verified unprotected two-flank windows and 2 independently corroborated legacy gaps. They do not promote a unique host, graph edge, physical attachment, or continuity through an aperture.
- Ground-floor and Holdout-01 benchmark runs admitted 0 openings and retained their frozen wall metrics.
- The full test suite last passed with 379 tests after the review-intake tooling was added.

## Next steps

1. Review `reports/holdout_02_manual_review_packet_v2/overview_review_map.svg`, `decision_sheet.md`, and panels `P01.svg` through `P14.svg`.
2. Use `reports/holdout_02_review_decision_intake_v1/response_template.json` to record explicit engineering decisions. Keep `decision_ledger.json` unchanged.
3. Validate any response file with `scratch/validate_review_decision_intake.py`. A complete response is only `COMPLETE_FOR_SHADOW_REVIEW`; it does not approve production readiness.
4. For an authorized policy change, implement a generic rule in a fresh shadow output. Preserve all frozen artifacts and source hashes.
5. Re-run provenance, opening-count, gap, primitive, aperture-interference, endpoint-incidence, benchmark-parity, and full-test checks.
6. Only consider production promotion after explicit engineering sign-off and an independent gate audit.

## Important files

- `AGENTS.md`: operating boundaries and verified project state.
- `reports/holdout_02_codex_review_proposal_2026-12-04.md`: conservative panel-by-panel proposal.
- `reports/holdout_02_review_decision_intake_v1/`: hash-bound pending decision form.
- `reports/holdout_02_two_flank_engine_evaluation_v2/`: verified opt-in shadow outputs.
- `src/cad_automation/`: production Python package.
- `tests/`: regression and synthetic tests.

## Safety rules

- Never access the alternate Plan 03 source.
- Never modify a DXF or silently rewrite frozen associations or gaps.
- Keep physical and virtual topology separate.
- Keep shadow evidence read-only and fail closed on missing or mismatched provenance.
- Do not enable automatic correction or semantic integration without explicit user authority.
