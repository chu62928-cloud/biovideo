"""Textbook-first evidence discovery with bounded, evidence-gaining replans."""
import re
from urllib.parse import urlparse

from .contract_builder import ScientificEvidenceRetriever
from .retrieval_quality import source_quality
from .state import digest
from .v6_state import load, save

FACT_DRAFT = """Return JSON {claims:[{id,statement,passage_id}],learning_objectives:[],
forbidden_outcomes:[],allowed_simplifications:[]}. Draft 3–5 compact claims from
the supplied passages, including the actual observable teaching mechanism.
Use exact passage IDs and distinct claim IDs. Use no unsupported comparisons or numbers."""
FACT_REVIEW = """Review evidence entailment and coverage independently. Return JSON
{decision:PASS|REVISE,passed_ids:[],blocking_reason,research_gap:{category,missing_support}}.
Approve only if all claims and the requested teaching mechanism are supported.
A missing exact measurement can be omitted from a qualitative comparison.
Do not assume anything about a future storyboard or video."""


def freeze_facts(root, task, ask, event, retriever=None):
    frozen = root / "fact_sheet.json"
    facts = load(frozen)
    if facts and facts.get("verified"):
        return facts
    retriever = retriever or ScientificEvidenceRetriever(root / "research", limit=24, visual_limit=0)
    evidence_path = root / "evidence.json"
    history_path = root / "research_rounds.json"
    history = load(history_path, [])
    evidence = load(evidence_path, [])
    seen = {row["passages_sha256"] for row in history if row.get("passages_sha256")}
    gap = history[-1].get("research_gap") if history else None
    scope = {"topic_id": "lesson", "user_request": task["request"]}
    for index in range(len(history), 3):
        route = "TEXTBOOK" if index != 1 else "EUROPE_PMC"
        proposal = ask("research_plan", """Return JSON {search_queries:[string],candidate_urls:[string]}.
For TEXTBOOK suggest 1–3 direct public OpenStax or NCBI Bookshelf chapter URLs
with the relevant mechanism. For EUROPE_PMC provide targeted English searches.
If a gap is supplied, resolve it with different sources and a new query.""",
                       {"task": task, "source_route": route, "research_gap": gap,
                        "seen_sources": [row["url"] for row in evidence]})
        errors, new = [], []
        if route == "TEXTBOOK":
            for url in proposal.get("candidate_urls", [])[:3]:
                host = urlparse(url).hostname
                if host not in {"openstax.org", "www.ncbi.nlm.nih.gov"}:
                    continue
                if any(row["url"] == url for row in evidence):
                    continue
                try:
                    value = retriever.fetch(url, scope["topic_id"])
                    new.append(value | {"evidence_level": "TEXTBOOK"})
                except (ValueError, RuntimeError, OSError) as error:
                    errors.append({"url": url, "error": type(error).__name__})
            if index == 0:
                new += evidence
        else:
            outcome = retriever.retrieve(scope | {"research_question": " ".join(proposal["search_queries"])},
                                         {"search_queries": proposal["search_queries"], "candidate_urls": []})
            new = outcome["evidence"]
            errors = outcome["failures"]
        old_hashes = {row.get("content_sha256") for row in evidence}
        evidence = list({row["url"]: row for row in evidence + new}.values())
        save(evidence_path, evidence)
        passages = _select_passages(evidence, task["request"], gap)
        identity = digest(sorted({p["text"] for _, p in passages.values()}))
        record = {"round": index, "source_route": route, "plan": proposal, "errors": errors,
                  "new_sources": sum(row.get("content_sha256") not in old_hashes for row in new)}
        if not passages or identity in seen:
            gap = {"category": "NO_NEW_READABLE_EVIDENCE", "missing_support": gap or task["request"]}
        else:
            seen.add(identity)
            record["passages_sha256"] = identity
            draft = ask("fact_sheet", FACT_DRAFT, {"task": task, "research_gap": gap,
                        "passages": {key: passage for key, (_, passage) in passages.items()}})
            try:
                claims = draft["claims"]
                if not 3 <= len(claims) <= 5 or len({item["id"] for item in claims}) != len(claims):
                    raise ValueError("Expected 3–5 distinct claims")
                for item in claims:
                    if not item["id"].strip() or not item["statement"].strip():
                        raise ValueError("Empty claim")
                    source, passage = passages[str(item["passage_id"])]
                    item.update(source_url=source["url"], evidence_id=source["evidence_id"],
                                location=passage["location"], support=passage["text"])
            except (KeyError, TypeError, ValueError, AttributeError) as error:
                gap = {"category": "INVALID_CLAIM_BINDING", "missing_support": str(error)}
            else:
                review = ask("fact_review", FACT_REVIEW, {"task": task, "facts": draft})
                verified = review.get("decision") == "PASS" and (
                    set(review.get("passed_ids", [])) == {item["id"] for item in claims}
                )
                facts = draft | {"verified": verified, "review": review}
                save(root / f"fact_sheet_round_{index}.json", facts)
                gap = review.get("research_gap") or {
                    "category": "CLAIM_REVIEW", "missing_support": review.get("blocking_reason")
                }
                if verified:
                    save(frozen, facts)
                    save(history_path, history + [record | {"verified": True}])
                    event("fact_sheet", "FROZEN", {"sha256": digest(facts), "round": index})
                    return facts
        record["research_gap"] = gap
        history.append(record)
        save(history_path, history)
        event("research_gap", "REPLAN", record)
    raise ValueError("No independently verified fact sheet after three evidence rounds")


def _select_passages(evidence, goal, gap):
    def words(value):
        return set(re.findall(r"[a-z]{4,}", value.lower()))
    targets = words(goal + " " + str(gap or ""))
    candidates = [
        (source, passage) for source in evidence
        for passage in source_quality(source)["usable_passages"]
    ]
    candidates.sort(key=lambda row: (
        -len(words(row[1]["text"]) & targets),
        {"TEXTBOOK": 0, "FULL_TEXT": 1, "ABSTRACT": 2}.get(row[0].get("evidence_level"), 1),
    ))
    unique = {passage["text"]: (source, passage) for source, passage in reversed(candidates)}
    return {str(index): (source, passage | {"text": passage["text"][:1600]})
            for index, (source, passage) in enumerate(list(reversed(unique.values()))[:16], 1)}



def research_scene_gap(root, task, context, ask):
    """Collect independent support for a located scene defect without editing frozen claims."""
    evidence_path = root / "supplemental_evidence.json"
    cached = load(evidence_path)
    if cached is not None:
        return cached
    retriever = ScientificEvidenceRetriever(root / "research", limit=8, visual_limit=0)
    queries = ask("scene_evidence_plan", """Return JSON {search_queries:[string]}.
Write up to two precise English scientific searches for the specific identified gap.
Preserve the subject, biological scope and meaning of the frozen claims.""", context)
    scope = {"topic_id": "scene_gap", "user_request": task["request"],
             "research_question": " ".join(queries["search_queries"])}
    found = retriever.retrieve(scope, {"search_queries": queries["search_queries"], "candidate_urls": []})
    bound = {claim["source_url"] for claim in context["claims"]}
    added = [row for row in found["evidence"] if row["url"] not in bound]
    passages = _select_passages(added, task["request"], context.get("repair_feedback"))
    citations = {key: {"url": source["url"], "location": passage["location"], "text": passage["text"]}
                 for key, (source, passage) in passages.items()}
    if citations:
        review = ask("scene_evidence_review", """Return JSON {decision:PASS|REVISE,
passage_ids:[string],reason:string}. PASS only if the new passages clarify the specific
reported gap without requiring any modification of the original frozen claims.
Return the real supporting passage IDs. The scene video still needs its own review.""",
                     context | {"new_passages": citations})
    else:
        review = {"decision": "REVISE", "reason": "No new readable independent support"}
    ids = review.get("passage_ids", [])
    passed = review.get("decision") == "PASS" and bool(ids) and all(key in citations for key in ids)
    record = {"passed": passed, "review": review, "source_passages": citations,
              "retrieval_failures": found["failures"]}
    save(evidence_path, record)
    return record