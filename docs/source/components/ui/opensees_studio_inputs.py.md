# Studio load and motion inputs

See [shared FVD and motion controls](studio_device_workflow.py.md) for selection persistence, study provenance and solver comparison.

[Source](../../../../components/ui/opensees_studio_inputs.py) · [Module 37](../../../programs/OPENSEES_STUDIO.md)

Both editions read the same verified assembly and load configuration. The source is the unfactored equivalent nodal-load ledger. Each pattern keeps its name and six force and moment components. The OpenSeesPy edition reads one shared linear series and the native load patterns in kN–m–s. The Tcl edition reports the patterns as its native load cases in kN–mm–s. Both use the assembled self-weight loads already present in the ledger. The derived gravity definitions retain the existing full-gravity and configured coefficients where the source permits them. These native definitions use the Studio review model.

The native case controls expose [NBC 105:2025 ESM/MRSM load combinations](../nbc105/linear_combination_schedule.py.md)
from the same source pattern ledger. Static gravity rows with source inputs
are transferred to each native project. Earthquake rows are added by
[the earthquake case module](opensees_studio_cases.py.md) once their static forces are saved.

Load arrows start hidden in the linked views. Use the Studio load-display controls to draw the selected load pattern.

In Module 37, use **Link registered ground motions** to select the original files named by the GUI's current eight-pair register. The link checks waveform hashes and sampling and binds the catalog to the assembly, configuration and source EDB. Both Studio editions reference the same content-addressed samples in Acc(g). In the OpenSeesPy edition, one Path series per component carries the unit conversion, and each component can be assigned to X or Y for the swapped pair. The Tcl edition uses its native Ground Motion Catalog and shows the linked series and excitation patterns under Loads. The thesis GUI reads the original verified records for simultaneous bidirectional analysis. No record is trimmed, resampled, or treated as an approved analysis by linking it.

The Analysis controls open the original thesis forms for gravity, modal, equivalent static, response spectrum, linear history, and nonlinear history. The same motion bindings are used by the Converter's history forms when opened from the main GUI. Existing results retain their own run IDs and are selected in the native Results viewers. Open a fresh linked Studio project after attaching records or reconverting the model.

[OpenSees Plain load pattern](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/pattern/plainPattern.html) · [OpenSees Path time series](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/timeseries/pathTimeSeries.html)

The case list and both project publishers read the same export-bound [applicability record](../nbc105/linear_combination_schedule.py.md). Each excluded case retains the project statement in the load schedule.
