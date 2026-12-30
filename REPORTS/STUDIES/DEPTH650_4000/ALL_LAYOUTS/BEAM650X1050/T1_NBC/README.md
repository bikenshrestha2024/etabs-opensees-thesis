# M5 Trial 1 · Receiver beams at storeys 13 and 25

Use the running T1 Gorkha XY interval to check the brace pair and beam together. This note compares assumptions using the same 56 installed reinforcement layouts. The result is sensitive to how much compression the buckled diagonal retains. **No nonlinear result or whole-building pass is inferred.**

| Storey | Beams | Peak Fe500 at 30% | Peak Fe500 at zero | Peak Fe550 at 30% | Peak Fe550 at zero | Lowest Fe550 apex load at unity |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 13 | 28 | 0.99476 | 1.41402 | 0.91207 | 1.29647 | 6,316 kN |
| 25 | 28 | 0.98521 | 1.40255 | 0.90432 | 1.28740 | 6,368 kN |

The [56 beam calculations](Receivers.csv) reproduce the [published T1 pull ratios](../OUTRIGGER_BEAMS_30/Beams.csv) within 1e-10 using the design routine’s Fe500 default. All 168 zones in the running reinforcement file use Fe550. The same geometry, M45 concrete, CHS 406.4 × 20 and gravity forces are held fixed. At either grade, all 56 clear the 30% screen and all 56 exceed unity in the zero-compression bound. The ordinary maximum across all receiver checks, 0.998904, includes other limit states. Changing steel grade in the pull calculation alone cannot settle shear, column demand or the order of yielding.

## Reproduce the comparison

For each 950 × 1,150 mm beam, use the installed bar areas and distances from the compressed face. Use bottom compression at the supports and top compression at midspan. Take the moment at zero axial force on the [section interaction curve](../../../../../../components/nbc105/rc_section_design.py). A missing reaction couple at a wall end contributes zero under the [existing mechanism](../../../../../../components/nbc105/reinforcement_design.py). With clear lengths a and b to either side of the apex, compute the following quantities.

- Lever arm L = ab/(a+b). The gravity moment G uses the 1.0D + 0.5L load case. Multiply the maximum simple-span gravity shear by the square of the clear span and divide by four times the centreline span.
- Capacity C = Mmid + (b × Mstart + a × Mend)/(a+b). The screening ratio is (P × L + G)/C. The corresponding apex load at unity is (C − G)/L.
- The [trial method](../../../../../../docs/validation/20261230_OUTRIGGER_BEAMS/README.md) gives P = 5,752.398 kN with 30% residual compression and 8,217.711 kN with zero. Neither value is a recorded earthquake demand. The published alternative of 1.22562 also changes the adjacent seismic actions and reselects reinforcement. Keep that check separate.

## NBC 105:2025 and the next comparison

- [Annex A §4.1](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=83) limits depth to a quarter of the clear span for beams in its scope. The shortest reported span is 4.70 m, giving 1,175 mm. The compressive stress threshold is 3.6 MPa or 3,933 kN for this section. All 24,304 saved axial entries across 248 segments, two ends and 49 combinations are zero. Of these, 16,368 are ULS and 7,936 SLS. Confirm the axial load path before using the zero values to classify a member. The nonlinear setup separately uses 0.00001 EA.
- The [X stiffness ratios](../OUTRIGGER_BEAMS_30/Response.csv) are 0.70550 at storey 12 against 0.70 and 0.77811 at storey 11 against 0.80. The latter triggers the soft-storey classification under [§5.4.1.2](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=56). This classifies the system. It does not measure the capacity of an individual beam.
- [Annex B §§6.1–6.2](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=116) address steel braced frames. Check brace buckling and yielding in time order against receiver beam and column actions. Keep the 2.75 adjacent-member sensitivity explicit for the mixed RC and steel model. The 30% assumption is a scenario in the trial.
- Pair M5 Gorkha XY 41.785–49.285 s only with the corresponding L5R40 window when both have finished. T1 changes 56 beams and reinforcement in 110 piers. Both use the 600 mm gross wall with 55 mm plates on storeys 1–5 and 36 mm above. Compare signed simultaneous plate and RC shear, apex loads, drift and member flags. M5 has no dampers. Use a separate damped layout for FVD response.

## Input identities

Job `OutriggerBeamsT1_M5_Gorkha_XY_ULS_1`. The motion and settings match the planned L5R40 window, including 0.0025 s nominal step, 2.5% damping and 1e-7 displacement tolerance.

| Input | SHA-256 |
| --- | --- |
| T1 model | `d6c705a1ad73f9104601df96e5c2769df89ef9ba6430c8e64f73026c79ea4c2d` |
| T1 design table digest | `5c1483b9961a05b0ea6c4570c1f808fac7dff10277e17ae6bf61a4ac48a00aff` |
| Installed reinforcement | `246071dcb34ecaeea7b9fcfdf4d71780e7c0d2cd01f200560a3a6bd23478cae3` |
| Original Beams.csv | `049f7c9014a82430a205b98cdc34972fa27cc771c2cc75756e6340b815e5cd8a` |
