"""Trusted worker entrypoint, executed after the OS sandbox is installed."""
import importlib
import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace


def main():
    root = Path.cwd()
    sys.path.insert(0,str(root / "src"))
    from biology_expert.parametric_scene import RasterScene
    from biology_expert.overlay_composer import OverlayComposer, ffmpeg
    from biology_expert.scene_critic import l0_check

    for name in ("parametric_scene","ir_fields","canvas_geometry"):
        sys.modules[f"biology_expert.evolved_primitives.{name}"] = importlib.import_module(
            f"biology_expert.{name}")
    from biology_expert.evolved_primitives import candidate

    operation = sys.argv[1]
    request = json.loads((root / "request.json").read_text())
    ctx = SimpleNamespace(relative=lambda path: str(path.relative_to(root)))
    if operation == "validate":
        value = candidate.validate(request["ir"])
    elif operation == "audit":
        value = candidate.audit(root / "input.mp4",request["registry"])
        assert type(value["passed"]) is bool and isinstance(value["events"],list) and value["events"]
    elif operation == "render":
        scene = request["scene"]
        ir = candidate.validate(request["ir"],labels_required=bool(scene.get("diagram_labels")))
        renderer = candidate.compile_ir(ir,scene,root,ctx)
        assert type(renderer) is RasterScene, "Use compile_scene to construct the raster renderer"
        renderer.render(root)
        value = renderer.registry
    elif operation == "verify":
        scene = dict(scene_id="verification",title="Verification",duration=2,captions=[])
        ir = candidate.validate(candidate.EXAMPLE_SPEC)
        renderer = candidate.compile_ir(ir,scene,root,ctx)
        assert type(renderer) is RasterScene, "Use compile_scene to construct the raster renderer"
        raw = renderer.render(root)
        movie, layout = OverlayComposer().compose(scene | {"measured_diagram":True,"flow_layout":True},
                                                  raw,scene["duration"],root)
        assert movie, "Positive fixture failed layout"
        registry = renderer.registry
        from biology_expert.harness import archetypes

        base_registry = archetypes.ArchetypeRegistry

        class CandidateRegistry(base_registry):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                self.register(archetypes.ArchetypePlugin(
                    candidate.NAME,candidate.SUMMARY,candidate.PROMPT,candidate.validate,
                    candidate.compile_ir,candidate.audit))

        archetypes.ArchetypeRegistry = CandidateRegistry
        report = l0_check(movie,raw,scene["duration"],layout)
        assert report["passed"],report
        positive = report["metrics"]["registered_motion"]
        assert positive["passed"] is True and positive["events"], f"Positive measured fixture failed: {positive}"
        measurements = {"positive":positive}
        for name, vf in (("frozen","select=eq(n\\,0),loop=loop=59:size=1:start=0,setpts=N/(30*TB)"),
                         ("reversed","reverse")):
            damaged = root / (name + ".mp4")
            ffmpeg("-y","-i",movie,"-vf",vf,"-an","-threads",1,str(damaged))
            audit = candidate.audit(damaged,registry)
            assert audit["passed"] is False and audit["events"], f"Negative {name} fixture passed: {audit}"
            measurements[name] = audit
        import pytest

        os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
        code = pytest.main(["-q","-p","no:cacheprovider",str(root / "test_generated.py")])
        if code:
            raise SystemExit(code)
        value = {"passed":True,"trusted_controls":["positive","frozen","reversed"],
                 "measurements":measurements}
    else:
        raise ValueError("Unknown primitive operation")
    (root / "response.json").write_text(json.dumps(value,allow_nan=False),encoding="utf-8")


if __name__ == "__main__":
    main()
