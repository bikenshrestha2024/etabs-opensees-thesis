# Common480 with loaded exterior beam extensions

Build a **new** study folder from the verified Common480_SHS350x20 family and the [published schedule](../../../../REPORTS/STUDIES/Size480_Clearance/README.md). Run from the project root in the OpenSeesPy environment.

```powershell
python -m components.model.anchored480 $reference $study
python -m components.model.run_all_checks $study --linear-layouts --stages GRAVITY IS_INITIAL COMBINATIONS RAYLEIGH DRIFT MODAL MRSM DESIGN CHECK --states ULS SLS --workers 1 --update-case-code
python -m components.model.linear_domain $study
python -m components.model.linear_layout_matrix $study --core --reports
python -m components.nbc105.anchored_review $study --open
python -m components.ui.opensees_studio_run_all $study --open
```

Supply the two paths as PowerShell variables. The reference needs all seven original case folders, original assignment and export files, the registered design files and the matching proposed FVD host records. The Git distribution contains the design register and the analysis code. It excludes the private model exports. Each target layout must be new. Select that parent in Saved layouts after building it. Never merge its results with those of the original study.

## Load representation

The exterior end schedule is a research interpretation of NBC 105:2025 Annex A §4.4.2, pp. 72–73, Figs. 4-11 and 4-12. It includes 550 ends per layout, with the maximum projection across layouts at each end. The extension begins at the exterior column face. For gross length L in metres the gravity resultant is W = 25 × 0.48 × 1.00 × L kN. A horizontal vector from column centre to centroid has length (column width + L)/2. Its cross product with the downward force supplies Mx and My in kN·m. The existing Self Weight pattern takes this six-component vector once. The normal mass builder includes W/g at the joint. We check the increments in both total load and mass and reject changed nodes, frames, panels, diaphragms or restraints.

The 25 kN/m³ reinforced-concrete density is a gross assumption. It includes steel. No overlap deduction, explicit extension elements, local stiffness, distributed mass eccentricity or extension rotational inertia are included. The model keeps the existing section stiffness and actual physical support set. Bar proposals enter resistance and detailing checks only. Individual anchor offsets, hoop arrangements and foundation development need independent verification before detailing. No nonlinear run or change to a prior study is implied.
