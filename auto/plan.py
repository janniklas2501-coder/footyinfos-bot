"""Nächstes Thema wählen, mit Gemini (inkl. Google-Suche) recherchieren und Skript + Szenenplan als JSON schreiben.

python auto/plan.py out/plan.json [--topic "..."]
"""
import json, os, re, sys, time, urllib.request, urllib.error

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Die Google-Suche ist im Gratis-Kontingent gesperrt (429) – Fakten kommen aus Wikipedia.
CONFIGS = [("gemini-3.8-flash", False), ("gemini-3-flash-preview", False), ("gemini-3.5-flash-lite", False)]
TYPES = {"hook", "matchup", "goals_list", "fans", "goal_replay", "big_stat", "facts", "shootout", "trophy", "outro"}
PATTERNS = {"rebound", "header_cross", "tap_in", "free_kick", "solo_run", "counter", "chip", "penalty", "penalty_rebound", "long_shot", "save"}

PROMPT = """Du schreibst Skripte für den TikTok-Kanal @footyinfos: animierte Kurzvideos über legendäre Fußballspiele
mit spannendem Spielverlauf. Sprache Deutsch, Du-Ansprache, packend, leicht humorvoll, wie ein guter Doku-Erzähler.

THEMA: {topic}

1. QUELLEN (Wikipedia-Auszüge zu diesem Spiel):
<<<
{sources}
>>>
   Nutze für Fakten NUR, was in diesen Quellen steht. Jede Zahl, jeder
   Torschütze, jede Minute, jede Rückennummer, jede Torentstehung muss stimmen. Bei Unsicherheit: weglassen. Keine erfundenen Zitate,
   keine ausgeschmückten Anekdoten, die nicht in den Quellen stehen.
2. Schreibe das Skript: 145–175 Wörter gesprochener Text, 10–13 Segmente (je 1–3 kurze Sätze).
   - Segment 1 = Hook, max. 12 Wörter, muss in 2 Sekunden packen.
   - In der Mitte ein Spannungsmoment („Doch dann…“).
   - Letztes Segment: Frage an die Zuschauer + „Schreib's in die Kommentare!“
   - Zahlen im Feld "text" als Ziffern (z. B. „54. Minute“, „3:2“); im Feld "spoken" alles so ausgeschrieben, wie es
     gesprochen wird („vierundfünfzigste Minute“, „drei zu zwei“). Fremde Namen in "spoken" so schreiben, dass eine
     deutsche Stimme sie richtig ausspricht (z. B. „Schmitzer“ für Šmicer). Wenn nichts anders ist: "spoken": null.
3. Wähle zu jedem Segment eine Szene. Szenentypen und Parameter:
   WICHTIG: Jedes Ergebnis (big, score_before, score_after, score_from) IMMER in der Reihenfolge Team A : Team B.
   - hook: label (z. B. "WM-HALBFINALE"), big (Ergebnis A : B, z. B. "1 : 7", max 6 Zeichen), line (max 26 Zeichen), reveal_word (Wort aus dem Segment, ab dem line erscheint), icon ("trophy" oder null)
   - matchup: competition, headline (max 15 Zeichen, z. B. Stadt + Jahr), place (Stadion)
   - goals_list: score_from ("0:0"), goals: [{{minute:"23'", scorer:"Voller Name", team:"A"|"B"}}] (max 4; Nachname muss im Segmenttext vorkommen)
   - fans: team, mood ("sing"|"sad"|"cheer"), banner (max 16 Zeichen), cue_word
   - goal_replay: pattern ({patterns}), team (Team des Schützen), side ("left"|"right"), scorer {{name, num}}, assist {{name, num}} oder null,
     keeper (Name des gegnerischen Torwarts), target (wohin der Ball ins Tor ging, aus Sicht des Schützen: "top_left"|"bottom_left"|"top_right"|"bottom_right"|"center"; nur wenn aus den Quellen bekannt, sonst null), minute ("54'"), score_before ("0 : 3", Reihenfolge A : B), score_after, goal_word (Wort im Segment, bei dem der Ball reingeht), goal_text ("TOR!")
     -> Für jedes wichtige Tor eine eigene goal_replay-Szene, Muster passend zum echten Tor wählen:
        rebound = Schuss pariert, Nachschuss drin; penalty / penalty_rebound NUR bei echtem Elfmeter;
        header_cross = Kopfball nach Flanke; tap_in = Abstauber/Querpass am Fünfer (auch Volley nach Ecke);
        long_shot = Distanzschuss; solo_run = Dribbling; counter = Konter mit Pass; chip = Lupfer; free_kick = direkter Freistoß;
        save = große Parade ohne Tor.
        side = Seite, von der der Angriff/die Flanke kommt (aus Sicht des Angreifers). Möglichst detailgetreu zur echten Szene.
     -> ZUSÄTZLICH "play": der echte Spielzug als Skizze in METERN, so originalgetreu wie die Quellen es hergeben
        (Positionen dürfen geschätzt sein, müssen aber zum beschriebenen Tor passen: wer flankt/passt von wo, wo steht der Schütze,
        Schussart, Ecke). Koordinaten aus Sicht des angreifenden Teams: x = -34 (linke Seitenlinie) .. 0 (Mitte) .. +34 (rechts),
        y = Abstand zur Torlinie (Elfmeterpunkt = 11, Strafraumgrenze = 16.5, Fünfer = 5.5).
        "play": {{"actors": [{{"id": "kurz", "team": "att"|"def", "name": "Voller Name" oder null, "num": Rückennummer in diesem Spiel,
                              "role": "scorer"|"assist"|"keeper"|null, "start": [x, y], "moves": [[x, y, sekunde], ...] (optional),
                              "foot": "right"|"left" (Fuß, mit dem er hier schießt/passt), "skin": "light"|"medium"|"tan"|"dark",
                              "hair": "black"|"brown"|"blond"|"red"|"grey"|"bald" (Aussehen damals, für eine Comicfigur)}}],
                 "touches": [{{"by": "id", "at": [x, y], "kind": "pass"|"cross"|"long_ball"|"dribble"|"shot"|"volley"|"header"|"chip"|"free_kick"|"penalty"|"save"|"rebound", "height": "low"|"high"}}],
                 "goal": {{"x": -3.66..3.66 (Einschlag quer, aus Schützensicht), "h": 0..2.44 (Höhe)}},
                 "result": "goal"|"saved"|"post"|"miss", "banner": "ELFMETER!"|"FREISTOSS!"|null}}
        Für große Chancen ohne Tor (Pfosten, vergeben, gehalten) ebenfalls goal_replay mit passendem result und score_after = score_before.
        "key": true NUR für die wirklich entscheidenden Momente (Siegtor, später Ausgleich, entscheidende Parade/Elfmeter) – max. 2–3
        pro Video. Diese bekommen eine animierte Nahaufnahme mit Spielerfiguren; alle anderen Tore/Chancen bleiben auf der Taktiktafel.
        "team" der Szene = das Team, das in dieser Szene angreift (auch bei vergebenen Chancen); actors mit team "att" gehören zu diesem
        Team, "def" zum verteidigenden Team (dessen Torwart hat role "keeper").
        Regeln: 3–7 Spieler (Torwart mit role "keeper" immer dabei, Schütze, Vorlagengeber, 1–3 Verteidiger nah am Geschehen).
        touches in zeitlicher Reihenfolge, die letzte ist der Torschuss des Schützen. Beispiel Kopfball nach Flanke von links:
        "touches": [{{"by":"riise","at":[-26,28],"kind":"cross","height":"high"}},{{"by":"gerrard","at":[1.5,11],"kind":"header"}}], "goal": {{"x":2.8,"h":1.9}}
   - big_stat: team, big (max 10 Zeichen, z. B. "3 TORE"), small (max 22 Zeichen)
   - facts: title (max 16 Zeichen), items: [{{big (max 16), sub (max 32), cue (Wort aus dem Segment)}}] (max 3)
   - shootout: kicks: [{{name, num, team:"A"|"B", result:"goal"|"saved"|"over"|"post"}}] = ALLE Schüsse in echter Reihenfolge (in jeder shootout-Szene dieselbe Liste),
     from / to = welche Schüsse (Index ab 0, to exklusiv) diese Szene zeigt; jeder Nachname dieser Schüsse muss im Segmenttext vorkommen.
     ELFMETERSCHIESSEN SPANNEND ERZÄHLEN, NICHT HETZEN: auf 2–3 Segmente verteilen, max. 3 Schüsse pro Segment, unwichtige
     Schüsse knapp zusammenfassen und dafür nicht animieren (nicht in from/to). Den entscheidenden Schuss in ein EIGENES Segment
     mit Spannungsaufbau („Er legt sich den Ball zurecht … läuft an …“), das Ergebnis erst im nächsten Segment auflösen.
   - trophy: team, title (max 12 Zeichen), sub (max 24 Zeichen)
   - outro: line1 (max 14), line2 (max 14), question (max 24)
   Szene 1 ist immer hook, die letzte immer outro. Nutze möglichst viele goal_replay-Szenen für die entscheidenden Tore.
4. Teams: A = erstes Team im Thema. short = 3 Buchstaben, color = Haupt-Trikotfarbe IN DIESEM SPIEL als Hex, color2 = Streifenfarbe oder null,
   shorts / socks = Hosen- und Stutzenfarbe in diesem Spiel (Hex), keeper = Trikotfarbe des Torwarts (Hex).

Antworte NUR mit einem JSON-Block:
```json
{{"title": "TikTok-Titel mit Emoji, max 90 Zeichen",
 "caption": "TikTok-Caption, 2–3 kurze Zeilen (zusammen max. 220 Zeichen), getrennt mit \\n: Zeile 1 = neugierig machender Satz mit 1 Emoji, der nicht das Ende verrät; Zeile 2 = ein überraschender Fakt aus dem Spiel; Zeile 3 = Frage an die Zuschauer, die zu Kommentaren einlädt",
 "hashtags": "5–6 passende Hashtags: Teams, Wettbewerb+Jahr (z. B. #wm2014), wichtigste Spieler; klein geschrieben",
 "sources": ["URL", "URL"],
 "teams": {{"A": {{"short": "...", "name": "...", "color": "#......", "color2": null, "shorts": "#......", "socks": "#......", "keeper": "#......"}}, "B": {{...}}}},
 "segments": [{{"text": "...", "spoken": null, "scene": {{"type": "...", ...}}}}]}}
```"""


def gemini(prompt, key, search=None, temperature=0.6):
    last = None
    for model, srch in CONFIGS:
        if search is not None and srch != search:
            continue
        search_ = srch
        body = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": temperature}}
        if search_:
            body["tools"] = [{"google_search": {}}]
        for attempt in range(2):
            try:
                req = urllib.request.Request(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                    data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": key})
                data = json.load(urllib.request.urlopen(req, timeout=150))
                parts = data["candidates"][0]["content"]["parts"]
                print("Modell:", model, "mit Google-Suche" if search_ else "ohne Google-Suche")
                return "".join(p.get("text", "") for p in parts)
            except urllib.error.HTTPError as e:
                last = f"{model}/{search}: {e.code} {e.read()[:600]}"
                print("Gemini-Fehler", last)
                if e.code in (400, 403, 404):
                    break
                time.sleep(25)
            except (TimeoutError, OSError) as e:
                last = f"{model}: Zeitüberschreitung/Netz {e}"
                print("Gemini-Fehler", last, flush=True)
    raise RuntimeError(last)


def extract(txt):
    m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", txt, re.S)
    raw = m.group(1) if m else txt[txt.find("{"): txt.rfind("}") + 1]
    return json.loads(raw)


def check(plan, topic=""):
    errs = []
    segs = plan.get("segments", [])
    if not 9 <= len(segs) <= 14:
        errs.append(f"{len(segs)} Segmente statt 10–13")
    words = sum(len((s.get("spoken") or s.get("text", "")).split()) for s in segs)
    if not 135 <= words <= 185:
        errs.append(f"{words} Wörter statt 145–175")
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
    keys = [x for x in segs if x.get("scene", {}).get("key")]
    if not keys and any(x.get("scene", {}).get("type") == "goal_replay" for x in segs):
        errs.append("kein Moment mit key: true markiert (entscheidendes Tor/Parade bekommt Nahaufnahme)")
    if len(keys) > 3:
        errs.append(f"{len(keys)} key-Momente – höchstens 3")
    if "elfmeterschießen" in topic.lower():
        so = [s for s in segs if s.get("scene", {}).get("type") == "shootout"]
        if len(so) < 2:
            errs.append("Elfmeterschießen muss auf mind. 2 shootout-Segmente verteilt sein (Spannung, entscheidender Schuss eigenes Segment)")
    from strict import shootout_errors
    errs.extend('Logik: ' + e for e in shootout_errors(plan))
    from validate_scores import validate_scores
    errs.extend('Logik: ' + e for e in validate_scores(plan, trusted_topic=topic or None))
    return errs, words


FATAL = ("Logik:", "Szenentyp", "color", "Segmente", "Wörter", "Elfmeterschießen", "JSON")


def wiki_get(lang, title):
    import urllib.parse
    u = (f"https://{lang}.wikipedia.org/w/api.php?action=query&prop=extracts&explaintext=1&redirects=1&format=json&titles="
         + urllib.parse.quote(title.split("#")[0]))
    pages = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "footyinfos-bot/1.0"}), timeout=30))
    pg = next(iter(pages["query"]["pages"].values()))
    ext = pg.get("extract", "")
    sec = title.split("#")[1] if "#" in title else None
    if sec and sec in ext:          # bei Abschnitt nur diesen Teil (mit etwas Kontext)
        heads = [m.start() for m in re.finditer(r"^=*\s*" + re.escape(sec) + r"\s*=*\s*$", ext, re.M)]
        i = heads[0] if heads else ext.index(sec)     # echte Überschrift vor bloßer Erwähnung
        ext = ext[max(0, i - 200): i + 9000]
    return pg.get("title", title), ext


def wiki_search(lang, query, n=2):
    import urllib.parse
    u = (f"https://{lang}.wikipedia.org/w/api.php?action=query&list=search&format=json&srlimit={n}&srsearch="
         + urllib.parse.quote(query))
    hits = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "footyinfos-bot/1.0"}), timeout=30))
    return [h["title"] for h in hits["query"]["search"]]


def wiki_sources(topic, limit=16000):
    """Passende Wikipedia-Artikel zum Spiel holen (Titel von Gemini vorgeschlagen, per Suche abgesichert)."""
    import urllib.parse
    titles = []
    try:
        txt = gemini("Nenne die exakten Titel der Wikipedia-Artikel, die genau dieses Fußballspiel am ausführlichsten beschreiben "
                     "(eigener Spielartikel, sonst das Turnier-/Saisonartikel mit Abschnitt zum Spiel). Antworte nur mit JSON: "
                     '{"de": ["Titel", ...], "en": ["Title", ...]} (je max. 2).\nSpiel: ' + topic, os.environ["GEMINI_API_KEY"], search=False)
        js = json.loads(re.search(r"\{.*\}", txt, re.S).group(0))
        titles = [("de", x) for x in js.get("de", [])[:2]] + [("en", x) for x in js.get("en", [])[:2]]
    except Exception as e:
        print("Titelvorschlag fehlgeschlagen:", e)
    q = topic
    for a_, b_ in (("CL-", "UEFA Champions League "), ("WM-", "Fußball-Weltmeisterschaft "), ("WM ", "Fußball-Weltmeisterschaft "),
                   ("EM-", "Fußball-Europameisterschaft "), ("EM ", "Fußball-Europameisterschaft ")):
        q = q.replace(a_, b_)
    q = re.sub(r"[()]", " ", q)
    try:
        titles += [("de", x) for x in wiki_search("de", q, 1)]
    except Exception as e:
        print("Wikipedia-Suche:", e)
    texts, urls, seen = [], [], set()
    for lang, title in titles:
        try:
            real, ext = wiki_get(lang, title)
        except Exception as e:
            print("Wikipedia-Fehler:", title, e); continue
        if not ext or (lang, real) in seen:
            continue
        years = re.findall(r"(?:19|20)\d\d", topic)
        if years and not any(y in real or "/" + y[2:] in real for y in years):   # z. B. kein WM-2026-Artikel für ein Spiel von 2022
            print("Quelle verworfen (falsches Jahr):", real)
            continue
        seen.add((lang, real))
        texts.append(f"### {real} ({lang})\n{ext[:7000]}")
        urls.append(f"https://{lang}.wikipedia.org/wiki/" + urllib.parse.quote(real.replace(" ", "_")))
    print("Quellen:", urls)
    return "\n\n".join(texts)[:limit], urls


def next_topic():
    topics = [x.strip() for x in open(f"{ROOT}/state/topics.txt", encoding="utf-8") if x.strip()]
    done = {x.strip() for x in open(f"{ROOT}/state/done.txt", encoding="utf-8") if x.strip()}
    for t in topics:
        if t not in done:
            return t
    raise SystemExit("Keine offenen Themen mehr!")


def slot_taken():
    sys.path.insert(0, os.path.dirname(__file__))
    from publish import next_slot
    from publish import STATE
    posted = json.load(open(f"{STATE}/posted.json"))
    return next_slot().strftime("%Y-%m-%d_%H%M") in posted


def replace_slot():
    """Schon geplantes Video für den nächsten Termin in Buffer löschen und Thema neu bauen."""
    sys.path.insert(0, os.path.dirname(__file__))
    from publish import next_slot, gql
    key = next_slot().strftime("%Y-%m-%d_%H%M")
    posted = json.load(open(f"{ROOT}/state/posted.json"))
    rec = posted.get(key)
    if not rec:
        return None
    r = gql('mutation { deletePost(input: { id: %s }) { __typename ... on MutationError { message } } }' % json.dumps(rec["buffer_id"]))
    print("Alter Post gelöscht:", r)
    del posted[key]
    json.dump(posted, open(f"{ROOT}/state/posted.json", "w"), ensure_ascii=False, indent=1)
    done = [x for x in open(f"{ROOT}/state/done.txt", encoding="utf-8") if x.strip() != rec["topic"]]
    open(f"{ROOT}/state/done.txt", "w", encoding="utf-8").writelines(done)
    return rec["topic"]


def main():
    out = sys.argv[1]
    if os.environ.get("REPLACE") == "1":
        print("Ersetze:", replace_slot())
    if os.environ.get("DRY_RUN") != "1" and slot_taken():
        print("Termin schon belegt – nichts zu tun.")
        open(os.environ.get("GITHUB_OUTPUT", "/dev/null"), "a").write("skip=1\n")
        return
    topic = sys.argv[sys.argv.index("--topic") + 1] if "--topic" in sys.argv else next_topic()
    print("Thema:", topic)
    key = os.environ["GEMINI_API_KEY"]
    src_txt, src_urls = wiki_sources(topic)
    if len(src_txt) < 1500:
        raise SystemExit("Keine brauchbaren Quellen gefunden – ohne Belege wird kein Video gebaut.")
    prompt = PROMPT.format(topic=topic, patterns=", ".join(sorted(PATTERNS)), sources=src_txt or "(keine gefunden)")
    plan, errs, last = None, ["noch nicht erzeugt"], None
    for attempt in range(5):
        if last is None:
            ask = prompt
        else:
            ask = (prompt + "\n\nDeine letzte Antwort war:\n```json\n" + json.dumps(last, ensure_ascii=False)[:12000] + "\n```\n"
                   "Sie hat diese Fehler: " + "; ".join(errs) + ".\nKorrigiere sie. Wenn zu wenige Wörter: erzähle jedes Segment "
                   "lebendiger und ausführlicher (mehr Atmosphäre, Spannung, Details aus den Quellen), bis der gesprochene Text "
                   "150–170 Wörter hat. Gib wieder das komplette JSON aus.")
        try:
            cand = extract(gemini(ask, key))
        except Exception as e:
            errs = [f"kein gültiges JSON: {e}"]
            print(errs)
            continue
        errs, words = check(cand, topic)
        print(f"Versuch {attempt+1}: {words} Wörter, Fehler: {errs}")
        last = cand
        if not any(e.startswith(f) or f in e for e in errs for f in FATAL):
            plan = cand
            break
    if plan is None:
        raise SystemExit(f"Plan unbrauchbar: {errs}")
    plan["topic"] = topic
    plan["sources"] = list(dict.fromkeys(src_urls + [u for u in plan.get("sources", []) if isinstance(u, str) and u.startswith("http")]))[:6]
    for sg in plan["segments"]:
        if sg["scene"].get("type") == "goal_replay":
            sg["scene"]["goal_text"] = "TOR!"
    goals = [sg["scene"] for sg in plan["segments"] if sg["scene"].get("type") == "goal_replay"
             and (sg["scene"].get("play") or {}).get("result", "goal") == "goal"]
    if goals and not any(sg["scene"].get("key") for sg in plan["segments"]):
        goals[-1]["key"] = True          # mindestens das letzte Tor als Nahaufnahme
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    json.dump(plan, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
