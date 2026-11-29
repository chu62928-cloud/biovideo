"""Compile and preflight text before any generative media request."""
from .scene_plan import scene_context
from .state import digest
from .v6_state import load, save

CLEAN_VISUAL = ("NO text, NO labels, NO arrows, NO watermarks, "
                "clean 3D biomedical scientific illustration on pure dark background")
FIELDS = ("entity_morphology", "single_motion_action", "camera_and_lighting",
          "negative_constraints", "no_text_constraint")


def visual_prompt(spec, moving):
    action = spec["single_motion_action"] if moving else "Show only the required initial state."
    return " ".join((
        spec["entity_morphology"], action, spec["camera_and_lighting"],
        "Avoid: " + "; ".join(spec["negative_constraints"]) + ".", CLEAN_VISUAL,
    ))


class VisualSpecCompiler:
    def __init__(self, ask):
        self.ask = ask

    def compile(self, folder, scene, facts, defect=None):
        folder.mkdir(parents=True, exist_ok=True)
        context = scene_context(scene, facts) | {"repair_feedback": defect}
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
inside the central 80 percent. Use English image and video prompts.""", context)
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

