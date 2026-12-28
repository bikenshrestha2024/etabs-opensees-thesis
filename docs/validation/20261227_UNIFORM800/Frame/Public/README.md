# U800 common frame and joint routing

**Engineering hold.** This trial keeps all 750 beam objects at 800 × 1,000 mm and all 450 column storeys at 1,300 mm square. It uses M45 and the 36 mm net-wall study. The active CHS is 406.4 × 20 mm where present. No inference about the success of an earthquake record follows from a frame check.

## Trace and gravity

`U800Gravity.csv` checks the section area and actual dimensions for 3,300 beam segments and 450 columns, 25 levels and 225 plated piers per layout. M1 has 309,205.712 kN dead and 48,000 kN live. The independent full-gravity check is 357,205.712 kN. Capacity shear uses D + 0.5L or 333,205.712 kN. The assembled seismic source D + 0.3L gives 323,605.712 kN before 2,112.164 kN is removed at restrained base points. The active sum is 321,493.547 kN. All seven assign 1,920 kN of level 25 live load as other live. Verify the occupancy before treating any of it as roof live. See [NBC 105:2025 §5.2, Table 5-1](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=53).

`Sources.csv` identifies each model and a digest of each sorted case key, filename and SHA-256 for member and wall files, capacity gravity and receipts. The script requires 49 folders per layout, 32 physical supports, 44 additional excluded mesh restraints, TBI coupling beams and net concrete beside the plate. It forms signed action pairs and solves the isolated 25% frame for the current geometry. The seven-layout envelope covers each beam segment once in 1,786 zones, 450 columns and 900 joint directions. P-Delta sensitivity is checked separately.

## Interpreting the trials

- Full517 and Full300 retain the project uncapped 2.75 factor for adjacent earthquake axial forces and moments. Gravity, torsion and shear do not receive this factor. **Cap** rows are comparison only. Fe550 changes only the longitudinal column grade for the 0.517 trial. Uncapped rechecks on capped steel omit the separate 1.05 moment reserve. Use the full rows to assess reserve.
- The suffix gives the residual fraction of projected nominal brace yield after buckling, either 0.517 or 0.30. A smaller residual increases unbalanced pull. The 0.30 trial is a sensitivity, short of a full expected-strength calculation. See [NBC 105 Annex B §§6.1–6.2](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=116) and [AISC 341-22 §F2.3](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=123). Application to the hybrid system requires review.
- Bars300 changes the bar menu only for spans flagged for shear. It protects effective depth and rechecks flexure, pull, capacity shear, links, columns and joints. Project screens use 1.05 times beam moment and governing shear separately, 2.5% of bd per beam face, 1–4% column gross area, 1.2 nonroof column-to-beam hierarchy and M45 shear stress limit 4 MPa. See [NBC 105 Annex A §§4.1–4.4](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=83) and project implementations of IS 456 §§38–41, Table 20 in components/nbc105/rc_section_design.py.
- Rings300 keeps the Bars300 beam bars and recomputes columns, hierarchy and joints using individually located longitudinal bars. Native grouped positions become one or two square rings with separate corner extras. The same bar-count menu is available. Every pair is separated by its diameter plus at least max(1.5 diameters, 40 mm) centre to centre. The two rings align their intermediate coordinates to reserve crossings. All generated single-ring curves reproduce the original curves.
- ShiftX and ShiftY put the named axis farther inside at both top and bottom, holding one inset over each span. Priority300 instead first reserves the outside layers for high-demand spans, choosing X if both need that position. The trigger is a lower bound of 800 mm on required effective depth using 1.05 times the larger of analysis and pull shear plus equivalent torsion. It only orders the routing search. The transverse menu uses T25 and T32 in one or two layers with up to seven bars across preferred and larger two-layer T32 options retained. Each orientation redesigns the bars and links and reruns the column and joint checks. A 32 mm crossing gap is a coordination target. Using increased edge distance for the shifted link dimensions is conservative and requires a separate tie drawing.

## Limits on clearance

`Routes.csv` counts 900 potential through-band crossings and 1,800 column-joint axis faces. They are separate screens. Project all bars from both adjoining column cages into the transverse plane. For each face use the largest opposing diameter and largest number of parallel tracks per layer. A greedy sweep packs equal tracks in the centered 800 mm beam with 41 mm to the inner face of the hoop and at least max(25 mm, bar diameter) between parallel bars. Zero gap checks for overlap only. The 25 mm clearance to vertical bars is an additional study target. Lane coordinates are measured transverse to the beam from its centre. This is a local envelope. A terminal beam may turn before crossing all obstacles and an unequal through pair needs splice or development assessment. A cleared projection cannot establish a continuous bar path.

`Build/cages.py` separately lists Bars300 beam zones, columns and all orthogonal endpoint bands, including joints outside the column-only projection. Bar bends, hooks, heads, stagger and continuity, tie and inner-ring restraint, side bars, slab bars, wall nodes, gussets, receiver interfaces, concrete placement, tolerances and development lengths are open. Equivalent static and response spectrum checks do not establish cyclic performance or nonlinear qualification.

## Reproduction

Use the project environment from the repository root with assertions on. Retain the seven exports and combinations. Give frame.py a fresh output folder. Its only structural solve is the isolated frame. The optional check.py uses synthetic actions in temporary storage solely for software tests.

~~~text
python -B ../outputs/Trial800/Frame/Public/gravity.py ../outputs/Trial800/U800 ../outputs/Trial800/Frame/Public
python -B ../outputs/Trial800/Frame/Public/check.py ../outputs/Trial800/U800
python -B ../outputs/Trial800/Frame/Public/frame.py ../outputs/Trial800/U800 ../outputs/Trial800/Frame/U800All --extra
python -B ../outputs/Trial800/Build/cages.py ../outputs/Trial800/U800 ../outputs/Trial800/Frame/U800All ../outputs/Trial800/Build
~~~

## Actual M0–M6 findings

The fresh 343-folder check with 0.30 residual gave 32 shear zones and ten column bending flags. The effective-depth search leaves 24 and ten. The capped 0.517 trial appears satisfactory on its own strength counters but its assigned steel fails the separate uncapped check in 150 beam zones and 36 columns. Shifting X inwards clears the 900 orthogonal column-joint through-band intersections in projection and reduces zero-clearance beam–column track shortages from 820 to 128 of 1,800. It leaves 114 beam flags and ten column flags. Shifting Y or using priority routing leaves 90 beam flags, ten column flags and four joint flags. These results rule out accepting a geometric adjustment on clearance alone.

### Separate longitudinal steel and balanced ends study

The independent diagnostic rereads and fingerprints all 343 folders, resolves the isolated 25% frames and reproduces every Bars300 beam result before changing bars. It retains 0.30, 2.75, the 1.05 beam reserves, M45, fixed openings, all dimensions and the original wall-axis support convention. It changes only column longitudinal grade to Fe550 and keeps Fe500 for the beam bars and the project transverse design. [NBC 105:2025 Annex A §§2.1–2.2, printed p.58](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=81) allows suitably ductile thermomechanically treated deformed bars. Required elongation exceeds 14.5% and actual ultimate strength divided by actual yield or 0.2% proof strength must reach 1.15. Fe550 eligibility depends on test certificates. Material substitution and its effects on development, nonlinear hinges and cyclic behaviour remain provisional.

The beam search rechecks all three zones on each of 16 spans. Every concurrent design set on these zones has zero beam axial force under the project idealisation, which the search asserts before using zero-axial moment strengths. It varies Fe500 T20, T25 and T32 bar counts, allowing one row and paired rows with equal or differing counts. It uses the outer-row capacity or a balanced split, computes the actual area centroid and both end strengths, then checks each direction of sway, gravity, unbalanced apex pull, torsion, links, hierarchy and joint strength. The candidate shortlist is heuristic. It never lowers force or strength requirements. Decreased capacity shear is the result of the revised resisting moments. The middle steel remains fixed. In BalancedBeams.csv the inner and outer counts are separate, with **outer** nearest the concrete face.

- Under the 5.35 m face-to-shell-axis convention the balanced trial has zero frame strength flags and a peak beam shear stress of 3.99372 MPa. Maximum beam utilization reaches 0.999966 and maximum column utilization 0.987049 at M5 column 1159. Minimum nonroof hierarchy is 2.07045.
- All 16 spans end at corners with two 600 mm orthogonal walls. If the return-wall face transfers the force, the working clear span could be 5.05 m. CornerFace.csv holds gravity, analysis, torque, apex force and bar strengths fixed, changing only the sway term from 1.4 times the governing end-strength sum divided by 5.35 to that sum times 1.4 divided by 5.05. **24 shear zones on 12 beams reopen**. At beam 404 END level 12 the stress increases from 3.89724 to 4.10467 MPa. This sensitivity does not recompute face moments, wall embedment or load redistribution. Resolve the actual interface before selecting a design span.
- The balanced trial also leaves 804 of 1,800 projected envelopes short at zero gap, 1,282 short at 25 mm and 900 potential orthogonal conflicts if bars run through. No joint routing or construction clearance is certified. All earthquake analyses remain on hold.

The schedules and projection files under Balance are separate from Build/BeamCages.csv, Build/ColumnCages.csv and Build/JointBands.csv, which describe Bars300. Read the verified schedules together with Result.csv, CornerFace.csv and the limits above. Reproduce the separate study locally after the common design. Use a fresh destination for diagnostic.py.

~~~text
python -B ../outputs/Trial800/Frame/Public/verify.py ../outputs/Trial800/Frame/U800All ../outputs/Trial800/Build
python -B ../outputs/Trial800/Frame/Public/diagnostic.py ../outputs/Trial800/U800 ../outputs/Trial800/Frame/U800All ../outputs/Trial800/Frame/Balance
python -B ../outputs/Trial800/Frame/Public/verify_balance.py ../outputs/Trial800/U800 ../outputs/Trial800/Frame/U800All ../outputs/Trial800/Frame/Balance
python -B ../outputs/Trial800/Frame/Public/corner.py ../outputs/Trial800/U800 ../outputs/Trial800/Frame/Balance
~~~

### 5.05 m return-wall alternative

**A second Fe500 beam layout clears the 24 reopened shear zones in the fixed-action screen. It remains on hold for clashes, anchorage, wall transfer and interface modelling.** Use the schedules in Frame/Face for this alternative. Do not merge selection rows from Bars300 or Balance.

After verifying all 343 folder fingerprints and repeating the isolated quarter-frame checks, near.py and face.py reassess the same 16 corner spans at 5.05 m. The script uses 1.4 times the larger opposing end-strength sum divided by 5.05 m in the sway term for these spans. The implementation rescales that term by 5.35/5.05 only while designing these beams. Column and joint checks use the ordinary project overstrength. It holds the signed demand sets, original force stations, gravity term, brace-pull mechanism, member geometry and load path fixed. The beam search varies row splits and adds T36 and T40 options to the previous menu. The selected middle reinforcement is held. No new whole-building solve or revised wall-face load transfer is implied.

verify_near.py independently reconstitutes both end strengths, weighted depth, spacing, torque and shear stress, the change in capacity shear, individual column bars at the peak action, and output counts. The 1,786 beam zones, 450 column storeys and 900 joint directions show zero strength flags for these assumptions. Beam 387 START at floor 13 reaches 3.997854 MPa, only 0.002146 MPa below 4. The maximum beam use is 0.999966. Peak column interaction is 0.987049 and minimum nonroof hierarchy is 2.07250. Twelve of the 16 spans use T36 or T40 bars somewhere. At beam 404 END the revised 10T36 top and 8T40 bottom give 3.96912 MPa. The longitudinal Fe550 column substitution still requires material qualification.

NearBeams.csv gives outer and inner row counts separately. NearEnds.csv lists totals and the outer subset. NearColumns.csv and NearJoints.csv retain the column and joint screens. ColumnCoordinates_Near.csv, Lanes_Near.csv and Crossings_Near.csv record local envelopes. At zero clearance 804 of 1,800 projections remain short and all 900 orthogonal bands intersect if both run through. This trial does not detail bar terminations, anchorage or confinement through the plated core. Recheck the actual wall face, development lengths, joint cage and receiver before adopting any reinforcement.

~~~text
python -B ../outputs/Trial800/Frame/Public/near.py ../outputs/Trial800/U800 ../outputs/Trial800/Frame/Balance ../outputs/Trial800/Frame/Face
python -B ../outputs/Trial800/Frame/Public/verify_near.py ../outputs/Trial800/U800 ../outputs/Trial800/Frame/Balance ../outputs/Trial800/Frame/Face
~~~
