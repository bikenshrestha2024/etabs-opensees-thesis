# Mesh check in the current GUI

[Geometry audit](layout_mesh.py.md) · [Opening 473 procedure](m6_opening_refinement.py.md) · [Nonlinear joint limits](m6_refined_joint.py.md) · [Comparison](layout_report.py.md)

Choose **Mesh check** from the current desktop toolbar, the registered results in either Studio project or Comparison.html. The offline page supports M0–M6, a floor plan, a Y = 6 m core elevation and a lower-storey detail. Switch shading between shortest edge and aspect ratio. A hover shows each panel's edge range. The visualization draws M6 coordinates after checking common shell geometry. Device counts vary with layout. The seven current model hashes, support checks, XY/YX joint counts and convergence rows are in Mesh.json.

Choose **Core plan** for a closer view of the 160-panel slab patch. Dark lines trace wall edges at the first floor. Orange outlines mark the four 1 m squares, two at each T-junction. White circles identify the shared corner nodes. The purple dot shows the selected layout's first-floor mass centre calculated from nodal masses. Hover over a cell to see the actual coordinate ranges and edge lengths. See [the interface checks](layout_mesh.py.md#first-floor-mass-centre-and-1-m-panels) for the source of the retained squares.

The 1 m field with local 0.5 m refinement keeps the comparison meshes identical. The separate ShellDKGQ patch at uniform 0.5 m uses 192 panels and differs by at most 0.924% in displacement and 0.783% in first frequency from 3,072 panels at 0.125 m. The 160-panel local patch differs by up to 2.104% and 1.274%. The 1% benchmark is a study choice.

The **Slab element** selector compares ShellDKGQ and ShellMITC4 in separate slab tests. For each family the highlighted row is the coarsest uniform trial that meets the 1% target for both measures under both line restraints. The ShellMITC4 patch needs 0.25 m for this criterion. Neither choice changes the assembled model. A slab patch cannot establish global mesh convergence or a reduction in tower solution time.

In the elastic 1 mm opening-473 cut, keep the slab patch and conforming arms. Four divisions per parent edge gave 1,679.01 kN hinge shear versus 1,661.20 kN for eight, a 1.072% change. The respective single-run times were 0.348 and 1.606 seconds. No nonlinear tower run establishes a mesh-independent optimum. The [mesh-sensitive concrete study by Liu et al.](https://doi.org/10.1016/j.engstruct.2020.110880) discusses a separate formulation. Its findings motivate checking material softening across mesh sizes. The article supplies no project dimensions.

Run `python -B -m tools.kobe_recovery.layout_mesh_view` from the private workspace to refresh the mesh on its own. The full report refreshes it automatically when the current receipts and local patch studies exist.
