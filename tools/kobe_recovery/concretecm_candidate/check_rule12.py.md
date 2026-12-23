# ConcreteCM Rule 12 endpoint check

[The proposed diff](concretecm_rule12.diff) copies the Rule 88 stress and tangent into the two Rule 12 endpoint fields, at [entry](https://github.com/OpenSees/OpenSees/blob/04ed155cffe8fa22735cbef1347c7566e05594c3/SRC/material/uniaxial/ConcreteCM.cpp#L811-L836) and [continuation](https://github.com/OpenSees/OpenSees/blob/04ed155cffe8fa22735cbef1347c7566e05594c3/SRC/material/uniaxial/ConcreteCM.cpp#L3320-L3345). Both branches compute the endpoint but then read separate temporary fields that can be unset or stale. [An adjacent branch](https://github.com/OpenSees/OpenSees/blob/04ed155cffe8fa22735cbef1347c7566e05594c3/SRC/material/uniaxial/ConcreteCM.cpp#L611-L627) already makes this copy. The two insertions preserve the interpolation formula and material parameters. Initializing the fields to zero alone would leave the wrong target.

## Reproduce in isolation

Use Python 3.12. The [checker](check_rule12.py) pins the full ConcreteCM.cpp contents by SHA-256 after normalizing CRLF to LF. A version string alone cannot identify the source. The zero-context diff contains only the new lines. **Always verify the original file first.** In a disposable OpenSees source tree, set `$tool` to this directory's absolute path and run the following in PowerShell. Keep the installed runtime and original project unchanged.

```powershell
$source = "SRC/material/uniaxial/ConcreteCM.cpp"
$patch = Join-Path $tool "concretecm_rule12.diff"
$check = Join-Path $tool "check_rule12.py"
python -B $check --original $source
if ($LASTEXITCODE) { throw "Different upstream source" }
git apply --check --unidiff-zero $patch
if ($LASTEXITCODE) { throw "Patch check failed" }
git apply --unidiff-zero $patch
if ($LASTEXITCODE) { throw "Patch failed" }
python -B $check --candidate $source
if ($LASTEXITCODE) { throw "Unexpected source after patch" }
```

Build the Python module separately from the verified tree using the same toolchain and dependencies as the baseline. Run `python -B $check` in each isolated environment, repeating in fresh processes. Use `python -B $check --module opensees` for a directly importable extension. The checker imports OpenSees only for the native test and wipes that process's domain on entry and exit. Preserve stdout JSON, exit status, source revision, compiler options and binary identity for each run. A dynamically linked core needs its own hash. The Python extension hash alone cannot establish which core was loaded.

## Regression and receipts

The card in the checker is synthetic, with compression negative, stress and tangent in kPa and dimensionless strain. The [earlier synthetic loop](../m6_concretecm_trial.py.md) supplies **100, 80, 90, 85, 88** microstrain. One additional **89** tests continuation. Each `setStrain` commits once. There are no building inputs. The standalone C++ rule sequence was 2, 4, 88, 11, 12, 12. On this particular path the two Rule 12 targets lie on the line from the 85 µε stress back to the 90 µε stress.

| Implementation | Stress at 88 µε | Stress at 89 µε | Tangent at both steps |
| --- | ---: | ---: | ---: |
| Installed 3.8.0, three fresh processes | 783.581806 | 391.790903 | −391,790,903.023 |
| Standalone C++ candidate | 2,037.128128 | 2,063.185998 | 26,057,870.797 |

The tested Windows extension SHA-256 was `6489088a018c13ee72b2c4f15d80c36b9b1fa35dec872b371da6ecf11c652900`. Each launch matched the first four steps and exited 1 at comparison. Other baseline launches can differ. Exit 0 requires all six stress and tangent pairs to match the candidate within relative 10⁻⁸ or absolute 10⁻⁷ kPa. Nonfinite values fail.

Both source checks passed on a disposable copy and rejected the opposite version. A Clang 19.1.7 standalone harness used the actual method bodies with an inert base class. Setting prior temporary stress and tangent to (0, 0), (50, 10⁶) or (10⁵², 0) changed the original response. The exact diff produced identical candidate histories for all three pairs. Four longer private strut histories also agreed with independent calculations at 343 states in the standalone harness.

**Update, 24 December 2026.** [A second error](concretecm_curve_choice.diff) in the same file causes the very large stresses. Both corrections are now applied in memory by [the correction module](../../../docs/source/components/nonlinear_time_history/concretecm_correction.py.md), and [a build of the corrected source](compare_source_build.py.md) gives the same response. The [evidence page](../../../docs/validation/20261224_WALL_CONCRETE/README.md) has the results.

**Pending** — a separately rebuilt OpenSeesPy library, an answer from the OpenSees developers, and experimental validation. This test cannot establish design acceptance.
