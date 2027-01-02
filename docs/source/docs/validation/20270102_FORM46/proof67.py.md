# Paired proof and Hector Mine checks

[Calculation](../../../../../docs/validation/20270102_FORM46/proof67.py) · [Compact results](../../../../../docs/validation/20270102_FORM46/Proof67.json) · [Comparison](../../../../../docs/validation/20261231_FINAL_RUNS/QuickResults/Sizes/Layout_Comparison.md)

The replay uses four main Line-bar cases and one separate repeat with Paired reinforcement. It verifies completion, local history, configuration and case receipts. The repeat must share the original motion, plan and model. A main-queue identifier alone cannot distinguish it.

Run proof67.py in an isolated, single-threaded interpreter with the outputs directory and a new destination JSON path. Closed local member histories must already exist. The calculation uses the project's existing section-only OpenSees tests and the stored building histories. It neither solves the tower nor changes queue files. The Excel and Word exports read the compact results without OpenSees.

Four common columns were checked by cage definition, including confinement. Each interaction surface uses 14 axial forces and four moment directions. The calculation checks 450 columns and both ends per window at simultaneous saved steps. It interpolates the moment resistance in axial load and angle. The axial ratio separately uses the sampled compression envelope over 0.80 P0. This replay reproduces the project's rules. It cannot certify the underlying material modelling, surface discretization, convergence of every section probe or all-step histories.

Each window also has 225 pier equilibrium checks at signed peak shear. RC demand uses its own peak and net thickness. Independent component peaks cannot be summed. The net reference is 0.62 times the square root of the cube grade in MPa, over 0.8 times length times net concrete thickness. This supplementary comparison remains distinct from the full plate design action. Beam cover uses Material_States.csv over 0.006 and may differ from a direct fibre measurement.

The separate proof is a 6 s repeat of M5 Northridge XY part 1. Its baseline wall estimate of 0.939 comes from the [Paired study](../../../../../docs/validation/20270102_PAIR_BARS/README.md). The solved response replaces that estimate only for this interval. Proof actions are excluded from comparative averages and production counts. The 118 recorded checks cover 94 main actions plus 24 proof actions.
