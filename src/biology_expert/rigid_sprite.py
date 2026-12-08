"""Resolve reusable silhouettes outside the renderer and retain source provenance."""
import io
from urllib.parse import urljoin

import numpy as np
from PIL import Image
import requests

from .state import digest
from .v6_state import load, save
from .wan_visual_engine import IMAGE_MODEL


def phylopic(query):
    api = "https://api.phylopic.org"
    def get(path, params=None):
        r = requests.get(urljoin(api, path), params=params, timeout=12)
        r.raise_for_status()
        return r.json()
    build = get("/nodes", {"filter_name": query})["build"]
    page = get("/nodes", {"filter_name": query, "build": build, "page": 0, "embed_items": "true"})
    for node in page.get("_embedded", {}).get("items", [])[:3]:
        image = node["_links"].get("primaryImage")
        if not image:
            continue
        info = get(image["href"])["_links"]
        license_url = info["license"]["href"]
        if "creativecommons.org/publicdomain/" not in license_url:
            continue
        url = info["rasterFiles"][-1]["href"]
        r = requests.get(url, timeout=18)
        r.raise_for_status()
        with Image.open(io.BytesIO(r.content)) as bitmap:
            alpha = bitmap.convert("RGBA").getchannel("A")
        if alpha.getextrema() == (0,255):
            return alpha, dict(source=url, author=info["contributor"]["title"],
                               taxon=image["title"], license=license_url)
    return None


def fetch_or_generate_sprite(name, style, root, run, scene_id, geometry=""):
    folder = root / "sprites" / digest([name.casefold(),style,geometry])
    folder.mkdir(parents=True, exist_ok=True)
    manifest = folder / "asset.json"
    metadata = load(manifest, {})
    path = folder / "sprite.png"
    if path.exists() and metadata.get("sha256") == digest(path) and metadata.get("approved"):
        return path
    queries = [name]
    for index in range(3):
        asset = None
        if index == 1:
            query = run.ask("sprite_taxonomy", "Return JSON {taxon: a scientific name for a representative of the requested subject}.", {"entity":name})
            queries.append(str(query.get("taxon", "")).strip())
        if index < 2 and queries[index]:
            try:
                asset = phylopic(queries[index])
            except requests.RequestException:
                pass
            if not asset:
                continue
        if asset:
            alpha, meta = asset
        else:
            prompt = f"Single isolated solid black silhouette of {name}, {geometry}. Centered, solid filled outline on pure white background. No markings, shadows, lettering or detached strokes."
            payload = {"model": IMAGE_MODEL, "input":{"messages":[{"role":"user","content":[{"text":prompt}]}]},
                       "parameters":{"size":"1600*900","n":1,"watermark":False,"prompt_extend":False}}
            link, _ = run.wan._request("wan_t2i", scene_id, folder, payload, prompt, digest(payload))
            download = folder / "generated.png"
            if not download.exists():
                run.wan._download(link, download)
            with Image.open(download) as im:
                alpha = Image.fromarray(np.clip((245-np.asarray(im.convert("L"),dtype=float))*2,0,255).astype("uint8"))
            meta = dict(source=IMAGE_MODEL, author="generated", license="provider terms")
        if not alpha.getbbox():
            continue
        alpha = alpha.crop(alpha.getbbox())
        alpha.thumbnail((360,300))
        sprite = Image.new("RGBA", alpha.size, style)
        sprite.putalpha(alpha)
        sprite.save(path)
        preview = Image.new("RGB", (400,340), "#101720")
        preview.paste(sprite, ((400-sprite.width)//2,(340-sprite.height)//2),sprite)
        preview_path = folder / "preview.png"
        preview.save(preview_path)
        review = run.models.vision("sprite_review", f"Is this a recognizable complete silhouette of {name} for a school diagram? The required visible pose and outline are: {geometry}. Reject visibly incompatible shapes or missing features. Return JSON {{approved:boolean,reason:string}}.", preview_path, scene_id)
        save(manifest, meta | dict(entity=name,sha256=digest(path),review=review,approved=review.get("approved") is True))
        if review.get("approved") is True:
            return path
    raise ValueError(f"No approved rigid sprite for {name}")


def vector_outline(source, target):
    """Trace approved alpha geometry for Manim's Cairo vector layer."""
    import cv2
    with Image.open(source) as image:
        alpha = np.asarray(image.getchannel("A"))
    contours, _ = cv2.findContours((alpha >= 110).astype("uint8"),cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)
    paths = []
    for contour in contours:
        vertices = cv2.approxPolyDP(contour,.55,True).reshape(-1,2)
        if len(vertices)>=3:
            paths.append("M " + " L ".join(f"{x} {y}" for x,y in vertices) + " Z")
    if not paths:
        raise ValueError("Sprite has no visible outline")
    target.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {alpha.shape[1]} {alpha.shape[0]}"><path d="{" ".join(paths)}" fill-rule="evenodd"/></svg>')
