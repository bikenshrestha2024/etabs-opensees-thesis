# M0–M6 recorder review and cracked beam torsion sensitivity

The seven layouts keep the original framing lines, openings and wall footprint. This comparison changes torsion relative to [Fixed E](../20261224_FIXED_OPENINGS/README.md). The [Fixed F guided opening study](../20261224_GUIDED_OPENINGS/README.md) used a different coupling panel law. Its 394 pier and 356 coupling beam flags were ULS MRSM envelope checks. Gravity alone exceeded neither reference. Comparing F with G changes two assumptions.

## Matched ULS comparison

| Layout | Piers over E | Piers over G | G peak ratio | Beams over E | Beams over G | G peak ratio |
|---|---:|---:|---:|---:|---:|---:|
| M0 | 60 | 60 | 1.561 | 60 | 60 | 2.095 |
| M1 | 54 | 54 | 1.644 | 56 | 56 | 2.215 |
| M2 | 60 | 60 | 1.563 | 60 | 60 | 2.096 |
| M3 | 60 | 60 | 1.663 | 64 | 64 | 2.239 |
| M4 | 64 | 64 | 1.579 | 56 | 56 | 2.122 |
| M5 | 72 | 72 | 1.729 | 72 | 72 | 2.324 |
| M6 | 72 | 72 | 1.589 | 60 | 60 | 2.135 |

All 442 tension pier and 428 coupling beam flags persist at the same locations. Maximum absolute changes in enveloped shear were 5.022 kN and 1.662 kN respectively. The critical M5 pier at X12_Z7.6-9.9_X6-8 reaches 2765.88 kN against 1600 kN. The M5 coupling beam at X12_Z9.9_gap8-10 reaches 3486.09 kN against 1500 kN. At fixed force these require 42.2% and 57.0% reductions respectively. No stiffness setting in this comparison resolves the design issue.

| Family | Piers above reference | Coupling beams above reference |
|---|---:|---:|
| ULS gravity | 0 | 0 |
| ULS ESM | 631 | 496 |
| ULS MRSM | 442 | 428 |
| SLS ESM | 472 | 476 |
| SLS MRSM | 336 | 412 |

All 28 [direct cases](Direct.csv) matched their [storey profiles](Storeys.csv). The highest SLS Y edge drift reached 0.2841% in ESM and 0.1605% in MRSM. The corresponding ULS maxima were 1.9015% and 0.8623%. Minimum reported modal participation was 93.44%. The seven gravity cases balanced to within 2.3e-9 kN. The report checked 343 numerical combinations, identified 49 inapplicable combinations and indexed 2415 recorder files. [Peak actions](PeakActions.csv) gives 990 signed extrema with their cuts and cases.

[Core](Core.csv) gives the shear cut and the case that set the minimum axial force separately. [ShearByMethod](ShearByMethod.csv) compares each family against the same member ceiling from the ULS gravity and MRSM envelope. Members can appear in several families. SLS rows are diagnostic ratios against this ULS reference. ESM serves as a diagnostic for this tower. [Changes](ShearChanges.csv) and [locations](Locations.csv) distinguish repeated checks from physical locations.

## Assumptions and limits

- Government of Nepal, *NBC 105:2025 Seismic Design of Buildings in Nepal*, [§3.4, Table 3-1, printed p. 19](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=39). The 10% cracked torsional stiffness recommendation applies to compatibility torsion. This study tests 42 candidate two-sided interior beams with column supports, excluding transfer bays and wall and brace connections. Their load paths still need individual engineering review. All other torsional properties stay as in E. No blanket release is applied.
- ULS and SLS respectively use beam flexure factors 0.35 and 0.70, columns 0.70 and 0.90 and cracked wall factors 0.50 and 0.70. The coupling panel applies the beam factors to E. A scalar shell change also affects axial and shear stiffness. [PEER TBI Working Group, Guidelines for Performance-Based Seismic Design of Tall Buildings, v2.03, Table 4-3](https://peer.berkeley.edu/sites/default/files/publications/tbi-working-group-led-by-co-chairs-ron-hamburger-and-jack-moehle_10.9.2017.pdf#page=73) provides a separate comparison. Neither proxy establishes the actual stiffness of a joint.
- Bureau of Indian Standards, *IS 16700:2023 Criteria for Structural Safety of Tall Concrete Buildings*, §7.2(d) for [initial P–Delta cases](Initial.csv) and §8.5.8, printed p. 13, with IS 456:2000 Table 20 for supplementary shear checks. The M45 reference is 4 MPa, reduced to 2 MPa for tension piers and coupling beams. The beam calculation uses full depth as an optimistic bound. Extra reinforcement cannot remove a nominal stress exceedance alone. Check section forces, effective depth, force transfer, confinement, anchorage, capacity design and [NBC Annex A §§5.2–5.6 and Fig. 5-1](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=99) before drawing design conclusions.
- The 32 physical supports, 1D + 1L gravity check and separate NBC Table 5-1 seismic weights remain in place. The user confirmed no applicable snow, static liquid, earth pressure or §4.3 vertical triggers. [Design combinations](Combinations.csv) are distinct from the eight initial stability cases per layout.

## Using the records

Run the [matrix](../../source/components/model/linear_layout_matrix.py.md) with the seven case folders under one root and the matching baseline. Add one `--history` per saved run, pointing to the elastic case directory or a nonlinear orientation folder.

```text
python -m components.model.linear_layout_matrix ROOT --core --baseline BASELINE --reports --open
```

The local review links the indexed CSV files, Excel dashboard and Word report. Regenerate both Studio companions after publication. Their model and configuration hashes bind the review to the selected case. The projects support inspection. The direct OpenSeesPy workflow executes the analysis. Raw private model files and absolute paths stay local.

- Match axial force, both shears, torsion and both bending moments using the local axes and cut faces. Inspect the accompanying section file for simultaneous signed static actions. CQC component maxima do not form a simultaneous force vector. Coupling beam cuts include both ends and a centre station in the direct gravity and modal records. Openings are identified through the adjoining piers and coupling beams.
- The [OpenSees element recorder](https://opensees.github.io/OpenSeesDocumentation/user/manual/output/ElementRecorder.html) depends on the element response. Axial devices provide axial force, stroke, velocity and energy where recorded. The joint carries the projected loads. No artificial device moment is assigned. Inspect nonlinear core and cover bindings, corner bars, panel steel and concrete and the unavailable response list before comparing material states. Elastic actions alone cannot establish yielding or confinement.
- The separate M6 Kobe XY nonlinear snapshot through 32.485 of 40.94 seconds has 81 of 225 piers exceeding the NBC stress screen and 94 of 100 hinges reaching yield or beyond. A second XY run through 4.995 seconds has 28 pier flags and 53 hinges at yield or beyond. It includes 6950 sampled classifications with one saved beam curvature. These runs use another model. Neither provides a matching completed nonlinear comparison for G. Do not combine their histories or interpret yielding alone as failure.
- [M3 timing comparison](Benchmarks.csv) used the same response definitions. Reusing the modal basis took 122.115 versus 146.400 seconds at ULS and 120.468 versus 144.075 seconds at SLS. Each pair of 95 CSV outputs matched byte for byte. The measurement applies only to this MRSM comparison.
