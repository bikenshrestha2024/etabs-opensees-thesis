# Historical V163 and V164 diagnostics

Use this folder to trace the recorded first-step experiments and the V164
static connectivity result. The two archived scripts depend on historical
runtime, model, and motion paths. For a fresh run, start from the current
launchers and record the exact source identities used. [Original V163 note](../archive/previous_versions/HISTORICAL_NOTES/RESEARCH_DIAGNOSTICS/00_V163_NONLINEAR_DIAGNOSTIC.md)

| Archived experiment | Native return | Recorded time |
| --- | ---: | ---: |
| [Zero motion without eigenanalysis](diagnose_nl_first_step.log) | 0 | 0.005 s |
| [Zero motion after eigenanalysis](diagnose_nl_eigen.log) | 0 | 0.005 s |
| [Force-only probe](diagnose_nl_force.log) | 0 | 0.005 s |
| [Kobe excitation after eigenanalysis](diagnose_nl_motion.log) | -3 | 0.0 s |
| [Kobe excitation without eigenanalysis](diagnose_nl_motion_no_eigen.log) | -3 | 0.0 s |

The archived [first-step probe](diagnose_nl_first_step.py) and
[force probe](diagnose_nl_force.py) record isolated 0.005 s attempts. The
outcomes leave the cause of the failed first step and full-record acceptance
open. [Current nonlinear triage guide](../docs/programs/21_NLTHA_TRIAGE.md)

The [V164 connectivity output](load_connection_audit_v164.json) records
direct sharing for 350 slab objects and 375 wall objects in its historical
export. Direct sharing is a topology observation. Check constraints, force
recovery, and same-source ETABS comparison separately.

## Save current connectivity evidence

From a complete checkout, run:

    python 16_AUDIT_LOAD_CONNECTIONS.py "<assembled export folder>" --save

The launcher emits JSON on stdout and prints the saved path on stderr. Look
for the saved JSON in the owning export's
`09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/LOAD_CONNECTION_AUDIT/<run>/02_RESULTS/`.
The run manifest tracks the source-model and launcher hashes and identifies
the output as a static preflight. Omit `--save` for a read-only printout.
[Connectivity audit guide](../docs/programs/19_AUDIT_LOAD_CONNECTIONS.md)
