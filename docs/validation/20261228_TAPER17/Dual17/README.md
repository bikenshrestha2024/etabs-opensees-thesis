# Independent frame and global response audit

The two study folders are separate. Depth650_4000 contains the original uniform P36 analyses. Taper17 contains the 55/55/45/45/36 mm proposal. Stage completion requires matching model and configuration digests. An empty result table with a waiting notice means that the corresponding analysis has yet to produce verified records. No design approval follows from this audit.

## Reading the tables

- **Geometry.csv** derives elevations, first-storey net pier areas and end-to-end wall lengths directly from the model. The grouped concrete-wall interpretation gives H = 99.6 m, two X wall lines and three Y lines. Gross wall thickness includes the plate. Contributing area excludes door openings. The last two columns show sensitivity to treating the piers individually or using the alternative structural-system coefficient. Their values do not modify the model.
- **Gravity.csv** checks the balance between applied D + L and vertical reactions and records the initial P–Δ ratios when available. Six support checks are expected, including each source load pattern. The seismic weight in Periods.csv is separately checked against the active mass ledger when provided.
- **Periods.csv** recomputes the Rayleigh translation period from 25 storeys of elastic displacements, weights and trial lateral forces using g = 9.81 m/s². The design period is the smaller of this value and 1.25 times the empirical period. The dominant modal period is selected by highest participation along that axis. The peak stability coefficient and P–Δ amplification at the largest drift can occur at different levels.
- **ESM_shares.csv** subtracts signed opposite load cases at identical eccentricity and gravity, then divides the difference by two. Horizontal reactions at 18 column bases and 14 physical wall supports must balance the applied directional shear. The ULS static results are a reference for scaling and comparison.
- **MRSM.csv** recomputes 5% CQC from signed modal inertia forces and gravity-tangent support reactions. Only the force scale is derived from the ESM reference. Drift is read from the saved design profile. For a vector of signed first-storey base-cut shears v for one family, the diagnostic contribution is 100 vᵀρV/(VᵀρV), with V the signed total and ρ the modal correlation matrix. This allocation adds to 100%. It is neither a time-synchronous earthquake response nor a capacity measure. The noncolumn portion includes the wall, other shells and embedded constraints. A constraint contribution can be negative. Absolute CQC envelopes cannot be added to obtain a force split.
- **Stages.csv** lists the most recent status per stage. An earlier failed attempt can remain visible until a new run starts. Allow one analysis attempt with completed outputs per case. The audit stops on ambiguous duplicate result files.

## Independent frame requirement

The 25% requirement concerns the independent strength of the moment frame. It does not impose a fixed distribution of shear in the combined building. The independent model keeps 450 columns and 500 through-spans ending at columns, leaves the walls, braces and dampers out, and includes first-order and P–Δ cases. The original model provides paired gravity actions. Each direction uses 25% of the larger applicable ESM or scaled MRSM base shear. The audit checks the zero-eccentricity case as well. The force balance in Sources.csv establishes load application only. Compare the saved gravity and lateral components with the revised cages and beam strengths before accepting the layout. Joint strength hierarchy, plate transfer, wall confinement, anchorage and nonlinear performance require separate checks.

## Code basis and limits

[NBC 105:2025, Government of Nepal](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf) defines the dual system in §1.3 and identifies composite shear walls in Table 5-2, row 20. Sections 3.2.1–3.2.2 limit the use of ULS ESM for this 99.6 m long-period building. Sections 5.1–5.1.3 address periods and §5.2 covers seismic weight. Sections 7.3–7.5 cover directional mass coverage of at least 90%, the 33 Hz rule, modal combination and base shear scaling. Check mode shapes and missing mass separately when applicable. The modal calculations here use 5% spectral damping, distinct from the nonlinear history settings.

The adopted concrete-wall period coefficient and grouped-wall interpretation require confirmation for a plate-reinforced dual system. For the category covering other structural systems, the amplified limit would be 1.97049 s. The user-entered soil type C requires site evidence, including Vs30 for buildings over 40 m under §4.1.3.1. Verify the site, system classification and detailing with the structural engineer before using sections for construction.

## Reproducing the audit

The following commands assume Python 3.12 with project dependencies and the current directory set to the isolated Taper17 Engine. Use the first two after each published set of combination outputs. The first command runs the independent analysis and requires all 49 combination folders per layout. The second reads the evidence only. The third refreshes the CSVs for every available stage. Supply additional layout names after M0 for sequential processing.

```powershell
& $py -B ../../Dual17/quarter17.py .. M0
& $py -B ../../Dual17/quarter17.py .. M0 --verify
& $py -B ../../Dual17/dual17.py ..
```

The scripts restrict numerical libraries to one thread. They do not edit the Studio queue or any nonlinear history. Use one writer at a time for the independent frame archives. Missing, ambiguous or mismatched evidence must be resolved before promotion.
