# Holdout-02 Manual Engineering Review Packet (`input/holdout_plan_03.dxf`)

> **Scope & Gate:** Strictly read-only manual review packet built from verified shadow artifacts under `reports/holdout_02_downstream_report_hardening_codex_verify/`. **Production readiness gate remains `REVIEW_REQUIRED`.** No DXF writes, no alternate Plan 03 access, no semantic synthesis, and no automatic promotion.

## 1. Visual Packet & Source Integrity Cross-Reference

- **Annotated Overview Map:** [`overview_review_map.svg`](file:///C:/Users/joema/CAD-Automation/reports/holdout_02_manual_review_packet/overview_review_map.svg)
- **Indexed Close-Up Multi-Panel Sheet (`P01`–`P14`):** [`closeups_multipanel.svg`](file:///C:/Users/joema/CAD-Automation/reports/holdout_02_manual_review_packet/closeups_multipanel.svg)
- **Machine-Readable Manifest & Handle Check:** [`manifest.json`](file:///C:/Users/joema/CAD-Automation/reports/holdout_02_manual_review_packet/manifest.json)
- **Authorized DXF (`input/holdout_plan_03.dxf`):** SHA-256 `9956A3BAF1EEACCAA6AF1ABF440117F59836CC4A81323687BA4C557D5B0C11F2`
- **Authoritative Contract (`reports/holdout_02_shadow_readiness_contract_codex_verify/verification.json`):** SHA-256 `7376E6C0AF14D7ADD3C4E2982DDF877999BA5DF4BC46A0F3ABE04447A580763B`
- **Verified Evidence Package (`downstream_evidence_package.json`):** SHA-256 `DD2FA4363F1EF54FC207E134718204AC3CA88BCB70B0EF2BE1BEAA4A0320E893`

## 2. Reconciled Physical vs. Virtual Accounting

| Metric | Reconciled Value | Status / Rule |
|---|---:|---|
| Walls / Physical Endpoints | `35` / `70` | `29` completed base + `5` Shadow R2 + `1` Shadow R3 (`E34`) |
| Physically Attached Endpoints | **`0/70`** | Unpromoted (`PHYSICAL` kept strictly separate from `VIRTUAL`) |
| Virtually Attached Endpoints | **`32/70`** | Tagged `VIRTUAL_ONLY`; `promoted_to_physical_attachment=False` |
| Virtual Junctions / Components | `21` (`11` `CORNER_L`, `10` `T_JUNCTION`) / `14` | Virtual graph edges only |
| Unattached Expected Ends | `33` (`32` opening + `1` `E33`) | Retained expected terminations |
| Unattached Uncertain Ends | **`5`** (`E16`, `E22`, `E20`, `E21`, `E35`) | Covered in `P01`–`P04` |
| Disputed Door Host / Collision | `1` (`OBJ-DOOR-GEOM-B286295C`) | `PROVISIONAL_HOST` on `2F50495F` (`score=0.51`, `margin=0.018`) (`P05`) |
| Verified Two-Flank Windows | `7` (`4` `AMBIGUOUS_HOST` + `3` cutoff `PROVISIONAL_HOST`) | `evidence_unique_host_wall_id=null`, `adds_graph_edge=False` (`P06`–`P12`) |
| Preserved Legacy Gaps / Baseline | `['GAP-EXP-018', 'GAP-EXP-025']` / `28` | Immutable baseline retained (`P13`–`P14`) |

## 3. Master Decision & Coordinate Cross-Reference Table (`P01`–`P14`)

| Panel | Subject & IDs | DXF Anchor (mm) | Source / Opening Handles | Nearby Walls | Physical vs Virtual Topology | Unverified / Rejected Hypothesis (Explicitly Labeled) | Exact Human Decision Needed |
|---|---|---|---|---|---|---|---|
| `P01` | E16, E22 | `(20544948.25, -392367.50)` | `FF`, `225`, `223`, `FC`, `14F`, `222`, `224` | 423565B4, 4181C0FB | 0/70 physically attached; 423565B4 START (20544948.25, -393292.0) & 4181C0FB END (20544948.25, -391443.0) unattached; 423565B4 END attached at VJ-NODE-008 (CORNER_L); 4181C0FB START attached at VJ-NODE-002 (CORNER_L); NO span synthesized across FF | **[REJECTED_PRIMITIVE_CONFLICT (56.5mm 53_MULLION FF vs 92/FC/222); REJECTED_PRIMITIVE_CONFLICT (56.0mm 53_MULLION FF vs 14F/224); REJECTED_GEOMETRIC_MISMATCH (147.0mm FF vs 152); REJECTED_GEOMETRIC_MISMATCH (206.5mm FF vs 1E2)]** | Confirm preserving unresolved status for E16/E22 rather than synthesizing a single-line span along unpaired 1849.0mm DXF line FF, or direct CAD source check for missing companion wall face. |
| `P02` | E20 | `(20542835.75, -390285.50)` | `7E`, `86`, `7F`, `300`, `173`, `18E`, `18F`, `190`, `D0` | 72889112 | 0/70 physically attached; 72889112 START (20542835.75, -390285.5) unattached (no cap on START); 72889112 END attached at VJ-NODE-001 (CORNER_L with E3266430 START); promoting E20 would trade VJ-NODE-001 L-corner for interior T-junction (32->31 virtual attachments) | **[UNVERIFIED / NOT PROMOTED: 1148.54mm shared-face continuation (86+7F caps 300/173; VJs 21 unchanged, virt attach 32->31, E3266430 -> T-junction)]** | Approve shared-face continuation policy (accepting endpoint-to-T-junction tradeoff along owned face 86 + unused face 7F bounded by caps 300/173) or keep strict primitive exclusivity & E20 unresolved. |
| `P03` | E21 | `(20544204.50, -393923.75)` | `DF`, `E1`, `E0`, `202`, `80`, `87`, `1F2`, `1F4`, `1F5` | BBE37633 | 0/70 physically attached; BBE37633 START (20544204.5, -393923.75) unattached without cap handle; BBE37633 END attached at VJ-NODE-008 (CORNER_L with 423565B4 END); START stops at east jamb of DOOR-9D7CB3FA (frames 1F2..201) with unassigned DF/E0/202 behind door & SW 80/87 | **[REJECTED_PRIMITIVE_CONFLICT (DF vs E0/E1/202 across DOOR-9D7CB3FA); REJECTED_PRIMITIVE_CONFLICT (SW vertical shared-chain conflict w/ 123E3377 & 72889112)]** | Decide behind-door wall framing policy (whether continuous face DF + stub E0/202 behind DOOR-9D7CB3FA and SW corner 80/87 represent structural partition vs door-zone termination). |
| `P04` | E35 | `(20547748.20, -388567.00)` | `D5`, `D7`, `C9`, `CD`, `CE`, `228`, `D6`, `24E`, `CA` | 6049A2A4 | 0/70 physically attached; 6049A2A4 START (20547748.2, -388567.0) unattached; 6049A2A4 END attached at VJ-NODE-020 (T_JUNCTION); START abuts unassigned 512.5mm face pair C9 & stubs CD/CE flanked by DOOR-A5A1281C (W) and DOOR-216C7A8A (E) | **[REJECTED_PRIMITIVE_CONFLICT (6712.5mm header C7..23B / CB..23A conflicting w/ E6C6E471); UNVERIFIED HYPOTHESIS: 512.5mm header pier C9 / CD+CE (caps 228/D6, 24E) converting E35 to T-junction between doors]** | Approve or reject short interior dual-door header promotion (C9 vs CD/CE, caps 228/D6 & 24E) between DOOR-A5A1281C and DOOR-216C7A8A vs keeping 6049A2A4 START unattached. |
| `P05` | OBJ-DOOR-GEOM-B286295C | `(20547548.25, -383541.50)` | `1D0`, `1DA`, `1DB`, `1E0`, `AA`, `AC`, `C1`, `C2`, `8F` | 2F50495F, 68DE941F, 782B091C, 6CABDE16 | 0/70 physically attached; E34 pier 2F50495F (637.5mm, AA/AC) added in Shadow R3 shifted B286295C from REJECTED_GEOMETRIC_MISMATCH to PROVISIONAL_HOST (score=0.51); 2F50495F START at VJ-NODE-010 (CORNER_L w/ 782B091C, returns C1/C2) & END at VJ-NODE-021 (T_JUNCTION w/ 6CABDE16, returns 90/8F); sibling bbox overlap w/ D0EB6D75 (3750.0 mm²) | **[REJECTED CORRIDOR (baseline/runner-up 68DE941F: normal dist 424.0mm, score 0.492, margin 0.018 vs 2F50495F 0.51)]** | Confirm whether DOOR-B286295C belongs to E34 pier 2F50495F or north corridor wall 68DE941F (or reject association), and resolve frame-envelope overlap dispute with sibling DOOR-D0EB6D75. |
| `P06` | OBJ-WINDOW-GEOM-10D7B59F | `(20542835.75, -381016.00)` | `160`, `161`, `162`, `79`, `7A`, `83`, `78`, `82`, `15D` | 35D1B693, 123E3377 | 0/70 physically attached; flank ends adjacent to OBJ-WINDOW-GEOM-10D7B59F remain expected protected opening boundaries (no wall/edge across aperture); evidence_unique_host_wall_id=null; adds_graph_edge=False; implies_wall_continuity_through_aperture=False; margin=0.000 | **[UNVERIFIED: Single unique host (orig=AMBIGUOUS_HOST/None, margin=0.000, overlap=4.0mm)]** | Select policy for OBJ-WINDOW-GEOM-10D7B59F: formalize non-owning two-flank gap bracketing (WALL-WALL-GEOM-35D1B693 + WALL-WALL-GEOM-123E3377) or adopt tie-break host rule without implying wall continuity. |
| `P07` | OBJ-WINDOW-GEOM-AFE6CD09 | `(20544495.50, -379073.25)` | `155`, `157`, `158`, `71`, `75`, `72`, `73`, `76`, `151` | EF5B561F, 354B21E2 | 0/70 physically attached; flank ends adjacent to OBJ-WINDOW-GEOM-AFE6CD09 remain expected protected opening boundaries (no wall/edge across aperture); evidence_unique_host_wall_id=null; adds_graph_edge=False; implies_wall_continuity_through_aperture=False; margin=0.000 | **[UNVERIFIED: Single unique host (orig=AMBIGUOUS_HOST/None, margin=0.000, overlap=0.0mm)]** | Select policy for OBJ-WINDOW-GEOM-AFE6CD09: formalize non-owning two-flank gap bracketing (WALL-WALL-GEOM-EF5B561F + WALL-WALL-GEOM-354B21E2) or adopt tie-break host rule without implying wall continuity. |
| `P08` | OBJ-WINDOW-GEOM-7952E1A3 | `(20547879.00, -379073.25)` | `159`, `15A`, `15B`, `72`, `73`, `76`, `74`, `77`, `153` | 354B21E2, 23602D5F | 0/70 physically attached; flank ends adjacent to OBJ-WINDOW-GEOM-7952E1A3 remain expected protected opening boundaries (no wall/edge across aperture); evidence_unique_host_wall_id=null; adds_graph_edge=False; implies_wall_continuity_through_aperture=False; margin=0.000 | **[UNVERIFIED: Single unique host (orig=AMBIGUOUS_HOST/None, margin=0.000, overlap=0.0mm)]** | Select policy for OBJ-WINDOW-GEOM-7952E1A3: formalize non-owning two-flank gap bracketing (WALL-WALL-GEOM-354B21E2 + WALL-WALL-GEOM-23602D5F) or adopt tie-break host rule without implying wall continuity. |
| `P09` | OBJ-WINDOW-GEOM-709122E9 | `(20549660.75, -383583.50)` | `197`, `198`, `199`, `32B`, `32C`, `9A`, `99`, `A1`, `A2` | 3A3FD284, 5C32BCF2 | 0/70 physically attached; flank ends adjacent to OBJ-WINDOW-GEOM-709122E9 remain expected protected opening boundaries (no wall/edge across aperture); evidence_unique_host_wall_id=null; adds_graph_edge=False; implies_wall_continuity_through_aperture=False; margin=0.002 | **[UNVERIFIED: Single unique host (orig=AMBIGUOUS_HOST/None, margin=0.002, overlap=4.0mm)]** | Select policy for OBJ-WINDOW-GEOM-709122E9: formalize non-owning two-flank gap bracketing (WALL-WALL-GEOM-3A3FD284 + WALL-WALL-GEOM-5C32BCF2) or adopt tie-break host rule without implying wall continuity. |
| `P10` | OBJ-WINDOW-GEOM-F5C2DE6F | `(20549660.75, -391655.50)` | `182`, `183`, `184`, `9E`, `A7`, `9D`, `A5`, `A6`, `176` | 2E745B7D, 887C937C | 0/70 physically attached; flank ends adjacent to OBJ-WINDOW-GEOM-F5C2DE6F remain expected protected opening boundaries (no wall/edge across aperture); evidence_unique_host_wall_id=null; adds_graph_edge=False; implies_wall_continuity_through_aperture=False; margin=0.001 | **[UNVERIFIED: Single unique host (orig=PROVISIONAL_HOST/WALL-WALL-GEOM-887C937C, margin=0.001, overlap=4.0mm); UNVERIFIED BIAS: Legacy single host WALL-WALL-GEOM-887C937C driven by 600mm offset cutoff (598mm vs 602mm)]** | Select policy for OBJ-WINDOW-GEOM-F5C2DE6F: formalize non-owning two-flank gap bracketing (WALL-WALL-GEOM-2E745B7D + WALL-WALL-GEOM-887C937C) or adopt tie-break host rule without implying wall continuity. |
| `P11` | OBJ-WINDOW-GEOM-05E20792 | `(20549660.75, -385528.50)` | `188`, `189`, `18A`, `9B`, `A3`, `32B`, `32C`, `9A`, `16E` | F923B338, 3A3FD284 | 0/70 physically attached; flank ends adjacent to OBJ-WINDOW-GEOM-05E20792 remain expected protected opening boundaries (no wall/edge across aperture); evidence_unique_host_wall_id=null; adds_graph_edge=False; implies_wall_continuity_through_aperture=False; margin=0.001 | **[UNVERIFIED: Single unique host (orig=PROVISIONAL_HOST/WALL-WALL-GEOM-3A3FD284, margin=0.001, overlap=4.0mm); UNVERIFIED BIAS: Legacy single host WALL-WALL-GEOM-3A3FD284 driven by 600mm offset cutoff (598mm vs 602mm)]** | Select policy for OBJ-WINDOW-GEOM-05E20792: formalize non-owning two-flank gap bracketing (WALL-WALL-GEOM-F923B338 + WALL-WALL-GEOM-3A3FD284) or adopt tie-break host rule without implying wall continuity. |
| `P12` | OBJ-WINDOW-GEOM-851A3F7D | `(20549660.75, -381016.00)` | `163`, `164`, `165`, `99`, `A1`, `A2`, `98`, `A0`, `15F` | 5C32BCF2, C4BFABDA | 0/70 physically attached; flank ends adjacent to OBJ-WINDOW-GEOM-851A3F7D remain expected protected opening boundaries (no wall/edge across aperture); evidence_unique_host_wall_id=null; adds_graph_edge=False; implies_wall_continuity_through_aperture=False; margin=0.001 | **[UNVERIFIED: Single unique host (orig=PROVISIONAL_HOST/WALL-WALL-GEOM-C4BFABDA, margin=0.001, overlap=4.0mm); UNVERIFIED BIAS: Legacy single host WALL-WALL-GEOM-C4BFABDA driven by 600mm offset cutoff (598mm vs 602mm)]** | Select policy for OBJ-WINDOW-GEOM-851A3F7D: formalize non-owning two-flank gap bracketing (WALL-WALL-GEOM-5C32BCF2 + WALL-WALL-GEOM-C4BFABDA) or adopt tie-break host rule without implying wall continuity. |
| `P13` | GAP-EXP-018, OBJ-WINDOW-GEOM-B29710D2 | `(20549660.80, -393760.00)` | `17F`, `180`, `181`, `9E`, `A7`, `9F`, `A8`, `177`, `178` | 2E745B7D, 39E5BDC6 | 0/70 physically attached; flank ends remain protected opening boundaries; Preserved read-only as GAP-EXP-018 (PROVISIONAL_GAP); flanks WALL-WALL-GEOM-2E745B7D & WALL-WALL-GEOM-39E5BDC6; unique host & gap-synthesis policy pending | **[LEGACY PROVISIONAL_GAP (orig host=WALL-WALL-GEOM-2E745B7D, status=PROVISIONAL_HOST, preserved read-only — NO synthesized wall span)]** | Decide whether to confirm/unify GAP-EXP-018 (OBJ-WINDOW-GEOM-B29710D2) with the shadow two-flank gap model or keep legacy PROVISIONAL_HOST (WALL-WALL-GEOM-2E745B7D). |
| `P14` | GAP-EXP-025, OBJ-WINDOW-GEOM-E9B1A295 | `(20549660.80, -387351.00)` | `185`, `186`, `187`, `9C`, `A4`, `9B`, `A3`, `170`, `16F` | E559F80D, F923B338 | 0/70 physically attached; flank ends remain protected opening boundaries; Preserved read-only as GAP-EXP-025 (PROVISIONAL_GAP); flanks WALL-WALL-GEOM-E559F80D & WALL-WALL-GEOM-F923B338; unique host & gap-synthesis policy pending | **[LEGACY PROVISIONAL_GAP (orig host=WALL-WALL-GEOM-F923B338, status=PROVISIONAL_HOST, preserved read-only — NO synthesized wall span)]** | Decide whether to confirm/unify GAP-EXP-025 (OBJ-WINDOW-GEOM-E9B1A295) with the shadow two-flank gap model or keep legacy PROVISIONAL_HOST (WALL-WALL-GEOM-F923B338). |

## 4. Item-by-Item Engineering Review Sheets

### P01 — E16 & E22: 423565B4 START / 4181C0FB END across unpaired FF
- **Category:** `UNCERTAIN_ENDPOINTS` | **DXF Close-Up Box (mm):** `X=[20544550.00, 20545350.00]`, `Y=[-394100.00, -390650.00]` | **Anchor:** `(20544948.25, -392367.50)`
- **Wall Assemblies Shown:** `WALL-WALL-GEOM-423565B4`, `WALL-WALL-GEOM-4181C0FB`, `WALL-WALL-GEOM-BBE37633`, `WALL-WALL-GEOM-E3266430`
- **Opening Bounds:** `OBJ-DOOR-GEOM-9D7CB3FA` bbox `[20543289.5, -394730.0, 20544204.5, -393980.0]`; `OBJ-WINDOW-GEOM-B87BE43E` bbox `[20542779.5, -392306.5, 20542892.0, -391102.5]`
- **DXF Primitive Handles:** Key=`FF`, `225`, `223`, `FC`, `14F`, `222`, `224`; All visible in panel=`14F`, `222`, `223`, `224`, `225`, `92`, `D0`, `D3`, `DF`, `E1`, `FC`, `FF`
- **Physical vs. Virtual Topology:** 0/70 physically attached; 423565B4 START (20544948.25, -393292.0) & 4181C0FB END (20544948.25, -391443.0) unattached. 423565B4 END attached at VJ-NODE-008 (CORNER_L); 4181C0FB START attached at VJ-NODE-002 (CORNER_L); NO span synthesized across FF.
  - `E16`: `WALL-WALL-GEOM-423565B4 START` at `[20544948.25, -393292.0]`, cap `['225']`, disposition `PRESERVED_UNSUPPORTED_SPAN`
  - `E22`: `WALL-WALL-GEOM-4181C0FB END` at `[20544948.25, -391443.0]`, cap `['223']`, disposition `PRESERVED_UNSUPPORTED_SPAN`
- **Rejected Proposals & Unverified Hypotheses (Not Promoted):**
  - `PROP-WALL-0040` — *REJECTED_PRIMITIVE_CONFLICT (56.5mm 53_MULLION FF vs 92/FC/222)*
  - `PROP-WALL-0058` — *REJECTED_PRIMITIVE_CONFLICT (56.0mm 53_MULLION FF vs 14F/224)*
  - `PROP-WALL-0134` — *REJECTED_GEOMETRIC_MISMATCH (147.0mm FF vs 152)*
  - `PROP-WALL-0135` — *REJECTED_GEOMETRIC_MISMATCH (206.5mm FF vs 1E2)*
- **Decision Required:** Confirm preserving unresolved status for E16/E22 rather than synthesizing a single-line span along unpaired 1849.0mm DXF line FF, or direct CAD source check for missing companion wall face.

### P02 — E20: 72889112 START vs unassigned parallel face 7F (1148.5mm)
- **Category:** `UNCERTAIN_ENDPOINT` | **DXF Close-Up Box (mm):** `X=[20542550.00, 20543400.00]`, `Y=[-391500.00, -389450.00]` | **Anchor:** `(20542835.75, -390285.50)`
- **Wall Assemblies Shown:** `WALL-WALL-GEOM-72889112`, `WALL-WALL-GEOM-E3266430`, `WALL-WALL-GEOM-E6C6E471`
- **Opening Bounds:** `OBJ-WINDOW-GEOM-4FA42B65` bbox `[20542779.5, -389958.0, 20542892.0, -389354.0]`; `OBJ-WINDOW-GEOM-B87BE43E` bbox `[20542779.5, -392306.5, 20542892.0, -391102.5]`
- **DXF Primitive Handles:** Key=`7E`, `86`, `7F`, `300`, `173`, `18E`, `18F`, `190`, `D0`, `D3`; All visible in panel=`173`, `17C`, `17D`, `17E`, `18E`, `18F`, `190`, `300`, `7E`, `7F`, `86`, `D0`, `D3`
- **Physical vs. Virtual Topology:** 0/70 physically attached; 72889112 START (20542835.75, -390285.5) unattached (no cap on START). 72889112 END attached at VJ-NODE-001 (CORNER_L with E3266430 START); promoting E20 would trade VJ-NODE-001 L-corner for interior T-junction (32->31 virtual attachments).
- **Rejected Proposals & Unverified Hypotheses (Not Promoted):**
  - `E20-SHARED-FACE-TRIAL` — *UNVERIFIED / NOT PROMOTED: 1148.54mm shared-face continuation (86+7F caps 300/173; VJs 21 unchanged, virt attach 32->31, E3266430 -> T-junction)*
- **Decision Required:** Approve shared-face continuation policy (accepting endpoint-to-T-junction tradeoff along owned face 86 + unused face 7F bounded by caps 300/173) or keep strict primitive exclusivity & E20 unresolved.

### P03 — E21: BBE37633 START behind DOOR-9D7CB3FA & SW corner 80/87
- **Category:** `UNCERTAIN_ENDPOINT` | **DXF Close-Up Box (mm):** `X=[20542650.00, 20545100.00]`, `Y=[-394850.00, -393200.00]` | **Anchor:** `(20544204.50, -393923.75)`
- **Wall Assemblies Shown:** `WALL-WALL-GEOM-BBE37633`, `WALL-WALL-GEOM-423565B4`
- **Opening Bounds:** `OBJ-DOOR-GEOM-9D7CB3FA` bbox `[20543289.5, -394730.0, 20544204.5, -393980.0]`
- **DXF Primitive Handles:** Key=`DF`, `E1`, `E0`, `202`, `80`, `87`, `1F2`, `1F4`, `1F5`, `1FC`, `1FD`; All visible in panel=`14F`, `171`, `191`, `192`, `193`, `1F2`, `1F3`, `1F4`, `1F5`, `1F6`, `1F7`, `1F8`, `1F9`, `1FA`, `1FB`, `1FC`, `1FD`, `1FE`, `1FF`, `200`, `201`, `202`, `203`, `221`, `225`, `28D`, `80`, `81`, `87`, `DF`, `E0`, `E1`, `FC`, `FD`, `FF`
- **Physical vs. Virtual Topology:** 0/70 physically attached; BBE37633 START (20544204.5, -393923.75) unattached without cap handle. BBE37633 END attached at VJ-NODE-008 (CORNER_L with 423565B4 END); START stops at east jamb of DOOR-9D7CB3FA (frames 1F2..201) with unassigned DF/E0/202 behind door & SW 80/87.
- **Rejected Proposals & Unverified Hypotheses (Not Promoted):**
  - `PROP-WALL-0123` — *REJECTED_PRIMITIVE_CONFLICT (DF vs E0/E1/202 across DOOR-9D7CB3FA)*
  - `PROP-WALL-0002` — *REJECTED_PRIMITIVE_CONFLICT (SW vertical shared-chain conflict w/ 123E3377 & 72889112)*
- **Decision Required:** Decide behind-door wall framing policy (whether continuous face DF + stub E0/202 behind DOOR-9D7CB3FA and SW corner 80/87 represent structural partition vs door-zone termination).

### P04 — E35: 6049A2A4 START & dual-door short header C9/CD/CE
- **Category:** `UNCERTAIN_ENDPOINT` | **DXF Close-Up Box (mm):** `X=[20546500.00, 20549050.00]`, `Y=[-389450.00, -387600.00]` | **Anchor:** `(20547748.20, -388567.00)`
- **Wall Assemblies Shown:** `WALL-WALL-GEOM-6049A2A4`, `WALL-WALL-GEOM-FBF175A4`, `WALL-WALL-GEOM-E6C6E471`
- **Opening Bounds:** `OBJ-DOOR-GEOM-A5A1281C` bbox `[20546592.0, -388567.0, 20547492.0, -387652.0]`; `OBJ-DOOR-GEOM-216C7A8A` bbox `[20548004.5, -389369.0, 20548754.5, -388454.5]`
- **DXF Primitive Handles:** Key=`D5`, `D7`, `C9`, `CD`, `CE`, `228`, `D6`, `24E`, `CA`, `CF`; All visible in panel=`227`, `228`, `229`, `22A`, `22B`, `22C`, `22D`, `22E`, `22F`, `230`, `231`, `232`, `233`, `234`, `235`, `236`, `237`, `238`, `239`, `23A`, `23B`, `23C`, `23D`, `23E`, `23F`, `240`, `241`, `242`, `243`, `244`, `245`, `246`, `247`, `248`, `249`, `24A`, `24B`, `24C`, `24D`, `24E`, `29C`, `C5`, `C9`, `CA`, `CD`, `CE`, `CF`, `D5`, `D6`, `D7`
- **Physical vs. Virtual Topology:** 0/70 physically attached; 6049A2A4 START (20547748.2, -388567.0) unattached. 6049A2A4 END attached at VJ-NODE-020 (T_JUNCTION); START abuts unassigned 512.5mm face pair C9 & stubs CD/CE flanked by DOOR-A5A1281C (W) and DOOR-216C7A8A (E).
- **Rejected Proposals & Unverified Hypotheses (Not Promoted):**
  - `PROP-WALL-0090` — *REJECTED_PRIMITIVE_CONFLICT (6712.5mm header C7..23B / CB..23A conflicting w/ E6C6E471)*
  - `UNVERIFIED-E35-T` — *UNVERIFIED HYPOTHESIS: 512.5mm header pier C9 / CD+CE (caps 228/D6, 24E) converting E35 to T-junction between doors*
- **Decision Required:** Approve or reject short interior dual-door header promotion (C9 vs CD/CE, caps 228/D6 & 24E) between DOOR-A5A1281C and DOOR-216C7A8A vs keeping 6049A2A4 START unattached.

### P05 — DOOR-B286295C: PROVISIONAL_HOST on E34 pier 2F50495F & D0EB6D75 overlap
- **Category:** `DISPUTED_DOOR` | **DXF Close-Up Box (mm):** `X=[20546450.00, 20548650.00]`, `Y=[-384550.00, -382650.00]` | **Anchor:** `(20547548.25, -383541.50)`
- **Wall Assemblies Shown:** `WALL-WALL-GEOM-2F50495F`, `WALL-WALL-GEOM-68DE941F`, `WALL-WALL-GEOM-782B091C`, `WALL-WALL-GEOM-6CABDE16`, `WALL-WALL-GEOM-DE475995`
- **Opening Bounds:** `OBJ-DOOR-GEOM-B286295C` bbox `[20547492.0, -383592.0, 20548407.0, -382842.0]`; `OBJ-DOOR-GEOM-D0EB6D75` bbox `[20546504.5, -383704.5, 20547497.0, -382789.5]`
- **DXF Primitive Handles:** Key=`1D0`, `1DA`, `1DB`, `1E0`, `AA`, `AC`, `C1`, `C2`, `8F`, `90`, `8B`, `8E`, `1C0`, `1C9`; All visible in panel=`1BB`, `1BC`, `1BD`, `1BE`, `1C0`, `1C1`, `1C2`, `1C3`, `1C4`, `1C5`, `1C6`, `1C7`, `1C8`, `1C9`, `1CA`, `1CB`, `1CC`, `1CD`, `1CE`, `1CF`, `1D0`, `1D1`, `1D2`, `1D3`, `1D4`, `1D5`, `1D6`, `1D7`, `1D8`, `1D9`, `1DA`, `1DB`, `1DC`, `1DD`, `1DE`, `1DF`, `1E0`, `29D`, `8B`, `8E`, `8F`, `90`, `91`, `AA`, `AB`, `AC`, `C1`, `C2`, `C5`
- **Physical vs. Virtual Topology:** 0/70 physically attached; E34 pier 2F50495F (637.5mm, AA/AC) added in Shadow R3 shifted B286295C from REJECTED_GEOMETRIC_MISMATCH to PROVISIONAL_HOST (score=0.51). 2F50495F START at VJ-NODE-010 (CORNER_L w/ 782B091C, returns C1/C2) & END at VJ-NODE-021 (T_JUNCTION w/ 6CABDE16, returns 90/8F); sibling bbox overlap w/ D0EB6D75 (3750.0 mm²).
- **Rejected Proposals & Unverified Hypotheses (Not Promoted):**
  - `B286295C-ALT-68DE941F` — *REJECTED CORRIDOR (baseline/runner-up 68DE941F: normal dist 424.0mm, score 0.492, margin 0.018 vs 2F50495F 0.51)*
- **Decision Required:** Confirm whether DOOR-B286295C belongs to E34 pier 2F50495F or north corridor wall 68DE941F (or reject association), and resolve frame-envelope overlap dispute with sibling DOOR-D0EB6D75.

### P06 — WIN-10D7B59F (1204mm): 35D1B693 vs 123E3377 [AMBIGUOUS_HOST]
- **Category:** `TWO_FLANK_WINDOW_AMBIGUOUS_HOST` | **DXF Close-Up Box (mm):** `X=[20542129.50, 20543542.00]`, `Y=[-382518.00, -379514.00]` | **Anchor:** `(20542835.75, -381016.00)`
- **Wall Assemblies Shown:** `WALL-WALL-GEOM-35D1B693`, `WALL-WALL-GEOM-123E3377`
- **Opening Bounds:** `OBJ-WINDOW-GEOM-10D7B59F` bbox `[20542779.5, -381618.0, 20542892.0, -380414.0]`
- **DXF Primitive Handles:** Key=`160`, `161`, `162`, `79`, `7A`, `83`, `78`, `82`, `15D`, `15C`; All visible in panel=`15C`, `15D`, `160`, `161`, `162`, `78`, `79`, `82`, `83`
- **Physical vs. Virtual Topology:** 0/70 physically attached; flank ends adjacent to OBJ-WINDOW-GEOM-10D7B59F remain expected protected opening boundaries (no wall/edge across aperture). evidence_unique_host_wall_id=null; adds_graph_edge=False; implies_wall_continuity_through_aperture=False; margin=0.000.
  - **Two-Flank Evidence Metrics:** `aperture_width=1204.0mm`, `orig=AMBIGUOUS_HOST/None`, `margin=0.000`, `before=WALL-WALL-GEOM-35D1B693` (caps `['15D']`), `after=WALL-WALL-GEOM-123E3377` (caps `['15C']`), `max_interior_overlap=4.0mm`.
- **Rejected Proposals & Unverified Hypotheses (Not Promoted):**
  - `OBJ-WINDOW-GEOM-10D7B59F-NO-UNIQUE-HOST` — *UNVERIFIED: Single unique host (orig=AMBIGUOUS_HOST/None, margin=0.000, overlap=4.0mm)*
- **Decision Required:** Select policy for OBJ-WINDOW-GEOM-10D7B59F: formalize non-owning two-flank gap bracketing (WALL-WALL-GEOM-35D1B693 + WALL-WALL-GEOM-123E3377) or adopt tie-break host rule without implying wall continuity.

### P07 — WIN-AFE6CD09 (1200mm): EF5B561F vs 354B21E2 [AMBIGUOUS_HOST]
- **Category:** `TWO_FLANK_WINDOW_AMBIGUOUS_HOST` | **DXF Close-Up Box (mm):** `X=[20542995.50, 20545995.50]`, `Y=[-379779.50, -378367.00]` | **Anchor:** `(20544495.50, -379073.25)`
- **Wall Assemblies Shown:** `WALL-WALL-GEOM-EF5B561F`, `WALL-WALL-GEOM-354B21E2`
- **Opening Bounds:** `OBJ-WINDOW-GEOM-AFE6CD09` bbox `[20543895.5, -379129.5, 20545095.5, -379017.0]`
- **DXF Primitive Handles:** Key=`155`, `157`, `158`, `71`, `75`, `72`, `73`, `76`, `151`, `152`; All visible in panel=`151`, `152`, `155`, `157`, `158`, `71`, `72`, `75`, `76`
- **Physical vs. Virtual Topology:** 0/70 physically attached; flank ends adjacent to OBJ-WINDOW-GEOM-AFE6CD09 remain expected protected opening boundaries (no wall/edge across aperture). evidence_unique_host_wall_id=null; adds_graph_edge=False; implies_wall_continuity_through_aperture=False; margin=0.000.
  - **Two-Flank Evidence Metrics:** `aperture_width=1200.0mm`, `orig=AMBIGUOUS_HOST/None`, `margin=0.000`, `before=WALL-WALL-GEOM-EF5B561F` (caps `['151']`), `after=WALL-WALL-GEOM-354B21E2` (caps `['152']`), `max_interior_overlap=0.0mm`.
- **Rejected Proposals & Unverified Hypotheses (Not Promoted):**
  - `OBJ-WINDOW-GEOM-AFE6CD09-NO-UNIQUE-HOST` — *UNVERIFIED: Single unique host (orig=AMBIGUOUS_HOST/None, margin=0.000, overlap=0.0mm)*
- **Decision Required:** Select policy for OBJ-WINDOW-GEOM-AFE6CD09: formalize non-owning two-flank gap bracketing (WALL-WALL-GEOM-EF5B561F + WALL-WALL-GEOM-354B21E2) or adopt tie-break host rule without implying wall continuity.

### P08 — WIN-7952E1A3 (1200mm): 354B21E2 vs 23602D5F [AMBIGUOUS_HOST]
- **Category:** `TWO_FLANK_WINDOW_AMBIGUOUS_HOST` | **DXF Close-Up Box (mm):** `X=[20546379.00, 20549379.00]`, `Y=[-379779.50, -378367.00]` | **Anchor:** `(20547879.00, -379073.25)`
- **Wall Assemblies Shown:** `WALL-WALL-GEOM-354B21E2`, `WALL-WALL-GEOM-23602D5F`
- **Opening Bounds:** `OBJ-WINDOW-GEOM-7952E1A3` bbox `[20547279.0, -379129.5, 20548479.0, -379017.0]`
- **DXF Primitive Handles:** Key=`159`, `15A`, `15B`, `72`, `73`, `76`, `74`, `77`, `153`, `154`; All visible in panel=`153`, `154`, `159`, `15A`, `15B`, `73`, `74`, `76`, `77`
- **Physical vs. Virtual Topology:** 0/70 physically attached; flank ends adjacent to OBJ-WINDOW-GEOM-7952E1A3 remain expected protected opening boundaries (no wall/edge across aperture). evidence_unique_host_wall_id=null; adds_graph_edge=False; implies_wall_continuity_through_aperture=False; margin=0.000.
  - **Two-Flank Evidence Metrics:** `aperture_width=1200.0mm`, `orig=AMBIGUOUS_HOST/None`, `margin=0.000`, `before=WALL-WALL-GEOM-354B21E2` (caps `['153']`), `after=WALL-WALL-GEOM-23602D5F` (caps `['154']`), `max_interior_overlap=0.0mm`.
- **Rejected Proposals & Unverified Hypotheses (Not Promoted):**
  - `OBJ-WINDOW-GEOM-7952E1A3-NO-UNIQUE-HOST` — *UNVERIFIED: Single unique host (orig=AMBIGUOUS_HOST/None, margin=0.000, overlap=0.0mm)*
- **Decision Required:** Select policy for OBJ-WINDOW-GEOM-7952E1A3: formalize non-owning two-flank gap bracketing (WALL-WALL-GEOM-354B21E2 + WALL-WALL-GEOM-23602D5F) or adopt tie-break host rule without implying wall continuity.

### P09 — WIN-709122E9 (604mm): 3A3FD284 vs 5C32BCF2 [AMBIGUOUS_HOST]
- **Category:** `TWO_FLANK_WINDOW_AMBIGUOUS_HOST` | **DXF Close-Up Box (mm):** `X=[20548954.50, 20550367.00]`, `Y=[-384785.50, -382381.50]` | **Anchor:** `(20549660.75, -383583.50)`
- **Wall Assemblies Shown:** `WALL-WALL-GEOM-3A3FD284`, `WALL-WALL-GEOM-5C32BCF2`
- **Opening Bounds:** `OBJ-WINDOW-GEOM-709122E9` bbox `[20549604.5, -383885.5, 20549717.0, -383281.5]`
- **DXF Primitive Handles:** Key=`197`, `198`, `199`, `32B`, `32C`, `9A`, `99`, `A1`, `A2`, `168`, `167`; All visible in panel=`167`, `168`, `197`, `198`, `199`, `32B`, `32C`, `8B`, `8E`, `90`, `91`, `99`, `9A`, `A1`, `A2`
- **Physical vs. Virtual Topology:** 0/70 physically attached; flank ends adjacent to OBJ-WINDOW-GEOM-709122E9 remain expected protected opening boundaries (no wall/edge across aperture). evidence_unique_host_wall_id=null; adds_graph_edge=False; implies_wall_continuity_through_aperture=False; margin=0.002.
  - **Two-Flank Evidence Metrics:** `aperture_width=604.0mm`, `orig=AMBIGUOUS_HOST/None`, `margin=0.002`, `before=WALL-WALL-GEOM-3A3FD284` (caps `['168']`), `after=WALL-WALL-GEOM-5C32BCF2` (caps `['167']`), `max_interior_overlap=4.0mm`.
- **Rejected Proposals & Unverified Hypotheses (Not Promoted):**
  - `OBJ-WINDOW-GEOM-709122E9-NO-UNIQUE-HOST` — *UNVERIFIED: Single unique host (orig=AMBIGUOUS_HOST/None, margin=0.002, overlap=4.0mm)*
- **Decision Required:** Select policy for OBJ-WINDOW-GEOM-709122E9: formalize non-owning two-flank gap bracketing (WALL-WALL-GEOM-3A3FD284 + WALL-WALL-GEOM-5C32BCF2) or adopt tie-break host rule without implying wall continuity.

### P10 — WIN-F5C2DE6F (1204mm): 2E745B7D vs 887C937C [PROVISIONAL_HOST]
- **Category:** `TWO_FLANK_WINDOW_PROVISIONAL_CUTOFF_ARTIFACT` | **DXF Close-Up Box (mm):** `X=[20548954.50, 20550367.00]`, `Y=[-393157.50, -390153.50]` | **Anchor:** `(20549660.75, -391655.50)`
- **Wall Assemblies Shown:** `WALL-WALL-GEOM-2E745B7D`, `WALL-WALL-GEOM-887C937C`
- **Opening Bounds:** `OBJ-WINDOW-GEOM-F5C2DE6F` bbox `[20549604.5, -392257.5, 20549717.0, -391053.5]`
- **DXF Primitive Handles:** Key=`182`, `183`, `184`, `9E`, `A7`, `9D`, `A5`, `A6`, `176`, `175`; All visible in panel=`175`, `176`, `182`, `183`, `184`, `9D`, `9E`, `A6`, `A7`, `D4`
- **Physical vs. Virtual Topology:** 0/70 physically attached; flank ends adjacent to OBJ-WINDOW-GEOM-F5C2DE6F remain expected protected opening boundaries (no wall/edge across aperture). evidence_unique_host_wall_id=null; adds_graph_edge=False; implies_wall_continuity_through_aperture=False; margin=0.001.
  - **Two-Flank Evidence Metrics:** `aperture_width=1204.0mm`, `orig=PROVISIONAL_HOST/WALL-WALL-GEOM-887C937C`, `margin=0.001`, `before=WALL-WALL-GEOM-2E745B7D` (caps `['176']`), `after=WALL-WALL-GEOM-887C937C` (caps `['175']`), `max_interior_overlap=4.0mm`.
- **Rejected Proposals & Unverified Hypotheses (Not Promoted):**
  - `OBJ-WINDOW-GEOM-F5C2DE6F-NO-UNIQUE-HOST` — *UNVERIFIED: Single unique host (orig=PROVISIONAL_HOST/WALL-WALL-GEOM-887C937C, margin=0.001, overlap=4.0mm)*
  - `OBJ-WINDOW-GEOM-F5C2DE6F-600MM-CUTOFF-BIAS` — *UNVERIFIED BIAS: Legacy single host WALL-WALL-GEOM-887C937C driven by 600mm offset cutoff (598mm vs 602mm)*
- **Decision Required:** Select policy for OBJ-WINDOW-GEOM-F5C2DE6F: formalize non-owning two-flank gap bracketing (WALL-WALL-GEOM-2E745B7D + WALL-WALL-GEOM-887C937C) or adopt tie-break host rule without implying wall continuity.

### P11 — WIN-05E20792 (1204mm): F923B338 vs 3A3FD284 [PROVISIONAL_HOST]
- **Category:** `TWO_FLANK_WINDOW_PROVISIONAL_CUTOFF_ARTIFACT` | **DXF Close-Up Box (mm):** `X=[20548954.50, 20550367.00]`, `Y=[-387030.50, -384026.50]` | **Anchor:** `(20549660.75, -385528.50)`
- **Wall Assemblies Shown:** `WALL-WALL-GEOM-F923B338`, `WALL-WALL-GEOM-3A3FD284`
- **Opening Bounds:** `OBJ-WINDOW-GEOM-05E20792` bbox `[20549604.5, -386130.5, 20549717.0, -384926.5]`
- **DXF Primitive Handles:** Key=`188`, `189`, `18A`, `9B`, `A3`, `32B`, `32C`, `9A`, `16E`, `16D`; All visible in panel=`16D`, `16E`, `16F`, `185`, `186`, `187`, `188`, `189`, `18A`, `32B`, `32C`, `90`, `91`, `9A`, `9B`, `A3`
- **Physical vs. Virtual Topology:** 0/70 physically attached; flank ends adjacent to OBJ-WINDOW-GEOM-05E20792 remain expected protected opening boundaries (no wall/edge across aperture). evidence_unique_host_wall_id=null; adds_graph_edge=False; implies_wall_continuity_through_aperture=False; margin=0.001.
  - **Two-Flank Evidence Metrics:** `aperture_width=1204.0mm`, `orig=PROVISIONAL_HOST/WALL-WALL-GEOM-3A3FD284`, `margin=0.001`, `before=WALL-WALL-GEOM-F923B338` (caps `['16E']`), `after=WALL-WALL-GEOM-3A3FD284` (caps `['16D']`), `max_interior_overlap=4.0mm`.
- **Rejected Proposals & Unverified Hypotheses (Not Promoted):**
  - `OBJ-WINDOW-GEOM-05E20792-NO-UNIQUE-HOST` — *UNVERIFIED: Single unique host (orig=PROVISIONAL_HOST/WALL-WALL-GEOM-3A3FD284, margin=0.001, overlap=4.0mm)*
  - `OBJ-WINDOW-GEOM-05E20792-600MM-CUTOFF-BIAS` — *UNVERIFIED BIAS: Legacy single host WALL-WALL-GEOM-3A3FD284 driven by 600mm offset cutoff (598mm vs 602mm)*
- **Decision Required:** Select policy for OBJ-WINDOW-GEOM-05E20792: formalize non-owning two-flank gap bracketing (WALL-WALL-GEOM-F923B338 + WALL-WALL-GEOM-3A3FD284) or adopt tie-break host rule without implying wall continuity.

### P12 — WIN-851A3F7D (1204mm): 5C32BCF2 vs C4BFABDA [PROVISIONAL_HOST]
- **Category:** `TWO_FLANK_WINDOW_PROVISIONAL_CUTOFF_ARTIFACT` | **DXF Close-Up Box (mm):** `X=[20548954.50, 20550367.00]`, `Y=[-382518.00, -379514.00]` | **Anchor:** `(20549660.75, -381016.00)`
- **Wall Assemblies Shown:** `WALL-WALL-GEOM-5C32BCF2`, `WALL-WALL-GEOM-C4BFABDA`
- **Opening Bounds:** `OBJ-WINDOW-GEOM-851A3F7D` bbox `[20549604.5, -381618.0, 20549717.0, -380414.0]`
- **DXF Primitive Handles:** Key=`163`, `164`, `165`, `99`, `A1`, `A2`, `98`, `A0`, `15F`, `15E`; All visible in panel=`15E`, `15F`, `163`, `164`, `165`, `98`, `99`, `A0`, `A1`
- **Physical vs. Virtual Topology:** 0/70 physically attached; flank ends adjacent to OBJ-WINDOW-GEOM-851A3F7D remain expected protected opening boundaries (no wall/edge across aperture). evidence_unique_host_wall_id=null; adds_graph_edge=False; implies_wall_continuity_through_aperture=False; margin=0.001.
  - **Two-Flank Evidence Metrics:** `aperture_width=1204.0mm`, `orig=PROVISIONAL_HOST/WALL-WALL-GEOM-C4BFABDA`, `margin=0.001`, `before=WALL-WALL-GEOM-5C32BCF2` (caps `['15F']`), `after=WALL-WALL-GEOM-C4BFABDA` (caps `['15E']`), `max_interior_overlap=4.0mm`.
- **Rejected Proposals & Unverified Hypotheses (Not Promoted):**
  - `OBJ-WINDOW-GEOM-851A3F7D-NO-UNIQUE-HOST` — *UNVERIFIED: Single unique host (orig=PROVISIONAL_HOST/WALL-WALL-GEOM-C4BFABDA, margin=0.001, overlap=4.0mm)*
  - `OBJ-WINDOW-GEOM-851A3F7D-600MM-CUTOFF-BIAS` — *UNVERIFIED BIAS: Legacy single host WALL-WALL-GEOM-C4BFABDA driven by 600mm offset cutoff (598mm vs 602mm)*
- **Decision Required:** Select policy for OBJ-WINDOW-GEOM-851A3F7D: formalize non-owning two-flank gap bracketing (WALL-WALL-GEOM-5C32BCF2 + WALL-WALL-GEOM-C4BFABDA) or adopt tie-break host rule without implying wall continuity.

### P13 — GAP-EXP-018 (WIN-B29710D2, 1204mm): 2E745B7D vs 39E5BDC6
- **Category:** `LEGACY_PROVISIONAL_GAP` | **DXF Close-Up Box (mm):** `X=[20548954.50, 20550367.00]`, `Y=[-395312.00, -392208.00]` | **Anchor:** `(20549660.80, -393760.00)`
- **Wall Assemblies Shown:** `WALL-WALL-GEOM-2E745B7D`, `WALL-WALL-GEOM-39E5BDC6`
- **Opening Bounds:** `OBJ-WINDOW-GEOM-B29710D2` bbox `[20549604.5, -394362.0, 20549717.0, -393158.0]`
- **DXF Primitive Handles:** Key=`17F`, `180`, `181`, `9E`, `A7`, `9F`, `A8`, `177`, `178`; All visible in panel=`176`, `177`, `178`, `17F`, `180`, `181`, `182`, `183`, `184`, `1B7`, `1B8`, `1B9`, `1BA`, `9E`, `9F`, `A7`, `A8`, `DB`, `DE`
- **Physical vs. Virtual Topology:** 0/70 physically attached; flank ends remain protected opening boundaries. Preserved read-only as GAP-EXP-018 (PROVISIONAL_GAP); flanks WALL-WALL-GEOM-2E745B7D & WALL-WALL-GEOM-39E5BDC6; unique host & gap-synthesis policy pending.
  - **Legacy Gap Record:** `GAP-EXP-018` (`PROVISIONAL_GAP`, `1204.0mm`), legacy `host_wall_assembly_id=WALL-WALL-GEOM-2E745B7D`, original score=`0.751`, margin=`0.001`.
- **Rejected Proposals & Unverified Hypotheses (Not Promoted):**
  - `GAP-EXP-018-PRESERVED-PROVISIONAL` — *LEGACY PROVISIONAL_GAP (orig host=WALL-WALL-GEOM-2E745B7D, status=PROVISIONAL_HOST, preserved read-only — NO synthesized wall span)*
- **Decision Required:** Decide whether to confirm/unify GAP-EXP-018 (OBJ-WINDOW-GEOM-B29710D2) with the shadow two-flank gap model or keep legacy PROVISIONAL_HOST (WALL-WALL-GEOM-2E745B7D).

### P14 — GAP-EXP-025 (WIN-E9B1A295, 1204mm): E559F80D vs F923B338
- **Category:** `LEGACY_PROVISIONAL_GAP` | **DXF Close-Up Box (mm):** `X=[20548954.50, 20550367.00]`, `Y=[-388903.00, -385799.00]` | **Anchor:** `(20549660.80, -387351.00)`
- **Wall Assemblies Shown:** `WALL-WALL-GEOM-E559F80D`, `WALL-WALL-GEOM-F923B338`
- **Opening Bounds:** `OBJ-WINDOW-GEOM-E9B1A295` bbox `[20549604.5, -387953.0, 20549717.0, -386749.0]`
- **DXF Primitive Handles:** Key=`185`, `186`, `187`, `9C`, `A4`, `9B`, `A3`, `170`, `16F`; All visible in panel=`16E`, `16F`, `170`, `185`, `186`, `187`, `188`, `189`, `18A`, `32D`, `9B`, `9C`, `A3`, `A4`, `CA`, `CF`
- **Physical vs. Virtual Topology:** 0/70 physically attached; flank ends remain protected opening boundaries. Preserved read-only as GAP-EXP-025 (PROVISIONAL_GAP); flanks WALL-WALL-GEOM-E559F80D & WALL-WALL-GEOM-F923B338; unique host & gap-synthesis policy pending.
  - **Legacy Gap Record:** `GAP-EXP-025` (`PROVISIONAL_GAP`, `1204.0mm`), legacy `host_wall_assembly_id=WALL-WALL-GEOM-F923B338`, original score=`0.751`, margin=`0.001`.
- **Rejected Proposals & Unverified Hypotheses (Not Promoted):**
  - `GAP-EXP-025-PRESERVED-PROVISIONAL` — *LEGACY PROVISIONAL_GAP (orig host=WALL-WALL-GEOM-F923B338, status=PROVISIONAL_HOST, preserved read-only — NO synthesized wall span)*
- **Decision Required:** Decide whether to confirm/unify GAP-EXP-025 (OBJ-WINDOW-GEOM-E9B1A295) with the shadow two-flank gap model or keep legacy PROVISIONAL_HOST (WALL-WALL-GEOM-F923B338).

## 5. Cross-Cutting Gate Decisions (`REVIEW_REQUIRED` -> Production Promotion)
1. Confirm disposition on each of the **5 uncertain endpoints** (`E16`/`E22` unpaired `FF`, `E20` shared-face `86`/`7F`, `E21` behind-door `DF`/`E0` & SW `80`/`87`, `E35` dual-door header `C9`/`CD`/`CE`).
2. Confirm whether `OBJ-DOOR-GEOM-B286295C` stays associated to E34 pier `WALL-WALL-GEOM-2F50495F`, moves to corridor `68DE941F`, or remains rejected, and resolve the frame-envelope overlap with `OBJ-DOOR-GEOM-D0EB6D75`.
3. Decide downstream schema/policy across the **7 verified two-flank windows** + **2 preserved legacy gaps (`GAP-EXP-018`, `GAP-EXP-025`)**: non-owning two-flank gap evidence vs explicit tie-break single host vs cutoff removal.
4. Approve physical-to-virtual junction promotion criteria (`0/70` physical vs `32/70` virtual across `21` VJs / `14` components) before any downstream CAD/IFC/graph synthesis.
