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


def _chapter_rows(html, book, title):
    base = f"https://openstax.org/books/{book}/pages/"
    rows = {}

    def add(slug, heading):
        if not isinstance(slug, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]*", slug):
            return
        heading = BeautifulSoup(heading, "html.parser").get_text(" ", strip=True)
        if not heading:
            return
        url = urljoin(base, slug)
        rows[url] = {"id": sha256(url.encode()).hexdigest()[:12], "book_title": title,
                     "chapter_title": heading, "canonical_url": url}

    def visit(node):
        if isinstance(node, dict):
            if not node.get("contents") and isinstance(node.get("title"), str):
                add(node.get("slug"), node["title"])
            for child in node.get("contents") or []:
                visit(child)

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
            if not refresh and cached.get("expires_at", 0) > time.time() and cached.get("chapters"):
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
            save(path, {"index_url": url, "expires_at": time.time()+86400, "chapters": chapters})
            rows.extend(chapters)
        return rows, errors


def rank_chapters(rows, queries, *, excluded=(), limit=12):
    def tokens(text):
        return {part.rstrip("s") for part in re.findall(r"[a-z]{3,}", text.casefold())}
    documents = [tokens(row["chapter_title"] + " " + row["canonical_url"].rsplit("/", 1)[-1])
                 for row in rows]
    count = Counter(word for document in documents for word in document)
    targets = [tokens(query) for query in queries]
    weights = {word: log(1 + len(rows)/(1 + freq)) for word, freq in count.items()}
    ranked = []
    for row, words in zip(rows, documents):
        if row["canonical_url"] in excluded:
            continue
        score = max((sum(weights[word] for word in words & query) for query in targets), default=0)
        ranked.append((score, row))
    ranked.sort(key=lambda item: -item[0])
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
