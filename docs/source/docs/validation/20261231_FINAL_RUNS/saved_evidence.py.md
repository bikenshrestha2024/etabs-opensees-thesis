# Saved history review

[Replay code](../../../../validation/20261231_FINAL_RUNS/saved_evidence.py) · [Results and limitations](../../../../validation/20261231_FINAL_RUNS/README.md)

The script reads the published checks, the case identity and completion gate, installed design, signed cuts and member recorders. It checks the original response, model and bar assignment and rejects ambiguous or incomplete records. The CSV manifest uses SHA-256 with LF line endings. It is a consistency check for the saved snapshot.

The signed wall channels preserve force signs through the balance check. Each pier has independent times for its RC peak, plate interaction peak and mathematical thickness bound. For plate width L and expected strength F, normalize the absolute force components as n = |N|/(F L), v = |V|/(F L), m = 4|M|/(F L²), in consistent N and mm units. With y = (m + √(m² + 4n²))/2, the fixed-action lower bound is the larger of √(y² + 3v²) and v divided by the shear coefficient. This inverts the project's plate interaction model. It cannot predict forces in a modified wall.

The column comparison uses 0.80 times the project concentric resistance. The brace comparison measures deformation beyond its own buckling or yield threshold. Coupling shear and rotation use the accepted histories. Coupling transfer uses the shorter sampled member history, preserving concurrent V, N and M. No interpolation or summation of independent maxima is used. A missing match does not count as a pass.

Run the command in the results guide on the completed archive. Use the reviewed snapshots with the matching publication. Do not overwrite a live solver folder.

Use `--prior <Evidence>` with a separate target to extend a verified snapshot. The old pages, signed cut receipts, layouts, schedules, column samples and unique location counts must still match. Only previously unreviewed intervals require a history replay. A changed or incomplete snapshot stops the incremental review.
