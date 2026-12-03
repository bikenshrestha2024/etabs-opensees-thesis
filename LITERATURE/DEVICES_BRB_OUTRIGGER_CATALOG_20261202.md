# Device, BRB and damped-outrigger literature catalog, 2026-12-02

Scope: the papers supplied as PDFs on 2026-12-01/02 for the FVD, BRB and damped-outrigger parts of the thesis (25-storey RC building, FVD/BRB outriggers, NBC 105:2025, OpenSeesPy NLTHA). Every entry below is taken from the text of the supplied PDF unless it says otherwise. 'Read' means the text was extracted and searched and the sections cited were read; it does not mean every page was reviewed. PDFs are private user copies and are not committed (see `CITATION_AND_PDF_POLICY.md`). Master metadata: `MASTER_LITERATURE_INDEX.csv`.

**Evidence rule.** A paper gives a formulation, a specimen or a numerical example. None of the values below is calibrated to, or validated for, the thesis building. Gate reached for every value: SOURCE_CHECKED. Parameter transfer needs a project decision recorded in `docs/validation/`.

## 1. Catalog

| Thesis ID | Register | Authors | Title | Venue | DOI | How read |
|---|---|---|---|---|---|---|
| L010 | R05 | Şenol Korkmaz; Murat Serdar Kirçil | A Procedure for the Estimation of the Supplemental Damping for Design and Retrofit of RC Buildings with FVDs | Buildings 16(4), 711, published 2026-02-09 | 10.3390/buildings16040711 | text searched (39 pp.); cited tables and sections read |
| L012 | R07 | Héctor Guerrero Bobadilla; Rodrigo E. Alva Bañuelos; Luis Iván Velasco Enriquez; Amador Terán Gilmore; Danny Arroyo Espinoza; Javer Humberto Vargas Ortiz; Edgar Tapia Hernández | Cumulative ductility and fatigue life of Buckling-Restrained Braces under severe seismic loading conditions: An experimental study | Soil Dynamics and Earthquake Engineering 199, 109700 (2025) | 10.1016/j.soildyn.2025.109700 | text searched (12 pp.); cited tables and sections read |
| L054 | new | Mario Aguaguiña; Ying Zhou; Yun Zhou | Loading protocols for qualification testing of BRBs considering global performance requirements | Engineering Structures 189, 440-457 (2019) | 10.1016/j.engstruct.2019.03.094 | text searched (18 pp.); cited tables and sections read |
| L055 | new | Mario Aguaguiña; Ying Zhou; Yun Zhou | Data supporting the development of loading protocols for seismic qualification of BRBs considering global performance requirements | Data in Brief 28, 104803 (online 2019-11-14) | 10.1016/j.dib.2019.104803 | text searched (12 pp.); cited tables and sections read |
| L053 | new | Patxi Uriz; Stephen A. Mahin | Toward Earthquake-Resistant Design of Concentrically Braced Steel-Frame Structures | PEER Report 2008/08, UC Berkeley (Nov 2008) | none found; record https://peer.berkeley.edu/node/1459 | text search of the 401-page PDF; Chapter 4 BRB modelling and Chapter 6 BRBF test passages read, not the whole report |
| L051 | new | Dimajo Hope; Mohit Bhandari; Balwinder Lallotra | Nonlinear seismic response of damped-outrigger high-rise buildings using static pushover analysis | Asian Journal of Civil Engineering (2025) | 10.1007/s42107-025-01607-1 | text searched (27 pp.); cited tables and sections read |
| L050 | new | İlhan Emre İnam; Ahmet Anıl Dindar | Deformation and Energy-Based Comparison of Outrigger Locations in RC and BRB-Core Tall Buildings Under Repetitive Earthquakes | Buildings 15(19), 3563, published 2025-10-02 | 10.3390/buildings15193563 | text searched (39 pp.); cited tables and sections read, Sections 2-3 closely |
| L052 | new | Ali Kaveh; Pooya Zakian | Optimal Seismic Design of Reinforced Concrete Shear Wall-Frame Structures | KSCE Journal of Civil Engineering, Technical Note (2014) | 10.1007/s12205-014-0640-x | text searched (10 pp.); cited tables and sections read |

Re-uploads detected and not double-counted: the Korkmaz & Kirçil, İnam & Dindar and Guerrero Bobadilla files were each supplied twice with identical content.

## 2. What each paper gives, and its use in the thesis

### L010 / R05 Korkmaz & Kirçil (2026)
- **Content.** FVD law F = C|v|^α sgn(v) (Eq. 5), α = 1 linear or 0.3 nonlinear; supplemental-damping procedure; OpenSees `ViscousDamper` in a `twoNodeLink` for planar RC frames (Section 3.1). Table 4: 100/250/500/750 kN devices, C = 150/369/738/981 kN·(s/m)^0.3, stroke 7.6/7.6/10.2/10.2 cm, damper-with-brace stiffness k_db,NL = 33 095/58 300/83 320/126 455 kN/m.
- **Use.** Primary source for FVD law form, unit convention and a catalogue-scale C range. Use Table 4 as the literature envelope for FVD sensitivity runs; use Eq. (6) style equivalent-damping checks on the OpenSees damper hysteresis.
- **Do not.** Treat k_db,NL as a bare Maxwell spring; claim the repo's policy-baseline C = 700 kN·(s/mm)^0.3 (Yang 2021: initial-trial value and also the stated upper limit for available products, documentation only; not an optimum; the Material_Catalog card is C = 280.3 kN·(s/mm)^0.3) (= 5560 kN·(s/m)^0.3) is in this table; transfer planar-frame results to an outrigger.

### L012 / R07 Guerrero Bobadilla et al. (2025)
- **Content.** Six identical BRBs (core 12.7×50 mm, Ac 635 mm², Lc 1550 mm, A-36), quasi-static incremental and seismic protocols to failure. Measured mean fy 316 MPa, fu 420 MPa; stiffness 66/67 kN/mm (tension/compression); post-yield stiffness 5-6 % of elastic; ω up to 1.6; β ≈ 1.2. Eq. (5) cumulative ductility = hysteretic work / (Py·uy). Table 5 Steel02 set used for BRBs in a 15-storey frame study: fye 300 MPa, b = 0.02, R0 25, cR1 0.925, cR2 0.15, a1 = a3 = 0.05, a2 = a4 = 1.0. Numerical cumulative ductility 108-402 for three Mexico City records.
- **Use.** Source for BRB post-processing (`brb_cumulative_ductility_from_hysteresis`), for the ω and β strength-adjustment factors in connection and column design, and for a literature Steel02 sensitivity case.
- **Do not.** Treat Table 5 as a fit to the specimens (it is the authors' frame-study modelling choice); scale the 200 kN, 1.55 m specimen to the thesis brace.

### L054 Aguaguiña, Zhou & Zhou (2019)
- **Content.** Review of the US (AISC 341), EU, CN, JP and CA BRB qualification protocols; database of 35 specimens from 16 studies, each calibrated in OpenSees with Steel02 plus a Fatigue material (Coffin-Manson); yield length ratio YLR 0.40-0.70, 0.50-0.60 for most specimens; design core strain 2.0 % (YLR 0.50) to 1.65 % (YLR 0.60); AISC minimum cumulative inelastic deformation 200·Δby; MCE-level maximum ductility 20-25 quoted from earlier work; proposed protocols GLP-1 and GLP-2.
- **Use.** Acceptance metrics for the thesis BRBs: maximum ductility μmax, cumulative plastic ductility, cumulative plastic strain and cumulative energy from NLTHA brace histories, compared with the 200·Δby and GLP-1/GLP-2 demands. YLR relates story drift to core strain; the thesis outrigger BRB needs its own YLR from its drawn yielding length.
- **Do not.** Read Steel02 parameters from it: the calibrated per-specimen values are not tabulated in the paper or the data article.

### L055 Aguaguiña, Zhou & Zhou (2020), Data in Brief
- **Content.** Table 1 (12 full/large-scale BRBF tests, YLR), Table 2 (35 specimens: source, type, steel, Fysc, εy, Asc, Ly, Pysc, Δby), Tables 5-6 (simulated μmax, cumulative plastic deformation, cumulative plastic strain, hysteretic energy by protocol and YLR).
- **Use.** Literature ranges for BRB yield stress, core area, yielding length and yield displacement when bounding a sensitivity study; a published range for demands to compare against.
- **Do not.** Treat it as a source of b, R0 or a1-a4; it lists none.

### L053 Uriz & Mahin (2008), PEER 2008/08
- **Content.** Experimental and analytical programme on SCBF and BRBF. BRBs modelled as inelastic truss elements with a Menegotto-Pinto steel calibrated to Clark et al. (1999) tests (Fig. 4.4, Section 6, BRBF-1 to -3). The report's OpenSees example uses `Steel02 1 40.0 29800.0 0.003 20 0.925 0.15 0.0005 0.01 0.0005 0.01` for an HSS pipe brace, i.e. fy 40 ksi, b 0.003, R0 20, cR1 0.925, cR2 0.15, a1 = a3 = 0.0005, a2 = a4 = 0.01.
- **Use.** Provenance for the Steel02 transition constants R0 = 20, cR1 = 0.925, cR2 = 0.15 that the repo's BRB card carries, and for the corotational truss BRB idealisation. Source for BRBF archetype behaviour (3- and 6-storey).
- **Do not.** Call that Steel02 line a BRB calibration: it models a buckling HSS brace. The BRB calibration is shown graphically; I did not find a tabulated BRB parameter set in the parts read. No DOI exists in the PDF text I searched; cite as PEER 2008/08.

### L051 Hope, Bhandari & Lallotra (2025)
- **Content.** SAP2000 pushover analysis of 10-, 15- and 20-storey RC buildings (M30, Fe 415, Zone V IS 1893, 3 m storeys) with a core wall and damped outriggers. Table 3 FVD (500 kN, 98 kg): initial stiffness 98 831 kN/m, effective stiffness 2204 kN/m, effective damping 5 %, damping exponent 0.3, damping coefficient printed as "9841.48 Ns/m".
- **Use.** Qualitative support that a 500 kN FVD has a Maxwell/initial stiffness of order 10^5 kN/m, consistent in magnitude with L010 Table 4 (8.3×10^4 kN/m for a 500 kN damper with brace), and the building configuration (core wall + several outrigger levels).
- **Do not.** Use its damping coefficient: "Ns/m" with α = 0.3 is not dimensionally consistent with a 500 kN force (it implies about 9.8 kN at 1 m/s), so the unit is ambiguous. It is a pushover study and says nothing about NLTHA. Not OpenSees.

### L050 İnam & Dindar (2025)
- **Content.** ETABS study of 24- and 48-storey RC and BRB-core buildings with outriggers at different heights under repeated earthquakes; deformation and energy-based comparison. BRBs are ETABS multilinear plastic links (BRB hardening hysteresis): hardening factor 1.3 (1.31 and 1.38 from two calibration specimens), maximum and accumulated plastic deformation 7 × yield, core fy 235 MPa, yield/transition/elastic segments 0.24/0.06/0.70.
- **Use.** Method precedent for comparing outrigger levels by drift and energy, and for repeated-earthquake sequences; an independent ETABS BRB hardening factor for cross-checking the OpenSees BRB overstrength.
- **Do not.** Put these ETABS link parameters into Steel02 (different model). Its calibration is stated to be specific to the two tested specimens.

### L052 Kaveh & Zakian (2014)
- **Content.** Cost optimisation (charged system search) of ACI-based RC shear wall-frame dual systems with databases for beams, columns and walls and ACI strength and seismic-detailing constraints.
- **Use.** Background only: dual-system design constraints and the idea of a discrete section database. It contains no nonlinear analysis, no dampers and no NBC 105; it supplies no thesis parameter.
- **Do not.** Cite it for FVD, BRB, outrigger or time-history conclusions.

## 3. Improvements made from these papers

1. **Code.** `brb_cumulative_ductility_from_hysteresis` in `components/sections/devices.py` implements Guerrero Eq. (5) (work / (Py·uy)); hand-checked loop value 12.5 for a ±5·uy elastic-perfectly-plastic path; kept separate from the existing plastic-travel diagnostic, whose different definition is now tested.
2. **Parameter register.** `docs/validation/20261202_LITERATURE_DEVICE_REGISTER.{md,json}` now carries the Hope et al. Table 3 values with the unit warning and the PEER Steel02 line with the correct "not a BRB" label.
3. **Provenance finding.** The repo's `Material_Catalog/M30_Fe500_BRB.json` uses R0 20, cR1 0.925, cR2 0.15, which match the PEER 2008/08 example and the Guerrero profile set, but its isotropic-hardening constants a1 = a3 = 0 (hardening off) and a2 = a4 = 1.0, b = 0.01, fy 355 MPa have no literature source in this set. Guerrero Table 5 uses a1 = a3 = 0.05, b = 0.02, fye 300 MPa.
4. **Proposed sensitivity cases (not applied; the catalog is unchanged).** BRB: repo card; Guerrero Table 5; PEER-style a1 = a3 = 0.0005, a2 = a4 = 0.01. FVD: C and stroke by rated force from Korkmaz & Kirçil Table 4, with the stiffness mapping to `ViscousDamper` K chosen and recorded explicitly.

## 4. Candidates found but not read

- *Seismic performance and design of the damped-outrigger system incorporating buckling-restrained brace for buildings with various heights*, Structures, https://doi.org/10.1016/j.istruc.2022.08.083 (20-80 storeys, response spectrum and NLRHA). Not supplied; not read.
