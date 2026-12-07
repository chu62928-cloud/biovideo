"""Compile claim-bound visual questions and match them to explicit figure descriptions."""
import re

# Each slot must be explicitly described in the caption or accessibility text.
SLOTS = {
    "appearance": ("subject",),
    "micrograph": ("subject", "boundary"),
    "curve": ("subject", "x_axis", "y_axis", "phase"),
    "direction": ("subject", "origin", "destination"),
    "sequence": ("subject", "before", "after"),
}
FORM = {
    "micrograph": r"\b(?:micrographs?|microscopy|photomicrographs?)\b|显微照|显微图",
    "curve": r"\b(?:plots?|graphs?|curves?|traces?)\b|曲线图|折线图",
    "direction": r"\barrows?\b|箭头|→",
    "sequence": r"\b(?:sequence|time[- ]lapse|time series|successive|sequential)\b|时序|连续图",
}
PROMPT = """
Return JSON {scenes:[{scene_id,states:[{state_id,evidence_needs:[...]}]}]}.
Copy every supplied scene and state ID. For each state supply its visual questions.
Include its identifying structure and a separate question for each visible change
taught in this state. Use {role:structure|change, claim_id, kind, slots, view}.
Use one scene claim per question. Use short English source-search terms (one noun or brief noun phrase per slot) for slots
and view, or an empty view unless an anatomical orientation is expressly required. Use only the animal or structure name in subject. Keep incidental setting out of subject. Use direction only for physical motion with a visible
source and destination. For a change in shape or posture ask for a sequence. Never invent a path.
Prefer terms from the quoted source. Each question must be answerable from its bound claim. Kinds and required slots:
appearance(subject), micrograph(subject,boundary), curve(subject,x_axis,y_axis,phase),
direction(subject,origin,destination), sequence(subject,before,after).
Use appearance or micrograph for structure. For a change choose a directed diagram,
a curve, or an ordered sequence. Use the subject's common name and specific observable
endpoints, quantity or phase. Keep the grounded question distinct from its source quote.
"""


def need_problem(need, claim_ids):
    if not isinstance(need, dict):
        return "an evidence question object"
    kind = need.get("kind")
    role = need.get("role")
    allowed = ("appearance", "micrograph") if role == "structure" else ("curve", "direction", "sequence")
    if role not in ("structure", "change") or kind not in allowed or need.get("claim_id") not in claim_ids:
        return "a supported role, figure kind and a claim belonging to this scene"
    slots = need.get("slots")
    if not isinstance(slots, dict) or set(slots) != set(SLOTS[kind]):
        return f"{kind} slots {SLOTS[kind]}"
    if any(not isinstance(v, str) or not v.strip() or len(v) > 120 for v in slots.values()):
        return "short, nonempty slot descriptions"
    if not isinstance(need.get("view", ""), str):
        return "a view description"


def evidence_checklist(scene, facts):
    claims = {c["id"]: c for c in facts["claims"]}
    contract = scene["observable_contract"]
    items = []
    for state in scene["states"]:
        for need in state.get("evidence_needs", []):
            claim = claims[need["claim_id"]]
            items.append({**need, "state_id": state["state_id"],
                          "source": {k: claim[k] for k in ("statement", "support", "source_url", "location",
                                                          "passage_id", "evidence_id") if k in claim}})
    return {"items": items, "visible_action": contract["visible_action"],
            "forbidden_errors": contract["forbidden_errors"]}


def phrase(value):
    return r"(?<!\w)" + r"[\s_-]+".join(re.escape(w) for w in value.strip().split()) + r"(?!\w)"


def figure_fields(need, figure, *, subject_match=False):
    """Retain literal matches. Require explicit direction, axis roles and panel order."""
    kind, slots = need["kind"], need["slots"]
    description = " ".join([figure.get("alt_text", ""), figure.get("caption", "")]).casefold()
    if kind in FORM and not re.search(FORM[kind], description):
        return {}
    matched = {key: value for key, value in slots.items() if re.search(phrase(value.casefold()), description)}
    if subject_match:
        matched["subject"] = slots["subject"]
    if len(matched) != len(slots):
        return {}
    if kind == "appearance" and re.search(FORM["curve"], description):
        return {}
    def term(key):
        return phrase(slots[key].casefold())
    def contains(pattern):
        return re.search(pattern, description) is not None
    if kind == "direction" and not contains(
        r"(?:arrow(?:s)?(?:\s+\w+){0,3}\s+from\s+|from\s+)" + term("origin") +
        r"\s+(?:to|into|towards?)\s+" + term("destination") + "|" +
        term("origin") + r"\s*→\s*" + term("destination")
    ):
        return {}
    if kind == "sequence" and not contains(term("before") +
        r"[^.;]{0,60}?(?:\bthen\b|\bfollowed by\b|\bto\b|→)[^.;]{0,35}?" + term("after")):
        return {}
    if kind == "curve":
        def on_axis(key, axis):
            role = r"\b" + axis + r"[- ]axis\b"
            return contains(role + r"\s*[:=(]\s*" + term(key) + "|" +
                            term(key) + r"\s*(?:\(|on (?:the )?)" + role)
        if not ((on_axis("x_axis", "x") and on_axis("y_axis", "y")) or
                contains(term("y_axis") + r"\s+(?:vs\.?|versus|against)\s+" + term("x_axis"))):
            return {}
    return matched


def attach_evidence_questions(board, facts, ask, event=None):
    shots = board["scenes"]
    context = {"claims": [{k: c[k] for k in ("id", "statement", "support") if k in c} for c in facts["claims"]],
               "scenes": [{k: s[k] for k in ("scene_id", "title", "states", "observable_contract")} for s in shots]}
    # Bind only exact scene/state pairs. Never let a retrieval annotation rewrite the approved shot.
    for attempt in range(2):
        try:
            reply = ask("scene_evidence_questions", PROMPT, context)
            lists = {}
            for shot in reply["scenes"]:
                for row in shot["states"]:
                    key = (shot["scene_id"], row["state_id"])
                    if key in lists:
                        raise ValueError(f"duplicate state {key}")
                    lists[key] = row["evidence_needs"]
            expected = {(s["scene_id"], r["state_id"]) for s in shots for r in s["states"]}
            if set(lists) != expected:
                raise ValueError("copy the supplied scene and state IDs exactly")
            for shot in shots:
                groups = [lists[shot["scene_id"], r["state_id"]] for r in shot["states"]]
                for group in groups:
                    if not isinstance(group, list) or not 1 <= len(group) <= 5:
                        raise ValueError("one to five questions per state")
                    for n in group:
                        problem = need_problem(n, shot["observable_contract"]["claim_ids"])
                        if problem:
                            raise ValueError(problem)
                    if not any(n["role"] == "structure" for n in group):
                        raise ValueError("include a structure question in each state")
                if not any(n["role"] == "change" for group in groups for n in group):
                    raise ValueError("include a change question for the scene's visible action")
            break
        except (KeyError, ValueError, TypeError) as error:
            context["correction"] = str(error)
            if event:
                event("scene_evidence_questions", "INVALID_FORMAT", {"attempt": attempt + 1, "reason": str(error)})
    else:
        for shot in shots:
            shot["evidence_checklist"] = {"status": "unavailable", "reason": context["correction"], "items": []}
        return
    for shot in shots:
        states = [r | {"evidence_needs": lists[shot["scene_id"], r["state_id"]]} for r in shot["states"]]
        shot["evidence_checklist"] = evidence_checklist(shot | {"states": states}, facts)
    if event:
        event("scene_evidence_questions", "READY", {"questions": sum(map(len, lists.values()))})
