"""Interactive Windows hibernation for the Studio monitor.

[REF docs/source/components/ui/studio_hibernate.py.md]
"""
import ctypes
from pathlib import Path
import subprocess
import sys


def _hibernate_exe():
    """Return the system utility only if Windows reports S4 available."""
    if sys.platform != "win32":
        return None
    try:
        directory = ctypes.create_unicode_buffer(32768)
        system = ctypes.WinDLL("kernel32").GetSystemDirectoryW
        system.argtypes = [ctypes.c_wchar_p, ctypes.c_uint]
        system.restype = ctypes.c_uint
        if not 0 < system(directory, len(directory)) < len(directory):
            return None
        folder = Path(directory.value)
        allowed = ctypes.WinDLL(str(folder / "powrprof.dll")).IsPwrHibernateAllowed
        allowed.argtypes = []
        allowed.restype = ctypes.c_ubyte
        exe = folder / "shutdown.exe"
        if allowed() and exe.is_absolute() and exe.is_file():
            return exe
    except (AttributeError, OSError):
        return None
    return None


def add_hibernate_button(parent):
    """Return an unpacked button. Only a confirmed click in a visible window can hibernate the PC.

    [REF docs/source/components/ui/studio_hibernate.py.md]
    """
    from tkinter import messagebox, ttk

    def request():
        window = parent.winfo_toplevel()
        if not button.winfo_viewable():
            return
        exe = _hibernate_exe()
        if not exe:
            messagebox.showinfo("Hibernate unavailable",
                                "Windows hibernation is unavailable. Keep this session open. "
                                "No power settings have been changed.", parent=window)
            return
        confirmed = messagebox.askyesno(
            "Hibernate this PC?",
            "Save your work in all applications first. Hibernation suspends the entire PC and all analyses.\n\n"
            "Leave any running solver terminals open, even while paused. "
            "Continuing depends on Windows successfully restoring this session. A restart or failed resume "
            "loses live solver state. After waking, check that running jobs advance and resume any jobs "
            "you paused manually.\n\nHibernate the PC now?",
            default=messagebox.NO, icon=messagebox.WARNING, parent=window)
        if confirmed is not True or not button.winfo_viewable():
            return
        if _hibernate_exe() != exe:
            messagebox.showwarning("Hibernate unavailable", "Windows hibernation availability changed. "
                                   "No request was sent.", parent=window)
            return
        try:
            subprocess.run([str(exe), "/h"], check=True, creationflags=subprocess.CREATE_NO_WINDOW)
        except (OSError, subprocess.CalledProcessError) as exc:
            messagebox.showerror("Could not hibernate", f"Windows did not accept the request.\n{exc}", parent=window)

    label = "Hibernate PC…" if _hibernate_exe() else "Hibernate unavailable"
    button = ttk.Button(parent, text=label, command=request)
    return button
