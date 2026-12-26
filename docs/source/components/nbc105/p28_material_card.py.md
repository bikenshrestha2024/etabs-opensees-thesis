# R84/P28 concrete and bar inputs

[Reader](../../../../components/nbc105/p28_material_card.py) · [Unit tests](../../../../tests/test_p28_material_card.py) · [DesignedModel](../nonlinear_time_history/designed_reinforcement.py.md) · [Grade conversion](../sections/concrete_grade.py.md)

Use `build(root, out)` or run the following from the repository.

```powershell
python -m components.nbc105.p28_material_card ../outputs/Common480_SHS350x16_R84x15_P28 ../outputs/P28_Move/Materials
```

The reader uses the 20261226_114843 common MRSM and ESM design with the matching model hash in each layout. It records the arguments that the existing constructor would send to OpenSees for all 3,750 frame segments and 3,200 wall shells with all ends confined. No analysis starts. Materials.csv lists distinct material combinations by layout. Bars.csv spot-checks the first design record for each family. Hashes bind both tables to the saved files.

M1 had eight matching material assignment files when inspected. Their distinct strength, strain, bar-count, hoop and wall-ratio signatures and frame steel law agree with the reconstruction. A matching assignment can come from an unfinished run. M0 and M2 through M6 have reconstructed values only. The comparison excludes torsion assignments, individual section-tag placement, contact, demand and solver completion. These files provide no approval for construction, no validation of expected in-situ strengths and no evidence about CHS or deeper beam variants.

## Inputs across M0 through M6

Compression magnitudes are positive here. OpenSees takes negative concrete compressive stress and strain. A strain of 0.002 means 0.2%. The project uses M45 cube strength times 0.8 for the 36 MPa cylinder input. It uses the nominal 500 MPa bar yield directly in Steel02 frame and SteelMPF wall laws. No separate expected-strength multiplier was applied in those calls. Confinement gains follow the configured hoop geometry and [Mander, Priestley and Park, 1988](https://doi.org/10.1061/%28ASCE%290733-9445%281988%29114%3A8%281804%29) implementation.

| Concrete region | Law | Peak MPa | Peak strain | Limit reference |
|---|---|---:|---:|---:|
| Beam and column cover | Concrete01 | 36 | 0.002 | 0.006 |
| Beam core | Concrete04 | 37.67–46.20 | 0.002463–0.004834 | 0.005724–0.010144 |
| Column core | Concrete04 | 50.73–58.76 | 0.006091–0.008321 | 0.008136–0.010135 |
| Wall web | ConcreteCM in FSAM | 36 | 0.002 | 0.006 |
| Wall end | ConcreteCM in FSAM | 49.78–73.26 | 0.005828–0.012349 | 0.009434–0.015402 |

For frame fibres the last column gives the cover loss or core ultimate input. For wall panels these are reporting references. ConcreteCM takes its own shape parameters. Do not treat a wall reference as an explicit stress cutoff. The M1 coupling beam uses a shear hinge with the TESTED pinching setting. Its 100 physical beams have separate design rows. No concrete fibre curve for that hinge can be inferred from the beam core rows.

M1 beam 251 has eight 25 mm top bars in one layer and ten 20 mm bottom bars in two layers at the sampled zone. Column 20 has forty 32 mm bars. Pier X6_Z0-2.3_X6-8 has 20 mm web bars at 100 mm and twelve 32 mm end bars. Coupling beam X6_Z2.3_gap8-10 has fourteen 25 mm bars per diagonal. Verify each member and zone separately before using the schedule.
