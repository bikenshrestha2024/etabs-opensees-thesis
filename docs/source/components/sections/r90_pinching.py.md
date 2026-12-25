# Pinching fit to two published tests

[Source](../../../../components/sections/r90_pinching.py) · [Pinching of the coupling beam hinge](coupling_beam_hinge.py.md#pinching) · [Method, source and limits](../../../validation/R90_HISTORY_LINKS.md#cyclic-fit-for-a-research-sensitivity)

Finds the two pinching values of the choice `D80_FIT` from the cyclic tests D80-1.5 and D80-2.5 of Godínez et al. (2026), [doi:10.14359/51751791](https://doi.org/10.14359/51751791).

```powershell
python -m components.sections.r90_pinching "<folder with the two test files>"
```

- `trace` reads one test and checks its SHA-256 and the order of the cycles.
- `prediction` drives the hinge through the same movement and returns the error of force and energy.
- `fit` uses the cycles up to 3% rotation of D80-1.5. The larger cycles and the second specimen are checks.

`D80_FIT` is a sensitivity choice. The default of the building runs stays `TESTED` ([Koh et al. 2017](coupling_beam_hinge.py.md#pinching)).
