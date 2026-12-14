# NBC 105:2025 linear support reaction combinations

[Source](../../../../components/nbc105/linear_foundation_combinations.py)

Run the source-verified ULS model with OpenSeesPy.

```text
python -m components.nbc105.linear_foundation_combinations "<converted export>" "<fresh output folder>" --modes 48 --publish
```

The solver uses the same first-order elastic stiffness and seismic mass for
the independently factored gravity loads, signed ESM and modal response.
The source model, configuration, EDB and story weights are recorded by hash.
The 32 supported nodes are checked against the physical foundation contract.
The remaining 44 base wall mesh points remain in the wall geometry with no
individual ground restraint. This solve checks six-component equilibrium
at the physical supports and one independently solved ESM combination.

MRSM combines directional modal reactions using 5% damped CQC. The report
records the recovered modes, translational mass fractions and residual
rigid correction. The rigid residual approximates the omitted modal subspace
at the design spectrum ordinate corresponding to 33 Hz. Global reactions
and moments about the model origin are summed in each mode before CQC.
Each directional force basis is scaled by §7.5 before combining it with
the gravity terms. MRSM output columns are component extrema and do not
represent a concurrent reaction vector.

Each numerical case receives a CSV table, the coefficients used and a
source receipt. With `--publish`, the GUI's saved run list and the linked
Studio Analysis and Results controls read the same case snapshots. The
local working folder also has one aggregate table per method. Conditional
loads and any unresolved vertical response remain in the schedule. Use a
matching converted service-load model for SLS. Review §3.2.1 before using
an ESM result for design. Source wall restraint equivalence, stiffness,
site classification and separate P-Delta checks remain design review items.

[NBC 105:2025 §§3.2, 3.6, 4.3 and 7](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf)
