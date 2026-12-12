"""36 — generate read-only Soil C 8-pair x M0–M6 x ULS/SLS batch configs.

Example:
python 30_SOIL_C_NLTHA_RUN_MATRIX.py --models-json D:/Thesis/Models/M0_M6_Directories.json --matched-dir D:/Thesis/Records/Matched --output-dir D:/Thesis/RunMatrix

Workflow ID: soil_c_nltha_run_matrix
[REF docs/programs/36_SOIL_C_M0_M6_RUN_MATRIX.md] Launcher usage and engineering scope.
"""
from components.nonlinear_time_history.soil_c_run_matrix import main


if __name__ == "__main__":
    main()
