# Beam and column rows of a bar pack

[Module](../../../../components/nonlinear_time_history/bar_pack.py) · [Result tables](report_tables.py.md) · [Member demands](record_demands.py.md)

A verified bar pack names every bar and link of a section and the members that use it. The result tables read a bar design instead: beams and columns with hoops, effective depths and moment strengths. `design_rows` gives the pack these rows.

- The effective depth is the distance from the compressed face to the centroid of the tension bars. IS 456:2000 §40.1.
- The concrete strength in shear comes from Table 19 for the face with fewer bars. Links count with `0.87 fy`, `fy` at most 415 MPa, §40.4.
- `legs_y` counts the vertical legs of the links. `legs_z` counts the levels and carries no vertical shear.
- The moment strengths use the bars at their true places.

The original single-layout trial uses `Linear_Results.json` for the governing linear use, level and axial force. Without it the original report omits the table of moment strengths.

The common runs of Trial 1 and of Trial 3, the final sizes, have identical reinforcement in all layouts but different linear forces. For a run below `Nonlinear_M0_M6`, the reader checks its identity, inputs, setup and layout against `Linear/T1_Mx_AISC.json` or `Linear/T3_Mx_AISC.json`, as its setup says. It requires the model digest and the primary 30% residual compression case. A missing or changed source stops the report. An unbound compact copy or an ancestor's M5 values cannot supply this data.

The [installed beam zone correction](https://github.com/bikenshrestha2024/etabs-opensees-thesis/commit/2df5c0bd344252b4eaf35aebf2d6dea3de760ffc) followed queue preparation. The original setup digest selects six revised design digests, with M5 unchanged. The corrected tables match all 1,778 installed [beam zones](../../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/TRIAL1_M0_M6/Beams.csv) and 450 [columns](../../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/TRIAL1_M0_M6/Columns.csv) in each layout. Other setups require their own design digests. The reader changes no file or solver input.

## Three sets of bars

The runs from 1 January 2027 on have new bars for the same sizes. Their tables and setup file are in `Line_Bars` inside the folder of the queue. `setup_folder` finds the folder whose setup file a run names by its SHA-256, so the reports of an earlier run keep the first set. `bar_set` says `first` or `second` for one run.

Since 2 January 2027 a third folder `Pair_Bars` holds the [paired bars](../../../validation/20270102_PAIR_BARS/README.md). Its setup file lists the earthquakes that use it: Kobe, Landers, Gorkha, Loma Prieta and Kocaeli. `next_folder(root, event)` gives the folder of the next run, and `bar_set` then also says `third`. `NAMES` translates first, second and third into the words of the reports: earlier, latest and paired.

## Proof folder

The separate Proof/Runs branch shares its parent queue's schedules. Match the setup digest against the queue root, Line_Bars or Pair_Bars. A missing or unknown setup in the main queue or proof raises an error. This reporting lookup leaves installed schedules unchanged.
