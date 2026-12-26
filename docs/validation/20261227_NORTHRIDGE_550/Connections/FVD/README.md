# Damper connections at beams, columns and wall joints

**Decision for Common550_CHS406x20_P36, design 20261226_235303.** Keep the device rating open. Request data for 3.5 and 4.0 MN, ±125 mm devices at the same target force law. The original 3 MN trial reaches **3.066 MN in M2** if the upper coefficient rises from 1.15 to 1.20 at the same historical check speed. This sensitivity does not predict the current building response. No new building analysis or procurement approval accompanies this check.

## Which devices and forces apply?

M0, M1, M3 and M5 have no proposed fluid viscous dampers. M2 and M4 each have 20 legs on storey 13. M6 has 20 each on storeys 13 and 25. Each tier has 8 X and 12 Y legs, each spanning 3.0 m in plan and rising 3.8 m. The 4.84149 m diagonal is the distance between model work points. The brackets, pin offsets and device end fittings determine the required installed length.

The model-matched review marks the legs as proposed and inactive. The exported nonlinear installer can replace original SHS hosts with two-node links. The elastic histories tied to 235303 explicitly exclude dampers. The reduced archive supplies the sizing numbers. No qualifying current M2, M4 or M6 nonlinear histories were found under these case folders. Reconcile retained host mass against actual device, extension and bracket weights.

| Layout | Nominal peak kN | Max archived speed m/s | 1.30 speed m/s | Design stroke mm | Saved design kN | At 1.20 Cd, fixed check speed kN |
|---|---:|---:|---:|---:|---:|---:|
| M2 | 2,283.67 | 0.13012 | 0.16916 | 51.27 | 2,937.78 | **3,065.51** |
| M4 | 2,107.84 | 0.10551 | 0.13717 | 48.58 | 2,701.48 | 2,818.94 |
| M6 | 2,167.57 | 0.11365 | 0.14775 | 45.75 | 2,782.98 | 2,903.98 |

The independent reconstruction used 144 rows from eight motion pairs in XY and YX at Cd = 4,420, 5,200 and 5,980 kN/(m/s)^0.4. The saved calculation takes 5,980 × (1.30 × maximum piston speed)^0.4 and 1.30 × maximum stroke + 10 mm. M2’s 2,645.10 kN “peak” combines the high coefficient and low-coefficient Kocaeli YX speed. Its largest directly recorded force was 2,608.23 kN. Loma Prieta XY controlled M2 stroke at 31.75 mm. The Maxwell spring stiffness is 362,478.46 kN/m, giving 8.10 mm spring extension at 2,937.78 kN. Recover piston travel from concurrent link travel minus signed F/K. Separate extrema cannot establish total link travel. [OpenSees ViscousDamper](https://opensees.berkeley.edu/wiki/index.php/ViscousDamper_Material)

As a supplementary basis, [ASCE/SEI 7-22](https://www.asce.org/publications-and-news/codes-and-standards/asce-sei-7-22/) §18.2.4.5, Eqs. 18.2-3a/b and 18.2-4a/b, p. 207, gives default upper and lower property factor limits ≥1.20 and ≤0.85. Narrower bounds need reviewed test data and peer acceptance. The project’s upper Cd of 5,980 falls below 6,240 under that assumption. At 6,240 the trial 3 MN corresponds to 0.16027 m/s. Determine tested limits for stiffness and other parameters too. Section 18.2.4.6 makes 130% travel and velocity provisions conditional on redundancy. Resolve applicability for the sparse outrigger tiers. Sections 18.2.1.2 and 18.4.2–3 require elastic connection response and a separate force-controlled check using 1.20 times average MCER seismic forces with applicable gravity actions. Do not multiply the already enveloped peak by another 1.20 as a substitute. No NBC acceptance is inferred.

## Transfer at each end

[Legs.csv](Legs.csv) lists each work point, conditional solver tag and adjoining members. Tension pulls node i toward j, with equal reverse action at j. Compression reverses both. The stored lower-end components use the saved historical design demand. [JointBounds.csv](JointBounds.csv) enumerates independent T/C combinations at each node for that basis. These are bounds, without simultaneous CHS, gravity or frame forces.

- **Upper beam.** Two legs meet each 550 × 1,000 mm beam apex. Provide separate articulated forks feeding one stiffened saddle with an anchored collector and confined reinforcement. For M2 the geometric H and V coefficients are 3/L and 3.8/L, giving 1,820.38 and 2,305.82 kN per leg. Opposite axial signs bound horizontal transfer at 3,640.76 kN. Equal signs bound vertical transfer at 4,611.63 kN. These maxima are mutually exclusive. The archive’s largest absolute M2 apex vertical action was 633.28 kN with 189.07 kN concurrent horizontal action. Recover full simultaneous trajectories before reducing any bound. The 4,185 mm² per-side tie estimate covers only the saved horizontal pull at 0.87 × 500 MPa. Check combined bending, axial force, local shear, torsion, strut-and-tie transfer, breakout and development including eccentric pin moments.
- **Lower columns.** Each tier has four 1,100 mm and six 1,250 mm square column joints. At every such M4/M6 joint two CHS members share the FVD connection region. Trace the pin load through an independent bracket and embedded collector into the confined joint core and column cage. Check both CHS force vectors, floor beams, biaxial moments, joint shear, axial reversal, anchorage and cage clearance at the same time step.
- **Lower walls.** Six P36 wall points per tier take ten legs. Four receive perpendicular legs and two receive one leg. Equal-sign M2 legs at a shared wall give a resultant bound of 5,281.55 kN. Verify orthogonal brackets, collector welds, plate bending and buckling, boundary anchorage, studs and concrete breakout together. No direct rigid-load-transfer assumption is verified.

## Preliminary pin and clevis

Reproduced the FVD trial from `components/nbc105/chs457_connections.py` independently. Assume Fy 345 and Fu 450 MPa pending thick-section certificates. Each end uses one rectangular 80 mm eye and two 40 mm cheeks, width 350 mm, centred hole D + 1 mm, 125 mm clear end distance and 5 mm gap each side. The 170 mm stack excludes retainers and spherical bearing housing. The table gives separate lug utilization and elastic pin index at full candidate ratings.

| Pin mm | 3.5 MN lug / pin | 4.0 MN lug / pin | 4.0 MN pin with 10 mm gaps |
|---|---:|---:|---:|
| 180 | 0.767 / 0.819 | 0.877 / 0.936 | 0.981 |
| 190 | 0.815 / 0.712 | 0.932 / 0.814 | 0.851 |
| 200 | 0.870 / 0.624 | 0.994 / 0.713 | 0.744 |

[AISC 360-22](https://www.aisc.org/aisc/publications/current-standards/aisc-360/) §§D2(a), D5.1–2 and J7, pp. 16.1-35–36 and 16.1-148, govern the trial lug checks for gross yielding, tensile and shear rupture, geometry and pin bearing. The 180 mm pin leaves 84.5 mm effective width per side. Tensile rupture controls at 4,563 kN. A larger bore reduces the net section. The independent elastic pin diagnostic uses M = F × cheek-centre span / 4, σ = 32M/(πD³), τ = 4F/(6A) and index √(σ² + 3τ²)/(0.9Fy). Combining two separate stress maxima gives a conservative indicator for this idealization. Actual load distribution through bushes, pin bending, cheek spreading, fatigue, compression stability, welds, embedment and rotational clearance all remain open.

**Supplier request.** Obtain thrust and stroke envelopes including thermal reserve, upper/lower force laws, measured series stiffness, relief behavior, peak speed, cyclic energy and temperature, pin/eye/bearing drawings, misalignment limits, end stops, manufacturing tolerances and qualification, prototype and production data under ASCE 7-22 §18.6. A spherical articulation at each end is a documented chevron detail. [Taylor Devices, §4.4](https://taylordevices.com/wp-content/uploads/68-History-Design-Application.pdf#page=18) Require actual bracket geometry and approval of the complete load path before selecting a device.

## Reproduction

Run audit_fvd.py (local package) with Python 3.10+ beside the original output folders. It checks the model and reduced report hashes and writes [source fingerprints](SourceHashes.json), [all archive cases](ReducedCases.csv), [demand envelopes](LegEnvelope.csv), endpoint files and [fork calculations](Forks.csv). Tags are conditional on the reviewed ordering in each exported nonlinear runtime. Use the layout and model identity with each tag. No solver is launched.
