# All running trials

When a **T3 critical** column is present, the **Diagonals** rows show coupling beam bar sets, angles, ties and clear spans by storey alongside the section dimensions. Equal section dimensions can have different reinforcement. Missing inputs remain unavailable until the saved assignment passes its file checks.

[Comparison](../../../../components/ui/trial_comparison.py) · [Monitor](trial_runs.py.md) · [Input checks](trial_sizes.py.md) · [Tests](../../../../tests/test_trial_runs.py)

**Assigned sizes** shows the sections supplied to each run before analysis. Use member checks to review actual demand. The summary reads `Study42/Trials/PAUSE_STARTS` on every refresh. **L5R40 · New starts held** shows only while an L5R40 run works, and applies to future runs of that study. Active trials keep their columns and the Trial 1 queue has its own status.

The tab shows a column for each active trial. Filters choose layout, earthquake, direction and bars. **Coupling beam size** gives width × depth and the clear span, and **Coupling beam diagonals** the diagonal bars. Each header identifies the layout, study, earthquake, direction, part and current analysis time. The Trial 1 common queue can have fewer workers than the total because the monitor also shows the original Trial 1 and L5R40 jobs. Paused and closed cases are available on **Progress and individual sizes**.

Each section is followed by its number of distinct objects per storey in parentheses. A range is grouped only when all columns repeat the same schedule. The beam count includes each object once across end and middle zones. Wall sizes show gross thickness × pier length. Steel plate counts refer to plated piers. Host braces replaced by FVDs are excluded from the active brace rows. A missing input shows as unavailable, separate from an absent brace or damper.

Rows with varying sizes or quantities have a gold member label. Equal values within a row share a colour. Use **Differences only** to hide common rows. The bar summary counts differences from the first loaded column named on each row. This reference is for comparison only. **Show bar changes** lists the actual recorded bar descriptions by storey, member and zone. Equal bar descriptions do not prove identical fibre locations or detailing. No colour indicates structural acceptance.

The monitor reuses the existing five-second refresh and the single background reader from the individual size panel. A full folder path identifies each column even if two jobs have the same earthquake and folder name. The reader checks for changed or missing inputs and removes closed columns. **Refresh** forces a new read. The monitor uses the saved inputs only and does not operate the workers when opened or closed.
