# Verify the installed Newton tangent sequence

Run `python m6_newton_probe.py` as a separate process in the selected OpenSeesPy environment. The probe wipes its disposable domain between tests. It refuses a domain that already contains nodes or elements. Application code should never call it during an existing analysis.

The [Newton documentation](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/algorithm/Newton.html) describes version-dependent option spelling. A parser can also silently ignore an unknown option. Run the check against the actual executable. A spring with yield force 10, initial stiffness 100 and hardening ratio 0.2 takes loads of 20 then 40. The exact displacements are 0.6 then 1.6. The second increment on the yielded branch uses stiffness 20. Ordinary Newton takes a correction of 1 followed by a zero check. The initial stiffness gives 20/100 = 0.2, leaving 16/20 = 0.8, then a zero check. These were the measured correction sequences with the project’s OpenSeesPy 3.8.0. The opt-in driver refuses an incorrect sequence even when the final displacement is correct.

On the Linux CI binary, the documented spelling gave the ordinary sequence. When this happens, the probe repeats the test with the [legacy spelling](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/algorithm/Newton.html), `-intialThenCurrent`. The driver records the verified spelling and rejects an unverified sequence. Both spellings produced the expected corrections on the project’s Windows binary.

The probe checks algorithm behavior only. No material, time step or convergence parameter in a building run is calibrated by this test.
