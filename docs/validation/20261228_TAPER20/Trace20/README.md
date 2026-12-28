# Where the P36 strain and wall ratios came from

The three displayed ratios can be reproduced. Their denominators represent different physical checks. **M6 beam 287 exceeded the steel yield reference. M5's composite pier demand exceeded a bare-concrete wall comparison. The records cannot establish the ultimate capacity of either member.** These are shortened Loma Prieta XY runs, 4.355–9.855 s, at 0.00001 beam axial multiplier and 2.5% nominal inherent damping. They precede Taper17.

## M6 · A beam segment and its connection

Floor 13 beam 287 measures 1,100 mm wide by 1,150 mm deep. Its four segments run at X = 6 m and Z = 51.8 m from Y = 0 to 6 m. Devices 710013 and 710014 meet at node 3938, Y = 3 m. Each row below is the largest absolute bar strain anywhere on that segment. Stress is an independent envelope at the same fiber. The recording does not prove simultaneous peaks.

| Segment | Section | End and bar | Node | Y (m) | Tensile strain (%) | Strain / yield | Absolute peak stress (MPa) |
|---|---|---|---|---:|---:|---:|---:|
| 100395 | 300030 | I top | 1307 | 0.0 | 2.50910 | 9.12163 | 610.86 |
| 100396 | 300031 | I top | 3937 | 1.5 | 0.24960 | 0.90740 | 494.72 |
| **100397** | **300031** | **J bottom** | **3939** | **4.5** | **1.92350** | **6.99274** | **577.92** |
| 100398 | 300032 | J bottom | 1308 | 6.0 | 1.98726 | 7.22453 | 578.49 |

- The **6.99274** applies to the end **1.5 m from the damper apex**. At the apex itself the two adjacent segment ends 100396 J and 100397 I reached 0.16758 and 0.16781 times yield. The largest value on beam 287 occurred at node 1307. Selecting a receiver segment gives a different result from selecting its actual connected end or the entire beam.
- The [Steel02 material](https://openseespydoc.readthedocs.io/en/latest/src/steel02.html) uses the saved yield strength 550 MPa and initial tangent 199,947.9615 MPa. Yield strain is 0.0027507157. In Beam_Peak_Bar_J_Bottom.out the 147th element in Full_Recorder_Index.json is 100397. Its peak strain of 0.01923503 divided by this yield strain gives 6.9927364. Its recorded peak stress is 1.05077 times yield strength. With post-yield hardening the stress ratio and strain ratio need not coincide.
- A yield exceedance indicates inelastic demand. A check of rupture, low-cycle damage, rotation capacity, shear, anchorage and confinement requires separate evidence. Preserve the recorded material parameters for comparisons. The project takes transition coefficient cR2 = 0.0015 from its PEER 2015/12 Appendix B.3 card. It differs from the generic OpenSees recommendation of 0.15 and warrants calibration review. It has no role in the arithmetic of Fy/E. A different cyclic material changes response and needs a fresh analysis.
- Research_Material_Assignment_V161.json contains a specimen wall yield of 402.725 MPa and provenance text mentioning Fe500. The designed branch uses the matched reinforcement design's 550 MPa for [wall SteelMPF](https://github.com/bikenshrestha2024/etabs-opensees-thesis/blob/4f7ca733d5a27a6349311f4e32dee87e225aecb5/components/nonlinear_time_history/designed_reinforcement.py#L267-L272) and for beam Steel02. The wall bar check in record_demands.py lines 151–155 uses the design modulus of 200,000 MPa. The beam strain ratio uses the saved 199,947.9615 MPa instead. Neither difference changes the wall shear equations.
- Across the 3,300 M6 XY beam segments the largest strain came from beam 538, element 101582 J top at storey 17, 3.30532% or 12.01623 times yield. M6 YX peaked at beam 544, element 101606 J top at storey 18, 2.49173% or 9.05848 times yield. These results include beams away from the device locations.

[All bar locations on beam 287](Beam287.csv) · [Per-window envelope and counts](BeamWindows.csv) · [All segments, compressed CSV](BeamStrains.csv.gz)

## M5 · Storey 2 wall Y12_Z4-8_X6-12

The only pier on this plane has a 6,000 × 600 mm gross section and one 36 mm plate. At 3.3075 s into the window, or 7.6625 s on the source record, the signed simultaneous wall cut reached −28,358.287 kN across 2,286 saved states. The cut includes both the reinforced concrete and the plate. The link component was zero. The model's concrete is M45. The plate strength assumption is 345 MPa, separate from the Fe550 bars.

| Displayed comparison | Numerical basis | Meaning |
|---|---|---|
| 2.36750 | 9.84663 / 4.15909 MPa | Total shear × 1,000 divided by 600 × 4,800 mm², then divided by 0.62√45. This applies the whole demand to the RC effective area. |
| 2.32765 | 1,462.508 / 628.319 mm² per 125 mm | Arithmetic extension of the RC horizontal reinforcement equation above its stress ceiling. Two Ø20 bars per spacing provide the denominator. |
| 0.91613 | 1.30 × 28,358.287 / 40,240.8 kN | Project comparison that assigns the whole shear to the plate alone. The project 1.30 factor applies to the comparison. |
| 0.34732 | 13,976.495 / 40,240.8 kN | Peak recorded plate shear alone divided by the same assumed plate resistance, without 1.30. |

The [NBC 105:2025 Annex A §5.2, printed p. 77](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=100) procedure addresses factored shear. For an applicable RC design case above the maximum stress, the section requires redesign. The native Wall_Pier_Checks.csv correctly leaves the required area blank. The later comparison table extrapolates the equation with 18,295.379 mm² of vertical steel, pₜ = 0.508205%, β = 10.28121 and τc = 0.515827 MPa. Treat the derived area as diagnostic only. Neither enlarging the bars to this value nor applying this one raw window as a factored design case resolves the wall check.

The 40,240.8 kN plate comparison uses 0.90 × 0.60 × 345 × 36 × 6,000 / 1,000. [AISC 341-22 §H6.5b–c, printed p. 9.1-126](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=180) conditions this web strength on stiffening and plate buckling verification. This trace establishes neither applicability to the modeled wall nor transfer and connection capacity.

**Checking the load split.** At 3.3000 s on the 0.02 s member history, the signed total was −28,255.53 kN and the plate share −12,866.71 kN. The signed difference of −15,388.82 kN exceeds the 11,978.17 kN gross RC comparison by a factor of 1.28474. It is also the largest absolute difference across the 276 synchronized samples. Even at the unsampled 3.3075 s peak, the most negative possible plate value from the entire envelope was −13,378.34 kN. This bounds the remaining shear magnitude from below by 14,979.95 kN, or 1.25060 times that same RC reference. This bound does not assume the two peaks occurred together. Treat both comparisons as reasons to investigate actual RC–plate sharing. They are not determinations of residual strength.

M5 XY lacks simultaneous plate axial force and moment. The available pier totals cannot replace those channels. Keep the original demand and repeat this window with all plate actions before assessing their interaction. The shear recorder reads element global resisting forces and sums simultaneous contributions. The two reported wall ratios contain no explicit damping multiplier. The prescribed damping affects the solved history itself.

[Wall inputs and ratios](WallM5.csv) · [Synchronized wall and plate shear](WallSamples.csv)

## Reproducibility

The snapshot contains 17 completed P36 windows, including 14 Loma Prieta and three Gorkha windows, with 56,100 segment results. The script reads only completed case directories. It verifies the achieved duration, recorder coverage, precise material basis and calculated ratio for every segment against Member_States.csv. [Source hashes](BeamSources.csv) bind the per-window files to model and motion identities. A reported first-yield time is an upper bound for onset within the recorder period. An envelope carries no timestamp for peak strain. Repeated corner peaks are retained in Beam287.csv. The compressed table selects one of any tied governing locations.

Use Python 3.12 with NumPy and a fresh output directory. Run `python -B beam_strains.py CASES OUTPUT` followed by `python -B trace_flags.py CASES OUTPUT`. CASES denotes the original Depth650_4000/Cases root. The second command needs the original M5 member-history binary and reinforcement design. It reads the binary through a read-only memory map. The scripts use one numerical thread and below-normal priority on Windows.

Source trace at repository commit 4f7ca733

- [Recorded beam locations](https://github.com/bikenshrestha2024/etabs-opensees-thesis/blob/4f7ca733d5a27a6349311f4e32dee87e225aecb5/components/nonlinear_time_history/full_recorders.py#L186-L195), [yield and state calculations](https://github.com/bikenshrestha2024/etabs-opensees-thesis/blob/4f7ca733d5a27a6349311f4e32dee87e225aecb5/components/nonlinear_time_history/member_states.py#L119-L151), [Steel02 card](https://github.com/bikenshrestha2024/etabs-opensees-thesis/blob/4f7ca733d5a27a6349311f4e32dee87e225aecb5/components/nonlinear_time_history/designed_reinforcement.py#L188-L198).
- [Simultaneous wall cut](https://github.com/bikenshrestha2024/etabs-opensees-thesis/blob/4f7ca733d5a27a6349311f4e32dee87e225aecb5/components/nonlinear_time_history/wall_coupling_checks.py#L153-L198), [RC equations](https://github.com/bikenshrestha2024/etabs-opensees-thesis/blob/4f7ca733d5a27a6349311f4e32dee87e225aecb5/components/nbc105/annex_a_rc_detailing.py#L102-L136), [extrapolation and plate checks](https://github.com/bikenshrestha2024/etabs-opensees-thesis/blob/4f7ca733d5a27a6349311f4e32dee87e225aecb5/components/nonlinear_time_history/record_demands.py#L230-L291), [plate alternative](https://github.com/bikenshrestha2024/etabs-opensees-thesis/blob/4f7ca733d5a27a6349311f4e32dee87e225aecb5/components/nonlinear_time_history/aci_wall_shear.py#L97-L105).
