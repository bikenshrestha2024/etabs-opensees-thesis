# Supplemental Kobe SLS history

[Source](../../../../components/ui/studio_kobe_replay.py) · [Operator guide](../../../programs/OPENSEES_STUDIO.md)

The module consumes paired input receipts and modal periods for a 25-storey elastic SLS tower with 48 supplemental nonlinear devices. The archived input cards supply device data and wall-edge identities. The worker checks registered samples against the local histories, applies the seismic preload at 32 physical supports, then advances 10 ms at a time with PDelta, UmfPack, Newton and average acceleration Newmark. The 5% Rayleigh model uses the supplied periods. No change to the time step or Newton convergence tolerance is used for the short check.

The reported maximum uses absolute signed interstorey drift at two matching plan coordinates per floor, including the in-plane rotation contribution. The 0.10 s prefix is a reproducibility check. The full 40.94 s recorder must contain 4,094 consecutive steps, all 50 finite Y channels and the reported peak. The comparison uses the user's strict less-than target against NBC 105:2025 §5.5.3, printed p. 37. This single pair cannot demonstrate suite compliance, component capacity or M0–M6 readiness.

Each replay writes its own folder under `07_NONLINEAR_TIME_HISTORY/KOBE_SLS_FVD_REPLAY`. The folder records device forces and piston stroke, floor displacements and accelerations, edge drifts and base resultants. Original study progress is separate from the replay log. Never treat these as fully nonlinear wall histories.
