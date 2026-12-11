"""Trusted conformance checks run inside the renderer sandbox against encoded video."""
from copy import deepcopy
from time import monotonic
from traceback import format_exc

from ..overlay_composer import FPS, STAGE_HEIGHT, TITLE_HEIGHT, WIDTH, OverlayComposer, encode_args, ffmpeg
from ..parametric_scene import RasterScene, Samples
from ..scene_critic import l0_check
from .sdk_reference import sdk_error_hint
from .behavior_checks import (
    BEHAVIOR_CHECKS, PROBE_NAMES, TIMES, build_stage_roi_mask, counterfactual_control,
    measure, midstate_hold, multi_frame_disjoint_groups, read_probe, substate_absence,
)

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


def _run_check(name, check, *, diagnose=False):
    started = monotonic()
    row = {"check": CHECKS.index(name) + 1, "passed": False, "error": None, "audit_events": []}
    try:
        check(row)
        row["passed"] = True
    except Exception as exc:
        row.update(error=f"{type(exc).__name__}: {exc}", traceback=format_exc(limit=7)[-4500:])
        if diagnose and (hint := sdk_error_hint(exc)):
            row["sdk_hint"] = hint
            row["error"] += " " + hint
    row["elapsed_s"] = round(monotonic() - started, 3)
    return row


def _skipped(name, prerequisite):
    return {"check": CHECKS.index(name) + 1, "passed": False, "error": f"Prerequisite {prerequisite} failed",
            "audit_events": [], "elapsed_s": 0, "skipped": True}


def validated_primitive_ir(candidate, ir, *, labels_required=False):
    """Restore the verified envelope for persisted IR and compiler inputs."""
    validated = candidate.validate(ir, labels_required=labels_required)
    if callable(getattr(candidate, "validate_payload", None)):
        return validated | {"archetype": candidate.NAME}
    return validated


def fast_contract_and_dry_run(candidate, root, ctx, example_spec=None):
    """Stage A runs the actual compiler and two endpoint frames without encoding video."""
    prepared = None

    def contract(row):
        nonlocal prepared
        example = candidate.EXAMPLE_SPEC if example_spec is None else example_spec
        ir = validated_primitive_ir(candidate, deepcopy(example), labels_required=True)
        if not isinstance(ir, dict) or ir.get("archetype") != candidate.NAME:
            raise ValueError("validate must return the normalized example with its archetype")
        labels = [event["text"] for event in ir.get("label_events", [])]
        if not labels or any(not isinstance(label, str) or not label.strip() for label in labels):
            raise ValueError("Example needs nonempty label_events for conformance")
        row["valid_example"] = True
        if callable(getattr(candidate, "validate_payload", None)):
            try:
                candidate.validate(deepcopy(example) | {"archetype": ""})
            except ValueError:
                row["wrong_archetype_rejected"] = True
            else:
                raise ValueError("validate must reject a mismatched archetype")
        try:
            candidate.validate({})
        except ValueError:
            row["empty_rejected"] = True
        else:
            raise ValueError("validate({}) must raise ValueError")

        scene = dict(scene_id="scene_01", duration=DURATION, title="Conformance Test",
                     archetype=candidate.NAME, diagram_labels=labels,
                     states=[dict(state_id="start", start=0, end=3, condition_label="Starting state"),
                             dict(state_id="end", start=3, end=6, condition_label="Ending state")],
                     captions=[dict(start=0, end=3, text="Follow the initial change."),
                               dict(start=3, end=6, text="Compare the resulting position.")])
        renderer = candidate.compile_ir(ir, scene, root, ctx)
        if type(renderer) is not RasterScene:
            raise ValueError("Use compile_scene to construct the raster renderer")
        row["dry_run_frames"] = []
        probe = RasterScene(renderer.frame, deepcopy(renderer.registry))
        for t in (0.0, 1.0):
            probe.image(t)
            row["dry_run_frames"].append(t)
        prepared = scene, renderer

    return _run_check("contract", contract, diagnose=True), prepared


def full_video_conformance(candidate, root, prepared):
    """Stage B verifies the encoded example and all three perturbations."""
    scene, renderer = prepared
    evidence = {}

    def positive(row):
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
            if len(row["label_checks"]) != len(scene["diagram_labels"]) or not all(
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

    results = {"positive": _run_check("positive", positive)}
    if "video" in evidence:
        results["frozen"] = _run_check("frozen", lambda row: negative(
            "frozen", f"trim=end_frame=1,tpad=stop_mode=clone:stop={evidence['frames']-1}", row))
        results["reversed"] = _run_check("reversed", lambda row: negative("reversed", "reverse", row))
        results["blank"] = _run_check("blank", lambda row: negative(
            "blank", f"drawbox=x=0:y={TITLE_HEIGHT}:w={WIDTH}:h={STAGE_HEIGHT}:color=black:t=fill", row))
    else:
        results.update({name: _skipped(name, "positive") for name in CHECKS[2:]})
    return results


def verify(candidate, root, ctx, example_spec=None):
    started = monotonic()
    contract, prepared = fast_contract_and_dry_run(candidate, root, ctx, example_spec)
    if contract["passed"]:
        video = full_video_conformance(candidate, root, prepared)
        failed_stage = None if all(row["passed"] for row in video.values()) else "stage_b"
    else:
        video = {name: _skipped(name, "contract") for name in CHECKS[1:]}
        failed_stage = "stage_a"
    return {"passed": failed_stage is None, "failed_stage": failed_stage,
            "checks": {"contract": contract, **video}, "elapsed_s": round(monotonic() - started, 3)}
