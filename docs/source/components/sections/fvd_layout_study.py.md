# fvd_layout_study.py — FVD layouts and their sizing from one device set

[REF L010 Korkmaz and Kircil 2026 doi:10.3390/buildings16040711] [REF L158 De Domenico and Hajirasouliha 2021 doi:10.1007/s10518-021-01152-7]

[`fvd_layout_study.py`](../../../../components/sections/fvd_layout_study.py) lists the damper layouts of an
assembled export, sizes them from one common device set, and writes inactive override files. It runs no solver.

## Layouts

A layout is one export plus a set of brace roles and a direction.

| Family | How it varies | Source of the roles or levels |
|---|---|---|
| Height | One export per damped outrigger storey (3 to 23), built with the existing [outrigger layout builder](../model/outrigger_layout.py.md) | `input_identity.outrigger_storeys` |
| Brace roles | `CO`, `CO_BT`, `CO_CT`, `CO_BT_CT` | `brace_lot_plan.classify_model_brace_roles` (CO: one end on a wall joint; BT: between columns; CT: in the roof band) |
| Direction | `X`, `Y`, `XY` | Plan direction of each diagonal. Diagonals that are skewed in plan are left out. |

A layout is skipped, with the reason recorded, when a role it needs has no diagonal in that direction, or when one of
its braces is split into several solver segments (those need per-segment review, as in `device_recording`). Layout
names look like `S13_CO_BT_XY`.

## Device set

`device_set(folder)` reads the sized lot's override file with `device_recording.active_device_catalog`, inactive
assignments included. It resolves every device to its assembled frame and end nodes. For each direction the set
must hold one (K, Cd, alpha), and alpha must be the same in X and Y. The user chose the staged Storey 13
exterior-diagonal lot; see [its note](../../../../engineering/proposals/fvd_storey13_exterior_diagonals/README.md).
Its values are not repeated here. They are read from your staged case folder each time.

## Sizing bases

Both bases are computed for every layout.

| Basis | Cd per device | K per device | What changes between layouts |
|---|---|---|---|
| `SAME_DEVICE` | the device set's Cd for that direction | the device set's K | position **and** amount of damping (count follows the layout) |
| `EQUAL_TOTAL` | `H_ref / Σ cos^(1+α) θ_j` over the layout's diagonals in that direction | K_ref · Cd / Cd_ref | position only |

`H_ref = Σ Cd cos^(1+α) θ` over the device set in that direction. θ is the diagonal's angle to the horizontal. The
`cos^(1+α)` projection of a diagonal damper's coefficient onto the horizontal is the one already used in
`fvd_outrigger_integration.diagonal_cd`, from L010.

Limitation: `EQUAL_TOTAL` keeps the device set's ratio ρ = K / Cd. The device set's K came from the L158 series rule
K = ρ Cd (Eq. 15, `modelling_validation_literature.l158_rho`), where ρ depends on Cd, the brace stiffness and the
amplitude. ρ is not re-solved per layout.

A literally equal device count across role sets is not possible, because the CO, BT and CT sets have different
numbers of braces. `SAME_DEVICE` therefore keeps the device itself equal and reports the count.

## Override files

`overrides()` writes one file per layout and basis, keyed `FRAME:<object>`, with `active: false`. Every parameter
set has `weight_reviewed: false`, so `mapping_audit.validate_device` refuses activation until a named reviewer
signs it. Each citation carries `FVD_LAYOUT_STUDY:<run id>`. `study_entry()` turns the file into a run of the
existing [fvd_study](fvd_study.py.md) ledger, so `check-lot` (one lot per run folder, expected device count) works
unchanged.

Research layout study only: not a calibration, a device qualification, a capacity or stroke check, or NBC 105:2025
acceptance.
