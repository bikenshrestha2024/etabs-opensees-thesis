# Opening 462 • Shear reversal and calibration evidence

## What the 643 kN difference measures

At 0.35078125 s the [storey 13 cut](m6_joint_inertia.py.md) with a prescribed 0.3% drift history and fixed 2.5 ms motion sampling gave the following results. Both integrations started the refinement interval from a common history through 0.35 s.

| Integration step | Accepted spring slip | Signed shear |
|---|---:|---:|
| 0.15625 ms | 13.32813 mm | −0.311 kN |
| 0.078125 ms | 13.33185 mm | +643.019 kN |

The **643.331 kN** difference compares two histories. Each force can be reproduced by driving the original spring with its own sequence of accepted slips, including intermediate points. The [replay](m6_hinge_replay.py.md) establishes sensitivity at reversal. The [joint checks](coupling_scan.py.md) and [wall scans](wall_scan.py.md) examine changes on reassembly within each solution. Passing these checks leaves the time-step question open. This local experiment cannot establish the response of the full Kobe tower.

The [original section](../../components/sections/coupling_beam_hinge.py) and [assembly](../../components/model/lintel_beam_hinge.py) put a vertical zero-length spring between elastic Timoshenko halves. For a clear span of 2.00 m, depth of 1.50 m and width of 0.60 m, the ratio L/h is 1.33, gross area is 0.90 m² and gross in-plane inertia is 0.16875 m⁴. With the candidate strength of 713.52 kN and spring stiffness 200 times 700,469.92 kN/m, the spring reaches yield in just **0.005093 mm**. The observed slip difference is about 73% of that distance. The two paths can also have different reversal points.

The factor 200 is a numerical choice. The original [OpenSees Hysteretic](https://openseespydoc.readthedocs.io/en/latest/src/Hysteretic.html) settings use unit pinching factors, zero damage coefficients and zero unloading degradation exponent. Halving the stiffness multiplier to 100 increased the replay discrepancy to 676.62 kN. Reducing it to 50 left 363.76 kN. Neither experiment resolves the coupled equations with the changed spring.

## Which stiffness belongs to the spring?

Two published approaches assign different fractions of the deformation to shear. With restrained end rotations, use the small-displacement compliance check

`1 / K = L³ / (12 EI) + L / (G Av) + 1 / Kh`.

Here K is the assembled transverse stiffness and Kh is the midspan spring stiffness. The table gives **calculated** member targets before adding a separate spring, using Ec ≈ 33.541 GPa. The last column is the shear fraction of the elastic displacement.

| Basis | EI / (Ec Ig) | G Av / (Ec Ag) | K in kN/m | Shear |
|---|---:|---:|---:|---:|
| PEER TBI, original beam | 0.09333 | 0.40000 | 700,470 | 11.60% |
| PEER/ATC short beam, gross area assumption | 0.15000 | 0.10000 | 690,718 | 45.76% |
| PEER/ATC short beam, rectangular effective area | 0.15000 | 0.08333 | 632,800 | 50.31% |

- The TBI Working Group, chaired by R. Hamburger and J. Moehle, [*Guidelines for Performance-Based Seismic Design of Tall Buildings*, version 2.03, PEER Report 2017/06 (2017), Table 4-3, PDF p. 73](https://peer.berkeley.edu/sites/default/files/publications/tbi-working-group-led-by-co-chairs-ron-hamburger-and-jack-moehle_10.9.2017.pdf#page=73), gives min(0.07 L/h, 0.30) Ec Ig and the **product** 0.4 Ec Ag. Applying a second shear-area correction would change that recommendation. The original 200× spring in series reduces the assembled value to about 696,985 kN/m.
- PEER and Applied Technology Council, [*Modeling and Acceptance Criteria for Seismic Design and Analysis of Tall Buildings*, PEER/ATC-72-1 (2010), §4.3.5, items 3–4, p. 4-39](https://peer.berkeley.edu/sites/default/files/peer-atc-72-1_report.pdf#page=171), recommend 0.15 Ec Ig and **modulus** 0.1 Ec for L/h ≤ 1.4. They expect comparable shear and flexural contributions at yield. The two area conventions above are implementation alternatives. [OpenSees guidance](https://opensees.berkeley.edu/wiki/index.php/Elastic_Timoshenko_Beam_Column_Element) gives Av = 5 Ag / 6 for a solid rectangle. Check the [local shear direction and area](https://openseespydoc.readthedocs.io/en/latest/src/ElasticTimoshenkoBeam.html) in the actual assembly.

For a finite spring, subtract the compliance already provided by both halves from the chosen target compliance. The remainder must be positive to represent a passive spring. Verify assembled stiffness by a restrained unit-displacement test. If the halves already supply the full target compliance, adding another spring with that same shear compliance counts shear twice. Changing the elastic slip also requires shifting each plastic backbone point to preserve its plastic offset. Matching the elastic target alone leaves unloading, pinching and energy loss unverified.

## Experimental limits and source trail

- D. Naish, A. Fry, R. Klemencic and J. Wallace (2013), [*Reinforced Concrete Coupling Beams—Part II: Modeling*](https://doi.org/10.14359/51686161), ACI Structural Journal 110(6), pp. 1067–1076, Figs. 5(b) and 6, Table 5 p. 1074. The [project transcription](../../docs/source/components/sections/coupling_beam_hinge.py.md) records plastic rotation limits 0.045 and 0.065 rad and residual fraction 0.30 for the lower shear-stress row with diagonal reinforcement and L/h ≤ 2. The table locator and values come from the project's private-copy review. The paper's cited full-scale stiffness range of L/h = 2–4 excludes 462. The short-beam alternative above comes from PEER/ATC. A plastic envelope supplies no unique cyclic unloading law.
- J. W. Wallace, N. A. Tauberg and K. Kolozvari (2019), [*Ductile Reinforced Concrete Coupled Walls: FEMA P695 Study*](https://www.pankowfoundation.org/news/new-research-report-provides-enhanced-insights-on-newly-defined-lateral-force-resisting-system/), UCLA, CPF 06-17, [§3.1.3, Fig. 3.7 p. 58](https://www.acifoundation.org/Portals/12/Files/PDFs/FEMA-P695-Final-Report.pdf#page=66) and [Fig. 3.8 p. 60](https://www.acifoundation.org/Portals/12/Files/PDFs/FEMA-P695-Final-Report.pdf#page=68). The study calibrates a midspan [Pinching4](https://openseespydoc.readthedocs.io/en/latest/src/Pinching4.html) spring and elastic beam against different specimens and slab conditions. Its first point at 0.001 L would give **2 mm** here, exceeding the original assembled elastic displacement of about **1.024 mm** at 713.52 kN. Transferring those spring coordinates alone would change the initial member stiffness.
- A. Lepage, R. D. Lequesne, A. S. Weber-Kamin, S. Ameen and M.-Y. Cheng (2023), [*Chord Rotation Capacity and Strength of Diagonally Reinforced Concrete Coupling Beams*](https://doi.org/10.14359/51739092), ACI Structural Journal 120(6), pp. 137–150, abstract. Their 27-test database links deformation capacity to aspect ratio and transverse detailing. M.-Y. Cheng, R.-J. Tsai, J.-C. Hung and R. S. Henry (2025), [*Cyclic Responses of Axially Restrained Diagonally Reinforced Coupling Beams*](https://doi.org/10.14359/51744395), ACI Structural Journal 122(3), pp. 105–117, abstract, tested six beams with L/h = 2. Check axial restraint, wall-face rotations and slab continuity explicitly before transferring a specimen calibration to this shorter beam.
- The [project diagonal design check](../../docs/source/components/sections/lintel_diagonal_design.py.md) uses a demand-based estimate. Confirm actual diagonal bars, confinement, anchorage and earthquake-only shear under NBC 105:2025 Annex A §5.5. [ASCE/SEI 41-23, *Seismic Evaluation and Retrofit of Existing Buildings*](https://www.asce.org/publications-and-news/codes-and-standards/asce-sei-41) refers to ACI 369 for concrete. A numerical match here provides no ASCE or NBC acceptance finding.

## Evidence for advancing to tower runs

Follow Applied Technology Council for NIST (2017), [*Guidelines for Nonlinear Structural Analysis for Design of Buildings, Part I – General*, NIST GCR 17-917-46v1](https://doi.org/10.6028/NIST.GCR.17-917-46v1), [§§5.2.2.2–5.2.3, pp. 5-6–5-7](https://nvlpubs.nist.gov/nistpubs/gcr/2017/NIST.GCR.17-917-46v1.pdf#page=88). Halve the integration step while holding the initial state, excitation samples and interpolation fixed. Solve the coupled model independently at both resolutions. Compare signed histories at common times, all-step peaks, reversal timing, integrated cyclic work, opening 710, cut shear, wall strain and joint residuals. Record elapsed time per simulated second and rejected attempts separately. Repeat under higher drift in both Kobe orientations with the same settings. Document any chosen comparison tolerances as study criteria and keep unresolved results provisional.
