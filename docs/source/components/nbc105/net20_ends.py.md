# NET20 brace receivers

[Source](../../../../components/nbc105/net20_ends.py) · [Review basis and calculations](../../../validation/NET20_ENDS.md) · [Tests](../../tests/test_net20_ends.py.md)

Run `python -m components.nbc105.net20_ends ../outputs/NET20_406` with the project Conda interpreter after the seven signed recorder extractions and the common beam schedule. The public entry point `build(study)` returns summary records.

The study needs `Forces/{Layouts,Braces}.csv`, `BeamBars/{Members,Marks,Ends}.csv`, the seven `Run/M*/` data sets with their checksums, and a sibling `Common480_CHS406x20_P28` with complete model JSONs. A changed receipt, model, recorded action or support span stops processing. Use the beam schedule from that same study. The script checks section, coordinates and marks but cannot establish provenance of an externally replaced schedule.

Outputs are in `BraceEnds/`.

- `Summary.csv` separates each layout, action family, detail and end. Each peak has its own governing beam. Empty ratios for M0 and M2 denote no CHS.
- `Details.csv` includes signed actions for the steel limit, separate concrete and far-row envelopes, directional anchor steel quantities, the receiver identities and the trial link transitions. Read foot actions against the lower host. Each foot has its own governing case.
- `Steel.csv` repeats the independent slotted tube and gusset comparisons from `brace_end.tube_end`.
- `Geometry.csv` records plate sizes, optimistic projected link clearances and the stand-alone 5,000 psi comparisons.
- `ApexBars.csv` gives proposed local bottom reinforcement by layout and beam. It preserves steel area and the two zero-axial bending strengths of the middle mark. The proposed bars are separate from the common schedule.

The module writes reports only. It leaves all OpenSees input files and geometry unchanged.
