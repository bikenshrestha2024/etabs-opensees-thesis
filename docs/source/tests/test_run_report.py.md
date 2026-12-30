# Run report tests

[Test](../../../tests/test_run_report.py) · [Report](../components/nonlinear_time_history/run_report.py.md) · [Tables](../components/nonlinear_time_history/report_tables.py.md)

A small saved run with two storeys and one member of each kind has known numbers. Every table must give them back: tension and compression, both shears, both moments, torsion, pier and coupling-beam actions, damper speed and material states with their times. The workbook must open with formulas and their stored results. The Word file must have captions, tables, pictures and the reference of the beam release. A report is never overwritten. A run without some files must name them as missing. A run without any saved step says so. One member can be saved alone with all its actions. No building solver runs.

A run with a step log must show the iterations and the computer time in both reports. A run without one must not list the table as missing.

A run of the elastic tower has no rotations and no brace extension. It must still give the forces of its critical members and braces. A layout without dampers and braces must not list them as missing.

Two floors that move and turn by known amounts check the drift at the floor edges of a run that is still going, the floor twist and the storey histories. Without saved twist the table must name the floor centre.

A finished nonlinear run with a full and with a short record must be told apart. The report must name the direction, the NBC rule for both directions and the piers with too few horizontal bars.

The yield tests use one small run where a beam, a column, a wall element and a brace yield and the coupling beam does not. They check the count and the first time of each type, the table, the sentence in the report, the half cycles, the stiffness that is left and the movement of the damper arm. The comparison test also checks that runs with another beam release or hinge stiffness are refused.

The Wall planes table is read from its CSV file.

It also checks the steel plate table, the strength tables, the figure of the whole earthquake, and that the axis titles of the small panels do not touch.
