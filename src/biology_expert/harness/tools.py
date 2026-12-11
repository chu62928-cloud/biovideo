"""Agent-visible tool contracts. Runtime services supply lesson-specific I/O."""
import json
import math
import re
from pathlib import Path
from jsonschema import validate

from ..flow_chain import LayoutConflict
from ..scene_plan import locked_layer_palette
from ..state import digest


PALETTE = ("#CBD5E1", "#94A3B8", "#334155", "#E2E8F0", "#1E293B", "#22C55E", "#F59E0B",
           "#E11D48", "#2588EB", "#A855F7", "#FDE047", "#67E8F9", "#FB7185", "#D8B4FE")
HEX_COLOR = re.compile(r"#[0-9a-fA-F]{6}")
COLOR_CONTRAST_ERROR = re.compile(r"must be distinct|rgb channel diff|colou?r (?:contrast|separation)", re.I)
COLOR_FIELD = re.compile(r"\bcolors\.([\w-]+)")
DRAFT_STRUCTURE_ERROR = re.compile(r"missing=|extra=|requires two fractions|\bexpected\b|\brequires?\b|\bmust be\b", re.I)
AUXILIARY_ROLES = {"connector", "auxiliary", "grid", "divider", "guide", "accent"}
PRIMARY_ROLES = {"reference", "output", "primary", "main"}
SCHEMA_ANCHOR_RULE = (
    "Use ONLY these exact keys and value types; do not invent extra keys. "
    "Submit them inside update_scene_spec.spec. The host binds archetype. "
    "Read state_windows and event_windows as tool feedback. Put timing values in the schema's own fields. "
)


HANDOFF_RULES = (
    "For a same-primitive cut use previous_scene_handoff. Start each carried state at its prior terminal value. "
    "To hold it, write [end, end] and use a full-span window [0.0, 1.0]. Continue new changes from end. "
    "Replay an earlier state only when this scene explicitly declares a reset or replay. "
    "Prefer reusing the approved colors and compatible scalar settings. "
)


DRAFT_TO_RENDER = (
    "Draft validated and saved (unrendered). Call render_and_check_l0 next to render and evaluate this draft; "
    "do not call update_scene_spec again before rendering."
)
DUPLICATE_UNRENDERED_DRAFT = (
    "This exact draft is already saved on disk and has NOT been rendered yet. "
    "Your next tool call MUST be render_and_check_l0."
)
TIME_ANCHOR_RULE = (
    "Use state_time_anchors as the timeline for this shot. Example specs demonstrate field types, not action timing. "
    "For an action that starts in a later state, set its *_window[0] to that state's start_frac. "
    "Use the intended completion boundary for *_window[1] and retain the initial pose until onset. "
)


def state_time_anchors(contract):
    duration = contract.get("duration")
    if type(duration) not in (int, float) or duration <= 0:
        return []
    return [
        {"state_id": state["state_id"], "start_s": state["start"], "end_s": state["end"],
         "start_frac": round(state["start"] / duration, 6),
         "end_frac": round(state["end"] / duration, 6)}
        for state in (contract.get("states") or contract.get("state_time_anchors") or [])
        if "state_id" in state and "start" in state and "end" in state
    ]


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


def _rgb_distance(left, right):
    return max(abs(a-b) for a,b in zip(left, right))


def _contrasting_colors(used):
    canvas = _rgb("#080D15")
    for color in PALETTE:
        rgb = _rgb(color)
        if _rgb_distance(rgb, canvas) >= 45 and all(_rgb_distance(rgb, other) >= 80 for other in used):
            yield color


def _locked_color_keys(colors, palette):
    if isinstance(palette, dict):
        names = set(palette)
        unnamed_rgb = {_rgb(value) for key, value in palette.items() if key not in colors}
    else:
        names, unnamed_rgb = set(), set()
        for row in palette:
            if isinstance(row, str):
                if row in colors:
                    names.add(row)
                else:
                    unnamed_rgb.add(_rgb(row))
            elif isinstance(row, dict):
                key = row.get("key", row.get("entity_name"))
                if isinstance(key, str) and key in colors:
                    names.add(key)
                else:
                    unnamed_rgb.add(_rgb(row.get("color")))
    unnamed_rgb.discard(None)
    return {key for key, value in colors.items() if key in names or _rgb(value) in unnamed_rgb}


def _repair_palette(colors, error, palette):
    rgb_values = {key: rgb for key, value in colors.items() if (rgb := _rgb(value)) is not None}
    conflict_keys = set()
    for line in str(error).splitlines():
        if COLOR_CONTRAST_ERROR.search(line):
            conflict_keys.update(COLOR_FIELD.findall(line))
    if not conflict_keys:
        for left, left_rgb in rgb_values.items():
            conflict_keys.update(key for key, rgb in rgb_values.items()
                                 if left != key and _rgb_distance(left_rgb, rgb) < 65)

    locked = _locked_color_keys(colors, palette)
    auxiliary, unlocked = [], []
    for key in sorted((conflict_keys & rgb_values.keys()) - locked):
        role = set(re.split(r"[_-]", key.casefold()))
        if role & AUXILIARY_ROLES:
            auxiliary.append(key)
        elif locked and not role & PRIMARY_ROLES:
            unlocked.append(key)
    for key in auxiliary + unlocked:
        used = [rgb for other, rgb in rgb_values.items() if other != key]
        replacement = next(_contrasting_colors(used), None)
        if replacement and replacement != colors[key]:
            return key, replacement
    return None


def validate_draft(plugin, ir, *, locked_palette=(), auto_adjusted_colors=None):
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
    original = ir
    adjustments = {}
    first_error = last_error = None
    for attempt in range(3):
        try:
            validated = plugin.validate(ir)
        except ValueError as error:
            last_error = error
            if first_error is None:
                first_error = error
            colors = ir.get("colors")
            if attempt == 2 or not isinstance(colors, dict) or not COLOR_CONTRAST_ERROR.search(str(error)):
                break
            repair = _repair_palette(colors, error, locked_palette)
            if repair is None:
                break
            key, replacement = repair
            adjustments[key] = {"from":original["colors"][key], "to":replacement}
            ir = ir | {"colors": colors | {key:replacement}}
        else:
            if auto_adjusted_colors is not None:
                auto_adjusted_colors.update(adjustments)
            return validated

    message = str(first_error)
    if first_error is not last_error and str(last_error) != message:
        message += "\nValidation after the auxiliary color adjustment also reported:\n" + str(last_error)
    colors = original.get("colors")
    if isinstance(colors, dict) and COLOR_CONTRAST_ERROR.search(message):
        used = [rgb for value in colors.values() if (rgb := _rgb(value)) is not None]
        if used:
            options = list(_contrasting_colors(used))[:3]
            if options:
                message += ("\nSuggested high-contrast replacement hex values "
                            f"(RGB diff >= 80 against current colors): {json.dumps(options)}")
    if DRAFT_STRUCTURE_ERROR.search(message):
        anchor = plugin.draft_schema() if hasattr(plugin, "draft_schema") else None
        if anchor is not None:
            message += ("\nAllowed top-level spec keys: " + json.dumps(anchor["allowed_top_level_keys"])
                        + "\nExample spec (JSON): " + anchor["example_spec_json"])
    if message == str(first_error):
        raise first_error
    raise ValueError(message) from first_error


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
RESULTS["update_scene_spec"]["properties"].update(
    auto_adjusted_colors={"type":"object","additionalProperties":schema(**{"from":TEXT,"to":TEXT})},
    message=TEXT, next_tool={"const":"render_and_check_l0"}, draft_already_saved={"type":"boolean"},
)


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
        if json.loads(self.ledger.scene(sid)[column]) == value:
            return False
        self.ledger.db.execute(f"""UPDATE scenes SET {column}=?,status='NEEDS_PRODUCE',
            active_candidate_id=NULL,approved_candidate_id=NULL,updated_at=unixepoch() WHERE scene_id=?""",(encoded,sid))
        return True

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
        full_contract = json.loads(self.ledger.scene(sid)["contract"])
        palette = full_contract.get("locked_layer_palette")
        if palette is None:
            guide = full_contract.get("entity_style_guide", [])
            palette = locked_layer_palette(full_contract, guide)
        adjusted = {}
        valid = validate_draft(plugin, {k:v for k,v in spec.items() if k not in stripped},
                               locked_palette=palette, auto_adjusted_colors=adjusted)
        draft = {"archetype":archetype,"spec":valid}
        changed = self._draft_change(sid,"draft",draft)
        fp = self.runner.fingerprint(sid)
        rejected = self.ledger.is_rejected_fingerprint(sid,fp)
        rendered = self.ledger.db.execute(
            "SELECT 1 FROM candidates WHERE scene_id=? AND candidate_fingerprint=? LIMIT 1", (sid,fp)).fetchone()
        render_hint = {}
        if not rejected and not rendered:
            render_hint = {"next_tool":"render_and_check_l0","draft_already_saved":not changed,
                           "message":DRAFT_TO_RENDER if changed else DUPLICATE_UNRENDERED_DRAFT}
        state_windows = [{k: state[k] for k in ("state_id","start_frac","end_frac")}
                         for state in state_time_anchors(full_contract)]
        event_windows = []
        for group in ("transitions","edges","phases","node_events","label_events","flow_cue"):
            rows = draft["spec"].get(group) or []
            if isinstance(rows,dict):
                rows = [rows]
            for index,row in enumerate(rows):
                event_windows.append({"event":f"{group}[{index}]"} | {
                    k:row[k] for k in ("id","from","to","node_id","target_id","start_frac","end_frac") if k in row})
        return {"ok":True,"candidate_fingerprint":fp,"previously_rejected":rejected,
                "state_windows":state_windows,"event_windows":event_windows,"stripped_envelope_keys":stripped} | (
                    {"auto_adjusted_colors":adjusted} if adjusted else {}) | render_hint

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
