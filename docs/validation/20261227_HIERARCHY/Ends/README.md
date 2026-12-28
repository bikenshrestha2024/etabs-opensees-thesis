# What changes at the brace ends

**Hold the earthquake trials.** The revised pin can balance 15 static load patterns. The 550 mm beam receiver clears the original upper beam planes. The wide beams require different hardware. None of the proposed steel has entered the building model. The unresolved step is development of the steel forces into confined concrete, columns and the plated wall.

## Three different historical failures

[Recalculation](Historic.csv) reproduces the three original entries in [Local.csv](../../20261227_JOINTS_AND_PILOT/Steel/Local.csv). These are separate paths.

* **1.258** measures nominal P36 wall edge shear 0.6 × 345 × 36 = 7,452 N/mm against two 19 mm longitudinal fillets. The weld resistance is 2 × 0.75 × 0.6 × 490 × 19 / √2 = 5,925 N/mm. See [AISC 341-22](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=181) §H6.6c and [AISC 360-22](https://www.aisc.org/2022spec) Table J2.5. A matching CJP means the parent metal still needs checking. At specified Fu = 450 MPa the shear rupture index is 1.022. AISC 341 §A3.2 same-member expected-strength credit needs material and applicability confirmation.
* **1.098** measures gross CHS area 24,278 mm² divided by effective net area 22,105 mm². Deduct two 42 × 20 slots and apply the 750 mm connection shear lag per AISC 360 Table D3.1 case 5. The comparison is to the AISC 341 §F2.5b brace area requirement. An unslotted full-section weld neck avoids the slot cut, subject to transition and weld qualification. [Martínez-Saucedo et al.](https://doi.org/10.1061/%28ASCE%290733-9445%282008%29134%3A7%281252%29) studied slotted CHS cyclic connections. The proposed pin remains untested.
* **2.196** measures one inverted-V apex resultant 13,649 kN divided by 6,216 kN estimated concrete pryout resistance. The legacy grid had 336 studs on two faces, 150 mm embedment and 5,000 psi cracked concrete. The projected area per face was 4,500 × 906 mm² with two independent breakout surfaces assumed. See [ACI CODE-318-25](https://www.concrete.org/topicsinconcrete/318buildingcodeportal.aspx) §§17.6.2 and 17.7.3. This historical screen cannot establish M45 capacity. No beam-stud credit enters the steel trial.

## Pin transfer

Use the archived M45, P36, 406.4 × 20 CHS model and schedule 235303. T = 11,517 kN and C = 10,470 kN remain project strength sensitivities. [NBC 105:2025 Annex B](https://giwmscdnone.gov.np/media/files/NBC_New_wwiyvhp.pdf#page=109) §§3.1, 6.1 and 6.2 distinguish weld and adjacent member checks. Applicability to this hybrid frame is open.

Trial stack in mm is 46 / 76 / 90 / 76 / 90 / 76 / 46 with six 3 gaps, two 20 retainers, Ø260 pin, Ø261 hole, 480 transverse width, 280 pin edge and 610 end zone. Only eye thickness changed from 70. The former 10/15 conflicts assumed fixed ear-centre reactions.

[Pressure solutions](Pressures.csv) prescribe one eye at 40% and its left reaction fraction at 30–70%. Other eyes balance symmetrically. The solver searches remaining reaction splits and maximizes the minimum patch clearance. All three eyes use the same four ear resultants, with zero total pin force and moment. Columns q0–q6 give force fractions along the stack, offsets measure mm from each finger centre. Uniform rectangular patches use AISC 360 §J7 projected design pressure as a trial bound. At that bound the minimum spare is 1.51 mm, but reducing pressure by 10% loses 0.29 mm. Peak §D5/J7 finger index is 0.962. Independent peak pin bending and shear give 0.534 against 0.9Fy. Existence of a pressure solution cannot establish actual contact.

[Elastic check](Contact.csv) uses a Timoshenko pin and unilateral line springs under short parallel rigid lugs. The springs are uncalibrated, 50–800 kN/mm² per bearing length. Changing one eye to half or twice the assumed stiffness raises its peak force fraction to 43.2%, above the 40% target. Finger strength index reaches 0.885. Projected peak pressure reaches 0.610 with at most 0.014 change from 12 to 24 segments per finger. Restraining the heads parallel requires up to **266 kNm** at the transition. Check that moment with axial force, clearance, edge pressure, wear, weld neck, cyclic rotation and plate instability before selecting the detail.

## Steel receiver and changed widths

[Layouts](Layouts.csv) and [142 heads](Heads.csv) trace 296 CHS legs. M0 and M2 have none. Bring paired 250 × 1,500 side girders into widened end blocks. Place a 560 high band 1,050–1,610 below the floor, 50 clear of the 1,000 beam depth. This separates all 334 column and 40 wall beam ends vertically. Fit still excludes weld access, anchors, damper mounts and erection tolerances.

[Seat sections](Seats.csv) take the paired H and R from the earlier 25-state girder trial with a 440 mm local eccentricity, rectangular elastic bending and 1.5 average shear. At 70% share the 250 wide seat gives 1.258 by coincidence. Widening to 380 gives 0.828 or 0.946 at 80%. The upstream girders still fail the earlier 80% test. Apply a 175 thick closed column band on 1,100 columns and 130 on 1,250. Gross stress index 0.912 includes biaxial overturning, vertical load eccentricity, shear and approximate closed-cell torsion. Local welds, panel distortion and the transfer from band to RC remain open.

At walls use a common external elbow on exposed faces with 370 projection. The returns prevent a closed collar. Routing the full horizontal thrust into one 560 long horizontal P36 shear seam alone would require 1,828 mm at nominal shear, even before wall actions. [Paired collector plates](Collectors.csv) 1,100 deep and 140 thick each give 0.977 at 70% and 1.116 at 80% on a single bay. Opposing bays, boundary frame, through-wall ties, concrete bearing and cyclic anchorage need a shared node model.

[Width screen](Widths.csv) for 650–900 beams assumes ten perimeter lines at Y = 0 and 18 grow to 1,250 and 1,400. At 850/900, 96 legs lose axial clearance and all 296 fail the untrimmed return envelope. [Setback](Setback.csv) tests a 70 toe recess at 1,400 columns with the central 550 of each upper face set back to radius 755. This leaves 2.39 mm axial and 15.13 mm return clearance. Recessing into the column cage and thinning the upper section to 55 invalidates the intact collar assumption. No strength credit applies. Recheck added weight, stiffness, arm, torsion and clearances after redesign.

**Deeper beam trials require a new seat.** With floor tops fixed, 1,100 and 1,150 mm beams overlap the proposed band by 50 and 100 mm. The added depth also consumes 0.375 × added depth × 4,841.49 / 3,800 of axial allowance per end, or 47.78 and 71.67 mm respectively. The tightest 2.39 mm after the toe recess becomes a shortfall of about 45 and 69 mm. Lowering the band changes load eccentricity and cannot restore the missing brace length.

Run from the repository root with Python, NumPy and SciPy. The script verifies archived model, configuration and schedule hashes, reads earlier CSVs and replaces only its own tables.

    python path/to/ends.py docs/validation path/to/Common550_CHS406x20_P36

## Supplement on unchanged stack width

[Redistribution](Redistribution.csv) checks eleven seven-finger stacks against all 15 equilibrium patterns, using only 90% of the original bearing bound. The 46 / 92 / 66 / 92 / 66 / 92 / 46 mm trial has the same total 558 mm width with spacers and retainers. Minimum spare is 1.832 mm, and the peak finger index is 0.962. The 94 mm eye improves the geometric spare but drives two inner-ear checks over one. [Finger contact](FingerContact.csv) uses an independent line-spring model. For the 92 mm eye it finds up to 43.0% in one eye and up to 239.2 kNm at the neck. The assumed 40% distribution still requires revision. No material qualification, moment transfer or fit at the widened frame follows from these calculations.

[Wall pair](WallPair.csv) repeats the 25 paired load states for one 1,100 mm deep collector pair at the 80% share. At 140, 160 and 170 mm thickness the peak indices are 1.116, 0.977 and 0.919. The 170 mm pair alone adds 28.8 kN/m. The assumed 345 MPa must be verified for the actual thickness, through-thickness loading and weld detail. No credit is given for fixing the upstream girder, taking load from the opposing bay, supporting the original wall, or developing a receiver. These files extend the workbook trials. Run `python -B path/to/redistribution.py` beside [ends.py](ends.py) and [Seats.csv](Seats.csv).
