# Modal equilibrium with preloaded frames

The [84 cases](Summary.csv) cover the saved 235303 model hashes for ULS and SLS, X and Y, and the zero and two signed eccentricities. [Modal.csv](Modal.csv) retains all 3,360 signed modal balances in kN, including native support sums. Each layout has its own 40-mode solution. No force was distributed to the supports to close a residual.

## What changed

The eigenproblem includes the geometric stiffness of the gravity-preloaded members. [OpenSees responseSpectrumAnalysis](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/responseSpectrumAnalysis.html) applies modal displacements. The [PDeltaCrdTransf3d implementation](https://github.com/OpenSees/OpenSees/blob/master/SRC/coordTransformation/PDeltaCrdTransf3d.cpp#L808-L848) uses the current basic axial force in its global end-force transformation. Reading the native forces after replacing displacements therefore evaluates the geometric term with a different axial field. This is separate from subtracting a gravity reaction from a modal state.

Before zeroing the spectrum, freeze the signed gravity axial force Ng for each active offset-free elastic P-Delta frame. Reuse it when the unchanged basis is shared between directions. At mode m take the axial force Nm from that mode, with the zero-spectrum baseline restored. With chord unit vector a, length L and original unscaled displacements u, add the following vector at I and its negative at J.

    ΔFi = (Ng − Nm) [I − a aᵀ] (ui − uj) / L

Apply the same signed increment to incident support translations and to global end forces before scaling or combining. Local material section actions remain separate. Omit a host only when the assembled damper explicitly replaces it. Reject loads on the transformed frames, offsets and missing preload for this path. Nonlinear time histories must retain their own evolving state. See [tangent derivation](../../NET20_TANGENT.md).

## Numerical check

- M1, ULS X without eccentricity, mode 2. The signed support sum changes from −20,499.733243 to −20,418.272615 kN against +20,418.272665 kN of inertia. The shift is +81.460629 kN.
- The **0.409171%** historical maximum is a single relevant mode in M2 ULS X with negative eccentricity. The worst corrected relevant mode is **0.000053239%** in M5 SLS Y with negative eccentricity. The relevant threshold is the larger of 1 kN and 0.0001 times the largest absolute modal shear of that case. Every mode is retained in the audit.
- Independently combine each mode’s signed total reactions using equal-damping CQC at 5%. Combining individual support magnitudes and adding them would destroy cancellation. The peak CQC discrepancy using the fresh native sums is **0.398006%**. Recovery reduces it to **0.000001415%** in M5 ULS Y with negative eccentricity. The same scale factor applies on both sides. The 0.001% reproduction threshold is a project regression check.
- These numbers describe the original common geometry. Never apply them to resized candidates. The archived results remain traceable and unmodified.

## Reproduce

Use the project Conda interpreter with assertions enabled in the repository root. Provide the saved study directory Common550_CHS406x20_P36 and an empty independent output root. Run [run.py](run.py) once for every layout and limit state. The script creates its own Checked directory and rejects existing targets. The verifier also supports the original two batches in Spectrum and Checked. It rejects ambiguous duplicate outputs. Keep all raw reports outside Git.

```text
python -B docs/validation/20261227_HIERARCHY/SpectrumReview/run.py <out> <study> M1 ULS
python -B docs/validation/20261227_HIERARCHY/SpectrumReview/check.py <out> <study>
```

The second command requires all fourteen solves and the archived pre-correction results. It regenerates both comparison files beside [check.py](check.py). In the original run, damper-host omissions stopped three layouts during preflight. Those runs have no result file. Only their successfully reassembled replacements enter the tables.
