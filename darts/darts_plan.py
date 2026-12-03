"""Daily Checkout 180: Thema für den nächsten Termin wählen und plan.json schreiben.

python darts/darts_plan.py out/plan.json [--mode preview|drama] [--topic "..."]

Termine (Berlin): 11:00 = WM-Drama vom Vortag (während der WM), sonst Spieler/Rekord-Folge,
                  15:00 = Darts-News des Tages (Google-News-RSS), nur wenn es etwas Neues gibt,
                  18:00 = Spieler/Rekord-Folge aus darts/topics.txt. (Keine Checkout-Rätsel.)
"""
import datetime as dt, itertools, json, os, random, re, sys, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
os.environ.setdefault("STATE_DIR", f"{HERE}/state")
os.environ.setdefault("SLOTS", "11,15,18")
sys.path.insert(0, f"{ROOT}/auto")
from plan import gemini, extract, wiki_get  # noqa: E402  (Gemini-Aufruf + Wikipedia wie bei Footyinfos)
from publish import next_slot, STATE  # noqa: E402

WM_START, WM_END = dt.date(2026, 12, 11), dt.date(2027, 1, 3)
WM_ARTICLES = [("en", "2027 PDC World Darts Championship"), ("de", "PDC World Darts Championship 2027")]
TAGS = "#darts #dartswm #checkout #allypally #pdc"

# ---------------- Zahlen als Wörter (für die Stimme) ----------------
_E = ["null", "eins", "zwei", "drei", "vier", "fünf", "sechs", "sieben", "acht", "neun", "zehn", "elf", "zwölf",
      "dreizehn", "vierzehn", "fünfzehn", "sechzehn", "siebzehn", "achtzehn", "neunzehn"]
_Z = ["", "", "zwanzig", "dreißig", "vierzig", "fünfzig", "sechzig", "siebzig", "achtzig", "neunzig"]


def de(n):
    n = int(n)
    if n < 20:
        return _E[n]
    if n < 100:
        e, z = n % 10, n // 10
        return _Z[z] if e == 0 else ("ein" if e == 1 else _E[e]) + "und" + _Z[z]
    h, r = divmod(n, 100)
    return ("ein" if h == 1 else _E[h]) + "hundert" + (de(r) if r else "")


# ---------------- Checkout-Rechner ----------------
DOUBLE_PREF = {20: 0, 16: 1, 18: 2, 12: 3, 10: 3, 8: 4, 14: 4, 6: 5, 4: 5, 2: 6, 50: 7}
SETUP_PREF = {"T20": 0, "T19": 1, "T18": 2, "T17": 2, "T16": 3, "T15": 3, "S25": 5, "BULL": 5}


def setup_cost(s):
    if s in SETUP_PREF:
        return SETUP_PREF[s]
    return {"T": 8, "S": 3, "D": 7}[s[0]]


def fields():
    f = [("S" + str(n), n) for n in range(1, 21)] + [("S25", 25), ("BULL", 50)]
    f += [("T" + str(n), 3 * n) for n in range(1, 21)] + [("D" + str(n), 2 * n) for n in range(1, 21)]
    return f


def checkout(score):
    """Einen gängigen Profi-Weg finden (wenigste Darts, beliebte Doppel, T20/T19 zum Stellen)."""
    fs = fields()
    finish = [(f, v) for f, v in fs if f.startswith("D") or f == "BULL"]
    best = None
    for n in (1, 2, 3):
        for setup in itertools.product(fs, repeat=n - 1):
            rest = score - sum(v for _, v in setup)
            for f, v in finish:
                if v != rest:
                    continue
                key = DOUBLE_PREF.get(v // 2 if f != "BULL" else 50, 8)
                cost = sum(setup_cost(s) for s, _ in setup) + key
                cand = (cost, sorted((s for s, _ in setup), key=setup_cost) + [f])
                if best is None or cand[0] < best[0]:
                    best = cand
        if best:
            return best[1]
    return None


BOGEY = {159, 162, 163, 165, 166, 168, 169}


def spoken_field(f):
    if f == "BULL":
        return "Bull", "Bull"
    if f == "S25":
        return "25", "fünfundzwanzig"
    k, n = f[0], int(f[1:])
    word = {"T": "Triple", "D": "Doppel", "S": ""}[k]
    return (f"{word} {n}".strip(), f"{word} {de(n)}".strip())


HOOKS = [
    ("{n} Rest. Wie checkst du das?", "Wie"),
    ("{n} Rest, drei Darts. Wie checkst du das?", "Wie"),
    ("Nur {n} Rest. Kriegst du den Checkout?", "Kriegst"),
    ("{n} Rest. Profis brauchen keine Sekunde. Du?", "Profis"),
]
SPECIAL = {170: ("170 Rest. Der Big Fish! Wie checkst du das?", "Big"),
           167: ("167 Rest. Fast der Big Fish. Wie geht das?", "Fast"),
           161: ("161 Rest. Wie checkst du das?", "Wie")}


def riddle_plan(score=None):
    done = read(f"{STATE}/done.txt")
    rng = random.Random(dt.date.today().toordinal())
    if score is None:
        pool = [n for n in range(61, 171) if n not in BOGEY and f"Rätsel {n}" not in done]
        favs = [n for n in (170, 121, 141, 167, 100, 164, 132, 116, 161, 99, 158, 107, 81, 136, 150, 110, 97, 124) if n in pool]
        score = favs[0] if favs and rng.random() < 0.6 else rng.choice(pool or list(range(61, 171)))
    route = checkout(score)
    if not route:
        raise SystemExit(f"Kein Checkout für {score}")
    hook, rw = SPECIAL.get(score) or HOOKS[rng.randrange(len(HOOKS))]
    hook_t = hook.format(n=score)
    hook_s = hook_t.replace(str(score), de(score), 1)
    parts = [spoken_field(f) for f in route]
    word = "Zwei Darts reichen" if len(route) == 2 else ("Ein Dart reicht" if len(route) == 1 else "Der Profi-Weg")
    sol_t = f"{word}: " + ", ".join(p[0] for p in parts) + ". Check!"
    sol_s = f"{word}: " + ", ".join(p[1] for p in parts) + ". Check!"
    cues = [p[0].split()[-1] for p in parts]
    segs = [
        dict(text=hook_t, spoken=hook_s, scene=dict(type="hook", top="Checkout-Rätsel", big=str(score), line="Wie checkst du das?", reveal_word=rw)),
        dict(text="Du hast drei Sekunden.", spoken=None, scene=dict(type="riddle", score=score, seconds=3, cue_word="Sekunden")),
        dict(text=sol_t, spoken=sol_s, scene=dict(type="board", darts=route, score_from=score, cues=cues)),
        dict(text="Hättest du's gewusst? Schreib deinen Weg in die Kommentare!", spoken=None,
             scene=dict(type="outro", question="Dein Weg?")),
    ]
    alt = "Es gibt mehrere Wege – welchen spielst du?"
    return dict(topic=f"Rätsel {score}", mode="riddle", title=f"{score} Rest – wie checkst du das? 🎯",
                caption=f"{score} Rest, 3 Darts – schaffst du's in 3 Sekunden? 🎯\n{alt}\nSchreib deinen Weg in die Kommentare 👇",
                hashtags=f"#dartsrätsel #checkout{score} {TAGS}", sources=[], segments=segs)


# ---------------- Gemini-Folgen (Vorschau / WM-Drama) ----------------
SCENE_DOC = """Szenentypen (je Segment genau eine):
 - hook: top (max 20 Zeichen, z. B. "DARTS-WM"), big (max 7 Zeichen: Zahl/Ergebnis, z. B. "4:3", "112,5", "16x"), line (max 24 Zeichen), reveal_word (Wort aus dem Segment, ab dem line erscheint)
 - duel: label (max 22, z. B. "WM · 2. Runde"), p1 {name, country (3 Buchstaben, z. B. ENG, NED, GER), avg (Average als "98,4" oder null)}, p2 {...},
         score ("Sätze p1:p2"), winner ("1"|"2"), decider (true wenn der letzte mögliche Satz entschieden hat), result_word (Wort, bei dem das Ergebnis fällt)
 - stat: top (max 20), big (max 7, z. B. "16", "112,5"), small (max 24)
 - board: darts (Liste aus "T20", "D16", "BULL", "S5" … max 3; NUR wenn die Würfe in den Quellen genau so stehen ODER bei 180 = ["T20","T20","T20"]),
          score_from (Restpunktzahl vor den Darts oder null), cues (je Dart ein Wort aus dem Segmenttext, bei dem er einschlägt), end_text ("180!", "CHECK!" oder null)
 - facts: title (max 18), items [{big (max 14), sub (max 32), cue (Wort aus dem Segment)}] (max 3)
 - outro: question (max 24 Zeichen, z. B. "Wer holt den Titel?")
Segment 1 ist IMMER hook, das letzte IMMER outro."""

JSON_DOC = """Antworte NUR mit einem JSON-Block:
```json
{"topic": "kurzer eindeutiger Schlüssel",
 "title": "TikTok-Titel mit 1 Emoji, max 80 Zeichen",
 "caption": "2–3 kurze Zeilen (max 200 Zeichen) mit \\n getrennt: neugierig machender Satz mit 1 Emoji; überraschender Fakt; Frage, die zu Kommentaren einlädt",
 "hashtags": "4–5 passende Hashtags (Spielernamen, Turnier), klein geschrieben",
 "segments": [{"text": "...", "spoken": null, "scene": {"type": "...", ...}}]}
```"""

STYLE = """Du schreibst Skripte für den TikTok-Kanal @dailycheckout180: SEHR KURZE animierte Darts-Videos (15–25 Sekunden).
Deutsch, Du-Ansprache, wie ein mitreißender Darts-Kommentator (Sport1-Stil), kurze Sätze, Spannung, kein Gelaber.
REGELN:
 - 45–70 Wörter gesprochen (WICHTIG: mindestens 45!), 4–6 Segmente (je 1–2 kurze Sätze).
 - In allen scene-Feldern (Namen auf Grafiken) IMMER die echte Schreibweise, z. B. "Luke Littler", "Michael van Gerwen" – die Lautschrift nur in "spoken".
 - Segment 1 = Hook, max 9 Wörter, muss SOFORT packen (Zahl, Schock, Rekord, offene Frage). Nicht mit „Heute“ oder „In diesem Video“ beginnen.
 - Kein langes Intro: die Pointe kommt spätestens bei Sekunde 15.
 - Letztes Segment: kurze Frage + „Schreib's in die Kommentare!“
 - Fakten NUR aus den Quellen unten. Jede Zahl muss genau so in den Quellen stehen. Unsicher -> weglassen. Keine erfundenen Zitate.
 - "text" mit Ziffern (z. B. „112,5 Average“, „4:3“); "spoken" alles ausgeschrieben, wie gesprochen („hundertzwölf Komma fünf“, „vier zu drei“),
   englische/niederländische Namen so geschrieben, dass eine deutsche Stimme sie richtig ausspricht (z. B. „Litler“ bleibt, „van Gerwen“ -> „fan Cherwen“); sonst "spoken": null.
"""


def read(path):
    try:
        return {x.strip() for x in open(path, encoding="utf-8") if x.strip()}
    except FileNotFoundError:
        return set()


def raw_wiki(lang, title):
    u = f"https://{lang}.wikipedia.org/w/index.php?action=raw&title=" + urllib.parse.quote(title.replace(" ", "_"))
    return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "dailycheckout180-bot/1.0"}), timeout=40).read().decode()


def numbers_ok(plan, src):
    """Jede Zahl (ab 2 Ziffern) im Skript muss in den Quellen vorkommen."""
    s = src.replace(",", ".")
    bad = []
    for sg in plan.get("segments", []):
        for n in re.findall(r"\d+(?:[.,]\d+)?", sg.get("text", "")):
            k = n.replace(",", ".")
            if len(k.replace(".", "")) >= 2 and k not in s and k not in {"180", "170", "501"}:
                bad.append(n)
    return bad


def check(plan, src):
    errs = []
    segs = plan.get("segments", [])
    if not 3 <= len(segs) <= 7:
        errs.append(f"{len(segs)} Segmente statt 4–6")
    words = sum(len((s.get("spoken") or s.get("text", "")).split()) for s in segs)
    if not 26 <= words <= 80:
        errs.append(f"{words} Wörter statt 45–70")
    types = {"hook", "duel", "stat", "board", "facts", "outro"}
    for i, s in enumerate(segs):
        if s.get("scene", {}).get("type") not in types:
            errs.append(f"Segment {i+1}: unbekannter Szenentyp")
    if segs and segs[0].get("scene", {}).get("type") != "hook":
        errs.append("Szene 1 muss hook sein")
    if segs and segs[-1].get("scene", {}).get("type") != "outro":
        errs.append("letzte Szene muss outro sein")
    for s in segs:
        sc = s.get("scene", {})
        if sc.get("type") == "duel":
            for pl in (sc.get("p1", {}), sc.get("p2", {})):
                toks = [x for x in (pl.get("name") or "?").split() if len(x) > 2] or ["?"]
                if not any(x.lower() in src.lower() for x in toks):
                    errs.append(f"Spieler {pl.get('name')} steht nicht in den Quellen")
        if sc.get("type") == "board":
            sc["darts"] = [d for d in sc.get("darts", []) if re.match(r"^(T|D|S)?([1-9]|1\d|20)$|^(BULL|S25|25)$", str(d).upper())][:3]
            if not sc["darts"]:
                errs.append("board ohne gültige Darts")
    words_n = set(_E[13:]) | set(_Z[2:]) | {"hundert", "tausend"}   # kleine Zahlwörter (z. B. „Neun-Darter“) sind ok
    for sg in segs:
        hit = [w for w in re.findall(r"[a-zäöüß]+", sg.get("text", "").lower()) if w in words_n or re.fullmatch(r"(ein|zwei|drei|vier|fünf|sechs|sieben|acht|neun)und(zwanzig|dreißig|vierzig|fünfzig|sechzig|siebzig|achtzig|neunzig)", w)]
        if hit:
            errs.append(f"Zahlen im Feld text als Ziffern schreiben: {hit}")
    bad = numbers_ok(plan, src)
    if bad:
        errs.append(f"Zahlen nicht in den Quellen: {bad}")
    return errs, words


def ask(prompt, src):
    key = os.environ["GEMINI_API_KEY"]
    plan, errs = None, ["noch nicht erzeugt"]
    import time
    for attempt in range(4):
        try:
            txt = gemini(prompt if attempt == 0 else prompt + "\n\nKORRIGIERE diese Fehler der letzten Antwort: " + "; ".join(errs), key)
            plan = extract(txt)
        except Exception as e:
            errs = [f"kein gültiges JSON: {str(e)[:200]}"]
            print(errs)
            if "503" in str(e) or "429" in str(e):
                time.sleep(90)   # Gemini überlastet – kurz warten
            continue
        if plan.get("none"):
            return plan
        errs, words = check(plan, src)
        print(f"Versuch {attempt+1}: {words} Wörter, Fehler: {errs}")
        if not errs:
            return plan
    raise SystemExit(f"Plan unbrauchbar: {errs}")


def preview_plan(topic=None):
    lines = [x.strip() for x in open(f"{HERE}/topics.txt", encoding="utf-8") if x.strip() and not x.startswith("#")]
    done = read(f"{STATE}/done.txt")
    if topic is None:
        topic = next((l for l in lines if l.split("|")[0].strip() not in done), None)
        if topic is None:
            return None
    parts = [x.strip() for x in topic.split("|")]
    name, refs = parts[0], parts[1:]
    texts, urls = [], []
    for r in refs:
        lang, title = r.split(":", 1) if ":" in r else ("en", r)
        try:
            real, ext = wiki_get(lang, title)
            if ext:
                texts.append(f"### {real} ({lang})\n{ext[:6000]}")
                urls.append(f"https://{lang}.wikipedia.org/wiki/" + urllib.parse.quote(real.replace(" ", "_")))
        except Exception as e:
            print("Wikipedia-Fehler:", r, e)
    src = "\n\n".join(texts)[:15000]
    if not src:
        raise SystemExit("Keine Quellen gefunden")
    prompt = (STYLE + f"\nTHEMA: {name}\n\nQUELLEN:\n<<<\n{src}\n>>>\n\n" + SCENE_DOC + "\nNutze möglichst hook, stat/facts, duel nur bei echten Duellen.\n\n" + JSON_DOC)
    plan = ask(prompt, src)
    plan["topic"], plan["mode"], plan["sources"] = name, "preview", urls
    return plan


def drama_plan():
    texts, urls = [], []
    for lang, title in WM_ARTICLES:
        try:
            raw = raw_wiki(lang, title)
            i = max(raw.find("Draw"), raw.find("Results"), raw.find("Turnierverlauf"), 0)
            texts.append(f"### {title} ({lang}, Wikitext)\n{raw[i:i+60000]}")
            urls.append(f"https://{lang}.wikipedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_")))
        except Exception as e:
            print("Wikipedia-Fehler:", title, e)
    src = "\n\n".join(texts)[:90000]
    if not src:
        return None
    done = sorted(x for x in read(f"{STATE}/done.txt") if x.startswith("Match"))
    prompt = (STYLE + "\nAUFGABE: Wähle aus den Ergebnissen der laufenden Darts-WM 2026/27 (Wikitext unten) das SPANNENDSTE bereits gespielte Match, "
              "das noch nicht behandelt wurde – bevorzugt aus der neuesten gespielten Runde: Sensation (Außenseiter schlägt Favorit), "
              "Entscheidungssatz, Rekord-Average, Neun-Darter, Comeback. Erzähle es als Drama-Kurzvideo (hook -> duel -> stat/board -> outro).\n"
              f"Schon behandelt (NICHT nochmal): {done or 'nichts'}\n"
              "Wenn noch KEIN Match mit Ergebnis im Text steht, antworte nur mit {\"none\": true}.\n"
              "topic = \"Match: Spieler1 – Spieler2 (Runde)\".\n\n"
              f"QUELLEN:\n<<<\n{src}\n>>>\n\n" + SCENE_DOC + "\n\n" + JSON_DOC)
    plan = ask(prompt, src)
    if plan.get("none"):
        print("Noch keine WM-Ergebnisse.")
        return None
    if not str(plan.get("topic", "")).startswith("Match"):
        plan["topic"] = "Match: " + str(plan.get("topic", ""))
    plan["mode"], plan["sources"] = "drama", urls
    return plan


NEWS_FEEDS = [
    "https://news.google.com/rss/search?q=Darts+PDC+when:1d&hl=de&gl=DE&ceid=DE:de",
    "https://news.google.com/rss/search?q=Darts-WM+when:1d&hl=de&gl=DE&ceid=DE:de",
    "https://news.google.com/rss/search?q=PDC+darts+when:1d&hl=en-GB&gl=GB&ceid=GB:en",
]


def news_items(hours=26):
    import html, email.utils, xml.etree.ElementTree as ET
    now = dt.datetime.now(dt.timezone.utc)
    items, seen = [], set()
    for url in NEWS_FEEDS:
        try:
            raw = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read()
            root = ET.fromstring(raw)
        except Exception as e:
            print("Feed-Fehler:", url, e); continue
        for it in root.iter("item"):
            title = (it.findtext("title") or "").strip()
            try:
                when = email.utils.parsedate_to_datetime(it.findtext("pubDate"))
            except Exception:
                continue
            if (now - when).total_seconds() > hours * 3600 or title.lower() in seen:
                continue
            seen.add(title.lower())
            desc = re.sub(r"<[^>]+>", " ", html.unescape(it.findtext("description") or ""))
            items.append(dict(title=title, when=when.strftime("%d.%m. %H:%M"), source=it.findtext("source") or "",
                              desc=re.sub(r"\s+", " ", desc).strip()[:300], link=it.findtext("link") or ""))
    print(f"{len(items)} News gefunden")
    return items[:40]


def news_plan():
    items = news_items()
    if not items:
        return None
    src = "\n".join(f"- [{i}] {x['when']} | {x['source']} | {x['title']} | {x['desc']}" for i, x in enumerate(items))
    done = sorted(x for x in read(f"{STATE}/done.txt") if x.startswith("News"))[-30:]
    prompt = (STYLE + "\nAUFGABE: Darts-News des Tages. Unten stehen Schlagzeilen der letzten 24 Stunden. Wähle die EINE spannendste, "
              "wirklich neue Nachricht aus dem Profi-Darts (PDC, WM, bekannte Spieler) – z. B. Ergebnis, Sensation, Verletzung, Rekord, "
              "Aufreger, Aussage eines Stars. Keine Wettquoten, keine Werbung, keine Ticket-Infos.\n"
              f"Schon behandelt (NICHT nochmal, auch nicht dieselbe Geschichte): {done or 'nichts'}\n"
              "Wenn nichts davon wirklich neu und interessant ist, antworte nur mit {\"none\": true}.\n"
              "Erzähle NUR, was in Schlagzeile/Text steht – nichts dazudichten. Lieber kürzer (35–55 Wörter).\n"
              "topic = \"News: <kurze Beschreibung>\". Füge \"pick\": <Nummer der gewählten Meldung> hinzu.\n\n"
              f"SCHLAGZEILEN:\n<<<\n{src}\n>>>\n\n" + SCENE_DOC + "\n\n" + JSON_DOC)
    plan = ask(prompt, src)
    if plan.get("none"):
        print("Heute keine relevanten News.")
        return None
    if not str(plan.get("topic", "")).startswith("News"):
        plan["topic"] = "News: " + str(plan.get("topic", ""))
    pk = plan.get("pick")
    plan["mode"] = "news"
    plan["sources"] = [items[pk]["link"]] if isinstance(pk, int) and 0 <= pk < len(items) else []
    return plan


def choose_mode(slot):
    d = slot.date()
    if slot.hour == 15:
        return "news"
    if slot.hour >= 16:
        return "preview"
    if WM_START < d <= WM_END + dt.timedelta(days=1) and d not in (dt.date(2026, 12, 25), dt.date(2026, 12, 26)):
        return "drama"
    return "preview"


def main():
    out = sys.argv[1]
    arg = lambda k: sys.argv[sys.argv.index(k) + 1] if k in sys.argv and sys.argv[sys.argv.index(k) + 1] else None
    slot = next_slot()
    if os.environ.get("DRY_RUN") != "1" and os.environ.get("POST_NOW") != "1" and slot.strftime("%Y-%m-%d_%H%M") in json.load(open(f"{STATE}/posted.json")):
        print("Termin schon belegt – nichts zu tun.")
        open(os.environ.get("GITHUB_OUTPUT", "/dev/null"), "a").write("skip=1\n")
        return
    mode = arg("--mode") or choose_mode(slot)
    print("Termin:", slot, "Modus:", mode)
    plan = None
    if mode == "news":
        plan = news_plan()
        if plan is None:
            print("Keine News – Termin wird ausgelassen.")
            open(os.environ.get("GITHUB_OUTPUT", "/dev/null"), "a").write("skip=1\n")
            return
    if mode == "drama":
        plan = drama_plan()
        mode = "preview" if plan is None else mode
    if mode == "preview" and plan is None:
        try:
            plan = preview_plan(arg("--topic"))
        except SystemExit as e:
            print("Vorschau fehlgeschlagen:", e)
            plan = None
    if plan is None and mode == "riddle":
        sc = arg("--score")
        plan = riddle_plan(int(sc) if sc else None)
    if plan is None:
        # als Fehler melden, damit die geplante Aufgabe den Lauf einmal neu startet
        raise SystemExit("Kein brauchbares Skript (Gemini überlastet oder Faktencheck nicht bestanden) – Lauf fehlgeschlagen.")
    for sg in plan["segments"]:
        sg.setdefault("spoken", None)
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    json.dump(plan, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(plan, ensure_ascii=False, indent=1)[:3000])


if __name__ == "__main__":
    main()
