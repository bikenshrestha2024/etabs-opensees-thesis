# Live linear OpenSeesPy mesh

Choose **Check shell reference mesh · M0–M6** in Run all checks. Open **Inspect M0** through **Inspect M6** for an offline wireframe drawn from the readback. Filter by family or storey, switch between 3D and orthographic views, or locate an OpenSees node or element tag. Use solver tags from the adjacent CSV files. An element search reports its ordered nodes and parent object where known. A node search lists connected elements, including wall connectors. Each storey includes its top and bottom planes so never sum counts from filtered views. Connector rays identify participating nodes and do not represent extra bars. A diaphragm master can have zero incident elements.

[Source](../../../../components/model/linear_domain.py) · [Run window](../ui/opensees_studio_run_all.py.md) · [Assembly](assembly.py.md)

Run `python -m components.model.linear_domain STUDY --open` in the thesis environment. STUDY contains M0 through M6. Use a dedicated worker because the builder clears the current OpenSees domain. The worker stages model files in a temporary folder, preserves the original exports and never starts a time history.

For each layout, the [complete model builder](../../../../components/model/assembly.py) creates three unloaded domains. One uses 1D + 1L gravity. Two use the separate seismic source for the ULS and SLS stiffness settings. The same builder supplies the linear solvers. This is an independent rebuild rather than an inspection of a running solver. Check the actual gravity, ESM, MRSM and initial P–Delta results separately.

The [OpenSeesPy output commands](https://openseespydoc.readthedocs.io/en/latest/src/outputcmds.html) return solver node and element tags, coordinates, ordered connectivity, fixities and constraint sets. The audit compares these with the converted geometry and the [wall-edge plan](elastic_wall_edges.py.md). It checks coordinates to 10⁻⁹ m, the 32 foundation tags and the [rigid diaphragm](https://openseespydoc.readthedocs.io/en/latest/src/rigidDiaphragm.html) retained and constrained sets. The source master column is checked individually with [getRetainedNodes(tag)](https://openseespydoc.readthedocs.io/en/latest/src/getRetainedNodes.html). This does not test every multipoint constraint coefficient. A graph search starts at supports and uses installed elements, including edge connectors and retained braces, without diaphragm ties.

Each [ShellMITC4](https://openseespydoc.readthedocs.io/en/latest/src/ShellMITC4.html) uses the solver node order. The split children carry the parent area ID. Connectors are separate elements. Braces replaced by FVDs are omitted from the linear domain without assigning viscous stiffness. Check the omitted host count against the bound review. The Studio project tree shows source geometry. Use Mesh.html in OpenSees_mesh for actual OpenSees tags. Domains.csv records model and configuration fingerprints. This test cannot establish mesh convergence, member strength, conditioning, native ETABS equivalence or design acceptance.

Test with `python -m pytest tests/test_linear_layout_matrix.py`.

## Standalone R90 models for Python and Tcl

In Direct OpenSeesPy choose an R90 layout and **Python / Tcl models**. It opens the verified files or offers to build them when absent. Use **Model & sizes → Write beam scripts + Studios** in Direct to regenerate all seven. From the repository root you can also run

```powershell
python -m components.model.linear_domain "path\to\Common550_CHS406x20_P36" --scripts --open
```

For walls with steel plates the site data and weight come from the saved combination run of the same model, settings and floor weights. The study must have the current sizes or be a pinned older one ([retained_fvd](../sections/retained_fvd.py.md)).

Keep the seven model folders together for generation. After generation each script stands alone. The timestamped folder under `OpenSees_Python` contains Mesh.html, solver node and element tables, Python and Tcl scripts and Domains.csv with file hashes. Keep these geometry-bearing outputs private. Open the scripts in an editor or run them in OpenSees. Executing a build **wipes the existing OpenSees domain**. No ETABS, project imports, ground motion or spreadsheet is needed to build a generated file.

```powershell
python M6.py
python M6.py --case uls --linear
OpenSees.exe M6.tcl
```

For a live domain use the model in your own process. The Python module uses the OpenSeesPy installation in that interpreter. Importing the file does not wipe the domain until you call build.

```python
import M6
import openseespy.opensees as ops
tags = M6.build("gravity")
print(tags["brace_pins"], tags["dampers"])
print(tags["coupling_beams"]["450"])
print(len(ops.getEleTags()))
```

```tcl
set modelCase sls
set linearOnly 1
source M6.tcl
puts [llength [getNodeTags]]
```

The direct builder preserves recorded PDelta transformations, six DOFs per node, 25 rigid diaphragms, 32 physical supports and distributed source mass. Each beam layout has 11,672 nodes, 3,300 frame beam segments, 450 columns, 10,400 shells and 1,400 embedded connectors. The [100 coupling beams](r90_line_beams.py.md) use 200 Timoshenko segments, 100 elastic centre joints and 600 transfer arms. The 200 old header shells are removed. The scripts retain the elastic section properties used by the solver, including the ribbed steel brace properties wherever present.

| Layout | Outrigger | Belt at 13 | Cap at 25 | Steel legs | FVD legs | Linear elements | With devices |
|---|---|---|---|---:|---:|---:|---:|
| M0 | None | No | No | 0 | 0 | 16450 | 16450 |
| M1 | Steel | No | No | 20 | 0 | 16470 | 16470 |
| M2 | Damped | No | No | 0 | 20 | 16450 | 16470 |
| M3 | Steel | Yes | No | 56 | 0 | 16506 | 16506 |
| M4 | Damped | Yes | No | 36 | 20 | 16486 | 16506 |
| M5 | Steel | Yes | Yes | 112 | 0 | 16562 | 16562 |
| M6 | Damped | Yes | Yes | 72 | 40 | 16522 | 16562 |

Default builds install the reviewed links at their actual pins before solving. See [R90 sizing](../../../../REPORTS/STUDIES/R90/ALL_LAYOUTS/FVD_SIZING/R90_20261225_1453/Selection.csv), [ViscousDamper](https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html) and [twoNodeLink](https://openseespydoc.readthedocs.io/en/latest/src/twoNodeLink.html). The device uses K in kN/m, Cd 5200 in kN/(m/s)^0.4 and alpha 0.4. Linear mode omits the devices and their replaced steel hosts. The retained host weight and mass stay as assigned.

Patterns 700001–700005 are Floor Finish, Live, Partition, Wall and Self Weight. Gravity uses full D + L. The uls and sls options select the corresponding stiffness and seismic preload with 30% ordinary occupied live load, including the occupied top floor. Seismic mass stays separate. The patterns use all six nodal force and moment components in kN and kN m. By default the scripts stop after building the domain. Use [--run all](portable_linear.py.md) for gravity, signed static cases, initial P-Delta sensitivity, modal analysis, ESM and scaled MRSM. Use the main workflow for design checks. These elastic models do not implement nonlinear RC hinges, time integration or a calibrated NLTHA.

The exporter compares the native Python command stream for each linear build with the isolated assembly and checks every installed nodal load against the source. The Tcl writer translates the same blocks using nested Plain load patterns. The generator does not run a Tcl interpreter. Recheck compatibility if moving to a different OpenSees build, especially support for ASDEmbeddedNodeElement.

The check of the OpenSees mesh also lists the [wall plates](../nonlinear_time_history/wall_steel_plates.py.md). Each one must stand on the nodes of its wall panel. The written scripts contain them like every other element.

The scripts and their Studio pair can be written for the retained study and for every study with the current common sections. They need the saved linear review of all seven layouts.

`floor_weights` gives the seismic weight of each floor from the saved story table: dead load in full, 0.3 of the ordinary live load and 0.6 of storage, NBC 105:2025 §5.2 Table 5-1, printed p. 30.

Floors are `ShellDKGQ` and walls `ShellMITC4`. The check accepts these two elements only ([reason](../shared/shell_actions.py.md#floor-element)).
