# Holdout-02 two-flank window gap trial

The existing calibrated longitudinal bracketing evaluator independently supports all four window gaps on the 34-wall shadow network. Each review record carries the aperture and two distinct wall IDs with primitive provenance. The single-host field remains null and the existing association status remains AMBIGUOUS_HOST.

| Window ID suffix | Width (mm) | Maximum aperture overlap (mm) |
|---|---:|---:|
| 10D7B59F | 1204 | 4 |
| 709122E9 | 604 | 4 |
| 7952E1A3 | 1200 | 0 |
| AFE6CD09 | 1200 | 0 |

The calibrated jamb-overlap limit is 5 mm. Each case failed when either flank was removed or a synthetic wall was inserted through the aperture. Reversing the aperture orientation preserved the result and swapped the flank roles. The trial creates no wall or graph edge, preserves the existing provisional gaps, and retains the exact 28-record pre-completion association baseline. Physical attachments remain 0 of 68 and virtual attachments remain 29 of 68.

## E34 follow-up

Keep the existing E34 proposal, PROP-WALL-0061, out of the shadow network. Its five listed primitives include coincident handles 228 and D6 about 4.1 m south of the candidate and handle AB about 0.75 m north. The actual local face pair is AA and AC, with 637.5 mm of direct overlap at 112.5 mm spacing. The raw source lines turn at C1/AA, C2/AC, AC/8F and AA/90, so the area merits a freshly scoped local candidate using AA and AC as wall-face evidence and the return lines as corroboration. The earlier 750 mm proposal and its ownership list should not be carried forward.

I tested that 637.5 mm local candidate in memory with only AA and AC assigned. Both handles were free of wall and opening ownership. The existing virtual reconstructor found one L-corner at 782B091C and one T-junction at 6CABDE16. The full aperture audit found zero crossings and zero interior overlaps. This is a hand-scoped sensitivity test.

| Metric | Verified shadow baseline | With E34 trial |
|---|---:|---:|
| Walls | 34 | 35 |
| Physical endpoint nodes | 68 | 70 |
| Virtual graph edges | 19 | 21 |
| Virtual connected components | 15 | 14 |
| Virtually attached endpoints | 29 | 32 |
| Virtually unattached endpoints | 39 | 38 |

Downstream readiness remains REVIEW_REQUIRED. E34 is a candidate for a generic, regression-tested inference rule. The four successful window annotations support an opening-gap representation with both flanks and a null unique host.
