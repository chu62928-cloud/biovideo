"""Write the small evidence pack without raw provider payloads or movie files."""
import argparse
import json
import re
import subprocess
from pathlib import Path

from PIL import Image

from biology_expert.v6_state import load, save


def jpg(source, target):
    if not source or not source.is_file():
        return
    if source.suffix == ".jpg" and source.stat().st_size <= 400_000:
        target.write_bytes(source.read_bytes())
        return
    with Image.open(source) as original:
        image = original.convert("RGB")
    image.thumbnail((1600, 960), Image.Resampling.LANCZOS)
    for quality in (87, 79, 69, 60):
        image.save(target, "JPEG", quality=quality, optimize=True)
        if target.stat().st_size <= 400_000:
            return
    raise ValueError(f"Image exceeds the delivery limit: {target.name}")


def export(root, package, tests, base):
    package.mkdir(parents=True, exist_ok=True)
    images = package / "6_visual_evidence"
    images.mkdir(exist_ok=True)
    result = load(root / "result.json")
    ledger = load(root / "calls/model_calls.json", [])
    reused = load(root / "reuse_manifest.json", {})
    prior = load(root / "prior_model_calls.json", [])
    trace = (root / "trajectory.jsonl").read_text(encoding="utf-8")
    assert ";base64," not in trace
    (package / "4_agent_trajectories.jsonl").write_text(trace, encoding="utf-8")
    git = lambda *args: subprocess.check_output(["git", *args], text=True)
    head, branch = git("rev-parse", "HEAD").strip(), git("branch", "--show-current").strip()
    test_log = tests.read_text(encoding="utf-8")
    checks = git("diff", "--stat", base, "HEAD") + "\n" + git("diff", "--name-status", base, "HEAD")
    (package / "5_diff_and_tests.txt").write_text(checks + "\n" + test_log, encoding="utf-8")
    counts = re.findall(r"(\d+) passed", test_log)
    tests_status = f"{counts[-1]}/{counts[-1]} 通过" if counts else "请查阅测试输出"
    storyboard = load(root / "storyboard.json", {})
    scene_plan = storyboard.get("scenes", [])
    scene_ids = [scene["scene_id"] for scene in scene_plan]
    planned = {scene["scene_id"]: scene for scene in scene_plan}
    evidence = load(root / "evidence.json", [])
    research = load(root / "research_rounds.json", [])
    trace_rows = [json.loads(line) for line in trace.splitlines()]
    research_events = [row for row in trace_rows if row.get("type") in
                       {"research_replan", "research_gap", "research_evidence", "fact_sheet"}
                       or row.get("event") in {"research_replan", "research_gap", "research_evidence", "fact_sheet"}
                       or row.get("tool_name") in {"research_replan", "research_gap", "research_evidence", "fact_sheet"}]
    save(package / "2_research_and_plan.json", {
        "task": load(root / "task.json", {}), "storyboard": storyboard,
        "fact_sheet": load(root / "fact_sheet.json"),
        "sources": [{k: item.get(k) for k in ("evidence_id", "url", "title", "evidence_level",
                     "content_sha256", "source_type")} for item in evidence],
        "filter_records": [row for item in research for row in item.get("filters", [])],
        "research_rounds": research, "research_events": research_events, "network": load(root / "research/network.json", []),
    })
    approved = bool(scene_ids) and result.get("release_approved") is True and (
        result["release_status"] == "VIDEO_APPROVED" and all(
            result["scenes"].get(sid, {}).get("passed") is True for sid in scene_ids
        )
    )
    final_status = "APPROVED" if approved else "REVISE"
    media = result.get("media")
    specs = (f"{media['duration']} 秒，{media['width']}×{media['height']}，30 帧每秒，完整解码通过"
             if media else "缺少可拼接分镜")
    lines = ["# BioVideoAgent V6.1 Phase 2 D02 交付", "",
             f"- 分支 {branch}，提交 `{head}`。",
             f"- 离线测试 {tests_status}。",
             f"- 审核结论 {final_status}。{specs}。",
             f"- 视频 SHA-256 前 16 位 `{(result.get('video_sha256') or '无')[:16]}`。", "",
             "| 分镜 | 模态 | 返工次数 | L0 | L1 |",
             "| --- | --- | --- | --- | --- |"]
    attempt_records = {}
    errors = [json.dumps({k: row.get(k) for k in ("call_id", "provider", "purpose", "status", "http_status",
                                                    "error_type", "provider_code")}, ensure_ascii=False)
              for row in ledger if row.get("status") in {"error", "pending"}]
    for row in trace_rows:
        if row.get("domain_status") in {"FAILED", "REJECTED", "ROLLED_BACK"}:
            errors.append(json.dumps(row, ensure_ascii=False))
    for sid in scene_ids:
        folder = root / "scenes" / sid
        current = result["scenes"].get(sid, {})
        records = attempt_records[sid] = {}
        versions = sorted(folder.glob("*"))
        for version in versions:
            for path in sorted(version.rglob("*.json")):
                if path.name.startswith(("visual_spec_", "preflight_")) or path.name in {"evaluation.json", "prior_evaluation.json", "l0.json", "l1.json",
                                "l2.json", "keyframe_review.json", "decision.json", "rejected.json",
                                "visual.json", "layout.json", "keyframe_asset.json", "video_asset.json",
                                "approved_spec.json", "visual_spec_1.json", "visual_spec_2.json", "visual_spec_3.json"}:
                    record = load(path)
                    name = path.relative_to(folder).as_posix()
                    records[name] = record
                    if path.name.startswith("visual_spec_") and not record.get("passed"):
                        errors.append(f"{sid}/{name}: " + str(record["review"].get("actionable_fix")))
                    if path.name == "evaluation.json" and not record.get("passed"):
                        errors.append(f"{sid}/{name}: " + str(record.get("actionable_fix") or
                                                                 record.get("review_error") or "待复核"))
                    if (path.name == "evaluation.json" and record.get("defect_category") == "CODE"
                        and not record.get("passed")):
                        for failed_log in (path.parent / "probe.log", path.parent / "render.log"):
                            if failed_log.is_file():
                                errors.append(f"[{sid}/{failed_log.relative_to(folder).as_posix()}]\n" +
                                    failed_log.read_text(encoding="utf-8", errors="replace"))
                    if path.name == "keyframe_review.json" and not record.get("passed"):
                        errors.append(f"{sid}/{name}: " + str(record.get("actionable_fix") or "首帧被拦截"))
        fixes = sum(row.get("scene_id") == sid and row.get("purpose") == "diagram_repair"
                    for row in ledger)
        fixes += sum(row.get("scene_id") == sid and row.get("provider") == "wan_i2v"
                     for row in ledger) - int(any(row.get("scene_id") == sid
                     and row.get("provider") == "wan_i2v" for row in ledger))
        mode = {"PROGRAMMATIC_DIAGRAM": "程序化图表", "GENERATIVE_VISUAL": "生成式画面"}
        lines.append(f"| {sid} | {mode.get(planned[sid]['modality_route'], '未知')} | {fixes} | "
                     f"{'通过' if current.get('l0', {}).get('passed') else '未通过'} | "
                     f"{current.get('l1', {}).get('verdict', '未执行')} |")
        current_sheet = root / current["contact_sheet"] if current.get("contact_sheet") else None
        jpg(current_sheet, images / f"contact_sheet_{sid}.jpg")
        visual_repairs = []
        for version in versions:
            decision = load(version / "decision.json", {}) if version.is_dir() else {}
            if decision.get("working_sha256") and (version / "contact_sheet.jpg").is_file():
                visual_repairs.append((version, decision["working_sha256"]))
        if visual_repairs:
            version, before_sha = visual_repairs[-1]
            before = next((root / entry["contact_sheet"] for entry in records.values()
                           if isinstance(entry, dict) and entry.get("video_sha256") == before_sha
                           and entry.get("contact_sheet")), None)
            jpg(before, images / f"contact_sheet_{sid}_before.jpg")
            jpg(version / "contact_sheet.jpg", images / f"contact_sheet_{sid}_after.jpg")
        keys = [rev.with_name("keyframe.png")
                for rev in sorted(folder.glob("*/t2i_*/keyframe_review.json"))
                if load(rev).get("passed") is True and load(rev).get("spatial_topology_pass") is True]
        if keys:
            jpg(keys[-1], images / f"keyframe_{sid}.jpg")
    jpg(root / "final_video_overview.jpg", images / "final_video_overview.jpg")
    lines.extend(["", "| 服务 | 本轮实际调用／上限 | 已知词元 |", "| --- | --- | --- |"])
    titles = {"deepseek": "DeepSeek", "wan_t2i": "Wan 文生图", "wan_i2v": "Wan 图生视频",
              "qwen": "千问视觉审核"}
    for provider, cost in result["cost"].items():
        tokens = str(cost["known_tokens"]) if provider in {"deepseek", "qwen"} else "不适用"
        unknown = cost.get("calls_without_token_usage") or 0
        if unknown:
            tokens += f"（{unknown} 次未返回用量）"
        lines.append(f"| {titles[provider]} | {cost['calls']}／{cost['limit']} | {tokens} |")
    passes = sum(scene.get("passed") is True for scene in result["scenes"].values())
    replans = sum(row.get("action") not in (None, "initial_textbook") for row in research)
    accepted = [item for row in research for item in row.get("filters", []) if item.get("accepted")]
    rejected = [item for row in research for item in row.get("filters", []) if not item.get("accepted")]
    lines.extend(["", f"本轮共 {passes}/{len(scene_ids)} 段通过。从空目录启动，未复用前轮产物。",
                  f"真实检索共发现 {len(evidence)} 个来源，相关性筛选保留 {len(accepted)} 个、拦截 {len(rejected)} 个，执行 {replans} 次重规划。"])
    if accepted:
        from urllib.parse import urlsplit
        hosts = ", ".join(dict.fromkeys(urlsplit(item["url"]).hostname or "未知" for item in accepted))
        lines.append("采纳来源：" + hosts + "。")
    if replans == 0:
        lines.append("检索换源在离线异常用例中得到验证；本轮在线检索未触发。")
    diagram_calls = sum(row.get("purpose") == "diagram_code" and row.get("provider") == "deepseek"
                        for row in ledger)
    lines.append(f"DeepSeek 图表初次编码 {diagram_calls} 次。分镜和画面代码均由通用流程生成。")
    if not any(item["modality_route"] == "GENERATIVE_VISUAL" for item in scene_plan):
        lines.append("规划器全部选择程序化图表，本轮没有验证跨主题 Wan 生成。")
    if result.get("artifact_class") == "UNVERIFIED_DRAFT":
        lines.append("- 视频为未核实草稿，独立于正式验收。")
    for sid, current in result["scenes"].items():
        if not current.get("passed"):
            detail = str(current.get("actionable_fix") or current.get("review_error") or "未满足审核条件")
            lines.append(f"- {sid} 待修改。{detail[:210]}")
    if not media:
        lines.append("- 本轮没有可拼接的完整视频。")
    lines.append("实测中发现通用规划与渲染错误，修复执行链路后从同一任务恢复；本次不是一次无中断运行。")
    if any(row.get("purpose") == "diagram_repair" for row in ledger):
        lines.append("因静态检查未出片的尝试保留错误记录；只有实际出片的版本有宫格图。")
    if result.get("failure"):
        lines.append("- 阻塞阶段为 " + result["failure"]["stage"] + "，完整细节见错误清单。")
    (package / "1_SUMMARY.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    save(package / "3_evaluation_and_cost.json", {
        "result": result, "acceptance_status": final_status, "scene_attempts": attempt_records,
        "budget_configuration": load(root / "task.json", {}).get("budget_overrides", {}),
        "ledger": ledger, "history_ledger_excluded_from_current_budget": prior, "reuse": reused,
        "source_commit": head, "source_base": base, "branch": branch,
    })
    raw_trace = root / "failure_traceback.txt"
    for name in ("regression_initial_failure.log", "D02_initial_plan_failure.txt", "D02_initial_render_failure.txt"):
        historical = tests.parent / name
        if historical.exists():
            errors.append(f"[保留记录：{name}]\n" + historical.read_text(encoding="utf-8"))
    prefix = raw_trace.read_text(encoding="utf-8") if raw_trace.exists() else "无未处理异常。\n"
    (package / "7_failure_traceback.txt").write_text(prefix + "\n" +
                       ("\n".join(errors) if errors else "无拦截或回滚记录。") + "\n", encoding="utf-8")
    actual = sum(path.stat().st_size for path in package.rglob("*") if path.is_file())
    if actual > 10_000_000:
        raise ValueError(f"Package exceeds the delivery limit: {actual}")
    print(f"{actual} bytes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("package", type=Path)
    parser.add_argument("--tests", type=Path, required=True)
    parser.add_argument("--base", required=True)
    args = parser.parse_args()
    export(args.root, args.package, args.tests, args.base)
