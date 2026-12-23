# research_building_materials.py — research constitutive basis and strict thesis qualification

**Source:** [research_building_materials.py](../../../../components/nonlinear_time_history/research_building_materials.py). Existing `define_building_materials` uses `PEER_Web_ESFI_Patch.json` or `M30_Fe500_SFI_MVLEM_3D.json`, nominal Fe500 frame assumptions, a generic two-curtain 20mm@200mm wall reinforcement ratio, and no independently tested actual boundary confinement. The report is explicitly `LITERATURE_INFORMED_RESEARCH_NOT_PROJECT_CALIBRATION`.

New `check_project_material_qualification` prevents a `THESIS_NLTHA` run using those templates; no arbitrary `approved=true` bypass exists. Research diagnostic tests can proceed with the original clearly labeled assumptions. To enable actual production, implement and test real source-mapped frame bar coordinates, actual concrete cyclic constitutive law, web/boundary FSAM materials by region, material sensitivity, and full 3D core model. **Do not disable the gate without replacing the constitutive implementation and native validation.**

**Tests:** [verify_project_wall_material_gate.py](../../../../tests/verify_project_wall_material_gate.py). [Full engineering review](../../../review/01_WALL_GEOMETRY_MATERIALS_FIRST_STEP.md).

Sources: [PEER Report 2015/12](https://peer.berkeley.edu/sites/default/files/webpeer-2015-12-kristijan_kolozvari_kutay_orakcal_john_wallace.pdf); [OpenSees E-SFI 3D](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/E_SFI_MVLEM_3D.html); https://doi.org/10.1016/j.engstruct.2023.116700.


## 2026-11-17 normalized transition-slope safety guard

A newly inspected P1 input-contract risk allowed experimental `frame.steel_cR1` and `wall.cR1` overrides up to 50 even though the local source confirms a NaN under the incorrect direct Menegotto a1=18.5 assignment. The safe normalized OpenSees form requires `cR1=a1/R0` for that source expression and yields 0.925 with R0=20. Only the experimental override upper bound is tightened to <1, with a direct frame-section guard so invalid inputs fail before material creation. **Baseline material files and source-verified PEER .925 conversion remain unchanged.** The user-uploaded Carreño paper recommends cR1=.9 for ASTM Grade 60. The independent source-specific research registry and paper reference card reside in `components/nonlinear_time_history/steel02_carreno_reference.py` and `LITERATURE/Reinforcing_Steel/CARRENO_2020_STEEL02_PARAMETER_CARD.md`. Tests: `tests/test_steel02_carreno_reference.py`. A valid input is not constitutive experimental calibration or a guarantee of nonlinear convergence.


## 2026-11-22 — direct PEER Appendix B.3 literature-baseline policy

The user's thesis uses directly cited published constitutive inputs as a **research** baseline and reports source-specific parameter sensitivity; separate project material testing is **not** a prerequisite for attempting exploratory NLTHA. The PEER RW-A15-P10-S78 web FSAM reinforcement ratios are now directly adopted as `rho_x=rho_y=0.0074`, with published `nu=0.8` and dowel `alpha=0.01`. Its **distinct** boundary values (`rho_x=0.0082, rho_y=0.0587`) remain recorded, NOT applied to arbitrary wall panels without a verified region map. In the isolated PEER research draft, the former invented `20 mm @ 200 mm` bar proxy no longer controls these web values; mixed/nominal sensitivity bases remain labeled assumptions. See [the full page-specific source/units table and methodological distinction](https://github.com/bikenshrestha2024/etabs-opensees-thesis/blob/main/docs/engineering/20261122_DIRECT_PEER_LITERATURE_NLTHA_PARAMETERS.md).

Source-level tests: `tests/test_peer_direct_literature_fsam_transfer_20261122.py`. This does not certify that the 25-storey X-wall first step converged, establish actual M0–M6 device input, or set `approved_for_nltha=true`.


## 2026-12-02 addition: optional confined column core
`define_building_materials` reads `OPENSEES_COLUMN_CORE_CONFINEMENT` (`UNCONFINED` default, or `LITERATURE_CODE_MINIMUM`) and `OPENSEES_COLUMN_CONFINEMENT_ECU_COEFFICIENT` (0.6 default, or 1.4); the exploratory config keys are `column_core_confinement` and `column_confinement_ecu_coefficient`. In the confined mode only column cores change (Mander values from Annex A Cl. 4.3 code-minimum detailing, see `components/sections/column_confinement_option.py`); cover, beams, joints and walls stay unconfined, and explicit `frame.core_*` overrides still win. The assignment report gains a `column_core_confinement` block (mode, status, per-section values, `project_verified: false`). With the default the frame sections are identical to the previous behaviour.


## Consistent confinement provenance and native fiber assignment

The new LITERATURE_CONSISTENT mode applies cover/steel overrides before deriving column core values, then applies explicit core overrides last. The column report distinguishes the Mander-derived core and final actual inputs and includes the hoop-centreline patch boundary. All preexisting options remain selectable. Concrete01 remains the frame material; the Mander parameters approximate its envelope, not a separate fully calibrated cyclic law. The unconfined cover, beam law and PEER wall web are unchanged. Wall boundary regions require explicit geometry and reinforcement mapping; no uniform boundary confinement enhancement. See [confinement options](../sections/column_confinement_option.py.md) and [Stage 38](../../../programs/38_DIRECT_EXISTING_MODEL_NLTHA.md).

## Literature links (indexed)
The code in this module cites these indexed papers. A citation records provenance, not validation of this building.
- L031: J. B. Mander et al., *Theoretical stress-strain model for confined concrete*, doi:10.1061/(ASCE)0733-9445(1988)114:8(1804). Read; see `LITERATURE/MASTER_LITERATURE_INDEX.csv` and `docs/validation/LITERATURE_CODE_MAP.csv`.

## 2026-12-06 — source-backed exploratory FSAM command limits

The existing verified-source values registry records the PEER 2015/12 Appendix A.3 upper endpoints for the FSAM friction and dowel-action parameters. The [official OpenSeesPy FSAM command documentation](https://openseespydoc.readthedocs.io/en/latest/src/FSAM.html) independently confirms the same open intervals (nu: 0 to 1.5; alfadow: 0 to 0.05). The exploratory override validator now consumes those existing registry entries and rejects both endpoints. Candidate generation also checks the actual six-significant-digit text before displaying an FSAM suggestion. No specimen card, project material assignment, default coefficient, solver or thesis gate changed. This command admissibility check is not calibration.

Baseline `6dbb168ac0dc6360314d4b88506428e2210078ad`; source blobs `52d98ab11e6d032b75f66e48c767b1443d6ab47b`, `f02ee625b2d2756cd2ba6ceda6392685ea7017ce`. Local isolated replay of transcribed validation body with the two source bounds reproduced four failures and one error across 13 subcases, then passed all 13 with the correction. A separate isolated rounding check rejected 0.05 as the formatted endpoint. Full production imports, authored regression suite and native wall behavior not yet verified at commit preparation. Reproduce production tests using `python -m pytest tests/test_fsam_verified_override_ranges.py -q`. No timing claim.

## Role-specific research frame overrides

`--material-overrides-json` accepts `beam.*` and `column.*` equivalents of the constitutive `frame.*` keys. A role-specific value takes precedence over a shared frame value. The underlying OpenSees section IDs and dimensions come from the existing transferred sections.

Each role may also specify `cover_mm`, `tie_diameter_mm`, `bar_diameter_mm`, `bars_along_y`, `bars_along_z` and `reference_section_area_mm2`. Counts include both corners on each face. `bars_along_y` counts the fibers on each face at constant local Z. `bars_along_z` counts the fibers on each face at constant local Y. Set the count to 2 on faces with corner fibers only. With `reference_section_area_mm2`, the specified diameter belongs to the reference specimen. The section builder scales the fiber area by the ratio of project to reference gross section area. Without the reference area the diameter is used directly. Coordinates and fiber areas follow the local [OpenSees fiber section](https://openseespydoc.readthedocs.io/en/latest/src/fiber.html) convention.

Layout overrides describe an assumption-only research model. Column layout overrides require the unconfined mode because the confined-core calculations use separate documented transverse detailing. A layout override cannot be combined with an approved reinforcement register. The material assignment records the original role overrides and the final applied sections. [Storey 3 Kobe application and exact sources](../../../validation/20261207_STOREY3_LITERATURE_KOBE.md)
## Proposed frame geometry for a confined-column pilot

The case-bound research input can specify cover, bar diameter, hoop
diameter and bar count in both directions for the existing frame
templates. Symmetric column counts let the same fiber grid drive the
Mander geometry calculation. The assumed hoop leg layout and pitch come
from the existing NBC Annex A confinement checks. The proposed frame
layout is recorded separately from any approved reinforcement register.

The selected unconfined core reference strength and the cover peak
strain enter the Mander calculation. With `Concrete04`, OpenSees uses
a Popovics envelope with the supplied Mander strength, peak strain and
strain limit. The reference initial modulus is retained for this
research comparison. Report actual nominal tie strength, material-law
assumptions and confinement limits separately from the reinforcement
area screen.

[NBC 105:2025 Annex A §§4.1–4.3, pp. 59–69](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=83) ·
[Mander, Priestley and Park (1988), Eqs. (5), (22), (29)](https://doi.org/10.1061/(ASCE)0733-9445(1988)114:8(1804)) ·
[OpenSeesPy Concrete04](https://openseespydoc.readthedocs.io/en/latest/src/Concrete04.html)

The wall assignment records the two applied FSAM ratios and positive and
negative SteelMPF yield magnitudes under `wall_regions[].reinforcement`.
Each ratio records its origin. The historical two-curtain details have
their own `reference_web_layout` entry so template steel and spacing cannot
be mistaken for the material inputs used during the run. The applied
ratios are area ratios. The report alone gives no proposed bar spacing
where those ratios were overridden.

## Explicit beam core in the coupling-beam pilot

A source-bound frame trial can also include a beam core with the uniform
hoop pitch in millimetres and the vertical and horizontal leg counts.
The legs and crossties must engage each bar in the rectangular layout.
For the Export 5 beam basis the local Z axis is vertical, so
``bars_along_y`` counts the bars across each top and bottom face.
The trial rejects invalid hoop diameter or spacing against the Annex A
limits. Nominal hoop strength uses the selected longitudinal nominal
yield for the trial. The assumed hoop strain comes from the existing
confinement register.

The Mander calculation uses the two independent bar counts and the
smaller effective lateral pressure. The hoop centreline defines the
core fiber patch. Concrete04 uses the derived core strength, peak and
ultimate strain with the initial modulus of the unconfined cover.
The material assignment records the resulting geometry and constitutive
inputs for the beam independently from the columns. The hoop screen
does not establish capacity shear, ductile detailing or joint anchorage.

[NBC 105:2025 Annex A §4.1.3, pp. 61–64 and Figs. 4-2, 4-4](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=84) ·
[Mander, Priestley and Park (1988), pp. 1804–1826, Eqs. (5), (22)–(24), (29), Fig. 4](https://doi.org/10.1061/(ASCE)0733-9445(1988)114:8(1804)) ·
[OpenSeesPy Concrete04](https://openseespydoc.readthedocs.io/en/latest/src/Concrete04.html)

## Assumed beam hoops for the building runs

`OPENSEES_BEAM_CORE_CONFINEMENT=LITERATURE_CONSISTENT` confines every beam core when the project has no hoop schedule. `code_minimum_beam_hoops` uses the template hoop diameter, one leg for each perimeter bar and the pitch max(75, min(d/4, 8 db, 100)) mm from NBC 105:2025 Annex A §4.1.3. For the 600x800 beam this gives 12 mm hoops at 100 mm with 4 legs. Pitch and legs are assumptions, not project reinforcement. The option needs the consistent confined column option. It is off unless the runner asks for it.
