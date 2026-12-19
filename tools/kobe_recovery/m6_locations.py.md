# Rejection locations

Run `python m6_locations.py M6_Edge_Kobe` or pass `M6_Edge_Kobe/Load_Path/SharedPair` once both histories have started. The routine checks exact geometry, case, demand, element maps and restraint membership. The journal must agree with the native scan on attempt number, free equation count, return code and clock. See `Load_Path/Rejections.csv` for the largest channel and `Corrections.csv` for all available ranks. Position uses the original global coordinates. The quantity is a signed final trial correction in m or rad. Rotations and translations have different units. A repeated leading location is a diagnostic clue. It does not identify a component capacity or prove instability.

For each rejected target the next accepted time and the later recovery flag are independent. A smaller accepted step may stop short of the original target. The GUI refreshes both tables during progress.
