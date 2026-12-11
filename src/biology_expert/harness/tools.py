"""Agent-visible tool contracts. Runtime services supply lesson-specific I/O."""
import json
import math
import re
from pathlib import Path
from jsonschema import validate

from ..flow_chain import LayoutConflict
from ..state import digest
from ..v6_state import load


PALETTE = ("#CBD5E1", "#94A3B8", "#334155", "#2588EB", "#22C55E", "#F59E0B",
           "#E11D48", "#A855F7", "#FDE047", "#67E8F9", "#FB7185", "#D8B4FE")
HEX_COLOR = re.compile(r"#[0-9a-fA-F]{6}")
COLOR_CONTRAST_ERROR = re.compile(r"must be distinct|rgb channel diff|colou?r (?:contrast|separation)", re.I)

HANDOFF_RULES = (
    "For a same-primitive cut use previous_scene_handoff. Start each carried state at its prior terminal value. "
    "To hold it, write [end, end] and use a full-span window [0.0, 1.0]. Continue new changes from end. "
    "Replay an earlier state only when this scene explicitly declares a reset or replay. "
    "Prefer reusing the approved colors and compatible scalar settings. "
)


def _numeric_pair(value):
    return (isinstance(value, list) and len(value) == 2
            and all(type(item) is int or (type(item) is float and math.isfinite(item)) for item in value))


def previous_scene_handoff(state, compiled_plugins):
    previous = state.get("previous_scene_closing_state")
    archetype = state["contract"].get("archetype")
    if not previous or previous["archetype"] != archetype or archetype not in compiled_plugins:
        return {}
    spec = previous["approved_spec"]
    return {
        "previous_scene_handoff": {
            "scene_id": previous["scene_id"],
            "archetype": archetype,
            "colors": spec.get("colors", {}),
            "terminal_values": {key: value[1] for key, value in spec.items()
                                if not key.endswith("_window") and _numeric_pair(value)},
            "scalar_controls": {key: value for key, value in spec.items()
                                if key != "archetype" and type(value) in (str, int, float, bool)},
        }
    }


def _rgb(value):
    if isinstance(value, str) and HEX_COLOR.fullmatch(value):
        return tuple(bytes.fromhex(value[1:]))
    return None


def validate_draft(plugin, ir):
    errors = []
    for key, initial_and_final in ir.items():
        if key.endswith("_window") or not _numeric_pair(initial_and_final):
            continue
        window = ir.get(f"{key}_window")
        if _numeric_pair(window) and window[0] > .05 and abs(initial_and_final[1] - initial_and_final[0]) < 1e-6:
            errors.append(
                f"{key}={initial_and_final} is static and contradicts delayed {key}_window={window}; "
                f"use a changing range such as [0.0, 1.0] to animate at {window[0]}, "
                f"or set {key}_window=[0.0, 1.0] if holding a static state from t=0."
            )
    if errors:
        raise ValueError("\n".join(errors))
    try:
        return plugin.validate(ir)
    except ValueError as error:
        colors = ir.get("colors")
        if not isinstance(colors, dict) or not COLOR_CONTRAST_ERROR.search(str(error)):
            raise
        used = [rgb for value in colors.values() if (rgb := _rgb(value)) is not None]
        if not used:
            raise
        options = []
        for color in PALETTE:
            rgb = _rgb(color)
            if all(max(abs(a-b) for a, b in zip(rgb, other)) >= 80 for other in used):
                options.append(color)
        if not options:
            raise
        raise ValueError(f"{error}\nSuggested high-contrast replacement hex values "
                         f"(RGB diff >= 80 against current colors): {json.dumps(options[:3])}") from error


def schema(**fields):
    return {"type":"object","properties":fields,"required":list(fields),"additionalProperties":False}


ENVELOPE_KEYS = {
    "states", "captions", "entity_style_guide", "diagram_labels", "duration",
    "forbidden_errors", "presentation", "modality_route", "view_mode", "visual_scale",
    "title", "design", "route_reason", "observable_contract", "continuity_from_previous",
}

TEXT = {"type":"string","minLength":1}
SCENE = schema(scene_id=TEXT)
PARAMETERS = {
    "inspect_scene_state": SCENE,
    "manage_sprite": schema(entity_id=TEXT,mode={"enum":["fetch","regenerate_t2i"]},reject_reason={"type":"string"}),
    "update_scene_spec": schema(scene_id=TEXT,archetype=TEXT,spec={"type":"object"}),
    "render_and_check_l0": SCENE,
    "request_l1_review": SCENE,
    "escalate_to_director": schema(scene_id=TEXT,reason=TEXT,conflicting_requirements={"type":"array","items":TEXT}),
    "declare_gap_and_stop": schema(scene_id=TEXT,missing_capability=TEXT,evidence=TEXT),
}
PARAMETERS["manage_sprite"]["required"].remove("reject_reason")


RESULTS = {
    "inspect_scene_state": {"type":"object","required":["contract","draft","sprites","candidate","rejected","budget"]},
    "manage_sprite": schema(ok={"const":True},sprite_sha256=TEXT),
    "update_scene_spec": schema(ok={"const":True},candidate_fingerprint=TEXT,previously_rejected={"type":"boolean"},
                                state_windows={"type":"array"},event_windows={"type":"array"},
                                stripped_envelope_keys={"type":"array","items":TEXT}),
    "render_and_check_l0": schema(ok={"type":"boolean"},candidate_id=TEXT,report={"type":"object"},ready_for_l1={"type":"boolean"}),
    "request_l1_review": {"type":"object","required":["ok","verdict"],"properties":{
        "ok":{"const":True},"verdict":{"enum":["PASS","REVISE","SERVICE_INTERRUPTED"]},"report":{"type":"object"}},
        "additionalProperties":False},
    "escalate_to_director": schema(ok={"const":True},contract={"type":"object"}),
    "declare_gap_and_stop": schema(ok={"const":True}),
}


class SceneTools:
    schemas = {name: {"parameters":params, "returns":{"anyOf":[RESULTS[name],schema(ok={"const":False},error=TEXT)]}}
               for name,params in PARAMETERS.items()}

    def __init__(self,runner):
        self.runner = runner
        self.ledger = runner.ledger

    def execute(self,sid,name,args):
        result = getattr(self,name)(sid,**{k:v for k,v in args.items() if k!="scene_id"})
        validate(result,self.schemas[name]["returns"])
        return result

    def inspect_scene_state(self,sid):
        state = self.runner.inspect(sid)
        return state | previous_scene_handoff(state, self.runner.registry.compiled_plugins()) | {"approved_archetype":state["contract"].get("archetype"), "has_saved_draft":bool(state["draft"])}

    def manage_sprite(self,sid,entity_id,mode,reject_reason=""):
        state = self.runner.inspect(sid,full=True)
        nodes = state.get("draft",{}).get("spec",{}).get("nodes",[])
        token = entity_id.strip().casefold()
        matches = [n for n in nodes if n["id"].strip().casefold()==token]
        if not matches:
            matches = [n for n in nodes if n["entity_name"].strip().casefold()==token]
        if nodes and len(matches)!=1:
            raise ValueError(f"Unknown or ambiguous draft entity {entity_id!r}; valid entities are {[n['id'] for n in nodes]}")
        if matches:
            entity_id = matches[0]["id"]
        asset = self.runner.services.sprite(state,entity_id,mode,reject_reason)
        path = Path(asset["path"])
        sha = digest(path)
        old = state["sprites"].get(entity_id,{})
        if mode=="regenerate_t2i" and sha==old.get("sha256"):
            return {"ok":False,"error":"UNCHANGED_SPRITE"}
        sprites = state["sprites"] | {entity_id:asset | {"sha256":sha}}
        self._draft_change(sid,"sprites",sprites)
        return {"ok":True,"sprite_sha256":sha}

    def _draft_change(self,sid,column,value):
        assert column in {"draft","sprites"}
        encoded = json.dumps(value,sort_keys=True)
        if json.loads(self.ledger.scene(sid)[column]) != value:
            self.ledger.db.execute(f"""UPDATE scenes SET {column}=?,status='NEEDS_PRODUCE',
                active_candidate_id=NULL,approved_candidate_id=NULL,updated_at=unixepoch() WHERE scene_id=?""",(encoded,sid))

    def update_scene_spec(self,sid,archetype,spec):
        plugin = self.runner.registry.plugins[archetype]
        state = self.runner.inspect(sid)
        contract = state["contract"]
        previous = state.get("previous_scene_closing_state") or {}
        if archetype == "hinge_valve_aperture" and previous.get("archetype") == archetype:
            expected_mode = previous["approved_spec"]["mechanism_mode"]
            if spec.get("mechanism_mode") != expected_mode:
                raise ValueError(f"Adjacent mechanism shots must preserve mechanism_mode={expected_mode}")
        declared = contract.get("archetype")
        if declared and declared != archetype:
            raise ValueError("Use the archetype approved in the storyboard")
        if declared:
            if spec.get("archetype", archetype) != archetype:
                raise ValueError("Conflicting archetypes in tool arguments and spec")
            spec = spec | {"archetype": archetype}
        stripped = sorted((spec.keys() & ENVELOPE_KEYS) - plugin.allowed_fields) if plugin.allowed_fields is not None else []
        draft = {"archetype":archetype,"spec":validate_draft(plugin, {k:v for k,v in spec.items() if k not in stripped})}
        self._draft_change(sid,"draft",draft)
        fp = self.runner.fingerprint(sid)
        state_windows = [{k:state[k] for k in ("state_id","start_frac","end_frac") if k in state}
                         for state in contract.get("states",[])]
        event_windows = []
        for group in ("transitions","edges","phases","node_events","label_events","flow_cue"):
            rows = draft["spec"].get(group) or []
            if isinstance(rows,dict):
                rows = [rows]
            for index,row in enumerate(rows):
                event_windows.append({"event":f"{group}[{index}]"} | {
                    k:row[k] for k in ("id","from","to","node_id","target_id","start_frac","end_frac") if k in row})
        return {"ok":True,"candidate_fingerprint":fp,"previously_rejected":self.ledger.is_rejected_fingerprint(sid,fp),
                "state_windows":state_windows,"event_windows":event_windows,"stripped_envelope_keys":stripped}

    def render_and_check_l0(self,sid):
        fp = self.runner.fingerprint(sid)
        if self.ledger.is_rejected_fingerprint(sid,fp):
            return {"ok":False,"error":"NO_OP_IDENTICAL_TO_REJECTED_CANDIDATE"}
        current = self.ledger.candidate(sid)
        if current.get("candidate_fingerprint")==fp and self.runner.intact(current):
            return {"ok":bool(current["l0_passed"]),"candidate_id":current["candidate_id"],
                    "ready_for_l1":bool(current["l0_passed"]) and current["l1_verdict"] not in ("PASS","REVISE"),
                    "report":json.loads(current["l0_report_json"])}
        state = self.runner.inspect(sid,full=True)
        draft = state["draft"]
        if not draft or "archetype" not in draft:
            declared = state["contract"].get("archetype")
            return {"ok":False,"error":f"NO_DRAFT_SAVED: call update_scene_spec first for archetype {declared!r}."}
        plugin = self.runner.registry.plugins[draft["archetype"]]
        folder = self.ledger.root/"harness_candidates"/digest([sid,fp])
        folder.mkdir(parents=True,exist_ok=True)
        try:
            code = plugin.compile(draft["spec"],state["contract"],folder,self.runner.services.context(state))
        except LayoutConflict as error:
            return {"ok":False,"error":f"LAYOUT_CONFLICT: {error.details}. Shorten the overflowing label text via update_scene_spec and retry."}
        video,report = self.runner.services.render(code,state,folder,plugin)
        cid = self.ledger.bind(sid,fp,Path(video),report)
        return {"ok":bool(report.get("passed")),"candidate_id":cid,"ready_for_l1":bool(report.get("passed")),"report":report}

    def request_l1_review(self,sid):
        candidate = self.ledger.candidate(sid)
        if not candidate.get("l0_passed") or not self.runner.intact(candidate):
            return {"ok":False,"error":"L0_OR_ARTIFACT_REQUIRED"}
        if candidate.get("l1_verdict") in {"PASS","REVISE"}:
            return {"ok":True,"verdict":candidate["l1_verdict"]}
        prior=self.ledger.db.execute("""SELECT verdict,payload_json FROM reviews
            WHERE scene_id=? AND storyboard_scene_sha256=? AND video_sha256=?
            AND review_stage='l1' AND verdict IN ('PASS','REVISE')""",
            (sid,candidate["storyboard_scene_sha256"],candidate["video_sha256"])).fetchone()
        if prior:
            return self.runner.ingest_review_result(sid,candidate["video_sha256"],"l1",
                                                  prior["verdict"],json.loads(prior["payload_json"]))
        try:
            report = self.runner.services.review(self.runner.inspect(sid,full=True),candidate)
        except (ConnectionError,TimeoutError) as error:
            report = {"verdict":"SERVICE_INTERRUPTED","reason":str(error)}
        return self.runner.ingest_review_result(sid,candidate["video_sha256"],"l1",report["verdict"],report)

    def escalate_to_director(self,sid,reason,conflicting_requirements):
        scene = self.runner.services.revise(self.runner.inspect(sid,full=True),reason,conflicting_requirements,
                                            self.runner.registry.capability_manifest())
        if scene.get("scene_id")!=sid:
            raise ValueError("Director changed scene identity")
        self.runner.replace_scene(scene)
        return {"ok":True,"contract":scene}

    def declare_gap_and_stop(self,sid,missing_capability,evidence):
        self.runner.stop(sid,json.dumps({"missing_capability":missing_capability,"evidence":evidence}),"CAPABILITY_GAP")
        return {"ok":True}
