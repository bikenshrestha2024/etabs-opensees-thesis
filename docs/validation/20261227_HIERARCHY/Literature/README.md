# Reading guide for the M0–M6 comparison

[Page index](Pages.csv) covers 232 PDF pages in nine works, using the PDF sequence including covers. Each row gives the topic, the study’s scope limit, extraction status and a DOI link. The index points to evidence. It does not establish acceptance of a section, weld, anchor or earthquake record.

## Why beam forces can change

1. [Batoz and Ben Tahar, 1982](https://doi.org/10.1002/nme.1620181106), PDF pp. 9–20, Figs. 3–20. The four-node discrete Kirchhoff quadrilateral was checked against patch, rectangular, distorted and curved plate problems. The paper reports useful convergence without a guarantee of monotonic improvement. Test slab deflection and moment separately at multiple mesh sizes. A thin-plate benchmark alone cannot validate membrane action, slab-to-frame offsets or cracking.

2. [Lu et al., online 2017](https://doi.org/10.1080/13632469.2017.1297269), PDF pp. 9–12, Tables 1–2 and Figs. 5–6. A flat shell combines membrane and plate interpolation with an updated geometry formulation. In Table 2 under load P on mesh (a), normalized response was 0.076 for the studied MITC4 implementation and 0.904 for NLDKGQ against a theoretical 1.0. The authors attributed the slender beam discrepancy to membrane locking. Those figures are specific to that benchmark. A measured slab load share in this tower needs its own mesh and element comparison. Verify the actual element name in the executable, including the distinction between DKGQ and NLDKGQ.

3. [Masoudi and Khajevand, 2020](https://doi.org/10.1007/s10518-020-00907-y), PDF pp. 11–15, 21–29, Figs. 5–11 and 18–26, Eq. 1. Layered slab and fibre beam subassemblages capture restraint of elongation. The authors checked a cyclic experiment before their monotonic parametric runs. At 1% longitudinal steel and 1% beam chord rotation their example gives summed interior-joint overstrength ratios of 1.38 in the middle frame and 1.32 on the side. Section, location and rotation matter. Use the actual longitudinal bars, gravity state, axial force, slab engagement and both bending signs for the column hierarchy. Keep chord rotation separate from storey drift.

4. [Arroyo, Bonett and Caballero-Castro, 2026](https://doi.org/10.1002/esp4.70056), PDF pp. 7–15, Tables 2–7 and Figs. 6–11. Three five- and seven-storey RC buildings were tested with five slab representations and 22 simultaneous pairs. Relative to nonlinear slabs, LS25 gave the closest column base forces, LS50 generally suited drifts and LS100 best reproduced peak floor acceleration. Gross stiffness overpredicted some column shears. Use multiple response measures. These low-rise trends cannot set one stiffness value for the tower. [Associated dataset identified on p. 15](https://doi.org/10.5281/zenodo.17478025).

## Where the force goes

5. [Moehle, Hooper and Meyer, NIST GCR 16-917-42](https://doi.org/10.6028/NIST.GCR.16-917-42), PDF pp. 14–24 and 35–38, §§5–6 and 9. This practice guide distinguishes floor inertia from force transferred between vertical systems. For a response spectrum, form each transfer quantity within its mode before modal combination. Page 16 gives a commonly used 0.15–0.50 range for cracked in-plane stiffness at design-level shaking. That range cannot set out-of-plane flexural stiffness. At each outrigger and opening, resolve the chord, collector, wall and joint actions and check compatible anchorage. The guide follows US provisions.

6. [Piluso, Fabbrocino and Pisapia, 2026](https://doi.org/10.1007/s10518-026-02623-5), PDF pp. 7–19 and 27–38, Table 1 and Figs. 21–22. The authors compared a flexible diaphragm on resisting lines with finite element solutions. Their rigid-floor comparison examines 10% and 5% displacement deviations. The first and last floors deserve separate attention. Their regular-plan derivation excludes openings, torsion and the large stiffness differences of a mixed wall and frame system. A small displacement difference alone cannot clear collector forces.

7. [John and Kamath, 2024](https://doi.org/10.1002/tal.2080), PDF pp. 8–13 and 20–24, Table 3 and Figs. 8–9 and 19. Conventional and virtual outriggers were varied in 40–100 storey models. The study associates shifts in column axial force with force redistribution and reports higher peak slab stress at virtual levels for matching locations. Extract column forces immediately above and below each level, diaphragm cuts and core moments. Retain separate drift, roof acceleration and overturning results. Their preferred locations do not select damped-outrigger levels in this study.

## What a component simulation can demonstrate

8. [Xie et al., 2014](https://doi.org/10.1061/9780784413616.148), PDF pp. 4–7, Table 1 and Figs. 4–7. Experimental wall responses provide local checks. The Shanghai Tower case then compares OpenSees and Marc for corresponding models. Reproduce yield, peak strength and hysteresis before comparing global drift. Agreement between solvers cannot verify P36 connector slip, separation, local instability or concrete breakout.

9. [Londoño, Wagg and Neild, 2014](https://doi.org/10.1002/eqe.2433), PDF pp. 3–8 and 11–14, Eqs. 6–8, Fig. 5 and Table V. Their series support and **linear** dashpot behave as a first-order filter. For stiffness k, coefficient c and angular frequency ω, the transmitted force amplitude relative to a rigid support is 1/√(1 + (ωc/k)²). The 3.5 Hz target worked in their ten-degree example. Select the relevant frequency band from each layout. For a nonlinear device compute actual relative velocity, stroke and ∫F du through the complete brace, end fittings and device. A numerical check leaves physical qualification open.

## Reading record and limits

Compared every extracted page with its original PDF text layer. The nine files had matching page counts. The index includes front matter, references and publisher pages. The Londoño copies are counted once and the 33-page Masoudi paper replaces the single-page summary. DOI checks for the older Batoz and Xie papers used publisher records. The remaining article identifiers were read from the supplied texts.

Pages with under 90% overlap by occurrence of alphabetic words of at least three letters were reviewed visually. They were Masoudi pp. 8 and 10, and Xie pp. 6 and 8. Batoz p. 19 contains a rotated graphic for which the extraction supplied essentially the header alone. It was checked in the PDF. Sparse and graphical pages are flagged in the index. Matching words cannot guarantee correct equations, signs, plot labels or table order. Check the originals for numerical transcription.

For the thesis, keep four independent checks. Balance applied gravity and reactions, trace the change in slab and frame actions at matched cuts, compare in-plane transfer across stiffness assumptions and validate the device force history. A change in beam force is meaningful only with the same applied loads, mass, restraints, gravity state and sign convention.

## Titles and permanent identifiers

| Study | DOI |
|---|---|
| Evaluation of a New Quadrilateral Thin Plate Bending Element | [10.1002/nme.1620181106](https://doi.org/10.1002/nme.1620181106) |
| A High-Performance Quadrilateral Flat Shell Element for Seismic Collapse Simulation of Tall Buildings and Its Implementation in OpenSees | [10.1080/13632469.2017.1297269](https://doi.org/10.1080/13632469.2017.1297269) |
| Revisiting flexural overstrength in RC beam-and-slab floor systems for seismic design and evaluation | [10.1007/s10518-020-00907-y](https://doi.org/10.1007/s10518-020-00907-y) |
| Effect of Slab Modeling Assumptions in Bidirectional Seismic Analysis of Low-Rise RC Frames: Comparing ACI 318, Eurocode 8, and Other Design Codes | [10.1002/esp4.70056](https://doi.org/10.1002/esp4.70056) |
| Seismic Design of Cast-in-Place Concrete Diaphragms, Chords, and Collectors, A Guide for Practicing Engineers, 2nd ed. | [10.6028/NIST.GCR.16-917-42](https://doi.org/10.6028/NIST.GCR.16-917-42) |
| Stiffness requirements for floor diaphragms of in-plane regular buildings | [10.1007/s10518-026-02623-5](https://doi.org/10.1007/s10518-026-02623-5) |
| Influence of slab structure on the behavioral analysis of hybrid outrigger system | [10.1002/tal.2080](https://doi.org/10.1002/tal.2080) |
| Multi-Layer Shell Element for Shear Walls in OpenSees | [10.1061/9780784413616.148](https://doi.org/10.1061/9780784413616.148) |
| Supporting brace sizing in structures with added linear viscous fluid dampers: A filter design solution | [10.1002/eqe.2433](https://doi.org/10.1002/eqe.2433) |
