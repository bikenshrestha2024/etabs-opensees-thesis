# storey_stiffness_profile.py — storey stiffness against height and the soft-storey screen

[`storey_stiffness_profile.py`](../../../../components/validation/storey_stiffness_profile.py) collects storey
stiffness profiles and screens each one for a soft storey. It adds no new method: the screen is the repository's
existing [`response_checks.irregularity`](response_checks.py.md), the same function the irregularity model review
uses.

## Code basis

| Item | Source |
|---|---|
| Soft storey: stiffness below 70% of the storey above, or below 80% of the mean of the three storeys above | NBC 105:2025, §5.4.1.2 (Soft Storey), printed p. 33 |
| Definition of a soft storey | NBC 105:2025, §1.3 (Definitions), printed p. 5 |
| Weak storey (strength), not covered here | NBC 105:2025, §5.4.1.1, printed p. 33 |

The thresholds 0.7 and 0.8 live in `response_checks.irregularity`. They are not repeated in this module; the
result only reports them.

## Where the stiffness comes from

* **Model review** (`profiles_from_review`). `irregularity_review.run_model_review` builds the elastic model
  preloaded with the seismic gravity state. It applies a centred lateral load of 1% of the seismic weight,
  distributed with the k exponent from the workbook period. Storey stiffness is the secant storey shear divided by
  the interstorey displacement of the diaphragm masters, for SLS and ULS, X and Y. One profile per limit state and
  axis.
* **Storey table** (`read_table`, `profiles_from_rows`). Any CSV with a case column (`variant`, `case` or
  `limit_state`), an axis column (`direction` or `axis`), a storey column (`storey`, `story_number` or
  `storey_number`) and a stiffness column (`stiffness`, `story_stiffness_kN_per_m` or `storey_stiffness_kN_per_m`).
  Launcher 40's `Storey_Response.csv` gives one profile per stiffness variant; M6 cut tables work the same way.

The two routes use different reference loads: the review loads about gravity with the k-exponent profile, while
launcher 40 uses an m·h profile without gravity. Compare ratios within one route, not stiffness values across routes.

## Rules

* Storeys are sorted bottom to top and must be consecutive. A duplicate or a gap raises `ValueError`, because the
  screen compares each storey with the rows directly above it.
* A blank, zero, negative or nonfinite stiffness becomes `None`. Those storeys, and storeys whose comparison needs
  them, are `NOT EVALUATED`.
* The top storey has no storey above and is reported as `TOP STOREY`.
* A storey is `IRREGULAR` if either ratio fails, otherwise `PASS`.

This is a diagnostic stiffness screen, not engineering acceptance and not a strength check.
