"""Abstract authoring example. CI assembles and verifies these exact strings."""

EXEMPLAR_MANIFEST = {
    "name": "parallel_track_motion",
    "summary": "Colored markers travel on two fixed parallel tracks.",
    "visual_conventions": "Each marker keeps its color. The host places labels in the safe margins.",
    "prompt": "Use exactly two tracks with distinct hex colors and one label event per track.",
    "example_spec": {
        "tracks": [
            {"id": "upper", "label": "Upper track", "color": "#FF8A35"},
            {"id": "lower", "label": "Lower track", "color": "#42CBE2"},
        ],
        "label_events": [
            {"target_id": "upper", "text": "Upper track", "start_frac": 0},
            {"target_id": "lower", "text": "Lower track", "start_frac": 0},
        ],
    },
}

EXEMPLAR_LOGIC_CODE = """def validate_payload(payload):
    c = ValidationCollector()
    if not c.check_fields(payload, NAME, ["tracks"]):
        c.raise_if_any(NAME)
    ids, colors = set(), set()
    tracks = list(c.rows(payload, "tracks"))
    c.add(len(tracks) == 2, "Expected two tracks")
    for path, track in tracks:
        if c.check_fields(track, path, ["id", "label", "color"]):
            c.structure(track, path, ids)
            if isinstance(track["color"], str):
                colors.add(track["color"].lower())
    c.add(len(colors) == 2, "Track colors must be distinct")
    c.raise_if_any(NAME)
    return ids

def compile_ir(ir, scene, folder, ctx):
    payload = validate(ir, labels_required=bool(scene.get("diagram_labels")))
    tracks = payload["tracks"]
    anchors = [{"id": event["target_id"], "text": event["text"],
                "target": (370, 255 + 140 * i), "side": "left"}
               for i, track in enumerate(tracks)
               for event in payload.get("label_events", []) if event["target_id"] == track["id"]]
    layout = allocate_label_slots(anchors)
    objects = [track | {"role": "track"} | layout.get(track["id"], {}) for track in tracks]
    return compile_scene(payload, scene, folder, ctx, {"objects": objects}, draw_frame)

def draw_frame(draw, r, t):
    tracks = [obj for obj in r["objects"] if obj["role"] == "track"]
    for i, obj in enumerate(tracks):
        y = 255 + 140 * i
        draw.line((324, y, 956, y), fill="#546475", width=3)
        x = 350 + 550 * t
        draw.ellipse((x - 22, y - 22, x + 22, y + 22), fill=obj["color"])

def audit(video, r):
    samples = Samples(video)
    try:
        start, end = samples.frame(0), samples.frame(1)
        events = []
        for obj in r["objects"]:
            if obj["role"] != "track":
                continue
            a = np.where(mask(start, obj["color"]))[1]
            b = np.where(mask(end, obj["color"]))[1]
            dx = float(b.mean() - a.mean()) if a.size and b.size else 0.0
            passed = bool(a.size >= 100 and b.size >= 100 and dx > 500)
            events.append({"id": obj["id"], "passed": passed, "dx": dx,
                           "start_pixels": int(a.size), "end_pixels": int(b.size)})
        return {"passed": all(event["passed"] for event in events), "events": events}
    finally:
        samples.cap.release()
"""
