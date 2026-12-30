# B21 receiver link tests

[Test module](../../../tests/test_brace21_links.py) · [Table builder](../docs/validation/20261230_OUTRIGGER_BEAMS/brace21_links.py.md)

- Select the 168 common receiver zones and check the 74 changed zones, 26 beams, storey 25 and beam 577 at its start.
- Test a shared cage. The tighter copy must acquire a new frame40 ID and preserve every field except the pitch and ID. Reject incompatible link counts, dimensions, fibre identities or initial pitches.
- Refuse a stale digest or an existing target without writing the requested directory.
