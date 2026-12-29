# Can the embedded plate carry enough shear?

## M5 Gorkha XY at 47.4575 s

The original 36 mm plate and wall at the storey 2 cut Y12_Z4-8_X6-12@4 carried +32,558.54 kN in total. The pier and the single-pier line agree. The link shear extrema are zero. The signed plate shear across all accepted states spans −9,113.64 to +16,933.27 kN, so the coincident reinforced concrete (RC) shear must be at least +15,625.27 kN. The actual fraction of total shear carried by the plate at the peak cannot exceed **52.009%**. The coincident fraction remains unknown.

A 55 mm plate inside 600 mm leaves 545 mm of concrete. At unchanged total shear the project net RC stress reference permits 10,880.17 kN. That requires **21,678.37 kN or 66.583%** in the plate, at least 4,745.10 kN more than the largest observed positive plate shear. Assigning that fraction in a calculation would not establish that the wall develops it.

With plate yield stress assumed as 335 MPa for sensitivity, separate worst axial and moment envelopes leave 41,869.98 kN of in-plane shear capacity in the screening equation. The numerical interval for same-sign plate shear spans 66.583% to 100% at the recorded peak total. At the minimum share, the conservative interaction bound is 0.73459. At the entire total it is 0.82757. These values hold the original axial and bending envelopes fixed. They do not demonstrate transfer, anchorage or a physically attainable split.

| Signed P36 sample | Plate share | Share required for 55/600 | Plate N, kN | Plate M, kN·m | Interaction at required split, 335 MPa |
|---|---:|---:|---:|---:|---:|
| 47.445 s | 52.115% | 66.286% | −10,493.95 | −99,606.20 | 0.73205 |
| 47.465 s | 52.049% | 66.380% | −10,074.86 | −98,982.31 | 0.72704 |

The peak lies between these signed samples. No interpolation was used. Only 376 of 3,129 accepted states including the initial state have signed tuples. The old cut envelope lacks an at-peak split. Building, storey, support and energy histories do not preserve the component forces at this individual cut. The plate panel envelope also lacks a common timestamp.

## Independent recorder check

The original wall global-force recorder contains unsigned and signed component extrema. From the saved geometry and target order, RC elements 114047–114054 span the cut. Their 16 lower-node positive Y maxima sum to 17,191.2136 kN. The independent recorder could suggest a narrower interval. **Exclude that estimate from sizing.** In the 40-window cross-check, 170 cut-window pairs in 36 windows have at least one signed sample outside corresponding summed nodal ranges after allowing the link envelope, rounding and 0.01 kN tolerance. The largest discrepancy is 10.5075 kN. In 32 of 750 direct RC envelopes, an extreme also lies outside by up to 5.2124 kN. M5 Gorkha XY has one sample discrepancy on a different cut, X6_Z40-42.5_X16-18@40. The cause remains unverified. M5Nodes and the native or node estimate columns are diagnostic. No conclusion uses those extrema as true bounds.

## Forty-window comparison

All variants use the recorded P36 forces. No revised structure has been solved. The count unit is one cut in one short window. Ratios refer to project comparisons only.

| Variant | Unconfirmed arithmetic intervals among 12,750 with N and M | RC above reference among 9,300 direct or sampled pairs | Largest observed RC ratio |
|---|---:|---:|---:|
| 55 mm / 600 mm, 345 MPa | 74 | 1,461 | 2.024 |
| 55 mm / 600 mm, 335 MPa | 90 | 1,461 | 2.024 |
| Local 70 mm on 10 X piers, 55 elsewhere / 600 mm, 335 MPa | 0 | 1,486 | 2.024 |
| 70 mm / 600 mm, 335 MPa | 0 | 1,681 | 2.081 |
| 70 mm / 1,200 mm, 335 MPa | 0 | 0 | 0.976 |

Local thickening covers all six X piers on storey 1 and the four outer 2 m X piers on storey 2 to preserve symmetry. It leaves the governing M5 Y pier unchanged. A thicker plate in the fixed gross wall alone worsens the fixed-split RC comparison. The doubled wall thickness is an outer sensitivity only, outside the requested 600 mm geometry. The maximum observed ratio for 55 mm occurs at M4 Loma Prieta XY, X12_Z4-6.5_X10-14@4.

For 55/600 and 335 MPa all 7,650 zero-link pairs with signed N and M admit a numerical interval at every recorded sample. The smallest plate shear reserve above the share required to meet the RC reference is 3,892.05 kN at M6 Loma Prieta XY, X6_Z0-2.5_X6-8@0. The actual RC force still exceeds its reference in many samples. The 90 unconfirmed independent-envelope comparisons concentrate on storeys 1 and 2, with 83 and 7 respectively. Independent maxima need not coincide.

The 15,000 cut-window pairs include 2,250 without plate N and M and 5,700 without an isolated RC sample or direct RC envelope. The RC comparison uses 9,000 zero-link sampled pairs and 300 additional linked pairs with direct envelope data. Direct RC envelopes supersede sampled values where available. A separate sign-aware bound at maximum total shear exceeds the RC reference in 700 pairs including 697 zero-link and 3 linked pairs. The earlier magnitude-only bound found 378 zero-link pairs. Do not add counts from these overlapping checks.

## Method

Use L in mm, axial N and shear in kN, moment M in kN·m. For plate thickness t and gross thickness g the project reference is C = 0.8 L (g − t) × 0.62√45 / 1000. Define S = 0.9 fy t L / 1000, b = 4000 |M| / L and R = (b + √(b² + 4N²)) / 2. Solving the existing in-plane interaction for shear gives P = min(0.6 S, √((S² − R²)/3)). R > S precludes a fit at these N and M and is marked −1. The same-sign feasible plate magnitude at net shear Q lies between max(0, Q − C) and min(Q, P). This checks existence only. When Q is zero no fraction is defined.

At an exact signed peak T, plate extrema [p₁,p₂] and link extrema [l₁,l₂] imply RC in [T − p₂ − l₂, T − p₁ − l₁]. Intersect with any direct RC envelope. For an all-step sufficient test, use the upper bound on Q = |total − link| obtained from the signed ranges of total and link, tightened with available RC and plate ranges. Use independent maximum |N| and |M| to lower-bound P. Missing N or M stays blank. The recorded-sample margin uses synchronized N, M and Q at zero-link cuts. No fitted split was written into any model.

## Reproduction

From this folder with Python 3.12, NumPy and psutil on Windows, use the original outputs root and a fresh destination. The first command reads U55/Wall/Sources40.csv and verified native P36 histories. The second uses the saved results and U55 tables. Both run single-threaded at low priority.

```
python -B share.py ../.. ../SharingReproduction
python -B summarize.py ../.. ../SharingReproduction
```

Summary.csv contains layout and storey totals. Codes u55, nom, alt and wide designate 55/600 at 335 MPa, 55/600 at 345 MPa, 70/600 at 335 MPa and 70/1200 at 335 MPa. Local.csv covers selective thickening. Cuts.csv.gz retains cut-level evidence. M5.csv, M5Signed.csv and M5Nodes.csv isolate peak bounds, adjacent signed samples and the independent diagnostic. Sources.csv adds hashes for geometry, targets and nodal extrema. Review the material grade, connectors, slip, plate stability, boundary and anchorage demands and the rebuilt gravity, seismic and accepted-step responses before any design decision.
