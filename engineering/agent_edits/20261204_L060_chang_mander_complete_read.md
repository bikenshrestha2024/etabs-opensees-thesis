# L060 (NCEER-94-0006) complete-read registry and function additions

- Date: 2026-12-04. Model label: UNKNOWN (not observed). Branch feat/20261202-confinement-switch.
- Edited: components/sections/verified_source_values.py (about 201 new chang_mander1994.* keys, 296 total; provenance prefixes DIRECT_PUBLISHED and DOCUMENTED_DISCREPANCY), components/sections/concrete_chang_mander_1994.py (comparison functions), docs page of that module, tests/test_l060_complete_read_20261204.py (25 tests), LITERATURE/MASTER_LITERATURE_INDEX.csv (L060 row text only), regenerated register/code-map outputs.
- No production model behaviour changed; nothing applied to the building model (32 supports + 44 shear-wall mesh points, 1.0D+1.0L gravity, NBC 105:2025 Table 5-1 seismic weight, Soil C, 8 records untouched).
- Discrepancies recorded, not resolved: MPa eps'c /28 and Saenz MPa form inconsistent with psi forms; Eq. 3-10 is Popovics n=3; Eq. 3-204 integrand; Eq. 3-46 numbered twice; Mirza-Hsu quartic gives 1.005 at x=1.
- Not done: Eqs. 3-104 to 3-108 (general partial-loop case), Other-author confinement equations 3-48 to 3-58 registered but not coded, comparison figures not digitized. Test pass is not engineering acceptance.
