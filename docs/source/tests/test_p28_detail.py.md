# P28 detail and recorder regression tests

[Tests](../../../tests/test_p28_detail.py) · [Detailing](../../../components/nbc105/p28_detailing.py) · [Recorder vectors](../../../components/nbc105/p28_channels.py) · [Saved history index](../../../components/nbc105/p28_run_index.py)

Run `python -m pytest -q tests/test_p28_detail.py`. All forces and run receipts are synthetic. No solver or project file is required.

- Check the beam reinforcement ratios using each face's effective depth with a 41 mm edge allowance, the support half-area rule and close-link pitch.
- Check the two concrete leaves beside a 28 mm plate, the boundary steel ratio, short-pier flags and both terms of NBC 105:2025 Annex A Eq. 4.3.3.
- Reorder 12-, 24- and 30-value vectors by element tag and preserve every end component. Reject corrupt widths, identities, shapes and nonfinite values.
- Distinguish missing receipts, legacy completion gates and unknown history start times. Reject mixed events and inconsistent gate files.
