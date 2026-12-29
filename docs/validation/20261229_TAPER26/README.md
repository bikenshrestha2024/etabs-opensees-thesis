# P36 Gorkha YX and the separate M6 axial sensitivity

[Report, workbook and data](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/TAPER17_REVIEW_26/README.md) · [Earlier P36 snapshot](../20261229_TAPER25/README.md) · [Seven Taper17 elastic reviews](../20261229_TAPER24/README.md)

Run `python -B docs/validation/20261229_TAPER26/verify26.py` from a checkout with Python 3.11 or later. The verifier reads local files only. The TAPER24 and TAPER25 verifiers remain independently runnable. Hashes.json covers this evidence folder. REPORTS/INDEX.csv covers the report tables and Office files.

The P36 set contains 14 Loma Prieta windows, seven Gorkha XY windows and Gorkha YX for M0–M4. Gorkha M4 and M3 YX were published in 50a11e0c and f177edb7. Each has an [archive receipt](../20261227_DEPTH650_4000/Build/Published), two report receipts under Published, and independent size and SHA-256 checks under Readback. The P36 folder contains raw and compressed tables. The original Checksums.json also lists working exports retained in Study22. The indexed table annotates three M5 rows while preserving their measurements, roles and decisions. No method row belongs to the isolated trial.

## Separate Loma Prieta XY trial

Trial/Identity.json records the input comparison. Trial/Archive.json lists the sanitized outputs. The original P36 M6 XY run used 2,272 accepted steps and 72 bisections. The 1.0 trial used 2,277 and 77. Both kept the same nominal step and tolerance. Compare the [beam release implementation](../../../components/model/beam_axial_release.py) and [OpenSees rigid diaphragm example](https://opensees.berkeley.edu/wiki/index.php/Rigid_Diaphragm_Consequences). Beam shear uses a bound from component envelopes. Plate interaction uses concurrent saved forces. The force signs at device apices need verification. The five native core strain flags require review of post-limit behavior before interpreting subsequent response.

The Study26 folder preserves the postprocessing scripts. Running them again requires the local study and full histories. The independent offline checks require only this checkout. AxialSources.csv stores the digests of 642 original source files across the pair. The release excludes source motions, local process data and paths. JSON containing local paths was sanitized, so its digest may differ from the original source digest.

### Why the beam model needs review

A rigid diaphragm can constrain the longitudinal extension of a bending concrete beam and change where yielding occurs. [Barbagallo and colleagues](https://www.iris.unict.it/handle/20.500.11769/374176) studied a compliant end element. The project instead implements an additional axial flexibility point inside the force-based beam. The paper does not calibrate the 0.00001 multiplier, identify the restraint at these outrigger nodes or validate either trial for this tower. The response of the beam core, columns, collectors and wall interfaces must be checked together.

### Original 1.0 trial files

[Archived histories and outputs](https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/depth650-records-20261227/trial_M6_P36_Loma-Prieta_XY_EA1_8f42d533.zip) · [Native Excel](https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/depth650-records-20261227/trial_M6_P36_Loma-Prieta_XY_EA1_8f42d533_Results.xlsx) · [Native Word](https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/depth650-records-20261227/trial_M6_P36_Loma-Prieta_XY_EA1_8f42d533_Results.docx)

The ZIP contains 464 result files plus Archive.json. Verify the compressed file against SHA-256 `260abc585490fd549d8a12a4e7627f9ca86a4ee94c510c5b01a49bb8f2332e55` before use. All three trial names start with `trial_`. The trial has no production receipt and cannot trigger the Northridge queue.
