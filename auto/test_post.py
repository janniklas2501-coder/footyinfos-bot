"""Sofort-Test: geplantes Video in ~3 Minuten posten und den Termin von morgen 12 Uhr freigeben."""
import datetime as dt, json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from publish import gql, tiktok_channel, ROOT

posted = json.load(open(f"{ROOT}/state/posted.json"))
key = "2026-12-02_1200"
rec = posted[key]
ch = tiktok_channel()
print("Kanal:", ch)
due = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=3)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
caption = f"{rec['title']}\n\n#fußball #wm2014 #deutschland #brasilien #footyinfos"
q = ("mutation { createPost(input: { text: %s, channelId: %s, schedulingType: automatic, mode: customScheduled, dueAt: %s, "
     "assets: [{ video: { url: %s, metadata: { thumbnailOffset: 1500 } } }] }) { ... on PostActionSuccess { post { id dueAt } } "
     "... on MutationError { message } } }" % (json.dumps(caption), json.dumps(ch["id"]), json.dumps(due), json.dumps(rec["url"])))
res = gql(q)["createPost"]
print("Neuer Post:", res)
if "message" in res:
    raise SystemExit(1)
# alten Post für morgen löschen, damit das Video nicht doppelt kommt
try:
    r = gql('mutation { deletePost(input: { id: %s }) { __typename ... on MutationError { message } } }' % json.dumps(rec["buffer_id"]))
    print("Alter Post gelöscht:", r)
    if "message" not in json.dumps(r):
        rec["moved_to"] = res["post"]["id"]; rec["slot"] = due
        posted["2026-12-01_test"] = rec
        del posted[key]
        json.dump(posted, open(f"{ROOT}/state/posted.json", "w"), ensure_ascii=False, indent=1)
except Exception as e:
    print("Löschen nicht möglich:", e)
