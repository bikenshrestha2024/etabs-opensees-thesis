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

## L094 register consumer (2026-12-05)
`wall_card_vs_kolozvari2019()` returns the (PEER 2015/12 B.3 card, Kolozvari 2019) pairs for the FSAM shear-friction coefficient (0.8 against 1.0 for slender walls), the dowel coefficient alpha (0.01 in both) and SteelMPF a2 (0.0015 against 0.15; the paper uses 0.0015 only for RW2 and TW2), all read from the register (`peer_b3.*`, `kolozvari2019.*`; Sections 5.2.1 and 5.2.3 re-checked in the supplied PDF together with ft = 0.31 sqrt(f'c), et = 0.00008, tension slope 0.05 Ec and the 1e-5 displacement-norm tolerance of Section 5.3). `assess` builds the existing ledger note from it; the note text is character-identical to the former literal (`tests/test_kolozvari_2019_l094_consumer_20261205.py`). The wall card stays PEER 2015/12; no L094 value is applied, and the two sources are not mixed. `kolozvari2019.fsam.*_squat`, `concrete.*`, `solver.tolerance` and `min_aspect_ratio_baseline` stay register-only values (the squat-wall element is not used by the thesis building; Concrete02 is not the project wall concrete).

## Literature links (indexed)
The code in this module cites these indexed papers. A citation records provenance, not validation of this building.
- L031: J. B. Mander et al., *Theoretical stress-strain model for confined concrete*, doi:10.1061/(ASCE)0733-9445(1988)114:8(1804). Read; see `LITERATURE/MASTER_LITERATURE_INDEX.csv` and `docs/validation/LITERATURE_CODE_MAP.csv`.
