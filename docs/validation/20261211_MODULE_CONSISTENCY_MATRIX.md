# Cross-module consistency matrix

Review items only; nothing recomputed.

| Item | A | B | Status | Note |
|---|---|---|---|---|
| model SHA-256 | modal=e57279466f780998f61d5ba667a69a867e8077ac028f665a9148eb80cc86a36d | MRSM=e57279466f780998f61d5ba667a69a867e8077ac028f665a9148eb80cc86a36d | CONSISTENT |  |
| support case | modal=PHYSICAL_32 | MRSM=PHYSICAL_32 | CONSISTENT |  |
| seismic mass policy | modal=SOURCE_DISTRIBUTED | MRSM=SOURCE_DISTRIBUTED | CONSISTENT |  |
| gravity profile | modal=SEISMIC_SOURCE | MRSM=SEISMIC_SOURCE | CONSISTENT |  |
| limit state | modal=ULS | MRSM=ULS | CONSISTENT |  |
| mass participation X % | modal=91.72979116347209 | MRSM=91.72979116347209 | CONSISTENT |  |
| reference ESM base shear kN | ESM=29849.61878824551 | MRSM reference=29849.61878824551 | CONSISTENT |  |
| MRSM scaled base shear = ESM | MRSM scaled=29849.618788245505 | ESM=29849.61878824551 | CONSISTENT | NBC 105 §7.5 scaling |
| ESM support case | ESM=PHYSICAL_32 | MRSM=PHYSICAL_32 | CONSISTENT |  |
| seismic weight vs full gravity | ESM Table 5-1 weight=284691.56 kN | gravity applied=286419.76 kN | DIFFERENT_BY_DESIGN | +1728.20 kN (+0.61 %): seismic weight (Table 5-1) is a different case from 1.0D+1.0L, plus fixed-node weight |
| gravity equilibrium | error=2.06e-09 % | tolerance=0.5 % | CONSISTENT | total reaction balance only; not native ETABS acceptance |
| period register | {"X": {"rayleigh": 1.7031298875501197, "empirical_amplified": 1.9812808850260906, "adopted": 1.7031298875501197, "modal_candidate": 1.704897972984139}, "Y": {"rayleigh": 2.4009996958491655, "empirical_amplified": 1.921979776706312, "adopted": 1.921979776706312, "modal_candidate": 2.4011983218718176}, "nonlinear_T1_s": 2.0054955397129306, "nonlinear_first_modes_s": [2.0054955397129306, 1.4289010655201466, 0.9983750723151648]} | stiffness basis modal: LEGACY_GROSS_SHELL | DIFFERENT_BY_BASIS | Linear modal (gross shell) and the nonlinear fibre model have different stiffness; compare only like with like. |

Flags: none
