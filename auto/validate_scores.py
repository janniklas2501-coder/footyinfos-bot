import re

def validate_scores(plan):
    errors = []
    current = None
    last = -1
    def score(value):
        if not isinstance(value, str) or not re.fullmatch(r"\s*\d+\s*:\s*\d+\s*", value):
            raise ValueError(f"Invalid score {value!r}")
        return tuple(map(int, value.split(":")))
    for i, seg in enumerate(plan.get("segments", []), 1):
        sc = seg["scene"]
        typ = sc.get("type")
        if typ not in ("goals_list", "goal_replay"):
            continue
        try:
            before = score(sc["score_from" if typ == "goals_list" else "score_before"])
            if current is not None and before != current:
                raise ValueError("Score discontinuity")
            current = before
            if typ == "goals_list":
                goals = sc["goals"]
            else:
                play = sc.get("play") or {}
                result = play.get("result", "goal")
                goals = [sc] if result == "goal" else []
                actors = play.get("actors", [])
                if actors:
                    ids = {a["id"] for a in actors}
                    if len(ids) != len(actors) or any(t["by"] not in ids for t in play.get("touches", [])):
                        raise ValueError("Invalid animation actor reference")
                    for role in ("scorer", "assist"):
                        obj = sc.get(role)
                        if obj and not any(a.get("role") == role and a.get("num") == obj.get("num") for a in actors):
                            raise ValueError(f"Actor number mismatch: {role}")
            for g in goals:
                team = g["team"]
                if team not in ("A", "B"):
                    raise ValueError("Invalid team")
                m = re.fullmatch(r"(\d+)(?:\+(\d+))?['′]?", g["minute"])
                if not m:
                    raise ValueError("Invalid goal minute")
                minute = int(m[1]) + int(m[2] or 0)
                if minute < last:
                    raise ValueError("Goals out of order")
                last = minute
                current = (current[0] + (team == "A"), current[1] + (team == "B"))
            if typ == "goal_replay" and score(sc["score_after"]) != current:
                raise ValueError("Incorrect score_after")
        except (KeyError, TypeError, ValueError) as e:
            errors.append(f"Scene {i}: {e}")
    # Independently curated reference for this match; other matches need their own data.
    topic = plan.get("topic", "").lower()
    if "2012" in topic and "qpr" in topic and "agüero" in topic:
        expected = [(39,"A","zabaleta"),(48,"B","cissé"),(66,"B","mackie"),
                    (92,"A","džeko"),(94,"A","agüero")]
        actual = []
        for seg in plan.get("segments", []):
            sc = seg["scene"]
            if sc.get("type") == "goals_list":
                gs = sc.get("goals", [])
            elif sc.get("type") == "goal_replay" and (sc.get("play") or {}).get("result","goal") == "goal":
                gs = [sc]
                minute = sc.get("minute","")
                expected_players = {"90+2'": (10,21), "92'": (10,21),
                                    "90+4'": (16,45), "94'": (16,45)}
                if minute in expected_players:
                    if (sc.get("scorer",{}).get("num"), sc.get("assist",{}).get("num")) != expected_players[minute]:
                        errors.append("Historical player number mismatch")
            else:
                continue
            for g in gs:
                m = re.fullmatch(r"(\d+)(?:\+(\d+))?['′]?", g.get("minute",""))
                name = g.get("scorer","")
                if isinstance(name,dict):
                    name = name.get("name","")
                if m:
                    actual.append((int(m[1])+int(m[2] or 0),g.get("team"),name.lower().split()[-1] if name else ""))
        if actual != expected or current != (3,2):
            errors.append("Historical Manchester City QPR 2012 goal sequence mismatch")
    return errors
