# U800 geometry review

Open the Downloads bundle’s Views/U800/index.html locally to browse all seven layouts. The initial filter shows storey 13 of M6. Choose All storeys to search the whole tower. Select a floor, then pick a plan shape or row to view the trial section or bars. For beam 387 use floor 13. The near-face alternative is shown ahead of the earlier, unmodified bars. A red OVER note refers to the earlier bars. Click an IFC, OpenSeesPy .osmodel, or Tcl .ospj link to retrieve that file. The members CSV maps physical objects and IFC GlobalIds to unique Studio geometry tags. Each layout has 25 storeys, 32 physical supports and a separate support coordinate table in metres.

**Coordination only.** These copies contain no member results, load cases, reinforcement cages, gussets, anchors, studs, welds, steel receivers or damper end details. Do not run them as analysis models. For each layout the bounding-box check finds 150 shared plate corner or T intersections requiring continuity and weld review. The tested reserved opening envelopes had zero reported intersections. This screening cannot establish clash clearance or weld capacity.

## Representation

- The final U800 model hashes match the U800Gravity.csv register. M45 concrete, 800 × 1,000 mm beams, 1,300 mm square columns, 140 mm slabs and 600 × 1,500 mm coupling beams are common. A wall occupies 600 mm overall with a centred 36 mm plate and 282 mm concrete on each side. The Studio views superimpose the 564 mm concrete shell and 36 mm steel shell on matched nodes.
- The IFC merges numerical segments into 750 ordinary beams, 450 columns, 350 slabs, 100 coupling beams, 225 wall piers and 225 plates. The P25 member prefix identifies a plate at storey 25. Each Studio coupling member consists of two line halves and six transfer links. Its midspan nodes are joined for display. Shear flexibility, nonlinear behavior, transfer relations and connection load paths must be taken from the analysis domain.
- Braces use circular 406.4 × 20 mm sections without ribs. FVD positions replace their host braces and are indicated by schematic 80 mm square IFC axes. Device parameters come from each model's matched placement review and remain unqualified. They contribute no steel host to either Studio copy. A Tcl device keeps an inactive reference section for the Studio schema. M2 has 20 devices and zero steel braces.
- Revit uses IFC2x3 in metres. The OpenSeesPy review uses m and kN. The Tcl review uses mm and kN. Every Studio geometry tag belongs to exactly one physical member, within a layout. The tags are for coordination, not solver recorder identifiers. The Studio files use gross M45 modulus as a geometry reference.

## Verification and reproduction

[Manifest.csv](Manifest.csv) records input and output SHA-256 hashes, member counts and issues. The exporter rereads both project formats and checks matching coordinates, constraints, supports, connectivity, groups, units, dimensions and device properties. It checks IFC object identities, GUIDs, references, storeys, profiles, and extrusion totals. No native Revit or Studio session was launched. The IFC checks are structural file checks, not application acceptance.

From the repository root in the project Conda environment, choose a fresh output folder and run the following commands. Keep locator.py beside index.py and preserve its sibling Frame, Build and Plate evidence directories. The builder uses the native review assembly, wall split logic, TBI beam geometry, Studio serializers and common IFC writer. It checks a separate U800 size register because the default group menu is tied to the earlier beam and column sizes.

~~~text
python -B ../outputs/Trial800/Views/export.py ../outputs/Trial800/U800 ../outputs/Trial800/Frame/Public/U800Gravity.csv <new-folder>
python -B ../outputs/Trial800/Views/index.py <new-folder>
~~~
