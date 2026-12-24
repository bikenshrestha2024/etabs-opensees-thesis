# Damper replacement review

Calculated evidence. The decisions at the end belong to the responsible engineer.

## 1. Steel braces replaced by dampers

Outrigger at Storey 13. Drift in percent.

| Layout | State | Method | Axis | Bare M0 | Steel braces | Braces removed | With screened damping | Change from steel % | Limit |
|---|---|---|---|---|---|---|---|---|---|
| M2 vs M1 | ULS | ESM | X | 0.888 | 0.732 | 0.888 | 0.888 | +21.4 | 2.500 |
| M2 vs M1 | ULS | ESM | Y | 1.772 | 1.364 | 1.773 | 1.773 | +29.9 | 2.500 |
| M2 vs M1 | ULS | MRSM | X | 0.627 | 0.555 | 0.627 | 0.589 | +6.2 | 2.500 |
| M2 vs M1 | ULS | MRSM | Y | 0.864 | 0.759 | 0.864 | 0.805 | +6.1 | 2.500 |
| M2 vs M1 | SLS | ESM | X | 0.151 | 0.138 | 0.151 | 0.151 | +9.7 | 0.600 |
| M2 vs M1 | SLS | ESM | Y | 0.267 | 0.227 | 0.267 | 0.267 | +17.3 | 0.600 |
| M2 vs M1 | SLS | MRSM | X | 0.116 | 0.106 | 0.116 | 0.109 | +2.6 | 0.600 |
| M2 vs M1 | SLS | MRSM | Y | 0.161 | 0.147 | 0.161 | 0.150 | +1.9 | 0.600 |
| M4 vs M3 | ULS | ESM | X | 0.888 | 0.709 | 0.772 | 0.772 | +8.8 | 2.500 |
| M4 vs M3 | ULS | ESM | Y | 1.772 | 1.321 | 1.538 | 1.538 | +16.4 | 2.500 |
| M4 vs M3 | ULS | MRSM | X | 0.627 | 0.542 | 0.581 | 0.556 | +2.7 | 2.500 |
| M4 vs M3 | ULS | MRSM | Y | 0.864 | 0.751 | 0.800 | 0.759 | +1.1 | 2.500 |
| M4 vs M3 | SLS | ESM | X | 0.151 | 0.134 | 0.143 | 0.143 | +6.4 | 0.600 |
| M4 vs M3 | SLS | ESM | Y | 0.267 | 0.222 | 0.246 | 0.246 | +10.7 | 0.600 |
| M4 vs M3 | SLS | MRSM | X | 0.116 | 0.105 | 0.110 | 0.106 | +1.3 | 0.600 |
| M4 vs M3 | SLS | MRSM | Y | 0.161 | 0.146 | 0.153 | 0.145 | -0.3 | 0.600 |
| M6 vs M5 | ULS | ESM | X | 0.888 | 0.695 | 0.753 | 0.753 | +8.3 | 2.500 |
| M6 vs M5 | ULS | ESM | Y | 1.772 | 1.310 | 1.529 | 1.529 | +16.7 | 2.500 |
| M6 vs M5 | ULS | MRSM | X | 0.627 | 0.551 | 0.577 | 0.542 | -1.7 | 2.500 |
| M6 vs M5 | ULS | MRSM | Y | 0.864 | 0.765 | 0.805 | 0.750 | -2.0 | 2.500 |
| M6 vs M5 | SLS | ESM | X | 0.151 | 0.133 | 0.141 | 0.141 | +6.2 | 0.600 |
| M6 vs M5 | SLS | ESM | Y | 0.267 | 0.219 | 0.244 | 0.244 | +11.8 | 0.600 |
| M6 vs M5 | SLS | MRSM | X | 0.116 | 0.106 | 0.110 | 0.105 | -0.7 | 0.600 |
| M6 vs M5 | SLS | MRSM | Y | 0.161 | 0.146 | 0.153 | 0.144 | -1.3 | 0.600 |

A viscous damper has no static stiffness, so the equivalent static method shows the full loss.

## 2. Beam-midpoint joint

| Layout | Beam cage | Pull kN | One face yields kN | Whole cage yields kN | Pull / whole cage | Lift kN | Bending ratio pinned | fixed |
|---|---|---|---|---|---|---|---|---|
| M2 | Joint study trial, 6 x 32 mm per face | 3175 | 2413 | 4825 | 0.66 | 633 | 0.58 | 0.29 |
| M2 | Nonlinear model template, 4 x 16 mm per face | 3175 | 402 | 1206 | 2.63 | 633 | 3.17 | 1.59 |
| M4 | Joint study trial, 6 x 32 mm per face | 2959 | 2413 | 4825 | 0.61 | 623 | 0.57 | 0.28 |
| M4 | Nonlinear model template, 4 x 16 mm per face | 2959 | 402 | 1206 | 2.45 | 623 | 3.12 | 1.56 |
| M6 | Joint study trial, 6 x 32 mm per face | 3029 | 2413 | 4825 | 0.63 | 625 | 0.57 | 0.29 |
| M6 | Nonlinear model template, 4 x 16 mm per face | 3029 | 402 | 1206 | 2.51 | 625 | 3.13 | 1.57 |

Gravity and frame actions act at the same time and are not in these ratios. Still missing:

- Approved beam cage, steel grade, continuity, development lengths and splices
- Bearing, concrete strut, nodal confinement, splitting and breakout resistance
- Concurrent gravity, frame, diaphragm and device actions with connection eccentricity and design combinations
- Pin, gusset, weld, bolts, embedded plate, anchor group geometry and cyclic strengths
- Verified nonlinear histories and qualified maximum device properties

## 3. Damper ratings

| Layout | Cd | Force bound kN | At 1.3 speed kN | Limit kN | Stroke mm | At 1.3 mm | Limit mm | Within |
|---|---|---|---|---|---|---|---|---|
| M2 | 4800 | 2449 | 2720 | 3000 | 42.0 | 51.6 | 125 | yes |
| M2 | 5000 | 2547 | 2829 | 3000 | 41.9 | 51.5 | 125 | yes |
| M2 | 5200 (proposed) | 2645 | 2938 | 3000 | 41.7 | 51.3 | 125 | yes |
| M2 | 5471 | 2777 | 3084 | 3000 | 41.6 | 51.0 | 125 | NO |
| M4 | 4800 | 2248 | 2497 | 3000 | 40.1 | 49.1 | 125 | yes |
| M4 | 5000 | 2340 | 2599 | 3000 | 39.9 | 48.8 | 125 | yes |
| M4 | 5200 (proposed) | 2432 | 2701 | 3000 | 39.7 | 48.6 | 125 | yes |
| M4 | 5471 | 2557 | 2839 | 3000 | 39.4 | 48.2 | 125 | yes |
| M6 | 4800 | 2318 | 2574 | 3000 | 38.0 | 46.4 | 125 | yes |
| M6 | 5000 | 2412 | 2679 | 3000 | 37.8 | 46.1 | 125 | yes |
| M6 | 5200 (proposed) | 2506 | 2783 | 3000 | 37.5 | 45.8 | 125 | yes |
| M6 | 5471 | 2632 | 2924 | 3000 | 37.2 | 45.3 | 125 | yes |

Leg tube 350 x 16, 4.84 m. Slenderness 35 (limit 148), design compression 6080 kN, ratio 0.48. The damper body and clevis need the maker's data.

## Decisions

| Question | Decision | Reviewer | Date | Basis |
|---|---|---|---|---|
| Replace the steel braces with dampers |  |  |  |  |
| Beam-midpoint joint |  |  |  |  |
| Damper force and stroke rating |  |  |  |  |
