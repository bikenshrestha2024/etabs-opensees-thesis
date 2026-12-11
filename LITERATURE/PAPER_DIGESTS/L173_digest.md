ID: L173
DOI: 10.1016/j.engstruct.2021.112105
Title: Three-dimensional model for nonlinear analysis of slender flanged reinforced concrete walls
Authors: Kristijan Kolozvari; Kamiar Kalbasi; Kutay Orakcal; John Wallace
Journal: Engineering Structures 236, 112105
Year: 2021
Topic: MVLEM-3D wall element; validation
Thesis_relevance: MEDIUM
Read_status: NOT_READ_IN_FULL
Read_basis: text extracted with pdftotext; Sections 1 to 9 read in the session, including the comparisons with the five tests in Sections 8.2, 8.3 and the conclusions; tables and figures not checked; NOT read in full
Pages: 17
SHA256: 579e89103cba6b9ad4c7d934ba15ac587d3caa99408f434d28a5653425745f45
Licence_note: open access, CC BY-NC-ND printed on page 1; the PDF is a private upload and is not in the repository
Code_use: none; no value from this paper is registered in code

# L173 digest

## What the paper does (paraphrase)
Extends the two-node MVLEM wall element to a four-node, 24-DOF three-dimensional element (MVLEM_3D): the in-plane part comes from a rigid-offset transformation of the two-node element plus two elastic internal beams, the out-of-plane part is a Kirchhoff plate. Validated on one T-shaped wall (TW2) and four U-shaped walls (TUA to TUD) under uni- and multidirectional cyclic loading.

## Numbers taken from the text I read
Defaults: centre of rotation c 0.4; thickMod 0.63 (25 percent of uncracked out-of-plane stiffness); Poisson 0.25; density 0. Materials: Concrete02 (tension slope 5 percent of initial modulus), SteelMPF with E 200000 MPa, R0 20, a1 18.5, a2 0.15. Shear: linear elastic; effective stiffness 0.025G judged reasonable for all non-planar walls tested; other values quoted from literature 0.5G, 0.25G and 0.05G to 0.1G. Run times 46 s to 1 min 45 s; Newton with current tangent in more than 99 percent of steps. Lateral capacity within 10 percent along principal axes, overestimated 20 to 50 percent along diagonals (plane sections assumption); degradation after failure is not captured.

## Why it matters for this thesis
Parent element of SFI-MVLEM-3D (L047) and E-SFI-MVLEM-3D (L007) used for the thesis walls. It confirms the thickMod 0.63 and Poisson 0.25 defaults quoted in L047 and gives the shear-stiffness range behind the 0.025G sensitivity question for walls under multidirectional loading.

## Not verified
Section 8.2 to 8.4 comparisons, figures and specimen tables were not read; no value is registered in code.
Verify any number against the paper (DOI link https://doi.org/10.1016/j.engstruct.2021.112105) before citing it.
