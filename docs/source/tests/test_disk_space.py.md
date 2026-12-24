# Tests of the compression after a run

[Test](../../../tests/test_disk_space.py) · [Module](../components/shared/disk_space.py.md)

The test compresses real files on Windows. It checks that they get smaller, that contents and dates stay the same, that small and already compressed files are left alone, and that a failure never stops a run.

```powershell
python -m pytest -q tests/test_disk_space.py
```
