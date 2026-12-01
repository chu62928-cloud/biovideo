"""Textbook images are evidence for vision reviews, never generator inputs."""
import io
import re
from hashlib import sha256
from pathlib import Path
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
from PIL import Image

from .contract_builder import ScientificEvidenceRetriever
from .scene_plan import scope_entity_style_guide
from .state import digest
from .textbook_discovery import retry_openstax, STOP_WORDS
from .v6_state import load, save

ROLE_GUIDANCE = """Image 1 is the candidate to review. Image 2 is a textbook
anatomical reference. Check relevant contours, structures and topology of state
change. Ignore the textbook layout, background, callouts, lettering and 2D style.
The candidate must still satisfy every existing review criterion and its scene contract."""


def extract_figures(html, page, evidence_id):
    figures = []
    for figure in BeautifulSoup(html, "html.parser").select("figure"):
        image = figure.find("img")
        caption = figure.find("figcaption") or figure.select_one("[data-type=caption]")
        caption = caption.get_text(" ", strip=True) if caption else ""
        alt = image.get("alt", "") if image else ""
        src = (image.get("src") or image.get("data-src")) if image else None
        if not src or re.search(r"\b(?:icon|logo|decorative)\b", alt, re.I):
            continue
        if len(caption) < 8 and not re.search(r"\bfig(?:ure)?[ .]+\d", caption+" "+alt, re.I):
            continue
        url = urljoin(page, src)
        if urlparse(url).scheme != "https":
            continue
        identifier = sha256(f"{evidence_id}|{url}".encode()).hexdigest()[:16]
        figures.append({"figure_id": identifier, "image_url": url, "caption": caption,
                        "alt_text": alt, "source_url": page, "evidence_id": evidence_id})
    return list({item["figure_id"]: item for item in figures}.values())


def rank_figures(figures, request, facts):
    def terms(text):
        return {t.rstrip("s") for t in re.findall(r"[a-z]{3,}", text.casefold()) if t not in STOP_WORDS}
    targets = terms(request)
    claims = [terms(c["statement"]) for c in facts["claims"]]
    def score(item):
        words = terms(item["caption"]+" "+item["alt_text"])
        return len(words & targets) + max((len(words & claim) for claim in claims), default=0)
    return sorted((f for f in figures if score(f)), key=score, reverse=True)


def build_morphology_reference(root, task, facts, models, event, retriever=None):
    manifest = root / "evidence" / "textbook_figures.json"
    if manifest.is_file():
        return load(manifest)
    retriever = retriever or ScientificEvidenceRetriever(root/"research", visual_limit=12)
    accepted = {entry["evidence_id"] for rd in load(root/"research_rounds.json", [])
                for entry in rd.get("filters", []) if entry.get("accepted")}
    figures = []
    for source in load(root/"evidence.json", []):
        if (source["evidence_id"] not in accepted or urlparse(source["url"]).hostname not in
            {"openstax.org", "www.openstax.org"} or not source.get("saved_text")):
            continue
        html = Path(source["saved_text"]).with_suffix(".html")
        if html.is_file():
            figures.extend(extract_figures(html.read_text(encoding="utf-8"), source["url"], source["evidence_id"]))
    figures = list({f["figure_id"]: f for f in figures}.values())
    folder = root/"evidence"/"figures"
    folder.mkdir(parents=True, exist_ok=True)
    downloaded, paths = [], []
    for figure in rank_figures(figures, task["request"], facts)[:2]:
        try:
            response = retry_openstax(lambda: retriever.get(figure["image_url"], kind="visual", timeout=12))
            with Image.open(io.BytesIO(response.content)) as image:
                image.thumbnail((1280, 1280))
                file = folder / (figure["figure_id"]+".jpg")
                image.convert("RGB").save(file, "JPEG", quality=88)
            downloaded.append(figure | {"path": file.relative_to(root).as_posix(),
                                        "sha256": digest(file),
                                        "source_image_sha256": sha256(response.content).hexdigest()})
            paths.append(file)
        except Exception as exc:
            event("textbook_figures", "DOWNLOAD_FAILED", {"figure_id": figure["figure_id"], "error": str(exc)[:400]})
    blueprint = []
    if paths:
        import json
        prompt = """Derive objective anatomy from the numbered textbook illustrations.
Return JSON {entities:[{entity,geometry,landmarks,topology,state_comparison,figure_index}]}.
Use figure_index starting at 1. Extract contours, relative proportions, anatomical
features, nesting and state comparisons tied to the claims. Ignore white backgrounds,
labels, arrows and panel markings. Do not infer anatomy that is not visible.
Frozen claims: """ + json.dumps(facts["claims"], ensure_ascii=False)
        try:
            reply = models.vision("visual_morphology_reference", prompt, paths[0], None, references=paths[1:])
            for row in reply.get("entities", []):
                if not isinstance(row, dict):
                    continue
                index = row.get("figure_index")
                if not isinstance(row.get("entity"), str) or not row["entity"].strip() or type(index) is not int or not 1 <= index <= len(paths):
                    continue
                blueprint.append({key: row[key] for key in ("entity","geometry","landmarks","topology","state_comparison")
                                  if key in row} | {"figure_id": downloaded[index-1]["figure_id"]})
        except Exception as exc:
            event("visual_morphology_reference", "TEXT_ONLY", {"error": str(exc)[:400]})
    report = {"textbook_figures": figures, "downloaded_figures": downloaded,
              "visual_morphology_reference": blueprint}
    save(manifest, report)
    event("textbook_figures", "READY" if blueprint else "TEXT_ONLY",
          {"candidates": len(figures), "downloaded": len(downloaded), "entities": len(blueprint)})
    return report


def scoped_references(scene, report, root):
    blueprint = scope_entity_style_guide(scene, report.get("visual_morphology_reference", []))
    figures = {row["figure_id"]: row for row in report.get("downloaded_figures", [])}
    for entity in blueprint:
        row = figures.get(entity["figure_id"])
        if row:
            path = root / row["path"]
            if path.is_file() and digest(path) == row["sha256"]:
                return [path]
    return []
