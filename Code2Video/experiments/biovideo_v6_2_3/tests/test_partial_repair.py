from biology_expert.v6_research import freeze_facts
from biology_expert.v6_state import load


def test_partial_fact_repair_executes_when_evidence_sufficient_and_mismatch_reason_present(tmp_path):
    class Retriever:
        def textbook_candidates(self, queries, *, excluded):
            assert not excluded, "Partial repair should reuse the accepted evidence"
            return [{"id": "s", "canonical_url": "https://example.org/source"}], []

        def fetch(self, url, topic_id):
            return {"evidence_id": "s", "url": url, "title": "Source", "passages": [
                {"location": "body", "text": "An external force can change a structure's shape. "
                 "The direction of the force affects the direction of the change. "
                 "The extent of deformation depends on the material."}]}

    original = [
        {"id": "c1", "statement": "A force can change a structure's shape.", "passage_id": "1"},
        {"id": "c2", "statement": "The force direction affects the direction of change.", "passage_id": "1"},
        {"id": "c3", "statement": "Deformation depends on the material and is always reversible.", "passage_id": "1"},
    ]
    corrected = original[:2] + [original[2] | {"statement": "Deformation depends on the material."}]
    gap = {"missing_mechanisms": [], "source_mismatch_reason": "The passage does not establish reversibility.",
           "evidence_sufficient_for_repair": True, "suggested_action": "Remove the recovery assertion from c3."}

    for replan_action in ("partial_fact_repair", "escalate_human"):
        root = tmp_path / replan_action
        stages, events = [], []

        def ask(stage, _prompt, context):
            stages.append(stage)
            if stage == "research_plan":
                return {"search_queries": ["structure deformation"]}
            if stage == "textbook_select":
                return {"candidate_ids": ["s"]}
            if stage == "source_relevance":
                return {"sources": [{"id": "s", "accepted": True}]}
            if stage == "fact_sheet":
                return {"claims": original}
            if stage == "research_replan":
                assert context["research_gap"] == gap
                return {"action": replan_action, "source_route": "TEXTBOOK"}
            if stage == "fact_repair":
                assert context["research_gap"] == gap
                assert context["previous_facts"]["claims"][2]["statement"] == original[2]["statement"]
                assert context["passed_ids"] == ["c1", "c2"]
                return {"claims": corrected}
            assert stage == "fact_review"
            assert not (root / "fact_sheet.json").exists()
            claims = context["facts"]["claims"]
            if claims[2]["statement"] == original[2]["statement"]:
                return {"decision": "REVISE", "passed_ids": ["c1", "c2"], "research_gap": gap}
            assert claims[2]["statement"] == corrected[2]["statement"]
            return {"decision": "PASS", "passed_ids": ["c1", "c2", "c3"]}

        facts = freeze_facts(root, {"request": "Explain how a force deforms a structure."}, ask,
                             lambda *row: events.append(row), Retriever())
        rounds = load(root / "research_rounds.json")
        assert stages[-4:] == ["fact_review", "research_replan", "fact_repair", "fact_review"]
        assert rounds[1]["action"] == "partial_fact_repair" and rounds[1]["reviewed"]
        assert rounds[1]["attempts"] == []
        assert facts["verified"] and facts["review"]["passed_ids"] == ["c1", "c2", "c3"]
        assert facts["claims"][:2] == load(root / "fact_sheet_round_0.json")["facts"]["claims"][:2]
        if replan_action == "escalate_human":
            assert any(event[1] == "NORMALIZED" and event[2]["action"] == "partial_fact_repair"
                       for event in events)
