"""Serialize sandbox launches sharing the sandbox UID process quota across pytest workers."""
import fcntl
import os
import tempfile
from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def sandbox_process_quota(monkeypatch):
    from biology_expert import diagram_renderer
    original = diagram_renderer.subprocess.run
    def guarded(args=None, *rest, **kwargs):
        if not isinstance(args,(tuple,list)) or not any(Path(str(x)).name=="sandbox_exec.py" for x in args[:2]):
            return original(args,*rest,**kwargs)
        lock = Path(tempfile.gettempdir()) / f"biovideo-pytest-sandbox-{os.getuid()}.lock"
        with lock.open("a") as handle:
            fcntl.flock(handle,fcntl.LOCK_EX)
            return original(args,*rest,**kwargs)
    monkeypatch.setattr(diagram_renderer.subprocess,"run",guarded)
