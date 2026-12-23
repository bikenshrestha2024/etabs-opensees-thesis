# Compare the corrected library with the corrected source

[Script](compare_source_build.py) · [Rule 12 change](concretecm_rule12.diff) · [Curve-choice change](concretecm_curve_choice.diff) · [Module](../../../docs/source/components/nonlinear_time_history/concretecm_correction.py.md)

The script applies both changes to the pinned `ConcreteCM.cpp`, compiles only the material rules in a temporary folder, and drives them and the library through the same random strain histories. Nothing is installed. The OpenSees source is not part of this repository.

```powershell
python -B -m tools.kobe_recovery.concretecm_candidate.compare_source_build "<folder>/ConcreteCM.cpp" "<folder with clang.exe and lld.exe>"
```

`ConcreteCM.h` must lie beside the source file. `--paths` sets the number of histories (600 steps each). `--original` compares the uncorrected pair, which is expected to fail. Clang 19.1.7 from MATLAB R2026a was used.

Exit code 0 means that every history agrees within 10⁻⁸ of the strength and modulus, and that nothing depends on left-over memory. The compiled material starts three times from different left-over values to test this.
