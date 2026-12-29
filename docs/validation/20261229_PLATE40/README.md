# Isolated M5 coupling inputs

Open **Plate comparison.cmd** in the project or select **16 Plate comparison → Coupling beams** in either Studio. The table reads validated CQC files by case, sorted by peak shear within each model. Each case includes 100 beams and both directions. The table only displays complete, available inputs. A live analysis folder takes priority on the analysis PC.

Each case has a raw solver JSON, a compact receipt with the raw file digest, and a CSV with axis shears in kN. The receipt identifies the exact model and config. A CQC value is an input to the hinge model. The method removes gravity loads and omits base shear scaling, P–Δ and accidental eccentricity. Keep these values separate from the scaled MRSM checks and the nonlinear time histories.

For the 55 mm lower band with 36 mm above, the largest unscaled X input is 2,797.43 kN at beam 844 on storey 4, bay W42. At this location the Y input is 48.45 kN. See [Review 40](../20261229_REVIEW40/README.md) for the three matched models and recorded wall forces.
