# NBC 105:2025 §2 General Principles desktop reference

Open **§2 · General Principles** from the converter's **NBC 105:2025** menu, the NBC settings dialog or **37 · OpenSees Studio**. In the linked OpenSeesPy Studio edition, open **Analyze → Cases…**. In linked Tcl Studio, open **Run Analysis → Linked analysis case**. Select **NBC 105:2025 §2 · General Principles** and choose **Open NBC reference**.

- **Principles** searches §§2.1–2.5 and links each entry to its printed code page. For §2.4.2 the review preserves the printed §5.6 cross-reference and identifies §5.5.1 as the design-deflection section.
- **Performance review** lists the ULS and SLS evidence items and reference return periods. Marked items are local to the current window.
- **Diaphragm rigidity** uses §2.2.4 D on the signed displacement pairs you enter. Paste three columns without headers, separated by tabs or commas. Use unique point labels and horizontal displacements in metres. Each pair must refer to the same physical point, seismic action and direction in models that use actual in-plane flexibility and the rigid assumption. Review all applicable points and loading directions. A check of a subset applies only to those inputs.
- **Demand checks** calculate the §2.2.4 E directional connection demand and §2.2.5 B axial foundation tie demand in kN. Supply nonnegative force magnitudes from the applicable seismic conditions. Verify directional connection capacity and the foundation system using project evidence.

The notebook calls [the canonical §2 module](../nbc105/clause_02_general_principles.py.md). It operates in memory. Linked Studio retains its existing Qt model window and opens the same Tk notebook in a child process. Opening or using the notebook writes no model, case or result. See the [government PDF, printed pages 10–16](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=31).
