# column_confinement_option.py — switchable confined column core (research NLTHA)

**Python source:** [components/sections/column_confinement_option.py](../../../../components/sections/column_confinement_option.py)
**Current Git blob SHA:** 4fef335b8081bfb79b8184538cba92ccd388d0bc (recompute with `git hash-object` after edits)
**Review status:** Source written and unit-tested; end-to-end checked through `define_building_materials` with real OpenSeesPy. Not project-verified.

## What this file currently implements
The mode switch `OPENSEES_COLUMN_CORE_CONFINEMENT` (`UNCONFINED` default, or `LITERATURE_CODE_MINIMUM`) with `OPENSEES_COLUMN_CONFINEMENT_ECU_COEFFICIENT` (0.6 conservative default, or 1.4), and `literature_core_values`, which returns the four frame core keys (`core_fcc_mpa`, `core_epsc0`, `core_fpcu_mpa` = 0.2 f'cc, `core_epsU`) for a column template from Annex A Cl. 4.3 minimum hoops/cross-ties and Mander's model. `define_building_materials` applies it to columns only; cover, beams, joints and walls are unchanged, and explicit `frame.core_*` overrides still win. The assignment report records the mode, status and per-section values under `column_core_confinement`.

## Sources and clause basis
- Confined law: Mander, Priestley and Park (1988), DOI 10.1061/(ASCE)0733-9445(1988)114:8(1804). It is not part of NBC 105.
- Why a confined core is justified: NBC 105:2025 Cl. 9.3.1.1 (model includes post-elastic hysteretic behaviour; at least bilinear) and Annex A Cl. 4.3 (special confining reinforcement); the Annex A definition of concrete cover as concrete not confined by transverse reinforcement. NBC 105 gives no confined stress-strain law and no expected concrete strength (Annex A Cl. 2.2 only requires an ultimate-to-yield ratio of at least 1.15 for reinforcement).

## Explicit assumptions and known deficiencies
Detailing is ASSUMED at the code minimum (hoop spacing min(Bc/4, 8 db, 100 mm), leg spacing at most 300 mm, every bar engaged), hoop ultimate strain 0.10, f'co taken from the section's own unconfined strength. The confined case is justified as a baseline only if the real columns meet Annex A Cl. 4.3; the repository templates also fail the Cl. 4.2.2 longitudinal-ratio minimum. Status label: `CODE_MINIMUM_DETAILING_ASSUMED_NOT_PROJECT_VERIFIED`. Approved-register reinforcement (`APPROVED_FROM_ETABS_DRAWINGS`) should replace the assumption when available.

## Tests
`tests/test_column_confinement_option.py`; inputs table: `docs/validation/20261202_COLUMN_CONFINEMENT_CASE_PAIR.md` (`tools/build_column_confinement_case_pair.py`).

The rectangular template spaces each set of parallel hoop legs across the perpendicular clear core dimension. The 300 mm spacing comes from NBC Annex A §4.2.3(d), and the separate vertical pitch comes from §4.3(b). The per-axis steel areas follow Mander Eqs. (23)–(24). The rectangular regression includes the original and rotated orientations.

An explicit research frame trial can set
`column_core.engage_perimeter_bars=true` to match two outer hoop legs and
interior crossties to the longitudinal bar positions. This supplies the
perimeter restraint assumed in Mander Eq. (22). The pitch comes from the
existing Annex A check. The spacing screen uses the separation between
adjacent bar-aligned legs and the end interval to the outer hoop
centreline. The report includes the resulting leg count and maximum spacing.
The proposal still needs crosstie hooks, anchorage, joint interference, and
capacity detailing checked against the project geometry. Archived inputs
without the field retain their calculated confinement values. [Mander,
Priestley and Park (1988), pp. 1804–1826, Eqs. 22–24 and Fig. 4](https://doi.org/10.1061/(ASCE)0733-9445(1988)114:8(1804))

## 2026-12-02 — optional Concrete04 core law and the Concrete01 stiffness finding
OpenSees `Concrete01` fixes its initial tangent at 2 f'c / eps_c0. For a Mander core (eps_cc = eps_co[1 + 5(r - 1)], r = f'cc / f'co) the core tangent is therefore only roughly 0.4 to 0.5 of the cover tangent, so a confined core is modelled softer than unconfined cover in the elastic range. The module reports this as `initial_tangent_ratio_concrete01`.

Opt-in fix: `OPENSEES_COLUMN_CORE_MODEL=Concrete04` (CLI `--column-core-model Concrete04`; only valid with `LITERATURE_CODE_MINIMUM`) uses a Popovics/Mander curve with an explicit Ec = 2 f'co / eps_co, so the core and cover share one initial stiffness. Default stays `Concrete01`, so no existing result changes. Limits: Concrete04 gives zero stress beyond eps_cu (no residual branch); the option has been checked in single-material tests (`tests/test_column_core_model_concrete04.py`) but not in a full-building NLTHA run. Literature key: Popovics 1973 (`LITERATURE/NLTHA_SOURCE_KEYS.csv`, bibliographic details still to be verified).

## 2026-12-02: selected-cover-consistent option

`LITERATURE_CONSISTENT` complements (does not replace) UNCONFINED and LITERATURE_CODE_MINIMUM. In the new path the final selected cover strength and peak strain enter the existing rectangular Mander calculation, with the smaller effective transverse confining pressure. Hoop steel yield is explicitly assumed equal to the selected longitudinal rebar strength, hoop ultimate strain remains the existing 0.10 assumption, and assumed code-minimum hoop detailing is unchanged. Residual stress 0.2 fcc and the Concrete01 four-point input are approximations, not the full Mander cyclic law. Earlier documentation calling the returned four inputs Concrete02 referred to compatible envelope fields; the production research frame constructor actually uses Concrete01. The patch core extends to the hoop centreline (cover + half hoop diameter inset), matching the Mander core dimensions. Steel fibers, gross section geometry and torsional law remain unchanged. Explicit core overrides take precedence and are identified separately from derived parameters in Research_Material_Assignment_V161.json. The historical case-pair register is retained intact. [Stage 38 usage](../../../programs/38_DIRECT_EXISTING_MODEL_NLTHA.md).

Every concrete value used with this option, and its literature status, is in the [nonlinear concrete parameter register](../../../../LITERATURE/Concrete/NONLINEAR_CONCRETE_PARAMETER_REGISTER.md) (rows C01 to C14). Note from that register: the installed OpenSees 3.8.0.0 Concrete04 gives zero stress beyond eps_cu, although the OpenSees wiki text says the envelope continues.


## Matched comparison and reconciled Concrete04 option

UNCONFINED_CONSISTENT and LITERATURE_CONSISTENT use identical hoop-centreline fiber partitions. The unconfined control copies all cover envelope values and rejects independent core overrides. Concrete04 remains available for the historical confined profile and is now selectable for LITERATURE_CONSISTENT, with its modulus derived from the final selected cover strength and strain. Concrete04 has no residual branch; the consistent option rejects residual-strength overrides. Concrete01 remains the default. Preserve historical cases and compare only equal geometry, steel, loading, mass and numerical settings. All are research models, not certified detailing or calibration. GUI and CLI share the profile and core-law registries.

## Literature links (indexed)
The code in this module cites these indexed papers. A citation records provenance, not validation of this building.
- L031: J. B. Mander et al., *Theoretical stress-strain model for confined concrete*, doi:10.1061/(ASCE)0733-9445(1988)114:8(1804). Read; see `LITERATURE/MASTER_LITERATURE_INDEX.csv` and `docs/validation/LITERATURE_CODE_MAP.csv`.
- L074: B. D. Scott et al., *Stress-strain behavior of concrete confined by overlapping hoops at low and high strain rates*, doi:10.14359/10875. Read; see `LITERATURE/MASTER_LITERATURE_INDEX.csv` and `docs/validation/LITERATURE_CODE_MAP.csv`.
- L075: authors per index et al., *Strength and Ductility of Confined Concrete*, doi:10.1061/(ASCE)0733-9445(1992)118:6(1590). Read; see `LITERATURE/MASTER_LITERATURE_INDEX.csv` and `docs/validation/LITERATURE_CODE_MAP.csv`.
