# Benchmark input

[`elCentro.at2`](elCentro.at2) is the bundled input for the isolated RC portal
teaching example in [Module 15](../docs/programs/09_LITERATURE_COMPONENT_DEMO.md).
The file header identifies the 1940 El Centro north–south record, Peknold
version. It declares 1,559 samples in g at 0.02 s intervals, spanning 31.16 s
from the first sample to the last. The source SHA-256 is
`297190a4c6058a547638928889d67b11748b8e87f89d9aea8d991338807eca04`.

From the repository root, give the demo a fresh output directory.

```text
python OpenSees_Literature_Demo_V137.py --record benchmarks/elCentro.at2 --out <fresh-output-folder> --dt .0025 --factor 1.0
```

The completed run directory contains the two response histories, their case
summaries, the teaching profile, PNG and PDF plots, the run log, and the final
`Demo_Comparison.json`. Both case summaries carry the source record's
SHA-256. The example uses the original waveform for an isolated teaching
model. The thesis building uses its own qualified record set.
