import ast
import hashlib
import json
import sqlite3
from pathlib import Path
from types import SimpleNamespace

import pytest

from biology_expert.diagram_ir import plugin_presentation
from biology_expert.harness import archetypes, conformance, evolution, evolved_runtime
from biology_expert.harness.primitive_module import assemble_primitive_module, normalize_manifest, read_primitive_metadata
from biology_expert.harness.evolution_gate import ast_security_and_hygiene_gate

# Test-only moving geometry. Tracked plugin logic is authored by the evolution CLI.
NAME = "test_rect_motion"
MANIFEST = dict(name=NAME, summary="A colored rectangle translates.", prompt="Provide color and labels.",
                visual_conventions="One rectangle moving left to right.",
                example_spec={"color":"#FF8833","label_events":[{"target_id":"shape","text":"Moving shape","start_frac":0}]})
LOGIC = """
import math
import numpy as np
from biology_expert.parametric_scene import Samples, compile_scene, mask

def validate(ir, *, labels_required=False):
    if not isinstance(ir, dict) or set(ir) != set(ALLOWED_FIELDS):
        raise ValueError("Expected archetype, color and label events")
    if labels_required and not ir["label_events"]:
        raise ValueError("Missing label")
    return ir

def compile_ir(ir, scene, folder, ctx):
    objects = [{"id":"shape","role":"moving","slot":[220,470,520,530]}]
    return compile_scene(validate(ir),scene,folder,ctx,{"objects":objects,"ink":ir["color"]},draw_frame)

def draw_frame(draw, r, t):
    x = 300 + 500*t
    draw.rectangle((x,320,x+40,360), fill=r["ink"])

def audit(video, r):
    samples = Samples(video)
    try:
        a = np.where(mask(samples.frame(0),r["ink"]))[1]
        b = np.where(mask(samples.frame(1),r["ink"]))[1]
        passed = bool(a.size and b.size and np.mean(b)-np.mean(a)>400)
        return {"passed":passed,"events":[{"id":"displacement","passed":passed,
                                          "initial_pixels":int(a.size),"final_pixels":int(b.size)}]}
    finally:
        samples.cap.release()
"""
SOURCE = assemble_primitive_module(MANIFEST, LOGIC)
SHA = hashlib.sha256(SOURCE.encode()).hexdigest()


@pytest.mark.parametrize("bad",["import subprocess","from numpy import ctypeslib","def bad():\n    eval('1')",
                                "def bad():\n    getattr(1,'x')","def bad():\n    open('a')",
                                "def bad(x):\n    return x.__subclasses__()"])
def test_ast_rejects_unsafe_constructs(bad):
    with pytest.raises(ValueError):
        ast_security_and_hygiene_gate(LOGIC+"\n"+bad)


@pytest.mark.parametrize("changed",[
    LOGIC.replace('x = 300', 'dna_strand = 300'), LOGIC.replace('"color"','"dna_strand"'),
    LOGIC.replace('"passed":passed','"passed":True'),
    LOGIC.replace('samples = Samples(video)','samples = video'),
    LOGIC.replace('*, labels_required=False', 'labels_required=False'),
])
def test_ast_rejects_topic_bound_or_empty_audit(changed):
    with pytest.raises(ValueError):
        ast_security_and_hygiene_gate(changed,{"dna","replication"})


def successful_report():
    return {"passed":True,"checks":{name:{"passed":True} for name in conformance.CHECKS}}


def stage(directory, status="staging"):
    (directory/(NAME+".py")).write_text(SOURCE)
    (directory/"registry_manifest.json").write_text(json.dumps({"version":1,"max_core_plugins":8,
        "primitives":[dict(name=NAME,module_file=NAME+".py",sha256=SHA,status=status,
                          telemetry={"uses":0,"l1_pass_rate":None})]}))


def test_registry_integrity_and_visibility(tmp_path,caplog):
    stage(tmp_path)
    assert NAME not in archetypes.ArchetypeRegistry(primitive_dir=tmp_path).plugin_names()
    assert NAME in archetypes.ArchetypeRegistry(True,primitive_dir=tmp_path).compiled_plugins()
    with (tmp_path/(NAME+".py")).open("a") as f:
        f.write("\n")
    (tmp_path/"stray.py").write_text(SOURCE)
    assert NAME not in archetypes.ArchetypeRegistry(True,primitive_dir=tmp_path).compiled_plugins()
    assert "SHA-256 integrity mismatch" in caplog.text and "Unregistered primitive file" in caplog.text


def make_published(root, topic):
    root.mkdir()
    def write(name,value):
        (root/name).write_text(json.dumps(value))
    media = topic.encode()
    (root/"final_video.mp4").write_bytes(media)
    write("result.json",dict(release_approved=True,release_status="VIDEO_APPROVED",video_sha256=hashlib.sha256(media).hexdigest()))
    write("task.json",{"request":topic})
    write("evolved_primitive_binding.json",{NAME:SHA})
    with sqlite3.connect(root/"harness_state.sqlite") as db:
        db.executescript("""
        CREATE TABLE scenes(contract,status,approved_candidate_id);
        CREATE TABLE candidates(candidate_id,l0_passed,l1_verdict);
        INSERT INTO candidates VALUES ('1',1,'PASS');
        """)
        db.execute("INSERT INTO scenes VALUES (?,'APPROVED','1')",(json.dumps({"archetype":NAME}),))


def test_mocked_evolution_repair_and_promotion(tmp_path,monkeypatch):
    gap = tmp_path/"gap.json"
    gap.write_text(json.dumps({"tool_errors":["LAYOUT_CONFLICT"],"trigger_topic":"DNA replication",
                               "missing_topology":"Two aligned paths with changing links"}))
    steps = []
    calls = []
    def ask(purpose, prompt, context):
        if purpose == "primitive_match":
            return dict(decision="CREATE_NEW",closest="flow_chain",reason="Requires paired paths")
        calls.append(context)
        return dict(manifest=MANIFEST,logic_code=LOGIC)

    attempts = []
    def sandbox(source, op, **kwargs):
        assert source == SOURCE.encode() and op == "verify" and kwargs["primitive_name"] == NAME
        attempts.append(op)
        report = successful_report()
        if len(attempts) == 1:
            report["passed"] = False
            report["checks"]["reversed"] = {"passed":False,"check":4,"error":"accepted reverse",
                                            "audit_events":[{"id":"direction","passed":True}]}
        return report
    monkeypatch.setattr(evolution,"sandbox_call",sandbox)
    directory=tmp_path/"registry"
    result=evolution.evolve_primitive(gap,evolution.PrimitiveArchitect(ask),directory=directory,
                                      log=lambda event,payload:steps.append(event))
    assert result["status"]=="staging" and result["repair_rounds"]==1 and result["sha256"]==SHA
    assert calls[1]["feedback"]["report"]["checks"]["reversed"]["error"] == "accepted reverse"
    assert steps==["match","ast_pass","conformance","rejected","ast_pass","conformance","staged"]
    assert archetypes.ArchetypeRegistry(True,primitive_dir=directory).plugins[NAME].source_sha256 == SHA
    make_published(tmp_path/"one","Topic A")
    make_published(tmp_path/"two","Topic B")
    with pytest.raises(ValueError, match="two distinct"):
        evolution.promote_primitive(NAME,[tmp_path/"one",tmp_path/"one"],directory=directory)
    assert evolution.promote_primitive(NAME,[tmp_path/"one",tmp_path/"two"],directory=directory)["status"]=="core"
    assert NAME in archetypes.ArchetypeRegistry(primitive_dir=directory).compiled_plugins()


def test_dynamic_plugin_uses_standard_scene_and_tool_routes(tmp_path,monkeypatch):
    from biology_expert.harness import production
    from biology_expert.scene_critic import FIXED_LAYOUT_SCOPE
    from biology_expert import scene_plan
    from test_harness_loop import Fixture
    from test_scope_calibration import FACTS, TASK, proposal

    directory=tmp_path/"registry"
    directory.mkdir()
    stage(directory,"core")
    monkeypatch.setattr(archetypes,"DEFAULT_PRIMITIVES",directory)
    plugin=archetypes.ArchetypeRegistry().plugins[NAME]
    assert plugin_presentation({"archetype":NAME})["renderer"]=="compiled"
    board=proposal()
    for shot in board["scenes"]:
        shot["archetype"]=NAME
        shot.pop("unsupported_reason")
    def ask(purpose, prompt, context):
        if purpose=="lesson_archetype":
            assert NAME in context["capabilities"]
            return {"archetype":NAME}
        if purpose=="scene_plan":
            return board
        assert purpose=="scene_plan_review"
        return {"decision":"PASS","blocker_issues":[]}
    assert scene_plan.plan(TASK | {"engine":"v6"},FACTS,ask)["scenes"][0]["archetype"]==NAME

    fxroot=tmp_path/"fixture"
    fxroot.mkdir()
    fx=Fixture(fxroot)
    fx.registry.plugins[NAME]=plugin
    monkeypatch.setattr(evolved_runtime,"sandbox_call",lambda source,op,payload:payload["ir"])
    out=fx.tool("a","update_scene_spec",archetype=NAME,spec=plugin.example_specs["default"] | {"states":[]})
    assert out["ok"] and out["stripped_envelope_keys"]==["states"]
    (fxroot/"object_registry.json").write_text(json.dumps({"objects":[{"id":"test_leader","role":"leader"}]}))
    def critic(*args,supplement,**kwargs):
        assert supplement["compiler_layout"]["target_ids"]==["test_leader"]
        return {"verdict":"REVISE","defect_category":"LAYOUT","morphology_pass":True,"mechanism_pass":True,
                "findings":[{"blocking":True,"target_ids":["test_leader"],"layout_scope":FIXED_LAYOUT_SCOPE}]}
    monkeypatch.setattr(production,"sample_sheet",lambda *_:None)
    monkeypatch.setattr(production,"scoped_references",lambda *_:[])
    monkeypatch.setattr(production,"critic",critic)
    service=production.LessonServices(SimpleNamespace(root=fxroot,models=None,morphology_report={}),{})
    result=service.review({"contract":{"archetype":NAME}},{"video_path":str(fxroot/"test.mp4"),
        "l0_report_json":json.dumps(dict(passed=True,overlap_count=0,out_of_bounds_count=0,metrics={}))})
    assert result["verdict"]=="PASS" and not result["findings"][0]["blocking"]


def test_governance_and_merge_regression(tmp_path,monkeypatch):
    from dataclasses import replace
    stage(tmp_path,"core")
    path = tmp_path/"registry_manifest.json"
    data=json.loads(path.read_text())
    data["max_core_plugins"]=4
    path.write_text(json.dumps(data))
    registry=archetypes.ArchetypeRegistry(primitive_dir=tmp_path)
    registry.register(replace(registry.plugins[NAME],name="test_rect_other"))
    bench=tmp_path/"summary.json"
    bench.write_text(json.dumps({"topics":{"test":{"route":[{"plugin":NAME,"l0_passed":True,"l1_passed":False}],
                                                   "total_tokens":20}}}))
    audit=evolution.audit_registry_governance(registry,[bench],directory=tmp_path)
    assert audit["telemetry"][NAME]["average_topic_tokens"]==20
    assert [x["action"] for x in audit["suggestions"]].count("MERGE_CANDIDATE")>=2
    assert "ARCHIVE_CANDIDATE" in [x["action"] for x in audit["suggestions"]]
    suite=tmp_path/"legacy_fixture.json"
    suite.write_text(json.dumps(MANIFEST["example_spec"]))
    monkeypatch.setattr(evolution,"sandbox_call",lambda *_ ,**__ :{"passed":False})
    with pytest.raises(evolution.SandboxError,match="Merge regression failed"):
        evolution.validate_merge_regression(tmp_path/(NAME+".py"),[suite])
    monkeypatch.setattr(evolution,"sandbox_call",lambda *_ ,**__ :successful_report())
    assert evolution.validate_merge_regression(tmp_path/(NAME+".py"),[suite])


@pytest.mark.skipif(not Path("/root/autodl-tmp/code2biovideo/env").is_dir(),reason="Requires renderer sandbox host")
@pytest.mark.parametrize("weak",[False,True])
def test_real_sandbox_verifies_encoded_positive_and_negative_fixtures(tmp_path,weak):
    logic = LOGIC.replace('np.mean(b)-np.mean(a)>400','a.size > 100') if weak else LOGIC
    source = assemble_primitive_module(MANIFEST,logic)
    artifacts = tmp_path/"verification"
    report=evolved_runtime.sandbox_call(source.encode(),"verify",destination=artifacts,primitive_name=NAME)
    checks = report["checks"]
    assert set(checks) == set(conformance.CHECKS)
    assert checks["contract"]["passed"] and checks["positive"]["passed"], json.dumps(report, indent=2)
    assert checks["positive"]["l0"]["passed"] and checks["positive"]["audit_passed"] is True
    for name in ("positive","frozen","reversed","blank"):
        assert (artifacts/(name+".mp4")).stat().st_size > 0
    if weak:
        assert not conformance.conformance_passed(report)
        assert checks["frozen"]["audit_passed"] is True and not checks["frozen"]["passed"]
        assert checks["reversed"]["check"] == 4 and checks["reversed"]["audit_passed"] is True
    else:
        assert conformance.conformance_passed(report), report
        assert all(checks[name]["audit_passed"] is False for name in ("frozen","reversed","blank"))


@pytest.mark.parametrize("conventions", [{"timing":"  left to right ","look":"Orange rectangle"},
                                          ["  Orange rectangle ", " left to right "]])
def test_typed_manifest_flattens_and_assembles_deterministically(conventions):
    raw = MANIFEST | {"visual_conventions":conventions}
    normalized = normalize_manifest(raw)
    assert normalized.example_spec["archetype"] == NAME
    assert "archetype" not in raw["example_spec"]
    assert "Orange rectangle" in normalized.visual_conventions
    source = assemble_primitive_module(normalized,LOGIC)
    assert source == assemble_primitive_module(dict(reversed(list(raw.items()))),LOGIC)
    assert source.count("import numpy as np") == 1
    assert sum(isinstance(node,ast.Import) for node in ast.parse(source).body) == 2
    assert read_primitive_metadata(source)["VISUAL_CONVENTIONS"] == normalized.visual_conventions


def test_manifest_checks_name_and_preserves_nonmechanical_errors():
    with pytest.raises(ValueError,match="Topic-specific"):
        normalize_manifest(MANIFEST | {"name":"dna_tracks"},{"dna"})
    with pytest.raises(ValueError,match="registered"):
        normalize_manifest(MANIFEST,registered_names={NAME})
    with pytest.raises(ValueError,match="nonempty text"):
        normalize_manifest(MANIFEST | {"visual_conventions":{"look":["  "]}})
    with pytest.raises(ValueError,match="nonempty JSON object"):
        normalize_manifest(MANIFEST | {"example_spec":{}})
    assert normalize_manifest(MANIFEST | {"example_spec":{"archetype":"older_name"}}).example_spec["archetype"] == NAME
