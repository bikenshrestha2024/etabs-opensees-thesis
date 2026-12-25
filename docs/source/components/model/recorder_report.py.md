# Recorder dashboard and report

The optional [opening comparison](core_review.py.md) adds seven Excel tables and a Word summary covering combined-design and adjacent-member flags. Blank FVD capacity cells denote an untested device. Use the pin table for supporting frame actions. OpeningDemands gives independent peak magnitudes from design records. Members are counted once across zones or joint directions, even when their number of zones changes. OpeningDetail lists the supplied IS 16700:2023 §8.5.8 shear comparison and NBC Annex A §5.5 diagonal triggers separately.

The steel slenderness table treats both V orientations under NBC 105:2025 Annex B Eq. 6.1.2. The beam-apex pin tables concern the separately assigned FVDs.

The Excel dashboard and Word report separate geometry, ordinary strength and the [amplified brace-neighbour check](core_review.py.md). Each method can flag the same physical member. Read TrialBars only as a sensitivity.

Use StoreySizes to locate each level, MemberSizes to find individual source objects and Devices to review proposed FVD parameters. MemberChecks links the separate ULS ESM and MRSM checks. SteelBraces is a conditional comparison. Transfer lists the selected M3 pilots and their matched controls. See the [method and scope](core_review.py.md).

SectionRanges links the full signed frame and wall CSVs. PinActions filters those rows to incident frame cuts at proposed inverted-V nodes. The Word table compares absolute apex demands from separate cases. OpenSeesMesh links the [solver inventory](linear_domain.py.md) when available. Keep the case folders in place for local hyperlinks.

[Source](../../../../components/model/recorder_report.py) · [Input checks](recorder_audit.py.md)

From **Run all checks** use **M0–M6 recorder dashboard · Excel + Word** after all seven gravity, ESM and MRSM runs. For a history snapshot use **Include a separate history** and select Full_Recorder_Index.json in the XY or YX directory. For a completed elastic tower choose the index beside Completed.json. Repeat for each separate run. From either Studio use the linked results page after refreshing the case. The native Run button does not reproduce this multi-model workflow.

```powershell
python -m components.model.linear_layout_matrix STUDY --core --reports --baseline MATCHED_REFERENCE --history RUN/NONLINEAR_RC/XY --open
```

The baseline and history switches are optional. Use the configured conda environment with numpy, openpyxl, matplotlib and python-docx. Each export has a new directory under Linear_review. Keep the local source files with the study for the workbook links. Inspect the Dashboard, Direct, ShearByMethod, Peaks, Diagram, DirectPeaks and Recorders tabs. Optional history tabs report the actual saved channels and separate the material events, pier checks and coupling hinge checks from the linear results. The document gives the governing cuts and figures. For all nonlinear histories and the hysteresis loops use the separate [run report](../nonlinear_time_history/run_report.py.md).

The current fixed-layout suite uses NBC 105:2025 §3.4 and Annex A with a separate supplementary IS 16700:2023 §8.5.8 screen. Check the basis in [core review](core_review.py.md). Never treat successful workbook generation as structural acceptance.

## Section sizing and source wall

For section studies, the Sections worksheet and Word geometry page report as-modelled widths, depths and short-pier screens. Two layouts can have the same count and different governing locations. Use ShearChanges for the member pairs.

The optional Sizing worksheet and M5 page compare geometry flags, ULS shear counts and peak ratios. Gross coupling depth is an optimistic bound.

Dashboard columns I to L show NBC screen counts from NBCDesign. The IS columns and shear chart are comparisons only. A missing or outdated design is marked for review and cannot contribute a zero to the Word summary.

References in Excel and the two Word reference sections use the [same publication register](linear_layout_matrix.py.md#finding-a-source). Select **Open source** in Excel or the linked clause or paper ID in Word. Use the supplied BIS files for the Indian standards. The CSV preserves the URLs and DOI strings.

See the [M5 R90 linear column replay](../nbc105/r90_columns.py.md) for the revised cage, archived demand and separate Annex B sensitivity.
