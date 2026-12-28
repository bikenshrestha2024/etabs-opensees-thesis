# CHS 323.9 × 35 and movable transfer beam schedule

Open [index.html](index.html) locally. The [technical note](../../../../../../docs/validation/P28_MOVE.md) explains assumptions and remaining checks. All seven direct OpenSeesPy layouts ran with fixed brace and damper locations and the same ten deeper beams. The active models and Claude’s jobs remain unchanged.

- [Reactions and drift](Layouts.csv) · [Initial P–Δ](Initial.csv) · [Scaling and mass](Spectrum.csv)
- [Beam and CHS force screens](Members/Summary.csv) · [Section options at fixed demand](Members/CHS_options.csv) · [Additional hook loads](Beams/Hook_loads.csv)
- [Storey selection](Beams/Positions.csv) · [Model axes](Beams/Pins.csv)
- [Concurrent wall and plate cuts](Plate.csv) · [Key screens](Collectors/Summary.csv) · [Loss of edge restraint](Collectors/Free_ends.csv)
- [Saved histories](R84/Runs.csv) · [Sampled results](R84/Sampled.csv)

The shared desktop panel adds private IFC downloads. Published CSVs contain selected evidence. No solver input, raw time series, native model or design approval is included.

## Common R84 design

Use [fixed steel](R84/Common_checks.csv) and [separate sensitivities](R84/Separate_flags.csv) to distinguish shared bars from per-method designs. Check [corrected beam strengths](R84/Hoop_limits.csv), [force extrema](R84/Channels.csv) and [axial brace ratios](R84/Brace_basis.csv). Compare [material cards](R84/Materials.csv) and [example bars](R84/Bars.csv) to the design hash of [linear histories](R84/Elastic.csv). The [damper study](R84/FVD.csv) is a reduced estimate. No completed R84 nonlinear suite is claimed.
