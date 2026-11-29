"""Compile independent initial-frame and motion specifications."""
import re

from .scene_plan import scene_context
from .state import digest
from .v6_state import load, save

CLEAN_VISUAL = "Clean 3D biomedical scientific illustration on a pure dark background."
FIELDS = ("entity_morphology", "single_motion_action", "camera_and_lighting",
          "negative_constraints", "no_text_constraint")
VESSEL_FRAME = (
    "Clean 3D biomedical scientific illustration on a pure dark background: one continuous smooth "
    "semi-transparent pale-red glass-like horizontal blood vessel spans the entire frame left to right. "
    "Its upper and lower walls gently taper into a narrow central waist like an hourglass tunnel. "
    "Within the wider left lumen is one smooth red biconcave erythrocyte with a plump rounded rim "
    "and a shallow central dimple. Orthographic side view, even studio lighting, central framing."
)
VESSEL_MOTION = (
    "Locked orthographic side view. The same single red blood cell gently advances rightward inside "
    "the smooth continuous translucent vessel. The wall stays fixed and both sides remain connected. "
    "The disc visibly folds into a soft U shape while squeezing through the narrow middle. "
    "It unfolds within the wider right lumen and holds a wide red biconcave disc in oblique frontal view, "
    "its shallow central depression and thick continuous rim clear throughout the final second. "
    "The cell remains wholly inside the translucent walls. Clean pictorial scientific animation."
)
NEGATIVE_VESSEL = ("broken vessel, detached cylinders, severed tube ends, gaps, hexagonal mesh, "
                   "grid overlay, spectrin lattice, cell outside vessel, sphere, ball, nucleus")
NEGATIVE_TEXT = "text, labels, arrows, numbers, watermark"
DISALLOWED_INITIAL = re.compile(r"\b(cutaway|severed|detached|gaps?|lattice|mesh|spectrin)\b", re.I)
NEGATED = re.compile(r"\b(no|not|without|avoid|never|don't|cannot|mustn't|forbid|exclude)\b", re.I)


def is_red_cell_in_vessel(scene):
    text = str(scene.get("observable_contract", {})).casefold()
    return any(word in text for word in ("vessel", "capillary", "lumen")) and any(
        word in text for word in ("red cell", "red blood cell", "erythrocyte", "biconcave")
    )


def positive_fragment(text):
    fragments = re.split(r"[.!?;\n]+", text)
    return ". ".join(f.strip() for f in fragments if f.strip() and not NEGATED.search(f))


def visual_prompt(spec, moving, scene=None):
    if is_red_cell_in_vessel(scene or {}):
        if not moving:
            return VESSEL_FRAME
        correction = positive_fragment(spec.get("repair_positive_action", ""))
        if correction and not DISALLOWED_INITIAL.search(correction):
            return VESSEL_MOTION + " " + correction
        return VESSEL_MOTION
    description = positive_fragment(spec["entity_morphology"])
    camera = positive_fragment(spec["camera_and_lighting"])
    action = positive_fragment(spec["single_motion_action"]) if moving else "Show only the required initial state."
    return " ".join(part for part in (CLEAN_VISUAL, description, action, camera) if part)


def negative_prompt(spec, scene):
    clauses = [NEGATIVE_VESSEL] if is_red_cell_in_vessel(scene) else []
    clauses += [NEGATIVE_TEXT] + [re.sub(r"^(?:no|avoid|without)\s+", "", text, flags=re.I)
                                  for text in spec.get("negative_constraints", [])]
    return ", ".join(dict.fromkeys(clauses))[:500]


def normalized_spec_hash(spec):
    def normalize(value):
        if isinstance(value, str):
            return " ".join(value.casefold().split())
        if isinstance(value, list):
            return [normalize(item) for item in value]
        if isinstance(value, dict):
            return {key: normalize(item) for key, item in value.items()}
        return value
    return digest(normalize(spec))


PREFLIGHT_TEMPLATES = {
    "initial": """INITIAL FRAME REVIEW. Return JSON {decision:PASS|REVISE,actionable_fix}.
Inspect only static composition, initial morphology, visible spatial containment and
connectivity, and absence of embedded text. Ignore motion, final state and duration.
Assess the actual positive image prompt and its separately supplied exclusions.""",
    "motion": """MOTION SEQUENCE REVIEW. Return JSON {decision:PASS|REVISE,actionable_fix}.
Assess the physical plausibility of one continuous action, its observable progression
from the declared starting pose to the intended endpoint, and preservation of required
terminal morphology and spatial relationships. Movement and the final state are
required here. Never reject because motion or end-state language is present. Use
the actual positive video prompt and identify a specific physical or scientific defect.""",
}

class VisualSpecCompiler:
    def __init__(self, ask):
        self.ask = ask

    def compile(self, folder, scene, facts, defect=None, *, phase="motion"):
        if phase not in {"initial", "motion"}:
            raise ValueError("Unknown visual preflight phase")
        folder.mkdir(parents=True, exist_ok=True)
        context = scene_context(scene, facts) | {"repair_feedback": defect, "phase": phase}
        key = digest(context)
        seen = set()
        best = None
        for attempt in range(2):
            name = f"visual_spec_{phase}_{attempt + 1}.json" if phase == "initial" else f"visual_spec_{attempt + 1}.json"
            path = folder / name
            record = load(path)
            if record is None:
                proposal = self.ask("visual_spec", """Return JSON with entity_morphology,
single_motion_action, camera_and_lighting, negative_constraints (array of strings)
and no_text_constraint (true). Put only positive descriptions in the first three
fields, put exclusions only in negative_constraints. For initial phase describe
static containment, morphology and framing only. For motion describe one coherent
action and its final state. Repair feedback may contain guesses or conflicting
proposals; retain the factual defect and follow the current scene contract.""", context)
                valid = (all(isinstance(proposal.get(field), str) and proposal[field].strip()
                             for field in FIELDS[:3])
                         and proposal.get("no_text_constraint") is True
                         and isinstance(proposal.get("negative_constraints"), list)
                         and all(isinstance(x, str) and x.strip() for x in proposal["negative_constraints"]))
                spec = {field: proposal.get(field) for field in FIELDS}
                if valid and defect and phase == "motion":
                    spec["repair_positive_action"] = spec["single_motion_action"]
                candidate_hash = normalized_spec_hash(spec)
                repeated = candidate_hash in seen
                if not valid:
                    review = {"decision": "REVISE", "actionable_fix": "Invalid structured specification"}
                elif repeated:
                    review = {"decision": "REVISE", "actionable_fix": "Normalized specification repeated"}
                else:
                    rendered_prompt = visual_prompt(spec, phase == "motion", scene)
                    review = self.ask("visual_preflight", PREFLIGHT_TEMPLATES[phase],
                                      context | {"spec": spec, "actual_positive_prompt": rendered_prompt})
                record = {"context_sha256": key, "spec": spec, "review": review, "valid": valid,
                          "phase": phase, "spec_sha256": candidate_hash, "duplicate": repeated,
                          "passed": review.get("decision") == "PASS"}
                save(path, record)
            if record["context_sha256"] != key:
                raise ValueError("Visual spec context changed")
            if record.get("valid"):
                current = record["spec"]
                if best is None or len(str(current)) > len(str(best)):
                    best = current
            if record["passed"]:
                return record["spec"]
            if record["duplicate"] or record["spec_sha256"] in seen:
                break
            seen.add(record["spec_sha256"])
            context["previous_attempt"] = record
        if best is None:
            raise ValueError("No valid structured visual specification")
        save(folder / f"preflight_{phase}_limit.json",
             {"status": "ADVISORY_LIMIT_REACHED", "spec_sha256": normalized_spec_hash(best),
              "requires_image_or_video_review": True})
        return best
