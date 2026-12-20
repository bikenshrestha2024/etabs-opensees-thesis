# M6 · taking a break during a long Kobe run

Open **Open_M6_Recovery.cmd** in the study workspace. Opening the viewer starts no solver and makes no power change.

## Power off for a break

1. Save your other work. In the **Power and recovery** panel choose **Pause PC · Hibernate…**. Confirm only when ready to pause the whole PC. Wait for it to power off before moving it.
2. Use the power button to wake Windows. Leave the viewer open. Wait until both active jobs have accepted a fresh increment and any held references have been checked. A slow increment can take several minutes.
3. Keep the existing reference monitor running. Each older worker waits for its own optimized process to exit, even when that exit is a failure. A paused reference should stay at its accepted time until released.

[Windows Hibernate](https://learn.microsoft.com/en-us/windows/win32/power/system-power-states) saves the system session to disk. Ordinary Shut down (including Fast Startup), sign-out and Restart end user processes. Hibernate can fail, for example if the saved image cannot be restored. Never force power off while the image is being written. The laptop does no solver work while off.

The viewer checks [S4 availability](https://learn.microsoft.com/en-us/windows/win32/api/powrprof/nf-powrprof-ispwrhibernateallowed), matches process birth times, commands, working directory, orientation, target, hold status and receipt times, and requires a live monitor for held workers. It flushes a small observation to `Direct/Power_Sessions/` before the explicit [hibernate command](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/shutdown). No forced closure or power-plan edits. The receipt contains no restorable solver memory. Verification uses [awake time](https://learn.microsoft.com/en-us/windows/win32/api/realtimeapiset/nf-realtimeapiset-queryunbiasedinterrupttime), process identity and fresh accepted steps after the first post-wake observation. If interrupted, check the worker receipts. An ETA can lag while the controller rebuilds its timing sample.

## If Windows has already closed the session

Reopen the launcher. **Rebuild XY…** and **Rebuild YX…** request a [checked cold replay](m6_cold_replay.py.md), one interrupted optimized orientation at a time. This starts with gravity and time zero in a fresh folder. It repeats the work already performed. Old files remain separate. Reproduction can fail when adaptive decisions differ. A failed check needs review. Do not concatenate histories or jump the OpenSees clock. The two earlier reference histories are archived evidence and have no cold replay button.

## Why the distinction matters

A local native 3.8.0 test used one ShellMITC4 element with the seven-layer confined wall section from M6 panel 105663. Two increments reached 600 kN. [Save](https://openseespydoc.readthedocs.io/en/latest/src/save.html) returned, but a fresh process running [restore](https://openseespydoc.readthedocs.io/en/latest/src/restore.html) could not create NDMaterial class tag 43. The comparison web without FSAM restored the same displacement and force. This test localizes a restart limitation. It does not diagnose dynamic convergence. See OpenSees [class tags](https://github.com/OpenSees/OpenSees/blob/master/SRC/classTags.h) and [object broker](https://github.com/OpenSees/OpenSees/blob/master/SRC/actor/objectBroker/FEM_ObjectBrokerAllClasses.cpp).

## Local files

Use the [concurrent queue](m6_direct_queue.py.md), [response watch](m6_response_watch.py.md), [hold monitor](m6_reference_hold.py.md), [viewer](m6_direct_view.py.md) and both recovery modules in `One_Metre/StepDriverConcurrent`. Keep the original trial driver and pinned checkout unchanged. Copy [the Windows launcher](Open_M6_Recovery.cmd) beside the workspace's `outputs` and `m6-clock-reference` directories. It points to the study's Python 3.12 environment on D. Cold rebuild logs are under `Direct`. Solver results and status are under `Step_Trials/ColdReplay`. No automatic Windows startup task is installed.
