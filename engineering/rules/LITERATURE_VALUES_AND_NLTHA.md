> **MANDATORY FIRST READ:** Before any edit, read `AGENTS.md`, [the physical-model contract](READ_FIRST_PHYSICAL_MODEL_CONTRACT.md), and `.agents/skills/etabs-opensees-read-first/SKILL.md`. This file adds rules for literature-based values and NLTHA runs; it never relaxes them.

# Literature-based values and NLTHA — canonical cross-agent rules
Status: governance policy for Claude, ChatGPT, Codex, Copilot and DeepSeek. Not structural verification.

## 1. One value, one source, one place
- Every nonlinear-model value that comes from a paper or standard lives in `components/sections/verified_source_values.py` (`value(key, unit)`, `get(key)`; each entry carries source id, locator, unit and meaning). Call it from any module; do not retype the number.
- Units are uniform: MPa for stress, kN/m for stiffness, dimensionless ratios, damper coefficient via `damping_coefficient(...)`. Convert in one place, once.
- **Concrete strength is cube or cylinder, never just "strength"** (user decision, 31 December 2026). NBC 105, IS 456 and IS 13920 use the cube strength fck. ACI 318, ASCE 7 and 41, PEER and Mander use the cylinder strength f'c. Convert only with `cylinder_strength` and `cube_strength` of `components/sections/concrete_grade.py`, never with a typed 0.8. Reports, tables and new parameters name the kind. See the [table of sources](../../docs/source/components/sections/concrete_grade.py.md#cube-or-cylinder).
- Public symbols carry `[REF ...]` tags and a guide under `docs/source/...`.

## 2. Do not mix papers inside one component
- A component (wall panel, frame concrete and rebar, brace, damper) takes all its values from one source. `components/nonlinear_time_history/source_purity.py` reports the source of each component; `--require-single-source` (or `OPENSEES_REQUIRE_SINGLE_SOURCE=1`) refuses a run that mixes. The default basis is `PEER_2015_12_SINGLE_SOURCE`.
- When two papers disagree (for example FSAM nu 0.8 in PEER 2015/12 against 1.0 in Kolozvari 2019), record both, flag the pair `DIFFERS_DOCUMENTED` in `tools/build_verified_values_register.py`, and change no card or default unless the user asks. Offer a sensitivity run instead of picking one.
- Gaps are labelled `NOT_IN_SOURCE` or `MODEL_ASSUMPTION_NOT_IN_SOURCE`; never filled from a second paper unnoticed.

## 3. Reading and citing
- Mark a paper "read in full" in `LITERATURE/MASTER_LITERATURE_INDEX.csv` only when its methods and values were actually read (csv `QUOTE_ALL`, LF endings). An abstract or snippet is not a read.
- Verify each DOI against Crossref and compare title, first author and year. Do not attribute a number to a paper that does not print it; correct earlier misattributions in the registers.
- Quote at most a short phrase; never copy figures, tables or lyrics-style long passages from papers.

## 4. Regenerate, test, merge, push
1. `python tools/build_verified_values_register.py`, `build_component_parameter_register.py`, `build_concrete_parameter_register.py` when values or rows change.
2. `python tools/audit_literature_code_map.py` and `python tools/audit_nltha_literature_use.py` after new modules or merges.
3. `python -m pytest tests -q -p no:cacheprovider --deselect tests/test_material_result_display_recovery.py` (last known: 2577 passed, 63 skipped).
4. Commit, `git fetch origin main`, merge, regenerate the maps once more, rerun the suite, then `git push origin HEAD:main`. Use the attribution trailers the session instructs.
5. Save the edit record to `engineering/agent_edits/` (model label UNKNOWN if not observed).

## 5. Running NLTHA
- Entry point: `components/nonlinear_time_history/direct_existing_model.py`. Start with `--check-only`, then a 1 s `--trial-duration-s 1`, then the full record. Windows/Spyder runs and full-building runs are PENDING until actually executed.
- The exported model folder needs the six files in `source_model_handoff.REQUIRED_SOURCE_FILES`. Ground motions must be one registered SeismoMatch A/B pair, identified by SHA256 (`soil_c_nltha_suite.verify_runner_pair`). Never bypass the pair gate or substitute raw records.
- **Quick checks use one fixed set of intervals** (user decision, 27 December 2026). Every short nonlinear run of M0 to M6 covers the intervals of `peak_window.STUDIED`, XY and YX, in the order of `peak_window.RUN_ORDER`. They are published in [Intervals.json](../../REPORTS/STUDIES/Peak_Times_8_Earthquakes/Intervals.json) and the [report](../../REPORTS/STUDIES/Peak_Times_8_Earthquakes/Peak_Times_and_Intervals.docx). Use `--peak-window` and choose no other seconds. All layouts get the same seconds.
- Repeat the [member study](../../docs/source/components/nonlinear_time_history/member_windows.py.md) before the next quick check when new sizes move the periods outside 0.95 to 1.12 times the studied values, or when a record or its scaling changes.
- A quick check supports sizes, bars and dampers. It is no full record of NBC 105:2025 main code §9.3, printed pp. 45–48, and approves nothing. The holds on nonlinear runs stay as they are.
- **Factors of nonlinear runs use the real strength** (user decision, 31 December 2026): confined concrete for bending and axial force, real yield strength for steel and hoops, strain or rotation where a member may yield. The unconfined design strength belongs to gravity, ESM and MRSM. In a nonlinear report it may appear only as a named reference, never as a failure. Hoops do not raise the shear strength in the codes, so never claim a confined value for shear. See [record_demands](../../docs/source/components/nonlinear_time_history/record_demands.py.md).
- Report solver convergence, ETABS equivalence and code acceptance separately. A passing solver or test is never engineering acceptance.
