# Literature batch L182-L186: can it improve the model? (private uploads, skimmed)

Status: leads and applicability only. No value from these papers is registered in code. Texts were skimmed (abstract, test tables, applicability statements), not read in full. Uploads are private and not committed.

Lintel geometry used for applicability (ETABS wall objects 831-834 and the 100 listed objects): clear span 2.0 m, depth 1.5 m, thickness 0.6 m, ln/h = 1.33; shear span a = ln/2 = 1.0 m; with d about 0.9 h (assumed) a/d is about 0.74. Reinforcement type unknown.

| ID | Paper | Use for this thesis | Improvement possible now? |
|---|---|---|---|
| L182 | Mihaylov and Franssen (2017), Eng. Struct. 152, 370-380, DOI 10.1016/j.engstruct.2017.09.024 | Sliding-shear / diagonal-compression strength model for conventionally reinforced short coupling beams; database of 24 tests (a/d 1.11-2.27, includes Paulay 1969 beams, which the model reproduces at mean Vexp/Vpred 1.12, COV 8.4 %). The paper states the assumption should not be applied to a/d below 1.0. | Strength reference only, and NOT validated at our a/d of about 0.74. Cannot be used as a stiffness or hinge model. Candidate for a shear-capacity check of the lintel once reinforcement is known. |
| L183 | Mihaylov (2019), Eng. Struct. 182, 501-509, DOI 10.1016/j.engstruct.2018.11.066 | Kinematic shear model for fibre-reinforced short beams without diagonal bars. | No. Lintels are not known to be fibre-reinforced. Background for the L182 kinematics only. |
| L184 | Fathalla and Mihaylov (2022), J. Adv. Concr. Technol. 20, 507-524, DOI 10.3151/jact.20.507 | Shear strength of short walls with shear-span/height a/h up to 3.0 (dataset of 29 specimens, 20-60 MPa concrete). | No for the culprit mesh panels: they are mesh pieces of storey-height walls, not short walls. Possible later for the base storey or deep wall piers, as a strength check, not a solver fix. |
| L185 | Alves de Souza and Brena (2020), Rev. Constr. 19(3), 224, DOI 10.7764/RDLC.19.3.224 | Monotonic ATENA2D analysis of the four cyclic coupling-beam tests of Brena and Ihtiyar (2011): measured/calculated mean 0.97 at yield and 1.11 at peak (COV 5-6 %), displacements under-predicted because cyclic degradation is not modelled. | Partial: supports using monotonic envelopes for strength only. It confirms that displacement/hysteresis is the hard part, so it does not give a hinge stiffness for ln/h 1.33. |
| L186 | Abood et al. (2025), Buildings 15(2), 191, DOI 10.3390/buildings15020191 | Machine-learning (SVR-PSO) shear-capacity prediction from a 100-specimen coupling-beam dataset. | No for modelling. Possible cross-check of lintel shear capacity if the dataset is released and the reinforcement type is known; the ML model has no mechanical basis and is not a solver or stiffness input. |

## Reading for the thesis
- None of the five supplies an effective stiffness or cyclic hinge law for conventionally reinforced beams at ln/h 1.33. That need is still covered by L180 (stiffness ratio equations), L181 (rotation values) and L112, as already recorded.
- L182 and L185 do support one practical point: for short conventionally reinforced beams, shear/sliding-shear strength controls and deformation capacity is smaller, which matches the lintel shear problem seen in the user's ETABS model. A shear-capacity check of the 100 lintels needs the reinforcement (stirrup ratio, longitudinal ratio, concrete strength), which is not available.
- No code change follows from this batch.
