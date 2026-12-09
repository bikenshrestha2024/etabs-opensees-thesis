# Benchmark input

[`elCentro.at2`](elCentro.at2) is the bundled input for the isolated RC portal
teaching example in [Module 15](../docs/programs/09_LITERATURE_COMPONENT_DEMO.md).
The file header identifies the 1940 El Centro north–south record, Peknold
version. It declares 1,559 samples in g at 0.02 s intervals, spanning 31.16 s
from the first sample to the last. The source SHA-256 is
`297190a4c6058a547638928889d67b11748b8e87f89d9aea8d991338807eca04`.

The record begins at 0.00630 g. Module 15 uses it as supplied for the isolated
teaching portal. Qualification of the thesis building's ground motions follows
the separate record and scaling rules. [Soil C runbook](../docs/programs/35_SOIL_C_PRIMARY_NLTHA_RUNBOOK.md)

From the repository root, select an existing export or diagnostics owner. The
command prints the path of the newly created run.

```sh
python OpenSees_Literature_Demo_V137.py --record benchmarks/elCentro.at2 --output-root "<existing-output-owner>" --dt .0025 --factor 1.0
```

Find the case under `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/LITERATURE_PORTAL/`.
The profile goes in `00_INPUT_SOURCE`, the progress log in `01_LOGS`, the
histories and case summaries in `02_RESULTS`, the PNG and PDF in `04_FIGURES`,
and the final `Demo_Comparison.json` in `05_COMPARISONS`. Both case summaries
carry the exact input SHA-256. Open the case or its `02_RESULTS` folder from
Module 15. [Output standard](../docs/OUTPUT_FOLDER_STANDARD.md) · [Module 15 guide](../docs/programs/09_LITERATURE_COMPONENT_DEMO.md)

The earlier `--out "<fresh-folder>"` command still writes the flat format.
Keep either output format outside this input folder.
