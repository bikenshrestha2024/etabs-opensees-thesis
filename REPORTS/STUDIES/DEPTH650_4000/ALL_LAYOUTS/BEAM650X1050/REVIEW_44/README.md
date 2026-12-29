# Review 44 · M6 Loma Prieta YX

**Keep the full beam axial stiffness case separate.** Both 7.5 s intervals finished with the original tolerance. Full EA reduced peak Y edge drift from 0.8180% to 0.7031%, while X base shear rose 30.09%. This comparison leaves the revised L5 schedule and the 47 published P36 baseline windows unchanged.

[Workbook](Depth650_Review_44.xlsx) · [Word report](Depth650_Review_44.docx) · [Verification](../../../../../../docs/validation/20261230_REVIEW44) · [Baseline release](https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/depth650-records-20261227/window_06_M6.zip) · [Full EA release](https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/depth650-records-20261227/trial_M6_P36_Loma-Prieta_YX_EA1_9f7083b3.zip)

## Results for the full EA case

| Member | Numerical evidence |
| --- | --- |
| Beam | Combined shear and torsion reached 1.206972 on beam 784 at storey 4. The 155 flagged segments span 76 beams. The 117 shear-envelope flags are a subset. Native cover loss occurred on beams 784 and 810. |
| Column | Peak shear ratio 0.67933. First-yield reference 0.99428 and axial reference 1.69542. Concurrent axial force and bending remain a separate check. |
| Composite wall | Whole-pier shear ratio 0.73750. At 225 cuts a sampled concrete residual can be recovered. Of those, 25 reached the RC stress reference. Another 150 have variable link shear without a simultaneous component record. |
| Embedded plate | P36 shear ratio 0.28683. Sampled N–M–V exceeds the project reference at four cuts on three piers, with maximum 1.27427. |
| Coupling beams | Hinge rotation ratio 0.19891. Of 100 beams, 65 exceeded their shear-at-yield reference. |
| Braces | The compression reference fell from 1.05106 to 0.95126. All 72 retained braces are included. |
| FVD | Maximum force 1,357.37 kN, maximum terminal travel 11.30 mm, signed terminal work 896.81 kJ. The work integral agrees with the energy ledger. The recorder sign remains unverified. |

The two full EA over-limit checks, seven reference flags and one missing RC area check are distinct. Counts of flagged rows, sections and members cannot be added. MemberYX.csv reports the governing row for each criterion. ChannelsYX.csv gives all entry counts. The 40 receiver segments and 20 whole-span checks per model are listed separately in ReceiversYX.csv.

The study assumes full bond, compatible in-plane motion and rigid transfer at the assigned nodes. The 600 mm wall contains a 36 mm plate and 564 mm net concrete. Both M6 floors use 20 devices with Cd 5,200 and α 0.4. These numerical checks provide no final approval. In particular, they cannot resolve the P36 M5 Gorkha peak or the revised L5 elastic receiver flags.

## Reading the results

In Studio, open **Plate comparison → Member impact → M6 axial stiffness**. The two columns compare EA factors 0.00001 and 1.0. The Kocaeli and sizing views retain [Review 43](../REVIEW_43/). The workbook lists peak locations by model. A blank concrete residual indicates unresolved link action. The compression proxy in the legacy screen is separate from the native core strain in MaterialYX.csv.
