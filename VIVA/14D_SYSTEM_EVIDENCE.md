# 14D · What changes the response of the whole building?

[Return to the evidence index](14_EVIDENCE.md) · [FVD flexibility and wall modelling](14B_COUPLING_EVIDENCE.md) · [Trial results](../docs/validation/CHS457.md)

Use one pair of horizontal records, scale, gravity state and output interval for each comparison. Record both motion components, their assignment to the building and the height of each active outrigger. End the comparison at the same physical time if one run stops. A short common window can diagnose a mechanism. Only a completed record and the required record suite can support the corresponding performance claim.

## L175 · How should I compare wall shear?

L. Tobber, T. Y. Yang and F. A. Najam (2025), [Seismic performance of reinforced concrete (RC) shear walls with and without damped outriggers and controlled rocking](https://doi.org/10.1016/j.engstruct.2025.119899), *Engineering Structures* 330, 119899. See Tables 2–3 and Fig. 8, pp. 4–6, §4.3, Fig. 12 on p. 11, and the conclusions on p. 13.

The four PERFORM-3D prototypes separate the reference core, controlled rocking, damped outriggers and their combination. Their first periods in that order are 4.71, 4.79, 4.05 and 4.08 s. The study represents unidirectional **friction** devices with elastoplastic action and uses 60 MPa concrete. Its ordering of the four prototypes depends on those assumptions and the hazard level. The fixed-base M0–M6 study uses velocity-dependent dampers. No rocking freedom, friction force or prototype period was assigned to these layouts.

Fig. 12 motivates a height plot of mean web stresses from section cuts. For a common shear V in kN and dimensions b and L in mm the full web average is 1000 V/(b L) MPa. The project gross effective-depth screen uses 1000 V/(0.8 b L). For example, the M3 ULS ESM peak is approximately 3.650 MPa on the full area and 4.562 MPa on the effective area. Changing the denominator changes the reported stress by 20% with **zero change to demand**. The comparison cannot resolve a design flag.

[WallChecks.csv](../REPORTS/STUDIES/CHS457/Modes/WallChecks.csv) gives both values for each individual cut. The new `web_average_MPa` uses the same total shear. The effective-depth, concrete share, plate and separate IS checks remain visible. These are linear envelopes. For a whole core compute the signed sum across piers at one instant or in one mode before enveloping or combining. For the paper-style statistic, average the required record peaks only after computing each record's response. An average over dissimilar piers or over unrelated maxima changes the question.

## L190 · Where does the earthquake energy go?

M. Morales-Beltran, G. Turan, U. Yildirim and J. Paul (2018), [Distribution of strong earthquake input energy in tall buildings equipped with damped outriggers](https://doi.org/10.1002/tal.1463), *The Structural Design of Tall and Special Buildings* 27, e1463. See pp. 8–9, Eqs. 2–12, the height study pp. 10–15, Figs. 25–26 p. 20 and discussion pp. 21–24.

The authors track input, kinetic, recoverable strain, viscous and hysteretic energies. Height matters because it changes the relative motion available at the damper and how soon the core yields. In their parametric investigation a height ratio of 0.6 minimizes input in one comparison, while the Kocaeli figures illustrate 0.7. They examined heights from 0.1 to 0.9 and used a linear velocity exponent in the cited study. A single optimum cannot be transferred to the 0.4 exponent or inferred from a reduction in roof drift.

For each device use the work-conjugate axial force and displacement at the same committed steps. With a linear series spring, end work is approximately the sum of ½(Fᵢ + Fᵢ₋₁)(uᵢ − uᵢ₋₁). Remove the change in spring storage (Fend² − Fstart²)/(2K) to estimate dashpot work, unless integrating dashpot travel directly. Use the resisting-force sign convention and kN, m and s. Check on a cycle with known positive dissipation. A short window can retain substantial spring energy. Count the link once, account separately for structural damping, and report integration residuals and sensitivity to sampling. Missing committed steps preclude a verified energy balance.

For each active outrigger report its elevation divided by the actual building height, adjacent storey drift, brace axial reversal, peak device travel, work per leg and the corresponding changes in core and column forces. Keep the devices at the actual apex locations when moving an outrigger. Include joint, collector, beam and plate force checks at the new level.

## L329 · Can two records with the same spectrum give different damper forces?

L. Al Atik and N. Abrahamson (2010), [An Improved Method for Nonstationary Spectral Matching](https://doi.org/10.1193/1.3459159), *Earthquake Spectra* 26(3), 601–617. See pp. 608–611, Eqs. 13–18, Fig. 3, p. 612 and Fig. 11 on p. 616.

The tapered wavelet construction and dynamic padding address baseline distortion near the start of a motion. The example involving a 0.1 Hz adjustment illustrates why the timing matters. The authors describe successive period bands and compare normalized Arias intensity. Agreement of the oscillator spectra leaves phase, velocity pulses and the timing of inelastic cycles unconstrained.

Archive the original two components, hashes, units, interval, scale factors, matching method and order of operations. Plot raw, scaled and matched acceleration, integrated velocity and displacement, spectral residuals across the required period band, cumulative Arias intensity and significant duration. Review end drift, pulses and both XY and YX assignments. Document baseline processing before interpreting any difference in peak velocity. This review does not establish that a particular archived motion used that algorithm.

## L328 · What can fail even when the numerical damper dissipates energy?

H. K. Miyamoto, A. S. J. Gilani, A. Wada and C. Ariyaratana (2010), [Limit states and failure mechanisms of viscous dampers and the implications for large earthquakes](https://doi.org/10.1002/eqe.993), *Earthquake Engineering & Structural Dynamics* 39, 1279–1297. See Fig. 7 p. 1283, Eq. 5 and Figs. 11–12 pp. 1287–1289, Figs. 19–20 pp. 1294–1296.

The authors extend the Maxwell representation with rod and reduced-section response, travel limits and subsequent force loss. Their illustrative 670 kN unit with exponent 0.3 is different from this proposal. The near-stroke test provides evidence for the tested hardware. It cannot establish the limits of an unspecified supplier device.

The retained proposal uses F = Cd |v|^α sign(v), Cd = 5200 kN/(m/s)^0.4, α = 0.4 and K = 362478.461 kN/m. At an illustrative **3000 kN** the ideal dashpot velocity is (3000/5200)^(1/0.4) = **0.25281 m/s** and the elastic extension is **8.28 mm**. These are constitutive calculations, independent of a record. Compare the travel of the correct component with the supplier definition of the 125 mm proposal. Do not add independent peak travel and peak spring extension. Verify whether K already includes supporting steel before adding connection flexibility. See [Xie et al.](14B_COUPLING_EVIDENCE.md) and the [OpenSeesPy ViscousDamper material](https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html).

For M2, M4 and M6 obtain coincident total and damper strokes, force, axial velocity, support deformation, energy and physical end clearances. Check rod stability, clevis, pin, anchorage, thermal capacity and post-limit behaviour against qualification data. Preserve an ideal-device baseline and report any explicit stop, relief or failure law as a separate sensitivity. M0, M1, M3 and M5 have no FVD legs. Absence of a demand on those layouts supplies no device qualification.
