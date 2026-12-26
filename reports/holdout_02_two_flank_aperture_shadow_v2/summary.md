# Holdout-02 Two-Flank Aperture Shadow Contract v2 (Strict Stage Provenance)

> **Scope & Gate:** Opt-in read-only shadow evidence contract (`v1` preserved untouched). **`shadow_unique_host_wall_id = null`**, **`adds_graph_edge = false`**, **`continuity_through_aperture = false`**, **`production_readiness_gate = REVIEW_REQUIRED`**. Frozen pre-completion and shadow-stage associations are reported side by side without relabeling.

## 1. Stage Provenance & Integrity

- **Frozen Pre-Completion Baseline (`28` immutable records):** [`reports/holdout_plan_03_opening_wall_associations.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_plan_03_opening_wall_associations.json) (`SHA-256: D37B2B13CD66488CA0CFEBF1BCA3F28ADB3BF0833F2A507A5DE69A23B4423334`).
- **Shadow R1+R2+R3 Stage:** Verified against [`reports/holdout_02_shadow_readiness_contract_codex_verify/verification.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_02_shadow_readiness_contract_codex_verify/verification.json) (`SHA-256: 7376E6C0AF14D7ADD3C4E2982DDF877999BA5DF4BC46A0F3ABE04447A580763B`) and [`downstream_evidence_package.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_02_downstream_report_hardening_codex_verify/downstream_evidence_package.json) (`SHA-256: DD2FA4363F1EF54FC207E134718204AC3CA88BCB70B0EF2BE1BEAA4A0320E893`, which serialized `existing_post_completion_association_status` under `read_only_original_association`), and evaluated for the two legacy gaps directly on the 35-wall shadow network.
- **Distinct Two-Flank Records (`9/9`):** `7` `VERIFIED_SHADOW_TWO_FLANK_WINDOW` (`P06`–`P12`) + `2` `LEGACY_PROVISIONAL_GAP_CORROBORATED_TWO_FLANK` (`P13` `GAP-EXP-018`, `P14` `GAP-EXP-025`); `6` records changed status/host between frozen pre-completion and shadow R1+R2+R3.
- **Stage-Falsification Self-Check:** Passed (`6/6` tampered records rejected by fail-closed provenance guard).
- **Network & Interference Unchanged:** `35` walls / `70` physical ends (`0` attached) / `32` virtual attachments / `21` VJs / `14` components; aperture audit = `PASSED_ZERO_NEW_WALL_INTERFERENCE` (`0` crossings, `0` overlaps).

## 2. Two-Stage Reconciliation Table (`P06`–`P14`)

| Panel | Opening ID | Evidence Tier | Flanks (Before / After) | Frozen Pre-Completion (`oa`) | Shadow Stage (`R1+R2+R3`) | Stage Diff? | Legacy Gap | Shadow Unique Host |
|---|---|---|---|---|---|---|---|---|
| `P06` | `OBJ-WINDOW-GEOM-10D7B59F` | `VERIFIED_SHADOW_TWO_FLANK_WINDOW` | `35D1B693` (`15D`) / `123E3377` (`15C`) | `PROVISIONAL_HOST / WALL-WALL-GEOM-123E3377` | `AMBIGUOUS_HOST / None` | **CHANGED** | — *(none)* | `null` |
| `P07` | `OBJ-WINDOW-GEOM-AFE6CD09` | `VERIFIED_SHADOW_TWO_FLANK_WINDOW` | `EF5B561F` (`151`) / `354B21E2` (`152`) | `PROVISIONAL_HOST / WALL-WALL-GEOM-EF5B561F` | `AMBIGUOUS_HOST / None` | **CHANGED** | — *(none)* | `null` |
| `P08` | `OBJ-WINDOW-GEOM-7952E1A3` | `VERIFIED_SHADOW_TWO_FLANK_WINDOW` | `354B21E2` (`153`) / `23602D5F` (`154`) | `PROVISIONAL_HOST / WALL-WALL-GEOM-23602D5F` | `AMBIGUOUS_HOST / None` | **CHANGED** | — *(none)* | `null` |
| `P09` | `OBJ-WINDOW-GEOM-709122E9` | `VERIFIED_SHADOW_TWO_FLANK_WINDOW` | `3A3FD284` (`168`) / `5C32BCF2` (`167`) | `UNHOSTED_NETWORK_COVERAGE / None` | `AMBIGUOUS_HOST / None` | **CHANGED** | — *(none)* | `null` |
| `P10` | `OBJ-WINDOW-GEOM-F5C2DE6F` | `VERIFIED_SHADOW_TWO_FLANK_WINDOW` | `2E745B7D` (`176`) / `887C937C` (`175`) | `REJECTED_GEOMETRIC_MISMATCH / None` | `PROVISIONAL_HOST / WALL-WALL-GEOM-887C937C` | **CHANGED** | — *(none)* | `null` |
| `P11` | `OBJ-WINDOW-GEOM-05E20792` | `VERIFIED_SHADOW_TWO_FLANK_WINDOW` | `F923B338` (`16E`) / `3A3FD284` (`16D`) | `REJECTED_GEOMETRIC_MISMATCH / None` | `PROVISIONAL_HOST / WALL-WALL-GEOM-3A3FD284` | **CHANGED** | — *(none)* | `null` |
| `P12` | `OBJ-WINDOW-GEOM-851A3F7D` | `VERIFIED_SHADOW_TWO_FLANK_WINDOW` | `5C32BCF2` (`15F`) / `C4BFABDA` (`15E`) | `PROVISIONAL_HOST / WALL-WALL-GEOM-C4BFABDA` | `PROVISIONAL_HOST / WALL-WALL-GEOM-C4BFABDA` | UNCHANGED | — *(none)* | `null` |
| `P13` | `OBJ-WINDOW-GEOM-B29710D2` | `LEGACY_PROVISIONAL_GAP_CORROBORATED_TWO_FLANK` | `39E5BDC6` (`178`) / `2E745B7D` (`177`) | `PROVISIONAL_HOST / WALL-WALL-GEOM-2E745B7D` | `PROVISIONAL_HOST / WALL-WALL-GEOM-2E745B7D` *(derived shadow eval)* | UNCHANGED | `GAP-EXP-018` (`PROVISIONAL_GAP`) | `null` |
| `P14` | `OBJ-WINDOW-GEOM-E9B1A295` | `LEGACY_PROVISIONAL_GAP_CORROBORATED_TWO_FLANK` | `E559F80D` (`170`) / `F923B338` (`16F`) | `PROVISIONAL_HOST / WALL-WALL-GEOM-F923B338` | `PROVISIONAL_HOST / WALL-WALL-GEOM-F923B338` *(derived shadow eval)* | UNCHANGED | `GAP-EXP-025` (`PROVISIONAL_GAP`) | `null` |
