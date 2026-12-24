# NBC 105:2025 §5 Dynamic Characteristics of Structures

Open **NBC 105:2025 §5 · Dynamic Characteristics of Structures** in the converter's NBC menu, the Tcl-capable Studio **Run Analysis → Linked analysis case** list, or the OpenSeesPy Studio **Analysis Cases** list. In either Studio, select **Open NBC reference**.

| Tab | Review |
| --- | --- |
| Periods | Measure H from roof and base elevations with the reviewed Figure 5-1 basement condition. Choose the empirical system and enter the first-storey effective wall areas and lengths for the direction when applicable. Enter an independently reviewed Rayleigh period or provide the low-to-high floor rows of seismic weight, elastic untwisted centre-of-mass displacement, and applied lateral force. The adopted period requires both bases. |
| Periods, saved floors | **Load floor table of a saved Rayleigh check…** fills H and the Wi, di, Fi rows from one `Rayleigh_<state>_<axis>.csv`. Add the wall areas and press **Check fundamental period**. [Rayleigh check](../nbc105/rayleigh_check.py.md) |
| Seismic weight | Compute a single level's Table 5-1 Wi in kN from dead, storage, other, and roof live loads. Enter zero for absent categories. Full gravity uses its separate 1D+1L case. |
| System factors | Look up all 21 Table 5-2 entries by row, independently for X and Y. Confirm system and detailing eligibility from the project. The code references also cover flat slabs with ductile walls and columns resting on beams. |
| Irregularity | Screen reviewed storey pairs, floor-edge response, geometry, or offsets. A check applies to the input pair, direction, or location. For mass and diaphragm stiffness, the review reports both percentage denominators and uses the existing lower-value basis. |
| Drift and eccentricity | Check reviewed design drift for the chosen limit state. Calculate ESM/MRSM design deflection, SRSS separation before construction tolerances, and signed accidental offsets. Enter the design drift at the correct §3.4 stiffness and response basis. |
| Method eligibility (§3) | Use the same method screening form that opens from Section 3. Enter the reviewed building period, regularity, and torsional sensitivity. |
| Code reference | Search Sections 5.1–5.6. Printed pages 28–37 correspond to PDF pages 51–60. |

The review uses the canonical Section 5 module. Input values stay in the window and do not write model data or run OpenSees. The vertical geometric check shares the strict ratio predicate used by the existing static response report.

[Section 5 calculations and source details](../nbc105/clause_05_dynamic_characteristics.py.md) · [NBC 105:2025 Section 5](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=51)
