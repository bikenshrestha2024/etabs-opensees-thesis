# M0–M6 gravity and modal extraction

[Batch and restart](layout_batch.py.md) · [Numerical model](layout_kernel.py.md) · [Results](layout_report.py.md) · [Geometry checks](layout_mesh.py.md)

The standalone entry point is `python -B -m tools.kobe_recovery.layout_basis M6 Layouts_Study/Bases` in the private One_Metre workspace. Use the batch controller in normal operation. It builds into a temporary directory and validates before promotion. A standalone attempt needs a fresh destination. It checks the existing gravity audit, configuration, model, link plan, 25 floor elevations, unique links and 32 physical foundations. It removes only the active fluid links before modal extraction. The projected directions reintroduce the nonlinear force in the coupled integration.

The private 1 m variant has 23 wall base transfer locations. These transfer their response to physical supports. The archived 44-point ETABS mesh is a different mesh. Keep the audited gravity cases separate. The dynamic comparison uses the seismic gravity preload, including the configured 0.30 live fraction for applicable loads. It does not resolve initial static seismic-state transfer, pointwise support reactions, code compliance, stiffness modifiers or material calibration.

For each of 96 positive modes, divide translations by the square root of the nodal translational mass quadratic form. Save the X and Y participation factors, floor shapes, axial projections, 100 spring shear projections and the initial gravity shear. The retained mass fraction uses the sum of squared participation factors divided by total mass per axis. In this model the openings use shared jambs, elastic arms and high initial shear stiffness. Check modal mass and static gravity before interpreting relative response. See [OpenSeesPy modal properties, §5.10](https://openseespydoc.readthedocs.io/en/latest/src/modalProperties.html).

The basis depends on local case files, edge_modal, edge_report and the pinned OpenSees runtime. The checkout contains the helper code. It does not contain private model inputs or the new result folders. The batch accepts the original extraction fingerprint for the same implementation before Ruff converted set and dictionary syntax. Preserve the manifest and original files when repeating the study.

The optional --chevron calculation records actual beam midpoint work points and projects signed modal relative motion onto the two inclined chords. [Apex projection](apex_projection.py.md) and [screen](chevron_screen.py.md) describe the separate basis and checks.
