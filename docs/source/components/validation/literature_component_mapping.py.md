# Literature component mappings

[Python module](../../../../components/validation/literature_component_mapping.py) · [Specimen inputs and outstanding evidence](../../../validation/20261207_NLTHA_OPEN_PARAMETER_MAPPING.md)

Run from the repository root using the project's OpenSeesPy environment and a fresh output directory.

```powershell
python -m components.validation.literature_component_mapping --out <new-directory> --brb-story 3 --native
```

`component_mappings` returns checked literature values and their registry keys, exact printed source locators, intended OpenSeesPy targets and missing inputs. Positive test compressive strengths become negative OpenSees compressive stresses. All stress arguments in the mapping use kN/m². Geometry and area use m and m². The FVD coefficient uses kN·(s/m)^alpha. The selected BRB storey addresses the published L012 numerical frame.

`run_mapping` publishes `Component_Parameter_Mapping.json`. With `--native`, it also creates the two separate PEER B.3 FSAM materials and runs an imposed-motion FVD coupon and a unit-length BRB core coupon. It writes both response CSVs and publishes `Native_Reference_Checks.json` after the checks finish. The FVD run uses an existing synthetic displacement history. The BRB CSV reports strain and axial force. A unit-length test is a numerical normalization and supplies no as-built yielding length.

The partial cards deliberately record incomplete argument sets. The runner owns and wipes its test domains. Use it as an isolated process, outside a live OpenSees analysis. The JSON is a reference mapping for research and does not serve as a building override or evidence of project calibration.
