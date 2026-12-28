# Common550 audit tests

Run `python -m pytest -q tests/test_net550_screen.py`. [These tests](../../../tests/test_net550_screen.py) check unequal apex arms, a changed post-buckling assumption, absent braces, non-finite ratios and rejection of inconsistent or edited member tables. They also verify that identical model fingerprints do not merge the two wall conventions, that a wrong net thickness blocks selection and that a later gravity job cannot override the one bound to the result files. See [the audit scope](../components/nbc105/net550_screen.py.md).

The tests also distinguish the archived allowance on shear from equivalent torsion, reject inconsistent factors and reproduce the governing two-layer faces at levels 12 and 24.
