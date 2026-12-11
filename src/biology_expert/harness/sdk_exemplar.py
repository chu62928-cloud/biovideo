"""Abstract authoring example. CI assembles and verifies these exact strings."""

EXEMPLAR_MANIFEST = {
    "name": "parallel_track_motion",
    "summary": "Colored markers travel on two fixed parallel tracks.",
    "visual_conventions": "Each marker keeps its color. The host places labels in the safe margins.",
    "prompt": "Use exactly two tracks with distinct hex colors and one label event per track.",
    "visual_limits": {
        "max_reference_colors": 1, "max_output_colors": 2, "max_managed_labels": 2,
        "supports_extra_sprites": False, "supports_direction_arrows": False,
        "supports_independent_object_translation": False,
        "grammar_constraints": ["Keep two fixed tracks. Move one colored marker along each track."],
    },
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


# Host-maintained SDK exemplar for independently controlled stages.
from .behavior_checks import PROBE_NAMES as _PROBE_NAMES

_CONTROL_COLORS = {"reference": "#A8A8A8", "output": "#2588EB", "connector": "#526370"}
_CONTROL_CAPABILITIES = ["continuous_track", "local_opening", "template_guided_growth", "independent_stage_control"]
_CONTROL_SPEC = {
    "opening_mode": "full", "opening": [0.0, 1.0], "local_window": [.12, .88],
    "growth": [0.0, 1.0], "channels": 2, "colors": _CONTROL_COLORS,
    "label_events": [
        {"target_id":"upper", "text":"Upper path", "start_frac": 0},
        {"target_id":"lower", "text":"Lower path", "start_frac": 0},
    ],
}
_CONTROL_PROBES = {
    "connector_color": _CONTROL_COLORS["connector"],
    "product_color": _CONTROL_COLORS["output"],
    "reference_colors": [_CONTROL_COLORS["reference"]],
    "disjoint_color_counts": {_CONTROL_COLORS[role]: 2 for role in ("reference", "output")},
    **dict(zip(_PROBE_NAMES, (
        _CONTROL_SPEC | {"channels":0, "growth":[0,0]},
        _CONTROL_SPEC | {"channels":1, "opening_mode":"local", "opening":[1,1], "growth":[.3,1]},
        _CONTROL_SPEC | {"opening":[1,1], "growth":[.3,1]},
        _CONTROL_SPEC | {"opening":[1,1], "growth":[1,1]},
    ))),
}
CONTROLLED_EXEMPLAR_MANIFEST = {
    "name":"paired_path_progress",
    "summary":"Two paths open together and independently support zero, one, or two growth traces.",
    "visual_conventions":"Two neutral reference paths remain visible. Colored output grows along the enabled paths.",
    "prompt":"opening and growth are normalized [start,end] endpoint pairs. opening_mode is full or local. local_window is the normalized affected span. channels is 0, 1, or 2. colors provides reference, output and background connector hex colors. Use upper and lower label IDs.",
    "example_spec":_CONTROL_SPEC,
    "capabilities":_CONTROL_CAPABILITIES,
    "behavior_probes":_CONTROL_PROBES,
    "visual_limits":{
        "max_reference_colors":1, "max_output_colors":1, "max_managed_labels":2,
        "supports_extra_sprites":False, "supports_direction_arrows":False,
        "supports_independent_object_translation":False,
        "grammar_constraints":[
            "Draw two reference tracks in one shared color and grow one or two traces in one shared output color.",
            "Keep a single active trace on its own track. Preserve paired flanks outside a local opening.",
            "Use two managed path labels. Explain auxiliary shapes and cues in captions."
        ],
    },
}

CONTROLLED_EXEMPLAR_LOGIC = """def validate_payload(payload):
    c = ValidationCollector()
    if not c.check_fields(payload, NAME, "opening_mode opening local_window growth channels colors"):
        c.raise_if_any(NAME)
    c.check_choice(payload, NAME, "opening_mode", ["full", "local"])
    n = payload["channels"]
    c.add(type(n) is int and 0 <= n <= 2, "channels must be an integer from 0 to 2")
    for key in ("opening", "growth", "local_window"):
        pair = payload[key]
        c.add(isinstance(pair, list) and len(pair) == 2 and all(fraction(v) for v in pair),
              f"{key} requires two fractions")
    colors = payload["colors"]
    if c.check_fields(colors, "colors", "reference output connector"):
        for key in ("reference", "output", "connector"):
            color = colors[key]
            c.add(isinstance(color,str) and len(color) == 7 and color[0] == "#"
                  and all(ch in "0123456789abcdefABCDEF" for ch in color[1:]), f"Invalid {key} color")
    c.raise_if_any(NAME)
    c.add(len(set(colors.values())) == 3, "Use distinct colors")
    c.add(payload["local_window"][0] < payload["local_window"][1], "Inverted local window")
    c.raise_if_any(NAME)
    return ["upper", "lower"]

def compile_ir(ir, scene, folder, ctx):
    spec = validate(ir, labels_required=bool(scene.get("diagram_labels")))
    ys = {"upper": 313, "lower": 407}
    slots = allocate_label_slots([
        {"id": event["target_id"], "text":event["text"],
         "target":(355, ys[event["target_id"]]), "side":"left"}
        for event in spec.get("label_events", [])
    ])
    objects = [{"id":key, "role":"path"} | slots.get(key, {}) for key in ys]
    return compile_scene(spec, scene, folder, ctx, {"objects":objects, "control": spec}, draw_frame)

def draw_frame(draw, r, t):
    spec = r["control"]
    op = spec["opening"]
    growth = spec["growth"]
    opening = op[0] + min(1, t/.9)*(op[1]-op[0])
    progress = growth[0] + t*(growth[1]-growth[0])
    start, end = spec["local_window"]
    paths, traces = [], []
    for i, sign in enumerate((-1, 1)):
        path = []
        for x in range(380, 901):
            u = (x-380)/520
            effect = 1
            if spec["opening_mode"] == "local":
                effect = max(0, min(1, (u-start)/.015, (end-u)/.015))
            y = 360 + sign*(32 + 24*opening*effect)
            path.append((x,y))
        paths.append(path)
        if i < spec["channels"] and progress > 0:
            trace = [(x, y+12*sign) for x,y in path[:max(2,round(521*progress))]]
            traces.append(trace)
            for x, y in trace[6::42]:
                draw.line((x,y-12*sign,x,y), fill=spec["colors"]["connector"], width=2)

    # Draw inter-track connectors only where the reference tracks remain paired.
    for index in range(12, len(paths[0])-12, 28):
        u = index/520
        if opening <= .15 or (spec["opening_mode"] == "local" and (u < start or u > end)):
            draw.line((paths[0][index], paths[1][index]), fill=spec["colors"]["connector"], width=3)

    # Paint all secondary connectors before the primary strokes they join.
    for path in paths:
        draw.line(path, fill=spec["colors"]["reference"], width=11)
    for trace in traces:
        draw.line(trace, fill=spec["colors"]["output"], width=6)

def audit(video, r):
    spec = r["control"]
    samples = Samples(video)
    try:
        observations = []
        for t in (0, .5, 1):
            image = samples.frame(t)[184:536, 380:901]
            ref = np.where(mask(image,spec["colors"]["reference"]))[0]
            output = np.count_nonzero(mask(image,spec["colors"]["output"]))
            observations.append((ref.size, float(np.percentile(ref,95)-np.percentile(ref,5)) if ref.size else 0, int(output)))
        first, middle, last = observations
        ref = min(row[0] for row in observations) > 300
        opening = spec["opening"][1]-spec["opening"][0]
        geometry = abs(opening) <= .2 or (last[1]-first[1])*opening > 5
        growth = spec["growth"][1]-spec["growth"][0]
        if spec["channels"] == 0 or max(spec["growth"]) == 0:
            measured = max(row[2] for row in observations) <= 15
        elif abs(growth) > .1:
            measured = (last[2]-first[2])*growth > 50
        else:
            measured = min(row[2] for row in observations) >= 25
        events = [{"id":"reference", "passed":bool(ref and geometry)},
                  {"id":"output", "passed":bool(measured), "pixels":[first[2],middle[2],last[2]]}]
        return {"passed":all(event["passed"] for event in events), "events":events}
    finally:
        samples.cap.release()
"""
