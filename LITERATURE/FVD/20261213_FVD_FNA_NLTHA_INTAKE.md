# FVD / FNA / NLTHA — 2026-12-13 source intake

Baseline `d4a9b16d6be83f1e7ac4614e5ea43ab414b17992`. 20 original PDFs, 326 physical PDF pages, all 20 local copies matched Drive SHA-256; private copy details not published. Six existing IDs L017, L024, L033, L035, L092, L172 retained. Fourteen additional source identities allocated on this branch, L190-L203. Publication metadata compared with publisher/institutional records; no Crossref API check is claimed. Partial source reading only.

| ID | Locator | Application and restriction |
|---|---|---|
| L190 | Section 2, pp. 2-5 | Nonlinear core and outrigger energy comparison; planar prototype, no direct project transfer. |
| L191 | pp. 04018091-2 to -4, Eq. 1 | 3D OpenSees tall steel retrofit comparison; pure dashpot formulation is not proof of finite-stiffness Maxwell equivalence. |
| L192 | pp. 1624-1628, Eqs. 1-14 | Pure dashpot force and harmonic energy; compare equal-energy coefficients at declared amplitude and frequency. |
| L193 | p. 271, Fig. 1, Tables 1-2 | Alternative inertial device; not an ordinary FVD. Planar model of side-core building. |
| L194 | Sections 2-4 | 40-storey steel benchmark; relief-valve oil damper is distinct from power-law FVD. |
| L195 | Abstract; Section 2, Eqs. 1-2 | Direct-integration comparison of steel frames and contrasting Turkish site classes; not NBC site-class equivalence. |
| L196 | pp. 524-526, Eqs. 19-23, Table 1 | Coupled modal solution for linear nonproportional damping; cannot assert nonlinear convergence from linear proof. |
| L197 | pp. 21-23, Tables 1-2, Eqs. 1-3 | Load-dependent Ritz generation and Galerkin projection; numerical example is not a universal speed or accuracy guarantee. |
| L198 | pp. 579-584, Figs. 1-5 | One-storey edge displacement and rotation approximations; reference only for 25-storey model. |
| L199 | pp. 97-99, Eqs. 1-8 | Approximate three-coordinate modal equations; coupled reduced solver must evaluate force from total reconstructed device motion, not superpose independent nonlinear responses. |
| L200 | pp. 597-599, Eqs. 1-4, 11 | Finite-series-stiffness Maxwell law; harmonic Kelvin equivalence is frequency-specific. |
| L201 | pp. 215-218, Section 2, Figs. 1-2 | SAP2000/OpenSees comparison and equal-energy comparison basis; published curves not reproduced. |
| L202 | pp. 484-487, Eqs. 7-11, 21-27 | Force analogy/state-space energy method; distinct from CSI FNA and existing native direct integration. |
| L203 | PDF pp. 2-4, Fig. 3, Table 2 | Measured assembly versus damper-only stiffness; cross-reference L092 and retain source-specific test data. |
| L017 | Secs. 2.1-2.2, Eq. 2 | Planar 60-storey OpenSees Maxwell benchmark; no transfer of prototype settings. |
| L024 | Secs. 2-3, Figs. 1-3 | Eight-storey SAP2000 comparison; incomplete shaking-table input history. |
| L033 | pp. 1435-1437, Eqs. 1-11 | Linear rotational damper benchmark with rigid outrigger and neglected column axial compliance. |
| L035 | Eq. 10, Sec. 4 | Inherent modal damping; do not double count FVD dissipation. |
| L092 | Eqs. 6-10, Fig. 3, Sec. 4, Table 1 | Maxwell assembly compliance and adaptive integration; existing register and device tests retained. |
| L172 | Secs. 2.1-2.4, Eqs. 1-5 | Planar double-outrigger energy comparison with linear FVD. |

## Engineering application

Use existing `components/sections/devices.py`, `components/sections/fvd_maxwell_chalarca2022.py`, canonical verified values and `11_NATIVE_DEVICE_BENCHMARK.py` rather than redefining the native FVD. L203 Table 2 and L092 Table 1 refer to related E-Defense specimens and are not independent validation datasets. Distinguish internal stiffness from assembled stiffness; never count explicitly modeled brace stiffness twice. Maxwell work equals spring-energy change plus irreversible dashpot dissipation. The reduced-order candidate must retain device-force coupling and use the total axial velocity, not independent modal nonlinear forces. L199 is an approximate method, L196 is linear, and L197 does not establish exact CSI algorithm equivalence. The 32 physical supports and 44 mesh-transfer nodes remain unchanged; full gravity and NBC seismic mass remain distinct. No new project parameters, acceptance overrides, model changes or native solver claims.

## Remaining verification

Open PRs #667, #665, #663 and #659 overlap master index/generated lists; this isolated branch requires reconciliation against refreshed main. The pending lists append the 14 partial records using the existing offline schema; regenerate with the actual repository tool and run CI before merge. Full visual equation/figure verification, source-specific experiments, native ETABS/OpenSees and complete project NLTHA remain unverified. No original restricted PDF, private path, Drive identifier or checksum published.
