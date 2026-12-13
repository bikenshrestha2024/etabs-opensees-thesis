# NLTHA working mechanism in a similar OpenSeesPy repository, and what it means for this thesis

Status: planning note, 2026-12-13. Reference only; no code was copied. Source: the public scripts of the Nepal RC-building framework (github.com/nirajkyadav/Framework_for_Seismic_Assessment_of_RC_Buildings, MIT licence). The NBC_105_2020 script was read in full by a web-fetch agent; the CCP script only in part, so CCP details are unverified. Its data tables, notebooks and paper were not read.

## How that repository runs an NLTHA
| Item | What the script does |
| --- | --- |
| Model | 3D, small RC frames (about 4 storeys), `forceBeamColumn` with 6x6 fibre patches, 3 or 5 Lobatto points, rigid diaphragms, Transformation constraints |
| Transient set-up | Newmark 0.5/0.25, `EnergyIncr` 5e-4 with 10 iterations, Newton, `BandGen`, RCM numberer |
| Damping | Rayleigh 5 %, modes 1 and 3, mass plus committed stiffness |
| Input | One record per run, full record, `UniformExcitation` through a `Path` series, no scaling |
| Failed step | One 0.001 s sub-step, trying ModifiedNewton, Broyden, NewtonLineSearch, KrylovNewton in turn; then back to Newton |
| If all four fail | The loop exits and post-processing runs on the shorter record; the failure print is commented out, so a truncated run is stored as if complete |
| Speed | Not faster per run: it is `multiprocessing.Pool(6)` over about 100 samples times every record, a resume file of completed pairs, no plotting, and the raw time histories deleted after each run |
| Output | One summary row per run (peak base shear, inter-storey drift, a Park-Ang damage index, periods, record intensity measures); the ML models learn from those rows |

## Reading against this thesis
1. **The speed comes from many small models in parallel, not from a faster solver.** A 4-storey fibre frame is orders of magnitude cheaper than this 25-storey model with 3,400 E-SFI wall panels (38,040 equations, about 15 to 25 s of solver time per 0.01 s step). Nothing in that script reduces the per-step cost of our model.
2. **Its recovery chain is weaker than ours.** Ours already tries KrylovNewton before line search, bisects the step, relaxes the tolerance and records every rejected interval. One lesson to keep from theirs: a truncated run must be flagged, which our runner already does (`INCOMPLETE.json`).
3. **Things worth testing here, in order:**
   - Run independent cases in parallel (record, damper variant, lot): two at a time fit the memory of this machine; four cores are available.
   - Capture and store less during long runs (their runs delete raw histories); our capture cost was small (about 0.5 % of wall time), so this saves little.
   - A finer step only through the sharpest input events (Kobe Y at 2.27 s, X at 2.37 s) instead of everywhere.
   - A reduced-order model for damper and outrigger parameter sweeps, calibrated on a few full runs (see the surrogate plan).
4. **Not applicable:** their `EnergyIncr` 5e-4 test would loosen our convergence criterion; the thesis keeps `NormDispIncr` 1e-6 and labels runs as research-only. Their model reductions (no walls, elastic parts) would change the physics under study.

## Other sources found by web search (titles and links only; none opened or run)
- OpenQuake vulnerability toolkit `vmtk` (`openquake.vmtk.modeller`, OpenSeesPy nonlinear time history on MDOF systems) and its NLTH documentation: a structure for a fast reduced-order driver.
- STAIRLab OpenSees gallery (stairlab.github.io/opensees-gallery): OpenSeesPy steel frame with modal, pushover and time-history functions.
- NHERI SimCenter quoFEM documentation, Gaussian-process surrogate example with OpenSeesPy as the engine (one-storey building).
- `nassermarafi/SRCSWArchetypes`: OpenSees scripts for 69 special RC shear-wall archetypes, 4 to 40 storeys (language not checked; no outriggers mentioned).
- Papers: SVD-enabled surrogate for nonlinear structures under dynamic loading (arXiv 2206.05720); LSTM surrogates of OpenSees models including a 42-storey frame-core tube; a transfer-learning surrogate for a 20-storey steel frame (arXiv 2512.14161); OpenSees forum threads on step-by-step fallback chains for SFI_MVLEM convergence.
No source in this list uses outriggers with FVD and E-SFI walls, so none replaces the approach in the surrogate plan.

## Open items
Choice of reduced-order model; whether a two-case parallel run on the Windows machine is feasible; verification of the CCP script and of any listed repository before reuse.
