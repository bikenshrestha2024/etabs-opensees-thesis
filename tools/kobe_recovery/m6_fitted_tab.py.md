# Reading the fitted M6 pilot

Open **M6 · Fitted walls** in the [Kobe monitor](m6_direct_view.py). The selector starts with **Cube · 10 ms** when the cube-grade folder exists. Choose **Cube half · 5 ms** for the independent refined-step run. The earlier **45 MPa sensitivity** runs remain selectable at both step sizes. An older archive with no Cube folder opens on its original 10 ms trial. Switching views reads existing files only. The tab refreshes every five seconds without importing OpenSees or sending any worker commands. See [the fitted worker](m6_fitted_kobe.py) for run controls and [the wall checks](m6_wall_paths.py.md) for the material basis.

## Which data the tab shows

- Each row uses its own last accepted time from `Fitted_Kobe/{Cube,CubeHalf,Primary,Half}/{XY,YX}/Progress.json`. Compare histories at matched times. The table alone cannot establish the peak, drift reduction or accuracy.
- The receipt must match M6, orientation, Kobe, the wall assignment, the hash of `Trial.json`, nominal time step, dual convergence test, 16 coupons, 32 supports, 40 dampers and shared header nodes. The Cube folders must also match the recorded cylinder factor, strength and strain, modulus and tensile threshold. An absent file shows **Pending**. A stopped sensitivity run with the marker `Fitted_Kobe/SensitivityStopped.json` shows **Partial**, keeping its last accepted response separate from new pilots. Invalid data clear that row. After 90 seconds without an update, the last dynamic sample stays visible as **No fresh update**. This state cannot establish whether a process is active.
- The roof displacement and base force retain recorder signs. The largest absolute centre drift for each axis retains the sign of the governing storey. The last 32 KiB of `Storey_Centre_History.csv` must include one complete row per level at the accepted time and reproduce both recorded drift magnitudes. L13 means storey 13. A missing or torn sequence suppresses both drift results until a complete match appears.
- Residuals are the maximum absolute force and moment components over the assembled free equations at the displayed step. The coupling-beam joint and member checks are separate. A finish status records solver completion only.
- The first web coupon supplies the modulus, onset threshold, measured peak stress and strain magnitude. For [M45 cube-grade runs](m6_cube_wall.py.md), the assumed 0.80 factor gives a 36 MPa cylinder basis for the web and confined regions. The archived [sensitivity case](m6_wall_paths.py.md) targeted a 45 MPa web peak with 36 MPa cylinder strength as the confinement input. Confirm the factor against concrete tests.

## Assessing the one-week schedule

Each worker's seconds per 10 ms equals cumulative dynamic seconds times 0.01 divided by accepted simulated seconds. Retries are cumulative through that receipt. Two concurrent workers operating eight hours daily for seven days supply 403,200 worker-seconds. Fourteen Kobe runs of 40.94 s contain 57,316 equivalent 10 ms intervals, leaving **7.03 seconds per interval** on average. Setup, manual pauses, quality checks and reference runs reduce this allowance. Strong-motion retries can change the observed average considerably.

Run `python -m pytest -q tests/test_m6_fitted_tab.py` to verify monitoring and refresh behavior with synthetic receipts and mocked Tk widgets.

The cube view displays the tensile argument from the actual coupon alongside the compression threshold. [IS 456 flexure and fib direct tension](m6_cube_wall.py.md) have separate purposes. The tab uses the same [frozen receipt check](m6_fitted_review.py.md) as the HTML view so a stopped pilot retains its accepted response.
