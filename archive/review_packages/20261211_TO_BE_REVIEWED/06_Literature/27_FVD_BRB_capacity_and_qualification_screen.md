# FVD capacity, stroke, temperature, fatigue and BRB qualification: literature screen (2026-12-11)

Scope: what the repo's own literature can say. Nothing here is a qualification or an acceptance. Tool: [`tools/fvd_brb_capacity_check.py`](../../tools/fvd_brb_capacity_check.py), test `tests/test_fvd_brb_capacity_check.py`, output [`20261211_FVD_CAPACITY_ENVELOPE_SCREEN.json`](../../docs/validation/20261211_FVD_CAPACITY_ENVELOPE_SCREEN.json).

| Item | Source in repo | Result |
|---|---|---|
| FVD rated force | L010 Korkmaz & Kirçil 2026, Table 4: 100 / 250 / 500 / 750 kN | Largest catalogue device 750 kN. |
| FVD stroke | same table: 7.6 / 7.6 / 10.2 / 10.2 cm | Largest stroke 10.2 cm. The 0.5 s run peaks at 0.19 mm, far inside, but the strong motion was never reached (both 0-10 s runs failed at ~2.5 s), so stroke demand is UNKNOWN. |
| Force demand of the screened Cd | Tan 2014 Cd (659,000-735,000 kN s/m per diagonal), law F = Cd v | **73 MN at 0.1 m/s, 14.7 MN at 0.02 m/s**: 20 to 98 catalogue 750 kN devices in parallel per diagonal. The screened optimum is not buildable with catalogue devices. |
| FVD temperature effect | none in repo | MISSING. Needs the vendor prototype-test report (ASCE 7 Chapter 18 or EN 15129 route; text not opened). Not defaulted. |
| FVD fatigue and wear life | none for FVD in repo | MISSING, same reason. L012 and L054 are BRB fatigue, not FVD, and are not to be transferred. |
| BRB qualification | L012 Guerrero Bobadilla, L054 Aguaguiña 2019: AISC 341 minimum cumulative inelastic deformation 200 x dby, mu_max 20-25 quoted for MCE | Metric function `brb_metrics` added. It needs the thesis BRB's own yield deformation dby and yielding length ratio (not in repo). The 112 braces in the model are SHS steel braces (Fe345), not BRBs. |

## What follows for the thesis
- Quote the screened Cd as the theoretical optimum of the published procedure, not a device. For a buildable case use the literature's bracket: nonlinear alpha = 0.3 devices from Table 4 (C = 150 / 369 / 738 / 981 kN (s/m)^0.3) in parallel, as a separate sensitivity lot. Not generated here because alpha 0.3 changes the damper law and needs your choice of device and count.
- Fatigue and temperature need real vendor data. Until then they are listed as open, with no default value.
