"""Offline authoring, verification and lifecycle governance for raster primitives."""
from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import tempfile

from filelock import FileLock

from .archetypes import ArchetypeRegistry
from .conformance import conformance_passed
from .evolution_gate import HOST_PRELUDE_CODE, HOST_PRELUDE_SYMBOLS
from .primitive_module import assemble_primitive_module, normalize_manifest, read_primitive_metadata
from .evolved_runtime import DEFAULT_PRIMITIVES, SandboxError, sandbox_call

DEFAULT_MANIFEST = {"version":1,"max_core_plugins":8,"primitives":[]}
BIOLOGY = {"dna","rna","mrna","trna","rrna","helix","replication","transcription","pollen","bee","stigma",
           "polymerase","helicase","nucleotide","chromosome","gene","protein","ribosome"}
GAP_MODES = {"CAPABILITY_GAP","LAYOUT_CONFLICT","L1_UNEXPRESSIBLE"}


@dataclass(frozen=True)
class GapTicket:
    trigger_topic: str
    failure_mode: str
    existing_plugin_attempted: str | None
    missing_topology: str
    required_invariants: tuple[str,...]
    banned_topic_tokens: tuple[str,...]


def _read(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else default


def _manifest(directory):
    return _read(directory/"registry_manifest.json",DEFAULT_MANIFEST | {"primitives":[]})


def _atomic(path, content):
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as stream:
        stream.write(content)
    Path(stream.name).replace(path)


def _save_manifest(directory, data):
    _atomic(directory/"registry_manifest.json",(json.dumps(data,ensure_ascii=False,indent=2)+"\n").encode())


def _run_artifacts(root):
    board = _read(root/"storyboard.json",{})
    task = _read(root/"task.json",{})
    errors, scenes = [], []
    database = root/"harness_state.sqlite"
    if database.is_file():
        with sqlite3.connect(database.resolve().as_uri()+"?mode=ro",uri=True) as db:
            db.row_factory = sqlite3.Row
            scenes = [dict(r) for r in db.execute("SELECT scene_id,status,reason FROM scenes")]
            errors = [row["error"] for (raw,) in db.execute("SELECT result_json FROM tool_invocations")
                      if (row:=json.loads(raw or "{}")).get("error")]
    return {"task":task,"storyboard":board,"scenes":scenes,"tool_errors":errors,
            "result":_read(root/"result.json",{})}


def extract_gap_ticket(path, *, topic=None):
    path = Path(path)
    data = _run_artifacts(path) if path.is_dir() else _read(path,{})
    if isinstance(data.get("topics"),dict):
        topics = data["topics"]
        if topic is None and len(topics) != 1:
            raise ValueError("Select one diagnostic entry with --topic")
        data = topics[topic or next(iter(topics))]
    board = data.get("storyboard") or {}
    shots = board.get("scenes",[])
    statuses = data.get("scenes",[])
    errors = data.get("tool_errors",[])
    if any(row.get("status")=="CAPABILITY_GAP" for row in statuses) or data.get("release_status")=="CAPABILITY_GAP":
        mode = "CAPABILITY_GAP"
    elif any("LAYOUT_CONFLICT" in row for row in errors):
        mode = "LAYOUT_CONFLICT"
    elif data.get("failure_mode") in GAP_MODES:
        mode = data["failure_mode"]
    elif any(c.get("l1_verdict") == "REVISE" for shot in statuses for c in shot.get("candidates",[])):
        mode = "L1_UNEXPRESSIBLE"
    else:
        raise ValueError("Diagnostics contain no supported failure evidence")
    invariants = tuple(dict.fromkeys(str(s.get("observable_contract",{}).get(k,"")) for s in shots
                                    for k in ("initial_state","visible_action","end_state")
                                    if s.get("observable_contract",{}).get(k)))
    trigger = data.get("task",{}).get("request") or data.get("trigger_topic") or topic or path.stem
    observed = [s.get("archetype") for s in shots] or [s.get("archetype",s.get("mode")) for s in statuses]
    text = " ".join([str(trigger),*invariants])
    # Preserve identifiers grounded in the diagnostic, and prohibit common molecular nouns across topics.
    symbols = {x.lower() for x in re.findall(r"\b[A-Z][A-Z0-9]{1,9}\b",text)}
    bans = tuple(sorted(BIOLOGY | symbols | set(data.get("banned_topic_tokens",[]))))
    missing = data.get("missing_topology") or "\n".join(invariants) or "\n".join(
        str(s.get("reason") or "") for s in statuses) or "\n".join(errors)
    return GapTicket(str(trigger),mode,next((x for x in observed if isinstance(x,str)),None),
                     str(missing)[:5000],invariants,bans)


def check_redundancy(ticket, registry, ask, *, max_core_plugins=8, replacing=None):
    available = {name: row["summary"] for name,row in registry.capability_manifest().items() if name != replacing}
    decision = ask("primitive_match",
                   "Assess topology only. Return JSON {decision:CREATE_NEW|EXTEND_EXISTING,closest,reason}. "
                   "Existing primitives must express all required visible relationships to qualify. "
                   "A chain of rigid labeled nodes does not itself depict changing pairwise alignment or local separation.",
                   {"ticket":asdict(ticket),"installed":available})
    if (not isinstance(decision,dict) or decision.get("decision") not in ("CREATE_NEW","EXTEND_EXISTING")
            or decision.get("closest") not in available):
        raise ValueError("Primitive matching requires a valid decision and installed closest primitive")
    return decision | {"merge_review":len(registry.plugin_names()) >= max_core_plugins}


REFERENCE_LOGIC = """def validate(ir, *, labels_required=False):
    check(isinstance(ir, dict) and set(ir) == set(ALLOWED_FIELDS), "Invalid fields")
    shape = ir["shape"]
    events = ir["label_events"]
    identities([shape], events)
    check(ir["archetype"] == NAME and "color" in shape, "Invalid example")
    if labels_required:
        check(any(event["target_id"] == shape["id"] for event in events), "Label the shape")
    return ir

def compile_ir(ir, scene, folder, ctx):
    ir = validate(ir, labels_required=bool(scene.get("diagram_labels")))
    obj = ir["shape"] | {"role": "moving", "slot": [200, 465, 520, 540]}
    geometry = {"objects": [obj], "ink": obj["color"]}
    return compile_scene(ir, scene, folder, ctx, geometry, draw_frame)

def draw_frame(draw, r, t):
    x = 300 + 520 * t
    draw.ellipse((x, 310, x + 50, 360), fill=r["ink"])

def audit(video, r):
    samples = Samples(video)
    try:
        start = np.where(mask(samples.frame(0), r["ink"]))[1]
        end = np.where(mask(samples.frame(1), r["ink"]))[1]
        dx = float(end.mean() - start.mean()) if start.size and end.size else 0.0
        passed = dx > 410
        event = {"id": "displacement", "passed": passed, "dx": dx,
                 "start_pixels": int(start.size), "end_pixels": int(end.size)}
        return {"passed": passed, "events": [event]}
    finally:
        samples.cap.release()
"""

SDK = """Output one JSON object with manifest and logic_code.
Write ZERO import statements in logic_code, including relative imports. The host inserts the following
literal prelude before your code. Every name it defines is pre-bound in your global scope.
```python
""" + HOST_PRELUDE_CODE + """```
Pre-bound symbols: """ + ", ".join(sorted(HOST_PRELUDE_SYMBOLS)) + """.
Start logic_code at the function definitions. Do not repeat the prelude or define the export constants.

manifest = {name, summary, visual_conventions, prompt, example_spec}.
name is a unique abstract snake_case identifier, 3–48 characters. Use prose for the three text fields.
prompt describes every IR field, limits, colors and normalized timing. Include every supported top-level
IR key in the example. The host derives ALLOWED_FIELDS from those keys and sets NAME and example_spec.archetype.
Provide one complete drawable example with motion and label_events, each {target_id,text,start_frac}.
Keep topology generic. Domain words are for prose and labels.

ValidationCollector methods: check_fields(row,path,required,optional=""), check_choice(row,path,key,values),
rows(ir,key), window(row,path,previous=0), structure(row,path,ids), labels(ir,ids,required=()),
add(condition,message), raise_if_any(name). validate({}) must raise ValueError.
compile_scene(ir,scene,folder,ctx,geometry,draw_frame) renders a registry from geometry with objects.
Each labeled object needs id, role and slot [x1,y1,x2,y2]; optional leader [sx,sy,ex,ey]. Use y=110..600
at 1280x720 with separate label slots. Use scene["duration"] for seconds and normalized fractions for motion.
Samples(video).frame(t) returns BGR pixels at normalized t. mask(image,color,tolerance=44) selects pixels
near a #RRGGBB color. Release samples.cap in finally. Return an audit with native Python bool and event records.
Use an asymmetric example and verify presence, direction, and expected initial and final poses. Host checks
the encoded 6-second example, then the first-frame freeze, full reverse, and erased main stage.
Use IR fields for colored paths, visible counts, separation windows and growth. Support local and continued
separation, and new segments on one or more template paths. Preserve colors and object identity.

Reference interface skeleton for an unrelated moving shape. Substitute your topology and validation.
The sample IR uses shape {id,label,color}, archetype, and label_events. Follow its import-free form.
```python
""" + REFERENCE_LOGIC + """```
"""

class PrimitiveArchitect:
    def __init__(self, ask):
        self.ask = ask

    def synthesize(self, ticket, match, previous, errors):
        return self.ask("primitive_synthesis",SDK,
                        {"ticket":asdict(ticket),"match":match,"previous":previous,"feedback":errors})


def evolve_primitive(path, architect, *, directory=DEFAULT_PRIMITIVES, topic=None,
                     log=lambda *_: None, feedback=None, replaces=None, verification_dir=None):
    directory = Path(directory)
    ticket = extract_gap_ticket(path,topic=topic)
    saved = _manifest(directory)
    registered_names = {entry["name"] for entry in saved["primitives"]}
    if replaces and not any(entry["name"] == replaces and entry["status"] == "staging"
                            for entry in saved["primitives"]):
        raise ValueError("Only an existing staged primitive can be superseded")
    registry = ArchetypeRegistry(include_staging=True,primitive_dir=directory)
    match = check_redundancy(ticket,registry,architect.ask,max_core_plugins=saved["max_core_plugins"],
                             replacing=replaces)
    log("match",match | {"ticket":asdict(ticket)})
    if match["decision"] != "CREATE_NEW":
        return {"status":"extend_existing","match":match}
    response = None
    feedback = {"stage":"cross_topic", "detail":feedback} if feedback else None
    for attempt in range(5):
        phase = "manifest"
        try:
            raw = architect.synthesize(ticket,match,response,feedback)
            required = {"manifest", "logic_code"}
            if not isinstance(raw, dict) or not required <= raw.keys():
                raise ValueError("Expected an object containing manifest and logic_code")
            ignored = sorted(raw.keys() - required)
            if ignored:
                log("ignored_envelope_keys", {"attempt": attempt, "keys": ignored})
            response = {key:raw[key] for key in ("manifest", "logic_code")}
            manifest = normalize_manifest(response["manifest"],ticket.banned_topic_tokens,
                                          registered_names | registry.plugin_names())
            name = manifest.name
            if (directory/(name+".py")).exists():
                raise ValueError("Choose a new abstract plugin name to retain the prior artifact")
            phase = "logic"
            source = assemble_primitive_module(
                manifest, response["logic_code"], banned_topic_tokens=ticket.banned_topic_tokens,
                record_stripped=lambda imports: log("stripped_redundant_imports",
                    {"attempt": attempt, "name": name, "imports": imports}),
            ).encode()
            log("ast_pass",{"attempt":attempt,"name":name,"sha256":hashlib.sha256(source).hexdigest()})
            phase = "conformance"
            options = {"primitive_name":name}
            if verification_dir is not None:
                options["destination"] = Path(verification_dir)/f"attempt-{attempt}"
            verification = sandbox_call(source,"verify",**options)
            log("conformance",{"attempt":attempt,"name":name,**verification})
            if conformance_passed(verification):
                break
            feedback = {"stage":phase,"report":verification}
        except (ValueError, SyntaxError, TypeError) as exc:
            feedback = {"stage":phase,"error":str(exc)[-12000:]}
        log("rejected",{"attempt":attempt,**feedback})
    else:
        raise ValueError(f"Synthesis exhausted four repairs: {json.dumps(feedback,ensure_ascii=False)[-12000:]}")
    directory.mkdir(parents=True,exist_ok=True)
    entry = dict(name=name,module_file=name+".py",sha256=hashlib.sha256(source).hexdigest(),
                 status="staging",created_from_gap=asdict(ticket),banned_topic_tokens=list(ticket.banned_topic_tokens),
                 generalization_topics=[],telemetry={"uses":0,"l0_pass_rate":None,"l1_pass_rate":None})
    with FileLock(str(directory/"registry_manifest.lock")):
        manifest = _manifest(directory)
        if any(x["name"] == name for x in manifest["primitives"]) or (directory/entry["module_file"]).exists():
            raise ValueError("Primitive name was registered concurrently")
        if replaces:
            old = next((x for x in manifest["primitives"] if x["name"]==replaces and x["status"]=="staging"),None)
            if old is None:
                raise ValueError("Only an existing staged primitive can be superseded")
            old["status"] = "archived"
        _atomic(directory/entry["module_file"],source)
        manifest["primitives"].append(entry)
        _save_manifest(directory,manifest)
    log("staged",entry)
    return entry | {"repair_rounds":attempt,"conformance":verification}


def approved_evidence(run, name, sha):
    run = Path(run)
    binding = _read(run/"evolved_primitive_binding.json",{})
    result = _read(run/"result.json",{})
    task = _read(run/"task.json",{})
    if result.get("release_status") != "VIDEO_APPROVED" or result.get("release_approved") is not True or binding.get(name) != sha:
        raise ValueError(f"Run did not publish using the unchanged primitive: {run}")
    video = run/"final_video.mp4"
    digest = hashlib.sha256(video.read_bytes()).hexdigest()
    if digest != result.get("video_sha256"):
        raise ValueError(f"Approved movie digest mismatch: {run}")
    topic = task.get("request")
    if not isinstance(topic,str) or not topic.strip():
        raise ValueError(f"Run lacks an authored teaching goal: {run}")
    with sqlite3.connect((run/"harness_state.sqlite").resolve().as_uri()+"?mode=ro",uri=True) as db:
        measured = db.execute("""
            SELECT s.contract FROM scenes s JOIN candidates c ON c.candidate_id=s.approved_candidate_id
            WHERE s.status='APPROVED' AND c.l0_passed=1 AND c.l1_verdict='PASS'
        """).fetchall()
    if not any(json.loads(raw).get("archetype")==name for (raw,) in measured):
        raise ValueError(f"No approved shot actually uses {name}: {run}")
    return {"topic":topic,"run_directory":str(run.resolve()),"video_sha256":digest,"primitive_sha256":sha}


def promote_primitive(name, runs, *, directory=DEFAULT_PRIMITIVES):
    directory = Path(directory)
    with FileLock(str(directory/"registry_manifest.lock")):
        manifest = _manifest(directory)
        entry = next((x for x in manifest["primitives"] if x["name"]==name and x["status"]=="staging"),None)
        plugin = ArchetypeRegistry(include_staging=True,primitive_dir=directory).plugins.get(name)
        if not entry or not plugin or plugin.source_sha256 != entry["sha256"]:
            raise ValueError("Promotion requires the registered, intact staged primitive")
        evidence = [approved_evidence(run,name,entry["sha256"]) for run in runs]
        if len({" ".join(e["topic"].casefold().split()) for e in evidence}) < 2 or len({e["video_sha256"] for e in evidence}) < 2:
            raise ValueError("Promotion requires two distinct passing teaching topics and movies")
        if len(ArchetypeRegistry(include_staging=False,primitive_dir=directory).plugin_names()) >= manifest["max_core_plugins"]:
            raise ValueError("Core registry is full; consolidate before promotion")
        entry.update(status="core",generalization_topics=[e["topic"] for e in evidence],approval_evidence=evidence)
        _save_manifest(directory,manifest)
    return entry


def _benchmark_topics(path):
    if path.is_dir():
        summary = path/"benchmark_summary.json"
        if summary.is_file():
            return _benchmark_topics(summary)
        calls = _read(path/"calls/model_calls.json",[])
        with sqlite3.connect((path/"harness_state.sqlite").resolve().as_uri()+"?mode=ro",uri=True) as db:
            rows = db.execute("""
                SELECT s.contract, MAX(COALESCE(c.l0_passed,0)),
                       MAX(CASE WHEN c.l1_verdict='PASS' THEN 1 ELSE 0 END)
                FROM scenes s LEFT JOIN candidates c ON c.scene_id=s.scene_id
                  AND c.storyboard_scene_sha256=s.storyboard_scene_sha256
                GROUP BY s.scene_id
            """).fetchall()
        route = [{"plugin":json.loads(contract).get("archetype"),"l0_passed":bool(l0),"l1_passed":bool(l1)}
                 for contract,l0,l1 in rows]
        return [{"route":route,"total_tokens":sum((row.get("usage") or {}).get("total_tokens") or 0 for row in calls)}]
    return list(_read(path,{}).get("topics",{}).values())


def audit_registry_governance(registry, benchmarks=(), *, directory=DEFAULT_PRIMITIVES, min_uses=3, min_l1=.5):
    manifest = _manifest(Path(directory))
    stats = {}
    for path in benchmarks:
        for topic in _benchmark_topics(Path(path)):
            groups = {}
            for shot in topic.get("route",[]):
                if shot.get("plugin"):
                    groups.setdefault(shot["plugin"],[]).append(shot)
            for name, shots in groups.items():
                row = stats.setdefault(name,dict(uses=0,l0=0,l1=0,shots=0,tokens=0))
                row["uses"] += 1
                row["shots"] += len(shots)
                row["l0"] += sum(s.get("l0_passed") is True for s in shots)
                row["l1"] += sum(s.get("l1_passed") is True for s in shots)
                row["tokens"] += topic.get("total_tokens",0)
    telemetry = {k:dict(uses=v["uses"],l0_pass_rate=v["l0"]/v["shots"],l1_pass_rate=v["l1"]/v["shots"],
                        average_topic_tokens=v["tokens"]/v["uses"]) for k,v in stats.items()}
    suggestions = []
    if len(registry.plugin_names()) > manifest["max_core_plugins"]:
        suggestions.append({"action":"MERGE_CANDIDATE","reason":"Core capacity exceeded"})
    plugins = sorted(registry.plugins.values(),key=lambda plugin:plugin.name)
    for i,left in enumerate(plugins):
        for right in plugins[i+1:]:
            a,b = left.allowed_fields or set(),right.allowed_fields or set()
            similarity = len(a & b) / len(a | b) if a or b else 0
            if similarity > .65:
                suggestions.append({"action":"MERGE_CANDIDATE","plugins":[left.name,right.name],"similarity":similarity})
    for entry in manifest["primitives"]:
        row = telemetry.get(entry["name"],entry["telemetry"])
        rate = row.get("l1_pass_rate")
        if entry["status"] in ("core","staging") and 0 < row["uses"] < min_uses and rate is not None and rate < min_l1:
            suggestions.append({"action":"ARCHIVE_CANDIDATE","plugins":[entry["name"]],"telemetry":row})
    return {"suggestions":suggestions,"telemetry":telemetry}


def validate_merge_regression(merged_plugin, legacy_test_suites):
    """Replay each historical IR fixture through the trusted verifier."""
    source = Path(merged_plugin).read_bytes()
    metadata = read_primitive_metadata(source.decode("utf-8"),BIOLOGY)
    suites = list(legacy_test_suites)
    if not suites:
        raise ValueError("Provide every historical IR fixture before replacing a primitive")
    for suite in suites:
        example = json.loads(Path(suite).read_text(encoding="utf-8"))
        if not isinstance(example, dict) or not example:
            raise ValueError(f"Expected a nonempty historical IR object: {suite}")
        report = sandbox_call(source,"verify",{"example_spec":example | {"archetype":metadata["NAME"]}})
        if not conformance_passed(report):
            raise SandboxError(f"Merge regression failed: {suite}")
    return True
