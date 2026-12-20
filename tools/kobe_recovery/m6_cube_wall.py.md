# M45 cube-grade wall research variant

**M45 identifies a 45 MPa cube grade.** The project confirmed this interpretation. The ratio 0.80 and resulting **36 MPa cylinder strength** are research assumptions still requiring mix-specific evidence. The [earlier 45 MPa direct peak](m6_wall_paths.py.md) is a separate sensitivity case.

Call `cylinder(materials)` once on the archived V161 assignment or the [fitted wall card](m6_wall_trial.py). The function deep copies its input. Only the nested `wall_concrete` fields in the table change or carry forward. Archived overrides describe the source. Keep the original hash and the active fitted arguments together in the run metadata. Frame cards, embedded steel, reinforcement ratios, geometry and the seven archived confined peak pairs remain unchanged.

| Quantity | Active value | Basis and consequence |
|---|---:|---|
| Unconfined peak stress | −36 MPa | 0.80 × 45, matching the project's archived Mander baseline. The ratio is a modeling decision. |
| Unconfined peak strain | −0.002 | Baseline used to derive the seven confined strain targets. Compression peaks earlier than in the 45 MPa trial. |
| Initial modulus | 33,541.02 MPa | IS 456 estimate with the cube grade, retained at the exported precision for web and boundary layers. |
| Mean direct tension | 3.270817 MPa | fib expression 0.3 × 36^(2/3). Higher than the archived 2.315246 MPa. The fitted plane-stress law uses this threshold for both web and boundary concrete. |
| Tensile strain field | 0.0000975169 | Tension divided by modulus. The eight-argument damage law takes tensile strength directly. |

## Can IS 456 supply the tensile strength?

For **flexure**, [BIS, IS 456:2000, clause 6.2.2, printed p. 16](https://ramganga.org.in/uploads/iscode/is4562000forconcrete.pdf#page=26) estimates the modulus of rupture from the cube grade. The [registered coefficient](../../components/sections/verified_source_values.py) gives 0.7 √45 = **4.696 MPa**. The clause distinguishes bending and splitting tests. Neither test directly measures uniform axial tension.

For the **wall material**, the fitted direct tensile threshold is **3.271 MPa**, based on the [fib expression, Eq. 5.1-3a](https://site.abece.com.br/wp-content/uploads/2023/09/fib_Bull65_NMG.pdf#page=157) and the assumed characteristic cylinder strength. Substituting the bending value would raise the input by about 43.6% and could delay tensile damage. No such substitution was made. Any recalibration should use mix-specific direct tension data or a justified conversion and repeat the cyclic checks. The [stress reassembly discrepancy](m6_joint_reform.py.md) requires a separate investigation.

## Sources and limits

- Bureau of Indian Standards, [IS 456:2000, *Plain and Reinforced Concrete – Code of Practice*](https://ramganga.org.in/uploads/iscode/is4562000forconcrete.pdf), Table 2 and clause 6.2.3.1, printed p. 16, define the 28-day 150 mm cube grade and estimate the short-term modulus as 5,000 √fck. The 0.80 conversion comes from the [project grade module](../../components/sections/concrete_grade.py).
- J. B. Mander, M. J. N. Priestley and R. Park (1988), [*Theoretical Stress-Strain Model for Confined Concrete*](https://doi.org/10.1061/(ASCE)0733-9445(1988)114:8(1804)), Journal of Structural Engineering 114(8), 1804–1826, Eq. 5. The [confinement calculation](../../components/sections/mander_confinement.py) relates confined peak strain to the unconfined reference. Boundary dimensions, transverse steel and ultimate strains still need verification.
- International Federation for Structural Concrete (2013), [*fib Model Code for Concrete Structures 2010*](https://doi.org/10.1002/9783433604090), §5.1, Eq. 5.1-3a, for mean tensile strength up to C50. The [project implementation](../../components/sections/fib_mc2010_concrete.py) applies this to the assumed characteristic cylinder strength.
- OpenSees, [*PlasticDamageConcretePlaneStress*, §3.1.9.28](https://opensees.github.io/OpenSeesDocumentation/user/manual/material/ndMaterials/PlasticDamageConcretePlaneStress.html), for the command. The [local fit](m6_wall_law_calibration.py) solves for the onset and Bn using the target peak and strain.

## Verification

Run `python -m pytest -q tests/test_m6_cube_wall.py` with OpenSeesPy in a dedicated process. The coupon destroys its own OpenSees domain. Both local axes of a free-lateral plane-stress quadrilateral under monotonic compression were checked through 0.005 strain. The fitted command uses kPa and the ordered arguments `33541020, 0.2, 3270.817067, 34531.094477, 0.6, 0.5, 2, 1.253068884` (rounded). The 34.531 MPa input is the compression threshold.

OpenSees 3.8.0 reproduced **36.000 MPa at 0.002** for both 4,000 and 8,000 increments to the target. The maximum unit-face force discrepancy was below 1.5 × 10⁻¹¹ kN. A separate 2,000-increment test failed the strict monotonicity check. Stress fell from 34.54725 MPa at strain 0.001030 to 34.53839 MPa at 0.001031 before rising again. The onset is sensitive to the increment sequence. A smooth result at two finer spacings cannot guarantee convergence of cyclic joints or the tower. Coupon strain increments and earthquake time steps are different quantities.
