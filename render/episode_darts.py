"""Daily Checkout 180: liest plan.json und baut die Szenen.

Szenentypen: hook, riddle, board, duel, stat, facts, versus, clue, reveal, tf, rank, outro (outro optional mit Kommentar-Abstimmung)
"""
import json, math, os
from gfx import W, H, GOLD, NAVY, clamp, smooth, ease_out, ease_back, ease_in_out, txt, otxt, pop, fade, defs_common, vignette
from dartgfx import board, dart, scoreboard, hit_xy, parse, label, stage_bg, flag_chip, esc, NEON, INK

PLAN = json.load(open(os.environ.get("PLAN", "plan.json"), encoding="utf-8"))
TITLE = PLAN["title"]
HASHTAGS = PLAN.get("hashtags", "")
SOURCES = PLAN.get("sources", [])
SEGMENTS = [(s["text"], s.get("spoken") or None) for s in PLAN["segments"]]
WT = {}
HANDLE = "@dailycheckout180"
RED = "#ff3b5c"


def wt(p, key, default, nth=1):
    i = int(p[1:-1])
    key = (key or "").lower().strip(".,!?:;…")
    if not key:
        return default
    c = 0
    for t0, w in WT.get(i, []):
        if key in w.lower():
            c += 1
            if c == nth:
                return t0
    return default


def fit(s, n):
    s = esc(s)
    return s if len(s) <= n else s[:n - 1] + "…"


def size_for(s, big, small, limit):
    return big if len(str(s)) <= limit else small


def pill(x, y, s, fill=NEON, col=INK, size=40):
    w = len(s) * size * 0.74 + 70
    return (f'<rect x="{x - w/2:.0f}" y="{y - size*0.95:.0f}" width="{w:.0f}" height="{size*1.6:.0f}" rx="{size*0.8:.0f}" fill="{fill}"/>'
            + txt(x, y + size * 0.3, s, size, col, 900, extra='letter-spacing="3"'))


def burst(x, y, t, t0, color=GOLD, n=14):
    u = (t - t0) / 0.7
    if not 0 <= u <= 1:
        return ""
    r0, r1 = 60 + 200 * ease_out(u), 120 + 300 * ease_out(u)
    return "".join(f'<line x1="{x + r0*math.cos(a):.0f}" y1="{y + r0*math.sin(a):.0f}" x2="{x + r1*math.cos(a):.0f}" '
                   f'y2="{y + r1*math.sin(a):.0f}" stroke="{color}" stroke-width="14" stroke-linecap="round" opacity="{1-u:.2f}"/>'
                   for a in (2 * math.pi * k / n for k in range(n)))


def throw(cx, cy, size, seg, t, t_hit, k):
    """Dart fliegt von unten ins Feld; landet bei t_hit."""
    hx, hy = hit_xy(seg, cx, cy, size, jitter=((k * 7) % 5 - 2) / 2)
    fl = 0.3
    if t < t_hit - fl:
        return ""
    u = clamp((t - (t_hit - fl)) / fl)
    e = u * u
    x = 540 + (hx - 540) * e + 260 * (1 - e) * (1 if k % 2 else -1)
    y = 2100 + (hy - 2100) * e
    sc = 2.6 - 1.6 * e
    wob = math.sin((t - t_hit) * 40) * 6 * clamp(1 - (t - t_hit) / 0.35) if t > t_hit else 0
    return dart(x, y, sc * size / 260, ang=-35 + wob)


# ---------------- Szenen ----------------
def s_hook(t, d, p, P):
    big = str(P.get("big", ""))
    rk = wt(p, P.get("reveal_word", ""), d * 0.45) - 0.15
    punch = 1 + 0.35 * (1 - ease_out(t / 0.35))
    shake = math.sin(t * 55) * 12 * clamp(1 - t / 0.5)
    out = stage_bg(p, t, "#3a0d22")
    out += f'<g opacity="0.22">{board(540, 930, 520, rot=t * 6, numbers=False)}</g>'
    if P.get("top"):
        out += pill(540, 360, fit(P["top"].upper(), 22), RED, "#fff", 42)
    bs = size_for(big, 260, 170, 4) if len(big) <= 7 else 120
    out += (f'<g transform="translate({540 + shake:.1f} 900) scale({punch:.3f})">'
            + otxt(0, bs * 0.35, esc(big), bs, "#fff", sw=22) + '</g>')
    if P.get("line") and t > rk:
        ln = fit(P["line"], 26)
        out += pop(540, 1230, rk, t, otxt(0, 0, ln, 76 if len(ln) <= 18 else 58, NEON, sw=14), 0.45)
    return defs_common(p) + out + vignette(p)


def s_riddle(t, d, p, P):
    score = P.get("score", 121)
    secs = int(P.get("seconds", 3))
    t0 = wt(p, P.get("cue_word", ""), 0.6)
    out = stage_bg(p, t, "#0f2433")
    out += scoreboard(540, 300, score, "LEFT", -9, t)
    out += board(540, 900, 330, rot=0)
    if t >= t0:
        el = t - t0
        n = secs - int(el)
        if n > 0:
            frac = el % 1
            r = 150
            out += (f'<circle cx="540" cy="900" r="{r+40}" fill="{INK}" opacity="0.82"/>'
                    f'<circle cx="540" cy="900" r="{r}" fill="none" stroke="#ffffff22" stroke-width="22"/>'
                    f'<circle cx="540" cy="900" r="{r}" fill="none" stroke="{NEON}" stroke-width="22" stroke-linecap="round" '
                    f'stroke-dasharray="{2*math.pi*r*(1-frac):.0f} 2000" transform="rotate(-90 540 900)"/>'
                    f'<g transform="translate(540 900) scale({1 + 0.25*(1-ease_out(frac/0.3)):.3f})">'
                    + txt(0, 70, str(n), 200, "#fff", 900) + '</g>')
        else:
            out += pop(540, 900, t0 + secs, t, pill(0, 0, "SOLUTION", GOLD, INK, 64), 0.4)
    return defs_common(p) + out + vignette(p)


def s_board(t, d, p, P):
    darts = P.get("darts", [])[:3]
    cues = P.get("cues", []) or []
    start = P.get("score_from")
    cx, cy, size = 540, 930, 330
    times, seen = [], {}
    for i, sg in enumerate(darts):
        dflt = 0.5 + i * max(0.55, (d * 0.7 - 0.5) / max(1, len(darts)))
        cue = str(cues[i]) if i < len(cues) else ""
        seen[cue] = seen.get(cue, 0) + 1
        times.append(wt(p, cue, dflt, seen[cue]) + 0.05)
    # Monotonie sichern
    for i in range(1, len(times)):
        times[i] = max(times[i], times[i - 1] + 0.45)
    landed = [i for i, ti in enumerate(times) if t >= ti]
    hl = [darts[i] for i in landed]
    last = times[landed[-1]] if landed else -9
    glow = clamp((t - last) / 0.15) if landed else 0
    out = stage_bg(p, t, "#14213a")
    zoom = 1 + 0.06 * smooth(t / max(0.1, d))
    body = board(cx, cy, size, hl=hl, glow=max(glow, 0.6 if len(landed) > 1 else 0))
    for i, sg in enumerate(darts):
        body += throw(cx, cy, size, sg, t, times[i], i)
    out += f'<g transform="translate(540 930) scale({zoom:.3f}) translate(-540 -930)">{body}</g>'
    pts = sum(parse(darts[i])[2] for i in landed)
    if start is not None:
        out += scoreboard(540, 270, max(0, int(start) - pts), "LEFT", last, t)
    else:
        out += scoreboard(540, 270, pts, "POINTS", last, t)
    # Chips mit geworfenen Feldern
    n = len(darts)
    for i, sg in enumerate(darts):
        x = 540 + (i - (n - 1) / 2) * 260
        out += pop(x, 1390, times[i], t, f'<rect x="-115" y="-58" width="230" height="116" rx="28" fill="{INK}" stroke="{NEON}" stroke-width="5"/>'
                   + txt(0, 22, label(sg), 64, "#fff", 900), 0.35)
    done = landed and len(landed) == n
    end = P.get("end_text") or ("CHECK!" if start is not None and int(start) - pts == 0 else ("180!" if pts == 180 else ""))
    if done and end:
        out += burst(540, 930, t, last + 0.05, NEON)
        out += pop(540, 930, last + 0.1, t, otxt(0, 50, esc(end), 170, NEON, sw=22), 0.5, rot=-6)
    return defs_common(p) + out + vignette(p)


def s_duel(t, d, p, P):
    p1, p2 = P.get("p1", {}), P.get("p2", {})
    try:
        s1, s2 = [int(x) for x in str(P.get("score", "0:0")).replace(" ", "").split(":")]
    except ValueError:
        s1 = s2 = 0
    win = str(P.get("winner", "1" if s1 >= s2 else "2"))
    ta, tb = d * 0.12, max(d * 0.12 + 0.6, wt(p, P.get("result_word", ""), d * 0.68))
    u = clamp((t - ta) / max(0.1, tb - ta))
    c1, c2 = int(round(s1 * u)), int(round(s2 * u))
    out = stage_bg(p, t, "#1c1238")
    if P.get("label"):
        out += pop(540, 250, 0.0, t, pill(0, 0, fit(P["label"].upper(), 24), NEON, INK, 40), 0.4)

    def card(y, pl, sc, me, from_left, t0):
        a = ease_out((t - t0) / 0.45)
        dx = (1 - a) * (-1100 if from_left else 1100)
        done = t > tb + 0.1
        won = done and win == me
        lost = done and win != me
        border = NEON if won else ("#ffffff33" if lost else "#ffffff55")
        nm = fit(pl.get("name", ""), 20)
        g = (f'<g transform="translate({dx:.0f} {y})" opacity="{0.45 if lost else 1}">'
             f'<rect x="60" y="-125" width="960" height="250" rx="40" fill="#0b0f19" stroke="{border}" stroke-width="{10 if won else 4}"/>'
             + txt(110, -20, nm, 64 if len(nm) <= 14 else 50, "#fff", 900, anchor="start")
             + (flag_chip(170, 60, pl.get("country", "")) if pl.get("country") else "")
             + (txt(250, 72, f'AVG {esc(pl.get("avg"))}', 38, "#c9cfda", 700, anchor="start") if pl.get("avg") else "")
             + f'<rect x="790" y="-95" width="190" height="190" rx="30" fill="{NEON if won else "#1d2433"}"/>'
             + txt(885, 50, str(sc), 140, INK if won else "#ffd23f", 900) + '</g>')
        if won:
            g += pop(860, y - 150, tb + 0.2, t, pill(0, 0, "WIN", GOLD, INK, 40), 0.4)
        return g
    out += card(620, p1, c1, "1", True, 0.0)
    out += card(1160, p2, c2, "2", False, 0.15)
    out += pop(540, 890, 0.3, t, f'<circle r="78" fill="{RED}"/>' + txt(0, 22, "VS", 64, "#fff", 900), 0.4)
    if P.get("decider") and ta < t < tb + 1.2:
        k = 0.5 + 0.5 * math.sin(t * 12)
        out += f'<g opacity="{0.6 + 0.4*k:.2f}">' + pill(540, 1400, "DECIDING SET", RED, "#fff", 44) + '</g>'
    return defs_common(p) + out + vignette(p)


def _num(s):
    try:
        return float(str(s).replace(",", "."))
    except ValueError:
        return None


def s_stat(t, d, p, P):
    big = str(P.get("big", ""))
    v = _num(big)
    u = ease_out((t - 0.15) / 0.9)
    if v is not None:
        dec = len(big.replace(",", ".").split(".")[1]) if "." in big.replace(",", ".") else 0
        shown = f"{v*u:.{dec}f}"if dec else str(int(round(v * u)))
    else:
        shown = esc(big)
    out = stage_bg(p, t, "#2a1036")
    out += f'<g opacity="0.18">{board(540, 900, 560, rot=-t * 5, numbers=False)}</g>'
    if P.get("top"):
        out += pop(540, 520, 0.0, t, pill(0, 0, fit(P["top"].upper(), 22), NEON, INK, 40), 0.4)
    out += pop(540, 900, 0.05, t, otxt(0, 80, shown, size_for(big, 260, 180, 4) if len(big) <= 6 else 130, GOLD, sw=20), 0.45)
    if P.get("small"):
        out += fade(0.6, t, otxt(540, 1140, fit(P["small"], 26), 60, "#fff", sw=12))
    return defs_common(p) + out + vignette(p)


def s_facts(t, d, p, P):
    items = P.get("items", [])[:3]
    out = stage_bg(p, t, "#12243d")
    out += pop(540, 330, 0.0, t, pill(0, 0, fit(P.get("title", "FACTS").upper(), 20), NEON, INK, 44), 0.4)
    n = max(1, len(items))
    for i, it in enumerate(items):
        t0 = wt(p, it.get("cue", ""), 0.3 + i * d * 0.75 / n) - 0.1
        y = 560 + i * 300
        out += fade(t0, t, f'<g transform="translate(0 {y})"><rect x="70" y="-110" width="940" height="230" rx="36" fill="#0b0f19" '
                    f'stroke="#ffffff33" stroke-width="3"/>'
                    + txt(540, 10, fit(it.get("big", ""), 16), 90, GOLD, 900)
                    + txt(540, 80, fit(it.get("sub", ""), 34), 40, "#e6e9f0", 700) + '</g>', 0.4, 40)
    return defs_common(p) + out + vignette(p)


def s_versus(t, d, p, P):
    """Zwei Spieler, 2–4 Werte nebeneinander; Balken wachsen von der Mitte, der größere Wert leuchtet."""
    p1, p2 = P.get("p1", {}), P.get("p2", {})
    rows = (P.get("rows") or [])[:4]
    out = stage_bg(p, t, "#1c1238")
    out += pop(540, 230, 0.0, t, pill(0, 0, fit(P.get("title", "HEAD TO HEAD").upper(), 22), NEON, INK, 40), 0.4)

    def head(x, pl, from_left):
        a = ease_out(t / 0.45)
        dx = (1 - a) * (-700 if from_left else 700)
        nm = (pl.get("name") or "").split()
        last = fit(nm[-1] if nm else "", 12)
        first = fit(" ".join(nm[:-1]), 18)
        g = f'<g transform="translate({x + dx:.0f} 420)">'
        g += txt(0, -40, first, 40, "#c9cfda", 700) + txt(0, 40, last, 72 if len(last) <= 7 else 54, "#fff", 900)
        if pl.get("country"):
            g += flag_chip(0, 110, pl.get("country"))
        return g + '</g>'
    out += head(250, p1, True) + head(830, p2, False)
    out += pop(540, 440, 0.3, t, f'<circle r="70" fill="{RED}"/>' + txt(0, 20, "VS", 58, "#fff", 900), 0.4)
    n = max(1, len(rows))
    gap = min(250, 820 / n)
    for i, r in enumerate(rows):
        t0 = wt(p, r.get("cue", ""), 0.5 + i * d * 0.7 / n) - 0.1
        if t < t0:
            continue
        y = 720 + i * gap
        v1, v2 = _num(r.get("v1")), _num(r.get("v2"))
        hi = max(v1 or 0, v2 or 0) or 1
        u = ease_out((t - t0) / 0.7)
        w1 = 320 * u * (v1 or 0) / hi if v1 is not None else 0
        w2 = 320 * u * (v2 or 0) / hi if v2 is not None else 0
        c1 = NEON if v1 is not None and v2 is not None and v1 > v2 else "#5b6478"
        c2 = NEON if v1 is not None and v2 is not None and v2 > v1 else "#5b6478"
        g = fade(t0, t, txt(540, y - 50, fit(str(r.get("label", "")).upper(), 18), 38, "#e6e9f0", 800), 0.3, 20)
        g += f'<rect x="{530 - w1:.0f}" y="{y - 20}" width="{w1:.0f}" height="70" rx="16" fill="{c1}"/>'
        g += f'<rect x="550" y="{y - 20}" width="{w2:.0f}" height="70" rx="16" fill="{c2}"/>'
        if u > 0.6:
            g += txt(200, y + 36, fit(str(r.get("v1", "")), 7), 56, "#fff", 900, anchor="end", extra='stroke="#000" stroke-width="10" paint-order="stroke" stroke-linejoin="round"')
            g += txt(880, y + 36, fit(str(r.get("v2", "")), 7), 56, "#fff", 900, anchor="start", extra='stroke="#000" stroke-width="10" paint-order="stroke" stroke-linejoin="round"')
        out += g
    return defs_common(p) + out + vignette(p)


def wrap(s, n):
    words, lines, cur = str(s).split(), [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > n:
            lines.append(cur); cur = w
        else:
            cur = (cur + " " + w).strip()
    return lines + ([cur] if cur else [])


def timer(t, d, secs, cx=540, cy=1300, r=110):
    """3-2-1-Ring in den letzten `secs` Sekunden der Szene."""
    t0 = d - secs - 0.2
    if t < t0:
        return ""
    el = t - t0
    n = secs - int(el)
    if n <= 0:
        return ""
    frac = el % 1
    return (f'<circle cx="{cx}" cy="{cy}" r="{r+30}" fill="{INK}" opacity="0.9"/>'
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#ffffff22" stroke-width="18"/>'
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{NEON}" stroke-width="18" stroke-linecap="round" '
            f'stroke-dasharray="{2*math.pi*r*(1-frac):.0f} 2000" transform="rotate(-90 {cx} {cy})"/>'
            f'<g transform="translate({cx} {cy}) scale({1 + 0.25*(1-ease_out(frac/0.3)):.3f})">' + txt(0, 52, str(n), 150, "#fff", 900) + '</g>')


def card_text(y, s, t, t0, n=22, size=60, col="#fff"):
    lines = wrap(s, n)[:4]
    h = 110 + 78 * len(lines)
    g = f'<rect x="70" y="{y - h/2:.0f}" width="940" height="{h}" rx="40" fill="#0b0f19" stroke="#ffffff33" stroke-width="3"/>'
    for i, ln in enumerate(lines):
        g += txt(540, y - (len(lines) - 1) * 39 + i * 78 + 20, esc(ln), size, col, 800)
    return fade(t0, t, g, 0.4, 30)


def s_clue(t, d, p, P):
    n = int(P.get("n", 1) or 1)
    out = stage_bg(p, t, "#14213a")
    out += pop(540, 260, 0.0, t, pill(0, 0, f"CLUE {n}/3", NEON, INK, 46), 0.4)
    # Silhouette mit Fragezeichen
    k = 0.5 + 0.5 * math.sin(t * 3)
    out += (f'<g opacity="{0.75 + 0.25*k:.2f}"><circle cx="540" cy="520" r="95" fill="#2b3550"/>'
            f'<path d="M380 760 Q380 640 540 640 Q700 640 700 760 Z" fill="#2b3550"/></g>')
    out += pop(540, 560, 0.15, t, otxt(0, 50, "?", 190, GOLD, sw=16), 0.4)
    out += card_text(960, P.get("clue", ""), t, 0.25, 22, 58)
    if P.get("countdown"):
        out += timer(t, d, 3, 540, 1330)
    return defs_common(p) + out + vignette(p)


def s_reveal(t, d, p, P):
    out = stage_bg(p, t, "#3a0d22")
    out += f'<g opacity="0.25">{board(540, 820, 520, rot=t * 15, numbers=False)}</g>'
    out += burst(540, 760, t, 0.1, NEON, 18)
    nm = (P.get("name") or "").split()
    first, last = esc(" ".join(nm[:-1])), esc(nm[-1] if nm else "")
    out += pop(540, 640, 0.1, t, txt(0, 0, first, 64, "#fff", 800), 0.4)
    out += pop(540, 790, 0.2, t, otxt(0, 50, last.upper(), 150 if len(last) <= 7 else 110, NEON, sw=18), 0.5, rot=-4)
    if P.get("country"):
        out += fade(0.5, t, flag_chip(540, 940, P["country"], 140))
    if P.get("line"):
        out += fade(0.7, t, otxt(540, 1110, fit(P["line"], 26), 58, "#fff", sw=12))
    return defs_common(p) + out + vignette(p)


def s_tf(t, d, p, P):
    rev = bool(P.get("reveal"))
    ans = str(P.get("answer")).lower() == "true"
    out = stage_bg(p, t, "#12243d" if not rev else ("#0f3326" if ans else "#3a0d1a"))
    out += pop(540, 260, 0.0, t, pill(0, 0, "TRUE OR FALSE?", GOLD, INK, 44), 0.4)
    out += card_text(640, P.get("statement", ""), t, 0.1, 24, 54)
    if not rev:
        for i, (lab, col) in enumerate((("TRUE", NEON), ("FALSE", RED))):
            x = 300 + i * 480
            out += pop(x, 1020, 0.4 + i * 0.15, t, f'<rect x="-200" y="-75" width="400" height="150" rx="40" fill="{col}"/>'
                       + txt(0, 25, lab, 72, INK if i == 0 else "#fff", 900), 0.4)
        out += timer(t, d, 3, 540, 1330)
    else:
        lab, col = ("TRUE", NEON) if ans else ("FALSE", RED)
        out += burst(540, 1030, t, 0.2, col)
        out += pop(540, 1030, 0.15, t, f'<rect x="-280" y="-100" width="560" height="200" rx="30" fill="none" stroke="{col}" stroke-width="16"/>'
                   + txt(0, 40, lab, 120, col, 900), 0.45, rot=-8)
        if P.get("fact"):
            out += fade(0.6, t, otxt(540, 1300, fit(P["fact"], 30), 50, "#fff", sw=12))
    return defs_common(p) + out + vignette(p)


def s_rank(t, d, p, P):
    n = int(P.get("n", 1) or 1)
    col = {1: GOLD, 2: "#d9dee8", 3: "#d08a4a"}.get(n, NEON)
    out = stage_bg(p, t, "#2a1036")
    out += f'<g opacity="0.15">{board(540, 900, 560, rot=t * 8, numbers=False)}</g>'
    out += pop(540, 230, 0.0, t, pill(0, 0, "TOP 3", NEON, INK, 44), 0.4)
    out += pop(540, 560, 0.05, t, f'<circle r="190" fill="{col}"/><circle r="160" fill="none" stroke="{INK}" stroke-width="6" opacity="0.4"/>'
               + txt(0, 85, f"#{n}", 230, INK, 900), 0.5)
    if P.get("big"):
        out += pop(540, 930, 0.35, t, otxt(0, 45, fit(P["big"], 14), 130 if len(str(P["big"])) <= 6 else 90, col, sw=18), 0.45)
    if P.get("title"):
        out += fade(0.55, t, otxt(540, 1110, fit(P["title"], 26), 62, "#fff", sw=12))
    if P.get("sub"):
        out += fade(0.75, t, txt(540, 1200, fit(P["sub"], 34), 42, "#c9cfda", 700))
    return defs_common(p) + out + vignette(p)


def s_outro(t, d, p, P):
    q = fit(P.get("question", "Your pick?"), 28)
    opts = [str(o) for o in (P.get("options") or [])][:2]
    if len(opts) == 2:
        out = stage_bg(p, t, "#3a0d22")
        out += f'<g opacity="0.2">{board(540, 900, 520, rot=t * 20, numbers=False)}</g>'
        out += pop(540, 400, 0.05, t, f'<rect x="-480" y="-90" width="960" height="180" rx="90" fill="#fff"/>'
                   + txt(0, 22, q, 60 if len(q) <= 18 else 46, INK, 900), 0.45)
        for i, o in enumerate(opts):
            y = 680 + i * 270
            pulse = 1 + 0.04 * math.sin(t * 6 + i * math.pi)
            col = NEON if i == 0 else GOLD
            out += pop(540, y, 0.35 + i * 0.25, t,
                       f'<g transform="scale({pulse:.3f})"><rect x="-430" y="-110" width="860" height="220" rx="44" fill="{INK}" stroke="{col}" stroke-width="8"/>'
                       f'<circle cx="-300" cy="0" r="80" fill="{col}"/>' + txt(-300, 38, str(i + 1), 110, INK, 900)
                       + txt(70, 26, fit(o, 16), 76 if len(o) <= 10 else 56, "#fff", 900) + '</g>', 0.4)
        out += pop(540, 1210, 0.9, t, pill(0, 0, "VOTE: COMMENT 1 OR 2", RED, "#fff", 42), 0.45)
        out += fade(1.1, t, txt(540, 1330, HANDLE, 50, NEON, 800))
        return defs_common(p) + out + vignette(p)
    out = stage_bg(p, t, "#3a0d22")
    out += f'<g opacity="0.35">{board(540, 760, 300, rot=t * 40, numbers=False)}</g>'
    out += pop(540, 760, 0.05, t, f'<circle r="120" fill="{NEON}"/>' + txt(0, 34, "180", 92, INK, 900), 0.5)
    out += pop(540, 1150, 0.25, t, f'<rect x="-470" y="-80" width="940" height="160" rx="80" fill="#fff"/>'
               + txt(0, 20, q + " 👇", 54 if len(q) <= 20 else 42, INK, 900), 0.45)
    out += pop(540, 1360, 0.5, t, txt(0, 0, HANDLE, 62, NEON, 800) + txt(0, 70, "A daily dose of darts 🎯", 42, "#fff", 700), 0.45)
    return defs_common(p) + out + vignette(p)


TYPES = dict(hook=s_hook, riddle=s_riddle, board=s_board, duel=s_duel, stat=s_stat, facts=s_facts, versus=s_versus, clue=s_clue, reveal=s_reveal, tf=s_tf, rank=s_rank, outro=s_outro)


def _mk(fn, P):
    return lambda t, d, p: fn(t, d, p, P)


SCENES = [_mk(TYPES.get(s["scene"].get("type"), s_facts), s["scene"]) for s in PLAN["segments"]]
# Countdown-Zeit beim Rätsel, Nachklingen nach dem letzten Dart
EXTRA = {}
for i, s in enumerate(PLAN["segments"]):
    sc = s["scene"]
    if sc.get("type") == "riddle":
        EXTRA[i] = max(0.0, int(sc.get("seconds", 3)) - 0.6)
    if sc.get("type") == "board":
        EXTRA[i] = 0.9
    if sc.get("type") == "duel":
        EXTRA[i] = 0.6
    if sc.get("type") == "versus":
        EXTRA[i] = 0.8
    if (sc.get("type") == "clue" and sc.get("countdown")) or (sc.get("type") == "tf" and not sc.get("reveal")):
        EXTRA[i] = 3.2   # Ratezeit mit 3-2-1-Timer
    if sc.get("type") in ("reveal", "rank") or (sc.get("type") == "tf" and sc.get("reveal")):
        EXTRA[i] = 0.5
    if sc.get("type") == "outro" and sc.get("options"):
        EXTRA[i] = 1.2   # Abstimmung etwas länger stehen lassen
# Jubel direkt nach Checkout/180 und bei Sieg
CHEERS = tuple(i + 1 for i, s in enumerate(PLAN["segments"]) if s["scene"].get("type") == "board" and i + 1 < len(PLAN["segments"]))
CHEERS += tuple(i for i, s in enumerate(PLAN["segments"]) if s["scene"].get("type") == "reveal")
WIPES = ["slide", "circle"]
CROWD = 0.0   # kein Hintergrund-Rauschen, nur die Stimme
