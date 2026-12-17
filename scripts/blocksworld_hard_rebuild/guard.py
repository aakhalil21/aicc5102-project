"""Fail loudly if the rebuild tries to reach a model API or the network (same rule as the Boxoban follow-ups)."""
from __future__ import annotations

import builtins
import socket


class NetworkBlocked(RuntimeError):
    pass


def _blocked(*_args, **_kwargs):
    raise NetworkBlocked("The hard BlocksWorld rebuild is local search only; an API/network call was attempted")


def install():
    """Block openai imports, non-loopback DNS lookups and every non-loopback socket connection in this process."""
    if not getattr(socket.socket.connect, "_bw_rebuild_blocked", False):
        original_connect = socket.socket.connect

        def connect(self, address, *a, **k):
            host = address[0] if isinstance(address, tuple) else address
            if isinstance(host, str) and host in ("127.0.0.1", "::1", "localhost"):
                return original_connect(self, address, *a, **k)
            _blocked()
        connect._bw_rebuild_blocked = True
        socket.socket.connect = connect
    if not getattr(socket.getaddrinfo, "_bw_rebuild_blocked", False):
        original_getaddrinfo = socket.getaddrinfo

        def getaddrinfo(host, *a, **k):
            if host in (None, "127.0.0.1", "::1", "localhost", b"localhost"):
                return original_getaddrinfo(host, *a, **k)
            _blocked()
        getaddrinfo._bw_rebuild_blocked = True
        socket.getaddrinfo = getaddrinfo
    if not getattr(builtins.__import__, "_bw_rebuild_blocked", False):
        original_import = builtins.__import__

        def guarded_import(name, *a, **k):
            if name == "openai" or name.startswith("openai."):
                _blocked()
            return original_import(name, *a, **k)
        guarded_import._bw_rebuild_blocked = True
        builtins.__import__ = guarded_import
