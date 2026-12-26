# E20 shared-face sensitivity check

I tested the residual audit's optional E20 experiment in memory on the verified 35-wall shadow network. I extended existing wall 72889112 to the full common extent of source faces 86 and 7F, keeping the wall ID and the ownership of 86 on that one assembly. Source caps 300 and 173 bound the span. Handle 7F was unused by the current wall and opening models. This test did not write a revised wall model.

The 1,148.54 mm trial preserved 21 virtual graph edges and 14 components. Virtual attachments fell from 32 to 31, with 39 of 70 ends unattached. The existing connection to E3266430 was represented as an interior T-junction. The aperture audit found zero crossings, zero interior overlaps, and 26 permitted jamb contacts versus 24 in the verified shadow baseline.

The trial corroborates a longer source wall and identifies a topology tradeoff. It gives no basis for promoting the span as an automatic topology repair. Keep the 35-wall shadow result and REVIEW_REQUIRED status. A subsequent shared-face continuation policy would need to decide when the additional CAD wall extent warrants an endpoint-to-interior attachment change.
