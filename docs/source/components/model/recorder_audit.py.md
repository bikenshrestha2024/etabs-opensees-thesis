# Recorder checks

**SectionRanges** links one CSV each for frames and walls per layout. Each row retains both signs as minimum and maximum with their original case names. Both can have the same sign. Use ULS gravity, ESM ULS/SLS and MRSM ULS/SLS separately. Ties retain the first encountered case. For a static interaction check use the full row at the governing location in the original case. Modal components are independent bounds.

**PinActions** identifies local frame cuts incident at each proposed lower attachment and common upper node. It checks for two distinct lower nodes and both ends of the split apex beam. Shared pins appear once per frame cut and load family. These linear bounds cannot supply dynamic FVD forces, pin resultants or anchor capacities. Check the brace replacement and actual load path before use.

[Source](../../../../components/model/recorder_audit.py) · [Report](recorder_report.py.md)

## Linear results

The seven Storey 13 variants use the project mesh. The audit expects 3,300 beam segments, 450 column segments and 0, 20, 0, 56, 36, 112 and 72 retained steel brace segments in M0 through M6. A purely viscous host omitted from a linear solve cannot produce a steel action. Use a separate audit for different meshes.

For each solved combination read both ends of each frame segment and 950 wall cuts. Confirm IDs and scope, require finite component data and retain the signed value at maximum absolute magnitude by layout, method, limit state and component. The wall cuts include both pier faces and both jambs of each opening. Signed static actions and nonconcurrent spectrum envelopes have different meanings. The chart uses one signed factored gravity beam with maximum absolute My in M0. DirectPeaks also reads unfactored gravity and each separate spectrum case. Check wall-line and pier sets independently because they overlap.

## Histories

Use a folder containing Full_Recorder_Index.json and Transient_Performance.json. Report the common saved time, separate sampled member time and model digest. Verify checkpoint stability and record native extrema without inventing timestamps. Accepted hinge shear and slip and axial FVD force, relative displacement and speed are independent extrema. No bending channels exist for an axial device. A hinge reaching its modelled yield force is distinct from a shear or rotation failure. The wall stress and hinge checks use the history model's own saved inputs.

A sampled strain event can miss a peak between samples. Older histories without section positions or wall edge assignments cannot establish material states. See [material states](../nonlinear_time_history/material_states.py.md) and [OpenSees element recorders](https://opensees.github.io/OpenSeesDocumentation/user/manual/output/ElementRecorder.html).
