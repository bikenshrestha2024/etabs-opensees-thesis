# Trial F receivers on a 4.700 m clear span

**Retain both sizes as offline alternatives.** On the 36 column-to-column receivers, 1,175 mm square gives the lower peak stress ratio and avoids projected bar overlap with the column below. It uses the entire depth allowance under the adopted L/4 check and leaves only 2.5 mm between the closest projected beam and column bars. Both arrangements have unresolved transverse beam crossings. Neither is ready for a design release.

## Scope and results

The comparison uses the archived Preview50 actions for each layout M0–M6 and the corresponding Trial F cage. The 36 changed beams have 6.000 m between column axes, two 650 mm half-column widths and 4.700 m between faces. Eighteen are at 51.8 m, eighteen at 99.6 m. The four independent wall receivers 287, 295, 321 and 331 retain their Trial F assignments. The 1,250 mm original gross depth exceeds one quarter of 4,700 mm by 75 mm. This study applies the project's reading of NBC 105:2025 Annex A §4.1.1(c) as a gross depth check.

| Metric | 1,150 mm square | 1,175 mm square |
|---|---:|---:|
| Depth reserve to 1,175 mm | 25 mm | 0 mm |
| Beam-zone screens above 1 | 0 of 756 | 0 of 756 |
| Maximum shear and torsion stress / 4 MPa | 0.960759 | 0.917486 |
| Maximum apex mechanism ratio | 0.861534 | 0.838352 |
| Maximum link ratio | 0.493214 | 0.478970 |
| Minimum nonroof column / beam moment ratio | 1.346014 | 1.309649 |
| Minimum within-section bar clearance | 45.67 mm | 47.75 mm |
| Projected column overlaps | 16 of 72 | 0 of 72 |
| Transverse pair overlaps, aligned centrelines | 64 of 64 | 64 of 64 |
| Transverse pair overlaps, aligned tops | 32 of 64 | 60 of 64 |

M4 beam 361 at 51.8 m governs the stress check at its end and the mechanism at midspan. The vertical force from the active CHS imbalance is 8,217.71 kN. Gravity plus half of this force produces a 4,216.91 kN shear comparison before the project factor of 1.05. The resulting 4,427.75 kN controls over the 469.94 kN direct envelope. The torsion envelope is 70.30 kN·m. Shear and torsion envelopes may occur in different cases. The two alternatives yield 3.84304 and 3.66994 MPa. The peak vertical mechanism, transverse links and strength figures combine design envelopes and capacity checks.

M2 beam 259 at its start governs flexure plus torsion. The following are maxima for the modified zones. SLS rows compare the same resistance for context. They do not establish crack or deflection compliance.

| Flexure and torsion | 1,150 mm | 1,175 mm |
|---|---:|---:|
| Gravity | 0.102908 | 0.100448 |
| ESM ULS | 0.701585 | 0.684815 |
| ESM SLS | 0.626200 | 0.611232 |
| MRSM ULS | 0.562144 | 0.548708 |
| MRSM SLS | 0.507513 | 0.495382 |

M2 node 1322 along X governs the nonroof column-to-beam moment ratios. Both are above the project's 1.2 comparison. Each size has 60 touched joint axes per layout including 30 roof axes excluded from this ratio. The full-frame column P–M–M maximum is 0.629034 and governing column check is 0.937567. These checks use the existing columns and archived axial forces. The joint link result of zero is the excess above the concrete contribution in that calculation. Minimum confinement, bar continuity and development remain separate.

## Reinforcement and limitations

The unchanged Fe550 schedule has five Ø40 top bars throughout, five Ø40 bottom bars at each end and thirteen Ø40 bottom bars at midspan. Each side has three Ø20 bars. Nominal cover is 25 mm to the Ø16 eight-leg links at 75 mm. The project section model shifts the main bars inward by 65 mm at selected ends. The governing effective depths at 361 END are 1,024 and 1,049 mm. Projected clearances use straight longitudinal bars extended to the joint centre. Both overlap counts and positive gaps require actual routing, anchorage, bend, splice, tie, concrete placement and construction tolerance checks. Projection geometry is identical for all layouts and is reported once.

The changes only affect in-memory section calculations. The frozen model assumes zero beam axial force. No updated self-weight, stiffness, modal periods, redistribution, independent frame 25% checks, FVD forces at attachment, nonlinear history or cyclic detailing was calculated here. A missing apex result indicates no active CHS pair on these particular 36 receivers. Damper-only participation is outside this calculation. The screening method uses expected CHS tension without residual compression credit.

## Traceability

From the project checkout, point the script at the original outputs root and a fresh destination. All 49 action digests per layout must match Review 35. The existing signed combination reader reduces them to 25 groups. Use the project interpreter with NumPy and psutil. The script retains the project's memory gate, idle priority and single-thread arithmetic. The readback script only needs its adjacent CSV files.

```
python -B ../outputs/Study37/Span/span.py ../outputs ../outputs/Study37/SpanReproduction
python -B ../outputs/Study37/Span/verify.py
```

Sources.csv identifies the archived frame cages, model and input index. Summary.csv contains the 14 size-layout checks. Zones.csv contains 1,512 zone rows with method-specific flexural ratios. Joints.csv covers 840 affected joint axes including roof entries. Projections.csv stores one shared set of 136 pairs per size. The arithmetic readback checks loads, torsion stress, mechanism, governing ratios and joint moment ratios independently of the analysis files.
