# Storeys 13 and 25 in M6

The view checks the shared Direct model in both orientations and the 45.6 m translation of the two truss storeys. The diagrams show the column footprints, core walls, brace lines and opening spans using native coordinates. The lower diagram is an outer-bay alternative. [See the calculation and scope](m6_x_bays.py.md).

Compare openings by jamb coordinates. The S labels identify wall spandrels for cross-checking. An opening strip can act as a coupling beam connecting adjacent piers. The area number identifies the original strip, distinct from the OpenSees shear spring tag. At W42 the roof object is 823 and the spring is 9000012. At W22 the roof object is 573 and the spring is 9000006. These are single representations of each strip with two beam halves and the intermediate spring. The strengths depend on a separate OpenSees elastic demand calculation and provisional reinforcement. The lower-jamb motion ratio is diagnostic only.

Use the GUI's 13 / 25 layout link or the Studio linked results to open Level_Layout.html. X_Bay_Comparison.html appears when the comparison is generated. Raw building inputs and solver histories stay in the private workspace.
