"""Compile independent initial-frame and motion specifications."""
import re

from .scene_plan import scene_context
from .state import digest
from .v6_state import load, save

CLEAN_VISUAL = "Clean 3D biomedical scientific illustration."
FIELDS = ("entity_morphology", "single_motion_action", "camera_and_lighting",
          "negative_constraints", "no_text_constraint")
NEGATIVE_TEXT = "text, labels, arrows, numbers, watermark"
NEGATED = re.compile(r"\b(no|not|without|avoid|never|don't|cannot|mustn't|forbid|exclude)\b", re.I)


def positive_fragment(text):
    fragments = re.split(r"[.!?;\n]+", text)
    return ". ".join(f.strip() for f in fragments if f.strip() and not NEGATED.search(f))


def camera_without_backdrop(camera):
    parts = []
    for sentence in re.split(r"[.\n]+", camera):
        if not re.search(r"\b(?:background|backdrop)\b", sentence, re.I):
            parts.append(sentence.strip())
            continue
        before, _, after = re.split(r"(\b(?:background|backdrop)\b)", sentence, maxsplit=1, flags=re.I)
        view = re.split(r"\s+(?:on|against|with|over)\s+", before, maxsplit=1, flags=re.I)
        if len(view) > 1:
            parts.append(view[0].strip(" ,"))
        elif "," in before:
            prefix = before.rsplit(",", 1)[0].strip()
            if re.search(r"\b(?:camera|view|lighting|light|angle|focus|lens|framing|shot)\b", prefix, re.I):
                parts.append(prefix)
        if "," in after:
            parts.append(after.split(",", 1)[1].strip())
    return ". ".join(filter(None, parts))


def visual_prompt(spec, moving, scene=None):
    description = positive_fragment(spec["entity_morphology"])
    camera = positive_fragment(spec["camera_and_lighting"])
    action = positive_fragment(spec["single_motion_action"]) if moving else ""
    camera = camera_without_backdrop(camera)
    camera = ". ".join(filter(None, (camera, "Pure dark scientific studio background")))
    return " ".join(part for part in (CLEAN_VISUAL, description, action, camera) if part)


def negative_prompt(spec, scene):
    clauses = [NEGATIVE_TEXT] + [re.sub(r"^(?:no|avoid|without)\s+", "", text, flags=re.I)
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
Assess only the model-authored spec fields and exclusions. The positive excerpt
contains only model-authored fields. The wrapper supplies a fixed dark backdrop.""",
    "motion": """MOTION SEQUENCE REVIEW. Return JSON {decision:PASS|REVISE,actionable_fix}.
Assess the physical plausibility of one continuous action, its observable progression
from the declared starting pose to the intended endpoint, and preservation of required
terminal morphology and spatial relationships. Movement and the final state are
required here. Never reject because motion or end-state language is present. Use
the model-authored spec fields and identify a specific physical or scientific defect.""",
}

SUBJECT_SCOPE = """Depict only subjects declared in this shot's observable_contract
or scoped entity_style_guide. For natural macro motion omit undeclared microscopic
insets, cellular diagrams and abstract force arrows. Where discrete particles are
required, use moderate counts, sparse readable spacing and ample clean dark negative
space. Keep camera_and_lighting consistent with a pure dark scientific studio backdrop."""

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
fields, put exclusions only in negative_constraints. Honor the task entity style
guide (geometry and palette) and the exact state time anchors. For initial phase
omit single_motion_action or return an empty string. Describe static containment,
morphology and framing only in a concise visual
description. For an enclosed subject positively describe the enclosing structure as
continuous and the subject entirely inside it. Use no negatives in the description.
For motion describe one coherent action, the physical transition, and final state;
preserve the declared boundary/shape relationships and relative timing across states.
In a five or six second shot center on one directional change, not opposed actions. Repair feedback may contain guesses or conflicting
proposals; retain the factual defect and follow the current scene contract.""" + "\n" + SUBJECT_SCOPE, context)
                action = proposal.get("single_motion_action", "")
                valid = (all(isinstance(proposal.get(field), str) and proposal[field].strip()
                             for field in ("entity_morphology", "camera_and_lighting"))
                         and isinstance(action, str) and (phase == "initial" or bool(action.strip()))
                         and proposal.get("no_text_constraint") is True
                         and isinstance(proposal.get("negative_constraints"), list)
                         and all(isinstance(x, str) and x.strip() for x in proposal["negative_constraints"]))
                spec = {field: proposal.get(field) for field in FIELDS} | {"single_motion_action": action}
                if valid and defect and phase == "motion":
                    spec["repair_positive_action"] = spec["single_motion_action"]
                candidate_hash = normalized_spec_hash(spec)
                repeated = candidate_hash in seen
                if not valid:
                    review = {"decision": "REVISE", "actionable_fix": "Invalid structured specification"}
                elif repeated:
                    review = {"decision": "REVISE", "actionable_fix": "Normalized specification repeated"}
                else:
                    review = self.ask("visual_preflight", PREFLIGHT_TEMPLATES[phase] + "\n" + SUBJECT_SCOPE,
                                      context | {"spec": spec, "actual_positive_prompt": ". ".join(filter(None, (
                                          positive_fragment(spec["entity_morphology"]),
                                          positive_fragment(spec["single_motion_action"]) if phase == "motion" else "",
                                          positive_fragment(spec["camera_and_lighting"]),
                                      )))})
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
