# V144 exploratory gravity archive audit

[`Verification_V144/`](../../../Verification_V144/) includes two gravity checkpoints with the same applied total of 286,447.788933 kN. The standalone ULS checkpoint records a minimum vertical displacement of −18.951 mm in 189.780 s. The SLS checkpoint embedded in the input inventory records −14.731 mm in 85.445 s. The audit recomputes each total vertical reaction balance from its saved load and reaction. The archived `AS_CONFIGURED` preload uses a Live factor of 0.3 and a Roof Live factor of 0.0. It provides no full `1.0D + 1.0L` reaction comparison, per-support verification, or NBC acceptance.

The V144 release manifest matches the gravity JSON bytes. The inventory and status note match after CRLF normalization in the reviewed checkout. The three historical Python scripts differ from the manifest after testing both LF and CRLF. Those scripts expect a local Windows export or a historical runtime and were left untouched. The status note records interruption during modal analysis and distinguishes the synthetic plot fixture from building response. The folder contains no completed transient history or generated plot to recover.

## Inspect saved evidence

```text
python tools/audit_exploratory_gravity_archive.py
python tools/audit_exploratory_gravity_archive.py --output-root <existing-writable-folder>
```

With no option, the command prints JSON. An explicit output owner creates a fresh `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/EXPLORATORY_GRAVITY_ARCHIVE/` case with `02_RESULTS/Exploratory_Gravity_Archive_Audit.json`. The report contains checksums and selected scalar values. It omits the archived absolute paths and keeps the ULS and SLS records separate.

A mismatch in the gravity JSON, inventory, or status note yields exit 1 and a failed manifest. Script discrepancies are reported independently. A checked run records `PREFLIGHT_ONLY_NO_SOLVER_RUN` and engineering acceptance `NOT_VERIFIED`. The audit reads the archived scripts as data. New source-matched trial runs use [Module 27](../../programs/15_BUILDING_NONLINEAR_TRIAL.md). [Audit source](../../../tools/audit_exploratory_gravity_archive.py)
