"""Deterministic video checks and one-image reviews grounded in frozen claims."""
import io
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageOps

from .code2video_adapter import probe
from .overlay_composer import ffmpeg, font, layout_report
from .scene_plan import DIAGRAM, MICRO, scene_context
from .visual_spec import MICRO_GUIDANCE
from .state import digest

MIN_PIXEL_MOTION = .00065

CATEGORIES = {"LAYOUT", "CODE", "MORPHOLOGY", "MOTION", "EVIDENCE"}


def media_metrics(video):
    raw = ffmpeg("-i", video, "-an", "-vf", "fps=6,scale=160:90,format=gray",
                 "-c:v", "rawvideo", "-threads", 1, "-f", "rawvideo", "-")
    frames = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 90, 160).astype(np.float64) / 255
    if len(frames) < 4:
        raise ValueError("Not enough frames for motion evaluation")
    left, right = frames[:-1], frames[1:]
    differences = np.abs(left - right)
    motion = float(np.quantile(differences.mean(axis=(1, 2)), .8))
    first, second = left.mean(axis=(1, 2)), right.mean(axis=(1, 2))
    lc, rc = left - first[:, None, None], right - second[:, None, None]
    covariance = (lc * rc).mean(axis=(1, 2))
    ssim = ((2*first*second + .0001) * (2*covariance + .0009)
            / ((first**2 + second**2 + .0001)
               * ((lc**2).mean(axis=(1, 2)) + (rc**2).mean(axis=(1, 2)) + .0009)))
    transitions = np.where((ssim < .30) & (differences.mean(axis=(1, 2)) > .16))[0]
    return {"motion_score": motion, "min_adjacent_ssim": float(ssim.min()),
            "jump_times": [round((int(index)+1)/6, 3) for index in transitions],
            "sampled_frames": len(frames)}


def l0_check(video, base, expected_duration, layout, canvas_audit=None):
    metrics, error = {}, None
    checks = {"decode_and_duration": False, "motion": False, "continuity": False}
    counts = layout_report(layout["elements"])
    checks["layout"] = not (layout.get("unplaced") or any(counts.values()))
    if canvas_audit is not None:
        checks["in_canvas_layout"] = (
            canvas_audit.get("pass") is True and bool(canvas_audit.get("sampling_times"))
            and not canvas_audit.get("issues")
        )
    try:
        info = probe(video)
        checks["decode_and_duration"] = (abs(info["duration"] - expected_duration) <= .12
                                         and (info["width"], info["height"], info["fps"]) == (1280, 720, "30/1"))
        metrics = media_metrics(base)
        object_motion = (canvas_audit or {}).get("object_motion", {})
        geometric = checks.get("in_canvas_layout") is True and object_motion.get("passed") is True
        pixel = metrics["motion_score"] >= MIN_PIXEL_MOTION
        checks.update(motion=pixel or geometric, continuity=not metrics["jump_times"])
        metrics.update(motion_threshold=MIN_PIXEL_MOTION, pixel_motion_pass=pixel, object_motion_pass=geometric)
    except Exception as exception:
        error = str(exception)[:1300]
    category = (None if all(checks.values()) else "LAYOUT" if not checks["layout"] or checks.get("in_canvas_layout") is False else
                "CODE" if not checks["decode_and_duration"] else "MOTION")
    return {"passed": category is None, "checks": checks, "category": category,
            "metrics": metrics, "error": error, "in_canvas": canvas_audit, **counts}


def l0_feedback(report):
    checks = report["checks"]
    notes = []
    if checks.get("motion") is False and "motion_score" in report["metrics"]:
        score = report["metrics"]["motion_score"]
        notes.append(f"The current motion_score is {score:.7f}; pixel motion requires at least "
                     f"{MIN_PIXEL_MOTION:.5f}, and the canvas probe did not verify sustained geometry motion. "
                     "Move more visible persistent particles farther across the actual boundary, or make the "
                     "physical outline visibly expand or contract together with its interior. Spread the "
                     "motion across the relevant timing window; avoid long static holds and label-only changes.")
    if checks.get("continuity") is False and report["metrics"].get("jump_times"):
        notes.append("Use continuous interpolation across the jumps at seconds "
                     + ", ".join(map(str, report["metrics"]["jump_times"])) + ".")
    if checks.get("decode_and_duration") is False:
        notes.append("Produce a decodable 1280x720 scene at 30 FPS matching the planned duration.")
    if checks.get("layout") is False:
        notes.append("Fit the caption and condition tracks within their measured safe zones.")
    if checks.get("in_canvas_layout") is False:
        for issue in report["in_canvas"].get("issues", [])[:10]:
            where = " at " + str(issue["time_s"]) + " seconds" if "time_s" in issue else ""
            objects = ", ".join(issue.get("objects", []))
            advice = {
                "low_luminance": "Use high-luminance lettering such as #FFFFFF or #E2E8F0.",
                "out_of_bounds": "Move the visible geometry inside the canvas safe area.",
                "text_shape_overlap": "Move the foreground shape away from the text.",
                "text_border_overlap": "Move the label off the container stroke.",
               "text_overlap": "Separate the visible labels.",
                "arrow_through_text": "Move the arrow path clear of the label.",
                "timeline_drift": "Match the authored motion timeline to the planned duration.",
                "missing_samples": "Keep the required states visible at their sample times.",
            }.get(issue["type"], issue.get("actionable_fix", "Correct the reported canvas issue and render again."))
            boxes = issue.get("boxes")
            if boxes and len(boxes) == 2 and len(issue.get("objects", [])) == 2:
                a, b = boxes
                label, obstacle = issue["objects"]
                coordinates = lambda box: "[" + ", ".join(f"{value:.2f}" for value in box) + "]"
                objects = f"{label!r} box={coordinates(a)}, {obstacle!r} box={coordinates(b)}"
                if issue["type"] == "text_overlap":
                    advice += (f" Move {label!r} left or {obstacle!r} right when their centers are ordered left to right; "
                               "otherwise reverse those directions. Keep at least 0.12 horizontal or 0.08 vertical clearance.")
                elif issue["type"] == "text_border_overlap":
                    advice += " Move the label inward or outward perpendicular to the intersecting edge."
                elif issue["type"] not in {"auxiliary_box_border_overlap", "particle_substructure_overlap"}:
                    advice += " Move the label above or below the swept path, clear of both bounding boxes."
            notes.append(f"Canvas {issue['type']}{where}{' (' + objects + ')' if objects else ''}. {advice}")
    return " ".join(notes + ([report["error"]] if report.get("error") else []))


def contact_sheet(items, target, columns=2):
    tile_w, tile_h, label_h = 480, 270, 32
    rows = (len(items)+columns-1)//columns
    board = Image.new("RGB", (tile_w*columns, (tile_h+label_h)*rows), "#080d15")
    draw = ImageDraw.Draw(board)
    for index, (video, time, label) in enumerate(items):
        raw = ffmpeg("-ss", f"{time:.4f}", "-i", video, "-frames:v", 1,
                     "-vf", "scale=480:-2", "-threads", 1, "-f", "image2pipe", "-vcodec", "png", "-")
        with Image.open(io.BytesIO(raw)) as actual:
            image = ImageOps.pad(actual.convert("RGB"), (tile_w, tile_h), color="#080d15")
        x, row = index % columns * tile_w, index//columns
        y = row*(tile_h+label_h)
        board.paste(image, (x, y+label_h))
        draw.text((x+10, y+4), label, fill="white", font=font(18, True))
    board.save(target, format="JPEG", quality=85, optimize=True)
    return target


def sample_sheet(video, scene, target, window=None):
    start, end = window or (0, scene["duration"])
    times = [start + (end-start)*part for part in (.025, .34, .66, .986)]
    return contact_sheet([(video, time, f"{scene['scene_id']} | {time:.2f} s (scene)")
                          for time in times], target)


def critic(models, scene, facts, sheet, video, purpose="l1_review", supplement=None, *, references=()):
    diagram = scene.get("modality_route") == DIAGRAM
    clarity_rules = (
        "Central Manim entity labels and a small legend are allowed and required where appropriate. "
        "Reject stick figures, detached geometric blocks, or stylized inserts used to represent natural "
        "macro organism or organ deformation. This fails morphology_pass and visual_clarity_pass. "
        "During motion, required attached parts must stay connected and nested boundaries and their "
        "interiors must deform coherently. Floating detached parts or implausible collapse fail both "
        "checks and require a REVISE verdict. Preserve scientifically intended separation when the "
        "frozen facts and scene contract require it. "
        "Require a short identity or condition label for each distinct comparison container, reference outline, or auxiliary comparison group. Fail visual_clarity_pass for an unlabeled comparison. Check clear spatial reference: each label sits beside, inside or is linked by a short leader "
        "to its exact target. Fail readability or visual_clarity_pass if lettering is obscured, "
        "arrows or other graphics cross it, color/shape identity changes erroneously, anatomy is "
        "ambiguous, or any numeric axis or rate is invented. The main entities must appear in the "
        "opening tile around 0.15s. For every sampled timestamp, compare the observable state, "
        "in-canvas state labels and outer condition/subtitle tracks to the state time anchors. "
        "A stale or early label fails visual_clarity_pass and state/mechanism mismatch fails "
        "mechanism_pass. Name the timestamp and exact timeline correction."
        if diagram else (
            "The central Wan visual must have no embedded text. When the contract requires boundary "
            "separation, detachment or outward contact, track the actual boundary relative to the enclosing "
            "frame over time. If only an internal feature changes size and the required boundary stays fixed, "
            "set mechanism_pass = false and specify the required relative boundary motion."
        )
    )
    if diagram:
        clarity_rules += (
            "\nMandatory annotation checklist at opening, middle and final samples: "
            "reject any particle shape or arrow touching, obscuring or resting on a label letter; "
            "reject dangling leaders pointing into empty background, leaders crossing the main drawing "
            "or non-target particles, and intersecting leaders; reject premature result labels that "
            "contradict the topology actually visible in that frame. For any checklist failure return "
            "visual_clarity_pass: false, verdict: REVISE, defect_category: LAYOUT. "
            "Name the exact label and timestamp."
        )
    context = scene_context(scene, facts)
    if not diagram and context.get("visual_scale") == MICRO:
        clarity_rules += "\n" + MICRO_GUIDANCE
    final_visual_flag = "visual_clarity_pass" if diagram else "no_embedded_text_pass"
    prompt = """Inspect four chronological timestamps from this actual composed scene.
The controlled title and bottom subtitle tracks and the grid timestamp strips are
allowed. Require the observable
action, with visually distinct initial and end states. Do not credit captions,
camera zoom, arrows or generic particles alone as a biological mechanism.
When the contract specifies translocation, verify that the visible subject or
particles actually cross the declared boundary or traverse the declared route.
Keep the ongoing containment or attachment relationship and terminal shape accountable
at the measured time points. Check morphology and persistent identity only against this shot's observable_contract
and its scoped entity_style_guide. Never require structures assigned to a different shot.
An abstract comparison may depict compartments without drawing a complete organism or cell.
Return one JSON object with these exact keys and no renamed or prefixed keys:
{morphology_pass:bool,mechanism_pass:bool,VISUAL_FLAG:bool,
verdict:PASS|REVISE|UNCERTAIN,defect_category:LAYOUT|CODE|MORPHOLOGY|MOTION|EVIDENCE|null,
actionable_fix:string,time_range:[relative start,relative end],evidence_issue:null|{claim_id:string,problem:string}}.
EVIDENCE is reserved for a specific frozen claim that is scientifically wrong
or unsupported by its cited source. Supply that claim ID and a concrete evidence
problem. If motion, particle flow, arrows, geometry, labels or timing differ
from the intended contract, report MOTION, MORPHOLOGY or LAYOUT. A missing or
incorrect depiction is a visual defect.
Assess only the scene's frozen claims. Require causal conditions to be visible before function where declared.
A caption or condition label must match the current biological state, and stale state labels fail.
For a quantitative diagram, also check that
visual encodings do not imply invented measurements. For uncertainty use a local time range.
""".replace("VISUAL_FLAG", final_visual_flag) + clarity_rules + "\nContext: " + json.dumps(context | {"supplemental_evidence": supplement},
                           ensure_ascii=False)
    if references:
        from .textbook_figures import ROLE_GUIDANCE

        prompt += "\n" + ROLE_GUIDANCE
    result = models.vision(purpose, prompt, sheet, scene["scene_id"],
                           **({"references": references} if references else {}))
    required_fields = ("morphology_pass", "mechanism_pass", final_visual_flag)
    normalized, conflicts = {}, []
    for key in required_fields:
        alias = "return_" + key
        if alias not in result:
            continue
        if key not in result:
            result = result | {key: result[alias]}
            normalized[alias] = key
        elif type(result[key]) is not type(result[alias]) or result[key] != result[alias]:
            conflicts.append(key)
    flags = {key: result.get(key) for key in required_fields}
    verdict = result.get("verdict")
    if (conflicts or verdict not in {"PASS", "REVISE", "UNCERTAIN"}
        or any(type(v) is not bool for v in flags.values())):
        verdict = "UNCERTAIN"
    elif verdict == "PASS" and not all(flags.values()):
        verdict = "REVISE"
    category = result.get("defect_category")
    evidence_issue = result.get("evidence_issue")
    claim_ids = {claim["id"] for claim in context["claims"]}
    evidence_verified = (
        isinstance(evidence_issue, dict) and isinstance(evidence_issue.get("claim_id"), str)
        and evidence_issue["claim_id"] in claim_ids
        and isinstance(evidence_issue.get("problem"), str) and bool(evidence_issue["problem"].strip())
    )
    if verdict != "PASS" and category == "EVIDENCE" and not evidence_verified:
        category = ("MORPHOLOGY" if flags["morphology_pass"] is False else
                    "LAYOUT" if flags[final_visual_flag] is False else "MOTION")
    if verdict != "PASS" and category not in CATEGORIES:
        category = "MORPHOLOGY" if flags["morphology_pass"] is False else "MOTION"
    if diagram and flags.get("visual_clarity_pass") is False:
        category = "MORPHOLOGY" if flags["morphology_pass"] is False else "LAYOUT"
    flags["evidence"] = True if verdict == "PASS" else False if category == "EVIDENCE" else None
    flags["visual_layout"] = True if verdict == "PASS" else False if category == "LAYOUT" else None
    return result | {"textbook_reference_sha256": [digest(path) for path in references], "verdict": verdict, "defect_category": category,
                     "review_key_normalization": {"aliases": normalized, "conflicts": conflicts,
                                                  "reported_category": result.get("defect_category")},
                     "checks": flags, "video_sha256": digest(video),
                     "fact_sheet_sha256": digest(facts), "contact_sheet": Path(sheet).name}

