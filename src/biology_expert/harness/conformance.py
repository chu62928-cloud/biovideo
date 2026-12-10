"""Trusted conformance checks run inside the renderer sandbox against encoded video."""
from copy import deepcopy
from time import monotonic
from traceback import format_exc

from ..overlay_composer import FPS, STAGE_HEIGHT, TITLE_HEIGHT, WIDTH, OverlayComposer, encode_args, ffmpeg
from ..parametric_scene import RasterScene, Samples
from ..scene_critic import l0_check

CHECKS = ("contract", "positive", "frozen", "reversed", "blank")
DURATION = 6


def require_audit(report):
    if not isinstance(report, dict) or type(report.get("passed")) is not bool or not isinstance(
            report.get("events"), list) or not report["events"] or not all(
                isinstance(event, dict) and isinstance(event.get("id"), str)
                and type(event.get("passed")) is bool for event in report["events"]):
        raise ValueError("audit must report a boolean passed and nonempty events with id and boolean passed")
    return report


def conformance_passed(report):
    checks = report.get("checks")
    return (report.get("passed") is True and isinstance(checks, dict) and checks.keys() == set(CHECKS)
            and all(isinstance(row, dict) and row.get("passed") is True for row in checks.values()))


def verify(candidate, root, ctx, example_spec=None):
    start = monotonic()
    results = dict.fromkeys(CHECKS)
    evidence = {}
    attempted = None

    def run(name, check):
        nonlocal attempted
        attempted = name
        started = monotonic()
        row = results[name] = {"passed": False, "error": None, "audit_events": []}
        try:
            check(row)
            row["passed"] = True
        except Exception as exc:
            row.update(error=f"{type(exc).__name__}: {exc}", traceback=format_exc(limit=7)[-4500:])
        row["elapsed_s"] = round(monotonic() - started, 3)

    def contract(row):
        ir = candidate.validate(deepcopy(candidate.EXAMPLE_SPEC if example_spec is None else example_spec),
                                labels_required=True)
        if not isinstance(ir, dict) or ir.get("archetype") != candidate.NAME:
            raise ValueError("validate must return the normalized example with its archetype")
        labels = [event["text"] for event in ir.get("label_events", [])]
        if not labels or any(not isinstance(label, str) or not label.strip() for label in labels):
            raise ValueError("Example needs nonempty label_events for conformance")
        try:
            candidate.validate({})
        except ValueError:
            evidence.update(ir=ir, labels=labels)
            row.update(valid_example=True, empty_rejected=True)
            return
        raise ValueError("validate({}) must raise ValueError")

    def positive(row):
        scene = dict(scene_id="scene_01", duration=DURATION, title="Conformance Test",
                     archetype=candidate.NAME, diagram_labels=evidence["labels"],
                     states=[dict(state_id="start", start=0, end=3, condition_label="Starting state"),
                             dict(state_id="end", start=3, end=6, condition_label="Ending state")],
                     captions=[dict(start=0, end=3, text="Follow the initial change."),
                               dict(start=3, end=6, text="Compare the resulting position.")])
        renderer = candidate.compile_ir(evidence["ir"], scene, root, ctx)
        if type(renderer) is not RasterScene:
            raise ValueError("Use compile_scene to construct the raster renderer")
        raw = renderer.render(root)
        movie, layout = OverlayComposer().compose(scene | {"measured_diagram": True, "flow_layout": True},
                                                  raw, DURATION, root)
        if movie is None:
            row["layout"] = layout
            raise ValueError("Positive fixture failed overlay layout")
        positive_video = root / "positive.mp4"
        movie.rename(positive_video)

        def audit(video, registry):
            report = require_audit(candidate.audit(video, deepcopy(registry)))
            row["audit_events"] = report["events"]
            row["audit_passed"] = report["passed"]
            return report

        check = l0_check(positive_video, raw, DURATION, layout, registered_audit=audit)
        row["l0"] = check
        if not check["passed"] or row.get("audit_passed") is not True:
            raise ValueError(f"Positive L0 or plugin audit failed: {check['checks']}; {check['error']}")
        samples = Samples(positive_video)
        try:
            row["label_checks"] = samples.labels(renderer.registry)
            if len(row["label_checks"]) != len(evidence["labels"]) or not all(
                    event["passed"] for event in row["label_checks"]):
                raise ValueError("The example labels must be visible at the declared onsets")
            if samples.count != FPS * DURATION:
                raise ValueError(f"Expected {FPS * DURATION} frames, decoded {samples.count}")
            evidence.update(video=positive_video, frames=samples.count, registry=renderer.registry)
        finally:
            samples.cap.release()

    def negative(name, filter_chain, row):
        target = root / (name + ".mp4")
        ffmpeg("-y", "-filter_threads", 1, "-threads", 1, "-i", evidence["video"], "-vf", filter_chain,
               "-frames:v", evidence["frames"], *encode_args(), target)
        samples = Samples(target)
        try:
            if samples.count != evidence["frames"]:
                raise ValueError(f"Perturbation changed the frame count to {samples.count}")
            samples.frame(0)
            samples.frame(1)
        finally:
            samples.cap.release()
        report = require_audit(candidate.audit(target, deepcopy(evidence["registry"])))
        row.update(audit_passed=report["passed"], audit_events=report["events"])
        if report["passed"] is not False:
            raise ValueError(f"Plugin audit accepted the {name} perturbation")

    run("contract", contract)
    if results["contract"]["passed"]:
        run("positive", positive)
    if "video" in evidence:
        run("frozen", lambda row: negative("frozen", f"trim=end_frame=1,tpad=stop_mode=clone:stop={evidence['frames']-1}", row))
        run("reversed", lambda row: negative("reversed", "reverse", row))
        run("blank", lambda row: negative(
            "blank", f"drawbox=x=0:y={TITLE_HEIGHT}:w={WIDTH}:h={STAGE_HEIGHT}:color=black:t=fill", row))
    for index, name in enumerate(CHECKS, 1):
        if results[name] is None:
            results[name] = {"passed": False, "error": f"Prerequisite {attempted} failed",
                             "audit_events": [], "elapsed_s": 0, "skipped": True}
        results[name]["check"] = index
    return {"passed": all(row["passed"] for row in results.values()), "checks": results,
            "elapsed_s": round(monotonic() - start, 3)}
