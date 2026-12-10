# 2026-12-06 Agent skills setup: domain docs point to CONTEXT.md

Model: UNKNOWN (not observed).

READ-FIRST CONTRACT: checked (AGENTS.md, READ_FIRST_PHYSICAL_MODEL_CONTRACT.md, etabs-opensees-read-first SKILL.md, CORE_RULES.md read before editing). 32 physical supports + 44 shear-wall mesh points; gravity 1.0D+1.0L; NBC 105:2025 Table 5-1 seismic weight. Documentation-only change; no source, model, load, mass or test touched.

Changed
- `docs/agents/domain.md`: replaced the reference to a nonexistent root `GLOSSARY.md` with the standard single-context layout (`CONTEXT.md` at the root plus `docs/adr/`). Neither file exists yet; the domain-modeling skill creates them when terms or decisions are resolved.

Status: no code, default or physical-model contract changed. No solver or native acceptance claimed. Tests not run (docs only).
