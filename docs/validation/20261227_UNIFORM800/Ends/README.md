# U800 brace ends • development trial

**HOLD.** No hardware, loads or stiffness were added to the building. The trial restores geometric clearance and identifies a potential steel path. Concrete transfer, slab crossings, shared device connections, actual post restraint and cyclic performance remain unresolved. All dimensions below are mm unless stated.

## Identity and hardware

[Layouts](Layouts.csv) and [legs](Legs.csv) check the U800 model hashes, 750 beam spans and 3,687.5 m clear length per layout, 800 × 1,000 beams, 1,300 square columns and 3,200 P36 wall panels. [Devices](Devices.csv) uses the review's actual inverted-V nodes instead of the original host-frame lines. M0 and M2 have no CHS. There are 296 CHS and 80 reserved FVD legs across the seven models. M4 has ten and M6 twenty shared column stations. No device reactions are present in these linear combinations.

The previous end envelopes intrude 25 into each beam side, miss the upper return by 34 and leave a negative middle clearance of 41.09 after moving past the obstruction. The proposed **540** assembly replaces the 610 envelope. Keep an unslotted CHS 406.4 × 20 neck with shop full-penetration butt transition. Retain the 260 pin, 261 hole, 280 free edge, 480 wide body and interleaved 48/84/90/84/90/84/48 plates with six 3 gaps and two 20 retainers. The remaining distance behind the pin centre is only 260. Detail the neck transition, opening rotation, out-of-plane hinge, weld access, fatigue and reversal contact before use.

Move side girder axes to ±575, leaving 25 to the beam. Keep top bands 150 thick and toe bands 70. Work from an upper projection of 800, 720 lower at columns and 420 lower at walls. At columns the straight envelope gives 19.23 spare at the middle quarter and 16 at the return. **931.27 between pins and 411.27 free CHS** invalidate direct reuse of the original 4,841.49 workpoint length for member deformation. Model finite offsets, rotations and receiver flexibility before assigning a buckling length. [Pressure solutions](Pressures.csv) retain only 1.01 margin at 90% of the projected bearing benchmark. The [elastic spring model](Contact.csv) exceeds the proposed load-share fractions by 7.6% relative in some cases. These are screening calculations.

## Steel and weight

[Crosshead](Crosshead.csv) tests 25 tension/compression states, 4.4 and 6 m spans, ±50 transverse shifts plus centre and 0.25–4 support stiffness ratios. A 1,300 × 590 transverse closed section passes under the beam with 50 clearance, transmitting vertical force, lateral force and eccentric torque to paired 300 × 1,500 girders. The model uses shear-flexible beams and longitudinal girder springs, full torsion restraint at the ends and ideal full-depth diaphragms. The revised peak shares are 56.6% horizontal and 68.1% vertical. Peak elastic vertical displacement is 11.34 mm. E = 200 GPa and Poisson ratio 0.30.

| Option | Girder web / flange | Crosshead web / flange | Per 4.4 m bay, kN | Peak girder index | M5 subtotal, kN |
|---|---:|---:|---:|---:|---:|
| Heavy | 80 / 100 | 180 / 120 | 210.26 | 0.816 | 15,559 |
| Thin | 60 / 80 | 150 / 100 | 166.16 | 1.008 | 13,089 |
| Revised | 65 / 90 | 150 / 100 | 177.54 | 0.938 | 13,726 |

The revised gross indices reach 0.792 in the crosshead, 0.730 at the seat and 0.577 at the arm. The stress denominator is 310.5 MPa. [Weight](Weight.csv) budgets 77 kN/m³ for steel and 24.993 for concrete. It counts column seats within the band. At orthogonal wall returns two inward seat blanks overlap by 390 × 390 × 560. A single integrated corner is counted once. M5 has eight overlaps needing a real common diaphragm and checked welds. The subtotal excludes wall collectors, lugs, diaphragms, unmeasured fittings and supplementary steel. The optional FVD column budgets an equal receiver footprint. Recompute weight, mass distribution and stiffness before judging reduced system demand.

The ledger prices 4,400 between receiver faces. The 6,000 span is an independent stress sensitivity. If the revised side boxes ran the full 6,000 without trimming the overlaps at both receivers, add 55.588 kN per apex. M1 rises from **2,889.61 to 3,445.49 kN** and M5 from **13,726.34 to 16,839.26 kN**. Neither quantity is in the fresh models. Deduct actual intersections in a detailed assembly.

## Vertical and wall transfer

[Equilibrium](Equilibrium.csv) resolves the two brace actions before summing them. For near and far forces a,b the apex H=(b−a)3/L and V=−(a+b)3.8/L with L=4.84149 m. The near vertical reaction delivered to the seat is V/2+0.89H/4.4. Add the near toe force for the net vertical anchorage. Resolve moments about the floor from the support force acting at 800 horizontally and 2,910 vertically. The toe line passes through the floor node. The horizontal reaction allocation to the near seat is either half or an independent range from zero to the full reaction. That allocation concerns the two supports along the bay. It differs from transverse girder sharing.

* [Node bounds](NodeBounds.csv) add independent directions only at actual shared nodes. Probe CHS at +11,517 and −10,470 kN, two compression residuals and zero. For reserved devices use independent ±5,200|v|^0.4 kN at assumed dashpot speeds 0, 0.25, 0.5 and 1 m/s. These are sensitivities. Manufacturer envelopes and synchronized NLTHA histories remain necessary. Peak shared vertical transfer is 14,524 kN. Across all stations the three-leg limit is 17,618 kN, versus 27,118 at the toes alone.
* **Reject the one-storey key.** A trial 245 projection × 150 deep RC key between elevations 1,900–2,050 above the lower floor, gripped above and below by 110 steel lips and a 40 outer wrap, leaves 104.85 horizontal clearance in the straight envelope. Four 1,250 × 195 contact strips use 1.090 of the bearing benchmark at 30 MPa cylinder strength and 0.934 at 35. Direct key shear reaches 22.59 MPa. Two 1,300 × 560 side pads centred at 912 and 2,470 would require 56.23 MPa under balanced sharing or 99.67 MPa at the extreme. The weight ledger budgets four 130 × 240 bridge strips. Their force introduction and the key's concrete struts, splitting, reinforcement, joints and reversal are unresolved.
* [Two-level alternative](TwoLevels.csv) drops the lower support to −1,900. A 380 × 500 key with 130 lips reduces nominal shear to 6.78 MPa. Four effective 1,250 × 330 faces give 0.644 at 30 MPa. Two faces give 1.288. The lateral requirement falls to 22.58 MPa balanced but reaches 57.33 MPa with one-end transfer. Four 320 square × 55 posts centred at ±1,000 would need a braced transfer truss. Pure chord axial use reaches 0.635 under ideal load distribution. Bare-post bending reaches 4.802. A 370 square opening intersects floor panels at 240 of 512 proposed post locations across the seven configurations including 64 in M5. This alternative needs at least 78.47 kN in posts and 119.91 kN in lower collar and key per station before reconciling omitted and replaced pieces. Reject pending slab redesign, bracing, clearance and anchorage.
* [Wall transfer](WallTransfer.csv) integrates normal line traction H/h ± 6M/h² and vertical shear V/h at a 36 thick vertical interface. At full 3,800 height the steel stress index is 0.715 balanced and 1.100 at one-end transfer. Extending 600 into the level below reduces the latter to 0.900. A transfer limited to 2,300 reaches 3.301. These are isolated edge actions with no existing wall demand. Confirm continuity through the floor and develop the full edge demand in collector steel, welds, anchors, concrete and boundary reinforcement. Combined orthogonal reactions, wall shear, stud slip, buckling and cyclic failure remain open.

The 30 and 35 MPa reference stresses are independent cylinder sensitivities using 0.65 × 0.85 without bearing enlargement. Neither is a conversion of M45. [AISC 360-22](https://www.aisc.org/2022spec) §§D5, J7, J8 and [AISC 341-22](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf) §§F2 and H6 provide comparison checks. [NBC 105:2025 Annex B §§2.2, 3.1 and 6.1–6.2](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf) distinguishes the butt-weld provision from other connection and adjacent-member checks. The project probes use 345 MPa yield, 1.25 overstrength and an additional 1.1 on tension. Check actual grades and thickness. No full code qualification follows.

## Fresh actions and reproduction

[Status](FreshStatus.csv), [file hashes](FreshSources.csv), [legs](FreshLegs.csv), [joints](FreshJoints.csv) and [changes](Changes.csv) cover 343 first-order files, 1,480 leg envelopes and 5,090 joint bounds. Each layout includes gravity ULS, 24 ESM and 24 MRSM cases. Retain simultaneous ESM signs. MRSM P/N corners pair components of the same case family independently, giving bounds only. The M1 tension peak is 5,525.60 kN on brace 1239 (−2.58% vs U700), compression 5,869.62 kN on 1232 (+0.63%), apex 3938 MRSM NN 7,288.97 kN (+0.10%) and foot 1234 signed ESM 7,145.43 kN. Among the 296 active braces, 156 have higher tension, 160 higher compression and 204 at least one increase. T and C fractions compare to the probes, without testing buckling.

Run from the repository root using the project Python with NumPy and SciPy. Use the folder holding these scripts for `Ends` and the audited model root for `U800`.

    python Ends/trial.py U800 docs/validation/20261227_UNIFORM700/Ends
    python Ends/head.py
    python Ends/transfer.py
    python Ends/bridge.py U800
    python Ends/fresh.py U800
