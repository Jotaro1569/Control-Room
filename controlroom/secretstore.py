"""Tokens and client secrets, encrypted at rest.

On Windows each secret is sealed with DPAPI (CryptProtectData, current-user scope): the file is
useless on another PC or under another Windows account. It can't stop a program that already runs
as you, and nothing stored for an unattended app can. Elsewhere there is no built-in equivalent,
so files are only locked to your user (mode 600) and `status()` says so.
"""
import json
import os
import re
import threading

from . import paths

_ENTROPY = b"control-room/v1"
_lock = threading.RLock()


def _dpapi(data, protect):
    import ctypes
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    def blob(b):
        buf = ctypes.create_string_buffer(b, len(b))
        return Blob(len(b), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), buf

    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    PB = ctypes.POINTER(Blob)
    for fn in (crypt32.CryptProtectData, crypt32.CryptUnprotectData):
        fn.argtypes = [PB, ctypes.c_void_p, PB, ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, PB]
        fn.restype = wintypes.BOOL
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    kernel32.LocalFree.restype = ctypes.c_void_p
    src, _keep1 = blob(data)
    ent, _keep2 = blob(_ENTROPY)
    out = Blob()
    fn = crypt32.CryptProtectData if protect else crypt32.CryptUnprotectData
    ok = fn(ctypes.byref(src), None, ctypes.byref(ent), None, None, 0x1, ctypes.byref(out))  # 0x1: never show UI
    if not ok:
        raise OSError(ctypes.get_last_error(), "Windows could not unlock a saved sign-in")
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        kernel32.LocalFree(ctypes.cast(out.pbData, ctypes.c_void_p))


def encrypted():
    return os.name == "nt"


def _path(name):
    return paths.sub("secrets") / (re.sub(r"[^A-Za-z0-9_.-]", "_", name) + ".bin")


def save(name, obj):
    raw = json.dumps(obj).encode("utf-8")
    if encrypted():
        raw = _dpapi(raw, True)
    p = _path(name)
    tmp = p.with_suffix(".tmp")
    with _lock:
        fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_BINARY", 0), 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(raw)
        os.replace(tmp, p)


def load(name):
    p = _path(name)
    with _lock:
        if not p.exists():
            return None
        raw = p.read_bytes()
    if encrypted():
        raw = _dpapi(raw, False)
    return json.loads(raw.decode("utf-8"))


def delete(name):
    with _lock:
        try:
            _path(name).unlink()
        except FileNotFoundError:
            pass


def status():
    return ("Encrypted by Windows for your user account" if encrypted()
            else "Stored in files only your user can read (not encrypted on this system)")
