"""Grounded instructional discovery through publisher and Wikimedia indexes."""
from collections import Counter
from hashlib import sha256
import json
from math import log
import re
import time
from urllib.parse import urlencode, urljoin

from bs4 import BeautifulSoup
import requests

from .v6_state import load, save


BOOKS = {
    "biology-2e": "Biology 2e",
    "concepts-biology": "Concepts of Biology",
    "anatomy-and-physiology-2e": "Anatomy and Physiology 2e",
}
WIKIMEDIA_API = "https://en.wikipedia.org/w/api.php"
SOURCE_ERRORS = (ValueError, RuntimeError, OSError, requests.RequestException)


NON_CONTENT_PAGES = {
    "key terms", "chapter summary", "review questions", "critical thinking questions",
    "visual connection questions", "exercises", "preface", "index", "introduction",
}
TOC_INDEX_VERSION = 3


def _is_non_content_page(value):
    name = re.sub(r"[\W_]+", " ", value.casefold()).strip()
    name = re.sub(r"^(?:chapter )?(?:[0-9]+ )+", "", name)
    return name in NON_CONTENT_PAGES


def _chapter_rows(html, book, title):
    base = f"https://openstax.org/books/{book}/pages/"
    rows = {}

    def add(slug, heading, ancestors=()):
        if not isinstance(slug, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]*", slug):
            return
        heading = BeautifulSoup(heading, "html.parser").get_text(" ", strip=True)
        if not heading or _is_non_content_page(heading) or _is_non_content_page(slug):
            return
        url = urljoin(base, slug)
        rows[url] = {"id": sha256(url.encode()).hexdigest()[:12], "book_title": title,
                     "chapter_title": heading, "canonical_url": url,
                     "parent_chapter_title": ancestors[-1] if ancestors else "",
                     "toc_ancestors": list(ancestors)}

    def visit(node, ancestors=()):
        if not isinstance(node, dict):
            return
        name = node.get("title") or ""
        children = node.get("contents") or []
        if not children and isinstance(name, str):
            add(node.get("slug"), name, ancestors)
        if isinstance(name, str) and name:
            ancestors = (*ancestors, BeautifulSoup(name, "html.parser").get_text(" ", strip=True))
        for child in children:
            visit(child, ancestors)

    soup = BeautifulSoup(html, "html.parser")
    for script in soup.find_all("script"):
        raw = (script.string or "").strip()
        if '"tree"' not in raw:
            continue
        raw = raw[raw.find("{"):].rstrip(";")
        try:
            data = json.loads(raw)
        except ValueError:
            continue
        tree = data.get("content", {}).get("book", {}).get("tree")
        visit(tree)
    if not rows:
        for link in soup.select("nav a[href], [role=navigation] a[href]"):
            url = urljoin(base, link["href"])
            if url.startswith(base):
                add(url[len(base):].split("#")[0], link.get_text(" ", strip=True))
    return list(rows.values())


class OpenStaxCatalog:
    def __init__(self, root, get, *, books=None):
        self.root, self.get = root, get
        self.books = BOOKS if books is None else books

    def discover(self, *, refresh=False):
        rows, errors = [], []
        for slug, title in self.books.items():
            path = self.root / f"openstax_toc_{slug}.json"
            cached = load(path, {}) or {}
            if not refresh and cached.get("expires_at", 0) > time.time() and cached.get("chapters") and cached.get("index_version") == TOC_INDEX_VERSION:
                rows.extend(cached["chapters"])
                continue
            # The standard book entry loads the publisher's entire navigation tree.
            url = f"https://openstax.org/books/{slug}/pages/preface"
            try:
                chapters = _chapter_rows(self.get(url).text, slug, title)
                if not chapters:
                    raise ValueError("No chapters in publisher navigation tree")
            except SOURCE_ERRORS as error:
                errors.append({"url": url, "reason": f"{type(error).__name__}: {error}"})
                continue
            save(path, {"index_version": TOC_INDEX_VERSION, "index_url": url, "expires_at": time.time()+86400, "chapters": chapters})
            rows.extend(chapters)
        return rows, errors


STOP_WORDS = frozenset("""
    about after along and are before between biology build builds cause causes causing
    describe different does drive drives during effect effects explain from high how
    into mechanism mechanisms movement overview prevent prevents process relationship
    school second seconds show solution such than that the their them these this those
    through using what when where which while why will with without would
""".split())


TEXTBOOK_CANDIDATE_LIMIT = 24


def rank_chapters(rows, queries, *, excluded=(), limit=TEXTBOOK_CANDIDATE_LIMIT):
    def tokens(text):
        words = [word.rstrip("s") for word in re.findall(r"[a-z]{3,}", text.casefold())
                 if word not in STOP_WORDS and word.rstrip("s") not in STOP_WORDS]
        return set(words) | {f"{first}_{second}" for first, second in zip(words, words[1:])}

    documents = []
    for row in rows:
        title = tokens(row["chapter_title"]) | tokens(row["canonical_url"].rsplit("/", 1)[-1])
        parent = tokens(row.get("parent_chapter_title", ""))
        unit = tokens(" ".join(row.get("toc_ancestors", [])[1:-1]))
        documents.append((title, parent - title, unit - parent - title))
    count = Counter(word for fields in documents for word in set.union(*fields))
    targets = [tokens(query) for query in queries]
    weights = {word: log(1 + (len(rows) - freq + .5) / (freq + .5)) for word, freq in count.items()}
    bigram_weight = 2.5
    weights = {term: weight * (bigram_weight if "_" in term else 1)
               for term, weight in weights.items()}
    ranked = []
    for row, fields in zip(rows, documents):
        if row["canonical_url"] in excluded:
            continue
        score = max((sum(weight * sum(weights[word] for word in sorted(words & query))
                         for weight, words in zip((1, .62, .20), fields)) for query in targets), default=0)
        ranked.append((score, row))
    ranked.sort(key=lambda item: (-item[0], item[1]["canonical_url"]))
    return [row for _, row in ranked[:limit]]


def wikipedia_search(get, queries):
    found, errors = {}, []
    for query in queries:
        url = WIKIMEDIA_API + "?" + urlencode({"action": "query", "list": "search",
                                                "srsearch": query, "srlimit": 6, "format": "json"})
        try:
            data = get(url).json()
            if "error" in data:
                raise ValueError(data["error"].get("info", "Wikimedia search error"))
            for row in data.get("query", {}).get("search", []):
                page = row.get("pageid")
                if type(page) is not int or page <= 0:
                    continue
                found[page] = {"id": str(page), "book_title": "Wikipedia",
                               "chapter_title": row["title"],
                               "canonical_url": f"https://en.wikipedia.org/?curid={page}",
                               "search_url": url}
        except SOURCE_ERRORS as error:
            errors.append({"url": url, "reason": f"{type(error).__name__}: {error}"})
    return list(found.values()), errors


def wikipedia_extract(get, candidate):
    url = WIKIMEDIA_API + "?" + urlencode({"action": "query", "prop": "extracts",
                                            "pageids": candidate["id"], "explaintext": 1,
                                            "format": "json"})
    data = get(url).json()
    page = data.get("query", {}).get("pages", {}).get(candidate["id"], {})
    body = page.get("extract", "")
    if not body.strip():
        raise ValueError("Wikimedia returned no article extract")
    canonical = candidate["canonical_url"]
    return {"evidence_id": "E_" + sha256(canonical.encode()).hexdigest()[:12],
            "url": canonical, "title": page.get("title", candidate["chapter_title"]),
            "source_type": "wikimedia_article", "evidence_level": "ENCYCLOPEDIA",
            "content_sha256": sha256(body.encode()).hexdigest(),
            "passages": [{"location": f"paragraph_{i}", "text": line.strip()}
                         for i, line in enumerate(body.splitlines(), 1) if line.strip()]}
