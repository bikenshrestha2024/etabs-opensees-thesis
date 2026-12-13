# lintel_demand_opensees.py — Lintel Vu from an OpenSees elastic analysis of the converted model

**Python source:** [components/model/lintel_demand_opensees.py](../../../../components/model/lintel_demand_opensees.py)
**Current Git blob SHA:** pending
**Review status:** Source content was inspected for these specific behaviors. CQC helper tested; a full-building run has NOT been executed.

## What this file currently implements
Hinge strength Vn = Vu/0.87 depends on the lateral system that is modelled (outrigger, belt truss, cap truss, dampers), so Vu from one ETABS run goes stale when the input changes. `run_lintel_demand` builds the elastic model with every lintel converted to the TBI effective-stiffness coupling beam (rigid mid-span spring, no hinge), solves the eigenproblem, applies the modal static pattern Gamma_i Sa_i M phi_i for each mode and axis (design ordinate from `design_cd`), reads each lintel's mid-span shear and combines modes by CQC (damping from the spectrum config, default 5%). The result has the ETABS envelope row schema plus `object`; `Lintel_Vu_OpenSees_Elastic.json` next to the model is what the GUI selects with "Vu: OpenSees elastic analysis".

## Literature basis for the stage question
Practice in the cited coupling-beam literature (PEER TBI v2.03 Table 4-3, L046; Naish et al. 2013, L112) is two-stage: an elastic analysis with reduced effective stiffness fixes the demands and the beam strength, then the nonlinear analysis uses a hinge with that strength. This module is the first stage; the NLTHA hinge is the second. The two-stage wording is the repository's reading of those sources, not a quotation.

## Explicit assumptions and known deficiencies
- Design spectrum without the NBC 105 clause 7.3 base-shear scaling; no gravity shear, P-Delta or accidental eccentricity; X and Y are taken separately (maximum), not combined.
- The effective modal mass gate (90%) is reported in the output; raise `--nmodes` if it reads below 90%.
- Support case and mass policy follow the environment variables; the user's spectrum JSON (soil, Z, I, rmu, omegau, omegas, limit_state) is an input, never defaulted.
- Candidate only, not engineering acceptance.
