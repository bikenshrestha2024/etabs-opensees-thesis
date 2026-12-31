# Member data in the Revit files

[Module](../../../../components/ui/member_ifc.py) · [Data](../nbc105/member_details.py.md) · [IFC geometry](common_revit.py.md) · [Tests](../../../../tests/test_member_ifc.py)

Adds property sets with strengths, cover, bars, hoops, plates and limits to the IFC files of M0 to M6. Revit lists them under the properties of the selected member. The geometry files stay as they are. The new files `T3_M0_data.ifc` to `T3_M6_data.ifc` are written to the folder `Member_data` beside them and stay on this PC.

```powershell
python -B -m components.ui.member_ifc "<outputs>/OutriggerBeams/T3/Revit"
```

Every beam zone has its own set. Members with the same data share a set. Each concrete wall and its steel plate carry the same data. Floors have none. The files hold data and no 3D bars.

Format: ISO 10303-21:2016 §6.4.3 for letters outside ASCII, and `IfcPropertySet` with `IfcRelDefinesByProperties` of IFC2x3, https://standards.buildingsmart.org/IFC/RELEASE/IFC2x3/TC1/HTML/. Opening the files in Revit has not been tested here.
