# build_verified_values_register.py — source documentation

**Python source:** [tools/build_verified_values_register.py](../../../tools/build_verified_values_register.py)
**Output** [Markdown register](../../../LITERATURE/Components/VERIFIED_SOURCE_VALUES.md) and [filterable CSV](../../../LITERATURE/Components/VERIFIED_SOURCE_VALUES.csv)

## What it does
Lists every value in `components/sections/verified_source_values.py` with canonical value, unit, printed value, source and locator, and compares it with its repo consumer (`steel02_carreno_reference.COMMON`, the PEER_Web_ESFI_Patch card). Rows are MATCH, MISMATCH, BY_CONSTRUCTION (the consumer calls the module) or NOT_APPLIED_TO_MODEL. [REF L068] [REF L091] [REF L006] [REF L046] [REF L057] [REF L092]

The CSV joins the source title, authors, publication, DOI and URL. Separate columns show printed and PDF page numbers, the value basis and observed runtime module paths. [Checked source locations](../../../LITERATURE/Components/VALUE_SOURCE_LOCATION_CHECKS.json) add copy-specific page references and qualifications. The [value verification guide](../../../LITERATURE/THESIS_VALUE_VERIFICATION.md) gives worked calculations.

## Usage
`python tools/build_verified_values_register.py` writes the files; `--check` prints UP_TO_DATE or STALE. A MISMATCH row fails `tests/test_verified_source_values.py`.

## Limits
A MATCH shows the code holds the printed number, not that the number suits the thesis building.

The fourth intake adds explicit BY_CONSTRUCTION provenance for the IS 456 Ec coefficient and the unchanged seven-class, three-column L079 comparison table (since the 2026-12-06 merge the canonical keys `is456_2000.cl6_2_3_1.Ec_coeff` and `ec2_applied.*`; their former register-to-register MATCH rows were dropped), rather than counting the actively consumed constants as unapplied. Other new reference values retain existing non-application classification until runtime evidence is independently recorded.
