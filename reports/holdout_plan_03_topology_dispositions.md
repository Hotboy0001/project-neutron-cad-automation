# Holdout-02 source topology dispositions

The shadow geometry gate remains passed. Downstream synthesis remains REVIEW_REQUIRED. These dispositions are evidence for a topology repair and do not change endpoint incidence or inferred geometry.

| Area | Disposition | Source evidence |
|---|---|---|
| E16/E22 | Preserve the break. Escalate only if the drafter identifies FF as a wall centerline. | FF is a single 1,849 mm axial line. Transverse lines 223 and 225 cap the adjacent paired wall faces. The raw line search within 80 mm of the span found no independent parallel faces through the break. The closest detected aperture segment is 1,217.83 mm away. |
| E26 / 7C4A8F80 to 6CABDE16 | Source-supported L-corner. Review the classification of existing virtual node VJ-NODE-013. | The outside boundary turns at the exact source joint 2B2/8F. The inside boundary turns at C5/91. HYP-EE-1517 rejected the centerline intersection because it falls 56.2 mm behind E26, while the horizontal axis needs a 56.3 mm extension. The engine confirmed a T-junction at that same coordinate using HYP-ES-2990, treating the 56.2 mm overshoot as a through segment. The closest detected aperture segment is 738.29 mm from the two-segment adjustment. |
| E29, E30 and E32 | Source-supported T-junction patterns. Review host reconstruction before attaching. | The three interior wall axes end at the east perimeter inner face. The perimeter outer face is continuous across the respective junction mouths on handles 9A, 9D and 99. The collinear inside face is interrupted exactly across the mouths on 32B/32C, A5/A6 and A1/A2 respectively. A continuous host across these mouths is missing from the completed graph. |

## Isolated walls

| Wall | Endpoint dispositions |
|---|---|
| 2E745B7D | Preserve E03 at provisional GAP-EXP-018. Leave E02 open. The contacting aperture F5C2DE6F failed the geometry check in GAP-EXP-019. |
| F923B338 | Preserve E10 at provisional GAP-EXP-025. Leave E09 open. The contacting aperture 05E20792 failed the geometry check in GAP-EXP-021. |
| 91D75C47 | E05 has a full-width end cap on 1B3. Preserve the termination in the shadow result while the nearby competing door interpretations remain under review. E06 touches ambiguous GAP-EXP-017. Preserve that ambiguity. |
| 91D0A883 | E07 has a full-width end cap on 2DE. The nearby aperture failed the host check in GAP-EXP-010. E08 touches GAP-EXP-014, which lacks the opposite wall flank. Preserve both current ends. |
| 68DE941F | E31 is capped by AB across faces 8B and 8E. E32 shows the perimeter T-junction pattern listed above. Leave its graph attachment unresolved until the host is reconstructed with valid provenance. |

## Repair acceptance criteria

- An E26 adjustment needs a generic rule requiring paired source-face turns and calibrated, bounded centerline trimming and extension. Replace the existing virtual-node interpretation in any shadow proposal. A second node at the same coordinate would double-count the junction, and the classification change alone will not merge components.
- An east perimeter host needs two-sided wall-face evidence and explicit primitive ownership. Its reconstruction must preserve mouth interruptions and the existing protected apertures.
- Re-audit physical endpoint incidence and virtual topology separately. Check full-network aperture interference, primitive exclusivity, association baselines and both regression drawings before recommending a readiness change.

The companion endpoint index and overlay contain the original E01–E35 markers. No source drawing or frozen completion artifact is changed by this review.
