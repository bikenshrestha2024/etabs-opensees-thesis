# Linear comparison for M0 through M6

Use `--core --reports --opening-reference <2m-study>` on the matched [1.5 m trial](core_trial.py.md). The report requires both complete studies. Read OpeningTransfer separately from the ordinary checks.

The complete `--core --reports` dashboard links SteelBraces, BraceNeighbours, AdjacentCapacity and TrialBars. Open the [method notes](core_review.py.md) before comparing outside-range flags or summing across methods.

Use `--core --reports` for [per-storey dimensions and separate member screens](core_review.py.md). For a transfer comparison, start at Wall600 and repeat `--m3-trial PILOT_ROOT` for each [isolated M3 trial](core_trial.py.md). Opening height and the wall footprint remain fixed. Enlarged columns require the gross-weight control.

Run the [live mesh check](linear_domain.py.md) before generating the dashboard. The OpenSeesMesh table appears only when all seven layouts match the current model and configuration hashes and have node and element files. The frame and wall tables in SectionRanges retain separate minima and maxima by case family. See [recorder checks](recorder_audit.py.md).

For guided shells select the matching beam-shell baseline. ShearSummary reports how many members cross in either direction. The dashboard identifies the single guided stiffness match and its limitations.

For the optional [header trial](core_trial.py.md), pass `--baseline WALL` to add the ShearChanges table. The reader checks model and configuration hashes, identical physical data, retained load inputs, and complete matched wall cuts in all seven layouts. Rebuild with no baseline for partial progress.

[Source](../../../../components/model/linear_layout_matrix.py) · [Run all checks](../ui/opensees_studio_run_all.py.md) · [Placement method](outrigger_storey_sweep.py.md)

Open **Run all checks** from the main GUI, Module 37 or the thesis dock in either linked Studio. Choose **Select M0–M6 linear stages**. From an unrelated export, select the parent containing all seven layouts. Check the site and wall areas before pressing **Start**. A single worker limits peak memory. Histories are deliberately deselected. Use **Storeys 3–23** to run the separate placement study, then **Compare M0–M6**. Use **Last saved review** to open a previous snapshot without rechecking it.

The same comparison is available from the repository root.

```powershell
python -m components.model.linear_layout_matrix "<folder containing M0 to M6>" --open
```

The program reads local results and writes a new Linear_review subfolder. Filter tables by terms such as `M5 ULS Y`. Open links go to local inputs, analysis files or support reactions. CSV files retain full precision and can include local paths. Keep them with the private study. A failed historical batch remains visible even when a later independent run provides the missing evidence. The audit checks the latest available result file per case. It does not infer successful execution from a green stage label or treat old results as proof of a newer attempt.

## What is checked

- Seven full gravity 1D + 1L runs with 32 physical supports and a global vertical residual below 0.05 kN. This numerical tolerance is a study choice. Seismic weight is separate. Joint-by-joint ETABS equivalence remains open.
- Two states, two directions and three accidental eccentricities. The comparison uses the actual modal reference stored with each spectrum run. It checks the 25 storeys, configuration and model identities, at least 90% directional mass, force floor relative to ESM and no §7.5 scaling of displacement. It reports the worst edge drift separately from the centred base shear.
- Each applicable horizontal or gravity combination must match its regenerated load pattern factors, signed earthquake factors, eccentricities and 32 finite reaction rows. The checks do not establish reinforcement or foundation capacity. The report keeps conditional and vertical actions visible.
- The study assumes soil C, Z 0.35, I 1, Rμ 3.5, Ωu 1.4, Ωs 1.2 and 5% damping. It checks the M0 response archive and the common parent model. M1 to M6 each have 11 odd placements from 3 through 23. M0 is one fixed reference, giving 67 distinct arrangements and 536 directional rows. The placement screen uses the existing reduced linear method. Only the reference layouts at 13 have the full set of direct results here. Separate the unscaled screen shear from the direct design force.
- The ranking minimises the larger X/Y peak drift within a method and state. Near means within 1% of that minimum, a study tolerance. Roof displacement is ranked independently. M2, M4 and M6 retain the host weight but exclude the host brace stiffness. The extra MRSM estimate applies the review's harmonic equivalent damping rule. It cannot qualify an FVD, a connection, or the final optimum.

## Standards and boundaries

[DUDBC, NBC 105:2025](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf), printed pp. 17–21, §§3.2.1, 3.4–3.6 and Table 3-1, p. 30 Table 5-1, pp. 37–41 §§5.5.3, 5.6, 6 and 7. ULS ESM is a comparison and base-shear reference for this tower. The drift screens are 2.5% ULS and 0.6% SLS. The assumed cracked-wall modulus multipliers are 0.50 and 0.70 respectively. A uniform change to E in a shell can also affect axial and shear stiffness.

[BIS, IS 16700:2023](https://www.services.bis.gov.in/tmp/CED20920094_14092023_1.pdf#page=9), §§6.3, 7.2(d), 7.3.3, 7.3.6 and 7.3.9–12. The separate initial check borrows the load factors and uses NBC static earthquake action. A Nepal Z value does not assign an Indian zone. Wind, IS seismic input, minimum shear, the IS period cap, diaphragm flexibility, cracked properties, stability coefficient and local wall opening checks require independent assessment. No claim of dual-code approval is made.


## Linear core trials

Use `--core` or select a core trial to read partial M0–M6 runs without the older placement study. See [Core review](core_review.py.md). The table reports missing and explicitly excluded actions separately.

The combinations table includes dated decisions from the optional [applicability record](../nbc105/linear_combination_schedule.py.md) and shows the original path only for a numerical case.

For a damped core trial, compare the frame list in the ESM and combination receipts to the current sizing review. Check gravity, initial and MRSM solver logs for actual omissions and require the spectrum output folder in the run log. The log check verifies counts. The signed case receipts identify each frame.

## Fixed core and initial analysis

Initial rows are checked against the exact eight signed IS 16700:2023 §7.2(d) cases. Where a matching ULS drift file exists in the batch, both axes must reproduce its site, adopted periods and base shears. The separate Anchorage table records trial diagonal geometry. The NBC and supplementary IS screens are independent.

## Floor and member recorders

The Storeys export keeps signed elastic ESM master displacement and peak MRSM design displacement distinct. Independent maxima retain their own controlling case. Recorders links reaction, frame station, wall, coupling, diaphragm and shell outputs, with missing expected channels flagged. MRSM component peaks need not be concurrent. For older ESM outputs, rerun the stage with the same site and state into a fresh MasterReplay subfolder of DRIFT_ULS or DRIFT_SLS. A replay requires the same model, configuration, factors and host exclusions. Compare every case, storey, height, gravity, shear, first-order and second-order drift and design drift at relative tolerance 1e-6 and absolute tolerance 1e-10 before accepting extra columns.

## Column hoop selection and results

The DesignFiles section links the separate member checks. A new design run retains the previous batch status for traceability.

## Recorder audit and stiffness review

Use `--core --reports` for [the recorder dashboard](recorder_report.py.md). Add `--baseline` with the matching beam-shell parent when comparing 10% J or guided headers. `--history` can be repeated for separate nonlinear folders. The ordinary interim review avoids scanning member files.

## Section sizing and source wall

Select `--core --baseline FIXED_G_FOLDER --reports` for a section study using the [600 mm wall control](core_trial.py.md). Sections gives each family of pier and coupling dimensions. ShearChanges matches the same opening or pier across alternatives even when its width changes.

Repeat `--m5-trial PILOT_PARENT` for the direct M5 sensitivity studies with `--baseline FIXED_G_FOLDER`. Each pilot needs its own M5 folder. No pilot fills missing M0 to M6 cases.

Open NBCDesign for Annex A results, then Core to trace the forces. IS comparisons alone do not justify section changes.

## Finding a source

Choose **Code clauses and papers** in the linear checks window, or open References in the dashboard. Search by topic, clause, author or DOI. **Sources** contains the model and configuration hashes and links to the saved calculation files. For example, trace an SLS edge drift from Storeys to Direct and its MRSM file, then filter References for drift and MRSM.

The [saved register](../../../validation/20261224_WALL_600/References.csv) records printed pages separately from the supplied PDF page numbers. NBC page links use the [Kathmandu copy](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf), which has one fewer preliminary page. Use the clause as the primary locator. The Indian references use the supplied BIS editions. Check later amendments before design reliance. Blank fields mean inapplicable or unverified.

The report reads L001, L206 and L233 from the [master literature index](../../../../LITERATURE/MASTER_LITERATURE_INDEX.csv). Keep that file with the checkout. Paper page spans are bibliographic ranges. The paper records explain the method or software and do not establish the project's input values. The PEER effective stiffness table applies to a separate trial. See [the study](../../../validation/20261224_WALL_600/README.md) for the model assumptions.

## R90 study

See the [retained rib and damper schedule](../sections/retained_fvd.py.md) for the 90 × 14 mm geometry, linear rerun, separate reduced sizing and input checks.

See the [M5 R90 linear column replay](../nbc105/r90_columns.py.md) for the revised cage, archived demand and separate Annex B sensitivity.
