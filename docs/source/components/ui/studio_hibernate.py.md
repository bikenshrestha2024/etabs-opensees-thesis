# Hibernate the Windows PC

[Studio button](../../../../components/ui/studio_hibernate.py) · [Mocked tests](../../../../tests/test_studio_hibernate.py) · [Damped NLTHA monitor](studio_damped_nltha.py.md)

Save your work across all open applications. To hold jobs at an accepted step, use **Pause selected** and wait for **PAUSED LIVE**. Leave the workers and queue open.

**Hibernate PC…** checks support, then opens a confirmation dialog with **No** selected by default. Choosing **Yes** suspends the entire PC if Windows accepts the request. No analysis advances while the PC is hibernating. **Hibernate unavailable** explains when Windows support cannot be verified. The button does not enable hibernation, alter power settings or force applications to close.

Continuing the live solver depends on Windows restoring the same session. A restart, failed resume or closed worker loses its in-memory state. Saved response histories cannot restore that state. After wake, check the queue and worker progress, free space and recent logs. Use **Resume selected** for jobs you paused manually.

The monitor packs the widget returned by `add_hibernate_button(parent)`. Power requests require a visible button, explicit confirmation and a second availability check. The code locates the Windows utility through [GetSystemDirectoryW](https://learn.microsoft.com/en-us/windows/win32/api/sysinfoapi/nf-sysinfoapi-getsystemdirectoryw), checks [IsPwrHibernateAllowed](https://learn.microsoft.com/en-us/windows/win32/api/powrprof/nf-powrprof-ispwrhibernateallowed) and requests only [local hibernation with /h](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/shutdown). The tests simulate the interface and the OS request.
