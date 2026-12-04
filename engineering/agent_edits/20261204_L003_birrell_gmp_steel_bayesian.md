# 2026-12-04 L003 Birrell et al. 2021 (Bayesian parameter and joint probability distribution of the Giuffre-Menegotto-Pinto / Steel02 reinforcing-steel model)

Model label: UNKNOWN (not observed).

Preflight: AGENTS.md, READ_FIRST_PHYSICAL_MODEL_CONTRACT.md, LITERATURE_VALUES_AND_NLTHA.md and the read-first skill were read before editing; no physical-model, support, gravity or seismic-mass logic touched (32 supports + 44 mesh points, 1.0D+1.0L and NBC 105:2025 Table 5-1 unchanged; 8 records = 6 near + 2 far, Soil C, record selection untouched).

Audit before editing: L003 had no key, module, test or doc; only the index row, the remaining list and the code map (UNIMPLEMENTED) mentioned it. No grep hit for FEMA P-695 or joint ground-motion probability code existed to extend: the paper is about reinforcing steel and has no ground-motion content. Neighbouring steel sources (`carreno.*` L091, `uriz2008.*`, `karamanci2014.*`, `guerrero2025.steel02.*`) were left untouched.

Read: all 14 pages (text layer plus every page as an image; typeset Eqs. 2, 7, 8, the Table 9 matrix and the Fig. 6 and Fig. 9 coefficients checked or zoomed on the image). Crossref title, first author, 2021-05, volume 90 and article 102062 matched.

Changed: registered 948 `birrell2021.*` keys (L003) in `verified_source_values.py` (DIRECT_PUBLISHED, DIGITIZED, DERIVED_FROM_PUBLISHED, 8 DOCUMENTED_DISCREPANCY); new reference-only module `components/sections/birrell_2021_gmp_steel.py` (Eqs. 2-10 as functions, Sobol/Janon, Vats minimum ESS, MVN covariance and sampling of the Table 9 distribution) with guide and 51 tests; index row L003 marked READ_IN_FULL; registers, code map and remaining list regenerated; sections README entry added.

Recorded discrepancies: Table 5 row 5 labelled cR1 but is cR2; Table 9 E 206 under an MPa header (206 GPa); text b - a3 moderate correlation vs matrix 0; text uncorrelated ranges 10.6-18.2 / 19.2 vs Table 12 10.5-17.5 / 19.1; Tables 10/11 ABC and NABC columns vs Table 12 (36 rows disagree); Sec. 5.1 lists R0 as lognormal-prior parameter while it is fixed at 20; a1/a3 prior c.o.v. 375 / 500 percent vs bounds; Fig. 9 sample correlations vs matrix (noise).

Applicability: REFERENCE_ONLY. US ASTM A615/A706 Grade 60 machined-coupon posterior, not Fe500/Fe500D, not applied to any Steel02 card or the building model; the thesis NLTHA is deterministic and samples no steel parameters; the paper has no ground-motion or record-selection content. No production module imports the new module (tested), `steel02_carreno_reference` cards unchanged. No native ETABS-OpenSees or NLTHA run was made and no engineering acceptance is claimed.
