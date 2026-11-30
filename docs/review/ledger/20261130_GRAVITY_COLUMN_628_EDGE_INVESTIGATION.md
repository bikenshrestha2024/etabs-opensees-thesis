# Gravity column base residual and wall-edge recovery

The [source-bound 18-column comparison](20261130_7FE190C_COMMON_GRAVITY_SECTIONS.md) gives a maximum vertical section difference of 628.465 kN and a maximum pointwise support difference of 768.045 kN. These are different quantities. All tests retained 32 physical foundation supports and considered the 44 wall mesh points separately. Full gravity uses 1.0D + 1.0L. NBC 105:2025 Table 5-1 seismic weight remains independent.

## Separate load cases and native edge evidence

- Fresh ten-step OpenSees runs on the same source recovered 263,367.314 kN under Dead and 48,000.000 kN under Live. At the four worst column sections, ETABS minus OpenSees was −477.872 kN under Dead and −150.568 kN under Live. Their sum differs from the full load solve by approximately 0.026 kN because the OpenSees tangent depends on the load state. The matching global loads and the separate Live response rule out a seismic weight reduction as the cause.
- The ETABS assignment workbook and native analytical tables agree on 411 generated edge groups with 544 intermediate relations. All 44 mapped base mesh points match 11 source wall edges. The raw line table contains 133 repeated parent rows. The workbook audit now recognizes the exact native pattern and still rejects duplicate intermediate rows and inconsistent parent endpoints or counts.
- The same-source vertical force recovery used the signed frame and shell end forces, native reactions, and geometric edge weights. The fit used only joints above the base. The recovered base total was 8,024.088 kN against an observed 8,024.059 kN, and the largest error at any withheld base point was 0.01524 kN. This verifies vertical recovery for the investigated load case. The rank-deficient fit and larger errors in horizontal and moment components leave the native constraint equations and six-component transfer unverified.
- Turning off auto edge constraints on the 11 base wall objects in a hash-verified disposable ETABS copy removed 156 generated rows. The native load cases finished and the total reaction stayed 311,367.314 kN. The four worst column sections changed by 33.696 kN each. The native original EDB digest was unchanged. This control helps bound the effect of the first-storey wall assignments alone.

## Source-matched OpenSees diagnostics

The passive base-edge diagnostics used exact source edge endpoints and OpenSees embedded elements for translations. They introduced no additional fixed base nodes. Reactions were recovered from the solved 32 supports. No ETABS reaction was applied as an OpenSees load. The two penalty values test numerical sensitivity. [OpenSees ASDEmbeddedNodeElement](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/ASDEmbeddedNodeElement.html)

| OpenSees case | Max column section residual (kN) | Max 32-support residual (kN) |
| --- | ---: | ---: |
| Source-bound archived elastic benchmark | 628.465 | 768.045 |
| Translations connected at 44 mapped base points | 354.820 | 1,070.584 |
| Translations connected at all 65 refined base-edge points, penalty 10× source E | 348.926 | 1,100.752 |
| Same points, penalty 20× source E | 348.650 | 1,101.723 |
| All 65 points with source rigid offsets and the existing force-based shear formulation | 241.768 | 917.017 |

The coarse native mesh diagnostics preserved per-pattern forces and moments under conservative load projection. Their geometric interpolation variants increased both residuals. With only native structural connectivity and no added constraints, the 32-support maximum remained above 1,000 kN for both tested shell formulations. The native displacement results also differ from simple linear interpolation at several above-base relations. [CSI automatic shell edge constraints](https://docs.csiamerica.com/help-files/etabs/Menus/Assign/Shell/Auto_Edge_Constraints.htm)

The best tested column improvement is 61.5%, with a worse maximum discrepancy across all supports. The production model stays at the source-bound benchmark. The remaining physical acceptance requires native-compatible wall-edge kinematics and independent wall/column cut comparisons through the same load path, including the above-base transfer into the first storey. The audit correction resolves data ingestion only.
