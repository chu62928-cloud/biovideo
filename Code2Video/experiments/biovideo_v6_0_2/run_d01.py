"""Seed a separate D01 replay; preserve the frozen evidence and first approved scene."""
import argparse
import fcntl
import json
import os
import shutil
import sys
from pathlib import Path
from urllib.parse import urlparse

from biology_expert.product_v6 import LessonRun
from biology_expert.state import digest
from biology_expert.v6_models import add_limit_arguments, limit_overrides
from biology_expert.v6_state import load, save


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prior", type=Path, required=True)
    parser.add_argument("--past-diagram", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--settings", type=Path, required=True)
    parser.add_argument("--wan-config", type=Path, required=True)
    add_limit_arguments(parser)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    sys.path.insert(0, str(here.parent / "biovideo_v6_0_1"))
    from resume_d01 import seed_run
    for line in args.settings.read_text().splitlines():
        if line.strip() and not line.lstrip().startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())
    host = urlparse(load(args.wan_config)["base_url"]).hostname
    if not host or not host.endswith(".cn-beijing.maas.aliyuncs.com"):
        raise ValueError("Invalid Wan workspace")
    os.environ.setdefault("WAN_WORKSPACE_ID", host.split(".")[0])
    os.environ["QWEN_MODEL"] = os.environ.get("BIOVIDEO_QWEN_MODEL", "qwen3.8-27b")

    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=True)
    with (root / "run.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        seed_run(args.prior.resolve(), root)
        task = load(root / "task.json")
        overrides = limit_overrides(args)
        existing = (root / "polish_seed.json").exists()
        if existing and overrides and overrides != task.get("budget_overrides", {}):
            raise ValueError("Resume with the recorded limits")
        if not existing:
            task["budget_overrides"] = overrides
            save(root / "task.json", task)
            plan = load(root / "storyboard.json")
            diagram, vessel = plan["scenes"][1:]
            diagram["diagram_labels"] = ["Biconcave Disk", "Sphere", "O₂"]
            diagram["design"] = (
                "Side-by-side schematic. A shallow-centered disc silhouette and a sphere with one "
                "outline and uniform translucent fill are present at time zero. Every oxygen tracer "
                "is the same gold color and visibly crosses a membrane. The left side shows more "
                "active sites qualitatively. Use the approved labels, no axes or measured values."
            )
            vessel["design"] = (
                "Continuous smooth translucent horizontal vessel with a narrowed middle. "
                "One red cell visibly inside the left lumen folds through the narrow middle, "
                "unfolds downstream and holds a visible biconcave profile. Locked view."
            )
            vessel["observable_contract"]["initial_state"] = (
                "One biconcave red cell inside the wide left lumen of one continuous "
                "semi-transparent smooth horizontal vessel, narrowed at the middle."
            )
            save(root / "storyboard.json", plan)
            scene2 = root / "scenes/scene_02"
            previous = load(args.past_diagram / "result.json")["scenes"]["scene_02"]
            before = args.past_diagram / previous["contact_sheet"]
            shutil.copy2(before, scene2 / "before_v6/contact_sheet.jpg")
            save(scene2 / "before_v6/prior_evaluation.json", previous)
            shutil.copy2(here / "diagram_scene02.py", scene2 / "diagram_template.py")
            record = {"storyboard_sha256": digest(root / "storyboard.json"),
                      "diagram_sha256": digest(scene2 / "diagram_template.py"),
                      "prior_diagram_sheet_sha256": digest(before)}
            LessonRun(root, task).state.event("polish_seed", "VERIFIED", record)
            save(root / "polish_seed.json", record)
        print(json.dumps(LessonRun(root, task).run(), ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
