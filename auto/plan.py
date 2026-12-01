"""Nächstes Thema wählen, mit Gemini (inkl. Google-Suche) recherchieren und Skript + Szenenplan als JSON schreiben.

python auto/plan.py out/plan.json [--topic "..."]
"""
import json, os, re, sys, time, urllib.request, urllib.error

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIGS = [("gemini-3.8-flash", True), ("gemini-3-flash-preview", True), ("gemini-3.8-flash", False), ("gemini-3-flash-preview", False)]
TYPES = {"hook", "matchup", "goals_list", "fans", "goal_replay", "big_stat", "facts", "shootout", "trophy", "outro"}
PATTERNS = {"header_cross", "tap_in", "free_kick", "solo_run", "counter", "chip", "penalty", "penalty_rebound", "long_shot", "save"}

PROMPT = """Du schreibst Skripte für den TikTok-Kanal @footyinfos: animierte Kurzvideos über legendäre Fußballspiele
mit spannendem Spielverlauf. Sprache Deutsch, Du-Ansprache, packend, leicht humorvoll, wie ein guter Doku-Erzähler.

THEMA: {topic}

1. Recherchiere das Spiel mit der Google-Suche. Jede Zahl, jeder Torschütze, jede Minute, jede Rückennummer muss stimmen.
   Wenn du dir bei einem Detail nicht sicher bist, lass es weg. Keine erfundenen Zitate.
2. Schreibe das Skript: 180–210 Wörter gesprochener Text, 10–13 Segmente (je 1–3 kurze Sätze).
   - Segment 1 = Hook, max. 12 Wörter, muss in 2 Sekunden packen.
   - In der Mitte ein Spannungsmoment („Doch dann…“).
   - Letztes Segment: Frage an die Zuschauer + „Schreib's in die Kommentare!“
   - Zahlen im Feld "text" als Ziffern (z. B. „54. Minute“, „3:2“); im Feld "spoken" alles so ausgeschrieben, wie es
     gesprochen wird („vierundfünfzigste Minute“, „drei zu zwei“). Fremde Namen in "spoken" so schreiben, dass eine
     deutsche Stimme sie richtig ausspricht (z. B. „Schmitzer“ für Šmicer). Wenn nichts anders ist: "spoken": null.
3. Wähle zu jedem Segment eine Szene. Szenentypen und Parameter:
   - hook: label (z. B. "WM-HALBFINALE"), big (Ergebnis wie "7 : 1", max 6 Zeichen), line (max 26 Zeichen), reveal_word (Wort aus dem Segment, ab dem line erscheint), icon ("trophy" oder null)
   - matchup: competition, headline (max 15 Zeichen, z. B. Stadt + Jahr), place (Stadion)
   - goals_list: score_from ("0:0"), goals: [{{minute:"23'", scorer:"Voller Name", team:"A"|"B"}}] (max 4; Nachname muss im Segmenttext vorkommen)
   - fans: team, mood ("sing"|"sad"|"cheer"), banner (max 16 Zeichen), cue_word
   - goal_replay: pattern ({patterns}), team (Team des Schützen), side ("left"|"right"), scorer {{name, num}}, assist {{name, num}} oder null,
     keeper (Name des gegnerischen Torwarts), minute ("54'"), score_before ("0 : 3", Reihenfolge A : B), score_after, goal_word (Wort im Segment, bei dem der Ball reingeht), goal_text ("TOR!")
     -> Für jedes wichtige Tor eine eigene goal_replay-Szene, Muster passend zum echten Tor wählen.
   - big_stat: team, big (max 10 Zeichen, z. B. "3 TORE"), small (max 22 Zeichen)
   - facts: title (max 16 Zeichen), items: [{{big (max 16), sub (max 32), cue (Wort aus dem Segment)}}] (max 3)
   - shootout: kicks: [{{name, num, team:"A"|"B", result:"goal"|"saved"|"over"|"post"}}] in echter Reihenfolge; jeder Nachname muss im Segmenttext vorkommen
   - trophy: team, title (max 12 Zeichen), sub (max 24 Zeichen)
   - outro: line1 (max 14), line2 (max 14), question (max 24)
   Szene 1 ist immer hook, die letzte immer outro. Nutze möglichst viele goal_replay-Szenen für die entscheidenden Tore.
4. Teams: A = erstes Team im Thema. short = 3 Buchstaben, color = Haupt-Trikotfarbe IN DIESEM SPIEL als Hex, color2 = Streifenfarbe oder null.

Antworte NUR mit einem JSON-Block:
```json
{{"title": "TikTok-Titel mit Emoji, max 90 Zeichen",
 "caption": "1–2 Sätze für die Beschreibung",
 "hashtags": "#fußball #... (6–8 Hashtags, immer #footyinfos)",
 "sources": ["URL", "URL"],
 "teams": {{"A": {{"short": "...", "name": "...", "color": "#......", "color2": null}}, "B": {{...}}}},
 "segments": [{{"text": "...", "spoken": null, "scene": {{"type": "...", ...}}}}]}}
```"""


def gemini(prompt, key):
    last = None
    for model, search in CONFIGS:
        body = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.6}}
        if search:
            body["tools"] = [{"google_search": {}}]
        for attempt in range(2):
            try:
                req = urllib.request.Request(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                    data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": key})
                data = json.load(urllib.request.urlopen(req, timeout=300))
                parts = data["candidates"][0]["content"]["parts"]
                print("Skript-Modell:", model, "mit Google-Suche" if search else "OHNE Google-Suche")
                return "".join(p.get("text", "") for p in parts)
            except urllib.error.HTTPError as e:
                last = f"{model}/{search}: {e.code} {e.read()[:600]}"
                print("Gemini-Fehler", last)
                if e.code in (400, 403, 404):
                    break
                time.sleep(25)
    raise RuntimeError(last)


def extract(txt):
    m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", txt, re.S)
    raw = m.group(1) if m else txt[txt.find("{"): txt.rfind("}") + 1]
    return json.loads(raw)


def check(plan):
    errs = []
    segs = plan.get("segments", [])
    if not 9 <= len(segs) <= 14:
        errs.append(f"{len(segs)} Segmente statt 10–13")
    words = sum(len((s.get("spoken") or s.get("text", "")).split()) for s in segs)
    if not 165 <= words <= 230:
        errs.append(f"{words} Wörter statt 180–210")
    for k in ("A", "B"):
        tm = plan.get("teams", {}).get(k, {})
        if not re.match(r"^#[0-9a-fA-F]{6}$", tm.get("color", "")):
            errs.append(f"Team {k}: color fehlt/ungültig")
    for i, s in enumerate(segs):
        sc = s.get("scene", {})
        if sc.get("type") not in TYPES:
            errs.append(f"Segment {i+1}: unbekannter Szenentyp {sc.get('type')}")
        if sc.get("type") == "goal_replay" and sc.get("pattern") not in PATTERNS:
            errs.append(f"Segment {i+1}: unbekanntes pattern {sc.get('pattern')}")
    if segs and segs[0].get("scene", {}).get("type") != "hook":
        errs.append("Szene 1 muss hook sein")
    if segs and segs[-1].get("scene", {}).get("type") != "outro":
        errs.append("letzte Szene muss outro sein")
    return errs, words


def next_topic():
    topics = [x.strip() for x in open(f"{ROOT}/state/topics.txt", encoding="utf-8") if x.strip()]
    done = {x.strip() for x in open(f"{ROOT}/state/done.txt", encoding="utf-8") if x.strip()}
    for t in topics:
        if t not in done:
            return t
    raise SystemExit("Keine offenen Themen mehr!")


def main():
    out = sys.argv[1]
    topic = sys.argv[sys.argv.index("--topic") + 1] if "--topic" in sys.argv else next_topic()
    print("Thema:", topic)
    key = os.environ["GEMINI_API_KEY"]
    prompt = PROMPT.format(topic=topic, patterns=", ".join(sorted(PATTERNS)))
    plan, errs = None, ["noch nicht erzeugt"]
    for attempt in range(3):
        try:
            txt = gemini(prompt if attempt == 0 else prompt + "\n\nKORRIGIERE diese Fehler der letzten Antwort: " + "; ".join(errs), key)
            plan = extract(txt)
        except Exception as e:
            errs = [f"kein gültiges JSON: {e}"]
            print(errs)
            continue
        errs, words = check(plan)
        print(f"Versuch {attempt+1}: {words} Wörter, Fehler: {errs}")
        if not errs:
            break
    if plan is None or any("Szenentyp" in e or "color" in e or "Segmente" in e for e in errs):
        raise SystemExit(f"Plan unbrauchbar: {errs}")
    plan["topic"] = topic
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    json.dump(plan, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
