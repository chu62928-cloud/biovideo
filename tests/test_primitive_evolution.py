import hashlib
import json
import sqlite3
from pathlib import Path
from types import SimpleNamespace

import pytest

from biology_expert.diagram_ir import plugin_presentation
from biology_expert.harness import archetypes, evolution, evolved_runtime
from biology_expert.harness.evolution_gate import ast_security_and_hygiene_gate

# Test-only geometry fixture. The authoring CLI is the only producer of tracked primitives.
SOURCE = '''
import numpy as np
from biology_expert.parametric_scene import Samples, compile_scene, mask

NAME = "test_rect_motion"
SUMMARY = "A colored rectangle translates."
PROMPT = "Provide archetype and color."
VISUAL_CONVENTIONS = "One rectangle moving left to right."
EXAMPLE_SPEC = {"archetype":"test_rect_motion","color":"#FF8833"}
ALLOWED_FIELDS = ("archetype","color")

def validate(ir, *, labels_required=False):
    if set(ir) != set(ALLOWED_FIELDS):
        raise ValueError("Expected archetype and color")
    return ir

def compile_ir(ir, scene, folder, ctx):
    return compile_scene(validate(ir),scene,folder,ctx,{"objects":[],"ink":ir["color"]},draw_frame)

def draw_frame(draw, r, t):
    x = 300 + 500*t
    draw.rectangle((x,320,x+40,360), fill=r["ink"])

def audit(video, r):
    samples = Samples(video)
    try:
        a = np.where(mask(samples.frame(0),r["ink"]))[1]
        b = np.where(mask(samples.frame(1),r["ink"]))[1]
        passed = bool(a.size and b.size and np.mean(b)-np.mean(a)>400)
        return {"passed":passed,"events":[{"id":"displacement","passed":passed}]}
    finally:
        samples.cap.release()
'''

TESTS = '''
from types import SimpleNamespace
from biology_expert.evolved_primitives import candidate
from biology_expert.overlay_composer import OverlayComposer
from biology_expert.scene_critic import l0_check

def render(tmp_path, transform):
    scene = dict(scene_id="test",title="Translation",duration=2,captions=[])
    renderer = candidate.compile_ir(candidate.EXAMPLE_SPEC,scene,tmp_path,SimpleNamespace(relative=str))
    draw = renderer.frame
    renderer.frame = lambda pen,r,t: draw(pen,r,transform(t))
    raw = renderer.render(tmp_path)
    video, layout = OverlayComposer().compose(scene | {"measured_diagram":True,"flow_layout":True},raw,2,tmp_path)
    return renderer.registry, video, raw, layout

def test_positive(tmp_path):
    registry,video,raw,layout = render(tmp_path, lambda t:t)
    assert l0_check(video,raw,2,layout)["passed"]

def test_frozen(tmp_path):
    registry,video,raw,layout = render(tmp_path, lambda t:0)
    assert not candidate.audit(video,registry)["passed"]

def test_reversed(tmp_path):
    registry,video,raw,layout = render(tmp_path, lambda t:1-t)
    assert not candidate.audit(video,registry)["passed"]
'''
NAME = "test_rect_motion"
SHA = hashlib.sha256(SOURCE.encode()).hexdigest()


@pytest.mark.parametrize("bad",["import subprocess","from numpy import ctypeslib","def bad():\n    eval('1')",
                                "def bad():\n    open('a')","def bad(x):\n    return x.__dict__"])
def test_ast_rejects_unsafe_constructs(bad):
    with pytest.raises(ValueError):
        ast_security_and_hygiene_gate(SOURCE+"\n"+bad)


@pytest.mark.parametrize("changed",[
    SOURCE.replace(NAME,"dna_replication"),SOURCE.replace('"color"','"dna_strand"'),
    SOURCE.replace('"passed":passed','"passed":True'),
    SOURCE.replace('samples = Samples(video)','samples = video'),
])
def test_ast_rejects_topic_bound_or_empty_audit(changed):
    with pytest.raises(ValueError):
        ast_security_and_hygiene_gate(changed,{"dna","replication"})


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
        return dict(plugin_code=SOURCE if len(calls)==2 else SOURCE+"\nimport subprocess",test_code=TESTS)

    def sandbox(source, op, **kwargs):
        assert source == SOURCE.encode() and op=="verify" and kwargs["tests"]==TESTS
        return {"passed":True}
    monkeypatch.setattr(evolution,"sandbox_call",sandbox)
    directory=tmp_path/"registry"
    result=evolution.evolve_primitive(gap,evolution.PrimitiveArchitect(ask),directory=directory,
                                      log=lambda event,payload:steps.append(event))
    assert result["status"]=="staging" and result["repair_rounds"]==1 and result["sha256"]==SHA
    assert "Import denied" in calls[1]["feedback"]
    assert steps==["match","rejected","ast_pass","sandbox_pass","verified_tests","staged"]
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
    suite=tmp_path/"test_legacy.py"
    suite.write_text(TESTS)
    monkeypatch.setattr(evolution,"sandbox_call",lambda *_ ,**__:{"passed":False})
    with pytest.raises(evolution.SandboxError,match="Merge regression failed"):
        evolution.validate_merge_regression(tmp_path/(NAME+".py"),[suite])
    monkeypatch.setattr(evolution,"sandbox_call",lambda *_ ,**__:{"passed":True})
    assert evolution.validate_merge_regression(tmp_path/(NAME+".py"),[suite])


@pytest.mark.skipif(not Path("/root/autodl-tmp/code2biovideo/env").is_dir(),reason="Requires renderer sandbox host")
def test_real_sandbox_verifies_encoded_positive_and_negative_fixtures():
    ast_security_and_hygiene_gate(TESTS,tests=True)
    report=evolved_runtime.sandbox_call(SOURCE.encode(),"verify",tests=TESTS)
    assert report["passed"] and report["trusted_controls"]==["positive","frozen","reversed"]
    assert "3 passed" in report["test_log"]


def test_mismatched_example_name_identifies_actual_and_expected_value():
    wrong = SOURCE.replace('{"archetype":"test_rect_motion"', '{"archetype":"other_shape"')
    with pytest.raises(ValueError,match="other_shape.*test_rect_motion"):
        ast_security_and_hygiene_gate(wrong)


def test_alignment_repairs_only_self_reference_before_gate():
    for draft in (SOURCE.replace('"archetype":"test_rect_motion",',''),
                  SOURCE.replace('"archetype":"test_rect_motion"', '"archetype":"previous_shape"')):
        aligned = evolution.align_example_archetype(draft,{"dna"})
        metadata = ast_security_and_hygiene_gate(aligned,{"dna"})
        assert metadata["EXAMPLE_SPEC"] == {"archetype":NAME,"color":"#FF8833"}
        assert aligned.split("def validate",1)[1] == draft.split("def validate",1)[1]
    with pytest.raises(ValueError,match="Topic-specific"):
        evolution.align_example_archetype(SOURCE.replace(NAME,"dna_motion"),{"dna"})
    with pytest.raises(ValueError,match="literal dictionary"):
        evolution.align_example_archetype(SOURCE.replace('{"archetype":"test_rect_motion","color":"#FF8833"}','[]'))
    with pytest.raises(ValueError,match="Import denied"):
        unsafe = evolution.align_example_archetype(SOURCE.replace('"archetype":"test_rect_motion",','')+"\nimport subprocess")
        ast_security_and_hygiene_gate(unsafe)
