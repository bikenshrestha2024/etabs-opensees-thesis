# My own checks tab

[Source](../../../../components/ui/studio_own_checks.py) · [Test](../../tests/test_own_checks.py.md) · [Checks](../validation/own_checks.py.md) · [Guide](../../../programs/MY_OWN_CHECKS.md)

Tab 7 of the [workflow window](studio_device_workflow.py.md). The main GUI, Module 37 and both Studios open the same tab. **Start** runs [launcher 45](../../45_MY_OWN_CHECKS.py.md) as a separate process, so the window stays usable and the checks go on if it closes. The table reads `Status.json` every 1.5 seconds. A failed check and an NBC 105 table with `FAIL` rows show in red. When the tab opens it shows the newest saved result of the model.
