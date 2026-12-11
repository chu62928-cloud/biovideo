"""Trusted parameterized raster renderer. The model supplies data only."""
import subprocess

import cv2
import numpy as np
from PIL import Image, ImageDraw

from .flow_chain import SmartLabel
from .overlay_composer import BG, FPS, HEIGHT, STAGE_HEIGHT, TITLE_HEIGHT, WIDTH, encode_args, font
from .v6_state import save


def check(condition, message):
    if not condition:
        raise ValueError(message)


def fraction(value):
    return type(value) in (int, float) and 0 <= value <= 1


def windows(rows):
    check(isinstance(rows,list) and len(rows)<=64, "Expected a bounded list of time windows")
    end = 0
    for row in rows:
        check(isinstance(row,dict), "Expected a time window object")
        a, b = row["start_frac"], row["end_frac"]
        check(fraction(a) and fraction(b) and end <= a < b, "Invalid or overlapping time windows")
        end = b


def compile_scene(ir, scene, folder, ctx, geometry, frame):
    if "archetype" not in ir:
        ir = ir | {"archetype": scene["archetype"]}
    duration = scene["duration"]
    objects = geometry.pop("objects")
    objects_by_id = {row["id"]: row for row in objects}
    occupied = []
    events = []
    for event in ir.get("label_events", []):
        obj = objects_by_id[event["target_id"]]
        slot = obj["slot"]
        label = SmartLabel.fit(event["text"], obj["id"], [slot], (event["start_frac"], 1), occupied, nominal=25, minimum=17)
        check(label.box[1] >= TITLE_HEIGHT and label.box[3] <= TITLE_HEIGHT+STAGE_HEIGHT,
              "Label outside stage")
        if obj.get("role") == "species":
            check(label.box[0]-24 >= slot[0], "Legend symbol does not fit label slot")
        events.append(dict(id=obj["id"] + "_label", kind="label", target=obj["id"], start=event["start_frac"],
                           lines=label.lines, box=label.box, center=label.center, size=label.size))
    objects.extend(dict(id=obj["id"]+"_leader", role="leader", target=obj["id"], endpoints=obj["leader"])
                   for obj in list(objects) if "leader" in obj)
    registry = dict(archetype=ir["archetype"], duration=duration, objects=objects, events=events, **geometry)
    save(folder/"object_registry.json", registry)
    save(folder/"diagram_ir.json", ir)
    save(folder/"diagram_pipeline.json", dict(pipeline=ir["archetype"], attempt=ctx.relative(folder)))
    return RasterScene(frame, registry)


def particle(draw, x, y, species):
    box = (x-6, y-6, x+6, y+6)
    if species["shape"] == "diamond":
        draw.polygon([(x,y-7),(x+7,y),(x,y+7),(x-7,y)], fill=species["color"])
    elif species["shape"] == "square":
        draw.rectangle(box, fill=species["color"])
    else:
        draw.ellipse(box, fill=species["color"])


class RasterScene:
    def __init__(self, frame, registry):
        self.frame = frame
        self.registry = registry

    def image(self, t):
        image = Image.new("RGB", (WIDTH, HEIGHT), BG)
        draw = ImageDraw.Draw(image)
        self.frame(draw, self.registry, t)
        for event in self.registry["events"]:
            if event["kind"] != "label" or t < event["start"]:
                continue
            obj = next(row for row in self.registry["objects"] if row["id"] == event["target"])
            if "leader" in obj:
                line=list(obj["leader"])
                if obj.get("preserve_anchor"):
                    # Preserve the painted target pixel at the leader tip.
                    dx,dy=line[0]-line[2],line[1]-line[3]
                    length=(dx*dx+dy*dy)**.5
                    line[2]+=round(2*dx/length)
                    line[3]+=round(2*dy/length)
                draw.line(line, fill="#AABBCB", width=2)
            if obj["role"] == "species":
                x = event["box"][0]-12
                y = event["center"][1]
                particle(draw,x,y,obj)
            x, y = event["center"]
            face = font(event["size"])
            draw.multiline_text((x,y), "\n".join(event["lines"]), font=face, anchor="mm",
                                align="center", fill="#F5F5F5")
        return image

    def render(self, folder):
        target = folder/"diagram_raw.mp4"
        frames = round(FPS * self.registry["duration"])
        check(frames >= 2, "Insufficient duration")
        command = ["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s",
                   f"{WIDTH}x{HEIGHT}","-r",str(FPS),"-i","-",*encode_args(),str(target)]
        with subprocess.Popen(command, stdin=subprocess.PIPE) as pipe:
            try:
                for i in range(frames):
                    pipe.stdin.write(self.image(i/(frames-1)).tobytes())
            finally:
                pipe.stdin.close()
            if pipe.wait():
                raise RuntimeError("Parameterized video encoding failed")
        return target


class Samples:
    def __init__(self, video):
        self.cap = cv2.VideoCapture(str(video))
        self.count = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))

    def frame(self, t):
        self.cap.set(cv2.CAP_PROP_POS_FRAMES, round(np.clip(t,0,1)*(self.count-1)))
        ok, image = self.cap.read()
        check(ok and image.shape[:2] == (HEIGHT,WIDTH), "Invalid decoded frame")
        return image

    def labels(self, registry):
        rows = []
        for event in registry["events"]:
            if event["kind"] != "label":
                continue
            left, top, right, bottom = map(round, event["box"])
            def visible(t):
                patch = self.frame(t)[top:bottom,left:right]
                return np.mean(np.min(patch,axis=2)>206) > .01
            start = event["start"]
            passed = visible(min(1,start+.04)) and (start<.04 or not visible(start-.04))
            rows.append(dict(id=event["id"], passed=bool(passed)))
        return rows


def mask(image, color, tolerance=44):
    bgr = bytes.fromhex(color[1:])[::-1]
    values = np.frombuffer(bgr, dtype=np.uint8).astype(int)
    return cv2.inRange(image, tuple(map(int, np.maximum(values-tolerance,0))),
                       tuple(map(int, np.minimum(values+tolerance,255)))) > 0


def identities(objects, labels):
    import re
    ids = [row["id"] for row in objects]
    check(all(isinstance(key,str) and 0 < len(key) <= 80 for key in ids) and
          len(ids) == len(set(ids)), "Structure identifiers must be unique")
    for row in objects:
        check(isinstance(row["label"],str) and 0 < len(row["label"]) <= 120, "Invalid structure label")
        for key in ("color", "tint_color"):
            if key in row:
                check(re.fullmatch("#[0-9a-fA-F]{6}", row[key]), "Invalid color")
    check(len(labels) <= len(ids), "Too many labels")
    for label in labels:
        check(set(label) == {"target_id","text","start_frac"} and label["target_id"] in ids and
              isinstance(label["text"],str) and 0 < len(label["text"]) <= 120 and
              fraction(label["start_frac"]) and label["start_frac"] < 1, "Invalid label event")
    return set(ids)
