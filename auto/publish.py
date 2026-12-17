"""Video direkt zu Buffer hochladen und für TikTok zur festen Uhrzeit planen.

python auto/publish.py out/   (ENV: BUFFER_API_KEY, DRY_RUN=1 für Test)
Der API-Schlüssel braucht die Rechte assets:write und assets:read.
Nur falls Buffer den Upload verweigert (Schlüssel ohne diese Rechte) und VIDEOS_TOKEN gesetzt ist,
wird wie früher über das öffentliche Repo footyinfos-videos gegangen.
"""
import base64, datetime as dt, glob, json, os, shutil, subprocess, sys, time, urllib.error, urllib.request
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TZ = ZoneInfo("Europe/Berlin")
SLOTS = [int(x) for x in os.environ.get("SLOTS", "12,19").split(",")]
STATE = os.environ.get("STATE_DIR", f"{ROOT}/state")
SUFFIX = os.environ.get("VIDEO_SUFFIX", "")
USER = os.environ.get("GITHUB_USER", "janniklas2501-coder")
VREPO = f"{USER}/footyinfos-videos"


BASE_TAGS = os.environ.get("BASE_TAGS", "#fußball #footyinfos #fußballgeschichte #legendärespiele").split()


def hashtags(plan):
    """Passende Hashtags: von Gemini (Teams, Wettbewerb, Spieler) + feste Kanal-Tags, ohne Doppelte, max. 9."""
    import re
    tags = re.findall(r"#[\wäöüÄÖÜß]+", plan.get("hashtags", ""))
    for tm in (plan.get("teams") or {}).values():
        name = re.sub(r"[^\wäöüÄÖÜß]", "", tm.get("name", "").replace("FC", "").replace(" ", ""))
        if name:
            tags.append("#" + name.lower())
    out, seen = [], set()
    for t in tags[:6] + BASE_TAGS:
        k = t.lower()
        if k not in seen:
            seen.add(k); out.append(t)
    return " ".join(out[:9])


def next_slot(now=None):
    now = now or dt.datetime.now(TZ)
    forced = os.environ.get("SLOT", "").strip()
    if forced == "now":           # Nachholen: in ~15 Minuten posten (Zeit beim ersten Aufruf merken)
        f = "/tmp/footy_slot"
        if not os.path.exists(f):
            open(f, "w").write((now + dt.timedelta(minutes=25)).replace(second=0, microsecond=0).isoformat())
        return dt.datetime.fromisoformat(open(f).read())
    if forced:
        return dt.datetime.strptime(forced, "%Y-%m-%d %H:%M").replace(tzinfo=TZ)
    for h in SLOTS:
        s = now.replace(hour=h, minute=0, second=0, microsecond=0)
        if s - now > dt.timedelta(minutes=15):
            return s
    return (now + dt.timedelta(days=1)).replace(hour=SLOTS[0], minute=0, second=0, microsecond=0)


def gql(query, variables=None):
    req = urllib.request.Request("https://api.buffer.com", data=json.dumps({"query": query, "variables": variables or {}}).encode(),
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {os.environ['BUFFER_API_KEY']}"})
    data = json.load(urllib.request.urlopen(req, timeout=60))
    if data.get("errors"):
        raise RuntimeError(data["errors"])
    return data["data"]


CHANNEL = os.environ.get("BUFFER_CHANNEL", "footyinfos")


def tiktok_channel(name=None):
    """TikTok-Kanal in Buffer, dessen Name `name` enthält (mehrere TikTok-Kanäle möglich)."""
    name = (name or CHANNEL).lower()
    found = []
    orgs = gql("query { account { organizations { id name } } }")["account"]["organizations"]
    for o in orgs:
        chans = gql('query { channels(input: {organizationId: %s}) { id name service isQueuePaused } }'
                    % json.dumps(o["id"]))["channels"]
        for c in chans:
            if c["service"].lower() == "tiktok":
                c["organizationId"] = o["id"]
                found.append(c)
                if name in c["name"].lower().replace(" ", ""):
                    return c
    raise RuntimeError(f"Kein TikTok-Kanal mit '{name}' in Buffer gefunden: {[c['name'] for c in found]}")


def buffer_upload(src, name, org_id):
    """Video direkt auf Buffers Server laden (tus, ein Request bis 100 MB) und warten, bis es fertig ist."""
    data = open(src, "rb").read()
    if len(data) >= 100 * 1024 * 1024:
        raise RuntimeError(f"Video zu groß für Einzel-Upload: {len(data) / 1e6:.0f} MB")
    b64 = lambda v: base64.b64encode(v.encode()).decode()
    req = urllib.request.Request("https://uploads.buffer.com/uploads", data=data, method="POST", headers={
        "Authorization": f"Bearer {os.environ['BUFFER_API_KEY']}",
        "Tus-Resumable": "1.0.0",
        "Content-Type": "application/offset+octet-stream",
        "Upload-Length": str(len(data)),
        "Upload-Metadata": f"filename {b64(name)},organizationId {b64(org_id)}",
    })
    asset = json.load(urllib.request.urlopen(req, timeout=300))
    aid = asset["id"]
    print(f"Buffer-Upload: {aid} ({asset.get('status')})")
    wait, waited = 5, 0
    while asset.get("status") != "ready":
        if asset.get("status") == "failed":
            raise RuntimeError(f"Buffer konnte das Video nicht verarbeiten (Asset {aid})")
        if waited > 600:
            raise RuntimeError(f"Buffer verarbeitet das Video nach 10 Minuten immer noch (Asset {aid})")
        time.sleep(wait); waited += wait; wait = min(wait * 2, 60)
        edges = gql('query { assets(input: {organizationId: %s, ids: [%s]}) { edges { node { id status type } } } }'
                    % (json.dumps(org_id), json.dumps(aid)))["assets"]["edges"]
        asset = edges[0]["node"] if edges else asset
    return aid


def upload_video(src, name):
    """Alter Weg (Fallback): Video ins öffentliche Repo footyinfos-videos legen und per URL an Buffer geben."""
    tok = os.environ["VIDEOS_TOKEN"]
    d = "/tmp/videos_repo"
    shutil.rmtree(d, ignore_errors=True)
    subprocess.run(["git", "clone", "--depth", "1", f"https://x-access-token:{tok}@github.com/{VREPO}.git", d], check=True)
    os.makedirs(f"{d}/videos", exist_ok=True)
    shutil.copy(src, f"{d}/videos/{name}")
    cutoff = (dt.date.today() - dt.timedelta(days=14)).isoformat()
    for f in glob.glob(f"{d}/videos/*.mp4"):
        if os.path.basename(f)[:10] < cutoff:
            os.remove(f)
    g = ["git", "-C", d, "-c", "user.name=footyinfos-bot", "-c", "user.email=bot@users.noreply.github.com"]
    subprocess.run(g + ["add", "-A"], check=True)
    subprocess.run(g + ["commit", "-m", f"Video {name}"], check=True)
    subprocess.run(g + ["push"], check=True)
    url = f"https://raw.githubusercontent.com/{VREPO}/main/videos/{name}"
    for _ in range(12):
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=30)
            if r.status == 200:
                return url
        except Exception:
            pass
        time.sleep(10)
    raise RuntimeError(f"Video-URL nicht erreichbar: {url}")


def main():
    out = sys.argv[1]
    meta = json.load(open(f"{out}/meta.json", encoding="utf-8"))
    plan = json.load(open(f"{out}/plan.json", encoding="utf-8"))
    min_len = float(os.environ.get("MIN_SECONDS", "63"))   # Footyinfos: ab 1 Minute; Darts: bewusst kurz
    if meta["length"] < min_len:
        raise SystemExit(f"Video nur {meta['length']:.0f} s lang – unter {min_len:.0f} s wird nicht gepostet.")
    from validate_video import check_duration
    check_duration(f"{out}/video.mp4")
    slot = next_slot()
    key = slot.strftime("%Y-%m-%d_%H%M")
    if os.environ.get("POST_NOW") == "1":   # Sofort-Test: in ~10 Minuten posten, keinen Termin belegen
        slot = dt.datetime.now(TZ) + dt.timedelta(minutes=10)
        key = "now_" + slot.strftime("%Y-%m-%d_%H%M")
    posted = json.load(open(f"{STATE}/posted.json"))
    if key in posted:
        print("Für diesen Termin ist schon ein Video geplant:", posted[key]); return
    caption = f"{plan.get('caption') or plan['title']}\n\n{hashtags(plan)}".strip()[:2150]
    dry = os.environ.get("DRY_RUN") == "1"
    if not dry and not os.environ.get("BUFFER_API_KEY"):
        print("BUFFER_API_KEY fehlt – nur Testlauf.")
        dry = True
    url, asset_id, post_id = None, None, None
    if not dry:
        ch = tiktok_channel()
        fname = f"{key}{SUFFIX}.mp4"
        try:
            asset_id = buffer_upload(f"{out}/video.mp4", fname, ch["organizationId"])
            video = "id: %s" % json.dumps(asset_id)
        except urllib.error.HTTPError as e:
            if e.code not in (401, 403) or not os.environ.get("VIDEOS_TOKEN"):
                raise RuntimeError(f"Buffer-Upload fehlgeschlagen: HTTP {e.code} {e.read()[:300]!r}")
            print(f"::warning::Buffer-Upload verweigert (HTTP {e.code}) – API-Schlüssel braucht assets:write. "
                  "Nutze vorerst den alten Weg über footyinfos-videos.")
            url = upload_video(f"{out}/video.mp4", fname)
            video = "url: %s" % json.dumps(url)
        due = max(slot, dt.datetime.now(TZ) + dt.timedelta(minutes=10)).astimezone(dt.timezone.utc)
        q = ("mutation { createPost(input: { text: %s, channelId: %s, schedulingType: automatic, mode: customScheduled, "
             "dueAt: %s, assets: [{ video: { %s, metadata: { thumbnailOffset: 1500 } } }] }) { "
             "... on PostActionSuccess { post { id dueAt } } ... on MutationError { message } } }"
             % (json.dumps(caption), json.dumps(ch["id"]), json.dumps(due.strftime("%Y-%m-%dT%H:%M:%S.000Z")), video))
        res = gql(q)["createPost"]
        if "message" in res:
            raise RuntimeError("Buffer: " + res["message"])
        post_id = res["post"]["id"]
    rec = dict(topic=plan.get("topic"), title=plan["title"], slot=slot.isoformat(), url=url, asset_id=asset_id, buffer_id=post_id,
               length=round(meta["length"], 1), dry_run=dry)
    print(json.dumps(rec, ensure_ascii=False, indent=1))
    if not dry:
        posted[key] = rec
        json.dump(posted, open(f"{STATE}/posted.json", "w"), ensure_ascii=False, indent=1)
        with open(f"{STATE}/done.txt", "a", encoding="utf-8") as f:
            f.write(plan["topic"] + "\n")
    summ = os.environ.get("GITHUB_STEP_SUMMARY")
    if summ:
        with open(summ, "a") as f:
            f.write(f"## {plan['title']}\nGeplant für **{slot:%d.%m. %H:%M}**{' (Testlauf, nicht gepostet)' if dry else ''}\n\n"
                    f"```\n{caption}\n```\nQuellen: {', '.join(plan.get('sources', []))}\n")


if __name__ == "__main__":
    main()
