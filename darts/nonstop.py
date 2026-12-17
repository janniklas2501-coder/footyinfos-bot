"""Nonstop-Modus: alle 30 Minuten ein Video, solange darts/state/nonstop.json aktiv ist.

python darts/nonstop.py pick   -> wählt den nächsten freien Halbstunden-Termin (SLOT, NONSTOP_MODE nach $GITHUB_ENV)
python darts/nonstop.py next <job-status>  -> startet am Ende den nächsten Lauf (Kette), außer nach 3 Fehlschlägen in Folge

nonstop.json: {"until": "2026-12-08T00:00:00+01:00", "formats": [...], "ahead_min": 75}
Standardtermine 11/15/18/21 Uhr behalten ihren normalen Modus (WM-Drama/News/Spielerfolge).
"""
import datetime as dt, json, os, subprocess, sys
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.environ.get("STATE_DIR", f"{HERE}/state")
TZ = ZoneInfo("Europe/Berlin")
REPO = os.environ.get("GITHUB_REPOSITORY", "janniklas2501-coder/footyinfos-bot")
HEARTBEAT = "10,40 * * * *"
DEFAULT_FORMATS = ["guess", "preview", "truefalse", "top3", "whatif", "preview"]


def cfg():
    try:
        c = json.load(open(f"{STATE}/nonstop.json"))
    except FileNotFoundError:
        return None
    return c if dt.datetime.now(TZ) < dt.datetime.fromisoformat(c["until"]) else None


def out(path_var, line):
    p = os.environ.get(path_var)
    if p:
        open(p, "a").write(line + "\n")
    print(path_var, line)


def free_slot(now, posted):
    t = now + dt.timedelta(minutes=35)
    t = t.replace(second=0, microsecond=0) + dt.timedelta(minutes=(30 - t.minute % 30) % 30)
    while t.strftime("%Y-%m-%d_%H%M") in posted:
        t += dt.timedelta(minutes=30)
    return t


def pick():
    c = cfg()
    manual = os.environ.get("SLOT", "").strip() or os.environ.get("IN_MODE", "").strip()
    if not c:
        if os.environ.get("SCHEDULE") == HEARTBEAT:   # Herzschlag-Zeitplan nur im Nonstop-Modus
            out("GITHUB_OUTPUT", "skip=1")
        return
    if manual or os.environ.get("DRY_RUN") == "1":
        return
    now = dt.datetime.now(TZ)
    posted = json.load(open(f"{STATE}/posted.json"))
    slot = free_slot(now, posted)
    wait = (slot - now - dt.timedelta(minutes=int(c.get("ahead_min", 75)))).total_seconds()
    if wait > 35 * 60:
        print(f"Nächster freier Termin {slot:%d.%m. %H:%M} ist noch weit weg – später.")
        out("GITHUB_OUTPUT", "skip=1")
        return
    if wait > 0 and os.environ.get("SCHEDULE") != HEARTBEAT:
        # Kette nicht abreißen lassen (GitHub-Zeitpläne sind nachts unzuverlässig): kurz warten statt aufhören
        import time
        print(f"Genug vorproduziert – warte {wait/60:.0f} Min bis zum Termin {slot:%H:%M}.", flush=True)
        time.sleep(wait)
    elif wait > 0:
        out("GITHUB_OUTPUT", "skip=1")
        return
    fm = c.get("formats") or DEFAULT_FORMATS
    mode = "" if slot.minute == 0 and slot.hour in (11, 15, 18, 21) else fm[(slot.hour * 2 + slot.minute // 30) % len(fm)]
    out("GITHUB_ENV", f"NS_SLOT={slot:%Y-%m-%d %H:%M}")
    out("GITHUB_ENV", f"NONSTOP_MODE={mode}")
    out("GITHUB_ENV", "NONSTOP=1")


def gh(*a):
    return subprocess.run(["gh", "api", *a], capture_output=True, text=True)


def chain(status):
    if not cfg():
        print("Nonstop aus – keine Kette.")
        return
    runs = json.loads(gh(f"repos/{REPO}/actions/workflows/darts.yml/runs?per_page=10").stdout or "{}").get("workflow_runs", [])
    me = os.environ.get("GITHUB_RUN_ID")
    others = [r for r in runs if str(r["id"]) != me]
    if any(r["status"] in ("queued", "pending", "waiting", "requested") for r in others):
        print("Es wartet schon ein Lauf – nichts zu tun.")
        return
    fails = 1 if status == "failure" else 0
    if fails:
        for r in others:
            if r["status"] != "completed" or r["conclusion"] == "cancelled":
                continue
            if r["conclusion"] != "failure":
                break
            fails += 1
    if fails >= 3:
        print("3 Fehlschläge in Folge – Kette angehalten (Herzschlag/Kontrolle startet neu).")
        return
    r = gh("-X", "POST", f"repos/{REPO}/actions/workflows/darts.yml/dispatches", "-f", "ref=main",
           "-f", "inputs[dry_run]=false", "-f", "inputs[mode]=", "-f", "inputs[topic]=", "-f", "inputs[slot]=")
    print("Nächster Lauf gestartet." if r.returncode == 0 else f"Start fehlgeschlagen: {r.stderr}")


if __name__ == "__main__":
    if sys.argv[1] == "pick":
        pick()
    else:
        chain(sys.argv[2] if len(sys.argv) > 2 else "success")
