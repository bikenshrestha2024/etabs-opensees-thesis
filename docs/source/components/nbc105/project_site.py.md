# NBC 105 project_site.py — user-entered project site file

**Source:** [components/nbc105/project_site.py](../../../../components/nbc105/project_site.py)

[REF components/nbc105/project_site.py]

District, municipality, zoning factor Z, soil type and importance factor I are project decisions. This module saves them once, as `NBC105_Project_Site.json` (schema `NBC105_PROJECT_SITE_V1`) in the chosen output folder, so the NBC clause calculator and the ESM tool can reuse them instead of asking again.

**Validation before anything is written.** Municipality is required. Z must satisfy 0 < Z <= 0.4 (the clause 4.1.4 range check in `clause_04_seismic_hazard.validate_zoning_factor`; Annex C values are not transcribed, so the user supplies Z). Soil is one of A to E. I must be finite and positive. A failing value raises `ValueError` and leaves any existing file untouched. Writes go through a temporary file and `os.replace`, so a crash cannot leave a half-written site file.

**Reading.** `read_project_site` returns `None` when no file exists and raises `ValueError` for malformed JSON, a wrong schema or an out-of-range value; the clause-calculator context ignores an invalid file instead of using it.

**Who uses it.**
- The NBC clause dialog (`components/ui/nbc105_settings_panel.py`): "Project site..." opens the entry form; saved values prefill `district`, `municipality`, `ward`, `z`, `soil` and `importance_factor_i` in the operation templates. Blank district or ward stay null and are never invented.
- The ESM tool (`components/equivalent_static/calculation_and_gui.py`): at start it fills empty Location, Z, soil and I from the file, and after a successful run it saves the values entered there (keeping any saved district and ward).

**Research adoption, Vs,30 optional.** The project declares Vs,30 optional (USER_DECLARED 2026-11-21). The saved soil type is the user's adoption, never blocked and never replaced. The context note records that clause 4.1.3.1 would require Vs,30 for design of buildings above 40 m, and the ESM summary words a missing Vs,30 as an adoption, not a blocker. The Table 4-3 Kathmandu Valley Soil D listing (clause 4.1.3.3) is still reported when the district, municipality and ward match, or asks for the ward when only some wards are listed, but it never overrides the entry.

**What it does not do.** It does not classify the site, and Z is not re-verified against Annex C; the optional `z_source` text (for example the Annex C row) is stored and echoed beside Z.

**Command line.** `python -m components.nbc105.project_site --folder <output folder> --district ... --municipality ... --ward ... --z ... --soil ... --importance ... --z-source ...` writes the same validated file without the GUI; invalid values print the reason, return 2 and write nothing. Nothing here is a code acceptance, and it never edits the ETABS or OpenSees model.

**Tests:** `tests/test_nbc105_project_site.py`.
