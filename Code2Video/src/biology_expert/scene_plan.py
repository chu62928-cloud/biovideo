"""Validated, claim-bound plans for independently rendered short scenes."""
import re

from .state import digest

GENERATIVE = "GENERATIVE_VISUAL"
DIAGRAM = "PROGRAMMATIC_DIAGRAM"
ROUTES = {GENERATIVE, DIAGRAM}

DIAGRAM_CLARITY = """Causal bridge: visibly distinguish the relevant cause or condition
before the functional flow and state response; use continuous, directional evidence for
the flow. Use one exact color for each entity class across conditions. Avoid ambiguous
anatomy by matching structures and boundaries to the approved facts and style guide.
Use clear, simple non-overlapping vector entity labels or a legend, with no invented
values, ratios, rates or ticks. Make the main entities visible at frame zero (at most
0.15 s for a transition). Synchronize conditions, stage changes and captions. When an
old state ends its condition label must be removed/replaced at the same boundary;
never show stale state labels. The system can draw declared condition labels from
states on the timeline. Use in-diagram Text for stable entity labels/legends only."""


ROUTING_TAXONOMY = """Route by what the viewer must actually see. GENERATIVE_VISUAL
is for natural macro organism, organ or tissue posture and for true 3D organic
deformation or physical passage of biological structures. Never replace a realistic
organism with stick figures or simple line segments. PROGRAMMATIC_DIAGRAM is for
abstract micro mechanisms, gradients, directional particle flow, force vectors and
controlled comparisons. A short generated shot should show one dominant movement.
If the teaching request includes opposed macro changes, use separate adjacent
shots if the schedule permits, or visually show one dominant change and leave a
secondary condition to a clearly scoped caption. Do not require both directions in
one five or six second physical shot. Choose routes from the task, not from keywords."""

PLAN_AUDIT = """Return JSON {decision:PASS|REVISE, issues:[string]}. Independently
verify the scene contracts before generation. Check that each opening state contains
only features already present before the described action, and that transitions end
in the right visual state, with no premature result or contradictory condition text.
Review route choices using the provided taxonomy and shared entity style. Catch
mistimed captions and opposed physical actions in one short generated scene. Do not
demand new mechanisms beyond the requested task and frozen statements."""


def validate_style_guide(value):
    if not isinstance(value, list) or not 1 <= len(value) <= 12:
        raise ValueError("Provide 1–12 recurring entity style entries")
    seen = set()
    for item in value:
        entity, shape, color = (item[k] for k in ("entity", "geometry", "color"))
        if (not isinstance(entity, str) or not 1 <= len(entity.strip()) <= 60
            or entity.strip().casefold() in seen or not isinstance(shape, str)
            or not 1 <= len(shape.strip()) <= 100 or not isinstance(color, str)
            or not re.fullmatch(r"#[0-9a-fA-F]{6}", color)):
            raise ValueError("Each entity style needs a unique name, geometry and hexadecimal color")
        seen.add(entity.strip().casefold())
    return value



def scene_context(scene, facts):
    ids = set(scene["observable_contract"]["claim_ids"])
    return {
        "scene": scene,
        "entity_style_guide": scene.get("entity_style_guide", []),
        "state_time_anchors": [{k: state[k] for k in ("state_id", "start", "end", "visual_state")
                                if k in state} for state in scene.get("states", [])],
        "fact_sheet_sha256": digest(facts),
        "claims": [claim for claim in facts["claims"] if claim["id"] in ids],
        "forbidden_outcomes": facts.get("forbidden_outcomes", []),
        "allowed_simplifications": facts.get("allowed_simplifications", []),
    }


def validate_states(scene, duration):
    states = scene.get("states", [])
    if not isinstance(states, list) or not 1 <= len(states) <= 4:
        raise ValueError("Invalid condition timeline")
    opening = scene["observable_contract"]["initial_state"]
    if "visual_state" not in states[0]:
        states = [states[0] | {"visual_state": opening}, *states[1:]]
    seen, previous = set(), 0
    for state in states:
        name, start, end, label, pose = (state[k] for k in
            ("state_id", "start", "end", "condition_label", "visual_state"))
        if not isinstance(name, str) or not name.strip() or name in seen:
            raise ValueError("State IDs must be nonempty and unique")
        if not isinstance(label, str) or not 1 <= len(label.strip()) <= 48:
            raise ValueError(f"State {name} condition_label must contain 1–48 characters")
        if not isinstance(pose, str) or not 1 <= len(pose.strip()) <= 220:
            raise ValueError(f"State {name} visual_state must contain 1–220 characters")
        if (type(start) not in (int, float) or type(end) not in (int, float)
            or not (start == previous < end <= duration)):
            raise ValueError(f"Overlapping or out-of-range condition state {name}; expected start={previous}")
        seen.add(name)
        previous = end
    if previous != duration:
        raise ValueError("State intervals must cover the complete scene without gaps")
    first = " ".join(states[0]["visual_state"].casefold().split())
    contract = " ".join(scene["observable_contract"]["initial_state"].casefold().split())
    if first != contract:
        raise ValueError("Opening visual state contradicts or differs from observable_contract.initial_state")
    return states


def validate_plan(value, facts, total_duration, backend="auto", scene_max_duration=10):
    scenes = value["scenes"]
    if not isinstance(scenes, list) or len(scenes) not in (3, 4):
        raise ValueError("Expected three or four independent scenes")
    styles = validate_style_guide(value["entity_style_guide"])
    known = {claim["id"] for claim in facts["claims"]}
    covered, routes, timeline = set(), set(), []
    start = 0
    for index, scene in enumerate(scenes, 1):
        route = scene["modality_route"]
        duration = scene["duration"]
        if route not in ROUTES or type(duration) is not int or not 5 <= duration <= scene_max_duration:
            raise ValueError("Invalid scene modality or duration")
        if backend == "manim" and route != DIAGRAM:
            raise ValueError("The Manim backend requires programmatic diagrams")
        contract = scene["observable_contract"]
        ids = contract["claim_ids"]
        if not isinstance(ids, list) or not ids or len(set(ids)) != len(ids) or set(ids) - known:
            raise ValueError("Scene references missing or unknown claims")
        covered.update(ids)
        routes.add(route)
        for field in ("initial_state", "visible_action", "end_state"):
            if not isinstance(contract[field], str) or not contract[field].strip():
                raise ValueError("Required observable contract field: " + field)
        forbidden = contract["forbidden_errors"]
        if not isinstance(forbidden, list) or not forbidden or any(
            not isinstance(error, str) or not error.strip() for error in forbidden
        ):
            raise ValueError("Expected specific forbidden visual errors")
        for field in ("title", "design"):
            if not isinstance(scene[field], str) or not scene[field].strip():
                raise ValueError("Required scene field: " + field)
        cues = scene["captions"]
        if not isinstance(cues, list) or not 1 <= len(cues) <= 3:
            raise ValueError("Expected one to three timed captions")
        states = validate_states(scene, duration)
        ranges = {state["state_id"]: state for state in states}
        timed_cues = []
        for cue in cues:
            if not isinstance(cue["text"], str) or not cue["text"].strip():
                raise ValueError("Invalid caption text")
            state_id = cue.get("state_id")
            if state_id is not None and state_id not in ranges:
                raise ValueError(f"Caption references unknown state {state_id!r}")
            state = ranges.get(state_id)
            lo, hi = (state["start"], state["end"]) if state is not None else (0, duration)
            if "start" not in cue and "end" not in cue:
                cue = cue | {"start": lo, "end": hi}
            if ("start" not in cue or "end" not in cue
                or type(cue["start"]) not in (int, float) or type(cue["end"]) not in (int, float)
                or not lo <= cue["start"] < cue["end"] <= hi):
                raise ValueError(f"Caption extends beyond its declared biological state {state_id!r}: "
                                 f"expected interval inside [{lo}, {hi}]")
            timed_cues.append(cue)
        labels = scene.get("diagram_labels", [])
        if (not isinstance(labels, list) or len(labels) > 5 or any(
            not isinstance(label, str) or not 1 <= len(label.strip()) <= 35 for label in labels
        )):
            raise ValueError("Invalid diagram labels")
        if labels and route != DIAGRAM:
            raise ValueError("Generated visuals cannot contain diagram labels")
        timeline.append({
            **{k: scene[k] for k in ("title", "design", "modality_route",
                                    "duration", "observable_contract")},
            **({"diagram_labels": scene["diagram_labels"]} if "diagram_labels" in scene else {}),
            "states": states, "captions": timed_cues, "route_reason": scene.get("route_reason", ""),
            "entity_style_guide": styles,
            "scene_id": f"scene_{index:02}", "start": start, "end": start + duration,
        })
        start += duration
    if covered != known:
        raise ValueError("Uncovered frozen claim IDs: " + ", ".join(sorted(known - covered)))
    if start != total_duration or DIAGRAM not in routes:
        raise ValueError("Plan must match total duration and include a programmatic diagram")
    return {"fact_sheet_sha256": digest(facts), "entity_style_guide": styles, "scenes": timeline}


def plan(task, facts, ask, event=None):
    prompt = """Build a storyboard using only frozen claims. Return JSON {entity_style_guide:[{entity,geometry,color}],scenes:[{
title, design, duration, modality_route, route_reason, diagram_labels:[string],
states:[{state_id,start,end,condition_label,visual_state}], captions:[{text,state_id}],
observable_contract:{claim_ids,initial_state,visible_action,end_state,forbidden_errors}}]}.
Use exactly the scheduled scene count and integer durations from scene_durations, in order.
The validator permits one to three timed caption cues per scene. Prefer two concise
captions, and never produce more than three. Merge closely related explanations
rather than adding cues. Use at most five plain diagram_labels, 1–35 characters
each, and an empty list for generated visuals. Use at most four chronological
non-overlapping states with distinct IDs and condition_label of 1–48 characters.
Each scene needs at least one state, partitioning all time from zero to full length
with exact boundaries, no holes or overlap. Write the opening pose once as
observable_contract.initial_state and omit visual_state from the first state; the
system copies it to that state. Limit every pose description to 220 characters.
Describe only what is already visible at the start of each state. Write captions
with text and state_id only, omitting start and end. The system uses the referenced
state interval exactly. For a caption that is true throughout the shot, omit state_id.
When a shot should show a natural macro action, put its microscopic causal mechanism
in another diagram and allocate a continuous shot to the macro action.
Define one shared palette with 1–12 unique task entities, shape/geometry descriptions
and #RRGGBB colors. Each repeated entity keeps its geometry and color across routes.
Check these counts and ranges before returning JSON.
Every frozen claim ID MUST be covered; group compatible claims in a diagram if necessary.
Before replying, verify that no supplied claim ID was omitted. Each scene
must visibly change over time.
Declare short non-numeric diagram_labels for visible entities and legends. No labels
in generated Wan visuals. For comparison diagrams show both subjects from frame zero,
use one color and the declared geometry per entity class, and include only structures
supported by the frozen facts. Include at least one diagram.
If require_mixed is true, include at least one and at most two generated scenes. For the manim backend use
only diagrams. Make labels and numbers separate timed captions; keep them brief.
Use the requested language for titles and captions. Do not invent numeric data.
For a qualitative comparison use clearly stated relative conditions and no invented
axis values. An explanatory caption supplements a visible mechanism. For a genuine
change of conditions within the scene, declare non-overlapping states and bind any
state-specific captions to their state_id (omit it for all-scene captions).
""" + ROUTING_TAXONOMY + "\n" + DIAGRAM_CLARITY
    ceiling = task.get("scene_max_duration", 10)
    count = next((n for n in (3, 4) if 5*n <= task["duration"] <= ceiling*n), None)
    if count is None:
        raise ValueError("Duration cannot be split into three or four eligible scenes")
    seconds, remainder = divmod(task["duration"], count)
    schedule = [seconds + (index < remainder) for index in range(count)]
    feedback = None
    for attempt in range(3):
        proposal = ask("scene_plan", prompt, {"task": task, "facts": facts, "scene_durations": schedule,
                                               "feedback": feedback})
        try:
            storyboard = validate_plan(proposal, facts, task["duration"], task["backend"], ceiling)
            if task.get("require_mixed") and not any(s["modality_route"] == GENERATIVE for s in storyboard["scenes"]):
                raise ValueError("This evaluation requires a mixed storyboard")
            audit = ask("scene_plan_review", PLAN_AUDIT, {"task": task, "facts": facts,
                        "taxonomy": ROUTING_TAXONOMY, "storyboard": storyboard})
            if audit.get("decision") != "PASS":
                raise ValueError("Independent storyboard audit: " + str(audit.get("issues", [])))
            return storyboard | {"review": audit}
        except (KeyError, ValueError, TypeError) as error:
            feedback = str(error)
            if event:
                event("scene_plan", "REJECTED", {"attempt": attempt + 1, "reason": feedback})
            if attempt == 2:
                raise

