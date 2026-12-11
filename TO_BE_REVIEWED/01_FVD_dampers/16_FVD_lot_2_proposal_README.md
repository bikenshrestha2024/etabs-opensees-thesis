# FVD lot 2 (Tan 2014) at the storey-3 outrigger: candidate, unreviewed

File: `lot2_fvd_candidate_UNREVIEWED.json`. 20 CO diagonals, linear exponent alpha = 1, Cd and K from the literature screen in `fvd_screening_from_model` (Tan et al. 2014 optimum Cd, L158 series damper-brace K), computed from the Source_Provenance model data of the MRSM run (SHA-256 prefix `e57279466f780998`) with first period 2.4012 s (OpenSees modal run, ULS, Y mode 1). Inactive, `weight_reviewed` false.

| Direction | Diagonals | Cd per diagonal (kN s/m) | K (kN/m) | zeta_max first mode |
|---|---|---|---|---|
| X | 8 | 734,889 | 467,993 | 0.076 |
| Y | 12 | 658,870 | 455,211 | 0.088 |

**Read before signing.** These are the theoretical optimum dampers of the published procedure. A Cd of this size gives forces of tens of MN per diagonal at about 0.1 m/s. Device capacity, stroke and temperature are NOT checked here, so the lot may be larger than any real device. Check the force against a catalogue before treating it as buildable; reduce Cd as a documented sensitivity, not silently.

## Your steps (the sign-off is yours; Claude does not run it)
1. Review the table and the caution above.
2. Sign: `python -m components.sections.fvd_lot2_setup sign-off --lot lot2_fvd_candidate_UNREVIEWED.json --reviewer "<your name>" --review-note "<what you reviewed>" --reviewed-on <YYYY-MM-DD> --out lot2_fvd_SIGNED.json` (from the repo root with `PYTHONPATH=.`).
3. In a COPY of the model folder: `python components/sections/fvd_run_setup.py check-lot --proposal lot2_fvd_SIGNED.json --run-overrides <copy>/OpenSees_Element_Overrides_V125.json`, then copy the signed file over `OpenSees_Element_Overrides_V125.json` in the copy only.
4. Exploratory 0.5 s tests from the new run tab (preflight, trial, plan, run).
