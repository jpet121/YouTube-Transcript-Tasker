"""Exercise explicit faults and real resources in isolated filesystem tests.

Check the caption adapter against production validation; avoid live-service claims.
"""
from contextlib import contextmanager
import ctypes
import os
from pathlib import Path


class ScriptedCaptions:
    def __init__(self, *outcomes):
        self.outcomes = iter(outcomes)
        self.calls = []

    def __call__(self, entry, config):
        self.calls.append((entry['id'], tuple(config['languages'])))
        try:
            outcome = next(self.outcomes)
        except StopIteration:
            raise AssertionError('Unexpected caption request: ' + entry['id']) from None
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


class ContendedReplace:
    """Model N sharing violations, then delegate atomic replacement to the OS."""
    def __init__(self, failures):
        self.failures = failures
        self.calls = 0

    def __call__(self, source, destination):
        self.calls += 1
        if self.calls <= self.failures:
            raise PermissionError('Explicit sharing-violation fixture')
        os.replace(source, destination)


@contextmanager
def windows_read_lock(path):
    """Keep read access available, deny actual Windows rename/delete access."""
    if os.name != 'nt':
        raise RuntimeError('This resource needs Windows CreateFileW')
    from ctypes import wintypes
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    create = kernel.CreateFileW
    create.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                       wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE)
    create.restype = wintypes.HANDLE
    close = kernel.CloseHandle
    close.argtypes = (wintypes.HANDLE,)
    close.restype = wintypes.BOOL
    handle = create(str(Path(path).resolve()), 0x80000000, 1, None, 3, 0x80, None)
    if handle == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        yield
    finally:
        if not close(handle):
            raise ctypes.WinError(ctypes.get_last_error())
