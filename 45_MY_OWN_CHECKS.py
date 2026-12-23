"""Run your own checks: saved-run status, NBC 105 table, wall material, wall solver, braces and software tests.

Workflow ID: my_own_checks
Needs no assistant. Example: python 45_MY_OWN_CHECKS.py "D:\\Thesis\\M0" "D:\\Thesis\\M1"
Without a folder it runs the wall, solver and brace checks only. A finished check is not design acceptance.
[REF docs/programs/MY_OWN_CHECKS.md]
"""
import sys


def main(argv=None):
    """Run Module 45. [REF docs/source/45_MY_OWN_CHECKS.py.md]"""
    from components.validation.own_checks import main as run
    return run(argv)


if __name__ == "__main__":
    sys.exit(main())
