# Holdout-02 decision intake

All 14 entries in `response_template.json` are intentionally pending. The `decision_ledger.json` binds each panel to the authorized drawing, review packet, two-flank evidence, proposal, and panel SVG hash. It lists the allowed responses. Keep that ledger unchanged; copy the response template to a new file when recording review answers.

Use `reports/holdout_02_manual_review_packet_v2/overview_review_map.svg` and P01-P14 with `reports/holdout_02_codex_review_proposal_2026-12-04.md`. For each panel, choose one allowed response, explain the reason, and enter the reviewer name and UTC time. The reviewer field is self-reported, not authenticated. `OTHER_WITH_MARKUP` also needs a reference to an annotated source drawing or screenshot. A response does not change a wall, association, DXF, or production readiness.

From the CAD-Automation root, validate a response file with:

```powershell
.venv\Scripts\python.exe scratch\validate_review_decision_intake.py --root . --ledger reports\holdout_02_review_decision_intake_v1\decision_ledger.json --responses reports\holdout_02_review_decision_intake_v1\response_template.json --dxf input\holdout_plan_03.dxf --expected-dxf-sha256 9956A3BAF1EEACCAA6AF1ABF440117F59836CC4A81323687BA4C557D5B0C11F2 --packet-manifest reports\holdout_02_manual_review_packet_v2\manifest.json
```

The untouched template reports `PENDING_HUMAN_REVIEW`. Invalid provenance, altered panel evidence, missing reasons, or unsupported choices report `INVALID`. Even a fully answered file only reports `COMPLETE_FOR_SHADOW_REVIEW`; the production gate stays `REVIEW_REQUIRED`. Any decision that could alter geometry or policy needs a fresh shadow evaluation and independent audit.
