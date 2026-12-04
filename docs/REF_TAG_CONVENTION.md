# `[REF ...]` clause / reference tag convention

Every public function in `components/` (and every function in the new
`tools/plot_results.py` and `tools/export_dashboard.py`) states **where its
engineering rule comes from**, in its docstring, with one or more tags:

```python
def resolve_inherent_damping_ratio(config):
    """Return the inherent damping ratio selected by explicit configuration.

    [REF PEER TBI 2017; LATBSDC 2020] default 0.025.
    [REF NBC105-2025 §8.1.1 (repo citation)] 5% only with an explicit flag.
    """
```

## Syntax

`[REF <source> <locator>]`, matched by the regular expression `\[REF [^\]]+\]`.

| `<source>` form | Example | Use |
|---|---|---|
| Register ID | `R02`, `R10` | Sources listed in [00_RESEARCH_REFERENCES.md](00_RESEARCH_REFERENCES.md) |
| Code + clause | `NBC105-2025 §5.5.3`, `ASCE 41-17 Ch. 10` | Building-code clause. Add `(repo citation)` or `(verify)` when the clause number has not been checked against the official text |
| Author year | `Charney 2008, doi:...` | Papers and books. Give a DOI only when it has been checked |
| OpenSees manual | `OpenSees 'region' command` | Solver command semantics |
| Repo path | `components/sections/definitions.py SECTION_TAGS` | Internal single source of truth; derivation lives elsewhere in the repo |

Rules:

1. A tag records **provenance**, not validation. A cited paper does not
   calibrate this building (see the transfer restrictions in the register).
2. Never invent a clause number, section number or DOI. Write
   `(section number to be verified)` instead.
3. Comments inside a function may carry extra tags at the lines they justify
   (`# [REF ...]`). The test only checks the docstring.

## Enforcement (ratchet)

`tests/verify_ref_tags.py` parses `components/**/*.py` and the two new tools:

* a public (non-underscore) **top-level function or class** without a `[REF`
  tag in its docstring **fails**, unless it is listed in
  `tests/data/ref_tag_baseline.json`;
* the baseline is the frozen list of functions that were untagged on
  2026-11-07 (434 public functions and classes at introduction). It may only **shrink**: if a listed
  function gains a tag, is renamed, or is deleted, the test fails until
  the entry is removed with
  `python tests/verify_ref_tags.py --write-baseline`;
* new modules may not add baseline entries: `--write-baseline` refuses to add
  names that are not already in the baseline.

This lets the existing code be tagged gradually while every new public
function must be tagged from the start.

## Consistent documentation for maintained source (2026-12-01)

Use an imperative summary and, when applicable, Args, Returns, Raises, Units, Assumptions, References, Validation and Limitations. Keep the mandatory REF tag in the docstring. Use internal source guides for software-only rules, and verified scientific locators only where applicable. Do not add gratuitous citations or change historical source IDs. After adding tags to previously exempt symbols, remove only the resolved baseline entries in the same commit; never loosen the test. See [performance and documentation standard](../KNOWLEDGE_BASE/03_UI_PERFORMANCE/README.md).


## Baseline closed (2026-12-04)
The 2026-11-07 baseline of untagged public symbols (291 entries by the time of this change) is now empty, so every public function and class in `components/` carries a docstring `[REF ...]` tag and the ratchet allows no exceptions. 145 of those symbols had no docstring; each now has a one-line imperative summary taken from reading the code.

| Tag kind | Count | Meaning |
|---|---:|---|
| Source stated in repo | 97 | NBC 105:2025 clause or table, IS clause, R-ID, author-year or OpenSees command that the repo itself already states. Clause numbers were checked as present in the repo text; they were not re-checked against the official PDF. |
| Software rule | 102 | Points to the module's own source guide; no external scientific source. |
| Orchestration or I/O | 75 | GUI, import/export or pipeline function whose body also touches engineering quantities; the rules are cited where they are implemented. |
| Placeholder | 17 | The repo states no source for the physics rule. The tag names the guide and says so. **These need your decision or a verified source.** |

A tag records provenance, not validation (rule 1 above). Printed-page numbers that the repo text does not itself state were removed from the proposed tags rather than kept.

### Placeholders awaiting a source
- `components/inputs/opensees_nbc_sync.py` → `compare_wall_profiles`
- `components/inputs/opensees_nbc_sync.py` → `opening_reduction_audit`
- `components/model/assembly.py` → `apply_gravity_profile`
- `components/model/load_accounting.py` → `gravity_udl_local_components_kN_m`
- `components/model/load_accounting.py` → `perimeter_equivalent_line_load_kN_m`
- `components/model/load_accounting.py` → `self_weight_policy`
- `components/nonlinear_time_history/research_building_materials.py` → `brace_steel_parameters`
- `components/nonlinear_time_history/research_building_materials.py` → `check_project_material_qualification`
- `components/nonlinear_time_history/thesis_quality.py` → `audit_ground_motion_pair`
- `components/nonlinear_time_history/thesis_quality.py` → `classify_case_result`
- `components/sections/definitions.py` → `define_all_fiber_sections`
- `components/sections/definitions.py` → `define_all_sections`
- `components/sections/definitions.py` → `define_brb_core_material`
- `components/sections/definitions.py` → `rectangular_torsion_J`
- `components/sections/definitions.py` → `shs_closed_section_torsion_J`
- `components/sections/devices.py` → `summarize_fvd_history`
- `components/ui/results.py` → `modal_classification`
