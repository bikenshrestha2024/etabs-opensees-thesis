# V125 assembly-warning references (verified literature note)

Compiled 2026-11-28. Scope: the eleven warnings from the assembled OpenSees model (gross vs clear-length beam self weight, cracked stiffness factors, pinned brace releases, nonlinear brace modelling, wall auto-mesh restraints, beam/slab weight overlap).

**Rules applied** (`LITERATURE/CITATION_AND_PDF_POLICY.md`): only sources opened in this session are described; every statement is a paraphrase; no PDF is copied or committed; anything not opened is `pending verification`. This note is scientific provenance only. It is not approval to transfer any factor, Steel02 parameter or FVD stiffness into the ETABS model, and it makes no claim of native ETABS or OpenSees acceptance. Full gravity (1.0 DL + 1.0 LL) and NBC 105:2025 Table 5-1 seismic weight remain separate cases.

**Status words.** `verified` = the page or PDF was opened and the stated item was read there. `verified (secondary)` = values read in a vendor or third-party page that cites the code, primary text not opened. `pending verification` = not opened, blocked, or content not read; nothing is claimed about its content.

## Code-text access summary

| Document | Could the relevant clause be read? |
|---|---|
| NBC 105:2025 (Nepal) | **No.** The official PDF URLs were blocked by the fetch permission layer and no other copy was opened. Nothing is stated about its clauses. |
| NBC 105:2020 (previous Nepal edition) | Yes, via the IISEE-hosted copy. Clause 3.4 / Table 3-1 and clause 5.2 / Table 5-1 were read. This is the 2020 edition, not 2025. |
| IS 16700:2023 (first revision) | Yes, via a BIS-hosted PDF (September 2023 text). Table 5 was read. Amendment No. 1 (2025) text was not read. |
| ACI 318-19 | Primary text not opened. Table 6.6.3.1.1(a) read only through ideCAD and StructurePoint pages. |
| ASCE 41-17 / 41-23 Table 10-5 | Primary text not opened. Only the ASCE 41-17 Errata No. 2 line on walls was read. |

## 1. Effective stiffness factors (beams, columns, walls, slabs)

| Reference | Edition / DOI or URL | What it supports | Values read (table) | Status |
|---|---|---|---|---|
| ACI 318-19, Table 6.6.3.1.1(a), via ideCAD help page "Effective Section Properties per ACI 318-19" | ACI 318-19; https://idecad.atlassian.net/wiki/spaces/IKP/pages/2328264781 | Moment-of-inertia factors for earthquake-effect analysis, applied to loads that include earthquake effects. | Columns 0.70 Ig; walls uncracked 0.70 Ig; walls cracked 0.35 Ig; beams 0.35 Ig; flat plates and flat slabs 0.25 Ig; axial area 1.0 Ag for columns. The page itself warns that it could not be checked against the standard. | verified (secondary) |
| StructurePoint technical article, cracking coefficient and effective flexural stiffness, ACI 318-19 | https://www.structurepoint.org/publication/pdf/TA-Cracking-Coefficient-and-Effective-Flexural-Stiffness-ACI-19.pdf | Confirms the two wall values only. | Walls cracked 0.35 Ig; walls uncracked 0.70 Ig (Table 6.6.3.1.1(a)). Gives no beam, column or slab row. | verified (secondary) |
| ASCE/SEI 41-17 Errata No. 2 (ASCE, effective 29 April 2019) | https://www.asce.org/-/media/asce-images-and-files/communities/institutes-and-technical-groups/structural-engineering/documents/asce-sei-41-17-errata.pdf | Corrects the wall flexural rigidity entry in Table 10-5. | Wall flexural rigidity 0.35 EcIg after correction. The text extraction was garbled (it also showed a struck-out value), so treat as read with moderate confidence. | verified (limited) |
| ASCE/SEI 41-17 full Table 10-5 and ASCE/SEI 41-23 Table 10-5 | ASCE 41-17; ASCE 41-23 | Not opened. An ASCE-hosted excerpt (amplify.asce.org item 26309) listed an effective-stiffness table but did not name its edition, so its numbers are deliberately not reported here. | none | pending verification |
| ASCE news article on ASCE 41-23 (Walpole, 2023) | https://asce.org/publications-and-news/civil-engineering-source/article/2023/12/01/asce-41-23-provides-significant-updates-to-requirements-for-seismic-evaluation-and-retrofit-of-existing-buildings | Context only: concrete wall provisions were substantially updated in 41-23, and concrete/steel material provisions now defer to ACI and AISC documents. It gives no stiffness values. | none | verified (context only) |
| Elwood et al., "Update to ASCE/SEI 41 Concrete Provisions" (PEER-hosted paper, circa 2007) | https://apps.peer.berkeley.edu/pdf/ASCE_41_update_PEER_Report_02.pdf | Background for the 41-series column stiffness basis. Lower-bound column stiffness proposed as 0.3 EIg; older FEMA 356 range cited as 0.5 to 0.7 EIg. The page did not state its year, journal or its role for 41-17 Table 10-5. | Columns 0.3 EIg (proposed Table 6-5 of that paper) | verified (limited, historical) |
| PEER TBI Guidelines for Performance-Based Seismic Design of Tall Buildings, Version 2.03, PEER Report 2017-06 (Hamburger, Moehle et al.) | https://peer.berkeley.edu/publications/2017-06 ; report PDF https://peer.berkeley.edu/sites/default/files/final_tbi_report_10.9.2017_0.pdf | Section 4.6.3 and Table 4-3 give effective stiffness for modelling tall-building members, separate service-level and MCER values. No slab row exists; walls modelled with fibre sections do not use the tabulated wall factors. | Factors on Ec Ig (flexure): walls in-plane service 0.75, MCER 0.35; walls out-of-plane 0.25; beams service 0.5, MCER 0.3; columns 0.7 in both. Shear factors on Ec Ag: walls 0.4 (service) and 0.2 (MCER); beams and columns 0.4. Axial 1.0. Table 4-3. No newer version than 2.03 was confirmed on the PEER page. | verified |
| LATBSDC criteria, 2026 edition (listed as current) and 2023 edition with 2024 supplements | Listing at https://www.latallbuildings.org/documents (documents hosted on Google Drive) | The council site lists 2026 as the current edition. The Drive files were blocked, so no stiffness table was read. The LADBS bulletin IB P/BC 2017-123 (https://dbs.lacity.gov/sites/default/files/efs/forms/pc17/alternative-design-procedure-for-seismic-analysis-and-design-of-tall-buildings-and-buildings-utilizing-complex-structural-systems-ib-p-bc2017-123.pdf) names the 2023 edition but gives no stiffness factors. | none | pending verification |
| IS 16700:2023, Criteria for Structural Safety of Tall Concrete Buildings (first revision), BIS, September 2023 | https://services.bis.gov.in/tmp/1734845090.pdf | Table 5 "Cracked Section Properties of RC Members" gives area and inertia factors by element and limit state. Clause 7.2(c) points to Table 6 in the text, but Table 6 is the podium-backstay table, so Table 5 is the intended one (as read). | Serviceability Ig / strength Ig: slabs 0.35 / 0.25; beams 0.7 / 0.35; columns 0.9 / 0.7; walls 0.9 / 0.7; area 1.0 Ag throughout (Table 5). | verified |
| IS 16700:2023 Amendment No. 1 (gazette notification, BIS) | https://egazette.gov.in/WriteReadData/2025/260405.pdf | Notification lists Amendment No. 1 as established 14 January 2025, with the unamended standard remaining in force until 13 July 2025. It does not say what changed. Whether Table 5 changed is unknown. | none | verified (existence only); amendment content pending verification |
| NBC 105:2020, Nepal, clause 3.4 / Table 3-1 (IISEE-hosted copy) | https://iisee.kenken.go.jp/worldlist/37_Nepal/Nepal%20NBC%20105%202020.pdf | Gives reduced stiffness for cracked concrete unless rational analysis is used. Previous edition, not the governing 2025 text. | Flexural: beam 0.35 Ec Ig; column 0.70 Ec Ig; wall cracked 0.50 Ec Ig; wall uncracked 0.80 Ec Ig; shear 0.40 Ec Aw for all (Table 3-1). No slab row was reported. | verified (2020 edition only) |
| NBC 105:2025 (Nepal), stiffness clause and Table 5-1 | DUDBC / NBC 105:2025 | Not read. A 2026 comparative paper (Sapkota et al., Everest Advances in Science and Technology, DOI 10.3126/east.v2i2.99461) says NBC 105:2025 and 2020 both use reduced cracked stiffness but states no values and no clause. | none | pending verification |

**Discrepancy to resolve before any disposition relies on it.** `IS16700_2023_AMENDMENT_TRACKER.md` in this folder cites NBC wall values of 0.50 and 0.70 as "NBC Table 3-1". The 2020 text read here gives wall 0.50 cracked and 0.80 uncracked. The 2025 values could not be read, so the repo statement stays unconfirmed against the 2025 text.

**Reading across codes (facts as read).** Beam values differ by limit state and source: 0.35 Ig (ACI 318-19 Table 6.6.3.1.1(a), NBC 105:2020), 0.35 strength / 0.7 service (IS 16700), 0.3 MCER / 0.5 service (TBI). Column 0.70 Ig is common to ACI 318-19, NBC 105:2020, TBI and IS 16700 strength level. Wall values range from 0.35 (ACI cracked, TBI MCER) to 0.70 (IS strength) to 0.75 (TBI service), and the NBC 2020 cracked value is 0.50.

## 2. CSI frame end offsets, rigid-zone factor, and which length self weight and mass use

| Reference | Edition / URL | What it supports | Value or statement | Status |
|---|---|---|---|---|
| CSI ETABS help, "Frame Assignment - End Length Offsets" | https://docs.csiamerica.com/help-files/etabs/Menus/Assign/Frame/End_Length_Offset.htm | Offsets can be set automatically from connected member sizes (the default) or entered; the rigid-zone factor is the fraction (0 to 1) of each offset treated as rigid for bending and shear, default 0; axial and torsional deformation treat the full length as flexible; output forces are reported at the inner face of the offset. The page says nothing about self weight or mass lengths. | rigid-zone factor range 0 to 1, default 0 | verified |
| CSI Analysis Reference Manual for SAP2000, ETABS, SAFE and CSiBridge, ISO GEN062708M1 Rev. 15, July 2016, Chapter VII "The Frame Element" (End Offsets p. 127, Clear Length p. 129, Rigid-end Factor p. 129, Mass p. 134, Self-Weight Load p. 134) | https://docs.csiamerica.com/manuals/sap2000/CSiRefer.pdf | Clear length is L minus both offsets, floored at 1 percent of L. Mass and self-weight load are both distributed over the full element length including the end-offset regions (constant section values there), not the clear length. Bending and shear stiffness use the flexible length; axial and torsional stiffness use the full length. | clear-length floor 1 percent of L; rigid-end factor values above about 0.5 described as rarely appropriate | verified (2016 Rev. 15 text; the ETABS-version-specific current manual text was not opened) |
| CSI SAP2000 help, "Frame End Length Offsets" | https://docs.csiamerica.com/help-files/sap/Menus/Assign/Frame/Frame_End_Length_Offsets.htm | Same offset and rigid-zone definition; no statement on weight or mass. | none | verified (no weight statement) |

Conclusion for the warning: the CSI manual text read here says the frame self weight is spread over the full element length, so a model that applies weight over the full joint-to-joint length matches that text, while one that uses clear length does not. Which basis the project's ETABS export used is a model question and is outside this note.

## 3. CSI wall auto-mesh and joint restraints

| Reference | URL | What it supports | Status |
|---|---|---|---|
| CSI ETABS help, "Shell Assignment - Wall Auto Mesh Options" | https://docs.csiamerica.com/help-files/etabs/Menus/Assign/Shell/Wall_Auto_Mesh_Options.htm | Default: straight walls without openings are not meshed; others get auto rectangular mesh; or user-specified divisions. A check box adds restraints or constraints to mesh joints on a wall edge when the corner joints already carry them. The page does not state the check box default. | verified |
| CSI ETABS help, "Shell Assignments - Auto Edge Constraints" | https://docs.csiamerica.com/help-files/etabs/Menus/Assign/Shell/Auto_Edge_Constraints.htm | Auto edge constraints tie frame, cable, tendon or link joints that meet a shell edge to that edge; they include intermediate mesh joints, whose load transfers to corner joints. Warns that a frame colinear with a constrained edge may leave the frame with less load, which can make frame design results unconservative. | verified |
| CSI Knowledge Base "Meshing FAQ" | https://web.wiki.csiamerica.com/wiki/x/VZ0e | Fetch returned no content. | pending verification |

Conclusion for the warning: edge restraint on mesh points is a documented, option-driven ETABS feature (inherit corner restraints on the edge). That is consistent with extra restrained mesh points on a wall base, but this note does not decide whether the project export enabled it; that needs the native input.

## 4. Braced-frame nonlinear modelling

| Reference | Edition / DOI or URL | What it supports | Status |
|---|---|---|---|
| Uriz and Mahin, "Toward Earthquake-Resistant Design of Concentrically Braced Steel-Frame Structures", PEER Report 2008/08, November 2008 | https://peer.berkeley.edu/node/1459 | Abstract-level only: tests of HSS and pipe braces, validated numerical models capturing yielding, buckling and low-cycle fatigue rupture, plus modelling recommendations. The report PDF body (mesh, imperfection numbers) was not opened. | verified (abstract and metadata); report body numerics pending verification |
| Terzic, "Modeling SCB Frames Using Beam-Column Elements", OpenSees workshop material, January 2013 | https://opensees.ist.berkeley.edu/wiki/images/d/de/ModelingSCBF.pdf | Braces as force-based fibre beam-columns with corotational transformation and Steel02 wrapped by Fatigue; 3 integration points per brace; 10 elements per brace in the example (cites 10 to 20 from Uriz and Mahin); quadratic mid-length imperfection, example Leff/1000; gusset ends modelled with force-based elements or rotational springs; a pin is not recommended where buckling is expected; rigid links as elastic elements with area and inertia 10 times the member. | verified |
| Hsiao, Lehman and Roeder, "Improved analytical model for special concentrically braced frames", J. Constr. Steel Res., 2012, DOI 10.1016/j.jcsr.2012.01.010 | https://doi.org/10.1016/j.jcsr.2012.01.010 | Publisher page was not opened (redirect then blocked). | pending verification |
| Hsiao, "Seismic Performance Evaluation of Concentrically Braced Frames", PhD thesis, Univ. of Washington, 2013 (advisor Roeder) | https://digital.lib.washington.edu/researchworks/items/2df8a515-8857-41ba-a45d-55d56c66669f/full | Related thesis, not the 2012 paper. Abstract says an improved analytical model, including a gusset-plate connection model and brace fracture, was developed and validated, then used with FEMA P695. | verified (abstract only) |
| Karamanci and Lignos, "Computational Approach for Collapse Assessment of Concentrically Braced Frames in Seismic Regions", J. Struct. Eng. 140(8), 2014 | https://ascelibrary.com/doi/10.1061/%28ASCE%29ST.1943-541X.0001011 | Abstract: empirical post-buckling and fracture relations calibrated on a fibre brace model and a brace database; includes gusset and column hinge strength and stiffness loss; Rayleigh damping on initial stiffness can greatly overestimate collapse capacity once stiffness turns negative. | verified (abstract only) |
| ANSI/AISC 341-22, Seismic Provisions for Structural Steel Buildings, dated 26 September 2022, supersedes the 2016 edition (aisc.org news page treats it as the current release; no newer edition was mentioned) | https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf ; https://www.aisc.org/modernsteel/news/2023/june/aisc-releases-updated-seismic-standards-ansiaisc-341-22-and-ansiaisc-358-22/ | Table of contents confirms SCBF brace connection clauses (F2.6c, including accommodation of brace buckling and gusset plates), BRBF clauses (F4) and a nonlinear response history Appendix 1 with brace and gusset sections 1.5.4, 1.6.2, 1.6.4. The body text of F2.3 and Appendix 1 was not read. | verified (edition and clause list only); clause content pending verification |
| ASCE/SEI 41-23 Chapter 9 (steel) | ASCE 41-23 | The only source opened is a news article saying steel provisions changed and now reference AISC documents; chapter text not opened. | pending verification |
| OpenSees Steel02 (Giuffre-Menegotto-Pinto with isotropic hardening) | https://opensees.github.io/OpenSeesDocumentation/user/manual/material/uniaxialMaterials/Steel02.html | Arguments matTag, Fy, E0, b, R0, cR1, cR2, optional a1 to a4 and sigInit. Page gives recommended R0 between 10 and 20, cR1 0.925, cR2 0.15 and no defaults for them. | verified |
| OpenSees Steel01 | https://opensees.github.io/OpenSeesDocumentation/user/manual/material/uniaxialMaterials/Steel01.html | Bilinear steel with kinematic hardening and optional isotropic hardening; arguments matTag, Fy, E0, b, optional a1 to a4; no isotropic hardening by default. | verified |
| OpenSees Fatigue material wrapper | https://opensees.github.io/OpenSeesDocumentation/user/manual/material/uniaxialMaterials/Fatigue.html | Adds low-cycle fatigue (modified rainflow, Miner's rule, Coffin-Manson) to a wrapped uniaxial material; stress and tangent drop to zero when damage reaches 1.0; defaults E0 0.191 and m -0.458 come from European section tests (Ballio and Castiglioni, 1995); calibration credited to Uriz (2005). | verified |
| OpenSees corotTruss element | https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/CorotationalTruss.html | Corotational truss handling large displacements; takes area and a uniaxial material; optional mass per length, consistent mass flag and Rayleigh flag (off by default). The page lists no other limitations. | verified |

## 5. Pinned brace end releases and torsion

| Reference | URL | What it supports | Status |
|---|---|---|---|
| CSI ETABS help, "Frame Releases and Partial Fixity" | https://docs.csiamerica.com/help-files/etabs/Menus/Assign/Frame/Frame_Releases_and_Partial_Fixity.htm | Releases of U1 to U3 and R1 to R3 at either end, taking effect at the inner face of an end offset; partial fixity by spring stiffness. Instability is flagged for torsion (R1) released at both ends, axial or either shear released at both ends, and R2 or R3 released at both ends together with the matching shear release. Moment releases at both ends are otherwise permitted. | verified |
| Terzic, OpenSees workshop material (same file as section 4) | https://opensees.ist.berkeley.edu/wiki/images/d/de/ModelingSCBF.pdf | Pinning gusset-plate ends loses accuracy when brace buckling is expected; shear-tab beam connections were pinned in the example. It says nothing on torsion. | verified |
| AISC 341-22 F2.6c and Appendix 1 text on brace ends and gusset plates | see section 4 | Clause list confirmed; content not read. | pending verification |

Finding: no source opened in this session addresses torsional restraint of pinned truss-type braces in a 3D model beyond the CSI instability rule above. That part of the warning has no literature backing here.

## 6. Outrigger, belt-truss and damped-outrigger literature

| Reference | DOI or URL | What it supports | Status |
|---|---|---|---|
| Smith and Willford, "The damped outrigger concept for tall buildings", Struct. Design Tall Spec. Build. 16(4), 501-517, December 2007 | DOI 10.1002/tal.413 (bibliographic data from https://structurae.net/en/literature/journal-article/damped-outrigger-concept-for-tall-buildings) | Foundational damped-outrigger paper. Only bibliographic data was confirmed; the abstract and content were not read. | verified (bibliographic only) |
| Dehghani and Tobber (2026), Structures, DOI 10.1016/j.istruc.2025.110897 | https://doi.org/10.1016/j.istruc.2025.110897 | Publisher page blocked; nothing read. | pending verification |
| Wei, Wang, Huang and Wang, "Comparative Analysis of Seismic-Induced Vibration Response Control in Multi-Inerter-Negative Stiffness Damped Outrigger Systems", Buildings 15(3), 441, 30 January 2025 | DOI 10.3390/buildings15030441 | Combined inerter and negative-stiffness damped outriggers on a dual-outrigger building dissipate about 71 percent more energy than a single such unit. Analytical model: core as a Bernoulli-Euler cantilever, outriggers as trusses of infinite bending stiffness. No cracking factors seen in the portion read. | verified (first 100,000 characters) |
| Zhang, Skalomenos, Yu and Han, "Seismic assessment of super high-rise buildings strengthened with BIE outrigger trusses", 18th WCEE (Milan 2024), online proceedings, published 20 January 2025 | https://research.birmingham.ac.uk/en/publications/seismic-assessment-of-super-high-rise-buildings-strengthened-with/ | Braces with intentional eccentricity in outrigger trusses on a 77-storey building; versus conventional trusses about 6 percent lower average maximum inter-storey drift, about 70 percent lower localized storey deformation, about 30 percent less yielding of peripheral gravity beams. DOI not listed on the page. | verified (abstract) |
| Nikzad and Yoshitomi, "A Sequential Optimization Approach for Efficient Placement of Outrigger-BRBs in Tall Buildings", CivilEng 7(3), 42, 1 July 2026 | DOI 10.3390/civileng7030042 | Power-based sequential placement of BRB stiffness at outrigger levels; tested on a nine-zone MATLAB model with one record; authors call it a screening basis, not a design tool. | verified (abstract) |
| Morales-Beltran, Turan, Dursun and Nijsse, "Energy dissipation and performance assessment of double damped outriggers in tall buildings under strong earthquakes", Wiley Tall and Special Buildings journal (journal named by inference from the DOI), 2018 | DOI 10.1002/tal.1554 | Outside the 2022-2026 window; kept as a nonlinear damped-outrigger comparison. | verified (abstract; outside date window) |
| Kavyashree, Patil and Rao, "Evolution of Outrigger Structural System: A State-of-the-Art Review", Arab. J. Sci. Eng. 46, 10313-10331, 2021 | DOI 10.1007/s13369-021-06074-9 | Outside the 2022-2026 window; review from conventional to damped outriggers. | verified (abstract; outside date window) |

Gap: only three items inside 2022-2026 were opened (Wei 2025, Zhang 2025, Nikzad 2026), and none of them addresses a stiffness-modifier or self-weight question. Dehghani and Tobber could not be opened.

## 7. Beam and slab self-weight overlap, and T-beam flange treatment

| Reference | URL | What it supports | Status |
|---|---|---|---|
| IS 456:2000, clause 23.1.1 and 23.1.2 | https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf | Slab must be integral with the web to act as a flange. Effective flange width b_f for a T-beam is l_o/6 + b_w + 6 D_f; for an L-beam l_o/12 + b_w + 3 D_f; capped at web width plus half the clear distance to neighbouring beams on each side; l_o may be taken as 0.7 times the effective span in continuous beams and frames. The isolated-beam expressions were too garbled to read. | verified |
| ACI 318-19 Table 6.3.2.1 effective flange width, and clause 6.6.3.1.2 | ACI 318-19 | The two third-party pages tried (ideCAD T-beam page, StructurePoint cracked-stiffness article) did not carry the clause. | pending verification |
| PEER TBI 2017-06, section 4.6.5.1 | https://peer.berkeley.edu/sites/default/files/final_tbi_report_10.9.2017_0.pdf | A flange counts for flexural tension reinforcement only when integral with the beam, in tension at the joint face, and with developed reinforcement; the TBI text does not address stiffness through T-beam flanges in section 4.6.3. | verified |
| IS 16700:2023 | https://services.bis.gov.in/tmp/1734845090.pdf | The portion read gives Table 5 stiffness but no flange rule; nothing read on flange width. | verified (no flange content seen) |

Finding: none of the opened sources states a rule on whether a beam's self weight and the overlapping slab area weight are double counted. That is a modelling-practice question. The CSI manual text (section 2) says the frame object weight is taken over its full length at its own section area, so any overlap between beam stem and slab shell is not removed by CSI itself on that text. No code value for the overlap exists in this note.

## Summary table

| Topic | Reference | Status | Value or conclusion |
|---|---|---|---|
| 1 stiffness | ACI 318-19 Table 6.6.3.1.1(a), via ideCAD | verified (secondary) | beam 0.35, column 0.70, wall 0.70 uncracked and 0.35 cracked, flat plate/slab 0.25 (Ig) |
| 1 stiffness | ACI 318-19, via StructurePoint | verified (secondary) | walls 0.35 cracked, 0.70 uncracked |
| 1 stiffness | ASCE 41-17 Errata No. 2, Table 10-5 | verified (limited) | wall flexural 0.35 EcIg |
| 1 stiffness | ASCE 41-17 and 41-23 Table 10-5 full text | pending verification | not read |
| 1 stiffness | Elwood et al. ASCE 41 concrete update (c. 2007) | verified (limited, historical) | columns 0.3 EIg proposed |
| 1 stiffness | PEER TBI v2.03 (2017-06) Table 4-3 | verified | beams 0.5 service / 0.3 MCER; columns 0.7; walls 0.75 / 0.35 |
| 1 stiffness | LATBSDC 2026 and 2023 criteria | pending verification | 2026 listed as current; tables not read |
| 1 stiffness | IS 16700:2023 Table 5 | verified | slab 0.35/0.25; beam 0.7/0.35; column 0.9/0.7; wall 0.9/0.7 (service/strength) |
| 1 stiffness | IS 16700:2023 Amendment No. 1 (2025) | verified (existence only) | content pending verification |
| 1 stiffness | NBC 105:2020 Table 3-1 | verified (2020 only) | beam 0.35; column 0.70; wall 0.50 cracked, 0.80 uncracked |
| 1 stiffness | NBC 105:2025 | pending verification | could not read any clause |
| 2 end offsets | CSI ETABS help End Length Offsets | verified | rigid-zone factor 0 to 1, default 0 |
| 2 end offsets | CSI Analysis Reference Rev. 15 (2016), ch. VII | verified (2016 text) | self weight and mass spread over full length including offsets; bending/shear stiffness use flexible length |
| 3 wall mesh | CSI ETABS Wall Auto Mesh Options; Auto Edge Constraints | verified | edge mesh joints can inherit corner restraints by option |
| 3 wall mesh | CSI Meshing FAQ | pending verification | no content returned |
| 4 braces | Uriz and Mahin, PEER 2008/08 | verified (abstract) / body pending verification | validated models for yielding, buckling, fatigue rupture |
| 4 braces | Terzic OpenSees brace modelling (2013) | verified | force-based fibre, Steel02 + Fatigue, 10 elements, Leff/1000 imperfection, avoid pinned gussets |
| 4 braces | Hsiao, Lehman and Roeder, JCSR 2012 | pending verification | not opened |
| 4 braces | Hsiao PhD thesis 2013 | verified (abstract) | improved SCBF model incl. gusset and fracture |
| 4 braces | Karamanci and Lignos 2014 | verified (abstract) | Rayleigh on initial stiffness can overestimate collapse capacity |
| 4 braces | AISC 341-22 | verified (edition and clause list) / clause content pending verification | dated 26 Sep 2022 |
| 4 braces | ASCE 41-23 chapter 9 | pending verification | not opened |
| 4 braces | OpenSees Steel02, Steel01, Fatigue, corotTruss | verified (4 pages) | Steel02 recommended R0 10-20, cR1 0.925, cR2 0.15; Fatigue defaults E0 0.191, m -0.458 |
| 5 releases | CSI ETABS Frame Releases and Partial Fixity | verified | R1 released at both ends is unstable; moment releases unstable only with matching shear release |
| 5 releases | Torsion of pinned braces in literature | pending verification | no opened source covers it |
| 6 outriggers | Smith and Willford 2007 | verified (bibliographic only) | content not read |
| 6 outriggers | Dehghani and Tobber 2026 | pending verification | blocked |
| 6 outriggers | Wei et al. 2025; Zhang et al. 2025; Nikzad and Yoshitomi 2026 | verified | none gives stiffness-modifier guidance |
| 6 outriggers | Morales-Beltran 2018; Kavyashree 2021 | verified (outside date window) | context only |
| 7 T-beam / overlap | IS 456:2000 cl. 23.1.2 | verified | T: l_o/6 + b_w + 6D_f; L: l_o/12 + b_w + 3D_f |
| 7 T-beam / overlap | ACI 318-19 Table 6.3.2.1 | pending verification | not read |
| 7 T-beam / overlap | PEER TBI 4.6.5.1 | verified | flange reinforcement counted only under stated conditions |
| 7 T-beam / overlap | Beam/slab weight overlap rule | pending verification | no opened source states one |
