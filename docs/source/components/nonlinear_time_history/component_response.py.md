# NLTHA component response

The direct existing-model runner records source-identified component histories in each orientation's result folder. The default `--component-history representative` records the lowest available solver tag in each verified category. `--component-history all` records every eligible frame and wall panel at each accepted time. File size and response-query time grow with model size. `off` keeps the legacy recorder set. The same roles and record histories apply in conventional, FVD and BRB variants.

## Source identity

Both the direct runner and the Kobe pilot resolve recorded solver tags through the native element map written for that assembly. This preserves the ETABS source object and current node list when a coupling-beam replacement changes the wall tags or a mesh operation splits panels. The coverage field `ASSEMBLED_ELEMENT_MAP` identifies this basis. Older histories require source-tag verification against their own assembled map.

The recorder uses the staged configuration's existing `display_member_roles` keyed by ETABS frame object ID or a source-export category. Conventional outrigger, belt truss and cap truss correspond to `CO`, `BT`, `CT`. A generic BRACE remains generic. The coverage file identifies missing category selections. Frame and area names are in separate namespaces and solver tags remain original. An active FVD or BRB replacement uses its dedicated device recorder and retains the source frame ID.

## Files per orientation

| File | Channels |
|---|---|
| `Building_Nonlinear_history.csv` | Existing displacement, relative and absolute horizontal floor acceleration, rotation, centroid interstorey drift, gravity-relative support reactions and base shear |
| `Storey_Response_Envelopes.csv` | Signed minimum/maximum and accepted time for X/Y storey displacement, interstorey displacement and centroid drift ratio. Floor-edge drift remains in the existing checks. |
| `BaseShear_RoofDisplacement_XY.csv` or `..._YX.csv` | Synchronized X/Y base shear and roof displacement |
| `Support_Gravity_Reference.json` | Physical support IDs and six gravity-frozen resultants. Existing reaction moments sum nodal moment DOFs. Use a shifted common-cut calculation for overturning moments about a common origin. |
| `Component_Accepted_History.csv` | Beam and column local end N/Vy/Vz/T/My/Mz and native section 1 force/deformation. Brace axial force and projected extension. Wall 24-component global vector, bottom-edge resultants, edge translations, and native shear deformation and curvature. |
| `Component_Response_Envelopes.csv` | Signed minimum/maximum and time per available named scalar, source object and exact solver tag |
| `Component_Recorder_Coverage.json` | Selected tags, member categories, accepted sample count, observed channels, channels present at every accepted state and missing categories |
| `Component_Force_Displacement.png` | Chronological base shear/roof, frame axial, RC section moment–curvature, wall panel and active-device curves, one representative per category |

Beam and column flexural panels pair section-1 `Mz` with local z curvature and `My` with local y curvature. The plot reads both quantities at each recorded state from the same native `FiberSection3d` response order. It shows changes from the first gravity-frozen state so short-run variations are visible. Absolute values remain in the history. If a complete four-value native series is unavailable, the flexural panel is omitted. [OpenSees FiberSection3d response types](https://github.com/OpenSees/OpenSees/blob/master/SRC/material/section/FiberSection3d.cpp)

The short-trial force–displacement review splits the accepted curve at stroke reversals, ignoring repeated coordinates within 10⁻¹² m. It compares consecutive branches over their shared stroke interval. It linearly interpolates the recorded forces and reports their largest absolute difference, plus the stroke where it occurs. The gap field stays blank for histories without overlapping reversal branches. A force gap is a curve property. Assess steel yielding from the independently recorded material or section strain evidence.
| `Device_Accepted_Step_History.csv` and `Device_Demand_Summary.csv` | Active FVD/BRB force, displacement, velocity and recorded device demand |

A wall panel's bottom-edge resultants sum the two low nodes. Shift the node moments to their original edge midpoint using the force lever arm. The edge travel is the top-minus-bottom average translation relative to frozen gravity, including rocking. Pair each global shear component with the translation in the same direction. These are individual panel results. A wall pier, entire-core or storey shear needs a separately verified common cut. Native section vectors retain their native order and integration location. Blank cells indicate unavailable channels by element type. Axial truss idealizations have no bending moment or shear channels. Frame end forces include the gravity state and frame axial extension is measured from that state along the original member axis.

The union of channels observed at least once stays in `recorded_channels`. The intersection across all accepted samples is in `all_accepted_channels`. The latter distinguishes an intermittent native output from a fully recorded response. An axial brace requires axial force and extension. Beam and column coverage also checks the six forces and moments at each end. Wall coverage checks its six bottom-edge resultants and three translations. Native section vectors are supplementary and preserve their native ordering.

The recorder streams committed rows from the solver callback, including the initial gravity state. Per-case summary fingerprints bind the additional published artifacts. Numeric completion remains subject to the existing direct-run and accepted-history gates. [Direct runner](direct_existing_model.py.md) · [Three-lot comparison](lot_comparison.py.md) · [OpenSees wall recorder reference](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/E_SFI_MVLEM_3D.html)
