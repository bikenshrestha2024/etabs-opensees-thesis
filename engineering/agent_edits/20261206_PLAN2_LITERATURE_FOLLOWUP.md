# Claude Plan 2 literature follow-up

OpenAI Codex desktop reviewed `main` at `b0430ec6`. Exact model identifier UNKNOWN. The [first review](20261206_PLAN2_LITERATURE_INTEGRATION_REVIEW.md) established the PEER Appendix B.3 handoff and documented the three findings addressed here.

- The Bosco L071 and Niroomandi L072 reference helpers read the intercept and coefficient from their own registered equations. Perturbation tests verify those reads. The existing default for the shared column formula and both published benchmark outputs are preserved. [Bosco Eq. 3.1](https://www.iitk.ac.in/nicee/wcee/article/14_08-02-0067.PDF) and [Niroomandi Eq. 2](https://www.nzsee.org.nz/db/2016/Papers/O-48%20Niroomandi.pdf)
- The L052 column helper requires the capacity point on the demand ray. The penalty function accepts both constraint conventions through explicit arguments and preserves the paper's individual margins. [Kaveh and Zakian Eqs. 7–9, 13 and 20](https://doi.org/10.1007/s12205-014-0640-x)
- The material ledger attributes brace overrides to the brace and reports Scott L074 when the selected column core uses its strain or residual. The strict gate still rejects a mixed literature brace. The existing ordinary-brace assumption is reported independently of the frame. [Scott et al.](https://www.concrete.org/publications/internationalconcreteabstractsportal/m/details/id/10875)

The review preserves the 32 physical supports, 44 wall-mesh points, and separate 1.0D + 1.0L gravity and NBC 105:2025 Table 5-1 seismic-weight cases. Verification covered source equations, reference calculations, and isolated material assignments. Project-model acceptance and native ETABS equivalence remain pending independent evidence.

The Windows suite passed 4,275 tests and 2,816 subtests, with 75 skipped and four deselected under the repository's standard invocation. The regenerated consumer map observed 2,914 of 9,136 registered keys, including the two newly connected strain intercepts.
