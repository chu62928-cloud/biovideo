"""Deterministic video checks and one-image reviews grounded in frozen claims."""
import io
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageOps

from .code2video_adapter import probe
from .overlay_composer import ffmpeg, font, layout_report
from .scene_plan import DIAGRAM, scene_context
from .state import digest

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
        checks.update(motion=metrics["motion_score"] >= .00065, continuity=not metrics["jump_times"])
    except Exception as exception:
        error = str(exception)[:1300]
    category = (None if all(checks.values()) else "LAYOUT" if not checks["layout"] or checks.get("in_canvas_layout") is False else
                "CODE" if not checks["decode_and_duration"] else "MOTION")
    return {"passed": category is None, "checks": checks, "category": category,
            "metrics": metrics, "error": error, "in_canvas": canvas_audit, **counts}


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


def critic(models, scene, facts, sheet, video, purpose="l1_review", supplement=None):
    diagram = scene.get("modality_route") == DIAGRAM
    clarity_rules = (
        "Central Manim entity labels and a small legend are allowed and required where appropriate. "
        "Check clear spatial reference: each label sits beside, inside or is linked by a short leader "
        "to its exact target. Fail readability or visual_clarity_pass if lettering is obscured, "
        "arrows or other graphics cross it, color/shape identity changes erroneously, anatomy is "
        "ambiguous, or any numeric axis or rate is invented. The main entities must appear in the "
        "opening tile around 0.15s. For every sampled timestamp, compare the observable state, "
        "in-canvas state labels and outer condition/subtitle tracks to the state time anchors. "
        "A stale or early label fails visual_clarity_pass and state/mechanism mismatch fails "
        "mechanism_pass. Name the timestamp and exact timeline correction."
        if diagram else "The central Wan visual must have no embedded text."
    )
    final_visual_flag = "visual_clarity_pass" if diagram else "no_embedded_text_pass"
    prompt = """Inspect four chronological timestamps from this actual composed scene.
The controlled title and bottom subtitle tracks and the grid timestamp strips are
allowed. Require the observable
action, with visually distinct initial and end states. Do not credit captions,
camera zoom, arrows or generic particles alone as a biological mechanism.
When the contract specifies translocation, verify that the visible subject or
particles actually cross the declared boundary or traverse the declared route.
Keep the ongoing containment or attachment relationship and terminal shape accountable
at the measured time points. Use the style guide to check persistent entity identity.
Return one JSON object with these exact keys and no renamed or prefixed keys:
{morphology_pass:bool,mechanism_pass:bool,VISUAL_FLAG:bool,
verdict:PASS|REVISE|UNCERTAIN,defect_category:LAYOUT|CODE|MORPHOLOGY|MOTION|EVIDENCE|null,
actionable_fix:string,time_range:[relative start,relative end]}.
Assess only the scene's frozen claims. Require causal conditions to be visible before function where declared.
A caption or condition label must match the current biological state, and stale state labels fail.
For a quantitative diagram, also check that
visual encodings do not imply invented measurements. For uncertainty use a local time range.
""".replace("VISUAL_FLAG", final_visual_flag) + clarity_rules + "\nContext: " + json.dumps(scene_context(scene, facts) | {"supplemental_evidence": supplement},
                           ensure_ascii=False)
    result = models.vision(purpose, prompt, sheet, scene["scene_id"])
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
    if verdict != "PASS" and category not in CATEGORIES:
        category = "MORPHOLOGY" if flags["morphology_pass"] is False else "MOTION"
    if diagram and flags.get("visual_clarity_pass") is False:
        category = "MORPHOLOGY" if flags["morphology_pass"] is False else "LAYOUT"
    flags["evidence"] = True if verdict == "PASS" else False if category == "EVIDENCE" else None
    flags["visual_layout"] = True if verdict == "PASS" else False if category == "LAYOUT" else None
    return result | {"verdict": verdict, "defect_category": category,
                     "review_key_normalization": {"aliases": normalized, "conflicts": conflicts},
                     "checks": flags, "video_sha256": digest(video),
                     "fact_sheet_sha256": digest(facts), "contact_sheet": Path(sheet).name}

