# Storey 13 with moving wall and column boundaries

[Source](interface_cut.py) · [Receipt checks](interface_review.py) · [Isolated runtime](wall_runtime.py.md) · [Three-point diagnostic](apex_compatibility.py.md)

## Reproduce the local study

Use the private One_Metre directory, the [captured shapes](interface_shapes.py.md), selected common M6 card, corrected once-factored cut and the existing Adaptive_3 gravity receipts. Use one thread and sequential MKL. After the runtime directory and two verified library digests in the wall_runtime command, supply `interface_cut XY 4 MotionRepeat`. Repeat with XY and YX and 4 and 8 subdivisions of 10 ms. New output requires an unused case folder. Each local case ends at 7 s. The optional lower-only control applies motion to all lower interface nodes. Keep that control separate.

The local test uses the corrected cut's member assignments. The signed total seismic preload here is −2,502.71793 kN. The project M45 value describes cube strength. The 36 MPa cylinder input remains a research assumption. The review checks element counts, damping, preload, model, solver, assignment, schedule and signed history against the controls.

## Work points and balance

The fixed control prevents motion of the two feet. The moving cut retains the same horizontal storey drift and transfers UZ, RX and RY increments to 24 nodes at each of two elevations. Each support path preserves the original gravity displacement. OpenSees uses absolute support histories in the [Multiple Support pattern](https://opensees.berkeley.edu/wiki/index.php/Multi-Support_Excitation_Pattern). Check displacement at every original 10 ms knot. Include prescribed upper nodal reactions in vertical balance. Exclude prescribed equations from free residuals. Leave 4860 free to develop vertical deflection and bending rotations.

Resolve the two basic axial forces simultaneously. The upward-positive applied force is −3.8 (F105009 + F105010) / √(3² + 3.8²) for the registered 3 m half-bays and 3.8 m height. Check the two upper end actions separately in the [tower recorder](layout_native.py.md). A vertical force difference between models and an unbalanced vertical equation are different quantities.

Dassault Systèmes, [About Submodeling](https://docs.software.vt.edu/abaqusv2026/English/SIMACAEANLRefMap/simaanl-c-submodeloverview.htm), Abaqus 2026, describes global-to-local boundary transfer and its limitations. The imposed motion in this study comes from an elastic modal structure with nonlinear dampers. Boundary reactions are external actions on the cut. The rest of the tower does not receive feedback. Boundary distance, torsion, diaphragm rotation and support flexibility require a coupled check. This local refinement cannot establish the beam connection capacity.
