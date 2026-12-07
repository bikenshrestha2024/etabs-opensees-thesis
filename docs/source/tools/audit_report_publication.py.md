# Audit report refresh

[Source](../../../tools/audit_report_publication.py)

The integrated repository, cross-module consistency and output-stage ownership
audits render their reports in a short hidden staging directory under the
selected output directory. Short staging filenames preserve the final path budget. A rendering failure leaves the previous files
readable. The publisher backs up only the files it will replace, checks for
symbolic links and detectable junctions, and publishes the requested overview
after its companions. Other reports under the same directory keep their paths.

A persistent hidden `.audit-refresh.lock` file coordinates publishers using
the same output directory. Its OS lock is released when the file closes.
This local file is excluded from report indexes. A blocked refresh fails
before replacing any files. A failure during replacement rolls back completed
replacements. If the rollback also fails, the error identifies the unresolved
report paths and the retained recovery directory. Its `map` file identifies the staged and backup names for each final report.

Each file replacement is atomic on its destination filesystem. Readers that
open several files during publication can observe a mix. A forced process exit
can interrupt rollback. Live Windows shares and Excel-held reports have
separate filesystem validation requirements. The reports describe static
software evidence and preserve independent engineering acceptance gates.

[Integrated audit](audit_repository_integrated.py.md) · [Cross-module consistency](audit_cross_module_consistency.py.md) · [Stage ownership](audit_output_stage_ownership.py.md)
