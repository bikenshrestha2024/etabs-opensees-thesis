# Machine-learning surrogate for the damped outrigger NLTHA: what can be reused and what cannot

Status: planning note, 2026-12-13. Reference only; no code from the cited repository is copied. Source read: the public README and folder listings of the Nepal RC-building framework by Yadav (github.com/nirajkyadav/Framework_for_Seismic_Assessment_of_RC_Buildings, MIT licence; the accepted paper PDF, notebooks and metrics were not read).

## What that work does
About 1,900 RC building models across Nepal code classes, 54,000+ OpenSeesPy NLTHA response vectors, and tree and neural models (XGBoost, LightGBM, CatBoost, PyTorch, tuned with Optuna, explained with SHAP) that predict damage level from structure features such as the mean, predominant and natural periods. It is a stock-level damage classifier: many small simple buildings, one analysis each.

## Why it does not transfer directly
This thesis has one 25-storey outrigger building with nonlinear E-SFI walls and fluid viscous dampers. One full-record run costs hours (about 6 minutes for gravity, then 15 to 25 s per 0.01 s step, with failures from 2.5 s). A training set of thousands of full runs is impossible here, and a model trained on one building and a few records cannot predict an unseen building. A surrogate would only predict this building's response to changed damper inputs.

## What can be reused, in order of value
1. **Stop the stall first.** The sudden acceleration drop after 2.26 s is in the matched input (see the record impulsiveness audit): Y component swings 0.48 g in 0.05 s at 2.27 s, X 0.42 g at 2.37 s, and solver failures start at 2.48 s. Test a finer step through 2.2 to 2.7 s only, and read the failing wall panels in the stall note, before adding any ML.
2. **Reduced-order model plus full-run calibration.** Build a fast model of the same building (lumped storeys with the outrigger rotation and the FVD links, or the existing isolated Maxwell link replay driven by recorded storey motions) that runs in seconds. Calibrate it on 3 to 5 full NLTHA runs (periods, roof drift, link stroke). Then run it thousands of times.
3. **Surrogate on the reduced model's output.** Inputs: damper count, alpha, Cd, K, outrigger storey, record intensity. Outputs: peak roof drift, peak link force and stroke. Use a Gaussian process or gradient-boosted trees with a held-out set, report error against the full runs, and use SHAP only to rank inputs.
4. **Active learning.** Pick the next full NLTHA runs where the surrogate is least certain, so the few expensive runs are spent where they matter.

## What stays outside ML
Engineering acceptance, the readiness gate, and any lot sign-off. A surrogate result is a screening aid and is labelled as such. It needs an independent check against full runs before any damper design value is taken from it.

## Open items
Choice of reduced-order model, number of full calibration runs, record set (the repository holds the registered matched pairs), and the error tolerance the thesis will accept.
