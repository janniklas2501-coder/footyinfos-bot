"""Automatische Folge: liest plan.json (von Gemini) und baut die Szenen aus Bausteinen.

Szenentypen: hook, matchup, goals_list, fans, goal_replay, big_stat, facts, shootout, trophy, outro
"""
import json, math, os
from gfx import *
from episode_istanbul import trophy, stars, confetti, star_pts, keeper_front

PLAN = json.load(open(os.environ.get("PLAN", "plan.json"), encoding="utf-8"))
T = PLAN["teams"]
for k in ("A", "B"):
    T[k].setdefault("text", "#111" if lum(T[k]["color"]) > 0.6 else "#fff")
    T[k]["bg"] = "#16233f" if lum(T[k]["color"]) > 0.75 else T[k]["color"]
    T[k]["short"] = T[k]["short"][:3].upper()

import gfx
gfx.TEAMS = T

TITLE = PLAN["title"]
HASHTAGS = PLAN.get("hashtags", "")
SOURCES = PLAN.get("sources", [])
SEGMENTS = [(s["text"], s.get("spoken") or None) for s in PLAN["segments"]]
WT = {}
KEEPER = "#9ad14b"
KEEPER2 = "#9aa3ad"
KEEPER_NUM = {}      # Rückennummer der Torwarte aus den Spielszenen (unbekannt -> keine Nummer statt einer falschen)
for _s in PLAN["segments"]:
    _sc = _s["scene"]
    for _a in (_sc.get("play") or {}).get("actors") or []:
        if _a.get("role") == "keeper" and _a.get("num") is not None:
            KEEPER_NUM["B" if _sc.get("team") == "A" else "A"] = _a["num"]


def wt(p, key, default, nth=1):
    i = int(p[1:-1])
    key = (key or "").lower().strip(".,!?:;…")
    if not key:
        return default
    words = [(t0, w.lower().strip(".,!?:;…")) for t0, w in WT.get(i, [])]
    exact = [t0 for t0, word in words if word == key]
    matches = exact or [t0 for t0, word in words if key in word]
    return matches[nth - 1] if 0 < nth <= len(matches) else default


def team(k):
    return T.get(k, T["A"])


def badge(k, r=80):
    tm = team(k)
    return (f'<circle r="{r}" fill="{tm["color"]}" stroke="#fff" stroke-width="8"/>'
            + (f'<path d="M{-r*0.35:.0f} {-r*0.94:.0f} L{-r*0.35:.0f} {r*0.94:.0f} M{r*0.35:.0f} {-r*0.94:.0f} L{r*0.35:.0f} {r*0.94:.0f}" '
               f'stroke="{tm["color2"]}" stroke-width="{r*0.28:.0f}" opacity="0.9"/>' if tm.get("color2") else "")
            + otxt(0, r * 0.18, tm["short"], int(r * 0.55), tm["text"], sw=0 if tm["text"] != "#fff" else 6))


# ---------------- Bausteine ----------------
def s_hook(t, d, p, P):
    k = wt(p, P.get("reveal_word", ""), d * 0.5) - 0.2
    shake = math.sin(t * 50) * 10 * clamp(1 - abs(t - 0.6) / 0.25)
    out = (f'<defs><radialGradient id="{p}bg" cx="50%" cy="40%" r="80%"><stop offset="0" stop-color="#3b0d22"/>'
           f'<stop offset="1" stop-color="#0d0410"/></radialGradient></defs><rect width="{W}" height="{H}" fill="url(#{p}bg)"/>'
           + "".join(f'<polygon points="540,700 {540+1500*math.cos(math.radians(a+t*8)):.0f},{700+1500*math.sin(math.radians(a+t*8)):.0f} '
                     f'{540+1500*math.cos(math.radians(a+7+t*8)):.0f},{700+1500*math.sin(math.radians(a+7+t*8)):.0f}" fill="#fff" opacity="0.04"/>'
                     for a in range(0, 360, 18)))
    board = (f'<rect x="-430" y="-190" width="860" height="380" rx="44" fill="{NAVY}" stroke="{GOLD}" stroke-width="10"/>'
             + txt(0, -110, P.get("label", "").upper()[:22], 44, GOLD, 800, extra='letter-spacing="6"')
             + f'<g transform="translate(-290 30)">{badge("A", 78)}</g><g transform="translate(290 30)">{badge("B", 78)}</g>'
             + txt(0, 85, P.get("big", ""), 150 if len(P.get("big", "")) <= 5 else 96))
    out += pop(540 + shake, 640, 0.1, t, board, 0.7)
    if t > k and P.get("line"):
        out += fade(k, t, otxt(540, 1120, P["line"], 62 if len(P["line"]) < 26 else 48, GOLD))
        u = ease_out((t - k) / 0.9)
        if P.get("icon") == "trophy":
            out += f'<g transform="translate(540 {1520 - 120*u:.0f}) scale({0.5*u:.2f})">{trophy(p)}</g>'
    return defs_common(p) + out + vignette(p)


def stadium(t, p):
    return ("".join(f'<circle cx="{x}" cy="{1180 - abs(x-540)*0.12:.0f}" r="90" fill="url(#{p}glow)" opacity="{0.5+0.2*math.sin(t*3+x):.2f}"/>'
                    f'<rect x="{x-30}" y="{1160 - abs(x-540)*0.12:.0f}" width="60" height="30" rx="6" fill="#fff8d6"/>'
                    for x in (140, 400, 680, 940))
            + f'<path d="M-50 1250 Q540 1080 1130 1250 L1130 1920 L-50 1920Z" fill="#1a2138"/>'
            + "".join(f'<circle cx="{i*48+10}" cy="{1250 - 60*math.sin(i/22*math.pi) + math.sin(t*5+i)*5:.0f}" r="18" '
                      f'fill="{[team("A")["color"], team("B")["color"], "#2a3150"][i % 3]}"/>' for i in range(23))
            + f'<path d="M60 1300 Q540 1170 1020 1300 L1020 1420 Q540 1330 60 1420Z" fill="#2c7a3f"/>')


def s_matchup(t, d, p, P):
    sky = (f'<defs><linearGradient id="{p}sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#070d24"/>'
           f'<stop offset="0.7" stop-color="#1c2e5c"/><stop offset="1" stop-color="#3b3f75"/></linearGradient></defs>'
           f'<rect width="{W}" height="{H}" fill="url(#{p}sky)"/>' + stars(t)
           + f'<circle cx="820" cy="240" r="60" fill="#fdf3c4"/><circle cx="846" cy="222" r="54" fill="#0f1a3d"/>')
    title = (pop(540, 480, 0.3, t, otxt(0, 0, P.get("competition", "").upper()[:26], 48, GOLD, sw=8))
             + pop(540, 600, 0.6, t, otxt(0, 0, P.get("headline", "")[:16], 92 if len(P.get("headline", "")) < 13 else 70))
             + pop(540, 690, 0.8, t, txt(0, 0, P.get("place", ""), 40, "#cfd6ff", 700))
             + pop(290, 860, 1.1, t, badge("A"))
             + pop(540, 875, 1.3, t, otxt(0, 0, "vs", 54))
             + pop(790, 860, 1.5, t, badge("B"))
             + pop(290, 1000, 1.2, t, otxt(0, 0, team("A")["name"], min(40, 640 / max(1, len(team("A")["name"]))), "#fff", 800, sw=7))
             + pop(790, 1000, 1.6, t, otxt(0, 0, team("B")["name"], min(40, 640 / max(1, len(team("B")["name"]))), "#fff", 800, sw=7)))
    return sky + stadium(t, p) + title + vignette(p)


def s_goals_list(t, d, p, P):
    bg = pitch_top(p) + f'<rect width="{W}" height="{H}" fill="#06140c" opacity="0.72"/>'
    goals = P.get("goals", [])[:4]
    seen = {}
    score = [int(x) for x in P.get("score_from", "0:0").replace(" ", "").split(":")]
    cur, tg, cards = f"{score[0]} : {score[1]}", -9, ""
    n = max(1, len(goals))
    for i, g in enumerate(goals):
        nm = g.get("scorer", "")
        key = nm.split()[-1] if nm else ""
        seen[key] = seen.get(key, 0) + 1
        tgi = wt(p, key, d * (0.2 + 0.6 * i / n), seen[key])
        if t >= tgi:
            if g.get("team", "A") == "A":
                score[0] += 1
            else:
                score[1] += 1
            cur, tg = f"{score[0]} : {score[1]}", tgi
            k = ease_back((t - tgi) / 0.6)
            x = lerp(1300, 540, clamp(k, 0, 1.2))
            tm = team(g.get("team", "A"))
            cards += (f'<g transform="translate({x:.0f} {520 + i*190})" filter="url(#{p}sh)">'
                      f'<rect x="-410" y="-72" width="820" height="144" rx="40" fill="#fff"/>'
                      f'<rect x="-410" y="-72" width="180" height="144" rx="40" fill="{tm["color"]}"/>'
                      + txt(-320, 18, g.get("minute", ""), 50, tm["text"]) + txt(70, 20, (nm.split()[-1] if nm else "").upper()[:12], 56, "#111")
                      + ball(330, 0, 40, t * 90 + i * 30, f"{p}c{i}") + '</g>')
    return bg + defs_common(p) + scorebug(cur, "", tg, t, p, T) + cards + vignette(p)


def s_fans(t, d, p, P):
    tm = team(P.get("team", "A"))
    mood = P.get("mood", "sing")
    up_t = wt(p, P.get("cue_word", ""), d * 0.35)
    up = smooth((t - up_t + 0.3) / 0.8) if mood != "sad" else 0
    if mood == "cheer":
        up = smooth(t / 0.6)
    bg = (f'<rect width="{W}" height="{H}" fill="#0b1226"/>' + stars(t, 25, 7)
          + "".join(f'<circle cx="{x}" cy="160" r="170" fill="url(#{p}glow)" opacity="0.45"/>' for x in (180, 900)))
    rows = ""
    for r, (yy, sc, n) in enumerate([(820, 0.8, 7), (1080, 0.95, 6), (1360, 1.15, 5)]):
        off = math.sin(t * 0.8 + r) * 20
        for i in range(n):
            x = (i + 0.5) * W / n + off + (r % 2) * 40
            rows += fan(x, yy, tm["color"], t, i + r * 3, up, sc,
                        skin=["#f1c39b", "#d9a27a", "#8d5a3b"][(i + r) % 3], hair=["#4a3222", "#c98b3b", "#1d1410"][(i * 2 + r) % 3],
                        scarf=tm["color"] if up > 0.3 and (i + r) % 2 == 0 else None)
    notes = ""
    if up > 0 and mood == "sing":
        for i in range(10):
            yy = 900 - ((t * 120 + i * 90) % 700)
            x = 100 + i * 95 + math.sin(t * 2 + i) * 30
            notes += (f'<g opacity="{up*0.9:.2f}" transform="translate({x:.0f} {yy:.0f}) rotate({math.sin(t*3+i)*15:.0f})">'
                      f'<ellipse cx="0" cy="0" rx="20" ry="15" fill="{GOLD}"/><rect x="16" y="-70" width="7" height="70" fill="{GOLD}"/></g>')
    if mood == "cheer":
        notes += confetti(t, 40, (tm["color"], GOLD, "#fff"))
    banner = ""
    if P.get("banner"):
        banner = pop(540, 330, 0.2, t, f'<rect x="-420" y="-80" width="840" height="160" rx="40" fill="{NAVY}" stroke="{GOLD}" stroke-width="8"/>'
                     + txt(0, 25, P["banner"][:18], 70 if len(P["banner"]) < 15 else 54))
    return bg + defs_common(p) + notes + rows + banner + vignette(p)


def s_big_stat(t, d, p, P):
    tm = team(P.get("team", "A"))
    bg = f'<rect width="{W}" height="{H}" fill="{tm["bg"]}"/>' + confetti(t, 30, ("#fff", GOLD))
    big = P.get("big", "")
    return (bg + defs_common(p) + f'<rect width="{W}" height="{H}" fill="#000" opacity="0.25"/>'
            + pop(540, 680, 0.0, t, otxt(0, 0, big[:12], 150 if len(big) <= 7 else 100, "#fff", sw=14))
            + pop(540, 860, 0.4, t, otxt(0, 0, P.get("small", "")[:24], 72, GOLD, sw=12)) + vignette(p))


def s_facts(t, d, p, P):
    items = P.get("items", [])[:3]
    out = (f'<defs><linearGradient id="{p}bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#10213f"/>'
           f'<stop offset="1" stop-color="#050b18"/></linearGradient></defs><rect width="{W}" height="{H}" fill="url(#{p}bg)"/>'
           + pop(540, 330, 0.1, t, otxt(0, 0, P.get("title", "")[:18], 76, GOLD, sw=10)))
    for i, it in enumerate(items):
        ti = wt(p, it.get("cue", ""), 0.5 + i * d * 0.25)
        out += fade(ti, t, f'<g transform="translate(540 {560 + i*230})" filter="url(#{p}sh)">'
                    f'<rect x="-440" y="-90" width="880" height="180" rx="40" fill="#fff"/>'
                    + txt(0, 25 if not it.get("sub") else 0, it.get("big", "")[:18], 70 if len(it.get("big", "")) < 12 else 52, NAVY)
                    + (txt(0, 55, it["sub"][:34], 34, "#445", 700) if it.get("sub") else "") + '</g>')
    return defs_common(p) + out + vignette(p)


# ----- Tor-Nachstellungen -----
def mir(path, m):
    return [(q[0], 1080 - q[1], *q[2:]) for q in path] if m else path



# ----- Originalgetreue Tore: Gemini beschreibt den echten Spielzug in Metern -----
MX, MY = 14.4, 19.0            # Einheiten pro Meter (quer / Richtung Tor), passend zu den Linien der Taktiktafel
SPEED = {"pass": 22, "cross": 20, "long_ball": 24, "shot": 30, "volley": 30, "header": 20, "dribble": 6.5, "run": 6.5,
         "rebound": 12, "save": 12, "tap_in": 18, "chip": 14, "free_kick": 24, "penalty": 28}


def m2p(x, y):
    """Meter (x: -34 links .. +34 rechts aus Sicht des Angreifers, y: Abstand zur Torlinie) -> Taktiktafel."""
    return 540 + float(x) * MX, GOAL_Y + float(y) * MY


def play_spec(P):
    pl = P.get("play") or {}
    actors = {a["id"]: a for a in pl.get("actors", []) if "id" in a and "start" in a}
    touches = [t for t in pl.get("touches", []) if t.get("by") in actors and "at" in t]
    if len(touches) < 1 or not actors:
        return None
    att, dfn = P.get("team", "A"), ("B" if P.get("team", "A") == "A" else "A")
    col = {"att": team(att)["color"], "def": team(dfn)["color"]}
    goal = pl.get("goal", {})
    res = pl.get("result", "goal")
    gx = clamp(float(goal.get("x", 0)) / 3.66, -1.8, 1.8)       # -1 linker Pfosten .. +1 rechter Pfosten
    if res == "goal":
        gx = clamp(gx, -0.95, 0.95)
    elif res == "post":
        gx = -1.0 if gx < 0 else 1.0
    elif res == "miss" and abs(gx) < 1.15:
        gx = 1.3 if gx >= 0 else -1.3
    gh = clamp(float(goal.get("h", 0.3)) / 2.44, 0, 1.3)
    saved = res == "saved"
    for a in actors.values():                    # Rollen erzwingen: Schütze greift an, Torwart verteidigt
        if a.get("role") == "scorer":
            a["team"] = "att"
        if a.get("role") == "keeper":
            a["team"] = "def"
    # Zeiten aus Laufwegen/Ballwegen
    pts, t_acc = [], 0.0
    prev = None
    for tc in touches:
        x, y = m2p(*tc["at"])
        if prev:
            dist = math.hypot((x - prev[0]) / MX, (y - prev[1]) / MY)
            t_acc += max(0.35, dist / SPEED.get(prev[2], 15))
        pts.append((t_acc, x, y, tc))
        prev = (x, y, tc.get("kind", "pass"))
    last = touches[-1]
    lx, ly = m2p(*last["at"])
    tgx, tgy = 540 + gx * 80, GOAL_Y - 4
    t_goal = t_acc + max(0.35, math.hypot((tgx - lx) / MX, (tgy - ly) / MY) / SPEED.get(last.get("kind", "shot"), 25))
    gu = 0.78
    sc = (gu - 0.06) / max(0.1, t_goal)
    U = lambda tt: 0.06 + tt * sc
    # Ball
    bl = [(0.0, pts[0][1], pts[0][2] + 30 if len(pts) == 1 else pts[0][2], 0.0)]
    for i, (tt, x, y, tc) in enumerate(pts):
        h = 0.45 if tc.get("kind") in ("header",) else 0.25 if tc.get("kind") in ("volley",) else 0.0
        if i > 0:
            pk = pts[i - 1][3].get("kind", "pass")
            ph = pts[i - 1][3].get("height", "low")
            if pk in ("cross", "long_ball", "chip") or ph == "high":
                mt = (pts[i - 1][0] + tt) / 2
                bl.append((U(mt), (pts[i - 1][1] + x) / 2, (pts[i - 1][2] + y) / 2, 1.0))
        bl.append((U(tt), x, y, h))
    lk = last.get("kind", "shot")
    if lk == "chip":
        bl.append((U((pts[-1][0] + t_goal) / 2), (lx + tgx) / 2, (ly + tgy) / 2, 1.1))
    if saved:
        kx, ky = 540 + gx * 70, GOAL_Y + 45
        bl += [(gu, kx, ky, gh * 0.62), (min(1, gu + 0.1), kx + (1 if gx < 0 else -1) * 60, ky + 120, 0.3), (1, kx + (1 if gx < 0 else -1) * 90, ky + 200, 0)]
        gu_eff = 2.0
    elif res == "post":
        px = 540 + gx * 85
        bl += [(gu, px, GOAL_Y, gh * 0.62), (min(1, gu + 0.1), px - gx * 70, GOAL_Y + 110, 0.4), (1, px - gx * 120, GOAL_Y + 190, 0)]
        gu_eff = 2.0
    elif res == "miss":
        mx_ = 540 + gx * 85
        bl += [(gu, mx_, GOAL_Y - 4, gh * 0.62), (1, mx_ + gx * 40, GOAL_Y - 90, gh * 0.4)]
        gu_eff = 2.0
    else:
        bl += [(gu, tgx, tgy, gh * 0.62), (min(1, gu + 0.05), tgx, GOAL_Y - 30, gh * 0.4), (1, tgx, GOAL_Y - 32, 0)]
        gu_eff = gu
    # Spieler: an jeder Ballberührung genau am Ball
    tok = []
    for aid, a in actors.items():
        sx, sy = m2p(*a["start"])
        path = [(0.0, sx, sy)]
        for tt, x, y, tc in pts:
            if tc["by"] == aid:
                path.append((U(tt) - 0.004, x, y + (6 if tc.get("kind") != "header" else 0)))
        for wp in a.get("moves", []):            # optionale Laufwege [x, y, sekunde]
            if len(wp) == 3:
                x, y = m2p(wp[0], wp[1]); path.append((U(float(wp[2])), x, y))
        path.sort(key=lambda q: q[0])
        if a.get("team") == "def" and len(path) == 1:   # Verteidiger rücken zum Ball
            bx, by = pts[min(len(pts) - 1, 1)][1:3]
            path.append((gu, sx + (bx - sx) * 0.3, sy + (by - sy) * 0.3))
        if a.get("role") == "keeper":
            path = [(0.0, 540 + float(a["start"][0]) * MX * 0.6, GOAL_Y + 45)]
            path.append((U(pts[-1][0]), 540 + clamp(lx - 540, -60, 60) * 0.5, GOAL_Y + 45))
            path.append((gu, 540 + gx * (70 if saved else 45), GOAL_Y + 45))
            for tt, x, y, tc in pts:
                if tc["by"] == aid:
                    path.append((U(tt) - 0.004, x, max(GOAL_Y + 20, y)))
            path.sort(key=lambda q: q[0])
        c = KEEPER2 if (a.get("role") == "keeper" and a.get("team") == "def") else KEEPER if a.get("role") == "keeper" else col.get(a.get("team"), col["att"])
        nm = (a.get("name") or "").split()[-1].upper() if a.get("name") else None
        lab = nm if a.get("role") in ("scorer", "assist", "keeper") else None
        tm_ = team(att if a.get("team") == "att" else dfn)
        look = dict(skin=a.get("skin"), hair=a.get("hair"), foot=a.get("foot"),
                    shorts=tm_.get("shorts"), socks=tm_.get("socks"))
        if a.get("role") == "keeper" and tm_.get("keeper"):
            c = tm_["keeper"]
        x = dict(color=c, num=a.get("num", 1 if a.get("role") == "keeper" else ""), path=path, look=look)
        if a.get("role") == "keeper":
            x["keeper"] = True
        if lab:
            x["label"], x["label_u"] = lab, ((0.05, 1) if a.get("role") == "scorer" else (0.0, 0.55) if a.get("role") == "assist" else (gu - 0.15, gu + 0.15))
            if a.get("label_offset"):
                x["label_offset"] = a["label_offset"]
        tok.append(x)
    ev = [(U(tt), [i for i, k in enumerate(actors) if k == tc["by"]][0], "head" if tc.get("kind") == "header" else "kick") for tt, x, y, tc in pts]
    evs = []
    if pl.get("banner"):
        evs.append((0.05, "banner", str(pl["banner"])[:12]))
    if saved:
        evs.append((gu, "save", "GEHALTEN!", 560, 640))
    elif res == "post":
        evs.append((gu, "save", "PFOSTEN!", 560, 640))
    elif res == "miss":
        evs.append((gu, "save", "DANEBEN!", 560, 640))
    return dict(finish=bool(P.get("key")), att_color=col["att"], goal_u=gu_eff, sync=(P.get("goal_word") or "", gu), touch_events=ev,
                score_before=P.get("score_before", ""), score_after=P.get("score_after", ""), minute=P.get("minute", ""),
                tokens=tok, ball=bl, events=evs, goal_text="TOR!", goal_clock=P.get("goal_clock"))


def replay_spec(P):
    try:
        ps = play_spec(P)
        if ps:
            return ps
    except Exception as ex:
        print('Spielzug unbrauchbar, nehme Vorlage:', ex)

    att, dfn = P.get("team", "A"), ("B" if P.get("team", "A") == "A" else "A")
    A, D = team(att)["color"], team(dfn)["color"]
    sc = P.get("scorer", {}); asn = P.get("assist") or {}
    sn, snum = sc.get("name", "").split()[-1].upper() if sc.get("name") else "", sc.get("num", 9)
    an, anum = (asn.get("name", "").split()[-1].upper() if asn.get("name") else None), asn.get("num", 7)
    kname = (P.get("keeper") or "").split()[-1].upper() if P.get("keeper") else None
    pat = P.get("pattern", "long_shot")
    m = P.get("side", "left") == "right"
    D2 = [dict(color=D, num=n, path=mir(pth, m)) for n, pth in
          ((4, [(0, 500, 520), (0.6, 520, 470)]), (5, [(0, 640, 540), (0.6, 610, 480)]), (3, [(0, 430, 600), (0.6, 450, 540)]))]
    K = lambda path: dict(color=KEEPER2, num=1, path=mir(path, m), label=kname, label_u=(0.45, 0.8))
    if pat == "rebound":
        tok = [dict(color=A, num=snum, path=mir([(0, 420, 760), (0.3, 470, 560), (0.55, 520, 420), (1, 525, 410)], m), label=sn, label_u=(0.1, 1)),
               dict(color=D, num=4, path=mir([(0, 600, 620), (0.6, 580, 470)], m)),
               K([(0, 540, 345), (0.3, 520, 345), (0.42, 470, 350), (0.75, 480, 355)])] + D2[1:]
        bl = mir([(0, 430, 740, 0), (0.3, 480, 545, 0), (0.42, 478, 362, 0.1), (0.5, 515, 430, 0.05), (0.55, 522, 425, 0),
                  (0.68, 590, 290, 0.1), (0.73, 592, 268, 0), (1, 592, 266, 0)], m)
        gu, ev = 0.68, [(0.42, "save", "PARIERT …", 560, 640)]
    elif pat == "header_cross":
        tok = [dict(color=A, num=anum, path=mir([(0, 250, 980), (0.3, 215, 690)], m), label=an, label_u=(0.1, 0.5)),
               dict(color=A, num=snum, path=mir([(0, 720, 860), (0.35, 660, 640), (0.58, 565, 430), (1, 560, 420)], m), label=sn, label_u=(0.42, 1)),
               dict(color=D, num=2, path=mir([(0, 340, 600), (0.35, 275, 670)], m)),
               K([(0, 540, 345), (0.45, 500, 345), (0.7, 560, 335), (0.77, 600, 325)])] + D2
        bl = mir([(0, 265, 1000, 0), (0.3, 228, 705, 0), (0.34, 235, 690, 0), (0.47, 370, 540, 0.9), (0.6, 560, 430, 0.3),
                  (0.76, 602, 300, 0.25), (0.82, 605, 268, 0.1), (1, 605, 265, 0)], m)
        gu, ev = 0.76, []
    elif pat == "tap_in":
        tok = [dict(color=A, num=anum, path=mir([(0, 760, 560), (0.3, 840, 330)], m), label=an, label_u=(0.05, 0.45)),
               dict(color=A, num=snum, path=mir([(0, 420, 640), (0.55, 545, 375), (1, 545, 370)], m), label=sn, label_u=(0.4, 1)),
               K([(0, 540, 345), (0.4, 600, 345), (0.62, 560, 330)])] + D2
        bl = mir([(0, 740, 580, 0), (0.3, 830, 340, 0), (0.5, 560, 370, 0.05), (0.62, 545, 290, 0), (1, 545, 285, 0)], m)
        gu, ev = 0.62, []
    elif pat == "free_kick":
        wall = [dict(color=D, num=n, path=[(0, 470 + i * 46, 560), (1, 470 + i * 46, 560)]) for i, n in enumerate((4, 6, 8, 10))]
        tok = [dict(color=A, num=snum, path=mir([(0, 600, 820), (0.35, 575, 720), (1, 575, 715)], m), label=sn, label_u=(0.05, 1)),
               K([(0, 520, 345), (0.5, 520, 345), (0.66, 600, 330)])] + wall
        bl = mir([(0, 560, 700, 0), (0.38, 560, 700, 0), (0.5, 540, 540, 0.9), (0.66, 600, 300, 0.55), (0.72, 602, 270, 0.3), (1, 602, 268, 0)], m)
        gu, ev = 0.66, [(0.1, "banner", "FREISTOSS!")]
    elif pat == "solo_run":
        tok = [dict(color=A, num=snum, path=mir([(0, 300, 1050), (0.2, 380, 880), (0.35, 330, 730), (0.5, 470, 600), (0.62, 560, 470), (1, 560, 460)], m), label=sn, label_u=(0.05, 1)),
               dict(color=D, num=6, path=mir([(0, 420, 860), (0.25, 380, 860)], m)),
               dict(color=D, num=8, path=mir([(0, 300, 700), (0.4, 360, 700)], m)),
               dict(color=D, num=4, path=mir([(0, 520, 560), (0.55, 480, 580)], m)),
               K([(0, 540, 345), (0.55, 545, 360), (0.7, 500, 340)])]
        bl = mir([(0, 315, 1030, 0), (0.2, 395, 862, 0), (0.35, 345, 712, 0), (0.5, 485, 582, 0), (0.62, 572, 452, 0), (0.72, 610, 290, 0.05), (1, 612, 268, 0)], m)
        gu, ev = 0.72, []
    elif pat == "counter":
        tok = [dict(color=A, num=anum, path=mir([(0, 760, 1150), (0.3, 700, 900)], m), label=an, label_u=(0.05, 0.45)),
               dict(color=A, num=snum, path=mir([(0, 380, 1000), (0.45, 450, 650), (0.62, 520, 470), (1, 525, 460)], m), label=sn, label_u=(0.35, 1)),
               dict(color=D, num=5, path=mir([(0, 620, 800), (0.6, 560, 560)], m)), dict(color=D, num=3, path=mir([(0, 300, 700), (0.6, 430, 520)], m)),
               K([(0, 540, 345), (0.6, 530, 370), (0.72, 470, 340)])]
        bl = mir([(0, 770, 1170, 0), (0.3, 712, 918, 0), (0.45, 462, 650, 0.1), (0.62, 532, 452, 0), (0.72, 600, 290, 0.05), (1, 602, 268, 0)], m)
        gu, ev = 0.72, []
    elif pat == "chip":
        tok = [dict(color=A, num=anum, path=mir([(0, 640, 950), (0.3, 640, 880)], m), label=an, label_u=(0.05, 0.4)),
               dict(color=A, num=snum, path=mir([(0, 400, 820), (0.5, 500, 520), (1, 505, 500)], m), label=sn, label_u=(0.3, 1)),
               dict(color=D, num=4, path=mir([(0, 560, 700), (0.6, 520, 600)], m)),
               K([(0, 540, 345), (0.5, 520, 440), (0.75, 515, 450)])]
        bl = mir([(0, 640, 900, 0), (0.3, 640, 860, 0), (0.48, 505, 525, 0.05), (0.52, 505, 520, 0), (0.64, 530, 400, 1.2), (0.78, 545, 290, 0.3), (0.84, 548, 268, 0), (1, 548, 266, 0)], m)
        gu, ev = 0.78, []
    elif pat in ("penalty", "penalty_rebound"):
        tok = [dict(color=A, num=snum, path=[(0, 545, 660), (0.4, 545, 660), (0.5, 545, 560), (0.64, 515, 430), (1, 505, 400)], label=sn, label_u=(0.05, 1)),
               dict(color=D, num=4, path=[(0, 640, 640), (1, 600, 540)]), dict(color=A, num=10, path=[(0, 430, 640), (0.7, 450, 480)]),
               dict(color=KEEPER2, num=1, path=[(0, 540, 345), (0.5, 540, 345), (0.57, 470, 345), (0.75, 480, 350)], label=kname, label_u=(0.45, 0.66))]
        if pat == "penalty":
            bl = [(0, 540, 510, 0), (0.5, 540, 510, 0), (0.6, 625, 300, 0.1), (0.65, 628, 272, 0), (1, 628, 270, 0)]
            tok[-1]["path"] = [(0, 540, 345), (0.5, 540, 345), (0.58, 470, 345)]
            gu, ev = 0.6, [(0.1, "banner", "ELFMETER!")]
        else:
            bl = [(0, 540, 510, 0), (0.5, 540, 510, 0), (0.57, 475, 360, 0.2), (0.64, 505, 420, 0.1), (0.66, 505, 420, 0),
                  (0.74, 495, 300, 0.7), (0.8, 495, 268, 0.5), (1, 495, 266, 0)]
            gu, ev = 0.74, [(0.1, "banner", "ELFMETER!"), (0.57, "save", "GEHALTEN …", 560, 640)]
    elif pat == "save":
        tok = [dict(color=A, num=snum, path=[(0, 600, 640), (0.5, 560, 420), (0.6, 548, 395), (0.68, 565, 400)], label=sn, label_u=(0.4, 1)),
               dict(color=D, num=4, path=[(0, 480, 600), (0.6, 500, 430)]),
               dict(color=KEEPER, num=1, path=[(0, 540, 345), (0.55, 548, 345), (0.75, 548, 340)], label=kname, label_u=(0.55, 1))]
        bl = [(0, 840, 760, 0), (0.38, 820, 575, 0), (0.55, 552, 395, 0.6), (0.62, 548, 368, 0.2), (0.66, 562, 395, 0.05),
              (0.74, 550, 352, 0.4), (0.86, 520, 200, 1.0), (1, 500, 120, 1.3)]
        gu, ev = 2.0, [(0.62, "save", "PARADE!", 430, 620)]
    else:  # long_shot
        tok = [dict(color=A, num=anum, path=mir([(0, 780, 860), (0.3, 720, 780)], m)),
               dict(color=A, num=snum, path=mir([(0, 400, 860), (0.25, 465, 730), (1, 470, 715)], m), label=sn, label_u=(0.18, 1)),
               dict(color=D, num=8, path=mir([(0, 540, 580), (0.45, 505, 620)], m)),
               K([(0, 540, 345), (0.45, 515, 345), (0.6, 560, 335), (0.68, 590, 335)])] + D2
        bl = mir([(0, 750, 840, 0), (0.25, 475, 712, 0.05), (0.38, 482, 695, 0), (0.62, 598, 302, 0.05), (0.68, 600, 270, 0), (1, 600, 268, 0)], m)
        gu, ev = 0.62, []
    for x in tok:
        if not x.get("label"):
            x.pop("label", None)
        if x["color"] in (KEEPER, KEEPER2) and x["num"] == 1:
            x["keeper"] = True
    # Zielecke aus den Quellen (links/rechts aus Sicht des Schützen, oben/unten)
    tg = (P.get("target") or "").lower()
    if gu <= 1 and tg:
        gx = 470 if "left" in tg or "links" in tg else 610 if "right" in tg or "rechts" in tg else 540
        hh = 0.62 if "top" in tg or "oben" in tg else 0.05
        bl = [q if q[0] < gu - 1e-6 else (q[0], gx, q[2], hh if abs(q[0] - gu) < 1e-6 else 0.0) for q in bl]
        for x in tok:
            if x.get("keeper"):
                x["path"] = [(q[0], q[1] if q[0] < gu - 0.1 else lerp(540, gx, 0.55), q[2]) for q in x["path"]]
    return dict(finish=bool(P.get("key")), att_color=A, goal_u=gu, sync=(P.get("goal_word") or sn, gu if gu <= 1 else 0.62), score_before=P.get("score_before", ""),
                score_after=P.get("score_after", ""), minute=P.get("minute", ""), tokens=tok, ball=bl, events=ev,
                goal_text=P.get("goal_text", "TOR!"))


def s_goal_replay(t, d, p, P):
    from episode_istanbul import replay
    import episode_istanbul as ei
    ei.WT = WT
    spec = replay_spec(P)
    out = replay(t, d, p, spec)
    if P.get("schematic"):
        out += txt(540, 1390, "SCHEMATISCHE REKONSTRUKTION", 23, "#fff", 700,
                   extra='opacity="0.8"')
    return out


def s_shootout(t, d, p, P):
    """Elfmeterschießen mit Anlauf, Spannungsmoment und Zeitlupe beim entscheidenden Schuss.
    P: kicks (alle Schüsse in Reihenfolge), from/to (welche davon diese Szene zeigt), decisive (Index, optional)."""
    from episode_istanbul import goal_front
    kicks = P.get("kicks", [])[:14]
    i0, i1 = int(P.get("from", 0)), int(P.get("to", len(kicks)))
    show = list(range(i0, min(i1, len(kicks))))
    dec = P.get("decisive")
    if dec is None and P.get("last_scene", i1 >= len(kicks)) and show:
        dec = show[-1]
    seen, times = {}, []
    for j, i in enumerate(show):
        k = kicks[i]
        key = k.get("name", "").split()[-1] if k.get("name") else ""
        seen[key] = seen.get(key, 0) + 1
        lead = 1.7 if i == dec else 1.0                       # Anlauf + Spannung nach dem Namen
        tk = wt(p, key, 0.6 + j * d / max(1, len(show)), seen[key]) + lead
        if times:
            tk = max(tk, times[-1] + (3.4 if show[j - 1] == dec else 2.4))   # nie gehetzt
        times.append(tk)
    cur = -1
    for j, tk in enumerate(times):
        if t >= tk - (2.2 if show[j] == dec else 1.5):
            cur = j
    done = i0 + sum(1 for j, tk in enumerate(times) if t > tk + (1.3 if show[j] == dec else 0.6))
    out = defs_common(p)
    scene = goal_front(t)
    if cur < 0:
        scene += keeper_front(540 + math.sin(t * 2.0) * 110, 700, 0, t, 22, p, KEEPER, num="")
        top = pop(540, 1250, 0.3, t, otxt(0, 0, "ELFMETERSCHIESSEN", 64, GOLD, sw=10))
        zoom = 1.0
    else:
        i = show[cur]
        k, tk = kicks[i], times[cur]
        slow = i == dec
        fl = 1.1 if slow else 0.5                                  # Flugzeit des Balls
        res = k.get("result", "goal")
        dirn = -1 if i % 3 == 0 else 1
        tx, ty = {"goal": (540 + dirn * 230, 560 + (i % 2) * 180), "saved": (540 + dirn * 180, 620),
                  "over": (600, 300), "post": (160 if dirn < 0 else 920, 600)}.get(res, (700, 600))
        kt = k.get("team", "A")
        kteam = "A" if kt == "B" else "B"
        kcol = T[kteam].get("keeper") or (KEEPER if kt == "B" else KEEPER2)
        # Spannung: Torwart wippt, Kamera fährt langsam ran
        pre = clamp((t - (tk - (2.2 if slow else 1.5))) / (2.2 if slow else 1.5))
        zoom = 1 + (0.14 if slow else 0.07) * ease_in_out(pre) - (0.14 if slow else 0.07) * ease_out((t - tk - fl - 0.4) / 0.6) * (t > tk + fl + 0.4)
        dive = ease_out((t - tk - fl * 0.3) / (fl * 0.8)) if t > tk + fl * 0.3 else 0
        side = (-dirn if res == "goal" else dirn)
        kx = 540 + side * 200 * dive + (math.sin(t * 6) * 25 * (1 - dive) if pre > 0.3 else 0)
        flip = -1 if side > 0 else 1
        scene += (f'<g transform="translate({kx:.0f} 700) scale({flip} 1) translate({-kx:.0f} -700)">'
                  + keeper_front(kx, 700, dive, t, 16 + 14 * pre, p, kcol, num=KEEPER_NUM.get(kteam, ""), mirror=flip) + '</g>')
        u = clamp((t - tk) / fl)
        if res == "saved" and t > tk + fl:
            v = clamp((t - tk - fl) / 0.9)
            bx, by, br = tx - dirn * 300 * v, ty + 380 * v - 250 * math.sin(v * math.pi), 38 + 12 * v
        elif res == "post" and t > tk + fl:
            v = clamp((t - tk - fl) / 0.9)
            bx, by, br = tx - (1 if tx > 540 else -1) * 200 * v, ty + 500 * v, 34 + 10 * v
        else:
            bx, by, br = lerp(540, tx, ease_out(u)), lerp(1180, ty, ease_out(u)), lerp(60, 34, u)
        scene += ball(bx, by, br, t * (250 if slow else 700) * (u > 0), f"{p}k{i}")
        if t > tk + fl:
            lab, c = {"goal": ("TOR", "#2ecc71"), "saved": ("GEHALTEN!", GOLD), "over": ("DRÜBER!", "#e74c3c"),
                      "post": ("PFOSTEN!", "#e74c3c")}.get(res, ("VERSCHOSSEN", "#e74c3c"))
            scene += pop(540, 1010, tk + fl, t, f'<rect x="-250" y="-62" width="500" height="124" rx="34" fill="{c}" stroke="{NAVY}" stroke-width="8"/>'
                         + txt(0, 24, lab, 60, NAVY), 0.45, rot=-4)
        tm = team(kt)
        nm = k.get("name", "").split()[-1].upper() if k.get("name") else ""
        walk = ease_in_out((t - (tk - (2.2 if slow else 1.5))) / (1.8 if slow else 1.2))   # Schütze läuft an
        sy = 1360 - 90 * walk
        top = (f'<g opacity="{1 - smooth((t - tk) / 0.5) * 0.6:.2f}"><circle cx="540" cy="{sy:.0f}" r="70" fill="{tm["color"]}" stroke="#fff" stroke-width="8"/>'
               + txt(540, sy + 22, str(k.get("num", "")), 66, tm["text"]) + '</g>' + otxt(540, sy + 118, nm[:14], 46, "#fff", sw=9))
        if slow and tk - 2.2 < t < tk + fl:
            top += pop(540, 260 + 120, tk - 2.0, t, f'<rect x="-230" y="-40" width="460" height="80" rx="40" fill="#e74c3c"/>'
                       + txt(0, 16, "ENTSCHEIDUNG", 44, "#fff"), 0.4)
            top += txt(980, 330, "ZEITLUPE", 30, "#fff", 800, anchor="end", extra='opacity="0.8"') if t > tk else ""
        if slow and pre > 0:   # dunkler Rand = Spannung
            top += f'<rect width="{W}" height="{H}" fill="url(#{p}vig)" opacity="{0.8*pre*(1-clamp((t-tk-fl)/0.5)):.2f}"/>'
    out += (f'<g transform="translate(540 700) scale({zoom:.3f}) translate(-540 -700)">{scene}</g>' + top)
    out += (f'<rect x="100" y="40" width="880" height="170" rx="30" fill="{NAVY}" filter="url(#{p}sh)"/>'
            + txt(190, 108, team("A")["short"], 34, "#fff", 800) + txt(190, 172, team("B")["short"], 34, "#fff", 800))
    ia = ib = sa = sb = 0
    for k in kicks[:done]:
        ok = k.get("result") == "goal"
        if k.get("team", "A") == "A":
            x, y = 290 + ia * 84, 96; ia += 1; sa += ok
        else:
            x, y = 290 + ib * 84, 160; ib += 1; sb += ok
        if x < 800:
            out += f'<circle cx="{x}" cy="{y}" r="25" fill="{"#2ecc71" if ok else "#e74c3c"}"/>' + txt(x, y + 12, "✓" if ok else "✗", 34, "#fff")
    out += txt(900, 150, f"{sa}:{sb}", 60, GOLD)
    return out + vignette(p)


def s_trophy(t, d, p, P):
    tm = team(P.get("team", "A"))
    return (f'<rect width="{W}" height="{H}" fill="{tm["bg"]}"/><rect width="{W}" height="{H}" fill="#000" opacity="0.3"/>'
            + "".join(f'<polygon points="540,760 {540+1400*math.cos(math.radians(a+t*15)):.0f},{760+1400*math.sin(math.radians(a+t*15)):.0f} '
                      f'{540+1400*math.cos(math.radians(a+8+t*15)):.0f},{760+1400*math.sin(math.radians(a+8+t*15)):.0f}" fill="#fff" opacity="0.06"/>'
                      for a in range(0, 360, 20))
            + confetti(t, 60, (tm["color"], GOLD, "#fff")) + defs_common(p)
            + pop(540, 820, 0.1, t, f'<circle cx="0" cy="-120" r="360" fill="url(#{p}glow)" opacity="0.6"/>' + trophy(p), 0.7)
            + pop(540, 1230, 0.6, t, otxt(0, 0, P.get("title", "")[:14], 110 if len(P.get("title", "")) < 10 else 80, GOLD, sw=14))
            + pop(540, 1340, 0.9, t, otxt(0, 0, P.get("sub", "")[:26], 56, "#fff", sw=9)) + vignette(p))


def s_outro(t, d, p, P):
    by = 470 - abs(math.sin(t * 3.2)) * 170
    l1, l2 = P.get("line1", "")[:16], P.get("line2", "")[:16]
    return (f'<defs><radialGradient id="{p}bg" cx="50%" cy="35%" r="80%"><stop offset="0" stop-color="#1f8a4c"/>'
            f'<stop offset="1" stop-color="#062615"/></radialGradient></defs><rect width="{W}" height="{H}" fill="url(#{p}bg)"/>'
            + f'<ellipse cx="540" cy="570" rx="{90 - abs(math.sin(t*3.2))*40:.0f}" ry="16" fill="#000" opacity="0.3"/>'
            + ball(540, by, 95, t * 100, p + "b")
            + pop(540, 780, 0.2, t, otxt(0, 0, l1, 100 if len(l1) < 13 else 80, "#fff", sw=12)
                  + otxt(0, 112, l2, 100 if len(l2) < 13 else 80, GOLD, sw=12))
            + pop(540, 1110, d * 0.45, t, f'<rect x="-430" y="-70" width="860" height="140" rx="70" fill="#fff"/>'
                  + txt(0, 20, (P.get("question", "Deine Meinung?")[:26] + " 👇"), 50 if len(P.get("question", "")) < 20 else 40, NAVY, 900))
            + pop(540, 1290, d * 0.6, t, txt(0, 0, "@footyinfos", 60, GOLD, 800)))


TYPES = dict(hook=s_hook, matchup=s_matchup, goals_list=s_goals_list, fans=s_fans, goal_replay=s_goal_replay,
             big_stat=s_big_stat, facts=s_facts, shootout=s_shootout, trophy=s_trophy, outro=s_outro)


def _mk(fn, P):
    return lambda t, d, p: fn(t, d, p, P)


SCENES = [_mk(TYPES.get(s["scene"].get("type"), s_facts), s["scene"]) for s in PLAN["segments"]]
# Extra-Zeit nach dem Satz, damit Elfmeter nicht gehetzt wirken
EXTRA = {i: (2.8 if s["scene"].get("to", len(s["scene"].get("kicks", []))) >= len(s["scene"].get("kicks", [])) else 1.6)
         for i, s in enumerate(PLAN["segments"]) if s["scene"].get("type") == "shootout"}
CHEERS = tuple(i for i, s in enumerate(PLAN["segments"]) if s["scene"].get("type") in ("goal_replay", "trophy"))
WIPES = ["circle", "slide", "ball", "slide", "circle", "slide", "ball", "circle", "slide", "ball", "circle", "slide", "circle"]

# Optional holds keep the final score and facts visible before a transition.
EXTRA.update({i: float(s["scene"].get("hold_after", 0)) for i, s in enumerate(PLAN["segments"])
              if s["scene"].get("hold_after")})
