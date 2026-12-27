# Bidirectional Northridge startup

The [readbacks](Startup.csv) cover the first 0.120 seconds of 39.96 seconds with both horizontal components active together. M0 contains no outrigger. M2 replaces 20 host elements with viscous dampers before gravity. Neither model contains CHS braces. These diagnostics do not exercise the steel brace hierarchy, strong shaking, strength degradation, or damper capacity.

## Frame assumption

Both models use [the same research reinforcement](../Frame/Nominal/DirectPull/README.md). The nominal inverted-V imbalance remains in the common design from the braced layouts. The extra 2.75 multiplier on seismic axial forces and moments in adjacent RC members is reported separately under [NBC 105:2025 Annex B §§1, 6.1–6.2, Eqs. 6.2.1 and 6.2.2](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=117). It is a design combination, not an accelerogram scale factor. Applicability to the hybrid structural system requires review.

## What was checked

Each pilot started after the gravity preload and a modal check with 80 modes. Both axes reached 90% cumulative participation. Each took 48 increments at 0.0025 s, NormDispIncr tolerance 1e−7, without retries or tolerance relaxation. Both energy balances passed. The maximum relative errors were 0.01914% for M0 and 0.01915% for M2. Summing 32 signed support changes reproduced the recorded base shear to within 0.000002 kN. That comparison verifies output processing only.

The readback binds 3,750 ordinary RC frame elements to the designed mixed sections, checks 100 coupling hinges and verifies scheduled end lengths on 225 piers across 1,150 boundary panels. Each analysis has 49 accepted states including time zero. Member replay samples 93,325 channels every 0.020 s. The DKGQ section does not provide transverse shear. Use signed shell nodal actions on the same time step for section cuts. The nonlinear E-SFI-MVLEM wall and the elastic mesh have different kinematics. Neither proves local composite plate transfer.

M2 uses the proposed coefficient 5,200 in kN, m, s units, exponent 0.4 and spring stiffness 362,478 kN/m. The recorded device work was checked against independent integration and separation of spring and piston work. Short startup values cannot size or qualify the device. Keep physical calibration open.

## Reproduction

Use the original local Depth650_4000 working directory, matched input pairs and current repository root in the project's Conda environment. The compact archive excludes the private time series, models, input registry caches and raw recorder trees. The retained signed summaries are linked by filename in Startup.csv.

```powershell
$study = '../outputs/Depth650_4000'
python -B "$study/Build/research.py"
python -B "$study/Build/test_research.py"
python -B "$study/Smoke/nonlinear.py" M0 --run
python -B "$study/Smoke/nonlinear.py" M2 --run
python -B "$study/Smoke/summarize.py"
```

The diagnostic adapter uses a process-local section interface for the mixed bar cages and per-opening diagonal angles. The GUI displays the signed results. Its general nonlinear run button is not a substitute for this diagnostic adapter. Opening saved results starts no new analysis.
