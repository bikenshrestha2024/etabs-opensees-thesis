---
name: literature-values-nltha
description: Use for any task that sets, changes, cites or checks a nonlinear-model value taken from literature (walls, SteelMPF, FSAM, fiber sections, FVD, BRB, braces, damping) or that runs or prepares NLTHA in the ETABS-to-OpenSeesPy thesis repo. Enforces one source per component and uniform callable values.
---

> **MANDATORY PRE-EDIT GATE:** Read `AGENTS.md`, `engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md` and `.agents/skills/etabs-opensees-read-first/SKILL.md` before editing. **32 supports + 44 shear-wall mesh points**; full gravity **1.0D+1.0L** is separate from **NBC Table 5-1 seismic weight**.

# Literature values and NLTHA

Follow the canonical rules in `engineering/rules/LITERATURE_VALUES_AND_NLTHA.md` (read it whole; this skill only summarizes).

1. Take values from `components/sections/verified_source_values.py`; never retype a number. Keep units uniform (MPa, kN/m, ratios).
2. One source per component. Check `components/nonlinear_time_history/source_purity.py`; use `--require-single-source` for runs. Record conflicts between papers as `DIFFERS_DOCUMENTED`; do not silently change a card.
3. Mark a paper read only after reading its methods and values; verify DOIs on Crossref; do not misattribute numbers.
4. After changes: regenerate the registers and literature maps, run the suite, commit, merge `origin/main`, regenerate, rerun, push.
5. NLTHA: `--check-only`, then a 1 s trial, then the quick check over the published intervals (`--peak-window`), then the full record, using the registered SHA256-matched A/B pair only. Mark unexecuted native or Windows runs PENDING.
