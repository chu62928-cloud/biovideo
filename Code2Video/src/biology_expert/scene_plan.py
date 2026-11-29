"""Validated, claim-bound plans for independently rendered short scenes."""
from .state import digest

GENERATIVE = "GENERATIVE_VISUAL"
DIAGRAM = "PROGRAMMATIC_DIAGRAM"
ROUTES = {GENERATIVE, DIAGRAM}

DIAGRAM_CLARITY = """Causal bridge: visibly distinguish the relevant cause or condition
before the functional flow and state response; use continuous, directional evidence for
the flow. Use one exact color for each entity class across conditions. Avoid ambiguous
anatomy; an anucleate object must not look like a membrane with a nucleus-like inner ring.
Use clear, simple non-overlapping vector entity labels or a legend, with no invented
values, ratios, rates or ticks. Make the main entities visible at frame zero (at most
0.15 s for a transition). Synchronize conditions, stage changes and captions. When an
old state ends its condition label must be removed/replaced at the same boundary;
never show stale state labels. The system can draw declared condition labels from
states on the timeline. Use in-diagram Text for stable entity labels/legends only."""


def scene_context(scene, facts):
    ids = set(scene["observable_contract"]["claim_ids"])
    return {
        "scene": scene,
        "fact_sheet_sha256": digest(facts),
        "claims": [claim for claim in facts["claims"] if claim["id"] in ids],
        "forbidden_outcomes": facts.get("forbidden_outcomes", []),
        "allowed_simplifications": facts.get("allowed_simplifications", []),
    }


def validate_states(scene, duration):
    states = scene.get("states", [])
    if not isinstance(states, list) or len(states) > 4:
        raise ValueError("Invalid condition timeline")
    seen, previous = set(), 0
    for state in states:
        name, start, end, label = (state[k] for k in ("state_id", "start", "end", "condition_label"))
        if (not isinstance(name, str) or not name.strip() or name in seen
            or not isinstance(label, str) or not 1 <= len(label.strip()) <= 48
            or not previous <= start < end <= duration):
            raise ValueError("Overlapping, out-of-range or invalid condition state")
        seen.add(name)
        previous = end
    return states


def validate_plan(value, facts, total_duration, backend="auto", scene_max_duration=10):
    scenes = value["scenes"]
    if not isinstance(scenes, list) or len(scenes) not in (3, 4):
        raise ValueError("Expected three or four independent scenes")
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
        for cue in cues:
            if (not isinstance(cue["text"], str) or not cue["text"].strip()
                or not 0 <= cue["start"] < cue["end"] <= duration):
                raise ValueError("Invalid caption text or interval")
        states = validate_states(scene, duration)
        if states:
            ranges = {state["state_id"]: state for state in states}
            for cue in cues:
                if cue.get("state_id") is None:
                    continue
                state = ranges.get(cue["state_id"])
                if state is None or not state["start"] <= cue["start"] < cue["end"] <= state["end"]:
                    raise ValueError("Caption extends beyond its declared biological state")
        labels = scene.get("diagram_labels", [])
        if (not isinstance(labels, list) or len(labels) > 5 or any(
            not isinstance(label, str) or not 1 <= len(label.strip()) <= 35 for label in labels
        )):
            raise ValueError("Invalid diagram labels")
        if labels and route != DIAGRAM:
            raise ValueError("Generated visuals cannot contain diagram labels")
        timeline.append({
            **{k: scene[k] for k in ("title", "design", "captions", "modality_route",
                                    "duration", "observable_contract")},
            **({"diagram_labels": scene["diagram_labels"]} if "diagram_labels" in scene else {}),
            "states": states, "route_reason": scene.get("route_reason", ""),
            "scene_id": f"scene_{index:02}", "start": start, "end": start + duration,
        })
        start += duration
    if covered != known:
        raise ValueError("Uncovered frozen claim IDs: " + ", ".join(sorted(known - covered)))
    if start != total_duration or DIAGRAM not in routes:
        raise ValueError("Plan must match total duration and include a programmatic diagram")
    return {"fact_sheet_sha256": digest(facts), "scenes": timeline}


def plan(task, facts, ask):
    prompt = """Build a storyboard using only frozen claims. Return a JSON object {scenes:[{
title, design, duration, modality_route, route_reason, diagram_labels:[string],
states:[{state_id,start,end,condition_label}], captions:[{text,start,end,state_id}],
observable_contract:{claim_ids,initial_state,visible_action,end_state,forbidden_errors}}]}.
Use exactly the scheduled scene count and integer durations from scene_durations, in order.
The validator permits one to three timed caption cues per scene. Prefer two concise
captions, and never produce more than three. Merge closely related explanations
rather than adding cues. Use at most five plain diagram_labels, 1–35 characters
each, and an empty list for generated visuals. Use at most four chronological
non-overlapping states with distinct IDs and condition_label of 1–48 characters.
A state-bound caption interval must fall wholly within that state. Check these
counts and ranges for each scene before returning JSON.
Every frozen claim ID MUST be covered; group compatible claims in a diagram if necessary.
Before replying, verify that no supplied claim ID was omitted. Each scene
must visibly change over time. Use GENERATIVE_VISUAL for realistic morphology or
one clearly readable organic deformation, and PROGRAMMATIC_DIAGRAM for precise comparisons, charts and teaching mechanisms.
Declare short non-numeric diagram_labels for visible entities and legends. No labels
in generated Wan visuals. For comparison diagrams show both subjects from frame zero,
use one color per scientific entity class, and show anucleate comparators with a single
uniform interior. Include at least one diagram.
If require_mixed is true, include at least one and at most two generated scenes. For the manim backend use
only diagrams. Make labels and numbers separate timed captions; keep them brief.
Use the requested language for titles and captions. Do not invent numeric data.
For a qualitative comparison use clearly stated relative conditions and no invented
axis values. An explanatory caption supplements a visible mechanism. For a genuine
change of conditions within the scene, declare non-overlapping states and bind any
state-specific captions to their state_id (omit it for all-scene captions).
""" + DIAGRAM_CLARITY
    ceiling = task.get("scene_max_duration", 10)
    count = next((n for n in (3, 4) if 5*n <= task["duration"] <= ceiling*n), None)
    if count is None:
        raise ValueError("Duration cannot be split into three or four eligible scenes")
    seconds, remainder = divmod(task["duration"], count)
    schedule = [seconds + (index < remainder) for index in range(count)]
    feedback = None
    for attempt in range(2):
        proposal = ask("scene_plan", prompt, {"task": task, "facts": facts, "scene_durations": schedule,
                                               "feedback": feedback})
        try:
            storyboard = validate_plan(proposal, facts, task["duration"], task["backend"], ceiling)
            if task.get("require_mixed") and not any(s["modality_route"] == GENERATIVE for s in storyboard["scenes"]):
                raise ValueError("This evaluation requires a mixed storyboard")
            return storyboard
        except (KeyError, ValueError, TypeError) as error:
            feedback = str(error)
            if attempt == 1:
                raise

