# Coupling-beam links took load from the wall

23 December 2026

## Problem

In the hinge model, stiff links tie each coupling beam to the wall edge over the beam depth. The old links were fixed at both ends of the wall edge. They formed a second, stiffer wall edge, so wall stresses beside the beams were too low. The pier totals were correct. PEER TBI 2.03 §4.2.1 warns that the connection between beam elements and wall elements must be modelled so that forces transfer correctly.

## Correction

The links are now pinned at the wall and pass only the beam end forces. The end moment enters as a horizontal couple over the beam depth. The shear enters once, at a wall node or through an embedded-node tie at mid-depth (`ASDEmbeddedNodeElement`, four retained nodes). The links then have almost no stiffness along the wall edge (factor 1e-6). A beam end with neither uses the lower link for the shear. A demand file made with the old links is rejected.

## Test against a fine shell wall

Two piers with a coupling beam, compared with a 0.125 m shell mesh. A ratio of 1.00 is the fine mesh.

| Quantity | Old links | New links |
|---|---:|---:|
| Edge-strip force beside the beam, sideways load | 0.79 | 1.12 |
| Edge-strip force beside the beam, vertical load | 0.54 | 1.10 |
| Top displacement, sideways load | 0.93 | 0.94 |
| Shortening, vertical load | 0.94 | 1.01 |

The links alone had stiffened a pier by 5 to 8 %. The edge strip now reads about 10 % high on this wall. That is on the safe side for a stress screen, and the pier totals stay the better number for design checks. `tests/test_jamb_link_load_path.py` keeps these results.

## M2 demand

Coupling-beam shear for M2 was solved again with the new links and without the replaced steel braces. See [damper hosts](../source/components/model/damper_hosts.py.md).

## Sources

- [PEER TBI 2.03](https://peer.berkeley.edu/sites/default/files/final_tbi_report_10.9.2017_0.pdf), §§4.2.1 and 4.6.5
- [elasticBeamColumn](https://openseespydoc.readthedocs.io/en/latest/src/elasticBeamColumn.html)
- [SFI-MVLEM-3D](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/E_SFI_MVLEM_3D.html)
- [LATBSDC 2023 changes, Dragovich 2025](https://ceae.ku.edu/sites/ceae/files/images/Structures%20Conference/2025/dragovich-presentation.pdf)
