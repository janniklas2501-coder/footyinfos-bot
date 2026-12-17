"""Daily Checkout 180: Thema für den nächsten Termin wählen und plan.json schreiben.

python darts/darts_plan.py out/plan.json [--mode preview|drama] [--topic "..."]

Sprache: Englisch (internationales Publikum). Jede Folge endet mit einer Kommentar-Abstimmung (1 oder 2).
Jedes Skript läuft durch einen zweiten Gemini-Faktencheck (Beleg-Zitat aus den Quellen nötig).
Termine (Berlin): 11:00 = WM-Drama vom Vortag (während der WM), sonst Spieler/Rekord-Folge,
                  15:00 = Darts-News des Tages (Google-News-RSS), ohne News eine normale Folge,
                  18:00 = Spieler/Rekord-Folge aus darts/topics.txt,
                  21:00 = Format-Folge im Wechsel (Guess / True-False / Top 3 / What if). (Keine Checkout-Rätsel.)
"""
import datetime as dt, itertools, json, os, random, re, sys, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
os.environ.setdefault("STATE_DIR", f"{HERE}/state")
os.environ.setdefault("SLOTS", "11,18")  # 15 (News) und 21 (Formate) nur mit bezahltem Gemini-Tarif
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
 - versus: title (max 20, e.g. "HEAD TO HEAD"), p1 {name, country}, p2 {name, country},
           rows [{label (max 16, e.g. "World titles"), v1 (max 6, value of p1), v2 (max 6, value of p2), cue (word from the segment)}] (2–4 rows;
           every value must be in the sources; the bigger number is highlighted)
 - clue: n (1–3), clue (max 40 chars, short version of the spoken clue), countdown (true ONLY on the last clue: 3-second guessing timer)
 - reveal: name (real spelling), country (3 letters), line (max 24)
 - tf: statement (max 60), answer (true|false), reveal (false = the quiz question with a guessing timer, true = the answer stamp),
       fact (max 40, only with reveal: true – the real fact from the sources)
 - rank: n (3, 2 or 1), big (max 14, e.g. "2025" or "7-4"), title (max 24), sub (max 32)
 - outro: question (max 24 chars, e.g. "Who wins it all?"), options [two short answers, max 16 chars each, e.g. ["Littler", "Humphries"]]
          -> shown as a COMMENT VOTE: "1 = Littler, 2 = Humphries"
Segment 1 is ALWAYS hook, the last one ALWAYS outro.
All on-screen text in ENGLISH, decimals with a dot (112.5)."""

JSON_DOC = """Reply ONLY with one JSON block:
```json
{"topic": "short unique key",
 "title": "TikTok title in English with 1 emoji, max 80 chars",
 "caption": "3 short English lines (max 220 chars) separated by \\n: curiosity hook with 1 emoji; one fact from the sources; the vote, e.g. \"Comment 1 for Littler or 2 for Humphries 👇\"",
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
 - Last segment = a VOTE with exactly two options: "Who's better: Littler or Humphries? Comment 1 or 2!" (the outro scene gets the same "options").
   Make it a real debate (two players, two eras, two choices) – never a yes/no question and never a question with an obvious answer.
 - Facts ONLY from the sources below. Every number must appear exactly like that in the sources. Unsure -> leave it out. No invented quotes.
 - Before you write a sentence, find the sentence in the sources that says it. If you cannot point to it, do not write it.
 - Superlatives and firsts ("first", "only", "youngest", "record", "most", "ever") ONLY if the sources literally say exactly that.
 - Never mix up players, tournaments, rounds or years. Who beat whom, with which score, in which tournament and year – exactly as in the sources.
 - No "now", "currently", "world number …", "ranked …", "this year": the sources can be outdated. Tell facts with their year instead
   ("in 2020 she …"). Opinions belong only in the vote question.
 - "text" uses digits (e.g. "112.5 average", "7-4"); "spoken" writes everything out as it is said ("one hundred and twelve point five", "seven sets to four"),
   otherwise "spoken": null.
"""


FACTCHECK = """You are a strict, sceptical fact-checker for a darts TikTok channel. Today is {today}.
Check EVERY factual claim in the script below – title, caption, every segment "text" and every name/number in the "scene" graphics –
against the SOURCES ONLY (not against your own knowledge). Split sentences with several facts into several claims.
A claim is "supported" only if the sources state it explicitly. Be especially strict with:
 - superlatives and firsts ("first", "only", "youngest", "record", "most", "ever")
 - who beat whom, scores, averages, years, rounds, tournament names, titles, nicknames
 - facts about player A told about player B, or about tournament X told about tournament Y
 - time words ("now", "currently", "just", "this year", "world number") – the sources may be outdated -> "unsupported"
Opinions and the vote question ("Who's better?") are not claims – skip them. Clearly hypothetical sentences ("What if…", "imagine",
"would", "could") are not claims either – but every real fact INSIDE them (numbers, titles, years) is.
SCRIPT:
<<<
{script}
>>>
SOURCES:
<<<
{src}
>>>
Reply ONLY with JSON:
{{"claims": [{{"claim": "...", "verdict": "supported" | "unsupported" | "wrong",
  "quote": "exact quote from SOURCES (max 30 words, copied character by character) that proves it; empty if none",
  "fix": "for unsupported/wrong: what the sources really say, or 'remove'"}}]}}"""


def _norm(s):
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", s)   # [[Link|Text]] -> Text
    s = s.replace("–", "-").replace("—", "-").replace(",", ".").lower()
    return re.findall(r"[a-z0-9äöüßéèëï]+(?:\.[0-9]+)?", s)


def quote_in(quote, src_tokens, src_index):
    """Steht das Zitat (fast) wörtlich in den Quellen? Alle Wörter müssen in einem kurzen Fenster vorkommen."""
    q = [w for w in _norm(quote) if len(w) > 1 or w.isdigit()]
    if len(q) < 3:
        return False
    rare = min(q, key=lambda w: len(src_index.get(w, ())) or 10**9)
    win = max(40, 3 * len(q))
    for pos in src_index.get(rare, ()):
        window = set(src_tokens[max(0, pos - win): pos + win])
        if sum(w in window for w in q) >= 0.9 * len(q):
            return True
    return False


def fact_check(plan, src):
    """Zweiter, unabhängiger Gemini-Durchgang: jede Aussage braucht ein wörtliches Beleg-Zitat aus den Quellen."""
    show = {k: plan.get(k) for k in ("title", "caption")}
    show["segments"] = [dict(text="[deliberately FALSE quiz statement – skip it; check that the next reveal states the real fact]")
                        if quiz_lie(s) else dict(text=s.get("text"), scene=s.get("scene")) for s in plan.get("segments", [])]
    prompt = FACTCHECK.format(today=dt.date.today().isoformat(), script=json.dumps(show, ensure_ascii=False, indent=1), src=src)
    res = None
    for attempt in range(3):
        try:
            res = extract(gemini(prompt, os.environ["GEMINI_API_KEY"], temperature=0.0))
            break
        except Exception as e:
            print("Faktencheck-Fehler:", str(e)[:200])
            if "503" in str(e) or "429" in str(e):
                import time
                time.sleep(60)
    if res is None:
        raise SystemExit("Faktencheck nicht möglich (Gemini nicht erreichbar) – nichts ungeprüft posten.")
    toks = _norm(src)
    idx = {}
    for i, w in enumerate(toks):
        idx.setdefault(w, []).append(i)
    probs = []
    for c in res.get("claims", []):
        v, claim = c.get("verdict", ""), c.get("claim", "")
        if v == "supported" and quote_in(c.get("quote", ""), toks, idx):
            print("  ✔", claim)
            continue
        why = "no exact proof in the sources" if v == "supported" else v
        print(f"  ✘ {claim} ({why}) -> {c.get('fix', '')}")
        probs.append(f'"{claim}" is {why}' + (f" – sources: {c['fix']}" if c.get("fix") else " – remove it"))
    print(f"Faktencheck: {len(res.get('claims', []))} Aussagen, {len(probs)} beanstandet")
    return probs


def read(path):
    try:
        return {x.strip() for x in open(path, encoding="utf-8") if x.strip()}
    except FileNotFoundError:
        return set()


def raw_wiki(lang, title):
    u = f"https://{lang}.wikipedia.org/w/index.php?action=raw&title=" + urllib.parse.quote(title.replace(" ", "_"))
    return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "dailycheckout180-bot/1.0"}), timeout=40).read().decode()


def _strings(x):
    if isinstance(x, dict):
        return [s for v in x.values() for s in _strings(v)]
    if isinstance(x, list):
        return [s for v in x for s in _strings(v)]
    return [str(x)] if isinstance(x, (str, int, float)) and not isinstance(x, bool) else []


def numbers_ok(plan, src):
    """Jede Zahl (ab 2 Ziffern) in Text, Titel, Caption und Grafiken muss in den Quellen vorkommen."""
    s = src.replace(",", ".")
    bad = []
    texts = [plan.get("title", ""), plan.get("caption", "")]
    for sg in plan.get("segments", []):
        sc = {k: v for k, v in sg.get("scene", {}).items() if k not in ("type", "cues", "darts", "cue", "reveal_word", "result_word")}
        texts += [sg.get("text", "")] + _strings(sc)
    for t in texts:
        for n in re.findall(r"\d+(?:[.,]\d+)?", str(t)):
            k = n.replace(",", ".")
            if len(k.replace(".", "")) >= 2 and k not in s and k not in {"180", "170", "501"} and n not in bad:
                bad.append(n)
    return bad


def quiz_lie(sg):
    """Bewusst falsche Quiz-Aussage (True-or-false-Frage mit Antwort false)."""
    sc = sg.get("scene", {})
    return sc.get("type") == "tf" and not sc.get("reveal") and str(sc.get("answer")).lower() == "false"


def check(plan, src, maxw=80, maxseg=7, open_vote=False):
    errs = []
    segs = plan.get("segments", [])
    if not 3 <= len(segs) <= maxseg:
        errs.append(f"{len(segs)} segments instead of 4–{maxseg - 1}")
    words = sum(len((s.get("spoken") or s.get("text", "")).split()) for s in segs)
    if not 26 <= words <= maxw:
        errs.append(f"{words} words instead of 45–{maxw - 10}")
    types = {"hook", "duel", "stat", "board", "facts", "versus", "clue", "reveal", "tf", "rank", "outro"}
    for i, s in enumerate(segs):
        if s.get("scene", {}).get("type") not in types:
            errs.append(f"segment {i+1}: unknown scene type")
    if segs and segs[0].get("scene", {}).get("type") != "hook":
        errs.append("scene 1 must be hook")
    if segs and segs[-1].get("scene", {}).get("type") != "outro":
        errs.append("last scene must be outro")
    elif segs and not open_vote:
        opts = segs[-1]["scene"].get("options")
        if not (isinstance(opts, list) and len(opts) == 2 and all(str(o).strip() for o in opts)):
            errs.append('outro needs "options": exactly two short vote answers')
    allt = " ".join([plan.get("title", ""), plan.get("caption", "")] + [x.get("text", "") for x in segs]).lower()
    when = re.findall(r"\b(currently|right now|at the moment|world (?:number|no\.?) ?\d*|ranked \w+|this (?:year|season))\b", allt)
    if when:
        errs.append(f"no time-relative claims (sources can be outdated), remove: {when}")
    if open_vote:
        if "comment" not in plan.get("caption", "").lower():
            errs.append('caption must end with "Comment your guess 👇"')
    elif not re.search(r"\b1\b.*\b2\b", plan.get("caption", ""), re.S):
        errs.append('caption must end with the vote, e.g. "Comment 1 for X or 2 for Y 👇"')
    for s in segs:
        sc = s.get("scene", {})
        if sc.get("type") == "versus":
            rows = sc.get("rows") or []
            if not 2 <= len(rows) <= 4:
                errs.append("versus needs 2–4 rows")
        if sc.get("type") in ("duel", "versus"):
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
    for a_, b_ in zip(segs, segs[1:]):
        sa, sb = a_.get("scene", {}), b_.get("scene", {})
        if sa.get("type") == "tf" and not sa.get("reveal"):
            if sb.get("type") != "tf" or not sb.get("reveal") or str(sa.get("answer")).lower() != str(sb.get("answer")).lower():
                errs.append("every tf question needs a following tf reveal with the SAME answer")
    bad = numbers_ok(dict(plan, segments=[x for x in segs if not quiz_lie(x)]), src)
    if bad:
        errs.append(f"numbers not in the sources: {bad}")
    return errs, words


def ask(prompt, src, **lim):
    key = os.environ["GEMINI_API_KEY"]
    plan, errs = None, ["noch nicht erzeugt"]
    import time
    for attempt in range(5):
        try:
            fixme = ("\n\nYour last answer was REJECTED. Fix these problems (drop a fact rather than guess):\n- " + "\n- ".join(errs)
                     + "\nYour last answer was:\n" + json.dumps(plan, ensure_ascii=False)) if attempt and plan else ""
            txt = gemini(prompt + fixme, key)
            plan = extract(txt)
        except Exception as e:
            errs = [f"kein gültiges JSON: {str(e)[:200]}"]
            print(errs)
            if "503" in str(e) or "429" in str(e):
                time.sleep(90)   # Gemini überlastet – kurz warten
            continue
        if plan.get("none"):
            return plan
        errs, words = check(plan, src, **lim)
        print(f"Versuch {attempt+1}: {words} Wörter, Fehler: {errs}")
        if not errs:
            errs = fact_check(plan, src)
        if not errs:
            plan["factcheck"] = "passed"
            return plan
    raise SystemExit(f"Plan unbrauchbar: {errs}")


def topic_lines():
    return [x.strip() for x in open(f"{HERE}/topics.txt", encoding="utf-8") if x.strip() and not x.startswith("#")]


def pick_preview_topic(skip=()):
    """Nächste Spieler-/Rekordfolge aus topics.txt (Zeile mit Wikipedia-Verweisen) oder None."""
    done = read(f"{STATE}/done.txt") | set(skip)
    free = [l for l in topic_lines() if not l.startswith("WI:") and l.split("|")[0].strip() not in done][:5]
    recent = " ".join(open(f"{STATE}/done.txt", encoding="utf-8").read().splitlines()[-6:]).lower() if free else ""
    names = lambda l: [r.split(":", 1)[-1].split("(")[0].strip().split()[-1].lower() for r in l.split("|")[1:] if r.strip()]
    # Abwechslung: unter den nächsten 5 Themen eines ohne Spieler aus den letzten Folgen nehmen
    return min(free, key=lambda l: sum(n in recent for n in names(l))) if free else None


def preview_plan(topic=None):
    if topic is None:
        topic = pick_preview_topic()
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
                texts.append(f"### Wikipedia: {real} ({lang}, retrieved {dt.date.today()})\n{ext[:12000]}")
                urls.append(f"https://{lang}.wikipedia.org/wiki/" + urllib.parse.quote(real.replace(" ", "_")))
        except Exception as e:
            print("Wikipedia-Fehler:", r, e)
    src = "\n\n".join(texts)[:26000]
    if not src:
        raise SystemExit("Keine Quellen gefunden")
    if name.startswith("VS:"):
        task = ("\nTASK: COMPARISON video – two darts players head to head (who is better?). Hook with the debate, then ONE versus scene "
                "with 2–4 hard stats where BOTH values are in the sources (e.g. World Championship titles, major titles, nine-darters, "
                "highest TV average), then 1–2 segments with a strong fact for each player, then the vote: options = the two surnames. "
                "Never compare numbers from different kinds of tournaments. If a stat exists for only one player, leave it out.")
    else:
        task = "\nPrefer hook, stat/facts; duel only for real head-to-heads; versus only if you compare two players."
    prompt = (STYLE + f"\nTOPIC (German working title, write in English): {name}\n{task}\n\nSOURCES:\n<<<\n{src}\n>>>\n\n" + SCENE_DOC + "\n\n" + JSON_DOC)
    plan = ask(prompt, src)
    plan["topic"], plan["mode"], plan["sources"] = name, "versus" if name.startswith("VS:") else "preview", urls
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
              "Vote at the end: e.g. who wins the winner's next match (both names), or 'upset or deserved?'. Take the score, round and averages "
              "ONLY from the row of exactly this match.\n"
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


def wiki_texts(refs):
    texts, urls = [], []
    for r in refs:
        lang, title = r.split(":", 1) if ":" in r else ("en", r)
        try:
            real, ext = wiki_get(lang, title)
            if ext:
                texts.append(f"### Wikipedia: {real} ({lang}, retrieved {dt.date.today()})\n{ext[:12000]}")
                urls.append(f"https://{lang}.wikipedia.org/wiki/" + urllib.parse.quote(real.replace(" ", "_")))
        except Exception as e:
            print("Wikipedia-Fehler:", r, e)
    return "\n\n".join(texts)[:26000], urls


# Neue Testformate: Schlüssel in done.txt = "<Präfix>: <Thema>", damit jedes Format jedes Thema einmal bekommt.
FORMATS = {
    "whatif": dict(prefix="WhatIf", kind="WI:", maxw=85, maxseg=8, task="""TASK: "WHAT IF…?" video – a hypothetical showdown between these two players.
The TITLE must start with "What if" and must be different from a normal comparison video ("What if prime Taylor met Littler? 🤯").
Structure: hook (top "WHAT IF…?", line = the question, e.g. "Prime Taylor vs Van Gerwen?"), a versus scene with 2–4 REAL stats where both values
are in the sources, 1–2 segments on what the numbers suggest – clearly hypothetical ("would", "could", "imagine") and never an invented result
or score – then the vote: "Who wins? Comment 1 or 2!" with options = the two surnames.
Real facts ONLY from the sources; the speculation must sound like speculation."""),
    "guess": dict(kind="", prefix="Guess", maxw=75, maxseg=6, open_vote=True, task="""TASK: "GUESS THE PLAYER" video – WITHOUT the answer.
The viewers must guess in the comments, so the player's name, first name, surname or nickname must appear NOWHERE:
not in title, caption, hashtags, segment text or scene fields (use "he"/"she"). No reveal scene.
Structure: hook ("Can you guess this player in 3 clues?", top "GUESS WHO?", big "?"), then 3 clue segments (scene clue, n = 1, 2, 3)
from HARD to EASY, each one fact from the sources; the 3rd clue gets countdown: true.
Last segment (outro, NO options): "Who is it? Drop your guess in the comments!" with question "Who is it?".
Title: e.g. "Only real darts fans get this one 🤔"; caption ends with "Comment your guess 👇"; hashtags only generic (#darts #guesstheplayer …)."""),
    "truefalse": dict(kind="", prefix="TrueFalse", maxw=95, maxseg=8, task="""TASK: "TRUE OR FALSE?" quiz video about this player.
Structure: hook (top "TRUE OR FALSE?", big "?" , line "Test your darts IQ"), then TWO rounds, each = 2 segments:
  a) tf scene with reveal: false – the statement + "True or false?" (one of the two statements is FALSE: a plausible twist of a real fact,
     e.g. a wrong year or wrong opponent; the other one is TRUE). Set answer accordingly.
  b) tf scene with reveal: true, same statement + answer – "True!" / "False! In fact …" with the REAL fact from the sources in text and fact.
Then the vote: "How did you do? Comment 1 for 2 out of 2, 2 if you got fooled!" with options ["2 out of 2", "Got fooled"]."""),
    "top3": dict(kind="", prefix="Top3", maxw=90, maxseg=7, task="""TASK: "TOP 3" countdown – the three biggest moments of this player's career, ranked 3 -> 2 -> 1.
Structure: hook (top "TOP 3", line e.g. "Littler's biggest moments"), rank scenes n = 3, then 2, then 1 (one segment each, year + what happened, from the sources),
then the vote: "Which one was the biggest? Comment 1 or 2!" with options = two of the moments (very short, max 16 chars)."""),
}


def pick_format_topic(fmt, skip=()):
    """Nächstes Thema für ein Format (Schlüssel in done.txt = "<Präfix>: <Thema>") oder None."""
    F = FORMATS[fmt]
    done = read(f"{STATE}/done.txt") | set(skip)
    kind = lambda l: "WI:" if l.startswith("WI:") else ("VS:" if l.startswith("VS:") else "")
    person = lambda l: not re.search(r"Championship|finish|Palace|Masters|Premier League", (l.split("|") + ["", ""])[1])
    cands = [l for l in topic_lines() if kind(l) == F["kind"] and (F["kind"] or person(l)) and f"{F['prefix']}: {l.split('|')[0].strip()}" not in done]
    if not cands:
        return None
    # Abwechslung: Spieler aus den letzten Folgen nach hinten stellen
    recent = " ".join(open(f"{STATE}/done.txt", encoding="utf-8").read().splitlines()[-8:]).lower() if os.path.exists(f"{STATE}/done.txt") else ""
    def seen(l):
        names = [r.split(":", 1)[-1].split("(")[0].strip().split()[-1].lower() for r in l.split("|")[1:] if r.strip()]
        return sum(n in recent for n in names)
    return min(cands, key=seen)


def format_plan(fmt, topic=None):
    F = FORMATS[fmt]
    if topic is None:
        topic = pick_format_topic(fmt)
        if topic is None:
            return None
    parts = [x.strip() for x in topic.split("|")]
    name = parts[0]
    src, urls = wiki_texts(parts[1:])
    if not src:
        raise SystemExit("Keine Quellen gefunden")
    prompt = (STYLE + f"\nTOPIC (German working title, write in English): {name}\n" + F["task"]
              + f"\n\nSOURCES:\n<<<\n{src}\n>>>\n\n" + SCENE_DOC + "\n\n" + JSON_DOC)
    lim = dict(maxw=F["maxw"], maxseg=F["maxseg"], open_vote=F.get("open_vote", False))
    plan = ask(prompt, src, **lim)
    if fmt == "guess":   # Name darf nirgends vorkommen (keine Auflösung)
        who = set()
        for r in parts[1:2]:
            who |= {w.lower() for w in r.split(":", 1)[-1].split("(")[0].split() if len(w) > 2}
        who |= {w.lower() for w in re.findall(r"[A-Z][a-z]{3,}", name.split(":")[-1]) if w.lower() in json.dumps(src).lower()[:3000]}
        def leak(pl):
            blob = json.dumps({k: pl.get(k) for k in ("title", "caption", "hashtags", "segments")}, ensure_ascii=False).lower()
            return [w for w in who if re.search(r"\b" + re.escape(w) + r"\b", blob)]
        for _ in range(2):
            hit = leak(plan)
            if not hit:
                break
            print("Name verraten:", hit, "– neu.")
            plan = ask(prompt + f"\n\nIMPORTANT: your last answer gave the answer away ({hit}). These words must appear nowhere!", src, **lim)
        if leak(plan):
            raise SystemExit("Guess: Name wird verraten")
        plan["segments"] = [sg for sg in plan["segments"] if sg.get("scene", {}).get("type") != "reveal"]
    plan["topic"], plan["mode"], plan["sources"] = f"{F['prefix']}: {name}", fmt, urls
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


EVENING_FORMATS = ["guess", "truefalse", "top3", "whatif"]


def choose_mode(slot):
    d = slot.date()
    if slot.hour == 15:
        return "news"
    if slot.hour >= 20:   # Abendtermin: Formate im Tageswechsel
        return EVENING_FORMATS[d.toordinal() % len(EVENING_FORMATS)]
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
            print("Keine News – stattdessen normale Folge.")
            mode = "preview"
    if mode in FORMATS:
        try:
            plan = format_plan(mode)
        except SystemExit as e:
            print(f"Format {mode} fehlgeschlagen:", e)
            plan = None
        mode = mode if plan else "preview"
    if mode == "drama":
        plan = drama_plan()
        mode = "preview" if plan is None else mode
    if mode == "preview" and plan is None:
        try:
            plan = preview_plan(arg("--topic"))
        except SystemExit as e:
            print("Vorschau fehlgeschlagen:", e)
            plan = None
    if plan is None:
        for fm in ("guess", "truefalse", "top3", "whatif"):   # Themenliste leer -> anderes Format
            try:
                plan = format_plan(fm)
            except SystemExit as e:
                print(f"Format {fm} fehlgeschlagen:", e)
            if plan:
                break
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
