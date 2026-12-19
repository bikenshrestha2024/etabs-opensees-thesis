# Lu wall specimen inputs

The [source manifest](SOURCE_MANIFEST.json) records three inputs for the Lu
et al. (2015) specimen diagnostic. The model source credits Anurag Upadhyay for
the Python conversion. The unconfined-core template lists the project-specific
inputs required for a separate building model. [Lu et al. paper](https://doi.org/10.1016/j.finel.2015.01.006) · [OpenSeesPy example](https://openseespydoc.readthedocs.io/en/latest/src/RCshearwall.html)

| File | Use |
| --- | --- |
| [RCshearwall.py](RCshearwall.py) | Model definition for short and full Lu diagnostics |
| [RCshearwall_Load_input.txt](RCshearwall_Load_input.txt) | Ordered displacement targets in metres for the full cyclic diagnostic |
| [RCshearwall_TestOutput.txt](RCshearwall_TestOutput.txt) | Displacement in mm and shear in kN for the visual overlay |
| [Unconfined_Core_Input_Template.json](Unconfined_Core_Input_Template.json) | Blank project input template for the unconfined core |

The checkout files match the three files at the pinned upstream revision plus
one final newline each. The manifest keeps the observed upstream digest in
`upstream_sha256` and the LF checkout digest in `checkout_lf_sha256`. The
legacy `sha256` entries were carried forward from the original import. Their
source byte form is unverified and the workbench uses `checkout_lf_sha256`
for its checks. [Pinned upstream revision](https://github.com/zhuminjie/OpenSeesPyDoc/tree/ce0d8f1ded3c722119c44d5b3a2073c9dce47828/pyExamples)

The workbench accepts CRLF checkout line endings and hashes the exact consumed
bytes in its report. Keep the manifest with these inputs when transferring the
runtime. The workbench checks the local manifest without network access.
Required input errors stop the Lu route before model construction. An
unavailable optional overlay has its own status in `wall_validation.json`.
Native numerical convergence and experimental acceptance are separate gates.
[Run and output guide](../docs/programs/07_WALL_VALIDATION.md)
