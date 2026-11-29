"""Pixel-measured safety zones and timed deterministic overlay composition."""
import os
import subprocess
from itertools import combinations
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT, FPS = 1280, 720, 30
TITLE_HEIGHT, STAGE_HEIGHT = 96, 528
BG = (8, 13, 21)
ZONES = {"title": (32, 8, 1248, 88), "compact_title": (32, 5, 1248, 53),
         "condition": (36, 56, 1244, 91), "subtitle": (36, 630, 1244, 714)}


def ffmpeg(*args, timeout=160):
    command = ["ffmpeg", "-hide_banner", "-v", "error", "-nostdin", *map(str, args)]
    result = subprocess.run(command, capture_output=True, timeout=timeout)
    if result.returncode:
        raise RuntimeError(result.stderr.decode(errors="replace")[-1300:])
    return result.stdout


def encode_args():
    return ["-an", "-r", str(FPS), "-c:v", "libx264", "-threads", "2",
            "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]


def font(size, bold=False, text=""):
    override = os.environ.get("BIOVIDEO_FONT")
    chinese = any("\u3400" <= character <= "\u9fff" for character in text)
    if chinese:
        names = ["/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
                 "C:/Windows/Fonts/msyh.ttc", "NotoSansCJK-Regular.ttc"]
    elif bold:
        names = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                 "C:/Windows/Fonts/arialbd.ttf", "DejaVuSans-Bold.ttf"]
    else:
        names = ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                 "C:/Windows/Fonts/arial.ttf", "DejaVuSans.ttf"]
    for family in ([override] if override else []) + names:
        try:
            return ImageFont.truetype(family, size)
        except OSError:
            continue
    raise RuntimeError("No font found for scene text. Set BIOVIDEO_FONT.")


def measure_layout(scene):
    states = scene.get("states", [])
    cues = [{"zone": "compact_title" if states else "title", "start": 0,
             "end": scene["duration"], "text": scene["title"]}]
    cues.extend({"zone": "condition", "start": state["start"], "end": state["end"],
                 "state_id": state["state_id"], "text": state["condition_label"]}
                for state in states)
    cues.extend(cue | {"zone": "subtitle"} for cue in scene["captions"])
    canvas = Image.new("L", (WIDTH, HEIGHT))
    draw = ImageDraw.Draw(canvas)
    placed, unplaced = [], []
    for cue in cues:
        x0, y0, x1, y1 = ZONES[cue["zone"]]
        text = " ".join(cue["text"].split())
        choice = None
        limit = {"title": 40, "compact_title": 38, "condition": 27, "subtitle": 31}[cue["zone"]]
        for size in range(limit, 17, -2):
            fnt = font(size, cue["zone"] in {"title", "compact_title"}, text)
            box = draw.textbbox((0, 0), text, font=fnt, stroke_width=1)
            width, height = box[2] - box[0], box[3] - box[1]
            if width > x1 - x0 or height > y1 - y0:
                continue
            for cy in ((y0 + y1)//2, y0 + height//2, y1 - (height+1)//2):
                x, y = (x0 + x1 - width)//2, cy - height//2
                candidate = cue | {"text": text, "font_size": size, "box": [x, y, x + width, y + height],
                                   "origin": [x - box[0], y - box[1]]}
                if not any(collides(candidate, other) for other in placed):
                    choice = candidate
                    break
            if choice:
                break
        if choice:
            placed.append(choice)
        else:
            unplaced.append(cue)
    return layout_report(placed) | {"elements": placed, "unplaced": unplaced}


def collides(a, b):
    if max(a["start"], b["start"]) >= min(a["end"], b["end"]):
        return False
    x, y, r, d = a["box"]
    x2, y2, r2, d2 = b["box"]
    return min(r, r2) > max(x, x2) and min(d, d2) > max(y, y2)


def layout_report(elements):
    outside = 0
    stale = sum(a["zone"] == b["zone"] == "condition" and
                max(a["start"], b["start"]) < min(a["end"], b["end"])
                for a, b in combinations(elements, 2))
    for item in elements:
        x, y, r, d = item["box"]
        x0, y0, x1, y1 = ZONES[item["zone"]]
        outside += not (x0 <= x < r <= x1 and y0 <= y < d <= y1)
    return {"overlap_count": max(stale, sum(collides(a, b) for a, b in combinations(elements, 2))),
            "out_of_bounds_count": outside}


class OverlayComposer:
    def compose(self, scene, raw, raw_duration, folder):
        report = measure_layout(scene)
        if report["unplaced"] or report["overlap_count"] or report["out_of_bounds_count"]:
            return None, report
        target = folder / "scene.mp4"
        logo_free_stage = (
            f"setpts={scene['duration']/raw_duration:.8f}*PTS,fps={FPS},"
            f"scale={WIDTH}:{STAGE_HEIGHT}:force_original_aspect_ratio=decrease:force_divisible_by=2,"
            f"setsar=1,pad={WIDTH}:{HEIGHT}:(ow-iw)/2:{TITLE_HEIGHT}+({STAGE_HEIGHT}-ih)/2:color=0x080d15,"
            f"tpad=stop_mode=clone:stop_duration=0.2"
        )
        cmd = ["-y", "-filter_complex_threads", "1", "-i", raw]
        filters = ["[0:v]" + logo_free_stage + "[stage0]"]
        for index, item in enumerate(report["elements"], 1):
            image = Image.new("RGBA", (WIDTH, HEIGHT))
            bold = item["zone"] in {"title", "compact_title"}
            ImageDraw.Draw(image).text(tuple(item["origin"]), item["text"],
                fill="#f5f7fa" if bold else "#ced9e7", stroke_width=1, stroke_fill="#080d15",
                font=font(item["font_size"], bold, item["text"]))
            path = folder / f"overlay_{index:02}.png"
            image.save(path)
            cmd.extend(("-i", path))
            filters.append(f"[stage{index-1}][{index}:v]overlay="
                           f"enable='gte(t,{item['start']})*lt(t,{item['end']})'[stage{index}]")
        ffmpeg(*cmd, "-filter_complex", ";".join(filters), "-map",
               f"[stage{len(report['elements'])}]", "-t", scene["duration"], *encode_args(), target)
        return target, report


def animated_keyframe(keyframe, target, seconds):
    frames = seconds * FPS
    ffmpeg("-y", "-i", keyframe, "-vf",
           f"scale=3200:-2,zoompan=z='1+0.11*on/{frames}':x='iw/2-iw/zoom/2':"
           f"y='ih/2-ih/zoom/2':d={frames}:s=1280x720:fps={FPS},"
           f"drawgrid=w=iw:h=ih:t=4:c=0xa5c4e8@0.25:enable='between(t,{seconds*.25},{seconds*.65})'",
           "-frames:v", frames, *encode_args(), target)
    return target

