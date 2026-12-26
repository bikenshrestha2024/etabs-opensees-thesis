# Why two M1 brace checks differed

[Controlled replay](../../REPORTS/STUDIES/CHS406/Isolation/M1.csv) · [Tube comparison](CHS406_THICKNESS.md) · [Source guide](../source/components/nbc105/chs406_isolation.py.md)

**The compression increase is reproducible.** M1 brace 1232, element 103759, CHS 406.4 × 20 mm had the same 7,214.375 kN face-to-face resistance in both calculations. The 126.107 kN difference in demand arises from the concrete area beside the steel plate and the geometric transformation. Changing the assumed buckling length affects the resistance separately.

| Wall RC beside P28 | Frame geometry | Compression (kN) | Face ratio | Full-pin ratio |
|---|---|---:|---:|---:|
| Gross | First order | 6,700.229 | 0.928733 | 0.979691 |
| Gross | P-Delta | 6,770.568 | 0.938483 | 0.989976 |
| Net | First order | 6,754.808 | 0.936298 | 0.987672 |
| Net | P-Delta | 6,826.336 | 0.946213 | 0.998131 |

Starting from gross concrete and first-order response, excluding concrete displaced by the plate adds 54.579 kN. Activating P-Delta on the original gross case adds 70.339 kN. The remaining interaction contributes 1.189 kN. The face-to-face length is 3.5674 m. The full 4.8415 m pin distance gives 6,839.121 kN resistance, leaving 12.786 kN using the net P-Delta action. See the [thickness study](CHS406_THICKNESS.md) for the material and restraint assumptions.

## Same load and same station

All four solves apply `ESM_ULS_E_Y_NEG_PARALLEL_YEminus`, with 1.0 D + 0.3 L, negative Y action and negative accidental eccentricity. The seismic weight is 276,586.8616 kN. Gross and net Rayleigh Y periods are 2.26128046 s and 2.27131692 s. Both exceed the same 1.92197978 s cap, so the adopted Y base shear is identical at 25,697.72669 kN. The X Rayleigh period changes, but this combination contains no X force.

The paired source is `Common480_CHS406x20_P28/M1`, signed run `20261226T140541_547956Z_0d723ad7` and design `20261226_200707`. Its gravity and force records use a first-order elastic domain. The gross replay retains the cracked 600 mm concrete shell alongside the P28 steel shell. The net replay uses the [net concrete transformation](../../components/nbc105/chs457_net.py) with unchanged steel and weight. Both use the same fixed opening geometry, M45, released pins and 32 foundations. The gross first-order and net P-Delta replays each reproduce the corresponding stored signed compression magnitude to within 0.000001 kN.

This is an ESM ULS comparison for a single member under one signed load. It establishes the origin of the difference, without extending the finding to other members, other cases, or nonlinear qualification.
