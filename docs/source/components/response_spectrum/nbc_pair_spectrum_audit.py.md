# nbc_pair_spectrum_audit.py — paired record candidate scale

**Source:** [nbc_pair_spectrum_audit.py](../../../../components/response_spectrum/nbc_pair_spectrum_audit.py)

**Code:** NBC 105:2025 §§9.3.2.2–9.3.2.3. Use the existing project response spectrum engine rather than duplicate it. Separate published scaling factors must each pass 0.33–3; use the lower on both pair components. Source files are read-only and SHA256 values stored.

**Limitations:** The existing method calculates a mean-spectrum candidate. It is NOT a verified code-specified fit tolerance, approved target, approved record set, or spectrum-match quality claim. Review periods/units/damping and independent site spectra.

**Tests:** [verify_nbc105_pair_spectrum_audit.py](../../../../tests/verify_nbc105_pair_spectrum_audit.py); injected candidate factors are logic tests, not a native spectral computation.

Stage 32 rejects a pair that refers to the same file or to byte-identical copies before spectral evaluation. Verify event, station and component orientations from source metadata for each proposed pair. `write_pair_audit` refuses an output path that refers to either accelerogram, including an alias to the same file.

[Complete stage guide](../../../programs/32_NBC105_PAIR_SPECTRUM_AUDIT.md)

## 2026-12-04

Shared declared-input validator, canonical hash, atomic writer and explicit required windows/evaluator/nonapproval metadata. GUI reuses paired audit. Source hashes are pre/post checks only. Actual matching, processing, orientation and site approval remain separate.

Owner clarification: auto-detect registered A/B hashes and verify as-supplied Soil C spectra, additional factor 1.0. Explicit matched-soil-c mode refuses unknown or swapped sources. Original candidates are not computed for matched sources; original range evidence remains unverified. The matched report records both axis windows, common diagnostic grid and deviations without approval. See program guide.

Filename policy: `matched` anywhere in the filename, case-insensitive (including the resolved filename of an alias), declares matched input, not permission to scale it. The registered hash still establishes source identity. An unregistered matched declaration is refused rather than reclassified as original. Registered report field classification comes from the Stage 35 canonical study grouping (6 Near-field, 2 Far-field), not independently verified rupture distances.

2026-12-04 follow-up: registered matched spectra consume the strict verifier's exact parsed byte snapshot and ordered acceleration vector, not a second parser. Report binding is `EXACT_PARSED_MATCHED_BYTES_WITH_PRE_POST_DIGESTS`; original mode remains `PRE_POST_FILE_DIGESTS_ONLY`. No native record import, spectrum recurrence, sample count or extra scaling changed.

The original-record guard checks the 4096-character prefix and completes the first eight lines when the prefix ends earlier. This covers the strict matched verifier's header window even when a long leading comment obscures the marker. The guard rejects that declaration before candidate scaling and leaves registered verification to the matched source path.
