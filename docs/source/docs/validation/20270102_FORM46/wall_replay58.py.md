# wall_replay58.py

[Source](../../../../../docs/validation/20270102_FORM46/wall_replay58.py) · [Method](../../../components/ui/section58.py.md) · [Evidence](../../../../validation/20270102_FORM46/README.md)

Pass four paths in order to the script. These are the outputs root, published QuickResults/Sizes folder, a fresh scratch directory and an unused destination filename for the compressed JSON. Reuse scratch files only to resume an interrupted replay of the exact same immutable evidence and code. Keep both outputs separate from all runs.

For each verified run the replay checks the identity, completion record, reinforcement and member history hashes. It validates the time base, channel order and 375 unique pier cuts. With the recorded geometry, hoop configuration and material basis it calculates the whole-section interaction for each saved sample. The output retains each strength's maximum, location, simultaneous force triple, affected cut count and input hashes. Total sample count is the sum of samples times cuts for each interval, counted once across strength choices. Compare the resulting digest and run identities before updating the reader.

This is a postprocessor. It never starts or restarts a simulation. Sampling can miss intermediate peaks.
