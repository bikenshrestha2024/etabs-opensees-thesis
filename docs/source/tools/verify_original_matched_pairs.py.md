# verify_original_matched_pairs.py

The verifier reads PEER `.AT2` headers and samples, checks each original against the original source register, and joins it with the matched file and pair audit. Its callable `verify_original_matched` returns audit data and can check a proposed output path against both registers and their waveform paths. The CLI uses exclusive creation of each JSON report so repeated runs preserve prior files.

The root launcher, `python -m tools.verify_original_matched_pairs`, and the historical direct script use the same command options. The program guide documents exit statuses, acceleration units, metadata and the limits of the evidence. [Program guide](../../programs/36_GROUND_MOTION_PROVENANCE.md) · [Verifier implementation](../../../tools/verify_original_matched_pairs.py)
