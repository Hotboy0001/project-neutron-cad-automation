# Holdout-02 endpoint topology review

Scope: Phase 1.5E3D2 / E3D2R2, shadow mode. The review uses the authorized `input/holdout_plan_03.dxf`, the frozen completion result, the endpoint incidence audit and the opening cluster apertures.

**Decision: `REVIEW_REQUIRED` for downstream synthesis.** The shadow geometry gate passed. The physical endpoint count remains 35 unresolved out of 58. The 15 virtual connected components include five isolated walls.

- **4 preserved gap flanks:** E03/E15 bracket GAP-EXP-018. E10/E19 bracket GAP-EXP-025. Retain these as aperture boundaries in the review. They remain unresolved physical junctions under the incidence metric.
- **10 other aperture contacts:** E02, E06, E08, E09, E11–E14, E17 and E18 are within 5 mm of the detector’s aperture segment. Their gap statuses are six review, two ambiguous and two rejected. Contact alone supplies no approval to bridge or promote these openings.
- **21 other endpoints:** These lack the same direct aperture contact. Prioritize E16/E22 and E26, then inspect the perimeter interruptions and remaining isolated ends.

## Priority checks

1. **E16/E22, interior break.** DXF handle `FF` runs along the inferred wall axis between these endpoints for 1,849.0 mm. Handles `223` and `225` are 112.5 mm transverse caps at its ends. Review the meaning of this single-line span and look for independent wall-face evidence before considering a wall assembly.
2. **E26, possible near-junction.** Its nearest completed wall is `6CABDE16`, at 79.5 mm point-to-segment distance. This measurement alone does not establish a valid intersection or aperture-safe junction. Inspect actual face contact and the approach direction.
3. **Isolated walls.** `2E745B7D` and `F923B338` each have a preserved gap at one end and another detected aperture at the other. `91D75C47` and `91D0A883` each have one direct aperture contact and one offset end. `68DE941F` has neither direct contact. Review that component first among the isolated walls.

## Endpoint index

Distances are in millimetres. Wall and opening identifiers are suffixes of the full JSON IDs. Nearest-wall distance excludes the endpoint’s own wall. The aperture distance uses the opening-cluster segment and the status belongs to that nearest opening’s gap record.

| Marker | Wall / end | Disposition | Nearest other wall / mm | Nearest aperture / mm | Gap status |
|---|---|---|---|---|---|
| E01 | E6C6E471 / END | Open topology review | 732AF5C2 / 1007.8 | 69B6B179 / 52.5 | REJECTED_INVALID_GEOMETRY |
| E02 | 2E745B7D / START | Aperture contact | 39E5BDC6 / 2104.5 | F5C2DE6F / 0.0 | REJECTED_INVALID_GEOMETRY |
| E03 | 2E745B7D / END | Preserved gap flank (GAP-EXP-018) | 39E5BDC6 / 1200.0 | B29710D2 / 0.0 | PROVISIONAL_GAP |
| E04 | FBF175A4 / START | Open topology review | E559F80D / 908.0 | 216C7A8A / 176.0 | REVIEW_GAP |
| E05 | 91D75C47 / START | Open topology review | FA351FBF / 1931.0 | 6264E427 / 175.9 | REVIEW_GAP |
| E06 | 91D75C47 / END | Aperture contact | FA351FBF / 1200.0 | 581C2A07 / 0.0 | AMBIGUOUS_GAP |
| E07 | 91D0A883 / START | Open topology review | C20F0932 / 2112.5 | 27DC1DCA / 52.9 | REJECTED_INVALID_GEOMETRY |
| E08 | 91D0A883 / END | Aperture contact | E6C6E471 / 1869.1 | A0C09B7C / 0.0 | REVIEW_GAP |
| E09 | F923B338 / START | Aperture contact | 6CABDE16 / 1733.2 | 05E20792 / 0.0 | REJECTED_INVALID_GEOMETRY |
| E10 | F923B338 / END | Preserved gap flank (GAP-EXP-025) | E559F80D / 1200.0 | E9B1A295 / 0.0 | PROVISIONAL_GAP |
| E11 | 123E3377 / END | Aperture contact | EF5B561F / 1345.9 | 10D7B59F / 0.0 | REVIEW_GAP |
| E12 | C4BFABDA / END | Aperture contact | 23602D5F / 1345.9 | 851A3F7D / 0.0 | REVIEW_GAP |
| E13 | 23602D5F / START | Aperture contact | C4BFABDA / 1183.1 | 7952E1A3 / 0.0 | REVIEW_GAP |
| E14 | EF5B561F / END | Aperture contact | 123E3377 / 1061.2 | AFE6CD09 / 0.0 | REVIEW_GAP |
| E15 | 39E5BDC6 / START | Preserved gap flank (GAP-EXP-018) | FA351FBF / 875.6 | B29710D2 / 0.0 | PROVISIONAL_GAP |
| E16 | 423565B4 / START | Priority CAD review | BBE37633 / 634.2 | 9D7CB3FA / 1217.8 | REJECTED_INVALID_GEOMETRY |
| E17 | FA351FBF / START | Aperture contact | 39E5BDC6 / 442.3 | 581C2A07 / 0.0 | AMBIGUOUS_GAP |
| E18 | 732AF5C2 / END | Aperture contact | E6C6E471 / 861.1 | 4FA42B65 / 0.0 | REVIEW_GAP |
| E19 | E559F80D / START | Preserved gap flank (GAP-EXP-025) | FBF175A4 / 560.6 | E9B1A295 / 0.0 | PROVISIONAL_GAP |
| E20 | 72889112 / START | Open topology review | E3266430 / 528.8 | 4FA42B65 / 327.5 | REVIEW_GAP |
| E21 | BBE37633 / START | Open topology review | 423565B4 / 745.9 | 9D7CB3FA / 248.8 | REJECTED_INVALID_GEOMETRY |
| E22 | 4181C0FB / END | Priority CAD review | E3266430 / 634.2 | B87BE43E / 2112.5 | REJECTED_INVALID_GEOMETRY |
| E23 | C20F0932 / START | Open topology review | 7C4A8F80 / 1499.9 | CF82FF57 / 53.2 | REJECTED_INVALID_GEOMETRY |
| E24 | C20F0932 / END | Open topology review | 865BFF69 / 189.8 | 3301C152 / 863.5 | REVIEW_GAP |
| E25 | 865BFF69 / START | Open topology review | C20F0932 / 2056.2 | EFDD232D / 268.2 | REVIEW_GAP |
| E26 | 7C4A8F80 / START | Priority CAD review | 6CABDE16 / 79.5 | D0EB6D75 / 738.3 | REVIEW_GAP |
| E27 | 8D3F41E6 / END | Open topology review | C20F0932 / 958.0 | 3301C152 / 93.6 | REVIEW_GAP |
| E28 | DE475995 / START | Open topology review | 23602D5F / 2231.5 | 7952E1A3 / 1032.3 | REVIEW_GAP |
| E29 | 6CABDE16 / END | Open topology review | 68DE941F / 1612.4 | 709122E9 / 515.8 | REJECTED_INVALID_GEOMETRY |
| E30 | BE28653A / END | Open topology review | FBF175A4 / 1612.5 | 61774476 / 518.8 | REJECTED_INVALID_GEOMETRY |
| E31 | 68DE941F / START | Open topology review | 782B091C / 862.4 | B286295C / 132.4 | REVIEW_GAP |
| E32 | 68DE941F / END | Open topology review | 6CABDE16 / 1612.4 | 709122E9 / 498.9 | REJECTED_INVALID_GEOMETRY |
| E33 | 782B091C / START | Open topology review | DE475995 / 262.3 | D0EB6D75 / 549.9 | REVIEW_GAP |
| E34 | 782B091C / END | Open topology review | 6CABDE16 / 750.0 | D0EB6D75 / 217.6 | REVIEW_GAP |
| E35 | 6049A2A4 / START | Open topology review | FBF175A4 / 1007.9 | 216C7A8A / 292.9 | REVIEW_GAP |

Open the companion SVG for the labeled overlay. Its gray context shows DXF model-space LINE entities. Opening segments come from the opening-cluster JSON. Keep the authoritative incidence counts and readiness gate in place pending review.
