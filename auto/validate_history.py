"""Compare structured events to independently curated, source-backed references.

A passing reference covers only the fields listed in the report. Unknown matches
remain explicitly unverified; this is not an automated fact-check of narration.
"""
import json
from pathlib import Path
from validate_scores import minute, name_key, same_player, score

REFERENCES = Path(__file__).with_name("references")


def historical_report(plan, trusted_topic=None):
    refs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(REFERENCES.glob("*.json"))]
    names = {name_key(t.get("name", "")) for t in plan.get("teams", {}).values()}
    context = trusted_topic if trusted_topic is not None else " ".join(
        str(plan.get(k, "")) for k in ("topic", "title", "match_date"))
    context_key = name_key(context)
    candidates = []
    for ref in refs:
        topic_match = (ref["date"][:4] in context and all(
            any(name_key(alias) in context_key for alias in aliases)
            for aliases in ref["teams"].values()))
        saved_match = (trusted_topic is None and (
            plan.get("match_id") == ref["id"] or (
                ref["date"][:4] in context and all(
                    any(name_key(alias) in names for alias in aliases)
                    for aliases in ref["teams"].values()))))
        if topic_match or saved_match:
            candidates.append(ref)
    report = dict(status="unverified", reference=None, checked_fields=[],
                  unchecked_fields=["All historical claims: no independent reference for this match"],
                  sources=[], errors=[])
    if not candidates:
        return report
    if len(candidates) != 1:
        report["errors"].append("Ambiguous historical reference")
        return report
    ref = candidates[0]
    report.update(reference=ref["id"], checked_fields=ref["checked_fields"],
                  unchecked_fields=ref["unchecked_fields"], sources=ref["sources"])
    errors = report["errors"]
    for key, aliases in ref["teams"].items():
        if name_key(plan.get("teams", {}).get(key, {}).get("name", "")) not in {name_key(a) for a in aliases}:
            errors.append(f"Historical team order mismatch: {key}")
    if plan.get("match_date") and plan["match_date"] != ref["date"]:
        errors.append("Historical match date mismatch")
    events = []
    for i, seg in enumerate(plan.get("segments", []), 1):
        sc = seg.get("scene", {})
        typ = sc.get("type")
        if typ == "goals_list":
            goals = sc.get("goals", [])
        elif typ == "goal_replay" and (sc.get("play") or {}).get("result", "goal") == "goal":
            goals = [sc]
        else:
            continue
        for goal in goals:
            try:
                events.append((minute(goal["minute"]), goal["team"], goal.get("scorer", ""), sc, i))
            except (KeyError, TypeError, ValueError):
                errors.append(f"Historical event is malformed in scene {i}")
    expected = ref["goals"]
    if len(events) != len(expected):
        errors.append("Historical goal count mismatch")
    for event, known in zip(events, expected):
        when, team, scorer, sc, i = event
        if when != known["minute"] or team != known["team"] or not same_player(scorer, known["scorer"]):
            errors.append(f"Historical goal sequence/player mismatch in scene {i}")
        if sc.get("type") == "goal_replay":
            for role in ("scorer", "assist"):
                verified = known.get(role)
                if not isinstance(verified, dict):
                    continue
                actual = sc.get(role) or {}
                if not same_player(actual.get("name"), verified["name"]) or actual.get("num") != verified["num"]:
                    errors.append(f"Historical {role} identity/number mismatch in scene {i}")
            if known.get("clock") and sc.get("goal_clock") != known["clock"]:
                errors.append(f"Historical winning-goal clock mismatch in scene {i}")
            if known.get("touch_kinds"):
                touches = (sc.get("play") or {}).get("touches", [])
                if [t.get("kind") for t in touches] != known["touch_kinds"]:
                    errors.append(f"Historical scoring action mismatch in scene {i}")
    for seg in plan.get("segments", []):
        sc = seg.get("scene", {})
        if sc.get("type") == "hook" and ":" in str(sc.get("big", "")):
            try:
                if list(score(sc["big"])) != ref["final_score"]:
                    errors.append("Historical final-score preview mismatch")
            except ValueError as e:
                errors.append(str(e))
    report["status"] = "failed" if errors else "partial"
    return report


def validate_plan(plan):
    from validate_scores import validate_scores
    errors = validate_scores(plan)
    if errors:
        raise ValueError("Plan validation failed:\n" + "\n".join(errors))
    return dict(structural_status="passed", historical=historical_report(plan))
