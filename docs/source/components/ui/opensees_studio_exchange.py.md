# Shared Studio models and runs

[Source](../../../../components/ui/opensees_studio_exchange.py) · [Module 37](../../../programs/OPENSEES_STUDIO.md)

When launched from Module 37, the two source editions of Studio publish native
model revisions and solver outputs to the selected export's local diagnostics
folder. Both Studio case selectors discover the other edition's records. The
thesis GUI lists them under **Find saved runs and revisions**.

The exchange binds each revision to the base EDB, assembled model and
configuration digests. Each Studio run points to one exact model revision and
records its edition, case settings, units and result files. Static results
include displacement and reaction tables. Modal results include the available
eigenvalues and frequencies. Original result fields and available time-history
recorders are retained separately. Publication stages the entire record before
it becomes visible.

Reopening a revision from Module 37 makes an editable copy in its originating
Studio edition. The two native formats and the thesis solver input format
have different modeling features. Model revisions remain available inside all
three apps as source files and evidence. Editing them in their originating
format preserves the exact original assignments. The thesis analysis
shortcuts use the verified converted assembly.

Native project inputs may refer to other local files such as ground motion
records. Keep those files with their source project when reproducing a run.
Shared results carry the originating solver's recorded data and status.
