import pytest
from biology_expert.causal_order import causal_findings


@pytest.mark.parametrize("effect,visible,valid", [(0.7, True, True), (0.3, True, False),
                                                 (0.2, True, False), (0.7, False, False)])
def test_response_follows_visible_driver(effect, visible, valid):
    contract = {"entity_states": {"driver": {"visible": visible, "events": [{"at_frac": 0.3, "to_state": "active"}]},
                                  "response": {"events": [{"at_frac": effect, "to_state": "open"}]}},
                "causal_links": [{"claim_id": "C1", "cause": ["driver", "active"], "effect": ["response", "open"]}]}
    assert (not causal_findings(contract, {"C1"})) == valid


def test_legacy_contract_without_links():
    assert causal_findings({}, set()) == []


def test_only_declared_ties_move_inside_the_next_event_interval():
    from biology_expert.causal_order import separate_tied_beats
    rows = {name: {"events": [{"at_frac": t, "to_state": "active"}]} for name, t in
            [("driver", .3), ("response", .3), ("next", .34)]}
    c = {"entity_states": rows, "causal_links": [{"claim_id": "C1", "cause": ["driver", "active"],
                                                  "effect": ["response", "active"]}]}
    fixed, changes = separate_tied_beats(c)
    assert changes[0]["after"] == .32 and rows["response"]["events"][0]["at_frac"] == .3
    assert not causal_findings(fixed, {"C1"})
    assert separate_tied_beats(fixed)[1] == []
