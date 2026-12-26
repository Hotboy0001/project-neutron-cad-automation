# Holdout-02 engineering review proposal

Status: **PROPOSED — human engineering decision pending**. Production gate: **`REVIEW_REQUIRED`**. This is a read-only disposition proposal and changes no DXF, association, gap, wall, or readiness artifact.

## Evidence checked

- Authorized `input/holdout_plan_03.dxf` SHA-256: `9956A3BAF1EEACCAA6AF1ABF440117F59836CC4A81323687BA4C557D5B0C11F2`.
- `reports/holdout_02_manual_review_packet_v2/manifest.json` covers P01-P14, reports 411 depicted source handles with none missing, and binds the read-only shadow review map to its source.
- Direct read-only DXF handle inspection confirmed the key line and arc entities for P01-P05. The P06-P14 recommendations were cross-checked with `reports/holdout_02_two_flank_engine_evaluation_v2/two_flank_aperture_shadow.json`: 9 distinct records, 7 unprotected windows, 2 corroborated legacy gaps, distinct flanks, independent jamb caps, and no promoted unique host, graph edge, physical attachment, or continuity.
- The underlying shadow aperture audit reports zero new wall crossings and zero improper overlaps. This supports keeping the evidence in shadow mode; it is not an architectural sign-off.

## Proposed dispositions

| Panel | Source observation | Proposed disposition | Decision still needed |
| --- | --- | --- | --- |
| P01 (E16, E22) | Handle `FF` is a single 1,849 mm line. The proposed wall pairings conflict with already assigned primitives or mismatch wall spacing. | Keep both endpoints unresolved; do not synthesize a single-face wall span. | Confirm whether the source drawing has a missing companion wall face or intentionally uses single-line notation here. |
| P02 (E20) | `86` and `7F` form 1,148.5 mm parallel faces capped by `300` and `173`, but the proposed continuation shares an assigned face and would change a virtual corner into a T-junction. E20 has no independent cap at its start. | Keep E20 unresolved under the current primitive-exclusivity rule. Retain the shared-face idea as an unverified hypothesis. | Decide whether shared-face ownership is allowed for this wall notation and whether the topology tradeoff is acceptable. |
| P03 (E21) | `DF` crosses the door zone while `E0`, `E1`, and `202` form competing behind-door segments; `80` and `87` add a shared-chain conflict. | Keep E21 unresolved; do not promote a wall through the door. | Determine from the architectural intent whether this is a structural partition behind the door or a door-zone termination. |
| P04 (E35) | `C9` is a 512.5 mm header face with `CD`/`CE` stubs and 112.5 mm end caps; the competing long header conflicts with assigned geometry. | Keep E35 start unresolved and retain the short header as an unverified local hypothesis. | Decide whether the short segment between the two doors is a wall pier/header that should join E35. |
| P05 (door B286295C) | The R3 `AA`/`AC` pier has paired faces and returns. It supports a provisional host more closely than north corridor wall `68DE941F`, but the door frame overlaps sibling D0EB6D75. | Retain the R3 pier association as provisional shadow evidence; do not confirm a unique production host. | Resolve the door/frame overlap and intended host in the source drawing. |
| P06-P09 (four windows) | Each aperture has two distinct flanks and independent CAD jamb caps; the old host scores are tied or nearly tied. | Keep the verified **non-owning two-flank** shadow evidence. Do not choose a single host or create a wall edge across the window. | Approve a generic non-owning two-flank representation before any production use. |
| P10-P12 (three windows) | Each has two flanks and jamb caps. Prior provisional single-host choices hinge on a 600 mm cutoff (598 mm versus 602 mm), not a clear geometric owner. | Keep the verified non-owning two-flank shadow evidence; do not promote the cutoff-selected host. | Same policy decision as P06-P09. |
| P13-P14 (GAP-EXP-018, GAP-EXP-025) | Both legacy provisional gaps have independently corroborated two-flank and jamb evidence. The original gap records and their provisional hosts remain intact. | Preserve both original provisional gaps; attach the new evidence only as read-only corroboration. Do not synthesize a wall span or silently rewrite the host. | Decide whether a future generic gap model should unify these with the non-owning two-flank representation. |

## Next gate

Record explicit engineering dispositions for P01-P05 and the non-owning window/gap policy for P06-P14. Then evaluate any approved generic rule in a fresh shadow output and independently recheck the 28 frozen opening records, preserved gaps, source hashes, primitive balance, full-network aperture interference, physical versus virtual endpoint accounting, full tests, and ground-floor/Holdout-01 baseline parity. Keep `REVIEW_REQUIRED` unless a separate production gate is actually satisfied.
