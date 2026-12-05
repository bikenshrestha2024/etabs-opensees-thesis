# 2026-12-05 full inventory review — bounded iteration

Baseline `a749f9ea376601cab9673d1f51405999e9f2c134`. 104 indexed source identities, not 104 confirmed accessible PDFs. At baseline the existing classifier recorded 37 full reads and 67 pending; 67 source IDs cited in code, two tests only, 35 without detected code/test citation. Historical reading claims are not independently established by this metadata audit.

## Original full-text review

| Source | PDF pages | Recovered original SHA-256 | Use |
|---|---:|---|---|
| L028 McKenna (2011), DOI 10.1109/MCSE.2011.66 | 9 | a2e8b7b06a752ef50e9357c2297c98115159cec4577d2600c7ab73f5f993f386 | Full text read; eight figures inspected qualitatively at overview scale; exact batch-4 converter hash match. |
| L037 Wilkinson et al. (2016), DOI 10.1038/sdata.2016.18 | 9 | cdddd9f4808f7e3e1f013139c3915ef4d7cdccb008fa947ef5f72b4c7b6ffde7 | Full text read, Box 2 principles and examples reviewed. |

L028 describes modular FEM objects and analysis configuration (pp. 61–62), parallel solution of large models versus independent scenario sweeps (pp. 62–64), and distributed workflows (pp. 64–65). Preserve case identity, solver and analysis settings; schedule independent M0–M6 record cases separately from within-case solver changes. Historical processor timings are not thesis performance evidence. L037 Box 2 (p. 4) and pp. 5–7 motivate persistent source IDs, discoverable metadata, controlled access, interoperability, license and provenance. The existing audit now offers an optional inventory-wide JSON join, hashes the input registers, and rejects inconsistent reading projection. No physical constants added from either source. Existing DOI cache has title matches; no fresh Crossref or referenced bibliography verification claimed. Existing components/src/test citation scan excludes tools: no artificial citations added to unrelated structural code. Two new genuine full-text reviews reduce the recorded pending list to 65; the existing classifier was reused, not replaced.

## L104 original amendment integration

Original recovered IS 13920:2016 Amendment 2, November 2020, p. 1 (PDF p. 31) visually checked. Recovered SHA-256 89535cebd2bd929a44f438c7d8d144be714b3c6daed42d4efdfa724c8c567bcb differs from converter input. Cl. 5.3.1 supplies minimum elongation, inclusive ultimate-to-0.2%-proof stress ratio and three allowed nominal minimum proof stress grades. Six values added to canonical registry; one opt-in screen checks these limits and consistency of measured proof stress with declared grade. IS 1786 conformity and project approval remain separate. No full base-standard review or constitutive strain inference claimed.

## Acceptance

Candidate numerical rows: 5422. Original files for every remaining source and exhaustive equation/figure checks not available or completed. 32 physical supports + 44 mesh points, full 1D+1L gravity and NBC 105:2025 Table 5-1 seismic weight preserved. No physical model, material card, load, solver or acceptance criterion changed. No native EDB/workbook or full solver run. New regression tests added; full generator and fresh CI verification pending. No private PDF bytes or watermark metadata published.

## Merged CI and additional original L011 review

PR #465 merged at `77dc8042921fc813d41401aeb967fe6c281b0d65` following 5/5 successful candidate workflows. Headless run 47511454728: 3827 passed, 0 failed, 13 skipped, 2397 subtests passed. The 104-source inventory audit and six amended seismic steel reference rows are in main; 5422 canonical numerical values.

Original L011 (Özkaya and Gürbüz, 2026, DOI 10.1007/s10518-026-02428-6) recovered as 31 pages, 4275951 bytes, SHA-256 `461f330c7fb975c5328f032de1170eed022e72fd639fe0ee8279317b119ac0c0` (exact converter match). Primary text and bibliography pages reviewed; Figures 1–13 inspected at overview scale, no plot digitization; Tables 6, 7 and 9 previously reconciled against the existing benchmark accessor. Existing 38 registered values and M0–M6 opt-in literature context retained; no duplicated values.

### Transfer restrictions established from the original paper

- Sections 2–3.3: the reference building is an irregular composite high-rise with FNA, elastic primary components and nonlinear Maxwell links. The spectrum-matched EW input is repeated in X and Y because the authors report an NS sensor issue. It is not an independent orthogonal ground-motion pair. The study uses 2.5% inherent modal damping, not a project-specific recommendation.
- Section 3.4: supplementary direct integration was limited to ESS6 and a partial simulation (11.29 s elapsed, including 5.00 s gravity ramp and 6.29 s earthquake motion). This does not qualify complete records, all placements, residual drift, cumulative damage, or the thesis building. Keep the thesis full-duration and registered-pair acceptance gates.
- Table 8: values are explicitly presented as Max/Min rows. Separate response maxima cannot be treated as a simultaneous energy balance; no unobserved time histories reconstructed. Table 9 gives the source absolute peak response metrics for the existing comparator. Its drift reductions use published rounding; the ESS6 drift reduction in Table 9 is 29.9%, distinct from the broader 40–50% statement in Sec. 4.4. Preserve the absolute targets and recomputed ratios rather than asserting the larger figure for ESS6. Sections 4.2–4.5 and Figure 10 use device count as a cost proxy, not actual installed cost. Placement can improve drift, shear or overturning differently. Section 5 explicitly limits generalization to the single motion and recommends a suite/IDA. These results are comparison evidence only and do not establish an optimal project outrigger design.
- Existing source-specific device constitutive values and placement benchmarks remain unchanged. No automatic substitution of modal damping, steel or concrete properties, damper count, solver, or gravity initialization.

L011 source text is now recorded as fully read. Total recorded full-text entries 40/104, pending 64/104. This is not exhaustive review of all sources, and the citation-map classifications still measure code/test citations only. Fresh CI for this metadata-only follow-up is required. No native analysis executed.

## 2026-12-05 original-source reconciliation follow-up

Pinned baseline `af46265583d54845c47682743b461e7b7eaecb56` (rebased after concurrent Module 18 merge, which did not change the five literature paths). Read-first contract checked: 32 physical supports + 44 wall mesh points; full 1D+1L including assigned roof live; NBC 105:2025 Table 5-1 seismic weight separate. Native source EDB/workbook and solver unavailable; no physical changes. Existing source IDs and registry values retained.

Five original Library PDFs recovered and independently hashed:

| Source | Pages | Bytes | SHA-256 | Review scope |
|---|---:|---:|---|---|
| L052 | 10 | 1215179 | 1b696609488b90175c94270a87dffabdd7133604aa9c22074b1c470ce1466ec0 | Full text pp. 1–10, all page images at overview scale; historical inventory prefix matches |
| L045 | 12 | 1089008 | 608e22225f2a14d01e82c449b3978b5be969f9803f2f420049802c57b18b4e07 | First page identity; exact existing full digest; prior targeted reading status unchanged |
| L059 | 12 | 3613825 | ba46c287caeb279032bf2f12ac6cb1de4e9570c698376c87ece91e0d04fa07a9 | First page title and DOI; dataset not independently requalified |
| L089 | 10 | 1246397 | a87846fe633fb9a04a22897c3f9f93a373ed3c6f89754ff197e5920d8034751a | First page title and DOI; no fresh full-read status claim |
| L055 | 12 | 456449 | 5f95274d95913d2533efd62feaa317f77dee226ae7bb57caab6e6acfc6e14a25 | First page confirms companion Data in Brief article, not parent L054; historical inventory prefix matches |

### Inventory and applicability corrections

The dated uploaded-PDF inventory had four rows with prefix c330b7401053, two unmatched and two assigned to L043 by filename. Prior batch 3 and batch 4 establish the converted report identity as L006 (PEER 2015/12) with converter-reported full digest c330b74010537c15dbf0d2feea667049f257315927a8e441924b246d31c2a152. Corrected all four rows to L006; original bytes not independently recovered here, so this remains a report/converter-supported crosswalk, not a new full-digest verification. The L043 journal article remains a distinct publication. The L055 companion dataset's first page prints the L054 parent DOI explicitly; the previous DOI-in-text selection was wrong. Corrected that one row to L055. No filenames, historical digest prefixes, page counts or duplicate_of references removed. The dated inventory is not a live reading-status register.

L052 replaces its earlier scope-only note after full text review. Sections 2–4 use discrete section databases, a cost objective including concrete, steel and formwork, and constraint penalties; Sec. 5 is a 20-storey planar reference example using equivalent static demands and elastic material fibers. Table 4 reports a small nonzero constraint violation, so its optimum is not an unconditional feasible reference. Eq. 2 as printed appears to multiply the two middle reinforcement terms; do not copy it as an executable cost equation without checking the intended addition and dimensions. The 25% frame-only criterion, ACI/ASCE load combinations, historical unit prices, specimen dimensions and drift limit are not transferable to the NBC project. No new material values, code thresholds, cost estimates or physics adopted; no independent numerical reproduction of the optimizer or detailed figure digitization. Existing Crossref title check retained; no fresh network metadata verification claimed.

Candidate recorded full-text coverage: 41/104; remaining 63/104. Five file-row identity corrections, no new bibliographic IDs or numerical values. Deterministic checks in the connector verified the 104 unique master IDs, exact one-row pending removal in each projection, unchanged inventory row count and original filename/hash/page/text/duplicate fields, and all assigned IDs present in the master. Fresh repository generator checks and CI remain required. Native component and full-building validation NOT RUN. No private PDF bytes or watermark metadata published.

## 2026-12-05 BRB and conventional brace source review

Baseline `8323e45c5f4b5926b45c55765617a4cb855db172`, PR #467 merged following five successful CI workflows (headless 3828 passed, 13 skipped, 2403 subtests passed; run 47512726088). Read-first contract preserved: 32 physical supports + 44 mesh joints, full 1D+1L including assigned roof live, separate NBC Table 5-1 seismic weight. No physical model or acceptance gate altered.

- L059 original 12-page PDF, exact prior SHA-256 ba46c287caeb279032bf2f12ac6cb1de4e9570c698376c87ece91e0d04fa07a9. Reviewed text and eight figures at overview scale. Sections 2–4: six one-third-scale stainless-core specimens but three workbook history types; nominal 12 mm, 1320 mm total core length, 660 mm reduced segment, test rate 0.25 mm/s. Paper text p.2 and Fig.1 identify Sh transition/reduced areas 113/50 mm2; previous audited worksheet reverses these. Eq.1 reports 80.5 mm2 tensile area (FE idealized diameter 10 mm); retain different meanings rather than force equality. Eqs.2–3 engineering-to-true stress/strain, combined hardening C1=6.5 GPa and gamma1=90, Table 1 ABAQUS CDP settings and explicit time/mass scaling are specific to that solver/specimen, not a Steel02 or building model. P.9 explicitly limits FE replay to one cycle and reports 218/267 Delta_by for threaded/shaved specimens, not a project acceptance result. Retain earlier measured audit and limitations; no fresh workbook or native replay.
- L089 original 10-page ASCE article, exact prior SHA-256 a87846fe633fb9a04a22897c3f9f93a373ed3c6f89754ff197e5920d8034751a. Rechecked analytical model, Figs. 1–14 at overview scale, mesh/camber and compact/noncompact limits. Conclusions p.628: two elements, 0.05–0.1% camber, three integration points and 10–15 layers (3–5 flange layers) for this class of global response; pin-fixed local curvature in Fig.6 needs much finer discretization. No local wall buckling or fracture qualification from a section-shape-preserving fiber model. Existing L053 report registry values are not relabeled L089; retain source purity, no new defaults.

The existing read-only Karzad workbook audit now reports signed-peak magnitude differences separately in compression and tension for full measured threaded history versus published FE. Missing signs are null, not zero; empty/nonfinite histories rejected. This is a comparison, not time-aligned validation or a native replay. No new published numerical parameter rows, no duplicated register. Five targeted tests were red (missing helper) then green in an isolated harness containing the fetched numeric/work helper excerpt and identical new pure helper; full repository import, workbook integration and fresh CI still pending. Candidate recorded reading coverage 43/104; pending 61. Full figure digitization and exhaustive bibliography verification not claimed. No original PDF or workbook redistributed.
