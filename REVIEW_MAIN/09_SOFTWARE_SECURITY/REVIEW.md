# Module handoff and readiness evidence

## Readiness model fingerprint · 2026-12-07

Reselecting the same path could still export a stale assessment after someone edited, deleted or created the model builder at that path. The dashboard now checks the resolved builder path and SHA-256 before creating the diagnostics run and again before publishing the staged reports. A mismatch before staging prompts a refresh. A mismatch during staging records a failed run and leaves the reports unpublished. Draft validation and the displayed assessment also use the same builder fingerprint from a single read. [Backend guide](../../docs/source/components/model/readiness_dashboard.py.md) · [Findings and verification](../../engineering/agent_edits/2026-12-07/09-readiness-source-revalidation.json)

## Readiness dashboard export · 2026-12-07

The dashboard previously wrote both reports to fixed paths, so the next export could overwrite them. It also used the project field at export time, which could place an earlier assessment in a different project. The export now checks that the project and model selections match the assessment and creates a fresh `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/READINESS_AUDIT/<run-id>/` in the owning export. [Dashboard guide](../../docs/programs/02_NONLINEAR_READINESS_EVIDENCE_DASHBOARD.md)

The pair is staged before publication to `02_RESULTS`, with the JSON published last. `00_INPUT_SOURCE/CASE_MANIFEST.json` carries the assessment's recorded model-script SHA-256 when available. Publication failures record `FAILED`. Published assessments record `INCOMPLETE` for solver status and `NOT_VERIFIED` for structural acceptance because they contain readiness evidence. Earlier diagnostic exports remain readable at their original locations. [Findings and verification](../../engineering/agent_edits/2026-12-07/09-readiness-audit-publication.json)

## Historical source reviews

The November reviews describe the source-to-solver handoff and its validation gates at their pinned baselines. Native ETABS/OpenSees equivalence and full-history acceptance remain separate engineering checks. [Handoff audit](20261123_ALL_MODULE_ETABS_OPENSEES_HANDOFF_AUDIT.md) · [Handoff follow-up](20261123_ALL_MODULE_HANDOFF_FOLLOWUP.md)
