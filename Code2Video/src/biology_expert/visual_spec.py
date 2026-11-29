"""Compile and preflight text before any generative media request."""
from .scene_plan import scene_context
from .state import digest
from .v6_state import load, save

CLEAN_VISUAL = ("NO text, NO labels, NO arrows, NO watermarks, "
                "clean 3D biomedical scientific illustration on pure dark background")
FIELDS = ("entity_morphology", "single_motion_action", "camera_and_lighting",
          "negative_constraints", "no_text_constraint")


VESSEL_FRAME = (
    "A translucent longitudinal cutaway cross-section of a continuous blood vessel. "
    "Show both continuous gently tapered sidewalls left to right, with the foremost wall "
    "translucent so the single red blood cell is visibly INSIDE the open lumen in the wide "
    "upstream segment. The lumen is visibly connected through the central narrowing to "
    "the wider downstream segment. Side-on orthographic view, no severed edges or detached tubes."
)
VESSEL_MOTION = (
    "In one locked continuous side-on shot, the same single flexible biconcave red blood cell "
    "moves slowly inside that same connected lumen from the wide upstream segment, clearly "
    "folds as it squeezes through the central narrow segment, then unfolds downstream. "
    "End with a near-frontal oblique disk with a plainly visible shallow central depression "
    "and thick rim and hold that restored biconcave disk for the last 0.7 seconds. "
    "Never finish as a sphere, tube, torus or inflated sac. Show flexibility via the membrane "
    "fold; do not add separate moving mesh, overlays, camera motion, cuts, or new objects."
)


def is_red_cell_in_vessel(scene):
    text = str(scene.get("observable_contract", {})).casefold()
    return any(word in text for word in ("vessel", "capillary", "lumen")) and any(
        word in text for word in ("red cell", "red blood cell", "erythrocyte", "biconcave")
    )


def visual_prompt(spec, moving, scene=None):
    action = spec["single_motion_action"] if moving else "Show only the required initial state."
    text = " ".join((
        spec["entity_morphology"], action, spec["camera_and_lighting"],
        "Avoid: " + "; ".join(spec["negative_constraints"]) + ".", CLEAN_VISUAL,
    ))
    if not is_red_cell_in_vessel(scene or {}):
        return text
    return " ".join((VESSEL_FRAME, VESSEL_MOTION if moving else action, text))


class VisualSpecCompiler:
    def __init__(self, ask):
        self.ask = ask

    def compile(self, folder, scene, facts, defect=None):
        folder.mkdir(parents=True, exist_ok=True)
        context = scene_context(scene, facts) | {"repair_feedback": defect}
        if is_red_cell_in_vessel(scene):
            context["required_cutaway_and_action"] = [VESSEL_FRAME, VESSEL_MOTION]
        key = digest(context)
        for attempt in range(3):
            path = folder / f"visual_spec_{attempt + 1}.json"
            previous = load(path)
            if previous:
                if previous["context_sha256"] != key:
                    raise ValueError("Visual spec context changed")
                if previous["passed"]:
                    return previous["spec"]
                context["previous_attempt"] = previous
                continue
            proposal = self.ask("visual_spec", """Return JSON with entity_morphology,
single_motion_action, camera_and_lighting (nonempty strings), negative_constraints
(array of nonempty strings) and no_text_constraint (true). Describe the required
initial pose and anatomy, with one biological object action and fixed camera in
the generated clip. No labels, text, arrows or watermarks. Keep the main subject
inside the central 80 percent. Use English image and video prompts. If cutaway
constraints are supplied, keep them verbatim in the scene concept. Show membrane
folding as the visible manifestation of structural flexibility without adding a
separate mesh or other moving element.""", context)
            valid = (all(isinstance(proposal.get(key), str) and proposal[key].strip()
                         for key in FIELDS[:3])
                     and proposal.get("no_text_constraint") is True
                     and isinstance(proposal.get("negative_constraints"), list)
                     and bool(proposal["negative_constraints"])
                     and all(isinstance(x, str) and x.strip() for x in proposal["negative_constraints"]))
            spec = {key: proposal.get(key) for key in FIELDS}
            if valid:
                check = self.ask("visual_preflight", """Return JSON {decision:PASS|REVISE,
actionable_fix}. Compare the visual specification to the frozen claims and observable
contract. Check initial morphology, terminal state and one distinct readable action.
Reject mismatches or silent loss of an essential feature. Spend no visual requests.""",
                                 context | {"spec": spec})
            else:
                check = {"decision": "REVISE", "actionable_fix": "Invalid fields in the visual specification"}
            record = {"context_sha256": key, "spec": spec, "review": check,
                      "passed": check.get("decision") == "PASS"}
            save(path, record)
            if record["passed"]:
                return spec
            context["previous_attempt"] = record
        raise ValueError("Visual spec did not pass the text check")

