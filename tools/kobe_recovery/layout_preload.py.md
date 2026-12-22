# Elastic layout seismic preload

[Worker](layout_preload.py) · [Wall-edge replay](../../docs/source/components/model/elastic_wall_edges.py.md) · [Studio](../../docs/programs/OPENSEES_STUDIO.md)

Run `python -m tools.kobe_recovery.layout_preload <layout-folder> <model-sha256>`
with the same Python environment as Module 37. One process checks one
25-storey case. The readiness tab provides the same operation.

The graph check starts from one physical support, excludes brace and
diaphragm shortcuts and checks the spandrel, wall and structural node
sets in sequence. It checks that the unique embedded stations exactly
cover the geometric T-junctions remaining after the return splits.
The graph does not prove force or rotational compatibility.

The elastic SLS study uses PDelta, the registered wall factor 0.70,
distributed seismic mass, the exported braces and 32 physical supports.
[Gravity](../../components/gravity/solver_stack.py) uses 20 Newton steps,
UmfPack and the model's seismic source pattern under
[NBC 105:2025 §5.2 Table 5-1](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf).
The independent full 1D + 1L comparison and the signed initial cases
require separate runs. Proposed damper replacements are excluded.

Each run owns a new directory under `02_GRAVITY/SLS_Edge_Check`. Check.json
records status, model and configuration hashes, geometric coverage,
support tags, applied load and equilibrium in kN and percent. The local
recorders include support actions, displacements and load settlement.
A successful global vertical balance cannot establish individual
ETABS reactions, local dynamic equilibrium or nonlinear model acceptance.
