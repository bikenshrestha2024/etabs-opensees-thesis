# Detailed M5 interval checks

[Reader](../../../../../docs/validation/20261230_OUTRIGGER_BEAMS/brace21_checks.py) · [Review 49](../../../../../docs/validation/20261230_REVIEW49/Compare/compare49.py) · [Studio](../../../components/ui/trial_gorkha.py.md)

Studio runs this read-only script in its own process after a completion receipt arrives. Arguments are the outputs directory and the completed M5 interval folder. The program checks model, job, bars, header map, duration, energy, solver tolerance, channels, native envelope files and signed wall cuts. It rejects a misidentified interval or incomplete inventory. It returns JSON on stdout and leaves the solver and control files alone.

Each check uses the same member definitions as the archived M5 comparison. The 28 drift, frame, wall strain, coupling and brace checks use the actual recorded model, reinforcement and member identities. The five signed checks use the accepted integration steps at 375 cuts and 50 storey directions. They cover whole-pier shear, plate shear, simultaneous plate interaction, net concrete shear stress and storey shear. They keep screens and comparison references separate. The input files supply the brace design forces for each installed tube.

The output groups beam segments by physical member within a storey and reports the largest ratio for each check. It retains individual wall panels and cut elevations. The Kocaeli XY and YX cases are available to verify the reader against completed records. Only the matched Gorkha XY plan appears in the Studio comparison tab.
