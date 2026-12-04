# source_purity.py — implementation guide

**Source:** [components/nonlinear_time_history/source_purity.py](../../../../components/nonlinear_time_history/source_purity.py)
**Workstream:** 02 Materials. Added 2026-12-02.

## What it does

- **`assess(basis, ...)`** lists which literature source supplies each modelling component for the options a run selected: the wall panel (ConcreteCM, SteelMPF, FSAM, web reinforcement ratio), the frame concrete and rebar, the brace steel, and the FVD and BRB devices. It sets `mixed` when the wall or the frame draws on more than one source, for example the PEER 2015/12 wall card together with the OpenSees SteelMPF transition (`PUBLISHED_REFERENCE`), the EN 1992-1-1:2023 grade driver, Mander confinement or a user override.
- **`enforce(ledger)`** raises `ValueError` naming each mixed component when `OPENSEES_REQUIRE_SINGLE_SOURCE=1` (command-line flag `--require-single-source` on `direct_existing_model`). The default is off so existing runs are unchanged.
- `define_building_materials` writes the ledger to `Research_Material_Assignment_V161.json` under `source_purity` and prints one `[SOURCE PURITY]` line.
- The ledger only reads choices; it changes no value. The default `PEER_2015_12_SINGLE_SOURCE` basis passes with the wall and the frame both from PEER 2015/12.
- Kolozvari et al. 2019 (L094) values are in `verified_source_values` but are not applied: its FSAM `nu` 1.0 and SteelMPF `a2` 0.15 differ from the PEER card, and a run must not take one value from each paper.

## Tests

`tests/test_source_purity.py`.

## Literature links (indexed)
The code in this module cites these indexed papers. A citation records provenance, not validation of this building.
- L031: J. B. Mander et al., *Theoretical stress-strain model for confined concrete*, doi:10.1061/(ASCE)0733-9445(1988)114:8(1804). Read; see `LITERATURE/MASTER_LITERATURE_INDEX.csv` and `docs/validation/LITERATURE_CODE_MAP.csv`.
