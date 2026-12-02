from copy import deepcopy

import pytest

from biology_expert import scene_plan as planning
from biology_expert.textbook_figures import rank_figures, terms


FACTS = {"claims": [{"id": "C1"}]}


def proposal():
    def shot(title, route, action, **extra):
        return dict(title=title, modality_route=route, duration=5, design=f"Show {action} in a stable view.",
                    observable_contract={"claim_ids": ["C1"], "initial_state": title,
                                         "visible_action": action, "end_state": "Docked outline",
                                         "forbidden_errors": ["Invisible contact"]},
                    states=[{"state_id": "pose", "start": 0, "end": 5, "condition_label": "Docking",
                             "visual_state": title}], captions=[{"text": "A contact develops."}], **extra)
    def micro(title, action, **extra):
        return shot(title, planning.GENERATIVE, action, visual_scale=planning.MICRO, **extra)
    return {
        "entity_style_guide": [
            {"entity": "synaptic_vesicle", "geometry": "Rounded shell", "color": "#D4A862"},
            {"entity": "presynaptic_membrane", "geometry": "Continuous inner rim", "color": "#5DBCE5"},
        ],
        "scenes": [
            shot("Signal gradients", planning.DIAGRAM, "Directional arrows change"),
            micro("Synaptic vesicles approach", "Synaptic vesicles reach the presynaptic membrane"),
            micro("Membrane contact", "The membrane bends at the site", continuity_from_scene_id="scene_02"),
            micro("Presynaptic-membrane outline", "The membrane outline settles", continuity_from_scene_id="scene_03"),
        ],
    }


def test_plan_review_receives_exact_generative_quota_and_guides_merge_when_full():
    initial = proposal()
    revised = deepcopy(initial)
    revised["scenes"][1]["observable_contract"]["visible_action"] = (
        "Synaptic vesicles reach the membrane, which bends in the same continuous action")
    task = {"request": "Explain synaptic vesicle docking in 20 seconds.", "duration": 20, "backend": "auto"}
    n = {"reviews": 0}
    events = []
    def ask(stage, prompt, context):
        if stage == "scene_plan":
            assert "same-subject, same-phase" in prompt
            if not n["reviews"]:
                return initial
            feedback = context["feedback"]
            assert feedback["remaining_generative_slots"] == 0
            assert "FULL (3/3)" in feedback["instruction"] and "MUST merge" in feedback["instruction"]
            assert "max_generative_scenes" in feedback["instruction"]
            return revised
        assert stage == "scene_plan_review"
        assert tuple(context[field] for field in ("current_generative_scenes", "max_generative_scenes",
                                                    "remaining_generative_slots")) == (3, 3, 0)
        assert "do not block an abstract diagram merely to" in prompt
        n["reviews"] += 1
        if n["reviews"] == 1:
            return {"decision": "REVISE", "blocker_issues": ["Promote the microscopic portion of scene_01."],
                    "minor_notes": []}
        return {"decision": "PASS", "blocker_issues": [], "minor_notes": []}
    board = planning.plan(task, FACTS, ask, lambda *row: events.append(row))
    assert sum(s["modality_route"] == planning.GENERATIVE for s in board["scenes"]) == 3
    assert [row[2]["remaining_generative_slots"] for row in events if row[0] == "scene_plan_review"] == [0, 0]


def test_continuity_from_scene_id_matches_underscored_entities_and_blocks_cross_scale():
    authored = proposal()
    authored["scenes"][3]["visual_scale"] = "Micro-Cellular"
    plan = planning.validate_plan(authored, FACTS, 20)
    assert [item["continuity_from_scene_id"] for item in plan["scenes"]] == [None, None, "scene_02", "scene_03"]
    assert "presynaptic_membrane" in [item["entity"] for item in plan["scenes"][2]["shared_appearance_lock"]]
    # An unrelated structural failure should not manufacture continuity defects.
    invalid = deepcopy(authored)
    invalid["scenes"].append(deepcopy(authored["scenes"][3]) | {"continuity_from_scene_id": "scene_04"})
    with pytest.raises(planning.PlanStructureError) as failure:
        planning.validate_plan(invalid, FACTS, 25)
    assert {err["field"] for err in failure.value.errors} == {"max_generative_scenes"}

    for scene in ({"visual_scale": planning.MACRO}, {"continuity_from_scene_id": "scene_01"},
                  {"continuity_from_scene_id": "scene_03"}, {"continuity_from_scene_id": "scene_04"}):
        invalid = deepcopy(authored)
        invalid["scenes"][2].update(scene)
        with pytest.raises(planning.PlanStructureError, match="scene_03.continuity_from_scene_id"):
            planning.validate_plan(invalid, FACTS, 20)


def test_dark_bg_luminance_preserves_midtone_colors_and_lifts_near_black_without_hue_flip():
    colors = ["#8B5A2B", "#9C27B0", "#000000", "#250032"]
    guide = [{"entity": name, "geometry": "Distinct contour", "color": color} for name, color in
             zip(("Motor stalk", "Binding cap", "Filament rim", "Terminal lobe"), colors)]
    fixed, log = planning._normalize_palette(guide, [{"title": "Motor stalk, binding cap, filament rim and terminal lobe"}])
    assert [entry["color"] for entry in fixed[:2]] == colors[:2]
    assert len(log) == 2 and all(record["reason"] == "dark_background_luminance" for record in log)
    bright_black = fixed[2]["color"]
    y, h, s = planning._color_metrics(fixed[3]["color"])
    assert planning._color_metrics(bright_black)[0] >= .12 and len(set(planning._hex_rgb(bright_black))) == 1
    assert y >= .12 and s > .2 and abs(h - planning._color_metrics(colors[3])[1]) < .015
    neighboring = [
        {"entity": "Terminal lobe", "geometry": "Enclosing contour", "color": "#8B5A2B", "layer_order": 1},
        {"entity": "Motor stalk", "geometry": "Inner strip", "color": "#925E30", "layer_order": 2},
    ]
    layered, changes = planning._normalize_palette(neighboring, [{"title": "Terminal lobe surrounds motor stalk"}])
    assert changes[0]["reason"] == "adjacent_layer_contrast"
    assert planning._layer_contrast(*(row["color"] for row in layered))
    for new, old in zip(layered, neighboring):
        assert abs(planning._color_metrics(new["color"])[1] - planning._color_metrics(old["color"])[1]) < .015


def test_textbook_figure_filter_drops_short_stopwords_like_it():
    filler = "It is its own diagram and are by us to be of the region"
    assert not terms(filler).intersection({"it", "its", "is", "are", "be", "to", "of", "by", "and", "the"})
    figures = [{"figure_id": "unseen", "caption": "Enzyme in a scaffold by its crystals with inhibitors",
                "alt_text": "It is a catalytic enzyme and its scaffold"}]
    facts = {"claims": [{"statement": "Catalytic enzyme binds an active substrate."}],
             "forbidden_outcomes": ["It is an inhibitor in a scaffold by its crystals."]}
    filtered = []
    assert rank_figures(figures, "Explain the catalytic enzyme and its substrate", facts, filtered=filtered) == []
    assert filtered[0]["core_hits"] == ["catalytic", "enzyme"]
    assert filtered[0]["background_hits"] == ["crystal", "inhibitor", "scaffold"]
