# Studio numbered workflow routes

The Module 37 operations tab uses the shared registry for numbering and
filenames. The route table records the existing window or command owner and
its input selection requirements. The controller keeps analysis checks and
selected assembly identity in the case workbench.

Command help comes from the canonical launcher's `--help` output. The
workflow passes arguments as an argument vector with each nonempty line
representing one argument. It supplies fixed paths for case-bound commands and
rejects options that would override those paths. The launcher owns validation,
runtime settings, and result publication. Studio records process output in a
fresh log under the selected export's software diagnostics directory or in
the system temporary directory when there is no selected export.

Regression coverage checks all registry routes, Windows path handling, model
binding, launcher dispatch, logs, and packaged standalone dependencies. No
launcher or process exit confirms an engineering result.

## Stiffness and load transfer

Use **Numbered operations** for 38–44. Commands 38 and 39 take an
explicit matrix or snapshot. Command 40 binds the selected export. Command 41
uses the selected export, unless you type `--table` with a storey table or
`--export` with another case. Supply the results folder for 42, the device set
and exports for 43, or the exports and spectrum for 44. Enter one argument
per line. The elastic [coupled-wall check](../../../programs/COUPLED_WALL_CHECK.md)
does not evaluate a nonlinear dynamic joint balance.

## Continue a saved operation

Open **Continue saved workflow** from the converter OpenSees Studio menu,
the Studio workbench's Numbered operations tab, or either linked Studio
Analysis list. The selected assembly must match the saved model, assembly
configuration and source EDB hashes. The workbench reopens the original
operation for review. Numbered command forms restore their entered options
with **Save for later** or after a launch. You confirm the command again
before execution. Saved output and command logs remain available from
the owning stage.

The continuation files belong to the selected export's
`09_SOFTWARE_DIAGNOSTICS/OpenSees_Studio/<model SHA-256>/Workflow_Continuation`
folder. A changed source or settings requires selecting an operation
on the current model. Continuation is at the workflow level. Each solver
controls its own numerical checkpoints.
