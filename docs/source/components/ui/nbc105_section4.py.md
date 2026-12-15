# NBC 105:2025 §4 Seismic Hazard desktop review

The ETABS-to-OpenSeesPy converter opens this review from the NBC 105:2025 menu. Tcl-capable Studio opens it from **Run Analysis → Linked analysis case** and OpenSeesPy Studio opens it from **Analysis Cases**. Both use **Open NBC reference** after selecting **NBC 105:2025 §4 · Seismic Hazard**.

| Tab | Review |
| --- | --- |
| Horizontal spectra | Enter a period, reviewed soil class, zoning factor and importance class. The app displays the ESM and MRSM/NLTHA branches for §§4.1 and 4.2. Class II shelters use the Table 4-4 footnote. Select an available verified Annex C row to populate Z, or enter a reviewed Z manually. |
| Site classification | Review Table 4-2 using Vs,30 or N-SPT. Calculate Vs,30 from a measured top-30-m layer profile if available. A building over 40 m requires Vs,30. Check the Table 4-3 default independently by municipality and ward. |
| Vertical action | Declare the five §4.3 conditions. The app reports known triggers and unresolved conditions, plus the vertical elastic coefficient if the horizontal zoning factor was entered. |
| Method eligibility (§3) | Review ULS or SLS eligibility with the same Section 3 form used elsewhere in the three applications. Enter the structure's natural period independently of the oscillator period used to review the spectrum. |
| Code reference | Search §4 and open the figure and table pages in the government PDF. |

The desktop review calls the existing seismic hazard functions and SHA-verified Annex C transcription. The available Annex C rows are a subset of the official table. User inputs and calculated ordinates are local to the review window. The review does not modify a model, transfer loads, or invoke an analysis.

[Clause 4 matrix](../../../nbc105/clause_04_seismic_hazard_matrix.md) · [Government PDF, §4](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=42)
