"""Textbook images are evidence for vision reviews, never generator inputs."""
import io
import json
import re
from functools import lru_cache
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
First identify the required structures by their outlines and relative positions in the actual
candidate. Check whether one painted structure cuts across or hides another structure that
should remain visible from this viewpoint. A label or a matching color alone cannot establish
identity. Distinguish ordinary contact in a section from implausible penetration. Reject misleading
geometry even when movement direction and captions are correct.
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


MICRO_TERMS = {"cell", "cellular", "subcellular", "microscopic", "organelle", "molecule", "molecular"}
MACRO_TERMS = {"organ", "organism", "whole", "posture", "phenotype", "body", "tissue", "plant", "animal"}
APPARATUS_TERMS = {"apparatus", "beaker", "tube", "flask", "instrument"}
ANATOMY_TERMS = {"anatomy", "structure", "cross", "contour", "section", "shape", "outline"}


FIGURE_STOP_WORDS = STOP_WORDS | set("""
    it its is are be to of by and for the as an at or if on we our you your\n    out in into from over under called shown show using based which where when while
    such also only other more less than onto through about after before above below
    across between within without during would could should these those there their
    that this then them been being have having were does make makes made depicts depicted
""".split())


def terms(text):
    return {word.rstrip("s") if word not in APPARATUS_TERMS else word
            for word in re.findall(r"[a-z]{3,}", text.casefold()) if word not in FIGURE_STOP_WORDS and word.rstrip('s') not in FIGURE_STOP_WORDS}


def caption_tokens(figure):
    return terms(figure["caption"] + " " + figure["alt_text"])


def difference_hash(image):
    pixels = image.convert("L").resize((9, 8), Image.Resampling.LANCZOS).tobytes()
    result = 0
    for row in range(8):
        for column in range(8):
            offset = row * 9 + column
            result = (result << 1) | (pixels[offset] > pixels[offset + 1])
    return result


_OPTIONAL_BACKGROUND = re.compile(
    r"\b(?:optional|not required|omit(?:ted)?|exclud(?:e|ed)|out of scope|may be skipped)\b", re.I)
_FIGURE_GENERIC = MICRO_TERMS | MACRO_TERMS | ANATOMY_TERMS | {
    "optional", "background", "required", "omit", "omitted", "excluded", "exclude",
    "figure", "illustration", "schematic", "panel", "diagram", "visible", "depict",
}


def rank_figures(figures, request, facts, *, filtered=None):
    targets = terms(request)
    claims = [terms(c["statement"]) for c in facts["claims"]]
    scope = targets.union(*claims)
    background = [item for item in facts.get("forbidden_outcomes", []) if isinstance(item, str)]
    background += [item for item in facts.get("allowed_simplifications", [])
                   if isinstance(item, str) and _OPTIONAL_BACKGROUND.search(item)]
    excluded = terms(" ".join(background)) - scope - _FIGURE_GENERIC
    exclusive_core = scope - terms(" ".join(background)) - _FIGURE_GENERIC
    ranked = []
    for figure in figures:
        if not phase_compatible(request, figure["alt_text"] + " " + figure["caption"]):
            if filtered is not None:
                filtered.append({"figure_id": figure["figure_id"], "reason": "opposite_phase_only"})
            continue
        alt = terms(figure["alt_text"])
        words = terms(figure["caption"]) | alt
        relevance = len(words & targets) + max((len(words & claim) for claim in claims), default=0)
        if not relevance:
            continue
        core_hits = words & exclusive_core
        background_hits = words & excluded
        if len(background_hits) > len(core_hits):
            if filtered is not None:
                filtered.append({"figure_id": figure["figure_id"], "reason": "background_dominates",
                                 "background_hits": sorted(background_hits), "core_hits": sorted(core_hits)})
            continue
        # Prefer the depicted subject in alt text over contextual mentions in captions.
        subject = alt or words
        apparatus = bool(subject & APPARATUS_TERMS and not subject & ANATOMY_TERMS)
        score = relevance + 2 * len(core_hits) - 3 * len(background_hits) + 2 * bool(subject & ANATOMY_TERMS) - 4 * apparatus
        # This index is consumed by morphology reviews. Captions of plots and
        # tables often mention many target terms without depicting any structure.
        quantitative = re.search(r"\b(?:graph[s]?|chart[s]?|table[s]?|scatterplot[s]?|bar plot[s]?)\b",
                                 figure["alt_text"], re.I)
        ranked.append((score, figure, subject, apparatus, bool(quantitative)))
    ranked.sort(key=lambda item: (item[4], -item[0]))
    ordered = [item[1] for item in ranked]
    if scope & MICRO_TERMS and scope & MACRO_TERMS:
        micro = next((row[1] for row in ranked if not row[3] and not row[4] and row[2] & MICRO_TERMS), None)
        macro = next((row[1] for row in ranked if not row[3] and not row[4] and row[2] & MACRO_TERMS and not row[2] & MICRO_TERMS), None)
        if micro and macro:
            ordered = [micro, macro, *(figure for figure in ordered if figure not in (micro, macro))]
    return ordered


def _blueprint_rows(reply, downloaded):
    entities = reply.get("entities")
    if not isinstance(entities, list) or not 1 <= len(entities) <= 5:
        raise ValueError("Expected a compact list of visible entities")
    result = []
    for row in entities:
        if not isinstance(row, dict):
            continue
        index = row.get("figure_index")
        if type(index) is not int or not 1 <= index <= len(downloaded):
            continue
        values = {key: row.get(key) for key in ("entity", "geometry", "landmarks", "topology", "state_comparison")}
        fields = {key: value.strip() for key, value in values.items()
                  if isinstance(value, str) and 0 < len(value.split()) <= 25}
        if fields.get("entity") and fields.get("geometry"):
            result.append(fields | {"figure_id": downloaded[index-1]["figure_id"]})
    if not result:
        raise ValueError("No complete entity with visible geometry and source index")
    return result


def build_morphology_reference(root, task, facts, models, event, retriever=None):
    manifest = root / "evidence" / "textbook_figures.json"
    if manifest.is_file():
        return load(manifest)
    retriever = retriever or ScientificEvidenceRetriever(root/"research", visual_limit=12)
    accepted = {entry["evidence_id"] for rd in load(root/"research_rounds.json", [])
                for entry in rd.get("filters", []) if entry.get("accepted")}
    figures = []
    for source in load(root/"evidence.json", []):
        if source["evidence_id"] in accepted:
            figures.extend(row for row in source.get("curated_reference_figures", [])
                           if urlparse(row["image_url"]).hostname == "www.nhlbi.nih.gov"
                           and row["source_url"] == source["url"])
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
    duplicates, filtered = [], []
    for figure in rank_figures(figures, task["request"], facts, filtered=filtered):
        if len(paths) == 2:
            break
        tokens = caption_tokens(figure)
        if any(len(tokens & caption_tokens(item)) >= .60 * len(tokens | caption_tokens(item))
               for item in downloaded):
            duplicates.append({"figure_id": figure["figure_id"], "reason": "caption_similarity"})
            continue
        try:
            response = retry_openstax(lambda: retriever.get(figure["image_url"], kind="visual", timeout=12))
            with Image.open(io.BytesIO(response.content)) as image:
                alpha = image.mode in {"RGBA", "LA", "PA"} or "transparency" in image.info
                if alpha:
                    rgba = image.convert("RGBA")
                    rgb = Image.new("RGB", rgba.size, "white")
                    rgb.paste(rgba, mask=rgba.getchannel("A"))
                else:
                    rgb = image.convert("RGB")
                fingerprint = difference_hash(rgb)
                source_hash = sha256(response.content).hexdigest()
                if any(source_hash == item["source_image_sha256"]
                       or (fingerprint ^ int(item["dhash"], 16)).bit_count() <= 6 for item in downloaded):
                    duplicates.append({"figure_id": figure["figure_id"], "reason": "image_similarity"})
                    continue
                rgb.thumbnail((1280, 1280))
                file = folder / (figure["figure_id"]+".jpg")
                rgb.save(file, "JPEG", quality=88)
            downloaded.append(figure | {"path": file.relative_to(root).as_posix(),
                                        "alpha_composited_on_white": alpha,
                                        "sha256": digest(file),
                                        "source_image_sha256": source_hash, "dhash": f"{fingerprint:016x}"})
            paths.append(file)
        except Exception as exc:
            event("textbook_figures", "DOWNLOAD_FAILED", {"figure_id": figure["figure_id"], "error": str(exc)[:400]})
    blueprint = []
    if paths:
        prompt = """Derive objective anatomy from the numbered textbook illustrations.
Return JSON {entities:[{entity,geometry,landmarks,topology,state_comparison,figure_index}]}.
Choose 3–5 core visible biological entities when available; include fewer if necessary.
Use short strings: at most 1–2 sentences and no more than 25 words per descriptive field.
Supply entity, geometry and the 1-based figure_index. Omit unsupported optional fields.
Extract visible contours, proportions, anatomical landmarks, nesting and state comparisons.
Choose entities that depict requested core mechanisms supported by the frozen claims.
Omit optional or forbidden subject matter, callouts, labels and decorative features.
Do not infer unseen anatomy.
Frozen claim statements: """ + json.dumps([row["statement"] for row in facts["claims"]], ensure_ascii=False)
        for attempt in (1, 2):
            try:
                instruction = prompt if attempt == 1 else prompt + (
                    "\nFormat retry: output only the JSON object, using brief phrases and omitting optional fields."
                )
                reply = models.vision("visual_morphology_reference", instruction, paths[0], None, references=paths[1:])
                blueprint = _blueprint_rows(reply, downloaded)
                break
            except (ValueError, TypeError) as exc:
                event("visual_morphology_reference", "FORMAT_RETRY" if attempt == 1 else "TEXT_ONLY",
                      {"attempt": attempt, "error": str(exc)[:400]})
            except Exception as exc:
                event("visual_morphology_reference", "TEXT_ONLY", {"attempt": attempt, "error": str(exc)[:400]})
                break
    if duplicates:
        event("textbook_figures", "DEDUPLICATED", {"duplicates": duplicates})
    if filtered:
        event("textbook_figures", "FILTERED", {"filtered_figures": filtered})
    report = {"textbook_figures": figures, "downloaded_figures": downloaded,
              "duplicates": duplicates, "filtered_figures": filtered,
              "visual_morphology_reference": blueprint}
    save(manifest, report)
    event("textbook_figures", "READY" if blueprint else "TEXT_ONLY",
          {"candidates": len(figures), "downloaded": len(downloaded), "entities": len(blueprint)})
    return report


@lru_cache(maxsize=1)
def phase_pairs():
    vocab = load(Path(__file__).parent / "data" / "figure_phases.json")
    return [(re.compile(r"\b(?:" + a + r")\b", re.I), re.compile(r"\b(?:" + b + r")\b", re.I))
            for a, b in vocab]


def phase_compatible(query, description):
    for first, second in phase_pairs():
        for wanted, opposite in ((first, second), (second, first)):
            if (wanted.search(query) and not opposite.search(query)
                    and opposite.search(description) and not wanted.search(description)):
                return False
    return True


def scoped_references(scene, report, root):
    blueprint = scope_entity_style_guide(scene, report.get("visual_morphology_reference", []))
    figures = {row["figure_id"]: row for row in report.get("downloaded_figures", [])}
    contract = scene.get("observable_contract", {})
    query = " ".join(str(item or "") for item in
                     (scene.get("title"), contract.get("visible_action"), contract.get("end_state")))
    candidates = []
    for entity in blueprint:
        row = figures.get(entity["figure_id"])
        if row:
            description = (row.get("alt_text", "") + " " + row.get("caption", "")).strip()
            if not phase_compatible(query, description):
                continue
            score = len(terms(description) & terms(query))
            path = root / row["path"]
            if path.is_file() and digest(path) == row["sha256"]:
                candidates.append((score, path))
    return [max(candidates, key=lambda item: item[0])[1]] if candidates else []
