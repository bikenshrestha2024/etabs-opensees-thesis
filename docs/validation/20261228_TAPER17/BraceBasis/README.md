# Inverted V brace stiffness and buckling

The [seven-layout summary](Summary.csv) and [leg ledger](Legs.csv) are a geometry and sectional resistance check. Forces from an existing time history still belong to its original stiffness, geometry and material cards. No corrected earthquake demand or construction approval follows from this audit.

## Evidence from Taper17

[audit.py](audit.py) reads the seven archived models in [Evidence](../Taper17/Evidence), checks each model digest and the original configuration digest, and checks each leg against its endpoints. The 296 active CHS and 80 replacement FVD legs form 188 opposing pairs across all variants. M0 has neither and M2 has only devices. Each pair spans 6 m with an apex at midspan and a 3.8 m rise on storey 13 or 25. This confirms the archived geometry. Connection continuity, rotational restraint and out-of-plane stability require physical evidence.

Each CHS 406.4 × 20 has a 3 m horizontal projection, giving a 4.841487 m workpoint length. The former design routine deducted beam depths. Those deductions yielded 3.376300 m on 56 legs, 3.440004 m on 56 and 3.503708 m on 184. Its compression resistance was 7,232–7,267 kN. Some prior study tables already used full length as a separate comparison. The column `old_design_C_kN` recreates only the old face calculation. The archived model inherited E = 210 GPa from a replaced square tube.

## Revised basis for new builds

The project uses [NBC 105:2025, Annex B §§2–3 and 6](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=108) as the seismic reference for the steel. The steel-frame provisions are comparisons for the adjoining RC structure. Confirm applicability and the RC load path with the project engineer.

| Quantity | New value | Basis and limitations |
| --- | ---: | --- |
| E, ν, G | 200 GPa, 0.30, 76.923 GPa | [IS 800:2007 §2.2.4.1](https://law.resource.org/pub/in/bis/S03/is.800.2007.pdf#page=26). G = E / [2(1 + ν)]. Common values for the linear members and Steel02. |
| A, r, EA/L | 24,278.23 mm², 136.796 mm, 1,002,924 kN/m | Ideal annulus at the assumed full wall thickness. EA/L is the straight bar reference. Camber and finite penalty springs change the assembled tangent. |
| K, KL/r | 1.0, 35.392 | [IS 800 §7.2](https://law.resource.org/pub/in/bis/S03/is.800.2007.pdf#page=49). Assumes pin ends and restrained workpoints. Require stability of the apex in both planes. No beam-face deduction without restraint evidence. |
| Inverted V slenderness limit | 144.463 | [NBC Annex B §6.1.1(b)](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=116). Evaluate 6√(E/fy) at the assumed 345 MPa. The X-brace lower limit does not apply. |
| Gross yield, characteristic compression | 8,375.99 and 7,523.03 kN | Unfactored force references. [IS 800 §§6.2, 7.1.2 and Tables 7, 10](https://law.resource.org/pub/in/bis/S03/is.800.2007.pdf#page=58). Provisional cold-formed curve b, α = 0.34. Hot-rolled curve a would increase resistance. Confirm the product before taking credit. |
| Gross design tension and compression | 7,614.54 and 6,839.12 kN | The resistance divisor is 1.10. Test net fracture, block shear, local section class, eccentricity and connections separately. |
| Expected yield and vertical imbalance | 10,469.99 and 8,217.71 kN | NBC §2.2 fallback 1.25 × 345 MPa and a separate sensitivity with zero opposing residual compression. The latter projects the expected tensile force vertically. It is a beam design sensitivity, not a measured demand. |

The characteristic strength and a nonlinear buckling event are different quantities. The [Uriz and Mahin brace formulation, PEER 2008/08, ch. 4](https://peer.berkeley.edu/sites/default/files/web_peer808_uriz_patxi_uriz_stephen_a._mahin.pdf) retains two corotational fibre elements, 0.1% initial camber and pin releases. The material hardens and can exceed yield. No design force cap is imposed. Investigate cyclic deformation, local instability and rupture with product-specific evidence before assigning performance. For tagged models the auxiliary deformation screen uses full workpoint length and the NBC expected factor as a sensitivity. AISC-specific material qualification remains open. The fracture correlation was developed above the checked KL/r.

The older 0.54 residual share was fitted to earlier trials. [AISC 341-22 §F2.3](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=123) limits post-buckling resistance for its SCBF mechanism to 30% of **expected compression strength**. That is different from 30% of nominal tensile yield. The new sensitivity takes zero residual credit at the apex. It does not prescribe the physical hysteresis or replace checks with both legs active. The [NBC §6.2](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=117) adjacent-member comparison applies the full 2.75 factor to the earthquake component of axial force and bending, keeping gravity separate. Check the joint, collector, slab, gusset and beam transfer together.

The assumed 345 MPa requires equivalent-grade evidence under NBC Annex B §2.1. Verify elongation, Charpy energy, tensile/yield ratio, product thickness, manufacturing route and section class. A hypothetical 335 MPa plate strength does not change this CHS card.

## Reproduction and scope

Run `python -B docs/validation/20261228_TAPER17/BraceBasis/audit.py` from the repository root to regenerate the two CSVs. The script does not call a solver or inspect a live worker. The listed hashes are the archived input hashes. The proposed properties are evaluated on copies of individual legs.

New inverted V round-tube templates use `core_trial.chs_basis = "CHS_IS800_PIN_V1"`. A new study derived from an old export must set this field before generating its configuration and rebuilding the full model. Do not patch existing result hashes or the queue. Regenerate member schedules and verify gravity, modal response, P–Δ, ESM, MRSM and separate nonlinear histories under the new identity. Saved designs without this tag keep the original assumptions.

The archive and numerical section arithmetic were checked. Native EDB and workbook identity, solver convergence of a revised model, ETABS equivalence, experimental validation and code acceptance remain unverified.
