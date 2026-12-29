# M0–M6 member checks by method

[33-window review and Preview50 spectra](../REVIEW_30/README.md) · [31-window composite review](../TAPER17_REVIEW_28/README.md) · [30-window sizing and plate study](../TAPER17_REVIEW_27/README.md) · [26-window review and M6 axial sensitivity](../TAPER17_REVIEW_26/README.md) · [24-window comparison](../TAPER17_REVIEW_25/README.md) · [21-window report and M0-M6 elastic checks](../TAPER17_REVIEW_24/README.md) · [19-window report](../TAPER17_PROGRESS/README.md) · [Archived 17-window member table](https://github.com/bikenshrestha2024/etabs-opensees-thesis/blob/main/docs/validation/20261228_TAPER20/Study20/MethodChecks17.csv)

The workbook and Word report below cover the first 17 windows. Studio uses the latest indexed member table. M5 Gorkha XY exceeds the whole-pier screen at storey 2. The 2.691470 bar calculation is excluded because the RC stress check provided no valid area. [ReviewChecks.csv](../REVIEW_30/ReviewChecks.csv) shows the screening and reference results after that exclusion.

[Excel workbook](Depth650_M0-M6_ESM_MRSM_NLTHA_Taper17_FVD_2026-12-28.xlsx) · [Word report](Depth650_M0-M6_ESM_MRSM_NLTHA_Taper17_FVD_2026-12-28.docx) · [Summary by method](Summary.csv) · [Studio tab 12 data](MethodChecks.csv) · [Source and validation records](https://github.com/bikenshrestha2024/etabs-opensees-thesis/tree/main/docs/validation/20261228_TAPER20)

**The original P36 study has no exceedance in the direct elastic checks reviewed here. Nonlinear acceptance remains open.** In Studio, choose the method and the limit state before reading a ratio. Screen D/C compares demand to that project limit. A reference ratio can describe first yield, a separate design rule or an alternative load path. It must be reviewed against its own basis. Missing or absent values convey no pass.

| P36 analysis | Coverage | Highest value in the named check |
|---|---|---|
| Gravity | 73 direct screens and 14 plate estimates | Column P–M–M 0.465742 |
| ESM | 87 ULS comparisons and 87 SLS force sensitivities | ULS beam flexure and torsion 0.999757 |
| MRSM | 73 ULS screens, 14 ULS plate estimates and 87 SLS force sensitivities | ULS coupling-beam diagonal steel 0.960112 |
| Independent frame | 56 direct screens across first-order and P–Δ cases | Beam flexure and torsion 0.993493 |
| NLTHA | 17 short windows. 323 screens within limit, 195 above reference, 89 within reference, six missing, 17 absent | First-yield ratio 17.313 at M1 beam 403, Loma Prieta XY, storey 13 |

[Elastic rows](LinearChecks.csv) keep raw calculation labels. The Studio view separates all SLS strength sensitivities from the ULS direct screens. Full design requires additional mechanism, joint, anchorage and material checks. Velocity-dependent FVD demand is available only in the dynamic histories. [17 windows](Windows.csv) comprise both Loma Prieta orientations for M0–M6 plus Gorkha M0 XY and YX and M1 XY. The 16-window screenshot sorted above-reference rows first.

[Beam 287](Beam287.csv) reaches 6.99274 times yield strain on segment 100397, and 9.12163 at its support. At the damper apex the maximum is 0.168. [Window maxima](BeamWindows.csv) search all 56,100 beam segments across those runs. [M5 wall](WallM5.csv) and [276 matching samples](WallSamples.csv) show why composite shear and the extrapolated RC reinforcement area require review. Repeat M0–M5 Loma Prieta XY for all plate forces. Repeat M0 Loma Prieta YX and Gorkha YX for the three missing components.

**Taper17 is separate.** [M0 and M1 ULS](Taper17_ULS.csv) satisfy the recorded drift and mass screens. The two M0 [static beam flags](Taper17_Local.csv) remain on the original trial. [Seven bar and link options](Taper17_Trial.csv) include Ø40. Check 4Ø36 per face with six-leg Ø12 middle links at 250 mm, verify wall anchorage and re-solve before adoption. No Taper17 NLTHA outcome has been inferred. [Nepal diameter availability](https://premiersteel.com.np/images/setting/file/67a1093bc61d221f2a17dd0aa5999c63.pdf#page=3) does not certify a particular Fe550 order.

[Damper histories](FVD_baseline.csv), [candidate splits](FVD_shortlist.csv) and [4,091 schedules](FVD_splits.csv) retain measured motion. M6 at 5,700 / 4,700 increases calculated work by 1.69% XY and 1.59% YX with increased apex load. Keep 5,200 for the reference study. The separate full-building M6 comparison at axial multipliers 0.00001 and 1.0 has reached XY transient analysis. The isolated study will check YX next. No change to the original campaign.

The method and member criteria follow [NBC 105:2025 §§3.2, 7.3–7.5, 9.3.3 and Annex A §5.2](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf). Supplementary references include [PEER 2017 §6.8 and Appendix E](https://peer.berkeley.edu/sites/default/files/final_tbi_report_10.9.2017_0.pdf), [AISC 341-22 H6](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=180) and the [OpenSees Maxwell model](https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html).

## Taper17 M1 review

The [113 method rows](Taper17_Methods.csv) cover M0 and M1. Of these, 42 meet their strength screen and 70 fall within a reference. One M0 ESM envelope includes the two previously flagged wall ends. The M1 [spectrum drifts](Taper17_Periods.csv) reached 0.5482% X and 0.6553% Y at ULS, and 0.1079% X and 0.1324% Y at SLS.

- The [M1 bar trials](Taper17_M1_Trial.csv) leave the existing 3Ø40 ends within their fixed-force checks. Four Ø40 bars per face with the original middle links would exceed the link screen.
- The [middle link sensitivity](Taper17_Links.csv) shows beam 402 at 0.999750. At unchanged forces, four-leg Ø16 links at 200 mm give 0.799800. The change remains provisional.
- [Review evidence](https://github.com/bikenshrestha2024/etabs-opensees-thesis/tree/main/docs/validation/20261228_TAPER20/M1Review) includes the independent frame, strength hierarchy, wall and brace results. Verify short piers, anchorage, buckling and composite force transfer before drawing conclusions about design acceptance.
