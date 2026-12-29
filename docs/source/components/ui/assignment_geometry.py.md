# Depth650 drawing snapshot

[Builder and reader](../../../../components/ui/assignment_geometry.py) · [Snapshot](../../../../components/ui/assignment_geometry.json) · [Studio tabs](assignment_tabs.py.md) · [Study 27 register](../../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/TAPER17_REVIEW_27/README.md)

The source files are the reviewed Depth650 P36 models and completed Gorkha XY inputs and reinforcement designs, the Taper17 trial models, and Cage17 candidate sections. The repository register consists of `Manifest.csv`, `SectionDetail.csv` and `LayoutDevices.csv` in TAPER17_REVIEW_27. At runtime the reader checks SHA-256 of the compact drawing and the three normalized CSVs. When a local review directory exists, the reader requires its three files together. A stale copy blocks the display.

## Rebuild for a matched revision

Use the repository root and a separate candidate destination. The first argument contains `Depth650_4000/Cases`, `Taper17/Cases` and `Cage17`.

```text
python -B -m components.ui.assignment_geometry <outputs> <candidate.json>
python -B -m pytest tests/test_assignment_tabs.py tests/test_nltha_form_layout.py -q
```

The builder reads and hashes the full V118 exports one layout at a time, parses only the geometry prefix, checks the embedded configuration identity, and uses [the coordination geometry reader](r90_revit.py.md). Its paired plate and concrete solids are reduced here to the **gross** wall envelope. The actual plate thickness is checked per source object and floor, with the two net concrete skins shown in the cage tab. The compact rows retain source identifiers and round coordinates to seven decimal places. X pier labels record the lower cut below the 1.5 m header, while their physical panels extend to the top of the storey. Y piers have no openings.

The builder rejects differing P36 and trial axes, mismatched FVD replacements, unexpected leg counts or lengths, nonmatching cage centres and unmatched section keys. Inspect any mismatch before accepting new drawings. Compare candidate and packaged snapshot bytes after trimming end-of-file whitespace. Update the pinned digest and register together only after review. The preview has no associated analysis or independent geometry digest.

## Reader contract

`read_snapshot(cases_root=None)` returns the following data in memory.

- `frames` and `panels` give kind, object ID, source, storey, centre and global box size in m. The common geometry includes 750 beams, 450 columns, 350 slab objects, 225 gross piers and 100 coupling beams.
- `layouts` contains the manifest row and `legs` by layout. The active ends `a` and `b` are in m. Only FVD records have a separate `host` with the original work points.
- `sections` follows the section register. For section index i and saved or trial index j (0 or 1), `indices[i][j]` selects a shared list from `bars` for beam and column centre coordinates and diameters in mm. Wall and coupling beam positions are schematic.
- CSV fingerprints cover decoded UTF-8 text with a possible BOM removed and line endings normalized. Original source SHA-256 values in the manifest use the source bytes.

The check addresses drawing identity. Native ETABS equivalence, loads, seismic response, material qualification, physical validation and final code acceptance remain separate.
