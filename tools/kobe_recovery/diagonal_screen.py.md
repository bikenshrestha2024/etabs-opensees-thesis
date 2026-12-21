# Whole-bay alternatives

[Source](diagonal_screen.py) · [Selection](diagonal_select.py.md) · [Midpoint comparison](chevron_screen.py.md) · [3D views](diagonal_view.py.md) · [Evidence and equations](nodal_sources.md)

Keep the original 6 m by 3.8 m outrigger work points. Steel X members stay in the separate steel bays. Crossed FVDs provide a historical comparison. In each damper bay the eight other schedules choose a single double-acting unit or two parallel units and one of four patterns. The upper pin is nearer the plan centre for In and farther away for Out. XY uses inward X and outward Y. YX reverses those slopes. These pattern names are independent of record orientation.

One side-by-side pair has two separate device tags at common work points. This idealisation omits bracket offsets, pin flexibility, torsion and clearance. The effective axial stiffness K = 362,478.461 kN/m per unit and velocity exponent 0.4 come from the project trial device. The [OpenSeesPy material definition](https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html) describes series flexibility. [The sizing record](layout_sizing.py.md) explains the project assumptions. Changing the support or leg length requires a fresh stiffness check. No universal ban on crossed devices is assumed.

From a fresh private One_Metre directory with verified [modal bases](layout_basis.py.md), run the following commands for each of M2, M4 and M6, replacing M6 as needed.

```powershell
python -B -m tools.kobe_recovery.diagonal_screen M6 Crossed SingleIn SingleOut SingleXY SingleYX TwinIn TwinOut TwinXY TwinYX
python -B -m tools.kobe_recovery.diagonal_select M6
```

Use one consistent checkout for both commands. Keep existing receipts and results intact. New search files are exclusive. The 96-mode elastic structure and nonlinear Maxwell links support relative screening over eight paired motions and two assignments. A full structural NLTHA requires separate qualification.
