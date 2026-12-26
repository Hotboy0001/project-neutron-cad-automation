# Holdout-02 Non-Owning Two-Flank Aperture Shadow Contract (`9` Distinct Windows)

> **Scope & Gate:** Opt-in read-only shadow evidence contract only. **`shadow_unique_host_wall_id = null`**, **`adds_graph_edge = false`**, **`continuity_through_aperture = false`**, **`production_readiness_gate = REVIEW_REQUIRED`**. Frozen associations (`28`), legacy provisional gaps (`GAP-EXP-018`, `GAP-EXP-025`), network walls (`35`), DXF, `src/`, and `tests/` remain unchanged.

## 1. Reconciled Counts & Integrity

- **Distinct Two-Flank Records (`9/9`):** `7` `VERIFIED_SHADOW_TWO_FLANK_WINDOW` (`P06`–`P12`) + `2` `LEGACY_PROVISIONAL_GAP_CORROBORATED_TWO_FLANK` (`P13` `GAP-EXP-018`, `P14` `GAP-EXP-025`); excluded=`0`.
- **No Double-Counting / No Promotion:** Legacy single-host `PROVISIONAL_HOST` attribution is preserved strictly in `original_association` and `original_gap`; shadow `shadow_unique_host_wall_id` is `null` across all `9` records.
- **Topology & Interference Baseline Unchanged:** `35` walls / `70` physical endpoints (`0` attached) / `32` virtual attachments / `21` VJs / `14` components; aperture interference = `PASSED_ZERO_NEW_WALL_INTERFERENCE` (`0` crossings, `0` improper overlaps).

## 2. Reconciled 9-Window Two-Flank Evidence Table (`P06`–`P14`)

| Panel | Opening ID | Evidence Tier | Width (mm) | Source Handles | Before Flank (Handles / Caps) | After Flank (Handles / Caps) | Overlap (mm) | Original Status / Host (Unchanged) | Legacy Gap | Shadow Unique Host |
|---|---|---|---:|---|---|---|---:|---|---|---|
| `P06` | `OBJ-WINDOW-GEOM-10D7B59F` | `VERIFIED_SHADOW_TWO_FLANK_WINDOW` | `1204.0` | `160,161,162` | `35D1B693` (`79,7A,83` / `15D`) | `123E3377` (`78,82` / `15C`) | `4.0` | `AMBIGUOUS_HOST` (`None`) | `None` | `null` |
| `P07` | `OBJ-WINDOW-GEOM-AFE6CD09` | `VERIFIED_SHADOW_TWO_FLANK_WINDOW` | `1200.0` | `155,157,158` | `EF5B561F` (`71,75` / `151`) | `354B21E2` (`72,73,76` / `152`) | `0.0` | `AMBIGUOUS_HOST` (`None`) | `None` | `null` |
| `P08` | `OBJ-WINDOW-GEOM-7952E1A3` | `VERIFIED_SHADOW_TWO_FLANK_WINDOW` | `1200.0` | `159,15A,15B` | `354B21E2` (`72,73,76` / `153`) | `23602D5F` (`74,77` / `154`) | `0.0` | `AMBIGUOUS_HOST` (`None`) | `None` | `null` |
| `P09` | `OBJ-WINDOW-GEOM-709122E9` | `VERIFIED_SHADOW_TWO_FLANK_WINDOW` | `604.0` | `197,198,199` | `3A3FD284` (`32B,32C,9A` / `168`) | `5C32BCF2` (`99,A1,A2` / `167`) | `4.0` | `AMBIGUOUS_HOST` (`None`) | `None` | `null` |
| `P10` | `OBJ-WINDOW-GEOM-F5C2DE6F` | `VERIFIED_SHADOW_TWO_FLANK_WINDOW` | `1204.0` | `182,183,184` | `2E745B7D` (`9E,A7` / `176`) | `887C937C` (`9D,A5,A6` / `175`) | `4.0` | `PROVISIONAL_HOST` (`WALL-WALL-GEOM-887C937C`) | `None` | `null` |
| `P11` | `OBJ-WINDOW-GEOM-05E20792` | `VERIFIED_SHADOW_TWO_FLANK_WINDOW` | `1204.0` | `188,189,18A` | `F923B338` (`9B,A3` / `16E`) | `3A3FD284` (`32B,32C,9A` / `16D`) | `4.0` | `PROVISIONAL_HOST` (`WALL-WALL-GEOM-3A3FD284`) | `None` | `null` |
| `P12` | `OBJ-WINDOW-GEOM-851A3F7D` | `VERIFIED_SHADOW_TWO_FLANK_WINDOW` | `1204.0` | `163,164,165` | `5C32BCF2` (`99,A1,A2` / `15F`) | `C4BFABDA` (`98,A0` / `15E`) | `4.0` | `PROVISIONAL_HOST` (`WALL-WALL-GEOM-C4BFABDA`) | `None` | `null` |
| `P13` | `OBJ-WINDOW-GEOM-B29710D2` | `LEGACY_PROVISIONAL_GAP_CORROBORATED_TWO_FLANK` | `1204.0` | `17F,180,181` | `39E5BDC6` (`9F,A8` / `178`) | `2E745B7D` (`9E,A7` / `177`) | `4.0` | `PROVISIONAL_HOST` (`WALL-WALL-GEOM-2E745B7D`) | `GAP-EXP-018` (`PROVISIONAL_GAP`) | `null` |
| `P14` | `OBJ-WINDOW-GEOM-E9B1A295` | `LEGACY_PROVISIONAL_GAP_CORROBORATED_TWO_FLANK` | `1204.0` | `185,186,187` | `E559F80D` (`9C,A4` / `170`) | `F923B338` (`9B,A3` / `16F`) | `4.0` | `PROVISIONAL_HOST` (`WALL-WALL-GEOM-F923B338`) | `GAP-EXP-025` (`PROVISIONAL_GAP`) | `null` |
