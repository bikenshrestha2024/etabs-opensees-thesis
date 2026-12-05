# 32 — NBC 105:2025 dual-component spectrum and common scaling check

The codebase already implemented NBC dynamic site spectra and record-by-record candidate scaling in `components/response_spectrum/site_spectrum_and_scaling.py`. This stage adds `nbc_pair_spectrum_audit.py` to evaluate actual X and Y recorded accelerograms using that existing engine, preserving both source SHA256 values and the candidate diagnostics. It selects the smaller factor for both components (§9.3.2.2(d)) when each independently computed factor lies between 0.33 and 3 (§9.3.2.2(c)). Any out-of-bounds pair is marked REJECT and **not clipped**. It does not modify input PEER files.

Run the launcher (Spyder-compatible Python 3.12, NumPy/OpenSees signal reader installed) with actual ground motion paths and independently verified site parameters. Example only (numbers are NOT design inputs):

```powershell
python 20_NBC105_PAIR_SPECTRUM_AUDIT.py --x "D:/Records/Kobe_X.AT2" --y "D:/Records/Kobe_Y.AT2" --soil C --Z 0.35 --I 1 --omega-u 1.4 --r-mu 3.5 --t1-x 3.0 --t1-y 3.0 --tn-x 0.15 --tn-y 0.12 --output "D:/Thesis/Audits/Kobe_Pair_NBC105.json"
```

**Mathematics implemented by the existing project:** (Sa_{target}(T)=C(T)/\Omega_u), mean-ordinate screening factor (f=\overline{Sa_{target}}/\overline{Sa_{record}}); apply the smaller of fX, fY to both horizontal histories. NBC does not prescribe this mean-ordinate fitting algorithm or specify a numeric spectral-error tolerance; therefore it is recorded as *candidate scale only*, requiring independent approval of actual spectral matching and record selection. Axial wall and device calibration, P-Delta and the complete paired XY/YX transient remain separate gates.

The CLI verifies candidate ranges only. It does not automatically satisfy all parts of NBC 105, nor does it approve the model. Official source: https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf, §9.3.2.2. Tests include deliberately injected factor logic checks and a synthetic AT2 numerical spectrum comparison, not actual project motion or building response.

## 2026-12-04 — paired-screen integrity

Both CLI and GUI now share the paired audit and reject unsupported required intervals above 6 s rather than clip them. Declared Z, soil, positive finite inputs and periods are checked. The mean diagnostic, 5% damping and Newmark recurrence remain unchanged. Reports retain required windows, evaluator provenance and record dt/count. Pre/post hashes detect persistent changes, not concurrent mutate-and-restore. Atomic publication protects source aliases. Both factors must pass, not just the lower one. Use original unscaled records only; do not rescale Stage 35 matched motions. Both swapped-orientation coverage, source processing and units, site and model evidence remain unverified. The 1,000,000-sample tail cap is a software resource guard, not NBC; no tail truncation. Tests cover synthetic AT2 parsing, scalar parity and mocked GUI dispatch. No native or performance claim.

## Owner clarification — already matched Soil C inputs (2026-12-04)

The supplied primary suite is already matched in SeismoMatch. Default auto mode recognizes exact registered A/B hashes; alternatively specify `--input-kind matched-soil-c`. Registered files cannot be classified original; mixed, reversed or unknown declared matched pairs fail. Module 32 independently recalculates 5%-damped PSA as supplied on the registered 0.05–6 s interval plus in-range modal endpoints; reports absolute percentage deviations (no invented tolerance), checks both declared axis windows, and records additional scale 1.0, never a new candidate. A window outside the registered interval remains unverified. Original scale logs are not inferred from matched spectra. Matched mode returns exit 2 (engineering review still required); no automatic execution permission. GUI pair view auto-recognizes registered sources; single matched record requests are refused. Original-record diagnostic remains available for genuine unmatched records. Use --input-kind matched-soil-c for the primary suite. Gorkha and Loma source policies remain in Stage 35/38. No source mutation or native model approval.

### Filename and study grouping clarification

Owner confirms any filename containing `Matched` (case-insensitive, not just a prefix) denotes a matched record. Such files may not enter original-record fitting, even if unregistered. Use the registered source identity and header to verify them; a filename alone is not proof of matching quality. The eight pairs are six near-field (Gorkha, Landers, Northridge, Kobe, Kocaeli, Chi-Chi) and two far-field (Hector Mine, Loma Prieta), using the existing Stage 35 canonical grouping. Reports identify the event's study field type and suite pair counts and keep independent field-classification verification false. No new scale applied.

### Checked-snapshot follow-up (2026-12-04)

The registered matched branch now consumes the ordered samples returned by `tools/verify_matched_waveforms.py::read_checked_matched`, with the digest computed from those same bytes. It does not reopen the record through the generic PEER reader. Existing pre/post digest checks, exact registered identity, zero-start check, source dt, original sample order and unit additional scale are retained; duplicate or decreasing sample times are rejected even for tiny declared dt. The original/unmatched branch still has only pre/post digests, and the native runner is unchanged. No actual waveform, site or design approval. No new measured performance claim.


### 2026-12-05 — Module 20 GUI source protection

The GUI CSV export now uses the same `refuse_source_overwrite` guard as the paired JSON report, before timing/calculation and again before opening the destination. Selected X/Y input paths and existing aliases (including hard links) cannot be chosen as derived CSV output. CSV schema, UTF-8 BOM, 9,608 rows, spectrum arithmetic and candidate factors are unchanged. The check does not provide a filesystem lock or protect arbitrary unselected files; concurrent path replacement is not fully excluded. Regression exercises the actual GUI callback with simulated dialogs and synthetic files. The isolated transcribed-method reproduction failed before the guard and passed afterward (two tests); full candidate CI and native GUI execution are separate. No measured performance improvement or project spectrum/record approval is asserted.
