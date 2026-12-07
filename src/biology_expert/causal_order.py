"""Resolve causal links against the visible state-change timeline of a shot."""


def causal_findings(contract, claims):
    links = contract.get("causal_links", [])
    if not isinstance(links, list) or len(links) > 24:
        return ["causal_links must be an array of at most 24 visible dependencies"]
    rows = contract.get("entity_states", {})
    findings = []
    for index, link in enumerate(links):
        if not isinstance(link, dict) or not isinstance(link.get("claim_id"), str) or link["claim_id"] not in claims:
            findings.append(f"link {index + 1}: cite a frozen claim assigned to this shot")
            continue
        times = []
        for role in ("cause", "effect"):
            ref = link.get(role)
            if not isinstance(ref, list) or len(ref) != 2 or not all(isinstance(x, str) for x in ref):
                break
            entity, state = ref
            row = rows.get(entity, {}) if isinstance(rows, dict) else {}
            if not isinstance(row, dict) or row.get("visible", True) is not True:
                break
            if not isinstance(row.get("events", []), list):
                break
            matches = [event.get("at_frac") for event in row.get("events", [])
                       if isinstance(event, dict) and event.get("to_state") == state]
            if role == "cause" and row.get("opening") == state:
                matches.insert(0, 0)
            if len(matches) != 1 or type(matches[0]) not in (int, float) or not 0 <= matches[0] <= 1:
                break
            times.append(matches[0])
        if len(times) != 2:
            findings.append(f"link {index + 1}: both endpoints must identify a unique visible state change; "
                            "a visible opening state can establish the cause")
        elif link["cause"] == link["effect"] or times[0] >= times[1]:
            findings.append(f"link {index + 1}: show the cause {link['cause']} ({times[0]:g}) before "
                            f"the effect {link['effect']} ({times[1]:g}) for a separately narrated sequence")
    return findings
