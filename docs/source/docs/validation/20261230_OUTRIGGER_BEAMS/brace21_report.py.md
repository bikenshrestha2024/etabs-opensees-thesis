# M5 Gorkha XY input comparison

[Generator](../../../../../docs/validation/20261230_OUTRIGGER_BEAMS/brace21_report.py) and [published input comparison](../../../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/B21_GORKHA_XY/README.md)

This report compares the built B21 model with **common Trial 1**, using the prepared M5 Gorkha XY ULS interval as the job specification. It reads the model and configuration hashes, both build records, the bound reinforcement tables, the common job identity and the matching motion plan in the trial matrix. It checks 112 circular hollow sections, the plate schedule, the unplated header geometry, and the 2,228 frame assignments. The [link builder](brace21_links.py.md) defines the 74 changes on 26 storey 25 beams. It preserves the original longitudinal bars and the 94 remaining receiver zones.

The Comparison sheet reports downward loads from the two model builds in kN. Their difference measures the input change only. It is separate from any solved reaction or seismic weight. The Receiver zones sheet lists one row per beam and zone, with dimensions in mm. Its before and after demand-to-capacity ratios both use the **21 mm brace** and the earlier 30% retained-compression calculation from [Zones.csv](../../../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/T1_BRACE_SCREEN/Zones.csv). Only link pitch changes between those two ratios. The zero-residual sensitivity in [Summary.csv](../../../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/T1_BRACE_SCREEN/Summary.csv) changes all 168 zones. This separate case still leaves 56 beams above a limit.

## Offline reproduction

Use Python with `python-docx`, Node.js with `@oai/artifact-tool` available under the scratch folder's `node_modules`, and the spreadsheet `container_tools` folder containing `set_default_font.py`, `check_style.py` and `check_formulas.py`. Supply the original local outputs holding `OutriggerBeams` and `Study42`. No source models or motion files accompany the public report.

```powershell
python -B docs/validation/20261230_OUTRIGGER_BEAMS/brace21_report.py "<outputs>" "<empty report folder>" --node "<node executable>" --scratch "<scratch folder>" --tools "<container_tools>" --preview
```

The program writes `B21_Gorkha_XY_Inputs.xlsx` and `B21_Gorkha_XY_Inputs.docx` and refuses to overwrite them. The optional previews stay in the scratch folder. The program neither launches a solver nor reads partial histories. It cannot establish numerical convergence, native model equivalence, component validation or design acceptance.
