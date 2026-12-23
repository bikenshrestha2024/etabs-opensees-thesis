# Studio earthquake cases, combinations and sized dampers

[Source](../../../../components/ui/opensees_studio_cases.py) · [Load and motion inputs](opensees_studio_inputs.py.md) · [Project writer](opensees_studio_project.py.md) · [OpenSees Studio program](../../../programs/OPENSEES_STUDIO.md)

This module adds the earthquake part of the load set and the sized dampers to the two Studio project files. It solves nothing. Every number comes from a saved result of the same model, checked by its SHA-256.

## What each edition receives

| Item | OpenSeesPy edition | Tcl-capable edition |
| --- | --- | --- |
| ESM storey forces, X and Y, ±5 % eccentricity, ULS and SLS | 8 load patterns | 8 load cases of kind Seismic |
| ESM combinations | One static P-Delta analysis each, plus one envelope for ULS and one for SLS | One combination each |
| Modal, design spectrum and MRSM combinations | 40 modes, two spectra, CQC cases and combinations with gravity | Not written. This edition stores one spectrum case only |
| Linear time history | One XY and one YX case for each linked record pair, with 2.5 % modal damping | Not written. This edition stores one history case only |
| Seismic mass | Node masses of the thesis model | Not written |
| FVD | `ViscousDamper` material and link for each leg | Damper elements, listed under **Materials** |

The ESM forces use the site values and periods saved by the drift stage of **Run all checks**. Without that stage the earthquake cases are left out, and the evidence file says so. The spectrum is the one the thesis MRSM stage uses (NBC 105:2025 §§4.1.1, 4.2 and 7.1).

## Dampers

M2, M4 and M6 take their inverted-V legs from the saved sizing review. The legs replace the crossed braces of the same panels, as in the NLTHA runs. M0, M1, M3 and M5 have no dampers. Their files carry the damper size as a reference material that no element uses.

A damper has no force under static load. In the static cases of M2, M4 and M6 these panels are open.

## Limits

- The Studio copy is an elastic review model. Take design results from the thesis stages.
- The MRSM cases are centred. The accidental eccentricity and the §7.5 force scale are applied only by the thesis MRSM stage.
- Vertical earthquake rows stay out until their applicability is reviewed. Earth and liquid pressure rows stay out because the model has no such load. The evidence file lists each one under `not_exported`.
- The Studio's own modal, spectrum and history engines are slow for a model of this size. **Run** in the linked window uses the thesis solver.

## Fixed core and initial analysis

When the matched ULS ESM batch contains IS_INITIAL/Initial.json, both Studio exports include eight IS_INITIAL static cases alongside NBC cases. Verify model and configuration hashes, signed factors, site, base shears and adopted periods before export. Missing initial results are listed. Regenerate the pair from Run all checks after completing both stages. Use the linked OpenSeesPy workflow for the actual second-order results.
