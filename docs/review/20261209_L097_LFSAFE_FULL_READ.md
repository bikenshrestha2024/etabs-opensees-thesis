# L097 Tura et al. (2026) full read and the 2026-12-09 upload set

Scope: docs only. Model label: Claude Sonnet 5.5, as stated by the session. No engineering value, code or native run changed.

## Upload set
| File | Index ID | Status |
|---|---|---|
| NIST.TN.2254 (103 pp) | L100 | Already recorded as read in full on 2026-12-05 from a different copy. This copy (SHA-256 46c0562c...) is registered as a second copy. Front matter, contents list and section structure match. Body not re-read. |
| s10518-025-02148-3 (50 pp) | L097 | Same file hash as the 2026-12-08 targeted review (edaf45b0...). Now read in full as text through the conclusions. Figures and the reference list were not examined in detail. |
| s10518-026-02696-2 (38 pp) | L002 | Same hash as the copy recorded earlier today (9fb82c16...). No change. |
| Carreno et al. (21 pp) | L091 | Same hash as the copy recorded earlier today (76683e43...). No change. |

## Existing repo claims checked against the full L097 text
Confirmed: nine membrane layers for both specimens; wall-direction comparisons at 50% and 100% only; displacement-based fibre frames, elastic joint regions and a mid-span axial release in the E-Defense model; no continuous wall-foundation interface crack, sliding shear or bar strain penetration in the element; local base rotations underpredicted. No correction to `20261207_COMPONENT_LITERATURE_INTEGRATION.md` is needed.

## Paper-stated facts now confirmed from the full text (benchmark context, not thesis inputs)
- Element: 4 nodes, 6 DOF per node (24 DOF). In-plane Hermite interpolation with 3x3 Gauss integration, DKQ plate bending out of plane, linear-elastic out-of-plane shear. Built on ShellDKGQ. The authors say it will be released to OpenSees users only after further validation, so the thesis model cannot use it today.
- Mesh: boundary-region element length to thickness at most 2, element height to length near 1, nine layers. The authors report no notable change with a finer mesh.
- Concrete: Chang-Mander hysteresis, Mander confinement, tension strength 0.31 sqrt(f'c) (MPa) with strain 0.00008 (Belarbi-Hsu), post-peak slope matched to Saatcioglu-Razvi.
- Steel: Menegotto-Pinto (Filippou extension) with isotropic hardening switched off. R0 = 20, a1 = 18.5, a2 = 0.15 are the absolute Menegotto-Pinto values, which the repo audit `REVIEW_MAIN/04_NONLINEAR/20261117_STEEL02_CARRENO_AND_WALL_TANGENT_SEMANTIC_AUDIT.md` already converts as STEEL02 cR1 = a1/R0 = 0.925. Boundary longitudinal bars use the Dhakal-Maekawa buckling model. No rupture, post-buckling rupture or low-cycle fatigue.
- Shear transfer: friction coefficient 0.40 for all specimens (0.44 recommended by Tassios and Vintzeleou).
- Damping: 2.0% Rayleigh, on modes 1 and 3 for UWS1 and on modes 1 and 9 for the E-Defense building. A 0.25% value was used only in the local-strain post-diction.
- Strain penetration: an extra element row below the base, 220 mm for UWS1 and 190 mm for E-Defense. For UWS1, about 20% of the extra tensile-strain increase came from the lower damping and 80% from strain penetration (35% and 65% for shear distortion).
- Outcome: the authors state that accuracy is not critically evaluated, because damping, boundary conditions and slab and joint idealisation also drive the results. Compressive strains at the UWS1 flange end were drastically underpredicted (measured 0.039). In the E-Defense model, first-storey drift, upper-floor acceleration and base overturning moment were underpredicted; adding T-beam flanges removed the overturning-moment gap.

## Relevance and limits for the thesis
- Keep the index flag `LFSAFE_NONPLANAR_WALL_DYNAMIC_BENCHMARK_NOT_PARAMETER_TRANSFER`. The 2% damping on modes 1 and 9 is the authors' choice for a 10-storey wall-frame test and is not a transfer value for the 25-storey damped-outrigger model, whose damping must follow the repo's NBC 105:2025 and Rayleigh rules.
- Nothing from this paper is registered in code or in a parameter register.
- Open: the figures (Figs. 1-35) and the reference list were not inspected, and the companion paper L016 is still only partly read.
