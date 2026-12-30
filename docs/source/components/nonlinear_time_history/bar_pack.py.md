# Beam and column rows of a bar pack

[Module](../../../../components/nonlinear_time_history/bar_pack.py) · [Result tables](report_tables.py.md) · [Member demands](record_demands.py.md)

A verified bar pack names every bar and link of a section and the members that use it. The result tables read a bar design instead: beams and columns with hoops, effective depths and moment strengths. `design_rows` gives the pack these rows.

- The effective depth is the distance from the compressed face to the centroid of the tension bars. IS 456:2000 §40.1.
- The concrete strength in shear comes from Table 19 for the face with fewer bars. Links count with `0.87 fy`, `fy` at most 415 MPa, §40.4.
- `legs_y` counts the vertical legs of the links. `legs_z` counts the levels and carries no vertical shear.
- The moment strengths use the bars at their true places.

`Linear_Results.json` beside the runs of a trial holds the highest linear use, the level and the axial force of every member. `keep_linear` writes it once. Without it the report still has sizes, bars, shear strengths and all checks. Only the table of moment strengths is left out, because it shows the governing member of each size.
