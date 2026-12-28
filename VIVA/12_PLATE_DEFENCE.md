# Viva rehearsal · What the 25 mm plate can demonstrate

[Interactive evidence](../REPORTS/STUDIES/R90/Standalone/Plate25/Details/index.html) · [Clause and calculation notes](../docs/validation/P25_H6.md) · [Coordination guide](../docs/validation/R90_REVIT.md) · [Back to the viva](README.md)

**Which thickness?** This page is about the linear study with 25 mm. The seven layouts for the earthquake runs hold one 28 mm plate, because an estimate from the short nonlinear runs of M1 left one of 225 piers slightly over with 25 mm. See [Steel plates in the walls](../REVIEW_MAIN/09_ENGINEERING_QA/08_WALL_STEEL_PLATES/README.md).

## A one-minute answer

I kept the gross wall at 600 mm, with a 25 mm central steel plate and 287.5 mm of concrete on each side. All openings remain at the same coordinates. The steel replaces concrete, adding about 4,200 kN of dead weight before connectors. The response model enforces perfect bond. Across seven layouts the largest ULS MRSM drift was 0.752% at 25 mm. At 30 mm it was 0.747% for about 840 kN more dead weight. I retained 25 mm for comparison. The steel and concrete must still transfer forces around openings and into the foundation. I cannot claim a qualified composite system from these drift values.

## Questions to expect

**Why wouldn't you simply use a thicker plate?**

The larger plate changed the maximum drift by only 0.00533 percentage points. It raised the nominal web shear that the boundary must develop by 20%. The wall proportions stayed the same. Compare the same M-number across thicknesses before drawing conclusions about an individual layout.

**Does the plate carry only 15% of the earthquake shear?**

No. The 0.149 ratio compares the largest computed panel shear to a conditional design resistance. It says nothing directly about the partition of total building base shear. Summing unsigned modal maxima would lose simultaneity.

**What does perfect bond hide?**

The solver gives the layers the same translations and rotations. The real interface can slip, separate and crack. Halving the plate modulus raised the ULS MRSM maximum to 0.771%. That is a stiffness test. Demonstrating composite behaviour requires a credible perimeter load path, mechanical restraint and evidence for the interface under cycles.

**What did the buckling analysis establish?**

The 6 m wide bare plate reached 0.262 times nominal shear in the four-edge idealisation. The weakest regular panel at 1% of the assumed shank stiffness reached 1.701. AISC 341-22 H6.5c asks for an elastic check. H6.6d also needs individual tension from inelastic local buckling. The elastic screen cannot supply that demand.

**Why do the straight bars fit while the roof cage fails?**

The 16D32 option reaches its required straight development length. The full-width ties must pass perpendicular to one diagonal while crossing the opposite bar lanes. The projected no-go band is wider than the maximum D16 tie pitch. Even after varying inclination and row pitch the best crossing bound remains under 1 mm. Show the two-leaf IFC layers, then point out the missing tie path.

**Why retain the 700 flags?**

Four 2 m long arms per storey × 25 storeys × 7 alternatives gives 700 local exceptions. Their gross ratio is 2,000 / 600 = 3.33. A shared Y return makes nonplanar action plausible. A full U- or I-section treatment needs evidence for shear transfer, load sharing and confinement. The theoretical opening alternatives are excluded from the retained comparison.

**What would change your recommendation?**

A designed boundary frame with end transfer, anchor group verification, a constructible diagonal cage, credible interface tests or an independently checked nonlinear panel model. Include the added hardware mass in a new common model before comparing revised member forces. Keep the separate Annex B and IS sensitivities visible. BRB comparison and building NLTHA remain distinct investigations.
