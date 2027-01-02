# Dampers of one finished run

[Module](../../../../components/nonlinear_time_history/damper_response.py) · [Tests](../../../../tests/test_damper_response.py) · [Damper sizing](../sections/damper_sizing.py.md) · [Tab](../ui/damper_results.py.md)

`rows(folder)` gives one row for each storey and direction of a run with fluid viscous dampers: recorded, design and rated force, recorded, design and rated stroke, both D/C ratios, the largest speed, the energy taken and its share of the earthquake input.

Force and stroke are two separate limits, and they can belong to two different dampers. The row names both. The margins are those of `damper_sizing`: design force = recorded force × 1.277, design stroke = 1.3 × recorded stroke + 10 mm. The factor 1.3 comes from ASCE 7-22 §18.2.4.6, p. 207. The rating of 3,000 kN and 125 mm is a project assumption until a maker confirms it.

`loops(folder)` gives time, stroke, speed and force of every damper at every saved step. `work_kJ(loop)` gives the energy up to every step, which is the area inside the loop.

A missing, doubled or wrong damper stops the table. The module reads files only.
