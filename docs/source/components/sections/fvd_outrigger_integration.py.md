# fvd_outrigger_integration.py

[REF L017 Malik and Kolay 2023 doi:10.1002/tal.2003 Eqs. 1, 4, 5, 7, conclusion 3] [REF L010 Korkmaz and Kircil 2026 doi:10.3390/buildings16040711]

Sizes diagonal X-brace FVDs at the outrigger perimeter-column bays (storeys 3 and 25 by default) from an assembled ETABS-to-OpenSees export folder, read-only. Writes a NEW inactive element-override proposal (`active=False`, `weight_reviewed=False`) and a sizing report; never touches `OpenSees_Element_Overrides_V125.json`. Cd stays `None` until a damper velocity amplitude from a linear (alpha = 1) run is supplied.

| Function | Purpose |
|---|---|
| `diagonal_cosine_to_vertical(dx, dy, dz)` | cos(phi) of a brace axis to the vertical |
| `diagonal_cd(C_v, alpha, cos_phi, n)` | per-diagonal Cd so n diagonals give vertical C_v: Cd = C_v / (n cos^(1+alpha)) |
| `diagonal_k(K_v, cos_phi, n)` | per-diagonal K = K_v / (n cos^2) |
| `core_inertia_from_mesh(...)` | gross wall-mesh I about the vertical centroid axis |
| `build(...)` / `write_new(...)` / `main()` | compute report + proposal; write to a new folder only |

Limitations: rigid-outrigger kinematics; gross core I; rho_c reading UNVERIFIED; storeys 3 and 25 lie outside the paper's optimum eta 0.6-0.9. SOFTWARE_ONLY: no native run, no engineering acceptance. Proposed outputs live in `engineering/proposals/fvd_outrigger_malik2023/`.

**Single-source NBC factors (2026-12-19).** The NBC 105:2025 factors this module uses (Table 5-1 seismic weight, §3.6 lambda, §3.6.2 orthogonal 0.3 and Table 3-1, as applicable) are imported from [components/nbc105/constants.py](../../../../components/nbc105/constants.py) instead of being typed here; public names, keys and values are unchanged. Printed-page locators: [CODE_VALUE_LOCATORS.csv](../../../../engineering/registry/CODE_VALUE_LOCATORS.csv).

