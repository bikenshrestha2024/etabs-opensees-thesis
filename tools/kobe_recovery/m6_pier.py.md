# Single storey controlled wall cut

In private One_Metre run `python m6_pier.py YX 2.70 4 W regular half residual` or `python m6_pier.py XY_02 2.80 10 E regular half residual`. The lower cut is fixed. Measured floor drift and twist drive eleven upper joints. The axial proxy distributes storey wall force by line length, 16 m in X and 18 m in Y. The 50 panels retain their native section assignments in the regular trial. Variants with substitute materials and held corrections are diagnostics. They must not be adopted as full building properties.

The static test omits inertia. The sample times refer to the driving history. Check the post-commit free-force discrepancy even after a small test norm. Use [the companion transient check](m6_pier_dynamic.py.md) for the sensitivity to inertia, damping and nominal time interval.
