# Period mismatch and brace steel: literature check (2026-12-11)

Status: **analysis note, no value changed.** Items marked ASSUMPTION are mine, not from a paper.

## 1. Period mismatch (Cd sized for 2.4012 s, nonlinear model 2.0 s)

What the code does (`fvd_screening_from_model.screen_linear_fvd`, [REF L116 Tan 2014; L158 K rule]):
- The Tan optimum **Cd does not use the modal period**. It uses the analytic core-outrigger inputs: height, mass per height, core EI (ULS factor 0.5), column EA, arm and outrigger position. Re-running the screen with 2.4012, 2.0388 and 2.0055 s gives **identical Cd** (734,889 kN s/m X; 658,870 Y). Only **K** moves (+3.8 %: 467,993 to 485,838 kN/m X; 455,211 to 474,104 Y), because the series rule uses omega.
- So the 15 % period gap is not what drives Cd. The real gap is the **analytic basis**: the Tan model is a flexural core cantilever with outriggers. With the exported core EI and mass its first period is **4.05 s (X) and 6.09 s (Y)**, while the building models give 1.4 to 2.4 s (linear OpenSees X 1.7049, Y 2.4012; nonlinear initial modal X 1.4453, Y 2.0388). The building is far stiffer than the analytic core.

Sensitivity (ASSUMPTION: raise the core EI by (T_Tan / T_model)^2 so the cantilever matches the model period; Tan procedure otherwise unchanged):

| Dir | Basis | EI factor | Cd_opt vertical (kN s/m) | zeta_max |
|---|---|---|---|---|
| X | as screened | 1.00 | 841,538 | 0.076 |
| X | matched to linear OpenSees T 1.7049 s | 5.65 | 825,557 | 0.029 |
| X | matched to nonlinear initial T 1.4453 s | 7.86 | 761,415 | 0.022 |
| Y | as screened | 1.00 | 1,131,731 | 0.088 |
| Y | matched to linear OpenSees T 2.4012 s | 6.42 | 1,332,774 | 0.037 |
| Y | matched to nonlinear initial T 2.0388 s | 8.91 | 1,260,814 | 0.030 |

Reading:
- **Cd is robust** to the period mismatch: -9 % to +18 % across the bases. Keeping the screened Cd is defensible as a literature value.
- **The expected damping is overstated 2.5 to 3 times.** The screened zeta_max of 7.6 % (X) and 8.8 % (Y) falls to about 2.2 to 3.7 % once the core stiffness matches the building's actual period. Report the lower range, not the screen value, in the thesis.
- K should use the period of the model it runs in (nonlinear initial modal); the effect is +3.8 %.

Decision for you: keep Cd as screened and quote zeta_max 2 to 4 %, or rerun the screen with the matched EI (needs a code option; not added here).

## 2. Brace steel (fy 345 MPa, b 0.01)

What the repo says: `research_building_materials.MATERIAL_PARAMETER_REFERENCES['brace.fy_mpa']` already records 345 MPa as "user-specified assumed steel grade; not from a paper or mill test", with a 310.5 / 345 / 379.5 MPa (+/-10 %) sensitivity bracket that is analyst-chosen.

Literature checked (web search, 2026-12-11; I did not open the standards themselves):
- **ASTM A500 Grade C, square/rectangular HSS: minimum yield 50 ksi = 345 MPa** (Grade B rectangular 46 ksi = 317 MPa; round shapes are lower). AISC and the Steel Tube Institute recommend Grade C as the default for HSS ([STI: which ASTM to specify](https://steeltubeinstitute.org/resources/understanding-hss-material-specifications-which-astm-should-i-specify-for-hss/); [Atlas Tube: spec minimum yields of A500](https://www.atlastube.com/atlas-observer/what-the-spec-minimum-yields-of-astm-a500/)). So 345 MPa is the **nominal minimum** for A500 Grade C rectangular tubing, not an expected (probable) yield.
- **IS 4923 (Indian hollow sections, the likelier local product):** grades YSt 310 and YSt 355 (2017 edition adds 355; Amendment 2 adds 420 and 460); minimum yield equals the grade number ([IS 4923 listing](https://infralens.in/code/IS-4923), [Tata Structura 355 brochure](https://www.slideshare.net/slideshow/355-tata-structura-brochure-57777261/57777261)). **345 MPa is not an IS 4923 grade.** If the project tube is IS 4923, use 310 or 355 MPa.
- **b = 0.01:** no paper in the repo gives a post-yield ratio for SHS braces. The values on file are specimen or rebar values: Uriz and Mahin 2008 Steel02 b 0.003 (pipe specimen, `uriz2008.steel02.b`), Carreno A615 0.02 and A706 0.012 (rebar). 0.01 stays a modelling assumption.

Recommended (not applied; defaults unchanged under the repo rule): label the brace steel `ASTM_A500_GRADE_C_NOMINAL_MIN_ASSUMED`, and replace the +/-10 % bracket with fy 310 / 345 / 355 MPa and b 0.003 / 0.01 / 0.02 as the documented sensitivity. Confirm the real grade from the project drawings or mill certificate.

Back to the [consistency audit](../../docs/validation/20261211_CONSISTENCY_AUDIT.md) and the [hub](../../docs/00_NLTHA_WORKFLOW_HUB.md).

## Decisions implemented (2026-12-11, user: "do what's best for the thesis"; "Indian/Nepal standard priority, else international")

- **Damping:** primary lot keeps the as-published Cd (robust, -9 %/+18 %). Thesis text quotes added damping of about 2-4 %. Code option `screen_linear_fvd(..., matched_periods_s=...)` / CLI `--match-period DIR=T` added (default unchanged, test `MatchedStiffness` in `tests/test_fvd_lot2_setup.py`). Unsigned sensitivity lot: `engineering/proposals/fvd_tan2014_lot2_storey3_matched_stiffness_SENSITIVITY/`.
- **Brace steel:** baseline fy 345 MPa is relabelled as the source-model material Fe345 (all 112 `350*350*16 SHS` braces, from the section assignment audit); ETABS yield not exported, nominal only. Sensitivity bracket fy 310 / 345 / 355 / 379.5 MPa (IS 4923 YSt 310 and YSt 355 first, A500 Gr C 345 as international fallback, 379.5 = 1.1 x Fe345) and b 0.003 / 0.01 / 0.02 (Uriz 2008 and Carreno 2020 anchors, analyst bracket). Defaults unchanged. IS 4923 and A500 texts were not opened; confirm against the drawings.
