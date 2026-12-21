# Individual legs and upper beam nodes

Use the [common configuration](inverted_design.py.md) for all three trials. [Independent Maxwell replay](suite_devices.py.md) checks the force history against alternate velocity interpolation. Device sizing retains the internal extrema.

Run the [demand calculation](inverted_demands.py) for each [selected model](inverted_design.py.md). It repeats the 48 cases with the selected projected leg directions and compares six envelope quantities against the coefficient trial. The [refined modal calculation](chevron_screen.py.md) returns absolute axial force (kN), piston travel (mm after conversion), speed (m/s) and device work (kJ). These are separate extrema. Each of the 80 device records across M2, M4 and M6 must have 48 histories.

In `Layouts_Study/Common/<model>`, use **Schedule.csv** for the endpoints, parameters and per-leg bounds, **Devices.csv** for all case peaks, and **Apex.csv** for simultaneous signed actions. **Demands.json** identifies the inputs and output digests. Positive axial force is tension. At each output time, sum the two axial forces multiplied by their respective unit vectors from the beam midpoint toward the feet. Save the full vector at the maximum absolute vertical component and separately at the maximum horizontal resultant. [Tests](../../tests/test_inverted_design.py) cover sign changes and both axes.

The maximum sampled absolute vertical actions across all properties and events were 641.24 kN in M2, 622.18 kN in M4 and 628.61 kN in M6. These are damper actions only. Peaks between record samples can be missed. The [local connection checks](inverted_review.py.md) cover only one M6 bay. Determine simultaneous gravity, frame, slab and damper demands at each connection before design use.
