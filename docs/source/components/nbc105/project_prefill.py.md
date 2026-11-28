# NBC 105 project_prefill.py — clause-calculator input prefill

**Source:** [components/nbc105/project_prefill.py](../../../../components/nbc105/project_prefill.py)

[REF components/nbc105/project_prefill.py]

**Why every value starts as `null`.** The clause calculator binds named JSON parameters to the public clause functions. A parameter without a default is a project value, and `dispatch.py` rejects `null` instead of guessing. The empty-looking template is therefore intended: it lists exactly what the chosen operation needs.

**What this module adds.** `build_project_context(folder)` searches the chosen output folder (depth limit 6, read-only, newest file wins) for `NBC105_ESM_Story_Weights_Assembled_V118.csv` and derives only:

- `height_m` and `heights_m` from the storey elevations (top storey is H; confirm basements per clause 5.1.2);
- `storey_height_m`, only when every storey has the same height;
- `weights_kN` and `weights`, using `seismic_weight_kN` (dead + 0.6 storage + 0.3 other live, roof live nil, clause 5.2 and Table 5-1).

`prefill_template` replaces only `null` entries and records where each value came from. A malformed ledger, a missing ledger or a non-uniform storey height gives no value, never a guess.

**Site values.** If the user saved a project site (`project_site.py`), its district, municipality, ward, Z, soil and importance factor fill the matching names, labelled as user-entered.

**What it never fills by itself.** Without a saved site, district, municipality, zoning factor Z, soil type and importance class stay null. Limit state, period and modelling statements (3D, P-Delta, torsion) are project decisions or analysis results and are never filled. `missing_value_help` explains where each must come from (clauses 4.1.3, 4.1.4, 4.1.5, Annex C, 5.1, 5.2 as read in the official text).

**GUI behaviour** (`components/ui/nbc105_settings_panel.py`): the dialog reads the output folder once per opening (a button reloads it), prefills the template, lists still-null values with their hints, clears the result pane whenever the clause or operation changes (a previous BLOCKED result no longer stays under a different operation), and blocks a Calculate with null required values before calling the solver, naming each value.

**Not established:** that the ledger belongs to the model being checked, that its elevations start at the seismic base, or any code compliance. A prefilled value is data entry help, not a verified input.

**Tests:** `tests/test_nbc105_project_prefill.py`.
