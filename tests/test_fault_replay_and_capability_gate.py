import hashlib
import json
import os
from pathlib import Path
import sqlite3

import cv2
import numpy as np
import pytest

from biology_expert.harness.archetypes import ArchetypeRegistry
from biology_expert.harness.conformance import (
    PROBE_NAMES, TIMES, build_stage_roi_mask, counterfactual_control, midstate_hold,
    multi_frame_disjoint_groups, read_probe, substate_absence,
)
from biology_expert.harness.evolved_runtime import DEFAULT_PRIMITIVES, sandbox_call
from biology_expert.harness.primitive_module import read_primitive_metadata
from biology_expert.scene_plan import CapabilityGap, plan

FROZEN = "semiconservative_strand_separation"
FROZEN_SHA = "687eea3857850215b7476f6a7b6c8550380bf8d0a943aafbc8eee78ca3831527"


@pytest.fixture(scope="module")
def frozen_videos(tmp_path_factory):
    folder = Path(os.environ.get("BIOVIDEO_FROZEN_REPLAY", "/nonexistent"))
    if folder.is_dir():
        with sqlite3.connect((folder/"harness_state.sqlite").as_uri()+"?mode=ro", uri=True) as db:
            rows = db.execute("SELECT scene_id, video_path, video_sha256 FROM candidates WHERE l0_passed=1 ORDER BY scene_id").fetchall()
        assert [sid for sid, *_ in rows] == ["scene_01", "scene_02", "scene_03"]
        result = []
        for _, path, sha in rows:
            video = folder/Path(path)
            assert hashlib.sha256(video.read_bytes()).hexdigest() == sha
            result.append((video, json.loads((video.parent/"object_registry.json").read_text())))
        return result
    if not Path("/root/autodl-tmp/code2biovideo/env").is_dir():
        pytest.skip("The frozen source replay requires the renderer sandbox")
    source = (DEFAULT_PRIMITIVES/(FROZEN+".py")).read_bytes()
    assert hashlib.sha256(source).hexdigest() == FROZEN_SHA
    spec = read_primitive_metadata(source.decode())["EXAMPLE_SPEC"]
    target = tmp_path_factory.mktemp("frozen-video")
    registry = sandbox_call(source, "render", {"ir": spec, "scene": {
        "scene_id":"scene_01", "archetype":FROZEN, "duration":5,
        "diagram_labels":[e["text"] for e in spec["label_events"]],
    }}, destination=target, primitive_name=FROZEN)
    return [(target/"diagram_raw.mp4", registry)]*3


def test_fafb359_fault_replay(frozen_videos):
    colors = ("#0000FF", "#808080", "#A0A0A0")
    first, middle, final = [read_probe(*probe, colors) for probe in frozen_videos]
    absence = substate_absence(first, colors[:1], colors[1:])
    assert all(r["passed"] for r in absence[:2]), absence
    assert any(not r["passed"] and r["absent"][colors[0]] > 15 for r in absence[2:]), absence
    disjoint = multi_frame_disjoint_groups(middle, {colors[0]:2}, times=TIMES[2:])
    assert any(r["error"] in {"DISJOINT_GROUP_COLLISION", "EXTRA_COMPONENT_LEAKAGE"} for r in disjoint), disjoint
    hold = midstate_hold(final, {colors[0]:2})
    assert any(not r["passed"] and r.get("t", .05) >= .50 for r in hold), hold
    output = os.environ.get("BIOVIDEO_REPLAY_REPORT")
    if output:
        Path(output).write_text(json.dumps(dict(absence=absence, disjoint=disjoint, hold=hold),indent=2))


def _scene(channels):
    image = np.zeros((720,1280,3), np.uint8)
    for y in (260, 450):
        image[y:y+5, 360:780] = (145,145,145)
    for y in (260, 450)[:channels]:
        image[y+5:y+10, 360:780] = (35,130,245)
    return image


def test_paired_contact_is_legal_in_all_four_checks(tmp_path):
    product, reference = "#2382F5", "#919191"
    frames = {}
    for name, channels in zip(PROBE_NAMES, (0,1,2,2)):
        video = tmp_path/(name+".mp4")
        writer = cv2.VideoWriter(str(video),cv2.VideoWriter_fourcc(*"mp4v"),10,(1280,720))
        for _ in range(8):
            writer.write(cv2.cvtColor(_scene(channels), cv2.COLOR_RGB2BGR))
        writer.release()
        frames[name] = read_probe(video, {}, (product,reference))
    assert all(row["passed"] for row in substate_absence(frames[PROBE_NAMES[0]],(product,),(reference,)))
    assert all(row["passed"] for row in counterfactual_control(frames,product,(reference,)))
    counts = {product:2,reference:2}
    assert all(row["passed"] for row in multi_frame_disjoint_groups(frames[PROBE_NAMES[2]],counts))
    assert all(row["passed"] for row in midstate_hold(frames[PROBE_NAMES[3]],counts))


def test_roi_masks_label_legend_leader_and_caption():
    registry = {"objects":[{"id":"dots","role":"species"},{"id":"edge","role":"leader","endpoints":[300,180,500,200]}],
                "events":[{"kind":"label","target":"dots","box":[500,255,620,280]}]}
    roi = build_stage_roi_mask((720,1280,3), registry)
    assert roi[300,700] and roi[260,470]
    assert not any((roi[10,500],roi[694,500],roi[190,400],roi[260,476],roi[280,624]))


class PlanReached(Exception):
    pass


TASK = dict(engine="v6", duration=15, backend="auto", render_strategy="auto")


@pytest.mark.parametrize("name,plugin,required,external",[
    ("food-chain","flow_chain",["directed_relation"],False),
    ("alveolar-co2","spatial_gradient",["particle_redistribution"],False),
    ("dialysis-membrane","spatial_gradient",["selective_transport"],False),
    ("pupil-response","hinge_valve_aperture",["aperture_change"],False),
    ("osmosis-wilt","observation_then_mechanism",["selective_transport"],True),
])
def test_supported_capabilities_reach_storyboard_planning(name,plugin,required,external):
    def ask(purpose, instruction, context):
        if purpose=="lesson_archetype":
            return dict(archetype=plugin,required_capabilities=required, explicit_external_macro_observation=external)
        assert purpose=="scene_plan"
        assert context["required_capabilities"] == required
        raise PlanReached()
    with pytest.raises(PlanReached):
        plan(TASK | {"request":name}, {}, ask)


@pytest.mark.parametrize("required",[["continuous_track","local_opening","template_guided_growth"],["contact_transfer"]])
def test_missing_capability_stops_before_storyboard(required):
    def ask(purpose, instruction, context):
        assert purpose=="lesson_archetype"
        return dict(archetype="flow_chain",required_capabilities=required)
    with pytest.raises(CapabilityGap) as error:
        plan(TASK | {"request":"Explain the mechanism with a diagram"}, {}, ask)
    assert error.value.details["required_capabilities"] == sorted(required)
    assert error.value.details["recommended_interface"]["capabilities"] == sorted(required)


def test_capabilities_cannot_be_matched_across_incompatible_plugins():
    registry = ArchetypeRegistry(False)
    assert registry.compatible_plugins({"particle_redistribution","selective_transport"}) == {"spatial_gradient"}
    assert not registry.compatible_plugins({"particle_redistribution","aperture_change"})


def test_detects_same_role_collision_in_middle_of_animation():
    product = "#2382F5"
    frames = {}
    for t in TIMES:
        image = _scene(2)
        if t == .50:
            image[268:457, 360:365] = (35,130,245)
        roi = build_stage_roi_mask(image.shape, {})
        product_mask = np.all(image == (35,130,245), axis=2) & roi
        frames[t] = image, roi, {product:product_mask}
    result = multi_frame_disjoint_groups(frames, {product:2})
    assert [(row["t"], row["error"]) for row in result if not row["passed"]] == [
        (.50, "DISJOINT_GROUP_COLLISION")
    ]


def test_lesson_returns_structured_gap_before_dispatch(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from biology_expert import product_v6

    monkeypatch.setattr(product_v6, "freeze_facts", lambda *args: {})
    monkeypatch.setattr(product_v6, "build_morphology_reference",
                        lambda *args: {"visual_morphology_reference": []})
    monkeypatch.setattr(product_v6, "verified_events", lambda *args: [])
    lesson = product_v6.LessonRun(tmp_path, TASK | {"request":"Show a contact transfer", "budget":3},
                                 models=SimpleNamespace(ledger=SimpleNamespace(summary=lambda: {})))

    def ask(purpose, instruction, context):
        assert purpose == "lesson_archetype"
        return {"archetype":"flow_chain", "required_capabilities":["contact_transfer"]}

    monkeypatch.setattr(lesson, "ask", ask)
    result = lesson.run()
    assert result["release_status"] == "CAPABILITY_GAP"
    assert result["failure"]["stage"] == "planning"
    assert result["failure"]["required_capabilities"] == ["contact_transfer"]
    assert not (tmp_path/"storyboard.json").exists()
    assert not (tmp_path/"harness_state.sqlite").exists()
