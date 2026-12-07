# Plan 2 literature integration review

Reviewed 2026-12-06 against `main` at `0ac94d38`. The [Plan 2 reconciliation](20261206_MERGE_origin_main_reconciliation.md) entered `main` through merge `06ee563c`. The original session plan was unavailable. The merge record and commit history establish the scope reviewed here. The 202 documented key replacements preserve canonical values and units. L078 remains the canonical entry for IS 13920:2016. L104 records the related edition copy with a different file fingerprint.

The [follow-up review](20261206_PLAN2_LITERATURE_FOLLOWUP.md) records the fixes and verification for the reference and attribution findings below.

## Third-storey Kobe steel-brace run

The XY material assignment matched the SHA-256 in `Material_Model_Binding.json`. Its 23 wall ConcreteCM, SteelMPF and FSAM values exactly matched L006 Appendix B.3 in the canonical register. The research model used the PEER specimen web material and reinforcement ratios throughout its walls and transferred selected strength and strain inputs to unconfined frame Concrete01 and rebar Steel02. The model used 112 ordinary SHS Steel01 braces with an assumed 345 MPa yield strength. Its material assignment records `approval: false`. [PEER Report 2015/12](https://peer.berkeley.edu/publications/2015-12)

The L094 wall values and the optional confined columns, boundary panels, and FVD and BRB benchmarks stayed outside this run's selected material profiles. The registered L006 FSAM friction and SteelMPF curvature terms remain specific to its specimen. The solver applies committed-state Rayleigh damping to structural elements and excludes the 112 brace elements.

## Integrated fixes

- The L006 single-source research builder now takes ConcreteCM, SteelMPF and FSAM values from the canonical register. The material interface shows suggested values from the same profile. The explicit boundary map uses the same register when a boundary region is supplied. The previous default and optional boundary numbers matched exactly. Fresh assignments record the fingerprints of the register and both PEER catalog files supplying metadata. Existing evidence keeps its original bindings.
- The refreshed consumer audit distinguishes test-observed reads, including Module 33 literature comparisons and independent benchmarks, from an active project assignment. A failed trace retains the previous consumer map.
- L079 identifies the reviewed EurocodeApplied.com secondary design aid. The pending list carries the primary EN 1992-1-1 Table 3.1 follow-up. The master index now uses quoted fields and LF, with all unrelated fields preserved. [Reviewed design aid](https://eurocodeapplied.com/design/en1992/concrete-design-properties)

## Remaining reference-only review findings

| Finding | Follow-up |
| --- | --- |
| The Bosco L071 and Niroomandi L072 comparison helpers inherit the Mander ultimate-strain base term and ignore their source-specific `ecu.base` entries. | Pass each reference's registered base value through the comparison helper, with an independent test that perturbing the register changes only its benchmark. |
| The L052 optimisation returns a passing column constraint for an opposite-ray capacity and uses different sign conventions in its constraint and penalty functions. | Verify the original equation conventions and test same-ray, opposite-ray, and composed penalty cases before using the helper in an optimisation study. |
| The optional confined-core source-purity report omits Scott L074 alongside Mander L031. It also attributes brace-only overrides to the frame for strict-source screening. | Correct the component attribution and explicitly verify the strict-mode rejection rules. The current Kobe baseline uses an unconfined core and has no overrides. |

## Verification

The Windows suite passed 4,260 tests and 2,803 subtests, with 75 skipped and four deselected under the repository's standard invocation. The consumer audit observed 2,912 of the 9,136 registered keys. Generic-accessor coverage and synthetic Python frames are excluded from the trace. A separate comparison against the previous revision found exact equality for all material suggestions across the supported bases, the assigned PEER web card, and the optional boundary card.

The suite with the merged run-layout audit passed 4,266 tests and 2,811 subtests. The Tian L049 regression now checks that observed consumption stays within its brace benchmark module and verifies the module has no imports from the building workflow.

Preflight covered the 32 physical supports and 44 wall-mesh points, the independent gravity `1.0D + 1.0L` and NBC 105:2025 Table 5-1 seismic-weight cases, and the required wall geometry and source-contract checks. The changes concern literature provenance and future material assignment. The live Kobe run continued with its original input fingerprints. The repository contains no local project artifacts from this review.
