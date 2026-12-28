# P25 boundary weight and R90 rib study

[Placement and assumptions](../../../../../../docs/validation/P25_BOUNDARY.md) · [Summary by layout](Layouts.csv) · [Local dashboard](index.html) · [Panel coordinates](Restraint/Panels.csv) · [Brace axes](IFC/Legs.csv)

**Research selection only.** Use one 25 mm web on the centre plane of the 600 mm wall, within the clear framed panels. Retain the fixed openings and explicit RC coupling beams. Each inverted-V steel leg has a 350 × 350 × 16 mm SHS with four external 90 × 14 mm ribs, one at each face centre. The 90 mm dimension projects radially. Keep damper axes free of ribs.

## What changed

The seven models include the net weight of the trial frame, webs and studs. The building still uses the bonded continuous P25 stiffness. The [native Tcl comparison](Native_gravity.csv) covers gravity. The [OpenSeesPy response](review/Response.csv) covers linear actions with separate initial P–Δ, ESM and MRSM. All peaks below are for this mass sensitivity.

| M0–M6 envelope | Highest demand / resistance | Layout |
|---|---:|---|
| RC beam | 0.99999751 | M2 |
| RC column | 0.635151 | M2 |
| Steel brace, model length | 0.934512 | M1 |
| Steel brace, full pin distance, IS sensitivity | 0.983584 | M1 |
| Shear wall pier | 0.777400 | M5 |
| Revised coupling diagonal | 0.996736 | M5 |

Four of 449,275 [initial force comparisons](review/Proposed_checks.csv) exceeded unity. [Changing the diagonal group rise](Rise.csv) to 694 mm at ordinary levels and 294 mm at the roof clears the four ULS ESM coupling entries in M5 and M6. The ±2 mm check stays below unity. The M2 beam has effectively no reserve. The [earlier FVD sizing](review/FVD_reference.csv) remains provisional at Cd 5,200 and α 0.4. This study contains no new time histories.

## What prevents acceptance

- [Revised bar contacts](IFC/Rise_contacts.csv) show all 2,880 straight development paths intersect steel at the 100 common openings. The 2D margins cannot justify the 3D detail. The older [roof trial](IFC/Roof_contacts.csv) is separate. The 56 roof ends and 700 local short-pier checks remain open.
- [Plate buckling](Restraint/Buckling.csv) assumes edge restraint. [Connector sharing](Restraint/Slip.csv), [boundary joint demand](Joints/MomentRatio.csv), [HSS local stability](Classification.csv) and brace end connections need resolution. The trial cuts at 40 conflicting legs omit the required gusset design.
- The [Annex B comparison](review/Proposed_Annex_B.csv) has 302 ESM and 120 MRSM flags. The [IS depth shear comparison](review/Proposed_IS.csv) has 1,267 ESM and 1,032 MRSM flags. These counts are separate from the primary force table and cannot be added as unique members.

Open the dashboard from a local copy of this directory with its subfolders intact. The workstation dashboard also links to IFC geometry and detailed solver records. See the [clause review](../../../../../../docs/validation/P25_BOUNDARY_CLAUSES.md) for the applicable AISC checks and the evidence still needed.
