ID: L175
DOI: 10.1016/j.engstruct.2025.119899
Title: Seismic performance of reinforced concrete (RC) shear walls with and without damped outriggers and controlled rocking
Authors: L. Tobber; T.Y. Yang; F.A. Najam
Journal: Engineering Structures 330, 119899
Year: 2025
Topic: Damped outriggers; RC shear wall; controlled rocking
Thesis_relevance: MEDIUM
Read_status: NOT_READ_IN_FULL
Read_basis: text extracted with pdftotext; Sections 1 to 4.2 read (design of the prototype, nonlinear model, ground motions, displacement, drift and shear results); Section 4.3 onward, figures and tables other than the ones quoted not read; NOT read in full
Pages: 14
SHA256: 44d5a165c1e28219454aa24175dd0996a096cfd9e57dc9a2154245796c6f40c5
Licence_note: open access, CC BY-NC printed on the paper; the PDF is a private upload and is not in the repository
Code_use: none; no value from this paper is registered in code

# L175 digest

## What the paper does (paraphrase)
Compares four versions of a 40-storey RC core-wall residential prototype in Victoria, BC (height 158.6 m, weight 3.09e8 N): conventional wall (RCSW), wall with a roof damped outrigger (DOW), wall with controlled rocking at the base (CRW), and both (CORW). The CORW is designed with the equivalent energy design procedure; the other three are derived from it. Models are built in PERFORM 3D (not OpenSees) and run in 352 nonlinear time history cases at SLE, DBE and MCE hazards with 11 ground motions per source, scaled to NBCC 2015 over 0.3 to 10 s.

## Numbers taken from the text I read
- Dampers are sliding friction dampers (not fluid viscous), modelled as elastic-plastic bar elements between mega-columns and the outrigger truss; the outrigger, mega-columns (1.2 m by 1.2 m) and wall are capacity designed. Outrigger 8 m deep, 26.5 m long; materials A992 steel 345 MPa, rebar 400 MPa, concrete 60 MPa.
- Wall shear is an uncoupled elastic spring at 0.5 GAv (LATBSDC); concrete is a trilinear backbone with zero tension and Ec = 4500 sqrt(f'c) MPa; wall web 0.50 m thick, 12 m long.
- Fundamental periods T1: RCSW 4.71 s, CRW 4.79 s, DOW 4.05 s, CORW 4.08 s (outrigger shortens the period by about 15 to 17 percent).
- Mean roof drift: RCSW exceeds DOW and CORW by about 26 percent at DBE and about 22 percent at MCE; controlled rocking alone changes it by about 1 to 4 percent. Mean inter-storey drift: RCSW exceeds DOW and CORW by about 28 percent at DBE and 41 to 52 percent at MCE. Base wall shear stress at DBE: 2.26 MPa (CORW), 2.29 (DOW), 2.58 (RCSW), 2.57 (CRW).

## Why it matters for this thesis
Closest published comparison of an RC core wall with and without a damped outrigger under NLTHA, with NBC-type site-class C motions. The damper type (friction) and software differ from the thesis (FVD, OpenSees), and the 0.5 GAv wall shear stiffness differs from the 0.025G reported by L173 for non-planar walls, so values are context only.

## Not verified
Sections after 4.2 (strains, residual drift, conclusions detail) were not read; nothing is registered in code. Verify numbers against the paper (DOI link https://doi.org/10.1016/j.engstruct.2025.119899).
