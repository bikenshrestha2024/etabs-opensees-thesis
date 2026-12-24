# Compression after a run

[Source](../../../../components/shared/disk_space.py) · [Test](../../tests/test_disk_space.py.md) · [Nonlinear run](../nonlinear_time_history/damped_outrigger.py.md) · [Run all checks](../model/run_all_checks.py.md)

Compresses the files of a finished run in place with Windows file compression (`compact /EXE:LZX`). Names, dates and contents stay the same, and every program reads the files as before. A nonlinear run and **Run all checks** do this by themselves at the end.

```powershell
python -m components.shared.disk_space "<case or run folder>" --idle-minutes 10
```

- Files under 64 KB, and formats that are already compressed such as xlsx, docx, pdf and png, are left alone.
- The SHA-256 of every file is compared before and after.
- `--idle-minutes 10` skips files that were changed in the last ten minutes, so a running solver is not disturbed.
- A compression problem is printed and never changes the result of the run. Nothing happens on a system without Windows file compression.

Measured on 24 December 2026: the saved results of M0 to M6 went from 19.4 GB to 6.1 GB. Text files shrink most, to between 3 % and 45 % of their size. The binary member histories shrink by 5 %.

A file that a program writes again is stored without compression until the next run ends.

## Verification

A successful compact process can leave files at full size. The shared helper skips links, retries ordinary files using Windows [FSCTL_SET_COMPRESSION](https://learn.microsoft.com/en-us/windows/win32/api/winioctl/ni-winioctl-fsctl_set_compression), checks file dates, sizes and hashes, then counts only measured reductions. The linear-only launcher uses the same NTFS operation with its own per-file audit. Mixed batches skip the two time-history directories.
