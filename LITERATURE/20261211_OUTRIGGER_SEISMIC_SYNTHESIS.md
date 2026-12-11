# Recent outrigger and RC core-wall studies for the M0–M6 thesis

This synthesis connects nine supplied papers to the literature review and the interpretation of the 25-storey asymmetric RC core-wall study. It covers selected methods and results in the supplied PDFs. Page numbers refer to the PDF copies, starting at the title page. The [master literature index](MASTER_LITERATURE_INDEX.csv) lists the eight studies cited by L-series ID. The shaking-table study's bibliographic entry appears below.

For the broader source batch and the wall, torsion, damping and hazard literature, see the [supplemental NLTHA review](20261211_SUPPLEMENTAL_NLTHA_LITERATURE.md).

## Building response and force redistribution

Tobber, Yang and Najam (L175) compared four versions of the same RC wall building, varying the presence of a damped roof outrigger and controlled rocking at the wall base. The damped-outrigger variants reduced drift and wall-base shear stress in the study's DBE and MCE results. Figure 8 illustrates how the numerical wall, damper and rocking submodels were compared separately with experimental evidence. This is a precedent for comparing configurations and checking components independently. The prototype had 40 storeys, used sliding-friction dampers and was analysed in PERFORM-3D under a Canadian seismic basis (§§2–4.3, PDF pp. 3–10). [Tobber et al. (2025)](https://doi.org/10.1016/j.engstruct.2025.119899)

Dehghani and Tobber (L020) varied wall and outrigger strength-reduction factors, outrigger stiffness and elevation across 990 OpenSees archetypes. Their results show why drift alone is insufficient to interpret an outrigger comparison. Stiffer outriggers can reduce deformation while increasing wall moment demands. For M0–M6, read drift profiles alongside wall shear and moment, perimeter-column axial demand and the relevant device response. The study uses hysteretic outrigger idealizations and a different seismic design basis. Its reduction factors are specific to the source models (§§2–3, 5, PDF pp. 3–6, 15–19). [Dehghani and Tobber (2026)](https://doi.org/10.1016/j.istruc.2025.110897)

Lin et al. (L018) analysed steel buildings with BRB outriggers under seismic and wind loading. The preferred elevation depended on building height, and their fragility analysis considered drift and BRB deformation demands. The paper informs the choice of response quantities for BRB variants, including cumulative plastic deformation using an explicit definition. Its steel archetypes and height-dependent optima have a different basis from the thesis RC core (§§2–6, PDF pp. 2–15). [Lin et al. (2026)](https://doi.org/10.1016/j.istruc.2026.112348)

## Tests of devices and alternative load paths

| Study and source | Evidence reviewed | Use in the thesis |
|---|---|---|
| L021, Liu et al. (2026) | Reduced-order and finite-element models plus a unidirectional shaking-table test of a steel model. Viscous dampers connected partially independent substructures to the core. Drift and acceleration benefits varied across the main structure and substructures (§§2–6, pp. 3–12). | Discuss how topology governs relative damper movement and load transfer. Assess acceleration separately from drift when explaining device performance. [DOI](https://doi.org/10.1016/j.istruc.2026.112056) |
| Yang et al. (2025) | A scaled steel shaking-table specimen represented a 249 m RC core-tube prototype. Negative stiffness increased damper travel after device engagement. A test-informed 2D OpenSees study showed that damping representation affected floor acceleration and storey shear (§§2, 5.5–7, pp. 2, 8–13). | Compare damper displacement and force histories with floor acceleration and storey shear when discussing higher modes. The mechanism and damping fit are specific to this specimen. [DOI](https://doi.org/10.1016/j.engstruct.2024.119083) |
| L177, Liu et al. (2025) | Prototype and scaled substructure tests characterised the nonlinear force–displacement response of the integrated negative-stiffness mechanism. Dynamic testing of the coupled arrangement with viscous dampers remained future work (§§3–7, pp. 4–16). | Cite as experimental evidence for a different device mechanism and as an example of checking the component response before interpreting a system model. [DOI](https://doi.org/10.1016/j.jobe.2025.113647) |
| L176, Zhou et al. (2026) | Full-scale component tests covered a lead–viscoelastic damper. Stochastic building simulations evaluated first-passage reliability using a drift measure that excluded rigid-body rotation (§§2–6, pp. 2–22). | Distinguish measured cyclic device response from simulated building reliability. Compare drift metrics only after checking their definitions. [DOI](https://doi.org/10.1016/j.istruc.2026.112144) |

## Broader design context

Shehzad et al. (L023) survey outrigger arrangements and seismic resilience and identify limited building-scale experimental evidence. Their worked-example descriptions disagree on the building height and storey count between the abstract and §6, so cite the review for the literature landscape and use primary studies for quantitative comparisons (§§2–6, PDF pp. 3–17). [Shehzad et al. (2025)](https://doi.org/10.1016/j.istruc.2025.110753)

Üstüner and Doğan (L178) examined minimum steel weight for three irregular high-rise frames with semi-rigid joints. Their linear-static optimisation illustrates the trade-off between lateral stiffness and added steel. The study leaves seismic loading for future work, so its results inform connection idealisation and material-efficiency discussion (§§6, 8–9, PDF pp. 12, 22–23). [Üstüner and Doğan (2026)](https://doi.org/10.1016/j.jobe.2026.116658)

## Research gap for M0–M6

The nine papers support comparing wall demands, drift, floor acceleration and device behaviour together. Their analytical idealisations, device mechanisms, or test scales differ from the thesis's three-dimensional asymmetric RC building. The M0–M6 comparison investigates how the actual core, outrigger and perimeter load paths interact under the project's paired horizontal motions in both XY and YX orientations. The [thesis acceptance gates](../docs/00_THESIS_ACCEPTANCE_GATES.md) define the evidence needed for source checks, convergence, model comparison, experiment validation and NBC acceptance. These papers enter the literature review as comparative evidence. Project material and device properties require their own source and calibration evidence.

## Additional bibliography entry

Yang, Jia-Qi, Fei-Fei Sun, Chin-Long Lee, Yue Liu, and Yuan-Qi Zheng (2025). Shaking table test and control effect analysis of structure with negative stiffness damped outrigger. *Engineering Structures*, 322 (Part A), 119083. Published online 9 October 2024 and in the January 2025 issue. [DOI](https://doi.org/10.1016/j.engstruct.2024.119083)
