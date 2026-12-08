import json
from types import SimpleNamespace

import pytest
from PIL import ImageColor
from biology_expert import spatial_gradient
from biology_expert.harness.production import LessonServices
from biology_expert.overlay_composer import OverlayComposer
from biology_expert.v6_models import PhaseModels
from test_phase2b_plugins import compile_case, field
from test_harness_loop import Fixture


def test_format_retry(tmp_path, monkeypatch):
    for key in ("DASHSCOPE_API_KEY", "QWEN_BASE_URL", "QWEN_MODEL"):
        monkeypatch.setenv(key, "offline")
    model = PhaseModels(tmp_path, 10)
    attempts = []
    valid = dict(verdict="PASS", morphology_pass=True, mechanism_pass=True,
                 visual_clarity_pass=True, findings=[], actionable_fix="")
    def call(provider, purpose, scene, metadata, send):
        attempts.append(metadata["format_retry"])
        return json.dumps(valid) if len(attempts)==2 else "invalid"
    monkeypatch.setattr(model.ledger, "call", call)
    image = tmp_path/"image.png"
    image.write_bytes(b"mock")
    assert model.vision("l1_review","visual_clarity_pass",image,"scene")==valid
    assert attempts==[False,True]


def test_sprite_alias_and_first_regeneration(tmp_path, monkeypatch):
    fx = Fixture(tmp_path)
    nodes = [dict(id="node_a",entity_name="Subject")]
    fx.tool("a","update_scene_spec",archetype="mock_aperture",spec={"nodes":nodes})
    for name in (" Subject ", " NODE_A "):
        result = fx.runner.invoke("a","manage_sprite",dict(entity_id=name,mode="fetch"))
        assert result["ok"]
    bad = fx.runner.invoke("a","manage_sprite",dict(entity_id="missing",mode="fetch"))
    assert "node_a" in bad["error"]
    state=fx.runner.inspect("a")
    assert list(state["sprites"])==["node_a"]
    state["sprites"]={}
    requested=[]
    def generate(*args,replace_sha):
        requested.append(replace_sha)
        return tmp_path/"sprite"
    monkeypatch.setattr("biology_expert.harness.production.fetch_or_generate_sprite",generate)
    services=LessonServices(SimpleNamespace(root=tmp_path),{})
    services.sprite(state,"node_a","regenerate_t2i","")
    assert requested==["unapproved"]


def test_no_membrane_gradient(tmp_path):
    ir = field("selective_membrane")
    ir["barrier"]["style"]="none"
    ir["species"]=ir["species"][:1]
    ir["phases"][0]["process"]="diffuse"
    scene=dict(scene_id="free", duration=2,title="Observation",captions=[])
    code=spatial_gradient.compile_ir(ir,scene,tmp_path,SimpleNamespace(relative=str))
    services=LessonServices(SimpleNamespace(root=tmp_path,overlay=OverlayComposer()),{})
    movie,report=services.render(code,{"contract":scene},tmp_path,None)
    assert movie.is_file() and report["passed"],report
    ir["species"][0]["permeant"]=False
    with pytest.raises(ValueError,match="permeant"):
        spatial_gradient.validate(ir)


def test_open_cover_anchor(tmp_path):
    _,_,code=compile_case("curtain_cover",tmp_path)
    r=code.registry
    moving=r["ir"]["moving_structure"]
    obj=next(o for o in r["objects"] if o["id"]==moving["id"])
    assert code.image(0).getpixel(tuple(obj["leader"][-2:]))==ImageColor.getrgb(moving["color"])
