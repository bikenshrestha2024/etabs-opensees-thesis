# Source-bound elastic gravity replay and readiness checkpoint

The baseline is `af39d18908b2b22a2bbed21a5672ea8c520b2283`. Windows replay used the requested conda-forge Python 3.12 environment, ETABS v23 and OpenSeesPy 3.8.0. The original EDB, assembly JSON and saved comparison were preserved. Exact file fingerprints and source paths remain in the workstation evidence.

| Requirement | Status | Evidence |
| --- | --- | --- |
| Ten-step OpenSees gravity replay | VERIFIED | The existing ETABS-elastic assembly and 32 physical support tags reproduced all 32 archived vertical reactions. Applied and reacted force were both 311,367.313880 kN under full 1.0D + 1.0L. The solved result fingerprints the actual assembly inputs. |
| Common-origin six-component support recovery | VERIFIED | All 32 coordinate- and axis-matched support pairs carry global forces and moments. The largest global force difference in the summed reactions is about 8.38 × 10⁻⁹ kN. The largest summed moment difference about the global origin is about 1.01 × 10⁻⁷ kN·m. The 44 additional wall mesh points are outside this matched support subset. |
| Pointwise elastic comparison | FAILED | Maximum vertical residual 768.045 kN, sum absolute 10,072.106 kN and RMS 408.712 kN. Global balance is compatible with local force transfer differences. No stiffness, load factors or supports were modified. |
| Analytical mesh evidence | PARTIALLY VERIFIED | Captured 1,101 native analytical points, 725 shell elements and 1,312 verified native frame elements. The generic name list includes repeated shell-line entries. The explicitly typed frame table agrees with the native frame count and independent parent and point IDs. The exact screening matched 562 elements and 1,032 point locations across meshes of 2,037 native and 14,262 OpenSees elements. |
| Common physical cuts and internal wall-edge transfer | BLOCKED | Matched support sums give a common-origin resultant. Same-source native section cuts and generated edge MPC evidence remain necessary for local transfer equivalence. |
| Same-source rigid end-zone inputs | VERIFIED | The scoped native assignment table reports 1,200 nonzero offset rows at rigid fraction 1.0 across 750 beams and 450 columns. The exact replay configuration supplied zero explicit end offsets. The combined rigid-zone and shear-flexible physical representation, and its contribution to the force residual, remain unverified. |
| Full-record nonlinear time history | NOT VERIFIED | The preserved Kobe XY trajectory accepted 515 scheduled steps through 2.575 s before the first rejection, at the attempted 2.580 s endpoint. The clean prefix took 3,577.4 s and provides a measured native cost before failed-step recovery. Last accepted evidence remains 2.620 of 40.940 s. No full-record or model-specific acceptance follows from the four earlier one-step controls. |
| Workbench status before results | VERIFIED | Native Tk displayed a validated MRSM running manifest in a fixture with no results. Automated checks cover same-model completion with missing results and script-only Stage 16 failure; each states its evidence limits. |

The direct ETABS working copy supports explicit selection of Dead, Live and the validated linear-add gravity combination. The COM combination array can include unused null slots after the reported count. The getter for cleared load cases returned CSI code 1 after the setter returned success, so an unverified empty readback is not used to establish scope. Attached sessions retain their initial snapshot requirement. Scope and provenance remain separate from physical acceptance.

ETABS exposed 171 native tables. The scoped export saved 74, including the frame, area and joint object-to-element crosswalks. At individual supports, the largest absolute global force differences were 284.036 kN in X, 1,723.758 kN in Y and 768.045 kN in Z. The evidence bundle reads only the current manifest's registered native files and verifies their digests. A prior manifest is retained separately when a comparison is restarted.

The 32 physical foundations, the 44 wall mesh transfer points, the full gravity load factors and the independent NBC 105:2025 Table 5-1 seismic accounting remain governed by the [physical model contract](../../../engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md). Earlier raw evidence and the [preceding checkpoint](20261129_0245F90_WINDOWS_WORKFLOW_AND_NATIVE_EVIDENCE.md) are retained.

[Follow-up rigid-end offset sensitivity](20261129_RIGID_END_OFFSET_SENSITIVITY.md) records the matched native offset trials and the residual that remains.

[Follow-up common gravity base sections](20261130_7FE190C_COMMON_GRAVITY_SECTIONS.md) records 18 matched column sections and three wall support groups.
