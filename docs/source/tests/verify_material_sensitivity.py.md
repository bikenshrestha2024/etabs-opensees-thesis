# Material sensitivity and solver selection

[Tests](../../../tests/verify_material_sensitivity.py) exercise dispatch with a fake OpenSees API. The optional Pardiso path must register a PythonSparse CSR solver. The missing oneMKL case must raise without falling back to a different system. [Backend tests](../../../tests/test_pardiso_system.py) compare numerical results on equipped machines.
