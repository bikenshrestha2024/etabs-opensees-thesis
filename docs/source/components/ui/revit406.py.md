# Opening a CHS406 × 20 review in Revit 2027

[Python launcher](../../../../components/ui/revit406.py) · [Revit application](../../../../tools/revit406/ThesisReview.cs) · [Project](../../../../tools/revit406/ThesisReview.csproj) · [IFC exporter](progress_board.py.md) · [Tests](../../tests/test_revit406.py.md)

Use the local Windows machine with Revit 2027, its templates, the x64 .NET 10 SDK and the thesis Conda environment. The examples use PowerShell with the repository as the current folder.

```powershell
$study = '../outputs/Common480_CHS406x20_P28'
$net = '../outputs/NET20_406/REPORTS/ALL_LAYOUTS/Views/Revit20'
python -m components.ui.revit406 $study M6 Parts
python -m components.ui.revit406 $study M2 Use --net-folder $net
```

Choose M0 through M6 and either Parts for physical groups or Use for archived utilisation bands. The default source is the selected study’s PROGRESS_3D/Revit folder. An explicit directory for net wall exports selects the separate Net20 view. Verify the analysis identity in the corresponding dashboard first. A file name alone cannot establish which forces or reinforcement a colour represents. Keep the two views separate. Superimposing Parts and Use duplicates every physical element.

## What happens

1. The launcher checks the project’s IFC2X3 format, layout and colour label, 25 levels, physical member counts, plate and tube labels, IDs and property links. For earlier progress files the duplicated null field after the **Thesis check** description is removed from the copied records only. The original exporter and source model stay untouched by the launcher. The copy retains the source geometry and units in metres.
2. A unique session appears under `%LOCALAPPDATA%\OpenSeesThesis\Revit2027`. The request records the path, copied IFC SHA-256, selection and expected member count. Private models, assemblies and import logs stay local. The .NET SDK builds the supplied C# code against RevitAPI.dll and RevitAPIUI.dll from the installed application. The project explicitly compiles ThesisReview.cs because the SDK can exclude source files under an output directory. A check for the required symbols blocks an empty assembly before registration. No package download is required.
3. A separate helper registers a temporary, per-user .addin manifest and starts a new Revit process. It removes its own matching manifest after startup acknowledgement, process exit or a five-minute timeout. The bridge accepts only its own process and session. No trust preference is changed. If Revit requests a decision, review the locally built add-in and choose **Load Once** only if you trust it. Declining means the automatic import will not run. A forcibly terminated helper can leave the session-specific manifest behind. Look in Autodesk’s per-user Addins/2027 folder for the matching OpenSeesThesis manifest and verify its assembly path before removing it.
4. On first idle an external event checks the IFC hash and uses OpenIFCDocument. The bridge creates a shaded isometric coordination view, saves a new RVT in the session folder and opens it. It never saves into an existing user project. The active document, its previously saved views and the source IFC are not used as write targets.

## Built-in Link IFC and native evidence

If the helper cannot confirm 4 GiB of available memory using psutil, or if the SDK, startup or assembly load fails, it opens the folder containing the checked IFC and writes `Link IFC.txt` and state `LINK_IFC_REQUIRED`. The memory threshold protects concurrent analyses on this workstation. In the existing desktop session create a separate metric project. Choose **Insert → Link IFC**, select the copy, use **Auto – IFC Origin to Internal Origin** and open the default 3D view in Shaded mode. Save the coordination RVT beside the IFC. Keep the IFC and its generated .ifc.RVT together. [Autodesk's Link IFC instructions](https://help.autodesk.com/cloudhelp/2027/ENU/Revit-Model/files/GUID-DE8B322A-A507-4E03-93EC-AA21F354E43B.htm).

For a built-in link, compare the IFC with the English Revit 2027 import log and intermediate model using the following command in the thesis environment. Replace the path with the file actually linked.

```powershell
python -m components.ui.revit406 --check-link 'C:\Reviews\M6_Parts.ifc'
```

The command checks the expected source classes, counts under Revit's default DirectShape mapping, and timestamps. It also prints a hash for comparison with the copied IFC. A different importer or language may require manual comparison. Inspect the import log separately for warnings.

The archive and net study M6 Parts desktop trials used Link IFC in separate metric projects. Revit importer 27.0.4.412 produced 2,212 objects, 25 levels and 25 plan views per model with no import warnings. The 1,147 structural framing objects combine 750 ordinary beams, 100 coupling beams, 225 plates and 72 CHS braces. The other objects comprise 450 columns, 350 floor pieces, 225 walls and 40 generic models representing FVD legs.

For the local M6 geometry check, open `NET20_406/Validation/RevitLive/NET20_406_M6_Parts.rvt` under the output directory. Keep the linked IFC and .ifc.RVT beside it. The folder contains the desktop screenshot, native import log and M6_RevitLink.json with IFC and host hashes. The review uses the actual M6 assignments with empty result fields. It verifies the geometry import only and does not represent a utilisation check.

## Evidence and limitations

A returned directory indicates submission. Inspect build.log, launcher.log, launcher_error.txt if present and status.json. OPENED records an activated view. SAVED records a saved file before activation. FAILED records the native exception. A missing status does not establish import. Open the saved RVT manually if a later display step fails. The count of model objects with bounding boxes in Revit can differ from the IFC physical count because of import mapping. Inspect geometry, dimensions, property retention and colours in the target application. Use a separate coordination project for manual IFC linking if a template, import mapping or add-in policy blocks this route.

The automatic importer also writes `member-map.json` with one record per source IFC GUID and all matching Revit UniqueIds. Inspect `matched` and `needsMemberReview` in status.json. A missing GUID or multiple matches calls for review even when the total number of objects agrees. A template can contribute extra objects. This check applies only to the API import. The built-in link command checks category totals.

These are coordination solids. The 28 mm plates lie inside the wall volumes by design. FVD locations represent the device axes. Use explicit detailing data for end fittings, stud clearance, welds, reinforcement and foundations. The review performs no solver or code check.

## Autodesk references

- [Revit 2027 add-in registration](https://help.autodesk.com/cloudhelp/2027/ENU/Revit-API/files/Revit_API_Developers_Guide/Introduction/Add_In_Integration/Revit_API_Revit_API_Developers_Guide_Introduction_Add_In_Integration_Add_in_Registration_html.html) and [unsigned add-in prompt](https://help.autodesk.com/view/RVT/2027/ENU/?guid=GUID-36D29367-A540-4CFD-9773-4995BF1DF08A).
- [Add-in dependency isolation](https://help.autodesk.com/cloudhelp/2027/ENU/Revit-API/files/Revit_API_Developers_Guide/Introduction/Add_In_Integration/Revit_API_Revit_API_Developers_Guide_Introduction_Add_In_Integration_Add_in_Dependency_Isolation_html.html) and [mid-session loading](https://help.autodesk.com/cloudhelp/2027/ENU/Revit-API-MainReference/files/html/d2da5644-3202-dfeb-daed-6ff046e5640c.htm). Mid-session loading requires an existing Revit API entry point.
- [External events](https://help.autodesk.com/view/RVT/2027/ENU/?guid=Revit_API_Revit_API_Developers_Guide_Advanced_Topics_External_Events_html), [OpenIFCDocument](https://help.autodesk.com/cloudhelp/2027/ENU/Revit-API-MainReference/files/html/596a3b91-4647-a3b6-818f-17f722f13c53.htm) and [OpenAndActivateDocument](https://help.autodesk.com/cloudhelp/2027/ENU/Revit-API-MainReference/files/html/3b3d671d-47ec-2ed8-1818-a7c19d01884b.htm).
