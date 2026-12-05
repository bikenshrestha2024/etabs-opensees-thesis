# 2026-12-05 — second Markdown intake

Baseline: `fdd3820739f9be48dd6a50abd88c58bebaf3576c` (PR #445 merged; 5/5 CI workflows, 3726 tests passed, 11 skipped, 2370 subtests passed). 19 private exports inspected and fingerprinted; 18 publication files plus one historical status register; 476 page headings. Two explicit no-text pages occur in L009. These are Markdown exports, not original PDF images. Existing read statuses are not upgraded from page inventory or selected numerical checks.

## Source identity and engineering disposition

| Upload label | Canonical source | Page headings | Markdown SHA-256 | Use and limitations |
|---|---|---:|---|---|
| L025 | L025 | 24 | ce5b5ac1aa52bedaefb2b64630c58777631cf4c79aa606231022cf80109cc59e | Lin, Chen and Chung; DOI 10.1002/eqe.3831; new friction-device reference evaluator; not FVD calibration. |
| L013 | L013/R08 | 15 | c1089e5136b7552894dbd164ac9a5f34d953fe6038924ec58f1b9fe6a3ac8d4b | Cao; existing BRB eccentricity, specimen and constitutive relations; retain out-of-plane connection limitation. |
| L014 | L014/R11 | 11 | 5a805a752aa55414d30902a303a226f814abe7dd9ddb35e8a5190842e1a69797 | Ji; existing axial tension-shear formulas and low-aspect-ratio test reference; not project core transfer. |
| L009 | L009/R04 | 140 | 721288cf829cc6b8ab1f1e7812fee78584fdc28dbcaa324e13b8915591364fd1 | PEER 2024/11 Stokley and Lowes; two no-text pages; existing planar layered-shell calibration, separate from E-SFI. |
| L052 | L052 | 10 | 3f140b3b106f70af4cb5f859ec96614b43e2ed49b53869cb7d42af4104b4b3e6 | Kaveh and Zakian; cost-constrained dual-system optimizer; comparison methodology only, not NBC. |
| kolozvari2015 | UNINDEXED JOURNAL ARTICLE | 12 | 9d11abdcf996e3f7387fa1715dc80cca98e58c91f80be7b2c94b8397b5facda4 | Kolozvari, Tran, Orakcal and Wallace; DOI 10.1061/(ASCE)ST.1943-541X.0001083; distinct from L006 PEER report. Table 4 specimen-dependent dowel calibration; do not merge source identities. Catalog registration pending independent bibliographic verification. |
| L043 | L043 | 17 | 9f28d75ae66b6460b5dc42c7e29d27cbb454283b6c2ad9675140b33e39d3af70 | Existing 2018 SFI/FSAM specimen accessor; preserve PEER 2015/12 source distinction. |
| kolozvari2019 | L094 | 27 | b6322b74a8138b9429ff6c3d0db1e7a116c0eabff8c304f99ffd7979b7b5db94 | Existing squat/slender SFI calibration and source-purity comparison. |
| kolozvari2021 | L047 | 18 | c4fda6da234ea101da31b42bafc0447e8414fb5f0d6ee2d027cdd79f063d2120 | Duplicate publication of batch-1 L047; new Markdown fingerprint, no duplicate values. |
| literature_read_status | HISTORICAL REGISTER | 0 | f06367fc105c96e5b85a3c2613ab9a66425e737c291065f6360b505f0467e479 | Read, Not read, Required papers and Notes sheets; historical status, not a new paper or current validation. |
| L028 | L028 | 9 | d6b5e10dfad2e0730000fc906c829c2c0a2308fd08d3d732bf064d19d0b8fee0 | McKenna; OpenSees framework and reproducible architecture, not project validation. |
| L015 | L015/R12 | 34 | e3ec889a104a58b44e7eeedb84c9bf1ffe70250cc14496d93b1cdda955f9e3dc | Rezapour et al.; macro/micro frequency comparison added; existing opening topology gate remains geometry only. |
| L072 | L072 | 12 | e9b6a74e9eb4c977de43024eb8aa3e4c859f5a2c12104eef80c11afe7c59765a | Niroomandi et al.; bidirectional DIANA wall specimens, Table 2/3 values; 0.06 steel strain is an assumption. Eq. 2/3 OCR scrambled, do not register new coefficients without page-image review. |
| L057 | L057 | 21 | e52b7a02b46bd722eda97ea3b258fe293807daeb37ea8b5bc49bb17c66227449 | Yang; existing alpha and wind-design coefficient limit and optimization outputs; not seismic calibration. |
| L017 | L017 | 27 | c55e15b115bfd55373bd039a37841ce3faf117ec62f4d07181e4cf9de39edbe5 | Malik and Kolay; existing single-outrigger ranges/Maxwell/energy equivalence; 60-storey reference. |
| L016 | L016/R13 | 42 | f50a545cb083691046a9cfba8c7b1d46d6c5980a20bc1a52ca36d009ff07aad1 | Tura et al.; LFSAFE material constants registered; native multidirectional/torsional tests and implementation pending; not FSAM. |
| L011 | L011/R06 | 31 | 2c97daa08f224de247698902b3cf8ed5d8936df41d625a76ba1e353cd5b6aa0b | Ozkaya and Gurbuz; FVD catalog and CSS/ESS comparative targets, no transfer from 20-storey composite model/TBDY matched motion. |
| L058 | L058 | 17 | b21731691398d3c5e6d23f17a20cb27381e4e41334cb525dc17897f9b832ba42 | Saxena; existing device, cost, CERF/OEF helpers; distinct 300-m steel GB 50011 model. |
| L037 | L037 | 9 | b3a3dcf8d747e64db3e821f16e5e633f5cb96396d37979c4400b44aaef10c55f | Wilkinson et al.; FAIR workflow, machine-readable identifiers, source metadata and controlled access; not material calibration. |

## Canonical numerical integration

88 source-specific values from L011, L015, L016, L025 and L072 are registered in `components/sections/verified_source_values.py`. Values are REFERENCE_ONLY, with original units and source locators, and not assigned to production material cards. New `literature_parameter_sets.py` functions calculate friction slip force, recompute FVD placement reduction ratios from absolute targets, and compare wall-mode frequencies. Existing `family` exposes the LFSAFE and Niroomandi reference data. SI fractional-exponent damping coefficients have an explicit unit basis; use the exponent-aware `damping_coefficient` helper for conversion to mm/s. Percentage drift is converted once to a fraction. Preserve printed rounded reductions separately as comparison evidence; reductions from rounded raw values may differ. Source L015 Table 5 stiffness is not registered because the OCR/unit layout requires original images. L025 friction law is not a viscous law; L016 interlock coefficient is not FSAM nu; L072 assumed steel ultimate strain is not measured material capacity. The 2015 journal paper needs independent catalog intake; do not assign its values to PEER L006. No full-text copies committed.

## FAIR and solver evidence

L037 supports persistent source identifiers, machine-readable metadata, provenance, documented access restrictions and reuse conditions; L028 supports explicit analysis component interfaces and solver/version provenance. Maintain immutable source/model/result hashes, exact case identity, and explicit NOT_VERIFIED statuses. Neither paper validates a project model.

Preserved 32 physical supports + 44 wall mesh points, full 1D+1L including roof live as applicable, separate NBC 105:2025 Table 5-1 seismic weight, and all existing acceptance gates. Native EDB/workbook identity and Windows ETABS/OpenSees project run unavailable. No model defaults, loading, restraint, mesh, material or solver settings changed. New tests and incremental generated-map projections are candidates for CI; full generator execution and exact candidate CI are pending. Original figures, full equation review, project transfer, X-wall failure, six-component force equivalence, full-duration NLTHA and NBC acceptance remain NOT_VERIFIED.
