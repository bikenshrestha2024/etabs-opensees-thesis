# device_recording.py — implementation guide

**Source:** [components/nonlinear_time_history/device_recording.py](../../../../components/nonlinear_time_history/device_recording.py)
**Source blob SHA:** 32b0a47be3ac174d8b888badc51a94d68861709f
**Workstream:** 04 FVD/BRB device channels.

## Input contract and failure gate

Use the module's exact function docstrings and the corresponding stage guide under docs/programs. All data are kN-m-s model units unless source quantities explicitly say mm, MPa or g. Nonfinite, missing, mismatched or unapproved inputs must block the relevant analysis rather than be interpreted as zero.

Model construction, response recording and Stage 38 package checks use the same active-device resolver. A `FRAME:<ETABS ID>` assignment resolves to one assembled segment. A `SOLVER:<tag>` assignment carries the saved ETABS frame ID, ordered end nodes, section and assembled model SHA-256. The resolver rejects missing, shadowed, ambiguous or stale selections. Review and save an older solver-tag selection again to record this evidence. Inactive candidates can still be kept in the override file. [Saving a mapping](../sections/mapping_audit.py.md#source-binding-for-active-device-segments)

## Provenance and cited method

NBC 105:2025 is governing seismic basis (DUDBC). Wall model formulation: Kolozvari et al. (2023), https://doi.org/10.1016/j.engstruct.2023.116700. Research device context: Korkmaz & Kircil (2026), https://doi.org/10.3390/buildings16040711. Only cite the relevant physical domain: these papers do not validate this specific building.

## Verification

Unit test: tests/verify_device_recording.py. This is a solver-free input/response behavior check. A successful test cannot establish true nonlinear wall convergence, experimental calibration, structural performance or device approval. Native OpenSeesPy and source ETABS comparisons must still be run.

[Guide index](../../00_SOURCE_GUIDE_INDEX.md) · [Thesis gates](../../../00_THESIS_ACCEPTANCE_GATES.md)


## 2026-12-01 — case-local prepared FVD/BRB sampler

The standard NLTHA runner loads the assembled source nodes once per case and reads fixed original device end-node mappings. Previously each accepted device sample recomputed the same initial axis from these fixed coordinates. The new `prepare_device_sampler` computes that axis once and snapshots the mapping and gravity-reference axial projection at case setup; it returns a callable for accepted-step recording. The legacy public `device_sample` still recalculates the axis on each call for compatibility. Both paths use the same private sample implementation: identical displacement and velocity projections, native query order, FVD basicForce / BRB axialForce selection, scalar/finite checks, accepted-step time, output fields and unqualified sign/energy/fatigue flags. Rebuild the sampler for every new case/domain/source geometry. Do not cache any live native response. No device model, integration algorithm, support, units conversion, or peak/work calculation is changed. The existing model-unit/output-unit assumption is not newly validated.

Controlled local replay: Python 3.13.5 Linux; exact copied original sampling body and proposed shared implementation, mock solver, 32 devices (alternating FVD/BRB), 1,000 steps of 0.005 s, 32,000 records. Coordinates for node n: (0.37n, 0.13(n mod 7), 0.41(n mod 5)); device i joins i+1 and i+2 (i=0..31), tag=100001+i. Mock displacement at time t: (n*0.0001+t*n*0.00003, -n*t*0.00001, n*0.00002,0,0,0); velocity=(n*0.00003,-n*0.00001,0,0,0,0); scalar force=(tag-100001)*sign*0.0123*t, sign=-1 for FVD and +1 for BRB. Prepare at t=0. Full record dictionaries compared exactly. Five alternating repetitions including setup, mock calls and dictionary creation: median old 150.404641 ms, prepared 114.983093 ms (1.308x, 23.55% less time). Native OpenSees calls, solver wall time, peak memory and Windows performance not measured. Benchmark is not device qualification. Regression tests compare full sample dictionaries and query order, exact summarized demands, axis setup count, geometry isolation and live invalid/nonfinite response rejection. Four legacy public citation exceptions resolved; new public helper tagged from inception.

## Literature links (indexed)
The code in this module cites these indexed papers. A citation records provenance, not validation of this building.
- L054: Mario Aguaguiña et al., *Loading protocols for qualification testing of BRBs considering global performance requirements*, doi:10.1016/j.engstruct.2019.03.094. Read; see `LITERATURE/MASTER_LITERATURE_INDEX.csv` and `docs/validation/LITERATURE_CODE_MAP.csv`.

## FVD stroke reference (2026-12-10)

`summarize_device_demands` provides `l158_terminal_travel_ratio`, the peak absolute gravity-relative terminal motion divided by the 900 mm literature reference. The L158 value refers to piston travel. `l158_stroke_ratio` is empty and `l158_stroke_status` reports that piston travel is unavailable. Computing piston motion needs the verified Maxwell spring, aligned force sign, baseline force and device gap convention. [REF L158 Sect. 2.2, printed p. 5023]

## Peaks for the run table

`saved_fvd_peaks(run)` returns the largest damper force and stroke of a saved run. It reads the final summary, or the saved device history when the run was stopped or still goes.
