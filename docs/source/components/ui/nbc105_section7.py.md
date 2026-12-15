# NBC 105:2025 §7 Modal Response Spectrum Method desktop review

Open **NBC 105:2025 §7 · Modal Response Spectrum Method** from the converter's NBC menu, Tcl Studio's **Run Analysis → Linked analysis case**, or OpenSeesPy Studio's **Analysis Cases**. Both Studio editions use **Open NBC reference**. The converter's existing MRSM analysis controls also offer **Open §7 calculation review**.

| Tab | Inputs and results |
| --- | --- |
| ULS modal forces | Enter the reviewed dynamic spectrum ordinate C(Ti), the applicable Rμ and Ωu, and one storey's weight and signed mode shape ordinate per row. Review the effective weight Wi, base shear Vi, and signed storey forces in kN. |
| Participation and combination | Enter modes in extraction order for one direction, with frequency in Hz, incremental effective seismic mass as a percentage of total directional mass, one signed response quantity in consistent units, and whether the mode belongs to the horizontal resisting system. The table shows which modes contribute, cumulative coverage toward 90%, and the combined response. |
| Force-only scaling | Enter ESM V and MRSM VR for the same direction and limit state. Check the scale applied to any entered member force, storey shear, and base reaction. Drift and displacement retain their entered values. |
| Code reference | Find source pages and the §7.1 overstrength cross-reference. The printed text cites §5.4. The factors are in §5.3.3 and Table 5-2. |

The combination check uses only eligible modes below 33 Hz. It flags missing-mass correction for eligible extracted modes at or above 33 Hz. This follows the existing convention for exactly 33 Hz, where the print specifies only frequencies below and above the boundary. The displayed modal magnitude excludes a residual static response. Equal-damping CQC uses the same calculation as the production MRSM workflow. With SRSS, adjacent frequencies within 15% of the lower frequency form a group, overlapping groups are joined, and absolute effects are summed within each group before SRSS. This is the review's grouping convention for overlapping modes.

The entered data are used for the review only. Full-model missing-mass correction still requires a model-bound residual response and native validation.

[Clause 7 calculation implementation](../nbc105/clause_07_modal_response_spectrum.py.md) · [Missing-mass procedure](../nbc105/clause_07_missing_mass.py.md) · [NBC 105:2025 Section 7](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=63)
