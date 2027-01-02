# Form 46 · Signed section comparisons

[Implementation](../../../../components/ui/section58.py) · [Published section rows](../../../validation/20261231_FINAL_RUNS/QuickResults/Sizes/Sections.csv) · [Section postprocessor](../../../validation/20261231_FINAL_RUNS/real_sections.py)

## Matching the records

`verified(data)` joins each published section row to a unique response by run, layout, event, orientation and part. A complete pair contains one `wall_section` and one `coupling_signed`. A row published ahead of its response or a pair still missing a row is omitted until refresh. Duplicates, identity mismatches, invalid times, nonfinite values and impossible ratio order raise errors.

The actions and time on a row refer to its own governing sample. The `beside` column is a separate maximum that can occur at another time or member. It cannot supply a concurrent plate force or diagonal force. `envelopes(data)` delegates to the saved envelope reader in `components.ui.wall58`. Computing a new capacity at one published peak alone cannot establish a new envelope.

## Whole pier resistance

`wall_curve(wall, fcc, fy=550., plate_mpa=345.)` returns arrays of compression-positive axial force in kN and strong-axis moment in kN·m. The function uses no model, recorder or solver. Inputs follow the Trial 3 [earlier](../../../validation/20261230_FINAL_SIZES/Tables/WallAndHeader.json) and [later](../../../validation/20261231_BEAM_BARS/Tables/WallAndHeader.json) schedules, supplemented by the total vertical bar area in mm². The [end-zone comparison](../../../validation/20261231_MEMBER_DETAILS/Tables/Wall_Ends.csv) distinguishes confined model and drawing strengths. Use the recorded model basis for replay.

* The model uses 0.8 times the cube grade for the unconfined cylinder. M45 therefore gives 36 MPa. Only the confined fraction of the end regions receives the increase from 36 MPa to the supplied `fcc`. This comparison retains the published approximation with 40 mm cover and 12 mm hoops.
* The 400 strips share bar area uniformly within each end and the intervening web. Subtract plate thickness and bar area before assigning concrete. The section assumes plane strains, 0.003 compression at the extreme edge and a rectangular compression block. The block uses the project's adaptation of ACI 318-25 §22.2.2 with an averaged end strength. This calculation does not establish composite code compliance.
* Both steel laws use 200,000 MPa. The [solver input](../../../../components/nonlinear_time_history/wall_steel_plates.py) specifies the equivalent 200,000,000 kN/m². The original comparison used that larger numeric value directly with MPa, causing the plate to reach its stress cap at one thousandth of the intended strain. The corrected comparison keeps the model unchanged. At 345 MPa the uniaxial plate yield strain is 0.001725.
* Plate stresses of 345, 379.5 and 310.5 MPa represent the specified model yield, the project's 1.1 Fy assumption and a 0.9 Fy sensitivity respectively. The last two are alternatives for this section calculation. Neither replaces the actual cyclic J2 response or supplies a design resistance factor for the whole pier.
* Each of 220 neutral-axis depths gives a signed sum of strip forces and its moment about mid-length. Pure tension and pure compression close the curve. The postprocessor compares the demand point with the resistance along its radial direction.

This comparison excludes simultaneous shear reduction, weak-axis bending, local buckling, connector slip and transfer at openings and foundations. A whole-pier ratio below unity leaves these checks open. The signed coupling comparison omits the compressive axial term. Where the trigger in [NBC 105:2025 Annex A §5.5](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=102) applies, verify earthquake-induced shear, bending and axial compression in the diagonals and verify anchorage separately.

The steel of the confined ends comes from `end_ratio` of the wall table, so the [second bars](../../../validation/20270102_PAIR_BARS/README.md) of the X walls count. All 225 piers of the earlier tables keep their resistance.
