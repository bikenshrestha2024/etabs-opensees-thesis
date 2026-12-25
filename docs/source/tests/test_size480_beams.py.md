# Size480 beam proposal regression checks

Run `python -m pytest tests/test_size480_beams.py` to check signed and modal envelopes, hooks, bar selection, the strict column-to-beam threshold, confinement, capacity shear, missing wall data and the GUI command. See [the model procedure](../components/nbc105/size480_beams.py.md) for the seven-layout integration run.

One test holds the column rule: the 2% selection reserve is dropped where the extra bar would make the beams too strong (NBC 105:2025 Annex A §4.4.4, printed p. 74).
