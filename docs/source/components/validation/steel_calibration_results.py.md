# Steel02 calibration results

[Python source](../../../../components/validation/steel_calibration_results.py) · [Coupon workflow](../../../../Calibration_Steel02/README.md)

The coupon runner and workbench share the required artifact names. The runner
publishes the versioned completion report after hashing the eight expected files. The
workbench verifies the registered bytes at load time and parses the same
comparison CSV snapshot it hashed. Both the saved comparison and publication
use the existing 256 training and 86 withheld-sample split. Stress remains
in MPa and strain remains dimensionless.

Earlier reports without the schema and artifact hash map still receive the numerical
shape, ordering, finiteness and optimizer checks. The workbench identifies
these as legacy runs. The map checks file identity against the local report.
Experimental validity, grade assignment and project transfer require
separate evidence.
