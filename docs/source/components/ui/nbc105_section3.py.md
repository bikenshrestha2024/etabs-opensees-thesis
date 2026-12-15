# NBC 105:2025 §3 Scope of Analysis

Open **§3 · Scope of Analysis** from the converter's **NBC 105:2025** menu, the NBC settings dialog or Module 37. In linked OpenSeesPy Studio, open **Analyze → Cases…**. In linked Tcl Studio, open **Run Analysis → Linked analysis case**. Select **NBC 105:2025 §3 · Scope of Analysis** and choose **Open NBC reference**.

On **Eligibility**, choose ULS or SLS. Enter the reviewed building height in metres, natural period in seconds, structural regularity, torsional sensitivity and proposed dimensionality where known. The form evaluates entered inputs and clears the displayed findings when those inputs change. It runs in memory independently of the currently opened model or saved analysis.

- ESM is permitted for all SLS calculations. For ULS the view lists each §3.2.1 criterion and marks it met, unmet or unknown. One met criterion suffices. If all three are unmet, the project can use ESM for comparison only.
- The MRSM and elastic time-history checks report the 3D requirement for torsionally sensitive structures. With an unspecified or 2D model and unknown torsional sensitivity, the check asks for the classification or a 3D analysis model.
- Nonlinear static and nonlinear time-history methods are listed as §3.2.4 alternatives with pointers to their independent Chapter 9 requirements. The form screens method eligibility. Project compliance requires a review of the model and applicable method provisions.

The **Section 3 reference** tab summarizes the printed provisions on pages 17–21 with direct page links. The same [canonical method rules](../nbc105/clause_03_scope_of_analysis.py.md) serve all desktop paths. [DUDBC publication](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=38)
