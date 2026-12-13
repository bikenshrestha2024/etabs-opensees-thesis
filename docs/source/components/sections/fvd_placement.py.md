# Verify crossed brace placement

[Source](../../../../components/sections/fvd_placement.py) · [Component test](../../tools/screen_outrigger_fvd.py.md)

Read the first worksheet with numeric export tags under B2 and paired bay labels in D. Blanks in D inherit the previous bay. Repeated IDs, formulas and unpaired or unexpected counts fail. The numeric prefix is a format check only. The selected model must identify Storey 13, a Storey 25 cap and 25 storeys. An export labelled Storey 23 cannot be used.

Match each tag through the source object, both node IDs, model coordinates in metres and the solver segment catalog. Require opposite slopes within each pair and one identical lower-to-upper plan chord in the cap. End elevations come from adjacent diaphragm masters. Plan coordinates use six decimal places in metres. Split braces require separate engineering review. A grid label groups the two slopes and identifies the expected axis. Confirm the named grid lines against the drawing separately.

The placement screen is read-only. The optional building check requires exactly the 40 independently active FVD tags. It provides evidence hashes and a run-time element list. It cannot assign devices, qualify connections or approve sizing.
