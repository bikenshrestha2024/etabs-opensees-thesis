# Module 26 incremental NLTHA triage review — 2026-12-05

Baseline main: `9d28357fa51bdc36807d5da8e70679d59dfca242`. Modules 01–24 scoped software integration was previously confirmed; Module 25 PR #477 remains separate with five successful workflows and its headless suite in progress at inspection. An independent literature update is preserved in this baseline.

## Scope and change

Inspected the numbered launcher, program guide, thesis_quality.py's isolation generator and review functions (lines 126–272), source guide, existing regression and native-wall-probe generator call site. Reopened root AGENTS.md, physical-model contract, read-first skill and CORE_RULES/ENGINEERING_GATES. Existing generator checked the four configuration paths and manifest, but ignored result directories and dangling symlinks. A new manifest could point to earlier saved probe results. Extend the existing collision check to all nine reserved paths and use exclusive file creation; retain valid configuration and manifest contents, source hashes and all engineering parameters. Update generated Markdown literature coverage line count using the exact changed source and unchanged REF tag sequence; full generator freshness remains a CI gate.

## Executed checks

Local Python isolated transcribed generator and SHA-256 equivalent helper, actual temporary filesystem: baseline 3 tests, 2 failures (existing result directory and dangling symlink), 1 valid-case pass; corrected replay 3/3 passed. Production regression added for all four reserved result directories and dangling configuration symlink when supported. Full production import and CI pending. No speedup claimed. The fix does not reserve output directories until execution or guarantee multi-file atomicity. No native ETABS/OpenSees project or waveform files accessed.

## Preserved engineering contract

32 actual supports and 44 mesh transfer points, full 1D+1L including assigned roof live, separate NBC Table 5-1 seismic weight, two 12m X walls, matched Soil C pair scale 1.0, XY/YX, M0–M6. No solver or constitutive changes, no relaxation of engineering gates. Historical 0.005 s wall failure and tags 110280/112778 remain suspects; fresh native probes, 768.045 kN residual, six-component transfer, mass/inertia, missing-mass correction, material qualification and full-duration NLTHA remain unresolved. Editor: ChatGPT GPT-6.2; GitHub, Superpowers and local Python used. mattpocock skills not found in available catalog.

## Follow-up — saved probe clock evidence

Pinned main `823f5e530d4e647a6fced4f7e68a7a58ac68a678`. Current launcher read in full; shared quality owner clock validation, existing probe tests and native probe caller references inspected. Existing Boolean-to-float conversion could falsely qualify a short probe; zero requested duration could pass within the existing roundoff allowance; oversized integers could interrupt review. Extend the existing reviewer with Boolean rejection, finite positive expected duration and conversion-overflow handling. Local isolated transcribed clock predicate replay: 4/9 baseline, 9/9 corrected (one baseline overflow); full production regression added, CI pending. No new native solve, no performance claim, no changed physical parameters or tolerance. 32 physical supports +44 mesh, full gravity including assigned roof live and separate NBC Table 5-1 preserved. GitHub and local Python used; external skills unavailable. Prior package #495 merged; native G00–G10 remain open.
