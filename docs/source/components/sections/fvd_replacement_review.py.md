# Damper replacement review

[Source](../../../../components/sections/fvd_replacement_review.py) · [Sweep](../model/outrigger_storey_sweep.py.md) · [Joint screen](../../../../tools/kobe_recovery/apex_capacity.py.md)

Collects the numbers an engineer needs for three questions. It never fills in a decision. A decision typed into the JSON is kept when the review is made again.

1. **Steel braces replaced by dampers.** Drift of each damped layout beside its braced twin and the bare tower.
2. **Beam-midpoint joint.** Peak recorded pull and lift from the linked reduced histories against each beam cage on file. The bending ratio uses a 6 m beam with pinned and fixed ends. Gravity and frame actions are not included.
3. **Damper ratings.** Force and stroke for every sized Cd. The Cd bounds 0.85 to 1.15 and the 10 mm travel allowance are already inside the sizing values. The 1.3 speed case is shown separately.

## Findings on 22 December 2026

- With dampers, M2 drifts 6 % more than M1 under ULS MRSM. M4 is 1 to 3 % above M3. M6 is about 2 % below M5. Under ESM all three drift more than their braced twins, by up to 30 %. All values stay below the NBC limits.
- The joint pull reaches 3,175 kN in M2. The 6 × 32 mm trial cage yields at 4,825 kN if every bar shares it. **The 4 × 16 mm beam in the current nonlinear model yields at 1,206 kN, so that beam cannot carry the joint.** The beam needs a designed cage or a steel member.
- Cd 5200 reaches 2,938 kN of the 3,000 kN limit in M2 with the 1.3 speed case. That leaves 2 %. Movement is 51 mm of 125 mm.

The limits 3,000 kN and 125 mm are the study's own values. A maker must confirm them.
