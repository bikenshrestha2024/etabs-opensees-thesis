# CHS457 coupling beams at unchanged openings

[Linear study](CHS457.md) · [Calculation guide](../source/components/nbc105/chs457_coupling.py.md) · [Checks](../source/tests/test_chs457_coupling.py.md) · [Axial restraint and wall demands](../../VIVA/14B_COUPLING_EVIDENCE.md)

**The common trial clears the six ESM diagonal-area flags on saved forces.** All six were in M5. ULS MRSM remains below one, with a peak of 0.987357. This is a reinforcement proposal at fixed demand. The recorded OpenSees inputs, R84 histories, beam dimensions, openings and P28 wall plates remain unchanged.

**Design release remains open.** The separate IS initial P–Delta comparison has 542 entries above one. Overlapping hoop sets leave as little as 7 mm between parallel hoop surfaces. Strength of the surrounding walls and joints, the effects of changing the steel, and development through congested zones still require verification. Keep the original run and its six flags visible alongside this trial.

## Six signed actions

Each row occurs on **both X6 and X12**, with Eminus and Eplus respectively. The numbering identifies the wall line, with gap limits measured along X. P is tension-positive, negative M denotes hogging. V and M are the concurrent in-plane section resultants at the named face. The ESM cases here are in the DL + 0.3 LL ± Ex family. Axial restraint receives no favorable strength credit.

| Storey, gap (m) | Face | P (kN) | V (kN) | M (kN·m) | Original per diagonal | Trial per diagonal | Angle | Original → trial at same face |
|---|---|---:|---:|---:|---|---|---:|---:|
| 1, 8–10 | Left | −749.23 | +2,336.07 | −2,224.72 | 14 D25 | 24 D20, 3 × 8 | 26.75° | 1.001283 → 0.919128 |
| 5, 14–16 | Right | −984.77 | −3,665.18 | −3,606.52 | 14 D32 | 16 D32, 2 × 8 | 23.25° | 1.004409 → 0.925113 |
| 6, 8–10 | Left | −909.85 | +3,616.84 | −3,550.97 | 21 D25 | 14 D32, 2 × 7 | 24.75° | 1.002191 → 0.984200 |

The new maximum ULS ESM index occurs in M5 on X6, storey 1, gap 14–16 m, right face. The largest ULS MRSM bound occurs in M5 on X12 at the same storey, gap and face. Neither peak belongs to the original six. The ESM margin is about 0.49% at the governing beam. A change in demand can reverse this finding.

## Common schedule across M0–M6

One schedule covers 100 physical 600 × 1,500 mm beams per tower. Each has a 2,000 mm clear span, two explicit model segments and two wall faces. For sizing, each action is evaluated at its own face before selecting the maximum. There are 700 layout-member pairs, 46 cases per pair and 64,400 face evaluations per schedule. The 12 spectral cases use preload plus absolute component bounds. They cannot supply concurrent signed time histories.

| Layout | Gravity | Factored gravity | ESM ULS | MRSM ULS | ESM SLS | MRSM SLS | Separate IS initial |
|---|---:|---:|---:|---:|---:|---:|---:|
| M0 | 0.2011 | 0.2514 | 0.9870 | 0.9099 | 0.8091 | 0.7455 | 1.4588 |
| M1 | 0.2023 | 0.2529 | 0.9656 | 0.9576 | 0.7658 | 0.7657 | 1.4017 |
| M2 | 0.2013 | 0.2518 | 0.9870 | 0.9108 | 0.8091 | 0.7462 | 1.4590 |
| M3 | 0.2014 | 0.2518 | 0.9834 | 0.9736 | 0.7764 | 0.7744 | 1.4303 |
| M4 | 0.2007 | 0.2509 | 0.9582 | 0.9422 | 0.7637 | 0.7586 | 1.3910 |
| M5 | 0.2106 | 0.2644 | 0.9951 | 0.9874 | 0.7809 | 0.7795 | 1.4558 |
| M6 | 0.2006 | 0.2507 | 0.9633 | 0.9479 | 0.7652 | 0.7609 | 1.4000 |

Entries are maximum diagonal demand divided by proposed steel area. SLS uses the same strength denominator and still needs separate serviceability checks. MRSM governs the project's ULS comparison. ESM remains a reference and an additional sizing screen. IS 16700:2023 §7.2(d) initial stability actions were tabulated separately. Their original 560 exceedances and peak 1.484855 reduce to 542 and 1.458980. This count measures diagonal demand under those initial actions. It is distinct from a building stability check and from the separate §8.5.8 shear comparison. No Annex B or IS shear finding is cleared here.

### NBC calculation and detailing

The source is the Government of Nepal, Ministry of Urban Development, Department of Urban Development and Building Construction, [NBC 105:2025, Seismic Design of Buildings in Nepal, second revision](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf). References use printed pages. The supplied edition has the diagonal provisions on PDF pp. 101–103.

- **Actions.** Annex A §5.5(2), pp. 78–79, Eq. 5.5.2(a) gives a trigger of 0.1√45 × 2,000/1,500 = 0.8944 MPa for earthquake-induced shear stress. This trial checks diagonal groups in every beam, including below that threshold. Eq. 5.5.2(b) gives shear steel per group. The project extends it to include moment and axial demand, with no extra clamping credit.
- **Project equilibrium screen.** With forces in kN, M in kN·m and clear span L in m, take V* = max(|V|, 2|M|/L). The required area per diagonal in mm² is 1,000 × (V*/sin θ + |P|/cos θ)/(1.74 × 500). The equivalent moment shear and absolute axial term are explicit modelling assumptions. They preserve the existing [project check](../../components/nbc105/combination_checks.py) and use the same face and combination throughout. This is no substitute for a full sectional interaction or probable-strength assessment.
- **Bars and development.** Annex A §5.5(2–3), pp. 79–80, Fig. 5-1, calls for at least four bars of at least 8 mm per diagonal, special confinement and 1.5 times tension development into each adjacent wall. Table 4.3 on p. 74 gives 36 diameters for Fe500 in M40 and above. Thus M45 straight extensions along each bar are 864, 1,080, 1,350 and 1,728 mm for D16, D20, D25 and D32. Keep diagonal paths in opposite leaves either side of the centred 28 mm wall plate. There is no plate in the coupling beam.
- **Confinement.** Annex A §4.3, pp. 67–69, spacing and Eq. 4.3.3, together with §5.5 impose the applicable special hoop checks. The project uses an outside cage envelope and adds 40 mm each side for the gross-area proxy. Maximum hoop leg 300 mm. D16 hoop area is 201.06 mm² against at most 199.80 mm² calculated for the proposed sets. Full hook, bend, interlock and tolerance checks remain open.
- **Roof.** At all four roof openings the old 12 D20 at 31° projected about 516 mm beyond the roof. The proposed 27 D20 per diagonal at 13.5° uses a 3 × 9 arrangement and D16 overlapping hoops at 50 mm. The projected margin becomes 45.95 mm. Across all openings the minimum face cover is 40.06 mm, the minimum gap to each of the plate and outside wall reinforcement envelopes is 26 mm and the minimum projected return clearance is 272.69 mm. The cover margin is too small to absorb unspecified construction tolerances.
- **Weight and dependencies.** The trial changes 72 positions, including 64 where the original outer gap was under the project's 25 mm coordination target. The diagonal bar volume rises by about 1.190 m³ per tower, excluding transverse steel. Reconcile any net extra mass against the RC unit weight convention. Revisit opening reinforcement under §5.6, plate connectors, splitting, congestion, probable beam-end moments and wall demands, then regenerate the hinge definitions and compare complete analyses before adopting changes. The linear postprocessor does not change a mass matrix or hinge.

### Why the two supplied papers change the interpretation

A. Lepage, R. D. Lequesne, A. S. Weber-Kamin and S. Ameen (2022), *Chord Rotation Capacity of Diagonally-Reinforced Concrete Coupling Beams*, 12th National Conference in Earthquake Engineering, Salt Lake City, paper 10806. The [authors' university publication record](https://ceae.ku.edu/sites/ceae/files/attached-files/Lequesne%20CV%202024.01.pdf#page=11) lists the conference contribution. No DOI was established for the supplied five-page paper. The later [ACI journal publication](https://www.concrete.org/publications/internationalconcreteabstractsportal.aspx?id=51739092&m=details) is a separate version.

Table 1 and note (a), p. 2, reduce a database of 60 to 27 specimens. Integral slabs and excessive or undocumented restraint are among the exclusions. Capacity measures mean positive and negative chord rotations at 80% post-peak shear. Table 2 and Eqs. (2)–(3), p. 3, and Figs. 2–4, p. 4, use the span/depth ratio and normalized transverse spacing. The simplified estimate gave mean measured/predicted 1.03 with reported coefficient of variation 0.11. The authors recommend span/depth 1–4 and normalized pitch 2–8. Our span/depth is 1.33. With nominal Fe500 substituted solely to screen applicability, 44 of 100 positions fall below the normalized pitch range. Measured yield strength, slab interaction and restraint remain unresolved. No empirical chord-rotation capacity or increase in hinge limits has been assigned.

Ashwin Poudel, Shahedreen Ameen, Rémy D. Lequesne and Andrés Lepage (2021), [Diagonally Reinforced Concrete Coupling Beams: Effects of Axial Restraint](https://doi.org/10.14359/51732991), *ACI Structural Journal* 118(6), pp. 293–304. See [ACI's publication record](https://www.concrete.org/publications/internationalconcreteabstractsportal.aspx?i=51732991&m=details). Table 1 on p. 294 describes two matched pairs at span/depth 1.9 with Grade 420 or 830 diagonal bars. Tables 4–5 on p. 300 and conclusions on p. 302 show approximately 30% and 15% greater strength for restrained specimens while average chord capacity fell by about 9% and 2%. Earlier buckling and damage accompanied restraint. The peak forces and chord rotations belong to the tested geometry and loading apparatus. For the project, obtain signed axial force with beam-end actions and relative wall-face kinematics. The [archived local slip/span index](../source/components/nbc105/chs457_history.py.md) cannot supply the experimental chord-rotation definition. No nonlinear building analysis was run for this reinforcement screen.
