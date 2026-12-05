"""Structural score/animation checks; historical facts live in independent references."""
import re
import unicodedata


def name_key(value):
    if isinstance(value, dict):
        value = value.get("name", "")
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", str(value)).encode("ascii", "ignore").decode().lower())


def same_player(a, b):
    a, b = name_key(a), name_key(b)
    return bool(a and b and (a == b or a.endswith(b) or b.endswith(a)))


def score(value):
    if not isinstance(value, str) or not re.fullmatch(r"\s*\d+\s*:\s*\d+\s*", value):
        raise ValueError(f"Invalid score {value!r}")
    return tuple(map(int, value.split(":")))


def minute(value):
    m = re.fullmatch(r"(\d+)(?:\+(\d+))?['′]?", str(value))
    if not m:
        raise ValueError(f"Invalid goal minute {value!r}")
    return int(m[1]) + int(m[2] or 0)


def validate_scores(plan, trusted_topic=None):
    errors, current, last = [], None, -1
    for i, seg in enumerate(plan.get("segments", []), 1):
        try:
            sc = seg["scene"]
            typ = sc.get("type")
            if typ not in ("goals_list", "goal_replay"):
                continue
            before = score(sc["score_from" if typ == "goals_list" else "score_before"])
            if current is not None and before != current:
                raise ValueError("Score discontinuity")
            current = before
            if typ == "goals_list":
                goals = sc["goals"]
            else:
                play = sc.get("play") or {}
                result = play.get("result", "goal")
                if result not in ("goal", "saved", "post", "miss"):
                    raise ValueError("Invalid play result")
                goals = [sc] if result == "goal" else []
                actors, touches = play.get("actors", []), play.get("touches", [])
                if play:
                    ids = {a["id"] for a in actors}
                    if len(ids) != len(actors) or not touches or any(t["by"] not in ids for t in touches):
                        raise ValueError("Invalid animation actor reference")
                    for role in ("scorer", "assist"):
                        obj = sc.get(role)
                        if obj:
                            matches = [a for a in actors if a.get("role") == role]
                            if len(matches) != 1:
                                raise ValueError(f"Missing or duplicate actor: {role}")
                            actor = matches[0]
                            if (actor.get("team") != "att" or actor.get("num") != obj.get("num")
                                    or not same_player(actor.get("name"), obj.get("name"))):
                                raise ValueError(f"Actor identity/team/number mismatch: {role}")
                            if not any(t["by"] == actor["id"] for t in touches):
                                raise ValueError(f"No touch by {role}")
                    keepers = [a for a in actors if a.get("role") == "keeper"]
                    if len(keepers) != 1 or keepers[0].get("team") != "def":
                        raise ValueError("Keeper must belong to defending team")
                    if result == "goal":
                        scorer = next(a for a in actors if a.get("role") == "scorer")
                        if touches[-1]["by"] != scorer["id"] or touches[-1].get("kind") not in (
                                "shot", "header", "volley", "chip", "free_kick", "penalty", "rebound"):
                            raise ValueError("Final scoring touch must belong to scorer")
            for g in goals:
                team = g["team"]
                if team not in ("A", "B"):
                    raise ValueError("Invalid team")
                when = minute(g["minute"])
                if when < last:
                    raise ValueError("Goals out of order")
                last = when
                current = (current[0] + (team == "A"), current[1] + (team == "B"))
            if typ == "goal_replay" and score(sc["score_after"]) != current:
                raise ValueError("Incorrect score_after")
        except (KeyError, TypeError, ValueError, StopIteration) as e:
            errors.append(f"Scene {i}: {e}")
    from validate_history import historical_report
    errors.extend(historical_report(plan, trusted_topic=trusted_topic)["errors"])
    return errors
