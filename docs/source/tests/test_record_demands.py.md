# Tests of the check over all records

[Test](../../../tests/test_record_demands.py) · [Source](../components/nonlinear_time_history/record_demands.py.md)

The shear strength must be the concrete and hoop part up to the stress limit, with the torsion taken out before the effective depth is read back, and each member must meet its own bars. Three made-up records check the largest use, its place and the mean. The mean decides only above seven records. A run of another model, a one-second trial, an elastic building and a stopped run must be left out. The size table, the words of the result, five figures, the workbook and the Word report must be written into a new folder and never over an older one. The legend of a height figure must stay inside the figure and clear of the title, the axes and the footer for 1, 2, 4 and 7 layouts.

The shear strains of the walls are read from made-up recorder files. All panels must count, bars in tension and compression, concrete in compression only, and the opening of a crack must not count. A run without these recorders gives no rows.

The expected shear strength of a wall must follow PEER 2017/06 Eq. 4-2 with its upper limit, and a whole wall must take the least horizontal bars of its piers. The [ACI wall shear rule](test_aci_wall_shear.py.md) must be a check of the project and not a side reference, and the wall end strains must be compared with 0.005 and 0.01. The shear angle of a pier must be the area-weighted mean of displacement over height. A run without this recorder gives no rows.

For a steel brace only the shortening beyond its buckling load and the extension beyond yield count against the deformation limit. The fracture row adds the longest and the shortest state. A run without buckling braces gives no rows.
- The wall shear rows of a run are used as saved, so a wall with a steel plate keeps the limit of its plate.
- The expected strength of a whole wall is that of its plates where they are stronger.
- The mean must belong to one member. Several places on one member count with the largest.
- A wall that its plate carries must say so, and the same wall without its plate must appear as a side value. Side values must be named in the result.
- Hoops chosen for the pull of a brace must not make the beam look shallower than it is.
- Values that were read with another limit must be read again.
- The size table must name the steel plate of the walls.
- Two trials of one record must both count, and a newer full record must replace them.
- The steel plate has its own shear check in every pier, its combined use counts forces of the same moment only, and the column axial force and coupling beam shear stay side values.
