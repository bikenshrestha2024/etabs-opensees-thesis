# Damping sensitivity on common time stations

[Screen definition](layout_screen.py.md) · [Comparison](layout_report.py.md)

From One_Metre run `python -B -m tools.kobe_recovery.layout_damping`. The report calls the same audit when both full-model checkpoints and native damping records exist. DOP853 independently integrates 3.45 s of the 96-mode M6 problem with a maximum step of 1.25 ms. It first checks the reference 2.5% modal damping response on 346 common times. The maximum difference over eight channels and two assignments was 0.000096% of the corresponding screen peak. The second integration changes only damping, using α_M + β_K ω² on each modal velocity. Coefficients are read from each native assembly record. See the [OpenSees Rayleigh damping definition](https://openseespydoc.readthedocs.io/en/latest/src/reyleigh.html).

The native damping reference period is 2.143 s. The elastic modal first period is 2.464 s. The global projection cannot reproduce region-specific exclusions. With the projected coefficients the screen still exceeds the pilot X base peaks by 93.1% for XY and 68.6% for YX. Damping alone does not close the observed gap. Compare stiffness, selected frequencies, missing modes, inertia recovery, nonlinear opening response and support equilibrium before using shear for design. No empirical correction factor was applied.
