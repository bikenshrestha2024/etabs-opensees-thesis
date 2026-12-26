# NET20 native OpenSees build audit

[Run the exporter](../source/components/nbc105/net20_tcl.py.md) · [Signed modal force recovery](NET20_TANGENT.md) · [Native solver tests](../source/tests/test_portable_tangent_tcl.py.md)

All seven standalone scripts were built in native OpenSees 3.8.0, revision 04ed155c, using the Conda installation. Each layout was built under full gravity, ULS preload and SLS preload with devices omitted, then again with the assigned FVD links in the gravity model. All 28 builds matched their node and element counts, the five applied vertical load sums taken together and the horizontal seismic weight. Every model had 11,672 nodes and 32 physical supports. This audit did not solve all building responses in Tcl.

| Layout | Linear elements | CHS legs | FVD links added in device build |
|---|---:|---:|---:|
| M0 | 19,850 | 0 | 0 |
| M1 | 19,870 | 20 | 0 |
| M2 | 19,850 | 0 | 20 |
| M3 | 19,906 | 56 | 0 |
| M4 | 19,886 | 36 | 20 |
| M5 | 19,962 | 112 | 0 |
| M6 | 19,922 | 72 | 40 |

## Input identity

The exporter captures the verified `net20_frames.domain` construction calls, including circular tube areas and inertias, loads and nodal mass changes. It adds no extra weight or stiffness. Every active CHS is checked against the 406.4 × 20 mm trial and its assigned end nodes. The 3,400 plated RC wall panels in each profile have the same ordered connectivity as their central 28 mm plate and the adjusted M45 concrete shell properties. Steel and RC therefore contribute their respective stiffnesses at the same positions.

Horizontal mass is summed from the model's assigned components. A height filter alone would lose some mass on non-foundation mesh nodes at elevation zero. Vertical mass includes the constrained-base contribution and is checked against the preload. Full D + L is kept separately. The native check calls `getNodeLoadData` for patterns 700001–700005 and reads `nodeMass` directly. The gravity pattern load factors used in signed static combinations remain under the standard runtime.

The resulting `Tcl20/Audit.csv` contains the trial identifier, standalone Python SHA-256, Tcl SHA-256, device counts and force ledgers. The seven Python digests were checked against `Frame20/M*/M*.py` on disk. Every Tcl digest was checked again after export. A changed input requires a fresh verified export.

## Solver test scope

The one-column native benchmark gave −1.00536193 kN from the direct force transformation under unit modal inertia. Using the preloaded axial force in the transverse contribution recovered −1.00000000 kN at the I end and +1.00000000 kN at the J end. A separate 25-storey test retained 40 of 67 ARPACK modes. All six ULS case combinations matched the analytical support equilibrium check and the scaled end-force files to relative tolerance 10⁻⁶. The generated building model scripts can be run using `OpenSees.exe M1.tcl --run all` or sourced with `modelCase` and `linearOnly` to build without solving.
