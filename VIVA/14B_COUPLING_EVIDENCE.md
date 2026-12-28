# Coupling beams, wall cuts and the outrigger load path

[Presentation guide](README.md) · [Plate defence](12_PLATE_DEFENCE.md) · [History evidence](../docs/source/components/nbc105/chs457_history.py.md) · [Signed wall cuts](../docs/source/components/nbc105/chs457_walls.py.md)

**Examiner question — Can a stronger coupling beam increase wall demand?** Yes. Restraint of beam elongation can introduce axial compression. This can raise the shear the beam can transfer before it loses strength. Opposite vertical actions then change the axial forces in the adjacent piers. Follow that force into the boundaries, plate and foundation. A low rotation index by itself answers none of the connection questions.

## What the two models compare

R84 uses 350 × 350 × 16 mm square tubes with 84 × 15 mm ribs. The [CHS457 trial](../components/nbc105/chs457.py) changes the active pin-ended steel legs to rib-free 457.2 × 19.05 mm circular tubes and adjusts their weight and mass. In M0 through M6 the numbers of changed legs are **0, 20, 0, 56, 36, 112 and 72**. M0 and M2 provide controls. The 28 mm plate within the 600 mm wall, openings, RC dimensions and damper locations stay fixed in that comparison. A relocated outrigger or deeper host beam needs its own model identification and results.

Each layout has 100 physical coupling beams. The explicit beam segments connect opposite jambs. Their local axes, end offsets and face locations matter when reducing forces to the clear span. An elastic analysis supplies force and displacement demands. The nonlinear hinge adds a local slip history. Neither a count of numerical segments nor a layer count gives the number of physical beams.

### What did 0.07 mean?

In the saved R84 M1 Kocaeli XY ULS **3.5 s window**, storey 7 beam 841 at W42 had these values. See the [receipt reader](../components/nbc105/chs457_history.py) and its [worked example](../docs/source/components/nbc105/chs457_history.py.md).

| Measurement | Calculation | Interpretation |
|---|---|---|
| Midspan shear deformation | 5.113733 mm | Absolute peak of the hinge channel |
| Slip divided by clear span | 5.113733 / 2,000 = 0.00255687 rad | 2.557 mrad, or 0.2557% |
| Reported index | 0.00255687 / 0.035 = 0.07305 | Rounds to **0.07**, dimensionless |
| Plastic reference expressed as slip | 0.035 × 2,000 = 70 mm | Positive backbone onset is 70.33405 mm after adding yield slip |
| Experimental chord rotation | Relative transverse motion of the two faces divided by clear span, with the test's end-rotation convention | Requires the two face kinematics and any rigid-body correction |

For the same beam in [the completed Chi-Chi window](../REPORTS/STUDIES/CHS457/History/Hinges.csv), 4.686168 mm / 2,000 mm = 0.002343084 rad. Dividing by 0.035 gives 0.066945, which also rounds to **0.07**. Use the unrounded displacement and the completed receipt for each run. Beam 469 governed the Chi-Chi rotation at 3.602436 mrad.

The Kocaeli run yielded 94 of 100 hinges. A hinge can yield well before the descending branch. The TESTED Pinching4 inputs set the additional cumulative degradation coefficients to zero. Preserve the raw history, backbone, loading direction and energy checks separately. This short R84 example cannot establish CHS457 performance, full-record damage or concrete strain. Another 0.07 in the [hinge code](../components/sections/coupling_beam_hinge.py) multiplies span/depth for effective stiffness. It has a different purpose.

## Seven primary sources and what each changes in the defence

Page numbers below count from the first page of each supplied PDF, including the Xie cover. The seven files contain 120 pages. Published duplicates are identified below so the same test programme is counted once.

### 1. Axial restraint and diagonal bars

**Ren-Jie Tsai, Richard S. Henry, Kennth J. Elwood, Shyh-Jiann Hwang and Min-Yuan Cheng** (2026, online 2025). [Dataset of diagonally reinforced coupling beams: Axial restraint and strength design](https://doi.org/10.1016/j.engstruct.2025.121759). *Engineering Structures* 349, 121759. The supplied byline spells the third given name “Kennth”. File `Dataset-of-diagonally-reinforced-coupling-beams-Axial-restraint-and-strength-design.pdf`, 16 pages, catalogue L224.

- **Inputs.** Fig. 2 on p. 3 and Tables 1–2 on pp. 4–8 cover 45 tests, 21 with some axial restraint. Passive restraints and actively imposed forces have different histories. Section 3.3 on p. 7 and Fig. 4 on p. 9 give clear span/depth 1–4 and depth/width 1–2. For the present beam these are 2,000/1,500 = **1.33** and 1,500/600 = **2.50**. The second ratio lies outside the observed range.
- **Which denominator?** Eq. (1) on p. 1 uses the two diagonal groups and nominal yield strength. Table 2 on p. 8 gives mean peak/nominal shear **1.53 unrestrained and 2.17 restrained**, with the table's hybrid exclusions. The 1.30 and 1.77 pair on p. 10 uses a different steel-strength assumption. Neither pair is a project strength multiplier.
- **Probable action.** Fig. 8 and the discussion on p. 11 lead to Eq. (5) on p. 12. The end moments include diagonal bars, developed slab and longitudinal steel, steel overstrength and maximum axial restraint. The authors require an independent estimate of restraint from interaction with the piers and diaphragm. On p. 15 they limit their proposal to span/depth below 4 and axial restraint ratio below 0.50. Check the strength basis of the normalization against Table 2 before comparing a project force.
- **Rotation and stiffness.** Fig. 7 on p. 10, Fig. 10 on p. 12 and §4.4 on p. 14 give different messages. Mean normalized stiffness was 0.11 and 0.12. Mean chord rotation capacity was 6.48% and 7.30% respectively, yet matched specimens could lose rotation capacity under restraint. The pooled means cannot set a hinge limit. The authors' proposed steel saving on p. 14 remains a research result.

**Project check.** Recover signed axial, shear and both end moments at the same instant with pier-face displacement and slab participation. Check whether the model can generate elongation and restraint before using its axial force. Keep a separate probable-strength envelope for capacity design. Verify anchorage into each pier and recheck the transferred wall forces. Do not credit extra steel twice or reduce NBC reinforcement from this dataset.

### 2. Wall shear uncertainty

**Sunai Kim and John W Wallace** (2022). [Reliability of structural wall shear design for tall reinforced-concrete core wall buildings](https://doi.org/10.1016/j.engstruct.2021.113492). *Engineering Structures* 252, 113492. File `kim2022.pdf`, 11 pages. Previously listed by title in the [wall review](../docs/validation/20261225_WALL_SHEAR_NLTHA/README.md).

The authors compared acceptance rules in Table 1, p. 2, and studied 20- and 30-storey RC buildings using closed-form and Monte Carlo estimates. Table 7 and Fig. 10 on p. 10 distinguish hazard level and uncertainty. With demand dispersion 0.50, γ = 1.5, ϕ = 1.0 and κᵢ = 1.0, the conditional MCE reliability was 94.2% below 55.2 MPa and 96.5% at or above that cylinder strength. These are study-specific conditional probabilities. M45 cube grade alone does not identify the cylinder-strength input.

**Project check.** Maintain separate RC, steel and corner contributions, with the governing case and concurrency. The steel layer, shear transfer and support continuity require independent evidence. Retain governing NBC results, the separate IS shear sensitivity and any nonlinear acceptance criteria with their own denominators.

### 3. Flanged wall deformation and lost strength

**Kristijan Kolozvari, Kamiar Kalbasi, Kutay Orakcal and John Wallace** (2021). [Three-dimensional model for nonlinear analysis of slender flanged reinforced concrete walls](https://doi.org/10.1016/j.engstruct.2021.112105). *Engineering Structures* 236, 112105. File `kolozvari2021.pdf`, 17 pages, catalogue L173.

Fig. 4 on p. 8 shows MVLEM-3D discretization for T-shaped TW2 and the U-shaped series TUA–TUD. Fig. 10 on p. 11 shows about 15% capacity overprediction in TW2 with the flange in tension. The assumed strain distribution affects this result. On p. 13 the formulation missed degradation from out-of-plane instability in TUC and web diagonal crushing in TUD.

**Project check.** Compare boundary strains on both sides of a corner, integrated pier resultants and displacement profiles along the wall under both signs of loading. Repeat at refined jamb and corner meshes before interpreting isolated shell peaks. Model convergence alone cannot clear either local failure mode. The 15% error belongs to this specimen and formulation.

### 4. Shear hysteresis and panel cyclic damage

**Kutay Orakcal, Leonardo M. Massone and Denizhan Ulugtekin** (2019). [A Hysteretic Constitutive Model for Reinforced Concrete Panel Elements](https://doi.org/10.1186/s40069-019-0365-9). *International Journal of Concrete Structures and Materials* 13, article 51. File `orakcal2019.pdf`, 23 pages.

Fig. 1 on p. 4 and the calibration on pp. 10–11 describe fixed struts, measured concrete and steel properties and cyclic RC panel loading. Fig. 9 on p. 18 compares CB3, CB4, CD4 and CE4. On p. 19 reducing the aggregate-interlock coefficient from 0.2 to 0.1 reduced predicted CB3 and CB4 capacities by about 20% and 25%. The model averaged 98% of measured shear capacity and 81% of measured hysteretic energy across the panels on p. 22.

**Project check.** Compare panel shear stress–strain loops, unloading, energy and local strains separately. The specimen labels CB3 and CB4 refer to panels. Their coefficients do not calibrate the coupling-beam hinge or steel-to-concrete connector slip.

### 5. Chevron imbalance at the beam

**Hayato Asada, Andrew D. Sen, Tao Li, Jeffrey W. Berman, Dawn E. Lehman and Charles W. Roeder** (2020). [Seismic performance of chevron-configured special concentrically braced frames with yielding beams](https://doi.org/10.1002/eqe.3320). *Earthquake Engineering & Structural Dynamics*. File `asada2020.pdf`, 21 pages.

Fig. 2 and Eqs. (6)–(7a) on p. 5 distinguish beam end restraint, axial reaction and plastic mechanisms. Fig. 3 on p. 6 contrasts three- and nine-storey steel frames. The proposed designs allowed moderate beam yielding. At the 10% in 50 years hazard, no beam deflection exceeded 1% of beam length in that study. At the 2% in 50 years hazard the authors observed fewer brace fractures and generally smaller drifts for the proposed design, p. 20.

**Project check.** For each active chevron apex, resolve the *simultaneous* axial actions in the two legs into horizontal and vertical components. Include the possibility of a yielded tension leg opposite a degraded compression leg. Retain gravity moment, host beam axial force and shear, joint restraint, column reactions and connection eccentricity. Regenerate the host list by actual common nodes if the outrigger moves. A pin release on a leg cannot remove the resultant force on its beam. Steel frame results cannot authorize yielding or force reductions at an RC joint. Keep the Annex B sensitivity visible.

### 6. Damper flexibility and the supporting structure

**R. Xie, G. W. Rodgers and T. J. Sullivan** (online 2021, print 2022). [Effect of Damper Sub-System Stiffness on the Response of a Single Degree of Freedom System Equipped with a Viscous Damper](https://doi.org/10.1080/13632469.2021.1911879). *Journal of Earthquake Engineering* 26(11), 5907–5926. File `xie2021.pdf`, 21 pages, catalogue L287.

Fig. 3 on PDF p. 5 pairs a 5% damped oscillator with a series spring and viscous damper. The ratio SR = Kd/Ks compares subsystem and structure stiffness. PDF pp. 7 and 10 describe the ratios and 20 Christchurch motions. Figs. 9–11 on PDF p. 16 include the α = 0.4 response and the linear comparison. At SR = 5 the linear displacement amplification was below 1.05. In Fig. 12(c) on PDF p. 17 the α = 0.2 case at that SR, periods ≥0.75 s and design damping ≥20% had at least 5% higher displacement than SR = 200.

**Project check.** Hold the proposed Cd = 5,200 and α = 0.4 fixed when comparing R84 and CHS457. Document the units and spring stiffness per device. Identify which attachment and support compliances already exist in the structural model before adding any series spring. Compare local velocity, device stroke, force, dissipated energy, drift and base reaction for matched inputs. The α = 0.2 example illustrates sensitivity. A single oscillator supplies no pass threshold for the tower or proof of device capacity.

### 7. Composite core and eccentric loading

**CAO Wanlin, CHANG Weihua and ZHANG Jianwei** (2008). [Study on seismic behavior of RC composite core walls with concealed steel truss subjected to combined action](https://www.iitk.ac.in/nicee/wcee/article/14_05-01-0554.PDF). *14th World Conference on Earthquake Engineering*, paper 05-01-0554. File `14_05-01-0554.pdf`, 11 pages. No DOI identified.

Figs. 1–4 on PDF pp. 2–3 show two one-sixth-scale cores, a control and a concealed truss, under 1,320 kN axial load and eccentric cyclic lateral loading. Table 2 on p. 3 gives yield loads of 358.50 and 398.45 kN and ultimate loads of 506.39 and 644.86 kN. The increases are approximately 11.1% and 27.3%. The quotient of yield to ultimate **falls** from 0.708 to 0.618. The statement on p. 4 that the ratio increased uses the opposite comparison. Use the measured columns.

**Project check.** Track simultaneous axial force, shear, bending and torque under opposite eccentricities. Here the reinforcing steel formed a truss. The experiment establishes no allowable strength increase for a continuous 28 mm plate, boundary welds, studs, anchor groups or a short pier with a fixed opening.

## Worked wall cut and limits of the evidence

The local CHS457 `Walls/Piers.csv` table contains both rows below for M1, `IS_INITIAL_Y_NEG_Eminus`, pier `Y6_Z3.8-7.6_X6-12`. Values are signed in-plane shear in kN. Each row uses simultaneous forces on one face.

| Cut | RC web | P28 steel | Corner term | Section sum |
|---|---:|---:|---:|---:|
| Bottom | 8,754.17 | 4,497.21 | −603.73 | 12,647.65 |
| Top | 8,754.17 | 4,497.21 | +925.72 | 14,177.10 |

The corner action explains the difference. Adding the plate to the section sum again would count it twice. The common shell nodes enforce compatibility. Their coincident displacements cannot demonstrate connector capacity, interface slip resistance, local buckling stability or foundation development. Keep the 36 signed static snapshots per layout separate from the modal replay under `Modes/`. Combine signed modal cut actions before CQC. Independent combined peak magnitudes cannot reconstruct a signed concurrent state.

**Defence boundary.** These seven papers inform modelling, validation and sensitivity. They leave detailing acceptance with the applicable code checks and documented project inputs. The M1 short window contained four reported main exceedances and separate sensitivity findings. A successful energy balance and a small beam rotation ratio do not close those findings. No new solver run or change of section, reinforcement or acceptance rule follows from this review.
