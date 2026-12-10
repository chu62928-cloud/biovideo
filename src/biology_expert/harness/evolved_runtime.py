"""Hash-pinned primitive adapters. Generated source executes only in the renderer sandbox."""
import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

from ..parametric_scene import RasterScene

REPO = Path(__file__).resolve().parents[3]
SANDBOX = REPO / "scripts/sandbox_exec.py"
WORKER = Path(__file__).with_name("evolution_worker.py")
DEFAULT_PRIMITIVES = Path(__file__).resolve().parents[1] / "evolved_primitives"


class SandboxError(ValueError):
    pass


def sandbox_call(source, operation, payload=None, *, video=None, tests=None, destination=None):
    if not SANDBOX.is_file():
        raise SandboxError("Renderer sandbox is unavailable")
    # The existing launcher confines the job to this root and drops privileges.
    job_root = Path("/root/autodl-tmp/code2biovideo")
    if sys.platform != "linux" or not job_root.is_dir():
        raise SandboxError("Evolved primitives require the configured Linux renderer sandbox")
    with tempfile.TemporaryDirectory(prefix="primitive-sandbox-", dir=job_root) as tmp:
        job = Path(tmp)
        shutil.copytree(REPO / "src", job / "src",
                        ignore=shutil.ignore_patterns("__pycache__", "evolved_primitives"))
        package = job / "src/biology_expert/evolved_primitives"
        package.mkdir()
        (package / "candidate.py").write_bytes(source)
        shutil.copyfile(WORKER, job / "worker.py")
        (job / "request.json").write_text(json.dumps(payload or {}), encoding="utf-8")
        if video is not None:
            shutil.copyfile(video, job / "input.mp4")
        if tests is not None:
            (job / "test_generated.py").write_text(tests, encoding="utf-8")
        process = subprocess.Popen([sys.executable, str(SANDBOX), str(job), "python",
                                    "worker.py", operation], stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, start_new_session=True, text=True,
                                   errors="replace")
        try:
            log, _ = process.communicate(timeout=60)
        except subprocess.TimeoutExpired as exc:
            os.killpg(process.pid, signal.SIGKILL)
            process.communicate()
            raise SandboxError("Primitive sandbox exceeded 60 seconds") from exc
        if process.returncode:
            raise SandboxError(log[-12000:] or f"Sandbox exited with {process.returncode}")
        result = job / "response.json"
        if result.is_symlink() or not result.is_file() or result.stat().st_size > 2_000_000:
            raise SandboxError("Missing or invalid sandbox result")
        value = json.loads(result.read_text(encoding="utf-8"))
        if not isinstance(value, dict):
            raise SandboxError("Sandbox result must be an object")
        if destination is not None:
            for name in ("diagram_raw.mp4","object_registry.json","diagram_ir.json","diagram_pipeline.json"):
                path = job / name
                if path.is_symlink() or not path.is_file():
                    raise SandboxError(f"Missing sandbox artifact: {name}")
                shutil.copyfile(path, destination / name)
        return value | ({"test_log":log[-12000:]} if tests is not None else {})


class SandboxedRasterScene(RasterScene):
    """A pre-rendered raster artifact returned through the ordinary production path."""

    def __init__(self, folder, registry):
        self.folder = folder
        self.registry = registry

    def render(self, folder):
        path = self.folder / "diagram_raw.mp4"
        target = folder / path.name
        if target != path:
            shutil.copyfile(path, target)
        return target


def bind_primitive(source, metadata):
    from .archetypes import ArchetypePlugin

    def validate(ir):
        return sandbox_call(source, "validate", {"ir":ir})

    def compile_ir(ir, scene, folder, ctx):
        registry = sandbox_call(source, "render", {"ir":ir,"scene":scene}, destination=folder)
        return SandboxedRasterScene(folder, registry)

    def audit(video, registry):
        return sandbox_call(source, "audit", {"registry":registry}, video=video)

    return ArchetypePlugin(metadata["NAME"],metadata["SUMMARY"],metadata["PROMPT"],
                           validate,compile_ir,audit,metadata["VISUAL_CONVENTIONS"],
                           {"default":metadata["EXAMPLE_SPEC"]},frozenset(metadata["ALLOWED_FIELDS"]),
                           fixed_layout=True, source_sha256=hashlib.sha256(source).hexdigest())
