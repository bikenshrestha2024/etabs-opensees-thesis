# CHS 457.2 × 19.05 mm comparison with R84

[Source](../../../../components/ui/chs457_export.py) · [Tests](../../../../tests/test_chs457_export.py) · [Studio groups](studio_member_groups.py.md) · [Revit geometry](r90_revit.py.md)

Use the current Conda environment in the repository. The following command creates a separate study in an unused directory. It reads the seven R84 cases, their damper reviews, the registered motion files and the historical reduced sizing archive. It does not execute an analysis.

```powershell
python -m components.ui.chs457_export ../outputs/Common480_SHS350x16_R84x15_P28 ../outputs/CHS457
```

## What changes

The program copies only the model input audits into each new layout. It calls [prepare_complete_export](../model/assembly.py.md) to regenerate the weight ledger, nodal masses and model. [round_chevrons](../model/outrigger_layout.py.md) replaces only active steel legs. The reference is SHS 350 × 350 × 16 mm with four 84 × 15 mm ribs. The trial has a uniform circular annulus between the same two pins. No ribs or end tapers are added. All ordinary beams remain 480 × 1000 mm. The separate 1200 mm depth study is excluded.

For nominal diameter D and thickness t in metres, the area is πt(D − t), the bending inertia about either transverse centroidal axis is π[D⁴ − (D − 2t)⁴]/64 and the torsion constant is twice that inertia. These are gross nominal geometric properties. The program preserves the source modulus and unit weight. Each changed leg contributes half its change in gross weight to each pin. It compares every component of the factored and unfactored nodal vectors against the rebuilt model and checks the mass change with g = 9.81 m/s². Gravity vector and mass checks allow 10⁻⁸ kN per component and the assembled preload allows 10⁻⁷ kN. The preload is the saved source seismic weight ledger. Full D + L gravity, base-excluded modal mass and response quantities are distinct.

| Layout | Steel legs | FVD legs | Change in assembled preload from R84 (kN) |
|---|---:|---:|---:|
| M0 | 0 | 0 | 0 |
| M1 | 20 | 0 | −1.4451 |
| M2 | 0 | 20 | 0 |
| M3 | 56 | 0 | −4.0463 |
| M4 | 36 | 20 | −2.6012 |
| M5 | 112 | 0 | −8.0925 |
| M6 | 72 | 40 | −5.2024 |

M2, M4 and M6 reuse R84 device work points and candidate parameters Cd 5200 kN(s/m)^0.4, α 0.4 and K 362478.461 kN/m. The original reduced grid is re-read and the pins remapped independently. The [host rules](../model/damper_hosts.py.md) retain equivalent host weight once and remove the corresponding steel stiffness in the direct linear analysis. The CHS trial does not inherit R84 response, brace qualification, design capacity, FVD approval or NLTHA results.

## Open the linked files

1. Open `CHS457/REPORTS/ALL_LAYOUTS/Revit/index.html`. Each row links both Studio projects, an IFC and physical member, support and geometric contact registers. The existing Revit button uses the model and configuration hashes in `Revit.json`. The R84 index stays in the R84 study.
2. For linked Studio controls on Windows use the matching `.cmd` beside the `.ospj` or `.osmodel` under `Mn/09_SOFTWARE_DIAGNOSTICS/OpenSees_Studio`. Each viewer uses the corresponding `CHS457_Trial.json` receipt. The publisher compares all displayed tag groups and element endpoints across the two formats. The 100 coupling beams appear as 200 beam halves with separate rigid links. Each layout has 32 physical supports, 300 smaller and 150 larger columns. A group absent from a layout has zero members. FVD bay subgroups are additional selectors.
3. In Revit use **Insert → Link IFC** and select one `Common_Mn.ifc` from this trial folder. A CHS leg is one hollow circle extrusion of radius 228.6 mm and thickness 19.05 mm. A device is shown by its axis only. The centre plate occupies 28 mm of the 600 mm wall. The two concrete leaves each occupy 286 mm. No plate crosses a coupling beam. The register contains physical objects, while Studio also shows analytical subdivisions.

The seven coordination models produced 150 intersecting plate envelopes per layout at corners and junctions and zero intrusions into the reserved opening envelopes. Plate intersections flag possible weld and load-transfer details. This check uses aligned bounding boxes. It omits connectors, reinforcement, gussets and weld solids. It cannot establish physical clearance, weld development, composite action or code acceptance. File checks cover the stored data. They do not test live Revit import or native graphical rendering.

[CHS457 detail trials](../../../validation/CHS457_DETAIL.md) share the seven-layout dashboard and optional foundation overlay. Select the trial separately from the active R84 history. The trial leaves the solver and the saved load cases unchanged.
