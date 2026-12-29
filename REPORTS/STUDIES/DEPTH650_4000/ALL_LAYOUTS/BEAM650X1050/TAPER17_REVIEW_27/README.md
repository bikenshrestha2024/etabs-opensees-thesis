# M0–M6 sizing review across 30 P36 windows

[Excel](Depth650_Review_27.xlsx) · [Word](Depth650_Review_27.docx) · [Size register](SizeRegister.csv) · [All 2,553 locations](SectionDetail.csv) · [Evidence](../../../../../../docs/validation/20261229_TAPER27/README.md) · [Previous review](../TAPER17_REVIEW_26/README.md)

**Keep the production sizes unchanged.** These are short research windows. Gravity, equivalent static (ESM), response spectrum (MRSM) and nonlinear time history (NLTHA) belong to separate checks. Convergence and first yield cannot determine final design acceptance.

| Member | What the latest checks support |
|---|---|
| Beam | Cage17 changes 22 zones on 16 spans. Keep the additional storey 6 and 20 changes provisional pending wall anchorage, axial restraint and local shear checks. |
| Column | Cage17 changes 170 of 450 segments with the same 1300 mm square section. Recheck simultaneous P–M–M, fit and confinement. |
| Shear wall | M5 Gorkha XY storey 2 exceeds the whole-pier screen at 1.051821. The linked 2.691470 fallback comes from outside the RC stress limit. Required area is blank. Four other solid-wall comparisons have calculable deficits. |
| Plate | Compare 55/55/45/45/40 and 55/55/50/45/40 mm for storeys 1–5, then P36. At fixed actions and hypothetical uniform 335 MPa their peaks are 1.012270 and 0.987974. Verify the actual thickness-dependent grade. |
| Coupling beam | In M5 the signed ESM peak is 0.986192 against a separate-peak bound of 1.002185. Retain the existing diagonals for review. |
| FVD | Gorkha M6 YX shows positive work with mixed changes to shear and roof response. The M6 Loma Prieta XY axial trial has five core flags. Hold device choices until stiffness and piston response are verified. |
| Brace | CHS 406.4 × 20 remains the baseline. Reconcile material and buckling references with the load path and connection design. |

## Follow a result

- [Decisions](Decisions.csv) and [active members](LayoutDevices.csv) identify the locations, action to test and unresolved checks. [Manifest](Manifest.csv) separates production and trial identities.
- [P36 methods](MethodChecks.csv) contains 491 elastic rows plus 1,027 NLTHA rows. Filter by method, state, layout, record, direction and role. Of the nonlinear rows 574 are within screens and two exceed at the same pier. The other 451 rows include 313 above reference, 105 within reference, six missing and 27 inapplicable.
- [Taper17 methods](Methods.csv) groups 403 elastic results. [Layout review](LayoutReview.csv) separates strength screens from ESM and service comparisons. No Taper17 NLTHA results are claimed.
- [Window response](Response.csv), [input audit](ModalAudit.csv), [Gorkha layout comparisons](LayoutChanges.csv) and [plate sensitivity](WallSensitivity.csv) retain the record identity. The six shear-only windows cannot supply N–M–V. All eight partial recorder windows need complete repeats.
- [References](References.csv) explains how each source applies. The project plate interaction is a diagnostic. Establish eligible composite detailing, anchorage and connection transfer independently.

The full Northridge analysis remains conditional on resolving the outstanding checks. The trial sizes, reinforcement, force assumptions and solver settings have no effect on the seven active analyses.
