# 2026-12-09 — Rigid end zones and the ETABS-to-OpenSees gravity load path (static review)

Status: `STATIC_REVIEW_NOT_NATIVE_ENGINEERING_VALIDATION`. Base `2bfcad7` plus later commits on main. SOFTWARE_ONLY session: no ETABS and no OpenSees run; all numbers below come from the existing solved ablation in `docs/validation/run_findings/GRAVITY_SUPPORT_REACTIONS_AND_RAYLEIGH_20261121.md` (§7.3, §8) and are quoted, not reproduced. No code or physics setting was changed.

## 1. Question and answer
**Question.** Are the 1,200 rigid end zones the main reason the gravity reactions differ between ETABS and OpenSees?

**Answer from the repository's own solved evidence: no.** They are one secondary term. Under the final preset the maximum per-support difference with rigid zones on is 911.4 kN (RMS 502.1 kN, step X8); with them off it is 1,130.1 kN (RMS 560.5 kN, step X10). Switching them on therefore improves the maximum and RMS and worsens the core load sum (core 105,622.8 kN with, 108,661.1 kN without). The large drop from 3,041.266 kN comes from the native wall stiffness modifiers (f11 = f22 = f12 = 0.5 on every `Wall 600`): scaling by the core/perimeter group ratio alone removes 82.7 % of the sum of absolute differences. The 1,200 figure itself is current in `docs/source/components/model/rigid_end_zones.py.md`: 1,312 assembled frames, 1,200 with a rigid zone (750 beams, 450 columns), 1,700 offset segments, 0 workbook-versus-metadata mismatches.

## 2. What the current documentation says, and how the converter compares
| Point | ETABS / OpenSees documentation | Converter (`rigid_end_zones.py`, `assembly.py` line 1678) | Verdict |
|---|---|---|---|
| Which stiffness a rigid zone affects | CSI Analysis Reference, Frame Element: rigid zones apply to bending and shear only; axial and torsional deformation keep the full length; flexible length Lf = L - rigid factor x (offset I + offset J) | `-jntOffset` on the outer segments; A and J scaled by the retained length ratio so EA/L and GJ/L equal the full-length values; I reduced once (0.35 beams, 0.7 columns) | MATCH |
| Self-weight and mass inside the offsets | CSI Analysis Reference, Frame Element "Mass" and "Self-Weight Load": mass and self-weight stay constant within end offsets (full length). The page text did not state "full length" in so many words | Nodes, nodal loads, masses and self-weight unchanged; total gravity 311,367.3139 kN in every ablation step | MATCH (interpretation of the CSI wording) |
| Offset definition | CSI help, Assign > Frame > End Length Offsets: end length offsets are different from rigid frame end joint offsets (the form warns not to confuse them). Rigid Zone Factor: 0 = no rigid zone, 1 = whole offset rigid. The EDB API record is `FrameObj.GetEndLengthOffset` (AutoOffset, Length1, Length2, RZ) | Reads `Frame Assigns - End Len Offsets` or the `GetEndLengthOffset` metadata; both agree for all 1,312 frames | MATCH |
| OpenSees rigid offsets | OpenSees `geomTransf`: `-jntOffset` gives the element end position relative to the node in global coordinates; the segment between node and end is rigid; the element length and axes are computed between the offset ends. Supported by Linear and PDelta; the 3D Corotational transformation ignores the offsets and warns | `geomTransf PDelta ... -jntOffset`; never Corotational | MATCH |
| Shear deformation in the clear length | ETABS frames include shear deformation | OpenSees Euler-Bernoulli frames in the preset; `ElasticTimoshenkoBeam` with `-jntOffset` is not qualified here. Measured effect: 7 kN (X1 versus X2) | KNOWN SMALL DIFFERENCE |
| Beam force output | ETABS gives no internal force inside an end offset; beam stations start at the faces (for example 0.55 m) | OpenSees stations run over the segment; force comparison must use the face positions | OPEN for beam-force comparison only |

## 3. Full load path as converted (what must hold, and where it is evidenced)
1. ETABS patterns (self-weight, floor finish, partition, live) on frames, floors and walls -> `Frame Assigns` / `Shell Uniform Load Sets` tables. Floors are `No Auto Mesh`: ETABS puts the floor load on the four panel corners.
2. Converter applies slab load as `cell total / 4` on a conforming floor mesh whose nodes are shared with the subdivided beams and the wall edges. Static corner shares to the core agree (40 %) for both paths; the difference acts only through relative stiffness (run finding §7.4). **Status: statics MATCH, stiffness-coupled term OPEN.**
3. Beam self-weight is applied as consistent nodal loads on the original segment length, and the clear-beam export removes the overlap with columns (gross beam excess 8,652.44 kN removed). **MATCH to printed rounding (0.0000284 kN).**
4. Frame stiffness: section modifiers (beam I 0.35, J 0.01; columns I 0.7) and rigid zones as in section 2. **MATCH.**
5. Shells: wall modifiers 0.5 (membrane) and 0.1 (bending); slab 0.25 plate factor; wall `Shell-Thin` in ETABS against `ShellMITC4` in OpenSees; transverse-shear approximation. **MATCH after S1; the element-type difference is OPEN (candidate a).**
6. Diaphragms: D1 to D35 rigid in ETABS, `rigidDiaphragm 3` per storey in OpenSees. **MATCH.**
7. Supports: 32 physical supports; 44 mesh points are transfer points. **MATCH to the contract.**
8. Gravity case stiffness: ETABS linear static cases Dead and Live use stiffness type P-Delta; OpenSees uses PDelta transformations. The ETABS P-Delta preset is not in the export. **NOT DECIDABLE.**
9. Outrigger and belt truss transfer: about 5 MN moves between core and perimeter in OpenSees (X5); ETABS brace axial forces are not exported. **NOT DECIDABLE.**

## 4. What is missing, and why it matters
No defect in the end-zone conversion was found, so I made no code change. What is missing is ETABS data needed to separate the last 911 kN (candidates a and b in run finding §8.5):
- brace axial forces for Dead and Live (outrigger and belt truss);
- wall pier forces at the base (P per pier) and shell corner forces;
- joint reactions for the internal mesh joints, Dead and Live separately;
- the P-Delta preset behind the linear static cases, and the Mass Source definition;
- frame end forces at the core-beam joints, to compare with OpenSees at the member faces.
The Windows steps are in run finding §8.8. Re-run `tools/etabs_comparison_ablation.py` on the Windows machine to confirm the Linux numbers before relying on them; those Linux runs used OpenSeesPy 3.8.0 and are SOLVER_OR_LOG_EVIDENCE_ONLY.

## 5. Verdicts
Software: `tests/test_rigid_end_zones.py` 8 passed; strict audit run at commit time. Numerical: quoted from earlier runs, not repeated. Native: NOT RUN here. Engineering acceptance: unchanged; none of the gravity-equivalence gates is closed by this review.

## 6. Sources checked on 2026-12-09
CSI ETABS help, Assign > Frame > End Length Offsets; CSI ETABS API `FrameObj.SetEndLengthOffset`; CSI Analysis Reference Manual (Frame Element chapter; the page chunk read did not show the load-within-offset rule); OpenSees documentation, `geomTransf` Rigid Joint Offsets (via Context7). The CSI wiki page on panel zones and rigid offsets notes a rigid-offset example in which rigidity affects bending only and not axial or torsional properties.
