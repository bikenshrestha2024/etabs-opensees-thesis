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
