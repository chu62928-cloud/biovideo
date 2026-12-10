"""Offline authoring, verification and lifecycle governance for raster primitives."""
import ast
from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import tempfile

from filelock import FileLock

from .archetypes import ArchetypeRegistry
from .evolution_gate import ast_security_and_hygiene_gate, words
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


def check_redundancy(ticket, registry, ask, *, max_core_plugins=8):
    available = {name: row["summary"] for name,row in registry.capability_manifest().items()}
    decision = ask("primitive_match",
                   "Assess topology only. Return JSON {decision:CREATE_NEW|EXTEND_EXISTING,closest,reason}. "
                   "Existing primitives must express all required visible relationships to qualify. "
                   "A chain of rigid labeled nodes does not itself depict changing pairwise alignment or local separation.",
                   {"ticket":asdict(ticket),"installed":available})
    if (not isinstance(decision,dict) or decision.get("decision") not in ("CREATE_NEW","EXTEND_EXISTING")
            or decision.get("closest") not in available):
        raise ValueError("Primitive matching requires a valid decision and installed closest primitive")
    return decision | {"merge_review":len(registry.plugin_names()) >= max_core_plugins}


SDK = """Author an abstract rendering plugin, never a topic. Output JSON {plugin_code:string,test_code:string}.
Plant and molecular names must occur only in producer input at runtime, never literals or identifiers in plugin source.
Required top-level literal export types: NAME, SUMMARY, VISUAL_CONVENTIONS, PROMPT are four nonempty strings.
VISUAL_CONVENTIONS is concise prose for L1, never a dictionary. Put any constants in a separate named assignment.
PROMPT documents the exact top-level and nested IR keys the producer can author. EXAMPLE_SPEC is a dictionary.
ALLOWED_FIELDS is a list or tuple of strings. Use plain dictionary literals. Write EXAMPLE_SPEC["archetype"] as the exact string literal used in NAME,
and include "archetype" in ALLOWED_FIELDS. Read shot duration from scene, not from outer IR wrapper fields.
Define validate(ir,*,labels_required=False), compile_ir(ir,scene,folder,ctx),
draw_frame(draw,r,t), audit(video,r). Use absolute imports from biology_expert.ir_fields and parametric_scene.
Allowed SDK: ValidationCollector.check_fields(row,path,required,optional=""), check_choice(row,path,key,values),
rows(ir,key), window(row,path,previous=0), structure(row,path,ids), labels(ir,ids,required=()), raise_if_any(name),
add(condition,message); compile_scene(ir,scene,folder,ctx,geometry,draw_frame); Samples(video).frame(t) gives
BGR pixels from the encoded 1280x720 clip at normalized t, .cap.release() closes it; mask(image,color,tolerance=44).
The compiler requires geometry["objects"] (each id, role and optional label slot and leader); store drawing and
audit data in geometry, e.g. geometry["ir"]. compile_scene handles label_events target_id/text/start_frac,
using object slot [x1,y1,x2,y2] and optional leader [sx,sy,ex,ey]. Keep objects/labels between y=110 and 600.
Flat canvas #080D15. Use PIL draw only in draw_frame. t goes 0..1. Return measured {passed:bool,events:[{id,passed,...}]}.
Audit measures colors and geometry from decoded frames with Samples.frame and mask. Check concrete onset,
progress and ending pose against the spec. The trusted worker reverses and freezes your positive video;
both must fail. Make the example visibly asymmetric in time with easily measured contrasts.
Provide at least three pytest tests in test_code. Import the plugin with
from biology_expert.evolved_primitives import candidate. Use the tmp_path fixture and SimpleNamespace(relative=str) from types for the context. Use OverlayComposer().compose(scene | {"measured_diagram":True,
"flow_layout":True}, raw, scene["duration"],tmp_path) -> movie,layout. Use l0_check(movie,raw,duration,layout),
provided by biology_expert.scene_critic. For negatives, change the RasterScene frame function in a fresh
renderer to freeze and reverse the timeline; render the resulting videos and assert audit rejects each.
The tests can import pytest, the render/overlay helpers documented above, and standard allowed plugin imports.
Do not write files outside test fixtures. No decorators, introspection, wildcard imports or filesystem/network APIs.
Keep the schema and tests small. A single configurable mechanism must support different counts of growing
segments and both a local separation window and a continued split. Read colors, visible tracks and motion timing
from IR fields. Avoid a single fixed example baked into the renderer. Keep original track identities stable.
Use direct attribute access, no getattr. Positive test must call l0_check; both negatives must call candidate.audit.
"""


class PrimitiveArchitect:
    def __init__(self, ask):
        self.ask = ask

    def synthesize(self, ticket, match, previous, errors):
        return self.ask("primitive_synthesis",SDK,
                        {"ticket":asdict(ticket),"match":match,"previous":previous,"feedback":errors})


def align_example_archetype(source, banned_topic_tokens=()):
    """Repair only the literal self-reference in the authored example."""
    if not isinstance(source, str) or len(source) > 65_536:
        raise ValueError("Expected source text within 64 KiB")
    exports = {}
    for node in ast.parse(source).body:
        if not isinstance(node, ast.Assign):
            continue
        for target in node.targets:
            if isinstance(target, ast.Name) and target.id in ("NAME", "EXAMPLE_SPEC"):
                if len(node.targets) != 1 or target.id in exports:
                    raise ValueError(f"Define {target.id} with a single top-level assignment")
                exports[target.id] = node.value
    if "NAME" not in exports or "EXAMPLE_SPEC" not in exports:
        raise ValueError("Define literal NAME and EXAMPLE_SPEC")
    name = ast.literal_eval(exports["NAME"])
    banned = set(banned_topic_tokens)
    if not isinstance(name, str) or not re.fullmatch(r"[a-z][a-z0-9_]{2,63}", name):
        raise ValueError("NAME must be a safe lower-case abstract identifier")
    if words(name) & banned:
        raise ValueError(f"Topic-specific NAME tokens: {sorted(words(name) & banned)}")
    example = exports["EXAMPLE_SPEC"]
    if not isinstance(example, ast.Dict):
        raise ValueError("EXAMPLE_SPEC must be a literal dictionary")
    ast.literal_eval(example)
    values = [value for key,value in zip(example.keys,example.values)
              if isinstance(key, ast.Constant) and key.value == "archetype"]
    if len(values) > 1:
        raise ValueError("EXAMPLE_SPEC contains duplicate archetype keys")
    old = values[0] if values else None
    if old is not None and ast.literal_eval(old) == name:
        return source
    if old is not None and any(words(node.value) & banned for node in ast.walk(old)
                               if isinstance(node, ast.Constant) and isinstance(node.value, str)):
        raise ValueError("Topic-specific token in EXAMPLE_SPEC archetype")

    data = source.encode("utf-8")
    # Python AST columns are UTF-8 byte offsets.
    offsets = [0]
    for line in data.splitlines(keepends=True):
        offsets.append(offsets[-1]+len(line))
    replacement = json.dumps(name).encode()
    if old is None:
        start = end = offsets[example.lineno-1]+example.col_offset+1
        replacement = b'"archetype": '+replacement+b", "
    else:
        start = offsets[old.lineno-1]+old.col_offset
        end = offsets[old.end_lineno-1]+old.end_col_offset
    return (data[:start]+replacement+data[end:]).decode("utf-8")


def evolve_primitive(path, architect, *, directory=DEFAULT_PRIMITIVES, topic=None,
                     log=lambda *_: None, feedback=None, replaces=None):
    directory = Path(directory)
    ticket = extract_gap_ticket(path,topic=topic)
    registry = ArchetypeRegistry(include_staging=True,primitive_dir=directory)
    match = check_redundancy(ticket,registry,architect.ask,max_core_plugins=_manifest(directory)["max_core_plugins"])
    log("match",match | {"ticket":asdict(ticket)})
    if match["decision"] != "CREATE_NEW":
        return {"status":"extend_existing","match":match}
    response, errors = None, feedback
    for attempt in range(5):
        try:
            response = architect.synthesize(ticket,match,response,errors)
            if not isinstance(response,dict):
                raise ValueError("Expected plugin_code and test_code in a JSON object")
            code,test_code = response.get("plugin_code"),response.get("test_code")
            aligned = align_example_archetype(code,ticket.banned_topic_tokens)
            if aligned != code:
                log("example_archetype_aligned",{"attempt":attempt})
            code = aligned
            meta = ast_security_and_hygiene_gate(code,ticket.banned_topic_tokens)
            ast_security_and_hygiene_gate(test_code,tests=True)
            name = meta["NAME"]
            if name in registry.plugin_names() or (directory/(name+".py")).exists():
                raise ValueError("Choose a new abstract plugin name to retain the prior artifact")
            log("ast_pass",{"attempt":attempt,"name":name})
            source = code.encode()
            verification = sandbox_call(source,"verify",tests=test_code)
            log("sandbox_pass",{"attempt":attempt,**verification})
            log("verified_tests",{"name":name,"source":test_code})
            break
        except (ValueError, SyntaxError) as exc:
            errors = str(exc)[-12000:]
            log("rejected",{"attempt":attempt,"error":errors})
    else:
        raise ValueError(f"Synthesis exhausted four repairs: {errors}")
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
    return entry | {"repair_rounds":attempt}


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
    source = Path(merged_plugin).read_bytes()
    ast_security_and_hygiene_gate(source.decode("utf-8"),BIOLOGY)
    suites = list(legacy_test_suites)
    if not suites:
        raise ValueError("Provide every historical regression suite before replacing a primitive")
    for suite in suites:
        tests = Path(suite).read_text(encoding="utf-8")
        ast_security_and_hygiene_gate(tests,tests=True)
        if sandbox_call(source,"verify",tests=tests).get("passed") is not True:
            raise SandboxError(f"Merge regression failed: {suite}")
    return True
