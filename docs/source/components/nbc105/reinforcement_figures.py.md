# Reinforcement figures

[Source](../../../../components/nbc105/reinforcement_figures.py) · [Design stage](reinforcement_design.py.md)

Draws four figures from a finished design.

| File | Content |
|---|---|
| `Beam_Line_Diagrams.png` | N, V, M and T along the most used beam line, with the strength of the chosen bars |
| `Column_Line_Diagrams.png` | N, V, M and T up the most used column line |
| `Wall_Pier_Diagrams.png` | N, V, M and vertical steel up each wall stack |
| `Design_Use.png` | Highest demand over strength at each level |

Beam moments are drawn to the joint centre. The design uses the column face, so the envelope can pass the strength line inside the joint.
