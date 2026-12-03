"""Daily Checkout 180: Thema für den nächsten Termin wählen und plan.json schreiben.

python darts/darts_plan.py out/plan.json [--mode preview|drama] [--topic "..."]

Sprache: Englisch (internationales Publikum). Termine (Berlin): 11:00 = WM-Drama vom Vortag (während der WM), sonst Spieler/Rekord-Folge,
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
TAGS = "#darts #pdc #worlddarts #checkout #allypally"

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
SCENE_DOC = """Scene types (exactly one per segment):
 - hook: top (max 20 chars, e.g. "WORLD CHAMPIONSHIP"), big (max 7 chars: number/result, e.g. "4-3", "112.5", "16x"), line (max 24 chars), reveal_word (word from the segment at which line appears)
 - duel: label (max 22, e.g. "Worlds · Round 2"), p1 {name, country (3 letters, e.g. ENG, NED, GER), avg (average as "98.4" or null)}, p2 {...},
         score ("sets p1:p2"), winner ("1"|"2"), decider (true if the last possible set decided it), result_word (word at which the result lands)
 - stat: top (max 20), big (max 7, e.g. "16", "112.5"), small (max 24)
 - board: darts (list of "T20", "D16", "BULL", "S5" … max 3; ONLY if the throws appear exactly like that in the sources OR for a 180 = ["T20","T20","T20"]),
          score_from (score left before the darts, or null), cues (one word per dart from the segment text, at which it lands), end_text ("180!", "CHECK!" or null)
 - facts: title (max 18), items [{big (max 14), sub (max 32), cue (word from the segment)}] (max 3)
 - outro: question (max 24 chars, e.g. "Who wins it all?")
Segment 1 is ALWAYS hook, the last one ALWAYS outro.
All on-screen text in ENGLISH, decimals with a dot (112.5)."""

JSON_DOC = """Reply ONLY with one JSON block:
```json
{"topic": "short unique key",
 "title": "TikTok title in English with 1 emoji, max 80 chars",
 "caption": "2–3 short English lines (max 200 chars) separated by \\n: curiosity hook with 1 emoji; surprising fact; question that invites comments",
 "hashtags": "4–5 fitting English hashtags (player names, tournament), lowercase",
 "segments": [{"text": "...", "spoken": null, "scene": {"type": "...", ...}}]}
```"""

STYLE = """You write scripts for the TikTok channel @dailycheckout180: VERY SHORT animated darts videos (15–25 seconds) for an international, English-speaking audience.
Write in ENGLISH (British/international darts English), talk to the viewer directly ("you"), like an electric Sky Sports darts commentator: short sentences, tension, no waffle.
Even if the topic or sources are in German, the whole script, title, caption and hashtags must be in English.
RULES:
 - 45–70 spoken words (IMPORTANT: at least 45!), 4–6 segments (1–2 short sentences each).
 - In all scene fields (names on graphics) ALWAYS the real spelling, e.g. "Luke Littler", "Michael van Gerwen".
 - Segment 1 = hook, max 9 words, must grab INSTANTLY (number, shock, record, open question). Do not start with "Today" or "In this video".
 - No long intro: the payoff lands by second 15 at the latest.
 - Last segment: short question + "Drop it in the comments!"
 - Facts ONLY from the sources below. Every number must appear exactly like that in the sources. Unsure -> leave it out. No invented quotes.
 - "text" uses digits (e.g. "112.5 average", "7-4"); "spoken" writes everything out as it is said ("one hundred and twelve point five", "seven sets to four"),
   otherwise "spoken": null.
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
        errs.append(f"{len(segs)} segments instead of 4–6")
    words = sum(len((s.get("spoken") or s.get("text", "")).split()) for s in segs)
    if not 26 <= words <= 80:
        errs.append(f"{words} words instead of 45–70")
    types = {"hook", "duel", "stat", "board", "facts", "outro"}
    for i, s in enumerate(segs):
        if s.get("scene", {}).get("type") not in types:
            errs.append(f"segment {i+1}: unknown scene type")
    if segs and segs[0].get("scene", {}).get("type") != "hook":
        errs.append("scene 1 must be hook")
    if segs and segs[-1].get("scene", {}).get("type") != "outro":
        errs.append("last scene must be outro")
    for s in segs:
        sc = s.get("scene", {})
        if sc.get("type") == "duel":
            for pl in (sc.get("p1", {}), sc.get("p2", {})):
                toks = [x for x in (pl.get("name") or "?").split() if len(x) > 2] or ["?"]
                if not any(x.lower() in src.lower() for x in toks):
                    errs.append(f"player {pl.get('name')} is not in the sources")
        if sc.get("type") == "board":
            sc["darts"] = [d for d in sc.get("darts", []) if re.match(r"^(T|D|S)?([1-9]|1\d|20)$|^(BULL|S25|25)$", str(d).upper())][:3]
            if not sc["darts"]:
                errs.append("board without valid darts")
    # große Zahlwörter gehören als Ziffern in "text" (kleine wie „nine-darter“ sind ok)
    words_n = {"thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty", "thirty", "forty",
               "fifty", "sixty", "seventy", "eighty", "ninety", "hundred", "thousand"}
    for sg in segs:
        hit = [w for w in re.findall(r"[a-z]+", sg.get("text", "").lower()) if w in words_n]
        if hit:
            errs.append(f"write numbers in the text field as digits: {hit}")
    bad = numbers_ok(plan, src)
    if bad:
        errs.append(f"numbers not in the sources: {bad}")
    return errs, words


def ask(prompt, src):
    key = os.environ["GEMINI_API_KEY"]
    plan, errs = None, ["noch nicht erzeugt"]
    import time
    for attempt in range(4):
        try:
            txt = gemini(prompt if attempt == 0 else prompt + "\n\nFIX these errors from your last answer: " + "; ".join(errs), key)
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
    prompt = (STYLE + f"\nTOPIC (German working title, write in English): {name}\n\nSOURCES:\n<<<\n{src}\n>>>\n\n" + SCENE_DOC + "\nPrefer hook, stat/facts; duel only for real head-to-heads.\n\n" + JSON_DOC)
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
    prompt = (STYLE + "\nTASK: From the results of the ongoing 2026/27 PDC World Darts Championship (wikitext below), pick the MOST DRAMATIC match already played "
              "that has not been covered yet – preferably from the latest round played: upset (underdog beats favourite), "
              "deciding set, record average, nine-darter, comeback. Tell it as a short drama video (hook -> duel -> stat/board -> outro).\n"
              f"Already covered (do NOT repeat): {done or 'nothing'}\n"
              "If the text contains NO match with a result yet, reply only with {\"none\": true}.\n"
              "topic = \"Match: Player1 – Player2 (round)\".\n\n"
              f"SOURCES:\n<<<\n{src}\n>>>\n\n" + SCENE_DOC + "\n\n" + JSON_DOC)
    plan = ask(prompt, src)
    if plan.get("none"):
        print("Noch keine WM-Ergebnisse.")
        return None
    if not str(plan.get("topic", "")).startswith("Match"):
        plan["topic"] = "Match: " + str(plan.get("topic", ""))
    plan["mode"], plan["sources"] = "drama", urls
    return plan


NEWS_FEEDS = [
    "https://news.google.com/rss/search?q=PDC+darts+when:1d&hl=en-GB&gl=GB&ceid=GB:en",
    "https://news.google.com/rss/search?q=World+Darts+Championship+when:1d&hl=en-GB&gl=GB&ceid=GB:en",
    "https://news.google.com/rss/search?q=darts+Littler+OR+Humphries+OR+%22van+Gerwen%22+when:1d&hl=en-US&gl=US&ceid=US:en",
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
    prompt = (STYLE + "\nTASK: Darts news of the day. Below are headlines from the last 24 hours. Pick the ONE most exciting, "
              "genuinely new story from professional darts (PDC, World Championship, well-known players) – e.g. result, upset, injury, record, "
              "controversy, a star's statement. No betting odds, no ads, no ticket info.\n"
              f"Already covered (do NOT repeat, not even the same story): {done or 'nothing'}\n"
              "If nothing is genuinely new and interesting, reply only with {\"none\": true}.\n"
              "Tell ONLY what is in the headline/text – invent nothing. Keep it shorter (35–55 words).\n"
              "topic = \"News: <short description>\". Add \"pick\": <number of the chosen item>.\n\n"
              f"HEADLINES:\n<<<\n{src}\n>>>\n\n" + SCENE_DOC + "\n\n" + JSON_DOC)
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
