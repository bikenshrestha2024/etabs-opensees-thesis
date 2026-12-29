# Composite pier shear in the P36 window study

[Source](../../../../components/nonlinear_time_history/composite_shear.py) · [Recorder](wall_coupling_checks.py.md) · [Tests](../../tests/test_wall_steel_plates.py.md)

This is a read-only postprocessor for completed P36 ULS quick checks. Run from the repository with paths to the cases, the frozen window register and a separate output directory.

```powershell
python -B -m components.nonlinear_time_history.composite_shear <cases> <windows.csv> <output>
```

Use a register with one row per layout, earthquake, direction and part. Include the run directory name, model SHA-256 and Inputs.json SHA-256. The audit checks case identity, completion, tolerances, design and plate assignment. It requires a local complete member history with 225 piers, 375 cuts and one, three or six plate channels. It neither restores an archive nor writes to a case folder. The archive itself needs separate verification.

## Force recovery

The analysed wall contains a 36 mm steel shell on the nodes of a 564 mm RC wall within 600 mm total thickness. P36 refers only to thickness. The specified model yield stress of the plate is 345 MPa. Fe550 is the reinforcing bar grade. The two components share nodal motion. Interface slip and anchorage capacity require separate evidence.

At one lower-node cut and one accepted state, signed in-plane shear satisfies **Vtotal = Vplate + VRC + Vlink**. RC includes the modelled reinforcing steel. A jamb tie or rigid link crossing the cut can contribute. The saved plate channel has the same sign convention as the total. Subtracting independent absolute peaks loses both sign and time correlation.

* **Cuts.csv** gives one row per cut at its largest sampled absolute total. The plate fraction is signed and is blank for zero total. An independently reported maximum absolute residual can occur at another instant. All times are seconds of the original record. The 0.02 s member samples are coarser than the accepted steps. Only matching time and force at float32 resolution set `at_all_step_peak`.
* **Windows.csv** selects the largest all-step whole-pier project ratio in each run. The displayed component forces belong to the sampled total maximum at that cut. The all-step maximum and its time are separate. The ratio uses the project multiplier of 1.3 on the full shear divided by 0.9 × 0.6 × Fy × plate area, with kN and mm converted consistently. The multiplier never scales the recorded load fractions.
* The signed residual is **RC plus link** unless the link envelope proves a constant force, normally zero. Independent link extrema cannot recover a simultaneous link value. Unresolved rows have no RC stress or bar result. Fewer than three plate channels also preclude plate N–M–V interaction. Six channels alone cannot prove a complete interaction check.
* At resolved cuts the peak sampled absolute RC force divided by 0.8 × wall length × net concrete thickness gives an **unamplified RC stress comparison**. This borrows the rectangular effective depth for a diagnostic. It does not establish a factored design demand or a calibrated composite resistance. At or above the RC ceiling the bar area stays blank. No component capacities are added.

The newer [pier recorder](wall_coupling_checks.py.md) sums wall, plate and link contributions separately at every accepted step. It saves the signed split at peak absolute total alongside independent RC extrema. For these newer runs, Wall_Pier_Checks.csv applies the net RC diagnostic to the highest absolute RC force across all accepted steps and cuts of a pier. That maximum can have a different time and elevation. Old runs cannot acquire these fields retroactively.

## Interpretation and evidence

[NBC 105:2025 Annex A §5.2, printed p. 77](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=100) governs the RC comparison under factored shear. Its bar equation applies below the RC stress ceiling. Above that ceiling the RC design needs revision. Equality stays under review. A quick window cannot establish full-record acceptance under §9.3.

[ANSI/AISC 341-22 H6.1](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=178) requires qualifying steel or composite boundaries for the concrete-encased plate system. [H6.5b–c](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=180) conditions the yielding expression on restraint and plate buckling. Without that proof, H6.5b refers to F5.5 and Specification G2. Boundary classification, connections, anchorage and transfer remain open for this RC-core study. The project screen alone cannot establish H6 compliance.

[H6.6](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=181) addresses connections, including the continuous plate-edge load path to steel framing or the steel boundary component. Sharing nodes cannot qualify those details.

[Wang et al. (2024)](https://doi.org/10.3390/buildings14071972) studied contributions of both encasements and plates. [Jiang et al. (2019)](https://doi.org/10.3390/app9142820) tested cyclic loading of embedded-plate walls. Both motivate measuring force sharing. Their specimens do not establish an expected percentage or capacity for this building.
