"""Host measurements of declared behavior on decoded scene frames."""
from time import monotonic

import cv2
import numpy as np

from ..overlay_composer import ZONES
from ..parametric_scene import Samples

BEHAVIOR_CHECKS = ("substate_absence", "counterfactual_control", "multi_frame_disjoint_groups", "midstate_hold")
TIMES = (.05, .25, .50, .75, .95)
PROBE_NAMES = ("separate_only_spec", "single_channel_local_spec", "dual_channel_full_spec", "hold_completed_spec")


def build_stage_roi_mask(frame_shape, object_registry):
    height, width = frame_shape[:2]
    x1, y1, x2, y2 = ZONES["stage"]
    roi = np.zeros((height, width), dtype=np.uint8)
    roi[y1:y2, x1:x2] = 1

    def exclude_box(box):
        left, top, right, bottom = map(round, box)
        roi[max(0, top-4):max(0, bottom+5), max(0, left-4):max(0, right+5)] = 0

    objects = {row["id"]: row for row in object_registry.get("objects", [])}
    for event in object_registry.get("events", []):
        if event.get("kind") in {"label", "legend"} and event.get("box"):
            left, top, right, bottom = event["box"]
            if objects.get(event.get("target"), {}).get("role") == "species":
                left -= 24
            exclude_box((left, top, right, bottom))
    for obj in objects.values():
        if obj.get("role") in {"label", "legend"} and obj.get("box"):
            exclude_box(obj["box"])
        line = obj.get("endpoints") if obj.get("role") == "leader" else obj.get("leader")
        if line:
            a, b, c, d = map(round, line)
            cv2.line(roi, (a, b), (c, d), 0, thickness=10)
    return roi.astype(bool)


def read_probe(video, registry, palette):
    """Use nearest distinct declared colors to make assignments mutually exclusive."""
    samples = Samples(video)
    try:
        frames = {}
        for t in TIMES:
            image = cv2.cvtColor(samples.frame(t), cv2.COLOR_BGR2RGB)
            roi = build_stage_roi_mask(image.shape, registry)
            scores = []
            for color in palette:
                target = np.array(list(bytes.fromhex(color[1:])), dtype=np.int16)
                scores.append(np.max(np.abs(image.astype(np.int16) - target), axis=2))
            distances = np.stack(scores)
            nearest = np.argmin(distances, axis=0)
            frames[t] = (image, roi, {
                color: roi & (nearest == i) & (distances[i] <= 38)
                for i, color in enumerate(palette)
            })
        return frames
    finally:
        samples.cap.release()


def _count(frame, color):
    return int(np.count_nonzero(frame[2][color]))


def _groups(frame, color):
    mask = frame[2][color]
    clean = cv2.morphologyEx(mask.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    clean &= frame[1]
    n, labels, stats, centers = cv2.connectedComponentsWithStats(clean, connectivity=8)
    kept = [i for i in range(1, n) if stats[i, cv2.CC_STAT_AREA] >= 25]
    gaps = []
    for offset, first in enumerate(kept[:-1] if len(kept) <= 8 else []):
        distance = cv2.distanceTransform((labels != first).astype(np.uint8), cv2.DIST_L2, 5)
        for second in kept[offset+1:]:
            gaps.append(float(distance[labels == second].min()))
    return dict(count=len(kept), pixels=int(np.count_nonzero(mask)), min_gap=round(min(gaps), 2) if gaps else None,
                centers=[[round(float(x), 1), round(float(y), 1)] for x, y in centers[kept]])


def substate_absence(frames, absent_colors, reference_colors, *, times=TIMES):
    rows = []
    for t in times:
        absent = {c: _count(frames[t], c) for c in absent_colors}
        references = {c: _count(frames[t], c) for c in reference_colors}
        rows.append(dict(t=t, absent=absent, references=references,
                         passed=all(n <= 15 for n in absent.values()) and all(n >= 60 for n in references.values())))
    return rows


def counterfactual_control(frames, product_color, reference_colors):
    end = [frames[name][.95] for name in PROBE_NAMES[:3]]
    variants = [_groups(frame, product_color) for frame in end]
    ref_counts = {c: [_count(f, c) for f in end] for c in reference_colors}
    reference_similarity = {}
    for c in reference_colors:
        masks = [f[2][c] for f in end]
        reference_similarity[c] = [
            round(int(np.count_nonzero(masks[0] & later)) /
                  max(1, int(np.count_nonzero(masks[0] | later))), 4)
            for later in masks[1:]
        ]
    areas = [row["pixels"] for row in variants]
    passed = ([row["count"] for row in variants] == [0, 1, 2]
              and areas[0] <= 15 and areas[0] < areas[1] < areas[2]
              and all(min(v) >= 60 and min(v) / max(v) >= .8 for v in ref_counts.values())
              and all(min(v) >= .50 for v in reference_similarity.values()))
    return [dict(variants=variants, reference_pixels=ref_counts, reference_iou=reference_similarity, passed=passed)]


def compare_single_changes(frames, product, references):
    full = frames[PROBE_NAMES[2]][.95]
    reduced = frames["reduced_full"][.95]
    local = frames["dual_local"][.95]
    groups = _groups(reduced, product)
    same_references = all(int(np.count_nonzero(full[2][color] & reduced[2][color])) /
                          max(1, int(np.count_nonzero(full[2][color] | reduced[2][color]))) >= .93
                          for color in references)
    reference_iou = {}
    for color in references:
        first, second = full[2][color], local[2][color]
        reference_iou[color] = int(np.count_nonzero(first & second)) / max(1, int(np.count_nonzero(first | second)))
    return [
        dict(change="channels", groups=groups, reference_stable=same_references,
             passed=groups["count"] == 1 and 25 <= groups["pixels"] < _count(full, product) and same_references),
        dict(change="opening_mode", reference_iou=reference_iou,
             passed=all(.45 <= iou <= 1 for iou in reference_iou.values())
                    and min(reference_iou.values()) <= .95
                    and _groups(local, product)["count"] == 2),
    ]


def multi_frame_disjoint_groups(frames, counts, *, times=TIMES[1:], min_gap=6):
    rows = []
    for t in times:
        for color, expected in counts.items():
            result = _groups(frames[t], color)
            n, gap = result["count"], result["min_gap"]
            error = ("DISJOINT_GROUP_COLLISION" if n < expected or (gap is not None and gap < min_gap)
                     else "EXTRA_COMPONENT_LEAKAGE" if n > expected else None)
            rows.append(dict(t=t, color=color, expected=expected, **result, error=error, passed=error is None))
    return rows


def midstate_hold(frames, counts):
    groups = multi_frame_disjoint_groups(frames, counts, times=TIMES)
    start, roi, _ = frames[.05]
    similarity = [float(np.mean(np.max(np.abs(start.astype(np.int16)-frame.astype(np.int16)), axis=2)[roi & other] <= 22))
                  for t, (frame, other, _) in frames.items() if t != .05]
    # Foreground metrics prevent a mostly blank stage from hiding motion.
    ious = {}
    for color in counts:
        earlier = frames[.05][2][color]
        ious[color] = [
            int(np.count_nonzero(earlier & frame[2][color])) /
            max(1, int(np.count_nonzero(earlier | frame[2][color])))
            for t, frame in frames.items() if t != .05
        ]
    return groups + [dict(stage_similarity=min(similarity), foreground_iou=ious,
                          passed=min(similarity) >= .995 and all(min(v) >= .9 for v in ious.values()))]


def measure(operation):
    started = monotonic()
    rows = operation()
    return dict(passed=bool(rows) and all(row["passed"] for row in rows),
                measurements=rows, elapsed_s=round(monotonic()-started, 3))
