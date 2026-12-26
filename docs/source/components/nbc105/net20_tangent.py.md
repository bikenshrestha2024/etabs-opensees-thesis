# NET20 support-only tangent recovery

[Source](../../../../components/nbc105/net20_tangent.py) · [Derivation and scope](../../../validation/NET20_TANGENT.md) · [Tests](../../tests/test_net20_tangent.py.md)

Run `python -m components.nbc105.net20_supports ../outputs/Common480_SHS350x16_R84x15_P28 ../outputs/NET20_406 M1 --tangent` with the project interpreter. The default command still writes `Supports20`. The optional argument selects `Tangent20` instead. Each output folder must be new.

The support replay calls `instrument(text)` on the source whose hash was checked by the replay driver. It captures preloaded axes and axial forces with `prepare` before the zero spectrum, then applies equal and opposite geometric corrections to the incident frames and their support nodes. The `record` function writes `uls_modal_balance.csv` and `sls_modal_balance.csv` before combination. The final `Audit.csv` includes the unadjusted CQC base resultant and error alongside the tangent fields. Only the optional path writes the new fields.
