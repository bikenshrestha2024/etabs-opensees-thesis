# 2026-12-05 L094 Kolozvari et al. 2019: register consumer in the source-purity ledger

Model: UNKNOWN (not observed).

READ-FIRST CONTRACT: checked (AGENTS.md, READ_FIRST_PHYSICAL_MODEL_CONTRACT.md, etabs-opensees-read-first SKILL.md, LITERATURE_VALUES_AND_NLTHA.md read before editing). 32 physical supports + 44 shear-wall mesh points; gravity 1.0D+1.0L; NBC 105:2025 Table 5-1 seismic weight. Wall card unchanged (PEER 2015/12 single source).

Source: supplied PDF c52e85a4-kolozvari2019.pdf (27 pages, Bull. Earthquake Eng. 17, 6391-6417). Re-read in the text: Section 5.2.1 (a2 = 0.15, 0.0015 for RW2 and TW2), 5.2.2 (ft = 0.31 sqrt(f'c), et = 0.00008, post-peak slope 0.05 Ec, Concrete02), 5.2.3 (eta 1.0 and alpha 0.01 slender, 0.35 and 0.001 squat), 5.3 (norm tolerance 1e-5, initial stiffness after 100 iterations), Section 3.1 (aspect ratio 1.0). All 11 registered values match. The paper also says it calibrates the post-peak concrete slope to Saatcioglu and Razvi (1992) (L075).

Changed
- `components/nonlinear_time_history/source_purity.py`: new `wall_card_vs_kolozvari2019` (register pairs PEER card against L094); `assess` builds its existing note from it. OUTPUT IDENTICAL: proven by comparing the full `assess` JSON of two bases before and after (cmp: identical) and by a test that checks the old note literal with ==.
- `tests/test_kolozvari_2019_l094_consumer_20261205.py` (5).
- Guide section, index note, regenerated maps.

Status: no default or card changed; L094 values still not applied (documented FSAM nu 0.8 against 1.0 and a2 0.0015 against 0.15 differences kept, DIFFERS_DOCUMENTED in the register builder). No NLTHA or native acceptance claimed.
