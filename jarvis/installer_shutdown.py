from __future__ import annotations

import ctypes
import os
from ctypes import wintypes


_RUNNING_MUTEX = "Local\\JARVIS.Desktop.v1.Running"
_SHUTDOWN_EVENT = "Local\\JARVIS.Desktop.v1.Shutdown"
_WAIT_OBJECT_0 = 0


class InstallerShutdownSignal:
    def __init__(self) -> None:
        self._kernel32 = None
        self._mutex = None
        self._event = None
        if os.name != "nt":
            return

        self._kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self._kernel32.CreateMutexW.argtypes = (
            wintypes.LPVOID,
            wintypes.BOOL,
            wintypes.LPCWSTR,
        )
        self._kernel32.CreateMutexW.restype = wintypes.HANDLE
        self._kernel32.CreateEventW.argtypes = (
            wintypes.LPVOID,
            wintypes.BOOL,
            wintypes.BOOL,
            wintypes.LPCWSTR,
        )
        self._kernel32.CreateEventW.restype = wintypes.HANDLE
        self._kernel32.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
        self._kernel32.WaitForSingleObject.restype = wintypes.DWORD
        self._kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
        self._kernel32.CloseHandle.restype = wintypes.BOOL

        self._mutex = self._kernel32.CreateMutexW(None, False, _RUNNING_MUTEX)
        if not self._mutex:
            raise ctypes.WinError(ctypes.get_last_error())
        self._event = self._kernel32.CreateEventW(None, True, False, _SHUTDOWN_EVENT)
        if not self._event:
            error = ctypes.get_last_error()
            self._kernel32.CloseHandle(self._mutex)
            self._mutex = None
            raise ctypes.WinError(error)

    def shutdown_requested(self) -> bool:
        return bool(
            self._kernel32
            and self._event
            and self._kernel32.WaitForSingleObject(self._event, 0) == _WAIT_OBJECT_0
        )

    def close(self) -> None:
        if not self._kernel32:
            return
        for handle_name in ("_event", "_mutex"):
            handle = getattr(self, handle_name)
            if handle:
                self._kernel32.CloseHandle(handle)
                setattr(self, handle_name, None)
