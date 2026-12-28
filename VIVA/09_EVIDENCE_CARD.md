# Evidence card for a result slide

[Contents](README.md) · [Examiner questions](07_EXAMINER.md)

Copy this page for each claim. Use **missing**, **failed**, **incomplete**, **outside scope** or **verified**, with an explanation. Treat a blank cell as unknown. Replace the examples of requested evidence with links to your actual records.

## Identity

| Item | Fill in before presenting |
|---|---|
| Claim | One measurable statement, comparison scheme, units and decision threshold |
| Provenance | Commit, model hash, run ID, date and time zone, script and interpreter versions, raw output path |
| Configuration | M-number, band elevations, belt and cap, physical member counts, active devices and host removals |
| Variant | Coupling formulation, plate faces, thickness and extent, stiffness, mass treatment, material properties and reinforcement schedule revision |
| Method | Gravity, initial P–Δ, ESM, MRSM, linear history or NLTHA, limit state, combination, direction and eccentricity |
| Input | Spectrum parameters or paired accelerograms, source, scale, orientation, units, step and duration |
| Completeness | Requested and completed stages, last time, failed steps, retries, recorder gaps and errors |

## Measurements

| Result | M0 or matched control | Alternative | Trace to evidence |
|---|---|---|---|
| Gravity weight / base reaction / residual, kN | | | Load pattern, signs, all restrained DOFs |
| Seismic weight and added net plate weight, kN | | | Mass by storey, density and replaced volume |
| First three periods, s and cumulative mass, % | | | Mode identity and directions |
| ESM, raw MRSM and scaled force, kN | | | Separate ULS/SLS and X/Y |
| Maximum storey drift, % | | | Storey, pair of points, direction and time |
| Peak absolute floor acceleration, g | | | Floor, component, input restoration |
| Residual drift, % | | | End-of-motion resting interval |
| Member or joint utilization | | | Physical ID, end, cut, forces, clause, capacity and governing combination |
| Critical FVD force, travel and energy | | | Leg ID and time for each metric, units and qualification bounds |
| Open details and supplemental flags | | | Owner, evidence needed and impact on conclusion |

For a lower-is-better positive demand, report reduction as $100(D_\mathrm{control}-D_\mathrm{trial})/D_\mathrm{control}$. For example 1.20% to 0.90% is 0.30 percentage points, or a 25% relative reduction. A zero baseline needs an absolute change. For paired records say whether you averaged individual reductions or compared the two aggregate demands. Retain each individual comparison and any failed attempts.

## Proof to keep off the main slide

- **Analysis evidence.** One plot with labelled axes, signed convention, common range and run IDs. Keep the raw time series, numeric table and script that created it.
- **Recorder evidence.** One physical member → analysis components → recorder columns → compatible cut → demand → resistance. Reconcile active tag sets and any deliberate duplicate instrumentation.
- **Coordination evidence.** If exported to Revit, compare units, insertion point, orientation, levels and stable IDs with the analysis model. Check plates against opening trim, roof hooks and reinforcement. Check moving damper envelopes against slabs, braces and connections. Distinguish intended shared interfaces from physical interference. Maintain a clash register with object IDs, location, clearance rule, owner and verification date. An incomplete geometric model cannot prove clearance.
- **Decision evidence.** One reason the conclusion could change, the follow-up test and the unresolved limits on use. Identify the reviewer responsible for the design decision.
