# Cyclic checks for the 100 shared-node coupling springs

[m6_shared_cycles.py](m6_shared_cycles.py) replays the project's isolated 474 shear test for all 100 CQC-derived strengths. It requires the [shared modal calculation](m6_shared_modal.py.md), its dedicated hinge 474 trial and the five-state shared gravity receipt. Use a separate process with the project Python environment and the private one-metre support scripts installed. The program creates and wipes isolated OpenSees domains in its own process.

## Reproduce the saved evidence

Run from the private `One_Metre` folder in PowerShell. The example assumes the project workspace layout.

```powershell
python -B ../../../../edge-gravity-main/tools/kobe_recovery/m6_shared_cycles.py --verify
```

From the repository root, use `python -B tools/kobe_recovery/m6_shared_cycles.py --one-metre <private-folder> --verify` with the absolute folder path. Use the same command without `--verify` to write a first result after a fresh shared modal run. The script refuses to replace existing cyclic evidence.

In verification mode, the script compares the regenerated summary and history CSVs byte for byte, checks the demand and output digests, sample counts and OpenSees version, then reports the hash of the checker that performed the replay. It permits a different checker hash because the original run used the private `Review_Cycles.py`. The original receipt remains unchanged.

## Loads, checks and limits

The program reads `M6_Edge_Kobe/Load_Path/SharedModal/Demand.json`. It rejects an interpolated connection manifest, duplicate object IDs, an inconsistent directional envelope, inadequate modal participation, a changed gravity source or a mismatched demand digest. The [project planner](../../components/model/lintel_beam_hinge.py) builds each candidate backbone. Object 474 must match its independently staged protocol and all 250 reference samples.

For each object the native one-dimensional zero-length model follows five prescribed branches of 50 displacement increments each. The targets are one half of the positive yield slip, one half of the negative yield slip, both signed ends of the force plateau and zero. Every step must achieve the prescribed motion within 1e-10 m. The end reaction plus the internal force must be below 1e-7 kN in magnitude. Positive and negative peak magnitudes must match the candidate nominal shear within relative tolerance 1e-8.

The `SharedModal` directory holds `All_Cyclic_Checks.csv` for one row per spring, `All_Cyclic_History.csv` for all 25,000 signed samples and `All_Cyclic_Checks.json` for the receipt. Forces are in kN. The history uses metres and the summary uses millimetres. This prescribed-slip trial checks the isolated spring implementation up to the plateau end. It cannot establish post-peak behavior, physical reinforcement capacity, assembled force transfer or earthquake response.
