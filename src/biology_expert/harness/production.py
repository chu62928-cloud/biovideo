"""Adapters between the persisted production loop and the V6 lesson services."""
import json
from pathlib import Path
from types import SimpleNamespace

from openai import APIConnectionError, APIStatusError

from ..code2video_adapter import probe
from ..diagram_renderer import render_diagram
from ..parametric_scene import RasterScene
from ..overlay_composer import ffmpeg
from .. import natural_motion
from ..rigid_sprite import fetch_or_generate_sprite
from ..scene_critic import critic, l0_check, normalize_fixed_layout_review, review_seconds, sample_sheet
from ..scene_plan import (
    VISUAL_LIMITS_RULES, contract_wording_paths, reconciled_wording, storyboard_visual_intent_blockers,
    validate_plan, visual_limit_blockers,
)
from ..visual_intent import textbook_excerpts
from ..state import digest
from ..textbook_figures import scoped_references
from ..v6_state import load, save
from .archetypes import ArchetypeRegistry
from .runner import LessonHarnessRunner
from .evidence_review import require_checklists, verify
from .blind_fidelity import REPORT_NAME, bound_pass, fidelity_status, read_report, run_blind_fidelity_review
from .tools import HANDOFF_RULES, previous_scene_handoff, scene_timing_context


class LessonServices:
    def __init__(self, lesson, facts):
        self.lesson = lesson
        self.root = lesson.root
        self.facts = facts

    def prepare(self, manifest):
        board=load(self.root / "storyboard.json")
        for scene in board["scenes"]:
            if scene.get("modality_route")=="GENERATIVE_VISUAL" and not scene.get("archetype"):
                scene["archetype"]="natural_motion"
        return board

    def context(self,state):
        lesson = self.lesson
        return SimpleNamespace(root=self.root,relative=lesson.relative,models=lesson.models,wan=lesson.wan,
                               ask=lesson.ask,bound_sprites=state["sprites"])

    def sprite(self,state,entity,mode,reason):
        node = next((n for n in state["draft"].get("spec",{}).get("nodes",[]) if n["id"]==entity),None)
        if not node:
            raise ValueError(f"Unknown draft entity {entity!r}; valid entities are {[n['id'] for n in state['draft'].get('spec',{}).get('nodes',[])]}")
        guide = state["contract"].get("entity_style_guide",[])
        color = next((r["color"] for r in guide if r["entity"].casefold()==node["entity_name"].casefold()),"#83C59B")
        old = state["sprites"].get(entity,{}).get("sha256")
        path = fetch_or_generate_sprite(node["entity_name"],color,self.root,self.lesson,state["scene_id"],
                                       replace_sha=(old or "unapproved") if mode=="regenerate_t2i" else None)
        return {"path":str(path),"entity_name":node["entity_name"],"color":color}

    def render(self,code,state,folder,plugin):
        scene = state["contract"]
        natural=isinstance(code,natural_motion.NaturalMotionScene)
        if natural:
            raw=natural_motion.render(code,state,folder,self.lesson)
            scene=scene | {"diagram_labels":[],"symbol_legend":[]}
            canvas=None
        elif isinstance(code, RasterScene):
            raw = code.render(folder)
            canvas = None
        else:
            raw = render_diagram(code,folder,labels=scene.get("diagram_labels",()),facts=self.facts,scene=scene)
            canvas = load(folder/"render_canvas_l0.json")
        movie,geometry = self.lesson.overlay.compose(scene | {"measured_diagram":not natural,"flow_layout":not natural},
                                                    raw,probe(raw)["duration"],folder)
        if movie is None:
            raise ValueError("Overlay failed measured layout")
        report = l0_check(movie,raw,scene["duration"],geometry,canvas)
        if isinstance(code, RasterScene) and code.registry.get("archetype") == "spatial_gradient":
            from .time_claims import apply_time_claims
            apply_time_claims(report, scene, code.registry["ir"])
        save(folder/"l0.json",report)
        return movie,report

    def review(self,state,c):
        scene = {k:v for k,v in state["contract"].items() if k!="evidence_checklist"}
        movie = Path(c["video_path"])
        sheet = movie.parent/"contact_sheet.jpg"
        sample_sheet(movie,scene | {"review_tile_width":640},sheet)
        l0 = json.loads(c["l0_report_json"])
        registry = load(movie.parent/"object_registry.json",{})
        measured = l0["metrics"].get("registered_motion")
        if measured:
            ir=registry.get("ir",{})
            timing=[*registry.get("events",[]),*ir.get("transitions",[]),*ir.get("phases",[])]
            windows=[]
            for event in timing:
                start=event.get("start_frac",event.get("start"))
                end=event.get("end_frac",event.get("stop",1))
                if start is not None:
                    windows.append(dict(id=event.get("id"),start_s=round(start*scene["duration"],3),
                                        end_s=round(end*scene["duration"],3)))
            measured=review_seconds(measured,scene["duration"]) | {"scheduled_windows_seconds":windows}
        plugin = ArchetypeRegistry().plugins.get(scene.get("archetype"))
        supplement = {"visual_conventions": plugin.visual_conventions if plugin else "",
                      "decoded_event_measurements": measured}
        layout_ids = set()
        if plugin and plugin.fixed_layout:
            layout_ids = {obj["id"] for obj in registry.get("objects",[]) if obj.get("role") in ("label","leader")}
            layout_ids.update(event["id"] for event in registry.get("events",[]) if event.get("kind") == "label")
            supplement["compiler_layout"] = {"target_ids": sorted(layout_ids),
                                             "overlap_count": l0.get("overlap_count"),
                                             "out_of_bounds_count": l0.get("out_of_bounds_count")}
        try:
            report = critic(self.lesson.models,scene,self.facts,sheet,movie,
                            supplement=supplement,
                            references=scoped_references(scene,self.lesson.morphology_report,self.root))
        except (ValueError,APIConnectionError,APIStatusError) as error:
            return {"verdict":"SERVICE_INTERRUPTED","reason":str(error)[:600]}
        report = normalize_fixed_layout_review(report, l0, layout_ids)
        save(movie.parent/"l1.json",report)
        if report["verdict"]=="UNCERTAIN" or report.get("evidence_conflict"):
            return report | {"reported_verdict":report["verdict"],"verdict":"REVISE"}
        return report

    def revise(self,state,reason,conflicts,manifest):
        handoff = previous_scene_handoff(
            state, {name for name in manifest if name != natural_motion.NAME})
        change = self.lesson.ask("harness_director_revision",
            "Revise this single scene within frozen claims and the available capabilities. Return JSON {scene}. "
            "Preserve scene_id, duration and the neighboring cuts. "
            "For cut repair, target the actual visible defect in the boundary pose or cue. "
            "A change to timing on a static channel leaves the footage unchanged. " +
            (HANDOFF_RULES if handoff else ""),
            {"scene":state["contract"],"reason":reason,"conflicts":conflicts,"facts":self.facts,
             "board":self.prepare(manifest),"capabilities":manifest,"cut_feedback":state.get("cut_feedback")} |
             scene_timing_context(state["contract"]) | handoff)
        return change["scene"]

    def reconcile_scene_contract(self, scene, limits, findings):
        reply = self.lesson.ask("reconcile_scene_contract",
            "Classify two visual rejections with the same contract. Return decision, reason, "
            "blocking_kinematics (declared IDs), required_by_goal (boolean), edits (field-to-wording object), "
            "and allowed_simplifications (list). Choose KEEP_CONTRACT for rendering parameters, color, timing "
            "or uncertain evidence. Choose RECONCILE_WORDING for a proven wording conflict when the "
            "supported portrayal and captions preserve the teaching goal. Change only supplied prose fields. "
            "Choose CAPABILITY_GAP only when the actual request requires the unsupported topology on screen. "
            "Preserve claim IDs, scene timing, labels, colors, identities and continuity. " + VISUAL_LIMITS_RULES,
            {"request":self.lesson.task["request"],"scene":{k:v for k,v in scene.items() if k!="evidence_checklist"},
             "claims":[row for row in self.facts["claims"] if row["id"] in scene["observable_contract"]["claim_ids"]],
             "visual_limits":limits,"blocking_l1_findings":findings,
             "editable_fields":sorted(contract_wording_paths(scene))})
        if not isinstance(reply, dict):
            raise ValueError("Unstructured reconciliation response")
        decision = reply.get("decision")
        reason = reply.get("reason")
        if decision not in {"RECONCILE_WORDING","CAPABILITY_GAP","KEEP_CONTRACT"} or not isinstance(reason, str) or not reason.strip():
            raise ValueError("Unstructured reconciliation response")
        if decision == "RECONCILE_WORDING":
            updated = reconciled_wording(scene, reply)
            conflicts = visual_limit_blockers({"scenes":[updated]}, {scene["archetype"]:limits})
            if conflicts:
                raise ValueError("Reconciled wording still conflicts with the primitive: " + "; ".join(conflicts))
            return {"decision":decision,"reason":reason,"scene":updated}
        if decision == "CAPABILITY_GAP":
            declared = set(limits.get("unsupported_kinematics", [])) | {
                key for key, value in limits.items() if key.startswith("supports_") and value is False
            }
            missing = reply.get("blocking_kinematics")
            if (reply.get("required_by_goal") is True and isinstance(missing,list) and missing
                    and all(isinstance(item,str) and item in declared for item in missing)):
                return {"decision":decision,"reason":reason,"missing_capabilities":missing}
            return {"decision":"KEEP_CONTRACT","reason":"The required unsupported capability was not established."}
        return {"decision":decision,"reason":reason}

    def validate_board(self,board):
        if blockers := storyboard_visual_intent_blockers(
                board, board.get("visual_intent", {}), ArchetypeRegistry().capability_manifest()):
            raise ValueError(" ".join(blockers))
        validate_plan(board,self.facts,self.lesson.task["duration"],self.lesson.task["backend"],
                      self.lesson.task.get("scene_max_duration"),budget_config=self.lesson.task.get("budget_overrides"))

        self.check_science(board)

    def check_science(self, board):
        require_checklists(board, self.facts)
        return verify(self.root, self.lesson.task["request"], self.facts, board, self.lesson.ask,
                      self.lesson.state.event, phase="storyboard")

    def continuity(self,candidates):
        replacements = {}
        for c in candidates:
            replacements[c["scene_id"]] = {"passed":True,"video":self.lesson.relative(Path(c["video_path"])),
                "video_sha256":c["video_sha256"],"l0":json.loads(c["l0_report_json"]),"l1":json.loads(c["l1_report_json"])}
        folder = self.root/"harness_assembly"
        scenes = self.prepare({})["scenes"]
        self.assembly,info = self.lesson.stitch(scenes,replacements=replacements,assembly=folder)
        outcome = info["continuity"]
        if outcome["passed"]:
            report = review_lesson_fidelity(self.lesson, self.facts, self.assembly, scenes=scenes)
            finding = {"report": REPORT_NAME, "video_sha256": report["video_sha256"], "verdict": report["verdict"]}
            if report["verdict"] != "PASS":
                return outcome | {"passed": False, "cut_continuity_passed": True, "blind_fidelity": finding,
                                  "release_blocker": fidelity_status(report)}
            return outcome | {"blind_fidelity": finding}
        report = load(self.root/outcome["report"])
        pairs=[[a["scene_id"],b["scene_id"]] for a,b in zip(scenes,scenes[1:])]
        defects=[]
        for cut in report.get("cuts",[]):
            pair = cut.get("scenes")
            if cut.get("status") != "REVISE" or pair not in pairs:
                continue
            review = cut.get("review") or {}
            target = review.get("target_scene_id",cut.get("target_scene_id",pair[1]))
            fix = (cut.get("indicator_reset") or {}).get("fix") or review.get("fix") or review.get("actionable_fix")
            if target in pair and isinstance(fix, str) and fix.strip():
                defects.append(dict(target_scene_id=target,cut_between=pair,
                                    findings=review.get("findings",review.get("checks",{})),actionable_fix=fix))
        return outcome | {"defects":defects}

    def stitch(self,candidates):
        target = self.root/"final_video.mp4"
        self.verify_decode(self.assembly)
        self.assembly.replace(target)
        return target

    def verify_decode(self,video):
        ffmpeg("-xerror","-i",video,"-map","0:v:0","-f","null","-")


def review_lesson_fidelity(lesson, facts, movie, *, scenes=None):
    report = run_blind_fidelity_review(lesson.models, movie, lesson.task["request"],
                                       textbook_excerpts(facts), lesson.root, scenes=scenes)
    if report["verdict"] == "PASS" and not bound_pass(report, digest(movie)):
        raise ValueError("Invalid two-stage review for this movie")
    lesson.state.event("blind_fidelity_review", report["verdict"], {
        "report": REPORT_NAME, "video_sha256": report["video_sha256"], "failure_types": report["failure_types"]
    })
    return report


def dispatch(lesson,board,facts):
    registry = ArchetypeRegistry()
    root = lesson.root
    if blockers := storyboard_visual_intent_blockers(
            board, board.get("visual_intent", {}), registry.capability_manifest()):
        raise ValueError(" ".join(blockers))
    gaps=[]
    for scene in board["scenes"]:
        route=scene.get("modality_route")
        plugin=scene.get("archetype")
        if route=="GENERATIVE_VISUAL" and plugin in (None,"natural_motion"):
            continue
        if route!="PROGRAMMATIC_DIAGRAM" or plugin not in registry.compiled_plugins():
            gaps.append({"scene_id":scene["scene_id"],"reason":scene.get("unsupported_reason") or "Missing registered archetype"})
    if gaps:
        result = dict(task_state="RESUMABLE",release_status="CAPABILITY_GAP",release_approved=False,gaps=gaps)
        save(root/"result.json",result)
        return result
    from ..preflight import preflight_env_check
    preflight_env_check(root, lesson.task)
    services = LessonServices(lesson,facts)
    if "visual_intent" in board:
        services.check_science(board)
    modules = [*[Path(__file__).with_name(name) for name in ("archetypes.py","tools.py","producer_agent.py","time_claims.py")],
               *[Path(__file__).parents[1]/name for name in
               ("natural_motion.py","wan_visual_engine.py","visual_spec.py","flow_chain.py","flow_scene.py","rigid_sprite.py","overlay_composer.py","parametric_scene.py","hinge_valve_aperture.py","spatial_gradient.py","flow_audit.py","scene_critic.py")]]
    evolved = {plugin.name:plugin.source_sha256 for plugin in registry.plugins.values() if plugin.source_sha256}
    if evolved:
        from .evolved_runtime import SANDBOX, WORKER
        modules.extend([Path(__file__).with_name("evolved_runtime.py"), WORKER, SANDBOX])
        save(root/"evolved_primitive_binding.json",evolved)
    fingerprint = [digest(p) for p in modules]
    if evolved:
        fingerprint.append(evolved)
    runner = LessonHarnessRunner(root,services,lesson.models,registry=registry,
                                 compiler_version=digest(fingerprint))
    previous = load(root/"result.json", {})
    if previous.get("release_approved") and not bound_pass(read_report(root), previous.get("video_sha256")):
        save(root/"result.json", previous | {"release_approved": False, "task_state": "RESUMABLE",
                                             "release_status": "BLIND_FIDELITY_UNMEASURED"})
    result = runner.run()
    if blocker := result.get("continuity", {}).get("release_blocker"):
        result["release_status"] = blocker
        result["failure"] = {"stage": "blind_fidelity_review", "reason": blocker,
                             **result["continuity"]["blind_fidelity"]}
    gaps = [{"scene_id":row["scene_id"],"details":json.loads(row["reason"])}
            for row in runner.ledger.db.execute("SELECT scene_id,reason FROM scenes WHERE status='CAPABILITY_GAP'")]
    if gaps and not result["release_approved"] and not result.get("failure"):
        result.update(release_status="CAPABILITY_GAP",gaps=gaps)
    result.update(task_state="TERMINAL_APPROVED" if result["release_approved"] else "RESUMABLE")
    save(root/"result.json",result)
    return result
