# Downstream Evidence Reporting Package

> **Scope & Gate:** Opt-in read-only downstream reporting only. Production readiness gate remains `REVIEW_REQUIRED`; default CLI outputs, ordinary validation, semantic synthesis, inference, DXFs, and frozen baselines are untouched.

## 1. Accounting Summary (Physical vs. Virtual Kept Strictly Separate)

| Category | Verified Value | Status / Constraint |
|---|---:|---|
| Walls / Physical Endpoints | 35 / 70 | Complete disjoint partition |
| Physically Attached Endpoints | **0/70** | Unpromoted (`PHYSICAL` kept separate) |
| Virtually Attached Endpoints | **32/70** | Tagged `VIRTUAL_ONLY` |
| Virtual Junctions / Components | **21** (`11` L, `10` T) / **14** | `promoted_to_physical_attachment=False` |
| Unattached Expected Ends | **33** (`32` opening bounds + `1` intentional) | Expected terminations |
| Unattached Uncertain Ends | **5** | Residual uncertainties (`REVIEW_REQUIRED`) |
| Verified Two-Flank Openings | **7** | `unique_host=null`, `adds_edge=False`, `continuity=False` |
| Preserved Legacy Gaps / 28 Baseline | `['GAP-EXP-018', 'GAP-EXP-025']` / `28` | Read-only unchanged |

## 2. Verified Two-Flank Opening Evidence (`7` Records, `evidence_unique_host_wall_id = null`)

| Opening ID | Width (mm) | Read-Only Original Assoc / Host | Before Flank (Handles / Caps) | After Flank (Handles / Caps) | Overlap (mm) | Margin |
|---|---:|---|---|---|---|---:|
| `OBJ-WINDOW-GEOM-10D7B59F` | 1204.0 | `AMBIGUOUS_HOST` (`None`) | `WALL-WALL-GEOM-35D1B693` (['79', '7A', '83'] / ['15D']) | `WALL-WALL-GEOM-123E3377` (['78', '82'] / ['15C']) | 4.0 | 0.0 |
| `OBJ-WINDOW-GEOM-F5C2DE6F` | 1204.0 | `PROVISIONAL_HOST` (`WALL-WALL-GEOM-887C937C`) | `WALL-WALL-GEOM-2E745B7D` (['9E', 'A7'] / ['176']) | `WALL-WALL-GEOM-887C937C` (['9D', 'A5', 'A6'] / ['175']) | 4.0 | 0.001 |
| `OBJ-WINDOW-GEOM-05E20792` | 1204.0 | `PROVISIONAL_HOST` (`WALL-WALL-GEOM-3A3FD284`) | `WALL-WALL-GEOM-F923B338` (['9B', 'A3'] / ['16E']) | `WALL-WALL-GEOM-3A3FD284` (['32B', '32C', '9A'] / ['16D']) | 4.0 | 0.001 |
| `OBJ-WINDOW-GEOM-851A3F7D` | 1204.0 | `PROVISIONAL_HOST` (`WALL-WALL-GEOM-C4BFABDA`) | `WALL-WALL-GEOM-5C32BCF2` (['99', 'A1', 'A2'] / ['15F']) | `WALL-WALL-GEOM-C4BFABDA` (['98', 'A0'] / ['15E']) | 4.0 | 0.001 |
| `OBJ-WINDOW-GEOM-AFE6CD09` | 1200.0 | `AMBIGUOUS_HOST` (`None`) | `WALL-WALL-GEOM-EF5B561F` (['71', '75'] / ['151']) | `WALL-WALL-GEOM-354B21E2` (['72', '73', '76'] / ['152']) | 0.0 | 0.0 |
| `OBJ-WINDOW-GEOM-7952E1A3` | 1200.0 | `AMBIGUOUS_HOST` (`None`) | `WALL-WALL-GEOM-354B21E2` (['72', '73', '76'] / ['153']) | `WALL-WALL-GEOM-23602D5F` (['74', '77'] / ['154']) | 0.0 | 0.0 |
| `OBJ-WINDOW-GEOM-709122E9` | 604.0 | `AMBIGUOUS_HOST` (`None`) | `WALL-WALL-GEOM-3A3FD284` (['32B', '32C', '9A'] / ['168']) | `WALL-WALL-GEOM-5C32BCF2` (['99', 'A1', 'A2'] / ['167']) | 4.0 | 0.002 |

## 3. Verified Source & Binding SHA-256 References

- **Authoritative Contract (`reports/holdout_02_shadow_readiness_contract_codex_verify/verification.json`):** `7376E6C0AF14D7ADD3C4E2982DDF877999BA5DF4BC46A0F3ABE04447A580763B`
- `input/holdout_plan_03.dxf`: `9956A3BAF1EEACCAA6AF1ABF440117F59836CC4A81323687BA4C557D5B0C11F2`
- `reports/holdout_plan_03_wall_network_completion.json`: `97269B9563C3D92840273D86EE314A9097554192DEE8488366A4073D4AFC5CD4`
- `reports/holdout_plan_03_opening_clusters.json`: `FB0CD2F5A52FF9EDD7A5BDEDBF5BD4F0065D19CCE44E5E1FA5ED0A9C331B5A0F`
- `reports/holdout_plan_03_opening_wall_associations.json`: `D37B2B13CD66488CA0CFEBF1BCA3F28ADB3BF0833F2A507A5DE69A23B4423334`
- `reports/holdout_02_window_gate_fix_codex_verify/holdout_plan_03_shadow_comparison.json`: `A2BECE1A0AC7DC18A3B98791A02CC609316A1717150D6B7C41BFED3AC4C9AEA4`
- `reports/holdout_02_residual_readiness/verification.json`: `34573D8F7580C64D59044BDA0D3D88E25A57926BFC2C92C11B8FB6130235A433`
- `reports/holdout_02_residual_readiness/summary.md`: `054497E9C8C3F438E3E5D77BE1CAF33CB1CB527C7EC7EE70377DF36192C529F4`
- `reports/holdout_02_residual_readiness/e20_shadow_sensitivity.md`: `DEB4040B869C896615603FD055C7F9BF837274A2BF9E4C634986FC51826B4C12`
- `input/favour_ground_floor.dxf`: `7F50533552A8D90A2A2C20265A395664ED44A7D34FB939B17FF8E03C713F2CBD`
- `reports/favour_ground_floor_wall_network_completion.json`: `88733AFC7926C3A4A4B899110ED028FBD00DBB75945FA375D78D1FF0B16E8EC3`
- `reports/favour_ground_floor_opening_clusters.json`: `41F5C7E85097CE9E2927ED5040B1F0BF4E4CA3C9232A0B847DE5CAC738518080`
- `input/holdout_plan_02.dxf`: `C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486`
- `reports/holdout_plan_02_wall_network_completion.json`: `9D5D6FACA2B451DB520ED507A5DA0FBE20AF4256AC3FBD1585CE045538EBA93F`
- `reports/holdout_plan_02_opening_clusters.json`: `2F7331B6E11DEE977235887DBA484A56D2A75AC1E054FC977DDD6F15BF2FDA60`

## 4. Remaining Blockers (`REVIEW_REQUIRED` Unchanged)

- Overall Holdout-02 downstream structural readiness (REVIEW_REQUIRED; production gate unchanged).
- Host-selection vs gap-synthesis policy across co-equal two-flank window piers (4 AMBIGUOUS_HOST + 3 cutoff-affected PROVISIONAL_HOST F5C2DE6F/05E20792/851A3F7D + legacy GAP-EXP-018/025).
- No-promotion of E20 (86/7F shared-face extent vs T-junction tradeoff), E21 (behind-door DF/E0 & SW LWPOLYLINE corner), E35 (dual-door header C9/CD/CE), and disputed door B286295C.
- Physical-to-virtual promotion criteria (0/70 physical connections currently).

## 5. Repeatable Invocation

```text
cad_automation export-downstream-evidence --contract-json reports/holdout_02_shadow_readiness_contract_codex_verify/verification.json --output-dir reports/holdout_02_downstream_evidence_report_codex_verify --expected-contract-sha256 7376E6C0AF14D7ADD3C4E2982DDF877999BA5DF4BC46A0F3ABE04447A580763B
```
