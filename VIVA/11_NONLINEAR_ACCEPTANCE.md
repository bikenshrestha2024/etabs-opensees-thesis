# Which wall-shear result can I defend?

[Contents](README.md) · [NLTHA and recorders](04_NLTHA_AND_RECORDERS.md) · [Members](05_MEMBERS_AND_DETAILS.md) · [Reference register](08_REFERENCES.md)

**Viva answer.** I check the factored RC design under NBC. For nonlinear histories I show the NBC deformation assessment, the NBC stress diagnostic, the RC force-controlled assessment and the steel plate assessment separately. An individual window can reveal a risk. It cannot establish suite acceptance. A row labelled “ACI” in one saved runtime can actually use a steel-plate resistance.

This review covers the source and selected standard provisions. It neither executes NLTHA nor certifies a composite wall.

## 1. Identify the result before reading its colour

Audit snapshot on 26 December 2026. GitHub main and the local checkout both identified revision **100a23d9** at inspection. Later commits may supersede these findings.

| Evidence | What its calculation means |
|---|---|
| [RC helper at the inspected revision](https://github.com/bikenshrestha2024/etabs-opensees-thesis/blob/100a23d9/components/nonlinear_time_history/aci_wall_shear.py) | The code compares total recorded pier or directional storey shear per wall area with an RC-only threshold. It assumes slender, normal-weight walls, a simplified demand factor and an interpretation of the group cap. |
| Saved Common480_SHS350x16_R90x14_P25, M0 through M6, OpenSees_Runtime_V118/components/nonlinear_time_history/aci_wall_shear.py, SHA-256 prefix 0cff6c5c337e | The function rows uses better to choose the **larger** of two thresholds, one for RC and one for the plate carrying the entire shear. Strengths are never added. If decides is plate, a lower displayed ratio can arise solely from switching resistance models. A whole-direction result also requires a justified path to every participating plate. |
| Same runtime, record_demands.py, SHA-256 prefix c6db53cfb370 | aci_shear carries the saved stress and limit into the summary and drops the deciding material. The expected-strength comparison also permits a stronger plate to replace the RC threshold. Preserve separate material rows, assumptions and identifiers in the evidence table. |
| [Record aggregator at the inspected revision](https://github.com/bikenshrestha2024/etabs-opensees-thesis/blob/100a23d9/components/nonlinear_time_history/record_demands.py) | runs_of can select a peak window. envelope picks the worst orientation and member per event before averaging. That conservative overview cannot identify the suite mean for a specific wall. A changing critical pier can affect the result. |
| [Archived trial summary](../REPORTS/STUDIES/R90/Standalone/Explicit/Plate_windows.csv) | These are truncated M1 XY trials with 135 plated piers and an earlier thickness schedule. They cannot establish acceptance for 225 piers with 25 mm plates. |

The saved plate module differed between M0/M1/M5 and M2/M3/M4/M6, including Studio grouping and tag mapping helpers. Verify actual tags, solver inputs and histories when comparing runs. A shared model name is insufficient. Use the model, reinforcement, motion, code and runtime hashes together.

## 2. NBC remains the primary basis

**Nepal NBC 105:2025**, Annex A §5.2, printed p. 77, Eqs. 5.2.1–5.2.4 applies a factored shear check to the wall web. For a rectangular wall the permitted approximation is $d_w=0.8\ell_w$. Check $V_u/(t_wd_w)$ against $0.62\sqrt{f_{ck}}$ in MPa, then verify concrete contribution, required horizontal bars and minimum steel. A factored exceedance needs redesign under this provision. Confirm which section carries the action in a composite proposal.

**NBC §§9.3.2.3–9.3.3.2, pp. 47–48** address paired orientations, integration step, response statistics, drift and material deformation limits. §9.3.3.2 refers inelastic deformation checks to appropriate material standards. It does not specify the ACI wall enhancement or authorize a steel plate substitution. Retain the §5.2 ratio on history peaks as a diagnostic with its actual area and force definition. A diagnostic exceedance warrants investigation. It cannot by itself determine collapse or invalidate a different, factored linear load combination.

NBC response statistics use the maximum below seven records and the average above seven. Document the interpretation at exactly seven. Run both orientations of a pair and retain both results. The different ASCE suite rules below apply when claiming that assessment.

## 3. Conditions on the US benchmark

The references in this section are **ACI CODE-318-25**, *Building Code for Structural Concrete — Code Requirements and Commentary* and **ASCE/SEI 7-22**, *Minimum Design Loads and Associated Criteria for Buildings and Other Structures*. This is a supplemental research benchmark for this Nepal project. Applicability, editions and material equivalence require explicit acceptance.

1. **Scope.** ACI §§A.2–A.6, pp. 621–623 supplements ASCE Chapter 16. Chapter 18 detailing, applicable A.12 requirements, validated cyclic modelling, independent review and justified interpretations remain relevant. A.3.1 gives the ACI classification and acceptance provisions precedence within this route. ACI A.5.1 and A.11.1 retain the governing building code load combinations and force evaluation.
2. **Action.** ACI §§A.7.2–A.7.3, pp. 624–625 treats structural wall shear as critical force-controlled by default unless another classification is substantiated. The deformation-controlled shear provision for diagonally reinforced coupling beams requires §18.10.7.4 detailing. Opening geometry or a hinge label cannot establish that eligibility.
3. **Material.** ACI §A.9.1 and Table A.9.1, pp. 627–628 permit expected strengths under stated conditions. The project's conversion $f'_c=0.8f_{ck}$ and use of specified Fe500 yield as expected yield are assumptions. NBC Eq. 5.2.2 contains 0.8 within a shear equation. It does not establish this cylinder conversion for every batch. The ACI table lists specific ASTM bar grades. Obtain representative test data or document an approved equivalent for the actual bars.
4. **Strain and geometry.** ACI §A.11.3.2.1, p. 630 requires $h_w/\ell_w\ge2$, fibre modelling per §A.10.2(b), and suite means of maximum concrete compression strain **below 0.005** and longitudinal tensile strain **below 0.010**. Use the §A.10.2(b) averaging height from the two hinge-length expressions capped by storey height. Check units in the US customary formula. An isolated peak shell strain and a storey-wide average each need different justification. Keep these eligibility gates separate from §A.10.1 ultimate deformation checks for each analysis. An unmet gate makes the enhanced resistance unavailable. Re-evaluate the applicable alternative.
5. **Strength.** ACI §§A.11.1–A.11.3, pp. 629–630 and Table 21.2.1, p. 430 give the critical shear factor 0.75, with the Appendix exception to §21.2.4.1. The default bias factor is 1.0. The alternative is $B=\max(1,0.9R_{ne}/R_n)$. Computing $0.75(0.9V_{ne})$ represents only one branch. Retain nominal strength and show which branch governs.
6. **Printed ambiguity.** The supplied US edition §A.11.3.2.1.2 actually prints $12 A_{cv}$ for the group and $15 A_{cv}\sqrt{f'_c}$ for a single segment. The code inserts a square root term in the first expression by analogy to §18.10.4.4, p. 354. Treat this as an interpretation. No authoritative correction to that expression was established here. Check [ACI errata](https://www.concrete.org/publications/documenterrata.aspx) and obtain the review required by §A.2.7. Separate wall panel zones have their own provision in §A.11.3.2.2.

### Why a factor of 1.3 alone is incomplete

ASCE §16.4.2.1, printed p. 190, Eqs. 16.4-1 and 16.4-2 checks **both** load effects. Use signed effects at the same cut with the governing sign of the earthquake action. Here $D,L$ denote action effects from their load patterns. $Q_{ns}$ is the nonseismic portion of the total mean demand $Q_u$.

$$
(1.2+0.12S_{MS})D+0.5L+1.3I_e(Q_u-Q_{ns})\le\phi_s B R_n
$$

$$
(0.9-0.12S_{MS})D+1.3I_e(Q_u-Q_{ns})\le\phi_s B R_n
$$

Check the applicable vertical-shaking exception. The yield-mechanism exception expressly excludes structural wall shear. The shortcut $1.3Q_u$ needs demonstrated cancellation or negligible nonseismic terms and $I_e=1$. Check the US site parameter and importance classification independently. The national-code zoning factor alone cannot supply them.

ASCE §§16.1–16.5, pp. 187–190 calls for an appropriate maximum-considered hazard, at least 11 motions per target spectrum (§16.2.2), specified gravity cases and P–Δ effects, global checks, per-action evaluation and independent review. Check unacceptable responses and the restricted exception in §16.4.1.1 before computing statistics. For a 95 m building, include residual drift under §§16.4.1.1 and 16.4.1.3. Reconcile all expected records, durations, participating walls and strain outputs before computing a mean. Missing results stay unknown.

## 4. Give the plate its own row

The local plate helper uses $F_y=345$ MPa from the brace constant. Confirm the actual plate grade and thickness-dependent specification. [ANSI/AISC 341-10 §§H6.4–H6.6, pp. 9.1-100–101](https://www.aisc.org/globalassets/aisc/publications/standards/seismic-provisions-for-structural-steel-buildings-3rd-printing.pdf#page=147) and [ANSI/AISC 341-22 §H6.5, p. 9.1-126](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf) give the stiffened plate shear-yield expression $V_n=0.6F_y A_{sp}$ and LRFD factor 0.90. Verify eligibility for the specified composite wall system before using H6-1.

Demonstrate elastic buckling restraint at nominal shear, concrete encasement, reinforcement, mechanical attachment, separation control, boundaries, openings, splices, collector and foundation transfer. Check combined plate axial force, flexure and shear under compatible demands. A shared node provides ideal compatibility in an FE model. It cannot verify a real connector.

**Worked comparison for a hypothetical 2,000 × 600 mm wall with one centred 25 mm plate.** These figures illustrate the implemented screens. None is a measured history or an approved capacity.

| Row | Calculation | Interpretation |
|---|---|---|
| NBC M45 gross rectangular reference | $0.62\sqrt{45}=4.159$ MPa on 960,000 mm² gives 3,992.7 kN | Factored RC design ceiling on original dimensions. Reassess actual displaced concrete. |
| RC-only example | For assumed $f'_c=36$ MPa, $f'_{ce}=46.8$ MPa, $\rho_t=0.004$, $f_{ye}=500$ MPa and $\lambda=1$, the project bar expression gives 4.704 MPa. The simplified mean threshold becomes 2.443 MPa. | Uses the US coefficient conversion $2\sqrt{0.00689476}$ and the 1.5 enhancement. Eligibility remains conditional. |
| Plate-only full shear | $A_{sp}=50{,}000$ mm² gives nominal 10,350 kN and factored 9,315 kN. The saved shortcut divides again by 1.3 to get 7,165.4 kN or 5.971 MPa over 1,200,000 mm². | This is the larger threshold in the example. Label it as a plate-based screen. |
| Actual plate response | At a hypothetical time with total 5,000 kN and plate 1,500 kN, steel shear stress is 30 MPa on plate area. The residual is 3,500 kN. | The residual includes any transfer links counted by the cut. Isolate those before assigning concrete stress. |

Record signed total and steel forces at the **same time and cut**, form the residual, and only then find extremes. Keep the actual stress in steel distinct from full system demand divided by a plate-only resistance. Never subtract independently enveloped peaks or sum the two independent full-demand capacities. See [the history audit](../components/nbc105/r90_plate_audit.py).

## 5. Evidence and release decision

For each action tabulate model, reinforcement, run, record pair, orientation, exact cut, time, demand, units, effective area, material, clause, resistance branch, applicability evidence and open items. Keep the RC-only, plate-only, actual share and NBC diagnostic rows even when one is favourable. Require a full suite and applicable checks before reporting acceptance.

Local PDF checks used ACI-318-25-2.pdf (SHA-256 prefix 55bfe2ca773e), ASCE_7_22_Minimum_Design_Loads_and_Associated_Criteria_for_Buildings_compressed_compressed333.pdf (522d341d8ab2), and the [NBC copy identified in the register](08_REFERENCES.md). ASCE printed p. 190 was also visually cross-checked on PDF p. 251 of asce-se-7-22_compress.pdf. Publisher resources include the [ACI 318 code portal](https://www.concrete.org/topicsinconcrete/318buildingcodeportal.aspx) and [ASCE 7 standard](https://www.asce.org/publications-and-news/asce-7).
