# build_component_parameter_register.py — source documentation

**Python source:** [tools/build_component_parameter_register.py](../../../tools/build_component_parameter_register.py)
**Output:** [LITERATURE/Components/NONLINEAR_COMPONENT_PARAMETER_REGISTER.md](../../../LITERATURE/Components/NONLINEAR_COMPONENT_PARAMETER_REGISTER.md) and `.csv`

## What it does
Writes the parameter register for the nonlinear components that are not concrete: reinforcing steel in the fiber sections (F rows), the shear wall (W), FVDs (D), BRBs (B) and conventional steel braces (S). [REF L006 PEER 2015/12] [REF L010 Korkmaz & Kircil 2026] [REF L012 Guerrero Bobadilla et al. 2025] [REF L046 PEER TBI 2017] [REF L089 Uriz Filippou Mahin 2008] [REF L090 Karamanci & Lignos 2014]
- Values in the `Value_in_code` column are read from `Material_Catalog/*.json`, `research_building_materials` and `concrete_grade`, so the register cannot drift from the cards.
- Source, status and limit text is authored in the tool. Every cited L-number must exist in `LITERATURE/MASTER_LITERATURE_INDEX.csv` (tested).
- The BRB overstrength constants (peak stress / fy after three cycles to 2 percent strain) were computed with OpenSeesPy Steel02; the test recomputes them when OpenSeesPy is installed.

## Usage
`python tools/build_component_parameter_register.py` writes the files; `--check` prints UP_TO_DATE or STALE. The concrete companion is `tools/build_concrete_parameter_register.py`. The criteria that use both registers are in `docs/validation/20261202_NONLINEAR_MODELLING_CRITERIA.md`.

## Limits
Status words describe evidence, not acceptance. Nothing here calibrates or validates a component for the thesis building, and several rows are gaps (UNSUPPORTED_BY_LITERATURE or NOT_MODELLED) rather than values.
