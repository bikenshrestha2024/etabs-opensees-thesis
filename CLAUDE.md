> **READ FIRST — REQUIRED BEFORE ALL EDITS:** Start with root [AGENTS.md](AGENTS.md), [the physical-model contract](engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md), and [the complete mandatory agent skill](.agents/skills/etabs-opensees-read-first/SKILL.md). Use [Claude preflight alias](.claude/skills/etabs-opensees-read-first/SKILL.md). The real foundation has **32 physical supports**. Derive wall mesh points from the selected geometry. Full gravity is **100% DL + 100% LL**; seismic weight is **NBC 105:2025 Table 5-1**, a different case. Emit preflight acknowledgement before editing. Do not claim native acceptance from total reaction balance.

# Claude Code — ETABS–OpenSees Thesis
Read `AGENTS.md` and `engineering/rules/CORE_RULES.md`. Use existing `.claude/skills/token-saving/SKILL.md` rather than creating redundant skills. Scan existing modules/tests before editing; do not rewrite existing research methods. Preserve scientific source and Windows/Spyder compatibility. One bounded task and minimal file slices per session. Do not modify source EDB or mislabel solver PASS as engineering acceptance. Save actual edit evidence to `engineering/agent_edits/` when a change is made; model label UNKNOWN if not available.

## One current building

**Current research model, 31 December 2026: Trial 3.** [Sizes and results](docs/validation/20261230_FINAL_SIZES/README.md). The study is `OutriggerBeamsT3` and its models are in `OutriggerBeams/T3/Cases`. The configuration of each layout holds the width and depth of all 750 beams. The beams are 650 × 1,050 mm, 650 × 950 mm in storeys 14 to 24, and 950 × 1,150 mm for 20 beams of storey 12, all 30 of storey 13 and 28 of storey 25, the floors of the braces and dampers. Columns are 1,300 mm square. Walls are 600 mm thick with a steel plate of 55 mm in storeys 1 to 5 and 36 mm above. Coupling beams are 600 × 1,500 mm. Slabs are 140 mm, `ShellDKGQ`. Braces are CHS 406.4 × 20 mm without ribs. Bars are Fe550. Concrete is M45, **cube** strength 45 MPa and **cylinder** strength 36 MPa. Storeys 13 and 25 are 3.80 m high and the other 23 are 4.00 m high. The roof is at 99.60 m. Local connections are idealized and hardware masses are excluded. Retain direct forces and the nominal inverted-V imbalance. Report the extra 2.75 factor on adjacent RC seismic actions only as a sensitivity, per the thesis assumption. This is not a code exemption or design approval.

**Running now.** The short nonlinear runs of Trial 3, the three bar sets, the user's decision on Hector Mine and the one comparison of M0 to M6 are described in [AGENTS.md](AGENTS.md) under *Nonlinear runs of Trial 3*. Read it before you change a run, a bar or a comparison.

**Former model.** `Depth650_4000/Cases` had one plate of 36 mm in all storeys and no 650 × 950 mm beams. Its [schedule and results](docs/validation/20261227_DEPTH650_4000/README.md) stay readable with `ScreenWidths.json`, `Depths.json`, Frame/Nominal/DirectPull and EnvelopeLinks.csv. Its 56 shared beam-zone and four column flags belong to it alone. New runs on it are refused.

**Nonlinear runs of Trial 3** follow the steps of [Review 57](docs/validation/20261230_REVIEW57/README.md), because their bars come from the [tables of the trial](docs/validation/20261230_FINAL_SIZES/Tables/Map.csv). They use a frozen copy of the program that still has the old hinge limits. Build it again before new runs. The user has put new nonlinear runs on hold.

**Cube or cylinder.** NBC 105, IS 456 and IS 13920 use the cube strength fck. ACI 318, ASCE 7 and 41, PEER and Mander use the cylinder strength f'c. Name the kind beside every strength. Convert only with `cylinder_strength` and `cube_strength` of [concrete_grade.py](components/sections/concrete_grade.py). The [guide](docs/source/components/sections/concrete_grade.py.md#cube-or-cylinder) lists every source and formula.

**Analysis limits.** Match all model, configuration and load digests. The uniform 900 mm comparison and all previous histories are separate. Check direct actions, brace imbalance and the uncapped amplified comparison separately. Earthquake peaks remain conditional on complete acceptance, including wall mesh and transfer verification.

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

## Net wall study of Codex (19.05 mm, closed)

[Study](docs/validation/CHS406.md) · [Schedules](REPORTS/STUDIES/CHS406/README.md). It stays as an archive. With 19.05 mm four braces of M1 are over the limit at full length, with 20 mm none. New work uses the current study above.
