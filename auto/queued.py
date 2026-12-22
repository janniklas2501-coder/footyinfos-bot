"""Von Claude vorbereitete Skripte (Warteschlange queue/<kanal>/<termin>.json) – Gemini macht nur noch die Stimme.
Ohne geprüftes Skript gibt es KEIN Video (kein ungeprüfter Ersatz durch Gemini).

Kanal = footy (@footyinfos) oder darts (@dailycheckout180). Ablauf siehe CLAUDE_SKRIPT.md.

python auto/queued.py <kanal> --next              Termin, Modus, Thema, Grenzen als JSON (für Claude)
python auto/queued.py <kanal> --sources [REFS]    Wikipedia-Texte holen -> queue/<kanal>/<termin>.quellen.txt (läuft auf GitHub)
                                                  REFS = "de:Titel|en:Title#Abschnitt|raw:en:Title" (leer = Verweise des Themas)
python auto/queued.py <kanal> --check DATEI       Skript prüfen (Aufbau, Zahlen, jedes Beleg-Zitat wörtlich in den Quellen)
python auto/queued.py <kanal> OUT.json            im Video-Lauf: vorbereitetes Skript für den nächsten Termin nehmen
                                                  Exit 0 = genommen (oder Termin belegt -> skip=1), Exit 3 = keins da/unbrauchbar -> kein Video
"""
import datetime as dt, glob, json, os, re, sys, urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{ROOT}/auto")
CH = sys.argv[1] if len(sys.argv) > 1 else ""
if CH == "darts":
    os.environ.setdefault("STATE_DIR", f"{ROOT}/darts/state")
    sys.path.insert(0, f"{ROOT}/darts")
    import darts_plan as D  # setzt SLOTS (11,18) vor dem Import von publish
elif CH != "footy":
    raise SystemExit(__doc__)
import plan as P  # noqa: E402
import strict as S  # noqa: E402
from publish import next_slot, STATE  # noqa: E402

QDIR = f"{ROOT}/queue/{CH}"
MIN_CLAIMS = {"footy": 6, "darts": 3}


def out(line):
    with open(os.environ.get("GITHUB_OUTPUT", "/dev/null"), "a") as f:
        f.write(line + "\n")


def posted():
    return json.load(open(f"{STATE}/posted.json"))


def done():
    try:
        return {x.strip() for x in open(f"{STATE}/done.txt", encoding="utf-8") if x.strip()}
    except FileNotFoundError:
        return set()


def queued_topics(except_key=None):
    res = []
    for f in glob.glob(f"{QDIR}/*.json"):
        if os.path.basename(f)[:-5] != except_key:
            try:
                res.append(json.load(open(f, encoding="utf-8")).get("topic"))
            except Exception:
                pass
    return [t for t in res if t]


def cleanup():
    """Warteschlange aufräumen: Dateien für vergangene oder schon gepostete Termine löschen."""
    now = dt.datetime.now(next_slot().tzinfo).strftime("%Y-%m-%d_%H%M")
    p = posted()
    for f in glob.glob(f"{QDIR}/*"):
        key = os.path.basename(f).split(".")[0]
        if key < now or (key in p and os.environ.get("REPLACE") != "1"):
            os.remove(f)
            print("Warteschlange aufgeräumt:", os.path.basename(f))


# ---------------- Termin + Thema ----------------
def darts_limits(mode):
    F = D.FORMATS.get(mode)
    return dict(maxw=F["maxw"], maxseg=F["maxseg"], open_vote=F.get("open_vote", False)) if F else dict(maxw=80, maxseg=7, open_vote=False)


def nxt():
    slot = next_slot()
    key = slot.strftime("%Y-%m-%d_%H%M")
    info = dict(channel=CH, slot=slot.isoformat(), key=key, taken=key in posted(),
                queue_file=f"queue/{CH}/{key}.json", sources_file=f"queue/{CH}/{key}.quellen.txt",
                sources_ready=os.path.exists(f"{QDIR}/{key}.quellen.txt"), plan_ready=os.path.exists(f"{QDIR}/{key}.json"))
    skip = queued_topics(except_key=key)
    if CH == "footy":
        topics = [x.strip() for x in open(f"{ROOT}/state/topics.txt", encoding="utf-8") if x.strip()]
        d = done() | set(skip)
        info.update(mode="footy", topic=next((t for t in topics if t not in d), None), refs=None,
                    rules="auto/plan.py: PROMPT (Aufbau, Szenen, Teams) + check()", words="145–175 Wörter, 10–13 Segmente")
        return info
    mode = D.choose_mode(slot)
    info.update(mode=mode, limits=darts_limits(mode))
    if mode == "drama":
        info.update(topic="Match: <Spieler1> – <Spieler2> (<Runde>)", refs="raw:" + "|raw:".join(f"{l}:{t}" for l, t in D.WM_ARTICLES),
                    already_covered=sorted(x for x in done() if x.startswith("Match")),
                    task="Dramatischstes schon gespieltes WM-Match (möglichst letzte Runde), noch nicht behandelt – siehe drama_plan()")
    elif mode in D.FORMATS:
        line = D.pick_format_topic(mode, skip)
        if line is None:
            mode, line = "preview", D.pick_preview_topic(skip)
            info.update(mode=mode, limits=darts_limits(mode))
        else:
            info.update(topic=f"{D.FORMATS[mode]['prefix']}: {line.split('|')[0].strip()}", task=D.FORMATS[mode]["task"])
    if mode in ("preview", "news"):
        line = D.pick_preview_topic(skip)
        mode = "versus" if line and line.startswith("VS:") else "preview"
        info.update(mode=mode, topic=line.split("|")[0].strip() if line else None, limits=darts_limits(mode))
    if mode not in ("drama",):
        info["refs"] = "|".join(r.strip() for r in line.split("|")[1:]) if line else None
    info["rules"] = "darts/darts_plan.py: STYLE + SCENE_DOC + JSON_DOC (+ FORMATS[mode].task) + check()"
    return info


# ---------------- Quellen (läuft auf GitHub, Claude erreicht Wikipedia nicht) ----------------
def raw_wiki(lang, title):
    import urllib.request
    u = f"https://{lang}.wikipedia.org/w/index.php?action=raw&redirect=yes&title=" + urllib.parse.quote(title.replace(" ", "_"))
    return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "footyinfos-bot/1.0"}), timeout=40).read().decode()


def sources(refs=None):
    info = nxt()
    refs = (refs or info.get("refs") or "").strip()
    if not refs and CH == "footy" and info.get("topic"):
        q = info["topic"]
        for a_, b_ in (("CL-", "UEFA Champions League "), ("WM-", "Fußball-Weltmeisterschaft "), ("WM ", "Fußball-Weltmeisterschaft "),
                       ("EM-", "Fußball-Europameisterschaft "), ("EM ", "Fußball-Europameisterschaft ")):
            q = q.replace(a_, b_)
        refs = "|".join(f"de:{t}" for t in P.wiki_search("de", re.sub(r"[()]", " ", q), 2))
    texts = []
    for r in [x.strip() for x in refs.split("|") if x.strip()]:
        raw = r.startswith("raw:")
        r = r[4:] if raw else r
        lang, title = r.split(":", 1) if re.match(r"^[a-z]{2}:", r) else ("en", r)
        try:
            if raw:
                page, sec = (title.split("#", 1) + [None])[:2]
                txt = raw_wiki(lang, page)
                if sec and sec in txt:     # Abschnitt samt Spielbox (Aufstellung, Tore, Elfmeterschießen)
                    head = re.search(r"^=+\s*" + re.escape(sec) + r"\s*=+\s*$", txt, re.M)   # echte Überschrift vor bloßer Erwähnung
                    i = head.start() if head else txt.index(sec)
                    real, ext = page, txt[max(0, i - 200): i + 20000]
                else:
                    i = max(txt.find("Draw"), txt.find("Results"), txt.find("Turnierverlauf"), 0)
                    real, ext = page, txt[i:i + 60000]
            else:
                real, ext = P.wiki_get(lang, title)
                if not ext:   # Titel nicht exakt -> Suche, notfalls Wikitext
                    hits = P.wiki_search(lang, title.split("#")[0], 1)
                    print("Leer:", r, "– Suche ergibt:", hits)
                    if hits:
                        real, ext = P.wiki_get(lang, hits[0] + ("#" + title.split("#")[1] if "#" in title else ""))
                    if not ext:
                        real, ext = (hits or [title])[0], raw_wiki(lang, (hits or [title.split("#")[0]])[0])
                ext = ext[:25000]
        except Exception as e:
            print("Wikipedia-Fehler:", r, e)
            continue
        if not ext:
            print("Leer:", r)
            continue
        url = f"https://{lang}.wikipedia.org/wiki/" + urllib.parse.quote(real.replace(" ", "_"))
        texts.append(f"### {real} ({lang}{', Wikitext' if raw else ''}, abgerufen {dt.date.today()})\nURL: {url}\n\n{ext}")
        print("Quelle:", url, len(ext), "Zeichen")
    if not texts:
        raise SystemExit("Keine Quellen gefunden – andere Artikel angeben.")
    os.makedirs(QDIR, exist_ok=True)
    path = f"{QDIR}/{info['key']}.quellen.txt"
    open(path, "w", encoding="utf-8").write("\n\n".join(texts)[:100000])
    print("Geschrieben:", path)


# ---------------- Prüfung ----------------
def source_text(key):
    path = f"{QDIR}/{key}.quellen.txt"
    return open(path, encoding="utf-8").read() if os.path.exists(path) else ""


def check(plan, key):
    """-> Liste von Fehlern (leer = gut)."""
    src = source_text(key)
    if not src:
        return [f"Quellen-Datei queue/{CH}/{key}.quellen.txt fehlt"]
    errs = []
    topic = plan.get("topic") or ""
    if not topic:
        errs.append('"topic" fehlt')
    elif topic in done() and not (os.environ.get("REPLACE") == "1" and posted().get(key, {}).get("topic") == topic):
        errs.append(f"Thema schon gesendet: {topic}")
    # Faktenprüfung: jede Aussage mit wörtlichem Zitat, das wirklich in den Quellen steht
    fc = plan.get("factcheck")
    if not isinstance(fc, list) or len(fc) < MIN_CLAIMS[CH]:
        errs.append(f'"factcheck" braucht mind. {MIN_CLAIMS[CH]} Einträge {{claim, quote}} – jede Tatsachenbehauptung einzeln')
        fc = fc if isinstance(fc, list) else []
    toks = D_norm(src)
    idx = {}
    for i, w in enumerate(toks):
        idx.setdefault(w, []).append(i)
    for c in fc:
        if not isinstance(c, dict) or not S.quote_in_order(D_norm(str(c.get("quote", ""))), toks, idx):
            errs.append(f"Beleg nicht wörtlich in den Quellen: {str(c.get('claim') if isinstance(c, dict) else c)[:80]!r}")
    # Zahlen im sichtbaren/gesprochenen Text müssen in den Quellen stehen
    s = src.replace(",", ".")
    texts = [plan.get("title", ""), plan.get("caption", "")] + [sg.get("text", "") for sg in plan.get("segments", [])
                                                                  if not (CH == "darts" and D.quiz_lie(sg))]
    bad = sorted({n for t in texts for n in re.findall(r"\d+(?:[.,]\d+)?", str(t))
                  if len(n.replace(",", "").replace(".", "")) >= 2 and n.replace(",", ".") not in s and n not in {"180", "170", "501"}})
    if bad:
        errs.append(f"Zahlen nicht in den Quellen: {bad}")
    skip = (lambda sg: False) if CH == "footy" else D.quiz_lie
    errs += S.coverage_errors(plan, skip) + S.score_errors(plan, src, skip) + S.second_source_errors(plan, CH)
    if CH == "footy":
        errs += S.scene_errors(plan, src)
        e2, words = P.check(plan, topic)
        errs += [e for e in e2 if not e.startswith("kein Moment mit key")]
    else:
        mode = plan.get("mode")
        if mode not in ("preview", "versus", "drama", *D.FORMATS):
            errs.append(f'"mode" fehlt/ungültig: {mode}')
        if mode == "drama" and not topic.startswith("Match: "):
            errs.append('drama: topic = "Match: Spieler1 – Spieler2 (Runde)"')
        if mode in D.FORMATS and not topic.startswith(D.FORMATS[mode]["prefix"] + ": "):
            errs.append(f'topic muss mit "{D.FORMATS[mode]["prefix"]}: " beginnen')
        e2, words = D.check(plan, src, **darts_limits(mode))
        errs += e2
    return errs


def D_norm(s):
    """Wie darts_plan._norm (hier kopiert: darts_plan beim Fußball-Kanal nicht importieren, es setzt die Darts-Termine)."""
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", s)   # [[Link|Text]] -> Text
    s = s.replace("–", "-").replace("—", "-").replace(",", ".").lower()
    return re.findall(r"[a-z0-9äöüßéèëïáíóúñçãõâêôàìòùšžčćđłńśźżőű]+(?:\.[0-9]+)?", s)


def finish(plan, key):
    """Wie im Gemini-Weg: Quellen-URLs, Tor-Texte, Nahaufnahme, spoken-Felder."""
    urls = re.findall(r"^URL: (\S+)", source_text(key), re.M)
    plan["sources"] = list(dict.fromkeys(urls + [u for u in plan.get("sources", []) if isinstance(u, str) and u.startswith("http")]))[:6]
    plan["script_by"] = "claude"
    plan["slot_key"] = key        # publish.py postet nur für genau diesen Termin
    for sg in plan["segments"]:
        sg.setdefault("spoken", None)
        if CH == "footy" and sg["scene"].get("type") == "goal_replay":
            sg["scene"]["goal_text"] = "TOR!"
    if CH == "footy":
        goals = [sg["scene"] for sg in plan["segments"] if sg["scene"].get("type") == "goal_replay"
                 and (sg["scene"].get("play") or {}).get("result", "goal") == "goal"]
        if goals and not any(sg["scene"].get("key") for sg in plan["segments"]):
            goals[-1]["key"] = True
    return plan


def use(outp):
    cleanup()
    slot = next_slot()
    key = slot.strftime("%Y-%m-%d_%H%M")
    if os.environ.get("DRY_RUN") != "1" and os.environ.get("REPLACE") != "1" and key in posted():
        print("Termin schon belegt – nichts zu tun.")
        out("skip=1")
        return 0
    path = f"{QDIR}/{key}.json"
    if not os.path.exists(path):
        print(f"::error::Kein geprüftes Skript für {key} – kein Video.")
        return 3
    try:
        plan = json.load(open(path, encoding="utf-8"))
    except Exception as e:
        print(f"::error::Skript {key} ist kein gültiges JSON ({e}) – kein Video.")
        return 3
    errs = check(plan, key)
    if errs:
        print(f"::error::Skript {key} besteht die Prüfung nicht – kein Video:\n- " + "\n- ".join(errs))
        return 3
    os.makedirs(os.path.dirname(outp) or ".", exist_ok=True)
    json.dump(finish(plan, key), open(outp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"Skript von Claude für {key}: {plan.get('topic')} – {plan.get('title')}")
    return 0


def main():
    args = sys.argv[2:]
    if not args:
        raise SystemExit(__doc__)
    if args[0] == "--next":
        print(json.dumps(nxt(), ensure_ascii=False, indent=1))
    elif args[0] == "--sources":
        sources(args[1] if len(args) > 1 else None)
    elif args[0] == "--check":
        plan = json.load(open(args[1], encoding="utf-8"))
        key = os.path.basename(args[1]).split(".")[0]
        if not re.match(r"^\d{4}-\d\d-\d\d_\d{4}$", key):
            key = next_slot().strftime("%Y-%m-%d_%H%M")
        errs = check(plan, key)
        print("OK – Skript ist gültig." if not errs else "FEHLER:\n- " + "\n- ".join(errs))
        sys.exit(1 if errs else 0)
    else:
        sys.exit(use(args[0]))


if __name__ == "__main__":
    main()
