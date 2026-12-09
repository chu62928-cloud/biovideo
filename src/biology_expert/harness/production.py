"""Adapters between the persisted production loop and the V6 lesson services."""
import json
from pathlib import Path
from types import SimpleNamespace

from openai import APIConnectionError, APIStatusError

from ..code2video_adapter import probe
from ..diagram_renderer import render_diagram
from ..parametric_scene import RasterScene
from ..overlay_composer import ffmpeg, encode_args, font
from PIL import Image, ImageDraw
from ..video_continuity import transition_problem
from ..rigid_sprite import fetch_or_generate_sprite
from ..scene_critic import critic, l0_check, sample_sheet
from ..scene_plan import validate_plan
from ..state import digest
from ..textbook_figures import scoped_references
from ..v6_state import load, save
from .archetypes import ArchetypeRegistry
from .runner import LessonHarnessRunner


class LessonServices:
    def __init__(self, lesson, facts):
        self.lesson = lesson
        self.root = lesson.root
        self.facts = facts

    def prepare(self, manifest):
        return load(self.root / "storyboard.json")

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
        if isinstance(code, RasterScene):
            raw = code.render(folder)
            canvas = None
        else:
            raw = render_diagram(code,folder,labels=scene.get("diagram_labels",()),facts=self.facts,scene=scene)
            canvas = load(folder/"render_canvas_l0.json")
        movie,geometry = self.lesson.overlay.compose(scene | {"measured_diagram":True,"flow_layout":True},
                                                    raw,probe(raw)["duration"],folder)
        if movie is None:
            raise ValueError("Overlay failed measured layout")
        report = l0_check(movie,raw,scene["duration"],geometry,canvas)
        save(folder/"l0.json",report)
        return movie,report

    def review(self,state,c):
        scene = {k:v for k,v in state["contract"].items() if k!="evidence_checklist"}
        movie = Path(c["video_path"])
        sheet = movie.parent/"contact_sheet.jpg"
        sample_sheet(movie,scene | {"review_tile_width":640},sheet)
        measured=json.loads(c["l0_report_json"])["metrics"].get("registered_motion")
        if measured:
            registry=load(movie.parent/"object_registry.json",{})
            ir=registry.get("ir",{})
            timing=[*registry.get("events",[]),*ir.get("transitions",[]),*ir.get("phases",[])]
            windows=[]
            for event in timing:
                start=event.get("start_frac",event.get("start"))
                end=event.get("end_frac",event.get("stop",1))
                if start is not None:
                    windows.append(dict(id=event.get("id"),start_s=round(start*scene["duration"],3),
                                        end_s=round(end*scene["duration"],3)))
            measured=measured | {"scheduled_windows_seconds":windows}
        try:
            report = critic(self.lesson.models,scene,self.facts,sheet,movie,
                            supplement={"visual_conventions":ArchetypeRegistry().capability_manifest().get(scene.get("archetype"),{}).get("visual_conventions",""),"decoded_event_measurements":measured},
                            references=scoped_references(scene,self.lesson.morphology_report,self.root))
        except (ValueError,APIConnectionError,APIStatusError) as error:
            return {"verdict":"SERVICE_INTERRUPTED","reason":str(error)[:600]}
        save(movie.parent/"l1.json",report)
        if report["verdict"]=="UNCERTAIN" or report.get("evidence_conflict"):
            return report | {"reported_verdict":report["verdict"],"verdict":"REVISE"}
        return report

    def revise(self,state,reason,conflicts,manifest):
        change = self.lesson.ask("harness_director_revision",
            "Revise this single scene within frozen claims and the available capabilities. Return JSON {scene}. "
            "Preserve scene_id, duration and the neighboring cuts.", {"scene":state["contract"],"reason":reason,
            "conflicts":conflicts,"facts":self.facts,"board":self.prepare(manifest),"capabilities":manifest})
        return change["scene"]

    def validate_board(self,board):
        validate_plan(board,self.facts,self.lesson.task["duration"],self.lesson.task["backend"],
                      self.lesson.task.get("scene_max_duration",10))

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
            return outcome
        report = load(self.root/outcome["report"])
        # Director may add a short narrative cue to the assembly. Source clips stay immutable.
        revised = list(scenes)
        changed = False
        for index,cut in enumerate(report["cuts"],1):
            if cut.get("status") != "REVISE":
                continue
            scene = scenes[index]
            proposal = self.lesson.ask("assembly_transition",
                "Determine whether an explicit English replay, time, condition or view-change cue can "
                "truthfully explain this cut while keeping the scene content intact. Return "
                "{transition:{kind,cue,allowed_change}}. kind must be replay, time_jump, condition_change or view_change. cue is viewer-facing English, at most 60 characters. Return {transition:null} if underlying biology "
                "or subject geometry must change. Cue must be short, explaining what restarts or changes.",
                {"cut":cut,"outgoing":scenes[index-1],"incoming":scene})
            cue = proposal.get("transition")
            if not isinstance(cue,dict) or transition_problem(cue):
                return outcome
            sid = scene["scene_id"]
            directory = folder / ("cue_"+digest([candidates[index]["video_sha256"],cue])[:18])
            directory.mkdir(exist_ok=True)
            image = Image.new("RGBA",(1280,720))
            draw = ImageDraw.Draw(image)
            face = font(27,True,cue["cue"])
            box = draw.textbbox((0,0),cue["cue"],font=face)
            if box[2]>1180:
                return outcome
            # Replace only the compact title for the establishing interval. All content stays visible.
            draw.rectangle((0,0,1280,52),fill=(8,13,21,255))
            draw.text((640,26),cue["cue"],font=face,anchor="mm",fill="white")
            image.save(directory/"cue.png")
            target = directory/"scene.mp4"
            if not target.exists():
                ffmpeg("-y","-i",candidates[index]["video_path"],"-i",directory/"cue.png","-filter_complex",
                       "[0:v][1:v]overlay=enable='lt(t,2)'",*encode_args(),target)
            if abs(probe(target)["duration"]-scene["duration"])>.12:
                raise ValueError("Assembly cue altered scene duration")
            changed = True
            revised[index] = scene | {"observable_contract":scene["observable_contract"] | {"transition":cue}}
            replacements[sid] = replacements[sid] | {"video":self.lesson.relative(target),"video_sha256":digest(target)}
            save(directory/"transition.json",{"source_sha256":candidates[index]["video_sha256"],"transition":cue})
        if not changed:
            return outcome
        self.assembly, info = self.lesson.stitch(revised,replacements=replacements,assembly=folder/"revised")
        return info["continuity"]

    def stitch(self,candidates):
        target = self.root/"final_video.mp4"
        self.verify_decode(self.assembly)
        self.assembly.replace(target)
        return target

    def verify_decode(self,video):
        ffmpeg("-xerror","-i",video,"-map","0:v:0","-f","null","-")


def dispatch(lesson,board,facts):
    registry = ArchetypeRegistry()
    root = lesson.root
    diagrams = [s for s in board["scenes"] if s.get("modality_route")=="PROGRAMMATIC_DIAGRAM"]
    if not diagrams:
        return None
    gaps = [{"scene_id":s["scene_id"],"reason":s.get("unsupported_reason") or "Missing registered archetype"}
            for s in diagrams if s.get("archetype") not in registry.plugins]
    if len(diagrams)!=len(board["scenes"]):
        gaps.append({"reason":"Combined natural-video and plugin assembly requires a mixed-route adapter"})
    if gaps:
        result = dict(task_state="RESUMABLE",release_status="CAPABILITY_GAP",release_approved=False,gaps=gaps)
        save(root/"result.json",result)
        return result
    from ..preflight import preflight_env_check
    preflight_env_check(root, lesson.task)
    services = LessonServices(lesson,facts)
    modules = [Path(__file__).with_name("archetypes.py"), *[Path(__file__).parents[1]/name for name in
               ("flow_chain.py","flow_scene.py","rigid_sprite.py","overlay_composer.py","parametric_scene.py","hinge_valve_aperture.py","spatial_gradient.py","flow_audit.py","scene_critic.py")]]
    runner = LessonHarnessRunner(root,services,lesson.models,registry=registry,
                                 compiler_version=digest([digest(p) for p in modules]))
    result = runner.run()
    result.update(task_state="TERMINAL_APPROVED" if result["release_approved"] else "RESUMABLE")
    save(root/"result.json",result)
    return result
