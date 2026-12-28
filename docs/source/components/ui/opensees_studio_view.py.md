# OpenSees Studio attached case viewport

The attached viewer displays a validated thesis assembly through OpenSees Studio’s native Qt viewport. The thesis module launches it using the configured Studio source checkout and its Python interpreter. A valid case contains the saved assembled model and its matching configuration. The viewer compares the model SHA-256 with the launcher’s selected snapshot before creating the window. [Case loader](../../../../components/ui/opensees_studio_case.py) · [Viewer source](../../../../components/ui/opensees_studio_view.py) · [Pinned viewport source](https://github.com/bikenshrestha2024/OpenSeesStudio/blob/42eb01ce39c7b7a99cf3a4555bf946abf52ec4de/app/viewport.py)

## Geometry and assignments

The viewport uses the original assembled node tags, two-node frame segments, four-node shell cells and saved diaphragm masters. Drawing coordinates are converted from metres to millimetres for Studio. Element tags follow the same saved frame-then-shell order as the canonical domain builder and ID audit, beginning at `100001`. Select geometry with the mouse or enter an exact node or element tag in the inspector. The inspector shows the saved element record, including its source object and section or shell property, as well as saved node restraint flags, diaphragm membership, individual unfactored nodal loads, the configured gravity nodal loads and the saved nodal mass. All assignments stay in the source units. [Assembled model source guide](../model/assembly.py.md) · [ID audit source guide](../model/id_audit.py.md)

Restraint markers describe the saved assembly flags or the canonical builder’s diaphragm master restraints. Review actual physical foundation support selection in the corresponding thesis analysis stage. **Numbered workflow operations** opens Module 37’s operations tab with the same export path and model fingerprint. The workbench supplies its own interpreter to this action. Studio’s viewport provides camera movement and selection. The attached window uses an in-memory display model and opens source data read-only.

## Verification

From the pinned Studio checkout, use its environment to open the same viewer without the thesis Tk workbench. Set `PYTHONPATH` to the thesis checkout and pass the owning export directory. An optional `--screenshot` saves one image and exits. On a Linux test runner, `QT_QPA_PLATFORM=offscreen` enables the same viewport without a display server. [Setup and workflow](../../../programs/OPENSEES_STUDIO.md)

```text
python -m components.ui.opensees_studio_view --export <case-folder> --screenshot <image.png>
```

Coupling beams appear as beam elements with the tags of the solver when the case models them that way. The status line counts them.

## Current M45 comparison

[Connection and pilot review](../../../../docs/validation/20261227_JOINTS_AND_PILOT/README.md) checks the seven saved models, configurations and bar schedules before displaying the shared trial page. A newer reinforcement design invalidates the link. The P36 study defaults to Northridge in the damped form. Explicit event selection and archived runs remain available. Trial bars are never installed by the review.
