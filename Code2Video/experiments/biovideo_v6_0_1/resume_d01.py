"""Resume a distinct evaluation using verified assets from the completed V6 run."""
import argparse
import fcntl
import json
import os
import shutil
from pathlib import Path
from urllib.parse import urlparse

from biology_expert.code2video_adapter import probe
from biology_expert.product_v6 import LessonRun
from biology_expert.state import digest
from biology_expert.v6_state import load, save


def seed_run(prior, root):
    manifest_path = root / "reuse_manifest.json"
    if manifest_path.exists():
        manifest = load(manifest_path)
        if manifest["source"] != str(prior):
            raise ValueError("Retry source does not match the original source")
        if (digest(root / "fact_sheet.json") != manifest["fact_sheet"]["file_sha256"]
            or digest(root / manifest["scene_01"]["video"]) != manifest["scene_01"]["video_sha256"]
            or digest(root / manifest["scene_01"]["contact_sheet"]) != manifest["scene_01"]["sheet_sha256"]
            or digest(root / manifest["scene_01"]["attempt"] / "evaluation.json")
               != manifest["scene_01"]["review_sha256"]):
            raise ValueError("Reused artifacts changed")
        return manifest
    facts = load(prior / "fact_sheet.json")
    old_plan = load(prior / "storyboard.json")
    task = load(prior / "task.json")
    records = load(prior / "result.json")["scenes"]
    approved = records["scene_01"]
    old_review = approved["l1"]
    fact_hash = digest(facts)
    digest_video = digest(prior / approved["video"])
    if (not facts["verified"] or old_plan["fact_sheet_sha256"] != fact_hash
        or not approved["passed"] or not approved["l0"]["passed"] or old_review["verdict"] != "PASS"
        or old_review["fact_sheet_sha256"] != fact_hash or old_review["video_sha256"] != digest_video
        or approved["video_sha256"] != digest_video):
        raise ValueError("Source fact sheet or first scene is unverified")
    probe(prior / approved["video"])
    shutil.copy2(prior / "fact_sheet.json", root / "fact_sheet.json")
    shutil.copy2(prior / "evidence.json", root / "evidence.json")
    approved_folder = root / approved["attempt"]
    approved_folder.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(prior / approved["attempt"], approved_folder, dirs_exist_ok=True)

    # Keep the accepted scene exactly as it was. Amend only the two rejected visual briefs.
    new_plan = old_plan
    scenes = {item["scene_id"]: item for item in new_plan["scenes"]}
    diagram = scenes["scene_02"]
    diagram["design"] = ("A side-by-side schematic of a biconcave disk and a similarly sized sphere, "
        "with boundaries and different interior fills. Oxygen tracer dots continuously cross each "
        "membrane, with visibly more active membrane sites on the disk side under comparable "
        "conditions. Use movement across the drawn outline and make inside/outside visibly distinct. "
        "Equal qualitative batches are fine if timing/sites show the contrast. No rate values or axes.")
    chart = diagram["observable_contract"]
    chart["visible_action"] = ("Visible oxygen tracer dots actually move across the drawn membrane "
        "into both shapes. The disk has more visibly active membrane sites over the interval.")
    chart["end_state"] = ("Crossed particles visibly remain inside both outlines, with the disk comparison "
                         "showing more exchange opportunity per volume. This is a qualitative illustration.")
    chart["forbidden_errors"] += ["Outline highlighting alone", "Dots that appear but never cross the membrane",
                                 "An asserted numeric exchange rate or particle count ratio"]
    diagram["captions"] = [
        {"text": "Similar size, different shape", "start": 0, "end": 2},
        {"text": "Oxygen crosses both membranes", "start": 2, "end": 4},
        {"text": "Disk: more surface for exchange", "start": 4, "end": 6},
    ]
    vessel = scenes["scene_03"]
    vessel["design"] = ("One locked side-on 3D shot of a single red cell inside a translucent longitudinal "
        "cutaway cross-section of a continuous vessel. The cell folds at the middle narrowing and "
        "recovers downstream. One action, no separate moving mesh; membrane flexibility demonstrates "
        "the effect of the spectrin support.")
    contract = vessel["observable_contract"]
    contract["initial_state"] = ("One biconcave red cell visibly inside the upstream wide lumen of a "
        "continuous translucent cutaway, left of the central narrowing")
    contract["visible_action"] = ("The same cell advances within the connected lumen, visibly folds "
        "through the narrowing, and unfolds inside the downstream wide lumen of the same vessel")
    contract["end_state"] = ("Inside the downstream lumen, hold the restored biconcave disk long enough "
        "to see the central depression and rim. It never becomes a sphere.")
    contract["forbidden_errors"] += ["Cell outside the lumen", "Discontinuous vessel", "Spherical final shape"]
    save(root / "task.json", task)
    save(root / "storyboard.json", new_plan)
    prior_ledgers = load(prior / "calls/model_calls.json", [])
    save(root / "prior_model_calls.json", prior_ledgers)
    for sid in ("scene_02", "scene_03"):
        previous = records[sid]
        scene_folder = root / "scenes" / sid
        history = scene_folder / "before_v6"
        history.mkdir(parents=True, exist_ok=True)
        prior_sheet = prior / previous["contact_sheet"]
        shutil.copy2(prior_sheet, history / "contact_sheet.jpg")
        save(history / "prior_evaluation.json", previous)
        old_code = prior / previous["attempt"] / "lesson.py"
        if old_code.exists():
            shutil.copy2(old_code, history / "lesson.py")
        save(scene_folder / "prior_feedback.json",
             {"actionable_fix": previous["actionable_fix"], "attempt": history.relative_to(root).as_posix(),
              "source_video_sha256": previous["video_sha256"], "before_sheet_sha256": digest(prior_sheet)})
    manifest = {
        "source": str(prior),
        "fact_sheet": {"file_sha256": digest(root / "fact_sheet.json"), "fact_sheet_sha256": fact_hash},
        "scene_01": {"video_sha256": digest_video, "video": approved["video"],
                     "contact_sheet": approved["contact_sheet"], "attempt": approved["attempt"],
                     "sheet_sha256": digest(root / approved["contact_sheet"]),
                     "review_sha256": digest(root / approved["attempt"] / "evaluation.json"),
                     "l0_pass": True, "l1_verdict": "PASS"},
        "previous_storyboard_sha256": digest(prior / "storyboard.json"),
        "updated_storyboard_sha256": digest(root / "storyboard.json"),
        "edited_scenes": ["scene_02", "scene_03"],
    }
    run = LessonRun(root, task)
    run.state.commit("scene_01", approved)
    for name, sid in (("fact_sheet", None), ("scene_01", "scene_01")):
        provenance = manifest[name] | {"source": str(prior)}
        run.models.ledger.record_reuse(name, provenance, sid)
        run.state.event("reuse", "VERIFIED", provenance, sid)
    run.state.event("scene_plan", "VERIFIED_LOCAL_REVISIONS", manifest)
    save(manifest_path, manifest)
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--prior", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--settings", type=Path, required=True)
    parser.add_argument("--wan-config", type=Path, required=True)
    args = parser.parse_args()
    for line in args.settings.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key, value)
    host = urlparse(load(args.wan_config)["base_url"]).hostname
    if not host or not host.endswith(".cn-beijing.maas.aliyuncs.com"):
        raise ValueError("Expected previously verified Wan workspace")
    os.environ.setdefault("WAN_WORKSPACE_ID", host.split(".")[0])
    os.environ["QWEN_MODEL"] = os.environ.get("BIOVIDEO_QWEN_MODEL", "qwen3.8-27b")
    args.output.mkdir(parents=True, exist_ok=True)
    with (args.output / "run.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        seed_run(args.prior.resolve(), args.output.resolve())
        run = LessonRun(args.output.resolve(), load(args.output / "task.json"))
        print(json.dumps(run.run(), ensure_ascii=False), flush=True)
