# P28 perimeter transfer and close anchorage

[Source](../../../../components/nbc105/p28_plate_path.py) · [End transfer](p28_transfer.py.md) · [Stud masks, cyclic steel screens and previous fixtures](p28_connectors.py.md)

## Scope and replay

Run `python -m components.nbc105.p28_plate_path "../outputs/Common480_SHS350x16_R90x14_P28"` after P28_linear and P28_joint. The program verifies saved hashes, identities and 225 plated piers with 100 intact headers across seven layouts. It writes REPORTS/ALL_LAYOUTS/P28_detail/Plate. This optional connection study leaves the building, openings, wall thickness, reinforcement, supports, dynamics and motion assignments unchanged. Its AISC checks remain supplementary to NBC 105:2025. Every layout remains **OPEN**.

The study uses all 28,125 available Net_wall cuts as a sensitivity by assigning the magnitude of each recorded action to the steel fixture. This is a hypothetical load assignment. Concrete forces cannot determine the steel sign or bound the simultaneous total. A distinct calculation uses 6,300 paired ESM plate actions from Plate_cuts. Only M1 and M6 have cross-trial B75P90 and B90P75 data. Only B75P75 and B90P90 supply signed paired ESM actions. Wall_actions and Steel_actions identify the controlling cases. There is no new MRSM steel separation, P-Delta or history run.

## What the four edges change

The original steel plate is 28 mm thick, centred in 600 mm concrete. Perimeter.csv tests 60 actual two-face masks. A prescribed affine simple-shear field moves the reference ends of both in-plane springs at each retained stud (100 or 400 kN/mm per head) and along all four sides (40,000 or 70,000 kN/mm per metre, integrated once by tributary length). The Q4 steel membrane uses 200 GPa, ν = 0.30, N and mm. Reaction work against unit affine shear measures the mean horizontal shear cut. Scaling targets 0.6 Ry Fy t b with Ry = 1.1 and Fy = 345 MPa. Summary.csv envelopes each response independently across both stud stiffnesses at 70,000. That line stiffness is comparable to Gt/L for L ≈ 31 mm. It is a trial stiffness, with no evidence of the actual embedded boundary flexibility. The imposed shear field bypasses concrete deformation and frame rotation. Its efficiency must stay distinct from the previous free-sided coupon.

Mesh.csv halves both element spacings at each width's controlling stud and edge cases. The largest selected shank change is 2.24% or less. The edge maximum moves from 6.1864 to 6.1885 kN/mm. No claim of convergence at weld toes is made.

## Development and load paths

The American Institute of Steel Construction, [ANSI/AISC 341-22, Seismic Provisions for Structural Steel Buildings](https://www.aisc.org/aisc/publications/current-standards/aisc-341/), §§H6.2–H6.6, pp. 9.1-125–127, distinguishes H6-1 nominal shear from expected web forces and concurrent active RC for adjacent framing. H6.6c requires development around the perimeter. H6.6d requires separate overall stability, local buckling tension and collective transfer checks. The expected web target avoids credit for a smaller RC limit until that resistance is known.

The same institute's [ANSI/AISC 360-22, Specification for Structural Steel Buildings](https://www.aisc.org/2022spec), Table J2.5 p. 16.1-131 and §J4.2 pp. 16.1-145–146, underlies Weld.csv and Receiver.csv. For matching complete-joint-penetration groove welds in pure shear with intact base metal, available resistance per mm uses 0.6 t min(Fy, 0.75 Fu). Developing 5.796 kN/mm nominal on 28 mm requires certified Fu ≥ 460 MPa on both sides. The nominal projection 6.1885 / 1.1 = 5.6259 is below that requirement. Comparing the expected projection separately, a receiving section needs 29.90 mm for the assumed material. A 30 mm section gives 0.997 use. It fails at Fu = 450 MPa. Wider receiving steel cannot increase the yielding web strength. The resultant includes transverse effects, so mixed loading, actual joint dimensions, heat-affected zone, through-thickness effects, active concrete, joint capacity, splices and qualification remain open. No receiving plate mass or capacity enters a building model.

## Local bow and breakout

AISC 360-22 §I8.3, pp. 16.1-117–119, Eqs. I8-3 to I8-5 and AISC 341-22 §D2.8 govern the conditional steel comparison. The assumed sine bow on pitch s gives end pull 2 q √2 s sin(atan(π a/s)), with q the expected shear per mm. The large-pitch bound and concurrent shank shear leave 61.80 kN tension, equivalent to 1.091 mm amplitude. This is a sensitivity threshold. It cannot predict actual imperfections or inelastic buckling.

At 2 mm one head exceeds the steel interaction limit. Splitting one centred load across two nearest heads needs up to 107.33 mm effective elastic strip width by PL/4 ≤ Fy b t²/6. The 76 and 190 mm strip trials bracket this. The calculation ignores concurrent in-plane yielding, overlapping tributaries and unequal sharing. It cannot justify simultaneous load redistribution. The independent full-transfer elastic fixture still reaches 3.258 use.

All 383,198 heads have a same-face neighbour closer than three stud heights. The nearest-distance check cannot clear gaps across cage interruptions. Required breakout and edge reinforcement needs development across the failure surface or applicable ACI 318 Chapter 17 design. Two orthogonal D16 U-bars per head at assumed 500 MPa exceed the area screen but add about 12,073 kN net with hypothetical 40d legs and 8d inside bends. Reject this arrangement pending a group detail. The 160 mm envelope, 126 mm beyond the cap and dense stations need an actual bar route. The retained stud option alone adds 1,008 kN net per tower. Neither addition is included in the saved masses.

Edge_paths.ifc shows 584 unique candidate centreline segments. Link at shared origin with the existing dense Studs.ifc. CSV coordinates are global mm. The 8 mm markers are symbols only. Shared lines list all contributors without duplicating geometry. The layer confers no physical clearance, added steel or weld qualification.
