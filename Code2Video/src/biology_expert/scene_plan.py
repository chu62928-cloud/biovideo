"""Validated, claim-bound plans for independently rendered short scenes."""
import re

from .state import digest

GENERATIVE = "GENERATIVE_VISUAL"
DIAGRAM = "PROGRAMMATIC_DIAGRAM"
ROUTES = {GENERATIVE, DIAGRAM}
SCENE_COUNTS = range(3, 6)
MIN_SCENE_DURATION = 4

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
one short physical shot. Choose routes from the task, not from keywords."""

PRESERVE_GENERATIVE = """When revising an overloaded GENERATIVE_VISUAL shot of a real
organism or organ changing posture or a structure undergoing organic 3D deformation,
preserve GENERATIVE_VISUAL. Show one dominant physical change or split it into
adjacent generated shots. Never downgrade the macro action to PROGRAMMATIC_DIAGRAM."""

SCALE_SEPARATION = """Keep microscopic mechanism and natural whole-organism or organ
posture change in different shots, even if they explain one causal chain. When the
frozen facts or teaching objective require macro posture change or organic 3D
deformation, allocate a dedicated GENERATIVE_VISUAL shot with one dominant action.
Keep microscopic representations in their own PROGRAMMATIC_DIAGRAM shot. A small
inset, cutaway, summary panel, or simplified silhouette does not exempt a shot."""

SLOT_ALLOCATION = """Block out the required visible goals before allocating durations.
Allocate the dedicated GENERATIVE_VISUAL shot for required natural macro change first.
If slots are full, merge neighboring microscopic scenes that share a view and show
closely related steps of a continuous process, or rebalance the scene count and
durations. Bind multiple compatible claim IDs to one shot when appropriate. Every
required macro action needs an actual shot in this storyboard. A reference such as
'reserved for a separate shot' does not allocate a shot. When two macro directions
are relevant, show one dominant direction and scope the secondary recovery to a
caption, or use distinct shots. Preserve all required teaching goals."""


PLAN_AUDIT = """Review only the current_proposal. Give concrete issues keyed to a
current scene ID or a missing required shot, grounded in the supplied current text.
Return JSON {decision:PASS|REVISE, blocker_issues:[string], minor_notes:[string]}.
Use task.request as the sole authority for whether a core teaching mechanism is
missing. Frozen evidence verifies accuracy and does not add required objectives.
Do not request an unasked reverse process, extension or enhancement.
Use blocker_issues for material defects: missing requested mechanisms, modality
violations, opposite macro actions in one short generated shot, clear scientific
errors, serious causal inversions, or captions that conflict with what is shown.
Put wording tweaks, optional transitions, and acceptable simplifications in
minor_notes. Never list an observation that requires no change as a blocker.
Return PASS when blocker_issues is empty, including when minor_notes is nonempty.
Independently
verify the scene contracts before generation. Check that each opening state contains
only features already present before the described action. If both opening fields
are provided, compare their biology and visible pose, accepting paraphrases but
rejecting conflicting states or premature action. Check that transitions end
in the right visual state, with no premature result or contradictory condition text.
Review route choices using the provided taxonomy and shared entity style. Catch
mistimed captions and opposed physical actions in one short generated scene. Do not
demand optional material mentioned in the frozen evidence."""
PLAN_AUDIT += "\n" + ROUTING_TAXONOMY + "\n" + PRESERVE_GENERATIVE + "\n" + SCALE_SEPARATION + """
This is a mandatory rejection criterion. If any PROGRAMMATIC_DIAGRAM depicts
natural macro posture change or mixes it with a microscopic mechanism, return
REVISE and direct a split into a dedicated PROGRAMMATIC_DIAGRAM and a dedicated
GENERATIVE_VISUAL. Also return REVISE if the required macro action has no dedicated
generated shot. A note or secondary visual action in a diagram still counts.
A required macro action described as 'reserved for a separate shot' is missing
unless another actual scene in current_proposal shows it. Recommend merging
redundant microscopic stages or redistributing durations to make room.
"""


def validate_style_guide(value):
    if not isinstance(value, list) or not 1 <= len(value) <= 12:
        raise PlanStructureError("storyboard", "entity_style_guide", "Provide 1–12 recurring entity style entries")
    seen = set()
    for index, item in enumerate(value):
        path = f"entity_style_guide[{index}]"
        if not isinstance(item, dict):
            raise PlanStructureError("storyboard", path, "Expected an object")
        entity, shape, color = (item.get(k) for k in ("entity", "geometry", "color"))
        if not isinstance(entity, str) or not 1 <= len(entity.strip()) <= 60 or entity.strip().casefold() in seen:
            raise PlanStructureError("storyboard", f"{path}.entity", "Expected a unique name of 1–60 characters")
        if not isinstance(shape, str) or not 1 <= len(shape.strip()) <= 100:
            raise PlanStructureError("storyboard", f"{path}.geometry", "Expected 1–100 characters")
        if not isinstance(color, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
            raise PlanStructureError("storyboard", f"{path}.color", "Expected a #RRGGBB color")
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


class PlanStructureError(ValueError):
    def __init__(self, scene_id, field, message):
        self.scene_id = scene_id
        self.field = field
        self.message = message
        super().__init__(f"{scene_id}.{field}: {message}")


def validate_states(scene, duration, scene_id=None):
    scene_id = scene_id or scene.get("scene_id") or "scene_01"
    states = scene.get("states")
    if not isinstance(states, list) or not 1 <= len(states) <= 4:
        raise PlanStructureError(scene_id, "states", "Expected 1–4 condition states")
    contract = scene.get("observable_contract")
    opening = contract.get("initial_state") if isinstance(contract, dict) else None
    if not isinstance(opening, str) or not 1 <= len(opening.strip()) <= 220:
        raise PlanStructureError(scene_id, "observable_contract.initial_state", "Expected 1–220 characters")
    seen, previous, normalized = set(), 0, []
    for index, state in enumerate(states):
        path = f"states[{index}]"
        if not isinstance(state, dict):
            raise PlanStructureError(scene_id, path, "Expected an object")
        if index == 0 and "visual_state" not in state:
            state = state | {"visual_state": opening}
        name, start, end, label, pose = (state.get(k) for k in
            ("state_id", "start", "end", "condition_label", "visual_state"))
        if not isinstance(name, str) or not name.strip() or name in seen:
            raise PlanStructureError(scene_id, f"{path}.state_id", "Expected a nonempty unique ID")
        if not isinstance(label, str) or not 1 <= len(label.strip()) <= 48:
            raise PlanStructureError(scene_id, f"{path}.condition_label", "Expected 1–48 characters")
        if not isinstance(pose, str) or not 1 <= len(pose.strip()) <= 220:
            raise PlanStructureError(scene_id, f"{path}.visual_state", "Expected 1–220 characters")
        if type(start) not in (int, float) or start != previous:
            raise PlanStructureError(scene_id, f"{path}.start", f"Expected condition state start={previous}")
        if type(end) not in (int, float) or not start < end <= duration:
            raise PlanStructureError(scene_id, f"{path}.end", f"Expected {start} < end <= {duration}")
        seen.add(name)
        previous = end
        normalized.append(state)
    if previous != duration:
        raise PlanStructureError(scene_id, f"states[{len(states)-1}].end", f"Expected end={duration}")
    return normalized


def _split_shared_caption_windows(cues, states, duration):
    groups = {}
    for index, cue in enumerate(cues):
        groups.setdefault(cue.get("state_id"), []).append(index)
    for state_id, indices in groups.items():
        windows = {(cues[index]["start"], cues[index]["end"]) for index in indices}
        if len(indices) < 2 or len(windows) != 1:
            continue
        state = states.get(state_id)
        start, end = (state["start"], state["end"]) if state else (0, duration)
        boundaries = [start + (end - start) * step / len(indices) for step in range(len(indices))]
        boundaries.append(end)
        for step, index in enumerate(indices):
            cues[index] = cues[index] | {"start": boundaries[step], "end": boundaries[step + 1]}


def validate_plan(value, facts, total_duration, backend="auto", scene_max_duration=10):
    scenes = value.get("scenes") if isinstance(value, dict) else None
    if not isinstance(scenes, list) or len(scenes) not in SCENE_COUNTS:
        raise PlanStructureError("storyboard", "scenes", "Expected three to five independent scenes")
    styles = validate_style_guide(value.get("entity_style_guide"))
    known = {claim["id"] for claim in facts["claims"]}
    covered, routes, timeline = set(), set(), []
    start = 0
    for index, scene in enumerate(scenes, 1):
        sid = f"scene_{index:02}"
        if not isinstance(scene, dict):
            raise PlanStructureError(sid, "scene", "Expected an object")
        route = scene.get("modality_route")
        duration = scene.get("duration")
        if not isinstance(route, str) or route not in ROUTES:
            raise PlanStructureError(sid, "modality_route", "Invalid scene modality")
        if type(duration) is not int or not MIN_SCENE_DURATION <= duration <= scene_max_duration:
            raise PlanStructureError(sid, "duration", "Invalid scene duration")
        if backend == "manim" and route != DIAGRAM:
            raise PlanStructureError(sid, "modality_route", "The Manim backend requires programmatic diagrams")
        contract = scene.get("observable_contract")
        if not isinstance(contract, dict):
            raise PlanStructureError(sid, "observable_contract", "Expected an object")
        ids = contract.get("claim_ids")
        if (not isinstance(ids, list) or not ids or any(not isinstance(i, str) for i in ids)
            or len(set(ids)) != len(ids) or set(ids) - known):
            raise PlanStructureError(sid, "observable_contract.claim_ids", "Missing, duplicate or unknown claims")
        covered.update(ids)
        routes.add(route)
        for field in ("visible_action", "end_state"):
            if not isinstance(contract.get(field), str) or not contract[field].strip():
                raise PlanStructureError(sid, f"observable_contract.{field}", "Expected nonempty text")
        forbidden = contract.get("forbidden_errors")
        if not isinstance(forbidden, list) or not forbidden or any(
            not isinstance(error, str) or not error.strip() for error in forbidden
        ):
            raise PlanStructureError(sid, "observable_contract.forbidden_errors", "Expected specific forbidden visual errors")
        for field in ("title", "design"):
            if not isinstance(scene.get(field), str) or not scene[field].strip():
                raise PlanStructureError(sid, field, "Expected nonempty text")
        cues = scene.get("captions")
        if not isinstance(cues, list) or not 1 <= len(cues) <= 3:
            raise PlanStructureError(sid, "captions", "Expected one to three timed captions")
        states = validate_states(scene, duration, sid)
        ranges = {state["state_id"]: state for state in states}
        timed_cues = []
        for cue_index, cue in enumerate(cues):
            path = f"captions[{cue_index}]"
            if not isinstance(cue, dict) or not isinstance(cue.get("text"), str) or not cue["text"].strip():
                raise PlanStructureError(sid, f"{path}.text", "Invalid caption text")
            state_id = cue.get("state_id")
            if state_id is not None and (not isinstance(state_id, str) or state_id not in ranges):
                raise PlanStructureError(sid, f"{path}.state_id", f"Caption references unknown state {state_id!r}")
            state = ranges.get(state_id)
            lo, hi = (state["start"], state["end"]) if state is not None else (0, duration)
            if "start" not in cue and "end" not in cue:
                cue = cue | {"start": lo, "end": hi}
            left, right = cue.get("start"), cue.get("end")
            if type(left) not in (int, float) or not lo <= left < hi:
                raise PlanStructureError(sid, f"{path}.start", f"Caption extends beyond its declared state; use [{lo}, {hi})")
            if type(right) not in (int, float) or not left < right <= hi:
                raise PlanStructureError(sid, f"{path}.end", f"Caption extends beyond its declared state; use ({left}, {hi}]")
            timed_cues.append(cue)
        _split_shared_caption_windows(timed_cues, ranges, duration)
        labels = scene.get("diagram_labels", [])
        if (not isinstance(labels, list) or len(labels) > 5 or any(
            not isinstance(label, str) or not 1 <= len(label.strip()) <= 35 for label in labels
        )):
            raise PlanStructureError(sid, "diagram_labels", "Invalid diagram labels")
        if labels and route != DIAGRAM:
            raise PlanStructureError(sid, "diagram_labels", "Generated visuals cannot contain diagram labels")
        timeline.append({
            **{k: scene[k] for k in ("title", "design", "modality_route",
                                    "duration", "observable_contract")},
            **({"diagram_labels": labels} if "diagram_labels" in scene else {}),
            "states": states, "captions": timed_cues, "route_reason": scene.get("route_reason", ""),
            "entity_style_guide": styles,
            "scene_id": sid, "start": start, "end": start + duration,
        })
        start += duration
    if covered != known:
        raise PlanStructureError("storyboard", "scenes[*].observable_contract.claim_ids",
                                 "Uncovered frozen claim IDs: " + ", ".join(sorted(known - covered)))
    if start != total_duration:
        raise PlanStructureError("storyboard", "scenes[*].duration", f"Expected total duration {total_duration}")
    if DIAGRAM not in routes:
        raise PlanStructureError("storyboard", "scenes[*].modality_route", "Include a programmatic diagram")
    return {"fact_sheet_sha256": digest(facts), "entity_style_guide": styles, "scenes": timeline}


def _grade_plan_audit(response):
    blocker_field = "blocker_issues" if "blocker_issues" in response else "issues"
    blockers = response.get(blocker_field, [])
    if not isinstance(blockers, list) or any(
        not isinstance(issue, str) or not issue.strip() for issue in blockers
    ):
        blockers = ["Independent reviewer returned invalid blocker issues. Review the current plan again."]
    elif blocker_field == "issues":
        if response.get("decision") == "PASS":
            blockers = []
        elif not blockers:
            blockers = ["Independent review did not approve; address the opening pose, causal timing and modality rules."]
    notes = response.get("minor_notes", [])
    notes = [note for note in notes if isinstance(note, str) and note.strip()] if isinstance(notes, list) else []
    return {"decision": "REVISE" if blockers else "PASS", "blocker_issues": blockers,
            "minor_notes": notes}


def plan(task, facts, ask, event=None):
    prompt = """Build a storyboard using only frozen claims. Return JSON {entity_style_guide:[{entity,geometry,color}],scenes:[{
title, design, duration, modality_route, route_reason, diagram_labels:[string],
states:[{state_id,start,end,condition_label,visual_state}], captions:[{text,state_id}],
observable_contract:{claim_ids,initial_state,visible_action,end_state,forbidden_errors}}]}.
Choose any allowed_scene_counts value from timing. Use integer durations between
min_scene_duration and max_scene_duration, summing exactly to total_duration.
On revision, make the smallest local edits required by the latest feedback.
For semantic revision, act only on the supplied blocker issues. Preserve valid,
unflagged scenes and their cause-to-effect order. Change the count,
duration or position of a scene only when necessary to resolve a blocker, and
retain the causal sequence when reallocating time.
The validator permits one to three timed caption cues per scene. Prefer two concise
captions, and never produce more than three. Merge closely related explanations
rather than adding cues. Use at most five plain diagram_labels, 1–35 characters
each, and an empty list for generated visuals. Use at most four chronological
non-overlapping states with distinct IDs and condition_label of 1–48 characters.
Each scene needs at least one state, partitioning all time from zero to full length
with exact boundaries, no holes or overlap. Write the opening pose once as
observable_contract.initial_state and omit visual_state from the first state; the
system copies it to that state. If supplied, both fields must describe the same
static opening pose in meaning. Limit every pose description to 220 characters.
Describe only what is already visible at the start of each state. Write captions
with text and state_id only, omitting start and end. The system uses the referenced
state interval, splitting shared windows sequentially. Omit state_id only for a
caption valid throughout the shot. Every caption must describe the visible state
or dominant action in that shot. Reserve captions about other actions for the
shots that depict those actions.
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
""" + ROUTING_TAXONOMY + "\n" + DIAGRAM_CLARITY + "\n" + PRESERVE_GENERATIVE + "\n" + SCALE_SEPARATION + "\n" + SLOT_ALLOCATION
    ceiling = task.get("scene_max_duration", 10)
    allowed_counts = [count for count in SCENE_COUNTS
                      if MIN_SCENE_DURATION * count <= task["duration"] <= ceiling * count]
    if not allowed_counts:
        raise ValueError("Duration cannot be split into three to five eligible scenes")
    timing = {"allowed_scene_counts": allowed_counts, "min_scene_duration": MIN_SCENE_DURATION,
              "max_scene_duration": ceiling, "total_duration": task["duration"]}
    feedback, previous_proposal = None, None
    structure_retries = semantic_revisions = attempt = 0
    while True:
        attempt += 1
        context = {"task": task, "facts": facts, "timing": timing, "feedback": feedback}
        if previous_proposal is not None:
            context["previous_proposal"] = previous_proposal
        proposal = ask("scene_plan", prompt, context)
        try:
            storyboard = validate_plan(proposal, facts, task["duration"], task["backend"], ceiling)
            if task.get("require_mixed") and not any(s["modality_route"] == GENERATIVE for s in storyboard["scenes"]):
                raise PlanStructureError("storyboard", "scenes[*].modality_route", "This evaluation requires a mixed storyboard")
        except PlanStructureError as error:
            feedback = {"kind": "structure", "scene_id": error.scene_id,
                        "field": error.field, "message": error.message}
            if event:
                event("scene_plan", "REJECTED", {"attempt": attempt, **feedback})
            if structure_retries >= 3:
                raise
            structure_retries += 1
            previous_proposal = proposal
            continue

        audit_task = {key: task[key] for key in ("request", "duration", "audience", "language",
                                                "backend", "require_mixed") if key in task}
        audit_task["scene_max_duration"] = ceiling
        audit_context = {"task": audit_task, "fact_sheet": facts, "current_proposal": storyboard}
        raw_audit = ask("scene_plan_review", PLAN_AUDIT, audit_context)
        audit = _grade_plan_audit(raw_audit)
        if event:
            event("scene_plan_review", audit["decision"], {"attempt": attempt, **audit})
        if audit["decision"] == "PASS":
            return storyboard | {"review": audit}
        issues = audit["blocker_issues"]
        feedback = {"kind": "semantic", "issues": issues, "decision": audit["decision"]}
        if event:
            event("scene_plan", "REJECTED", {"attempt": attempt, **feedback})
        if semantic_revisions >= 2:
            raise ValueError("Independent storyboard audit: " + str(issues))
        semantic_revisions += 1
        previous_proposal = proposal
