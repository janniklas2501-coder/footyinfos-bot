"""Zusätzliche harte Prüfungen für Claudes Skripte (Fußball + Darts). Jede Funktion gibt eine Liste von Fehlern zurück.

- shootout_errors:  Elfmeterschießen vollständig? (Schützen im Wechsel, Entscheidung genau beim letzten Schuss)
- coverage_errors:  Hat JEDES Segment, der Titel und die Caption einen eigenen Beleg?
- scene_errors:     Namen, Rückennummern und Torminuten in den Grafiken stehen so in den Quellen?
- score_errors:     Jedes Ergebnis im Text ("3:2", "11-5") steht in den Quellen?
- second_source_errors: Kernfakten zusätzlich mit einer Quelle außerhalb von Wikipedia abgeglichen?
"""
import re
import unicodedata

SECOND_MIN = {"footy": 3, "darts": 2}


def fold(s):
    """Kleinbuchstaben ohne Akzente/Bindestriche – für den Namensvergleich."""
    s = str(s).replace("ø", "o").replace("Ø", "O").replace("ł", "l").replace("Ł", "L").replace("đ", "d").replace("ı", "i")
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return s


def surname(name):
    parts = [w for w in re.split(r"\s+", str(name).strip()) if w]
    return parts[-1] if parts else ""


# ---------------- Elfmeterschießen ----------------
def _decided(kicks):
    """Steht der Sieger nach diesen Schüssen fest?"""
    n = {"A": 0, "B": 0}
    g = {"A": 0, "B": 0}
    for k in kicks:
        n[k["team"]] += 1
        g[k["team"]] += k.get("result", "goal") == "goal"
    if n["A"] <= 5 and n["B"] <= 5:
        return g["A"] > g["B"] + 5 - n["B"] or g["B"] > g["A"] + 5 - n["A"]
    return n["A"] == n["B"] and g["A"] != g["B"]


def shootout_errors(plan):
    lists = [s["scene"].get("kicks") or [] for s in plan.get("segments", []) if (s.get("scene") or {}).get("type") == "shootout"]
    if not lists:
        return []
    errs = []
    if any(x != lists[0] for x in lists[1:]):
        errs.append("Elfmeterschießen: die kicks-Liste muss in jeder shootout-Szene gleich sein")
    k = lists[0]
    if not k or any(x.get("team") not in ("A", "B") or x.get("result", "goal") not in ("goal", "saved", "over", "post") for x in k):
        return errs + ["Elfmeterschießen: kicks leer oder team/result ungültig"]
    for i in range(1, len(k)):
        if k[i]["team"] == k[i - 1]["team"]:
            errs.append(f"Elfmeterschießen: nach {k[i-1].get('name')} fehlt ein Schütze (zweimal Team {k[i]['team']} hintereinander)")
    for i, s in enumerate(plan.get("segments", []), 1):
        sc = s.get("scene") or {}
        if sc.get("type") == "shootout" and int(sc.get("to", len(k))) - int(sc.get("from", 0)) > 3:
            errs.append(f"Segment {i}: mehr als 3 Elfmeter in einer Szene – die letzten Schüsse wären im Video nicht zu sehen")
    if not errs:
        if not _decided(k):
            errs.append("Elfmeterschießen: nach dem letzten Schuss der Liste steht noch kein Sieger fest – Liste unvollständig oder Ergebnis falsch")
        early = next((i for i in range(1, len(k)) if _decided(k[:i])), None)
        if early:
            errs.append(f"Elfmeterschießen: schon nach Schuss {early} ({k[early-1].get('name')}) entschieden – Reihenfolge/Ergebnis prüfen")
    return errs


# ---------------- Beleg pro Segment ----------------
def coverage_errors(plan, skip=lambda s: False):
    """factcheck-Einträge tragen "seg": Segmentnummer ab 1, "title" oder "caption" (auch als Liste)."""
    seen = set()
    for c in plan.get("factcheck") or []:
        if isinstance(c, dict):
            v = c.get("seg")
            seen |= {str(x) for x in (v if isinstance(v, list) else [v])}
    free = {str(x) for x in plan.get("no_facts") or []}      # Segmente ohne jede Tatsachenbehauptung (reine Stimmung/Frage)
    errs = []
    need = [("title", plan.get("title", "")), ("caption", plan.get("caption", ""))]
    for i, s in enumerate(plan.get("segments", []), 1):
        if (s.get("scene") or {}).get("type") != "outro" and not skip(s):
            need.append((str(i), s.get("text", "")))
    for key, text in need:
        if key in seen:
            continue
        if key in free and not re.search(r"\d", text):
            continue
        errs.append(f'kein Beleg für {"Segment " + key if key.isdigit() else key}: {text[:60]!r} '
                    '(factcheck-Eintrag mit "seg" ergänzen; ohne Tatsache und ohne Zahl: Nummer in "no_facts")')
    return errs


# ---------------- Namen, Nummern, Minuten in den Grafiken (Fußball) ----------------
def _near(src, name, pattern, before, after):
    n = fold(surname(name))
    if not n:
        return False
    for m in re.finditer(re.escape(n), src):
        if re.search(pattern, src[max(0, m.start() - before): m.end() + after]):
            return True
    return False


def scene_errors(plan, src):
    s = fold(src)
    errs = []
    people, goals = {}, []
    for i, seg in enumerate(plan.get("segments", []), 1):
        sc = seg.get("scene") or {}
        for role in ("scorer", "assist"):
            if isinstance(sc.get(role), dict):
                people.setdefault((sc[role].get("name"), sc[role].get("num")), i)
        if sc.get("keeper"):
            people.setdefault((sc["keeper"], None), i)
        for a in (sc.get("play") or {}).get("actors") or []:
            if a.get("name"):
                people.setdefault((a["name"], a.get("num")), i)
        for k in sc.get("kicks") or []:
            people.setdefault((k.get("name"), k.get("num")), i)
        if sc.get("type") == "goal_replay" and (sc.get("play") or {}).get("result", "goal") == "goal":
            goals.append((i, (sc.get("scorer") or {}).get("name"), sc.get("minute")))
        for g in sc.get("goals") or []:
            goals.append((i, g.get("scorer"), g.get("minute")))
    for (name, num), i in people.items():
        if not name:
            continue
        if fold(surname(name)) not in s:
            errs.append(f"Segment {i}: Name {name!r} steht nicht (so) in den Quellen – echte Schreibweise verwenden oder weglassen")
        elif num is not None and not _near(s, name, rf"(?<!\d){re.escape(str(num))}(?!\d)", 40, 25):
            errs.append(f"Segment {i}: Rückennummer {num} für {name} nicht belegt – Spielbox (raw:) holen oder den Spieler ohne Nummer nur im Text nennen")
    for i, name, minute in goals:
        base = re.match(r"\d+", str(minute or ""))
        if name and base and not _near(s, name, rf"(?<!\d){base.group(0)}(?!\d)", 160, 160):
            errs.append(f"Segment {i}: Torminute {minute} für {name} nicht belegt")
    return errs


# ---------------- Ergebnisse im Text ----------------
def score_errors(plan, src, skip=lambda s: False):
    known = set()
    for seg in plan.get("segments", []):
        sc = seg.get("scene") or {}
        for k in ("score_before", "score_after", "score_from"):
            known |= set(re.findall(r"\d+", str(sc.get(k) or ""))) and {tuple(re.findall(r"\d+", str(sc.get(k)))[:2])}
    pairs = {(a, b) for a, b in re.findall(r"(?<![\d.])(\d{1,2})\s*[:–—-]\s*(\d{1,2})(?!\d|\.\d)", src)}
    pairs |= known
    pairs |= {(b, a) for a, b in pairs}
    # Darts-Wikitext: Sätze stehen als eigene Felder "|3|...|1" – dort zählt nur der Beleg (coverage)
    texts = [plan.get("title", ""), plan.get("caption", "")] + [x.get("text", "") for x in plan.get("segments", []) if not skip(x)]
    bad = sorted({f"{a}:{b}" for t in texts for a, b in re.findall(r"(?<![\d.])(\d{1,2})\s*[:–-]\s*(\d{1,2})(?!\d|\.\d)", str(t))
                  if (a, b) not in pairs})
    return [f"Ergebnis nicht in den Quellen: {bad}"] if bad else []


# ---------------- Zweite Quelle ----------------
def second_source_errors(plan, ch):
    good = [c for c in plan.get("crosscheck") or [] if isinstance(c, dict) and c.get("claim") and c.get("found")
            and re.match(r"https?://", str(c.get("url", ""))) and "wikipedia." not in c["url"]]
    n = SECOND_MIN[ch]
    return [] if len(good) >= n else [
        f'"crosscheck" braucht mind. {n} Einträge {{claim, url, found}}: Kernfakten per WebSearch mit einer Quelle AUSSERHALB von Wikipedia abgleichen']


def quote_in_order(quote_tokens, src_tokens, src_index):
    """Zitat-Wörter in richtiger Reihenfolge und dicht beieinander (max. 10 % Lücken/Abweichung)."""
    q = [w for w in quote_tokens if len(w) > 1 or w.isdigit()]
    if len(q) < 3:
        return False
    rare = min(range(len(q)), key=lambda i: len(src_index.get(q[i], ())) or 10**9)
    for pos in src_index.get(q[rare], ()):
        lo = max(0, pos - 2 * rare - 12)
        win = src_tokens[lo: pos + 2 * (len(q) - rare) + 12]
        prev = [0] * (len(win) + 1)                 # längste gemeinsame Teilfolge
        for a in q:
            cur = [0]
            for j, b in enumerate(win):
                cur.append(prev[j] + 1 if a == b else max(prev[j + 1], cur[j]))
            prev = cur
        if prev[-1] >= 0.9 * len(q):
            return True
    return False
