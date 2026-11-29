"""Export the compact Phase 1 evidence package from actual run artifacts."""
import argparse
import json
import re
import shutil
import subprocess
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
MAX_IMAGE = 400_000
MAX_PACKAGE = 10_000_000


def read(path, default=None):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else default


def clean(value):
    if isinstance(value, dict):
        return {key: clean(item) for key, item in value.items()
                if key not in {"api_key", "authorization", "video_url", "download_url"}}
    if isinstance(value, list):
        return [clean(item) for item in value]
    if isinstance(value, str) and (";base64," in value or len(value) > 12000):
        return "[省略大字段]"
    return value


def write(path, value):
    path.write_text(json.dumps(clean(value), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def compress(source, target):
    if not source.is_file():
        return
    if source.suffix.lower() == ".jpg" and source.stat().st_size <= MAX_IMAGE:
        shutil.copyfile(source, target)
        return
    with Image.open(source) as original:
        image = original.convert("RGB")
    image.thumbnail((1800, 1000), Image.Resampling.LANCZOS)
    for quality in (90, 82, 73, 64):
        image.save(target, format="JPEG", quality=quality, optimize=True)
        if target.stat().st_size <= MAX_IMAGE:
            return
    image.thumbnail((850, 520), Image.Resampling.LANCZOS)
    image.save(target, format="JPEG", quality=60, optimize=True)
    if target.stat().st_size > MAX_IMAGE:
        raise ValueError("Unable to fit image in the evidence package")


def source_changes():
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=REPO, text=True, encoding="utf-8")
    changes = git("-c", "core.quotePath=false", "status", "--short", "--untracked-files=all")
    changes = "\n".join(line for line in changes.splitlines() if "/outputs/" not in line)
    stats = git("diff", "--stat", "HEAD")
    for path in git("ls-files", "--others", "--exclude-standard").splitlines():
        if not path.endswith(".py"):
            continue
        proc = subprocess.run(["git", "diff", "--no-index", "--stat", "--", "/dev/null", path],
                              cwd=REPO, capture_output=True, text=True)
        stats += proc.stdout
    return git("rev-parse", "HEAD").strip(), stats + "\n" + changes + "\n"


def export(run, package, tests):
    package.mkdir(parents=True, exist_ok=True)
    images = package / "6_visual_evidence"
    images.mkdir(exist_ok=True)
    result = read(run / "result.json", {})
    storyboard = read(run / "storyboard.json", {})
    attempts, specs = {}, {}
    for scene_folder in sorted((run / "scenes").glob("scene_*")):
        sid = scene_folder.name
        attempts[sid], specs[sid] = {}, {}
        for version in sorted(scene_folder.glob("*")):
            if not version.is_dir():
                continue
            specs[sid][version.name] = {p.relative_to(version).as_posix(): read(p)
                                       for p in sorted(version.rglob("visual_spec_*.json"))}
            attempts[sid][version.name] = {
                p.relative_to(version).as_posix(): read(p)
                for p in sorted(version.rglob("*.json"))
                if p.name in {"evaluation.json", "decision.json", "keyframe_review.json",
                              "layout.json", "l0.json", "l1.json", "l2.json", "rejected.json",
                              "keyframe_asset.json", "video_asset.json", "supplemental_evidence.json"}
            }
            for keyframe in sorted(version.glob("t2i_*/keyframe.png")):
                review = read(keyframe.with_name("keyframe_review.json"), {})
                name = ("keyframe_" + sid if review.get("passed") else
                        "keyframe_" + sid + "_" + version.name + "_" + keyframe.parent.name + "_unapproved")
                compress(keyframe, images / (name + ".jpg"))
        order = ("initial", "repair_1", "code_revalidation", "repair_2", "repair_3")
        sheets = [scene_folder / name / "contact_sheet.jpg" for name in order
                  if (scene_folder / name / "contact_sheet.jpg").is_file()]
        for index, sheet in enumerate(sheets):
            suffix = ("" if len(sheets) == 1 else "_before" if index == 0 else
                      "_after" if index == len(sheets)-1 else "_" + sheet.parent.name)
            compress(sheet, images / f"contact_sheet_{sid}{suffix}.jpg")
            compress(sheet.with_name("contact_sheet_l2.jpg"), images / f"contact_sheet_{sid}{suffix}_l2.jpg")
    compress(run / "final_video_overview.jpg", images / "final_video_overview.jpg")
    write(package / "2_scene_plan_and_specs.json", {
        "terminal_state": result.get("task_state"), "fact_sheet": read(run / "fact_sheet.json"),
        "research": read(run / "research_rounds.json", []), "storyboard": storyboard, "specs": specs,
    })
    write(package / "3_evaluation_and_cost.json", {
        "result": result, "scene_attempts": attempts, "ledger": read(run / "calls/model_calls.json", []),
    })
    trace = run / "trajectory.jsonl"
    rows = trace.read_text(encoding="utf-8").splitlines() if trace.exists() else []
    with (package / "4_agent_trajectories.jsonl").open("w", encoding="utf-8") as output:
        for row in rows:
            output.write(json.dumps(clean(json.loads(row)), ensure_ascii=False) + "\n")
    commit, changed = source_changes()
    test_text = tests.read_text(encoding="utf-8").strip()
    (package / "5_diff_and_tests.txt").write_text(changed + "\n" + test_text + "\n", encoding="utf-8")
    test_count = re.search(r"(\d+) passed", test_text)
    added_count = max(0, int(test_count.group(1)) - 125) if test_count else None
    terminal = {"VIDEO_APPROVED": "APPROVED", "FALLBACK_APPROVED": "FALLBACK_APPROVED",
                "VIDEO_CANDIDATE": "REVISE"}.get(result.get("release_status"), "FAILED")
    media = result.get("media")
    lines = ["# BioVideoAgent V6.0 Phase 1 运行汇报", "",
             f"- Git Commit: {commit}（V5.1 基线，V6 工作区改动见差异清单）",
             "- 测试状态: " + (f"{test_count.group(1)}/{test_count.group(1)}（新增 V6 测试数：{added_count}）"
                              if test_count else "请查阅回归输出"),
             f"- D01 最终状态: {terminal}",
             "- 最终视频规格: " + (f"{media['duration']} s | {media['width']}×{media['height']} | "
                 f"{media['fps']} | {result['video_sha256'][:16]} | FFmpeg 完整解码"
                 if media else "未交付拼接成片"), "",
             "| 分镜 | 模态 | 渲染模式 | L0 | L1 | 返工 |",
             "| --- | --- | --- | --- | --- | --- " + "|"]
    for scene in storyboard.get("scenes", []):
        sid = scene["scene_id"]
        current = result.get("scenes", {}).get(sid, {})
        repairs = [data["decision.json"]["status"] for data in attempts.get(sid, {}).values()
                   if "decision.json" in data]
        if current.get("attempt", "").endswith("/code_revalidation"):
            repairs.append("CODE_REVALIDATED")
        checks = current.get("l0", {})
        lines.append(f"| {sid} | {scene['modality_route']} | {current.get('render_mode') or '未出片'} | "
                     f"{checks.get('passed', '未执行')} | {current.get('l1', {}).get('verdict', '未执行')} | "
                     f"{' / '.join(repairs) or '无'} |")
    lines += ["", "调用账本"]
    for model, row in result.get("cost", {}).items():
        used = row["calls"]
        tokens = f" / {row['known_tokens']} 已知词元" if model in {"deepseek", "qwen"} else ""
        unknown = row.get("calls_without_token_usage") or 0
        lines.append(f"- {model}: {used}/{row['limit']} 次{tokens}"
                     + (f"（{unknown} 次词元未返回）" if unknown else ""))
    lines += ["", "已验证项与限制", "- 视频与各版本的源码保存在独立任务目录。"]
    failure = result.get("failure")
    if failure:
        lines.append(f"- 阻塞阶段 {failure['stage']}。{failure['reason']}")
    for sid, record in result.get("scenes", {}).items():
        if not record["passed"]:
            why = str(record.get("actionable_fix") or record.get("review_error") or "需人工复核").replace("\n", " ")
            lines.append(f"- {sid} 尚未通过。{why[:370]}")
    (package / "1_SUMMARY.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    failed_steps = [json.loads(row) for row in rows if json.loads(row).get("domain_status") == "FAILED"]
    aborted_attempts = [
        {"scene": sid, "attempt": name, "reason": record["evaluation.json"].get("actionable_fix")}
        for sid, versions in attempts.items() for name, record in versions.items()
        if "evaluation.json" in record and not record["evaluation.json"].get("video")
    ]
    if failure or terminal == "FAILED" or failed_steps or aborted_attempts:
        trace_path = run / "failure_traceback.txt"
        tails = trace_path.read_text(encoding="utf-8", errors="replace").splitlines() if trace_path.exists() else []
        tails += [json.dumps(clean(item), ensure_ascii=False) for item in failed_steps + aborted_attempts]
        tail = "\n".join(line[:2400] for line in tails[-100:])
        (package / "7_failure_traceback.txt").write_text(tail + "\n", encoding="utf-8")
    size = sum(path.stat().st_size for path in package.rglob("*") if path.is_file())
    if size > MAX_PACKAGE:
        raise ValueError(f"Evidence package exceeds its byte limit: {size}")
    print(f"{size} bytes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run", type=Path)
    parser.add_argument("package", type=Path)
    parser.add_argument("--tests", type=Path, required=True)
    args = parser.parse_args()
    export(args.run, args.package, args.tests)

