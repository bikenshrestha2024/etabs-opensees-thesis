# Tests of the member peak times

[Test](../../../tests/test_member_windows.py) · [Source](../components/nonlinear_time_history/member_windows.py.md)

Without dampers the modes must follow the exact history. A damper must follow its force law with its brace in line and take energy out. Forces that act together, such as axial force and moment, are joined at the same instant before the peak is read. A mode that softens must stay linear below its bend, slow the building above it and aim at its earlier peak, and all softened modes must bend at the same storey drift. A trial starts from rest at its own sample and is compared with the full record by demand and by height. The solver must pull both ends of a damper leg towards each other, and a changed order of the frames must be refused. The command line must save every layout, run every case and keep finished files.
