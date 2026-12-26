> **READ FIRST — REQUIRED BEFORE ALL EDITS:** Start with root [AGENTS.md](AGENTS.md), [the physical-model contract](engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md), and [the complete mandatory agent skill](.agents/skills/etabs-opensees-read-first/SKILL.md). Use [Claude preflight alias](.claude/skills/etabs-opensees-read-first/SKILL.md). The real foundation has **32 physical supports**. Derive wall mesh points from the selected geometry. Full gravity is **100% DL + 100% LL**; seismic weight is **NBC 105:2025 Table 5-1**, a different case. Emit preflight acknowledgement before editing. Do not claim native acceptance from total reaction balance.

# Claude Code — ETABS–OpenSees Thesis
Read `AGENTS.md` and `engineering/rules/CORE_RULES.md`. Use existing `.claude/skills/token-saving/SKILL.md` rather than creating redundant skills. Scan existing modules/tests before editing; do not rewrite existing research methods. Preserve scientific source and Windows/Spyder compatibility. One bounded task and minimal file slices per session. Do not modify source EDB or mislabel solver PASS as engineering acceptance. Save actual edit evidence to `engineering/agent_edits/` when a change is made; model label UNKNOWN if not available.

## Current common sections

Codex and Claude use the same sections. Read [the rule in AGENTS.md](AGENTS.md) and run `python -m components.model.common_sections "<folder with M0 to M6>"` before any run. Use the retained inverted-V SHS 350 × 350 × 16 mm with four 84 × 15 mm ribs on active steel ([why](docs/validation/20261226_SHS350x16_R84x15_SIZES/README.md), 90 × 14 mm until 26 December 2026), Cd 5,200 per FVD leg, and one 28 mm steel plate in every wall pier ([why 28 mm](REVIEW_MAIN/09_ENGINEERING_QA/08_WALL_STEEL_PLATES/README.md)). Keep older runs separate. See [R90](REPORTS/STUDIES/R90/ALL_LAYOUTS/FVD_SIZING/R90_20261225_1453/Review.html).

## Agent skills

### Issue tracker

For reading or publishing tickets, use [GitHub Issues](docs/agents/issue-tracker.md).

### Triage labels

When triaging an issue, use the [triage label mapping](docs/agents/triage-labels.md).

### Domain docs

Before naming thesis concepts or proposing design changes, consult the [domain documentation guide](docs/agents/domain.md).

### Literature values and NLTHA
Before touching a literature-based value or an NLTHA run, use `.claude/skills/literature-values-nltha/SKILL.md` and [the canonical rules](engineering/rules/LITERATURE_VALUES_AND_NLTHA.md). Test command: `python3 -m pytest tests -q -p no:cacheprovider --deselect tests/test_material_result_display_recovery.py`. Edit evidence goes to `engineering/agent_edits/` with the observed model label, UNKNOWN if not observed.

### Multi-agent coordination
Before editing or resuming work, follow the [shared handoff protocol](engineering/agent_edits/HANDOFF.md).

## Common evidence for outrigger comparisons

Start with [our numbers against the papers](docs/validation/20261226_PAPERS_AGAINST_DESIGN/README.md). It says which number to use where the two agents differ. See [the shared M0–M6 evidence](VIVA/14_EVIDENCE.md), [paper IDs and versions](LITERATURE/CHS457_EVIDENCE.csv) and [CHS457 linear study](docs/validation/CHS457.md). R84 nonlinear histories and CHS457 linear results have different section hashes. Match the layout, reinforcement, loads, coordinate system, station and time basis before comparing demands. Keep Annex B and IS shear separate. The full-web average is a literature comparison. Preserve the design indices and connection exceptions.

The [CHS457 bar, brace and connector trial](docs/validation/CHS457_DETAIL.md) reuses the linear actions. Its changes are proposals. Keep them separate from R84 histories. Verify the CHS product, wall basis and expected yield factor before any future use in a history. The nominal A1085 check uses Ry 1.25. A generic 1.10 cannot stand in for a product certificate. The optional end stubs add weight if adopted.

The [paired CHS457 reruns](docs/validation/CHS457_RECHECK.md) compare M45 to a net M60 wall trial with the same P28 geometry. Do not merge the material cards. Three net M3 cuts need verified transfer and the split hook trial fails at 164 ends. Keep connection, pryout, short-pier and history review open. The M60 Studio views carry no analysis settings.

The original Ø20 at 100 mm web is a comparison assumption only. Refer to [the demand-derived pier schedules](REPORTS/STUDIES/CHS457/Recheck/Horizontal_Piers.csv) and [reaction reconciliation](docs/validation/CHS457_REACTIONS.md). These are proposals for the NET60 wall trial. Do not transfer them to a different model hash or count plate and concrete action twice.

Use [CHS457 all-M45 common proposals](docs/validation/CHS457_BARS.md) for the M45 reference. Keep M60 net shell results separate. Six gross ESM flags, local 2 m geometry, coupling width and anchor conflicts and joint and plate transfer checks remain open. Do not promote these schedules into the history domain without revalidation.

## M45 net wall study and 20 mm controls

[Study and governing assumptions](docs/validation/CHS406.md) · [Schedules and force comparisons](REPORTS/STUDIES/CHS406/README.md)

Use the 19.05 mm CHS406.4 net-wall results for the matched seven-layout run. Keep the 20 mm first-order archive, the 20 mm P-Delta controls and previous CHS457 runs separate. Brace 1232 depends on both the force basis and the unsupported length. For M3 storey 13 report concrete shear, steel shear and the total at the same cut. The plate share requires connection verification. Research only, with open detailing. Claude retains the nonlinear tower runs.
