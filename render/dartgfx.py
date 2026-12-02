"""Zeichen-Bausteine (SVG) für Daily Checkout 180: Dartboard, Darts, Scoreboard."""
import math
from gfx import W, H, FONT, GOLD, clamp, ease_out, ease_back, txt, otxt

ORDER = [20, 1, 18, 4, 13, 6, 10, 15, 2, 17, 3, 19, 7, 16, 8, 11, 14, 9, 12, 5]
BLACK, CREAM, BRED, BGREEN = "#161616", "#f1dfb8", "#d6262f", "#14894a"
NEON = "#39ff88"          # Kanal-Akzent
INK = "#0b0f19"           # Hintergrund
R_BULL, R_OBULL, R_T1, R_T2, R_D1, R_D2 = 6.35, 15.9, 99, 107, 162, 170


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _ang(i):
    return -90 + i * 18


def _sector(cx, cy, r0, r1, a0, a1, fill, k):
    a0, a1 = math.radians(a0), math.radians(a1)
    p = [(cx + r * math.cos(a), cy + r * math.sin(a)) for r, a in ((r1, a0), (r1, a1), (r0, a1), (r0, a0))]
    return (f'<path d="M{p[0][0]:.1f} {p[0][1]:.1f} A{r1*k:.1f} {r1*k:.1f} 0 0 1 {p[1][0]:.1f} {p[1][1]:.1f} '
            f'L{p[2][0]:.1f} {p[2][1]:.1f} A{r0*k:.1f} {r0*k:.1f} 0 0 0 {p[3][0]:.1f} {p[3][1]:.1f}Z" fill="{fill}"/>')


def parse(seg):
    """'T20' / 'D16' / 'S5' / '20' / 'BULL' / '25' -> (art, zahl, punkte)"""
    s = str(seg).upper().replace(" ", "")
    if s in ("BULL", "DB", "D25", "BULLSEYE", "50"):
        return "B", 50, 50
    if s in ("25", "SB", "S25", "OUTERBULL"):
        return "O", 25, 25
    k = s[0] if s[0] in "TDS" else "S"
    n = int(s.lstrip("TDS"))
    return k, n, n * {"T": 3, "D": 2, "S": 1}[k]


def label(seg):
    k, n, _ = parse(seg)
    if k in ("B", "O"):
        return "BULL" if k == "B" else "25"
    return ("" if k == "S" else k) + str(n)


def hit_xy(seg, cx, cy, size, jitter=0.0):
    """Trefferpunkt eines Feldes. size = Radius des Doppelrings in px."""
    k, n, _ = parse(seg)
    sc = size / R_D2
    if k == "B":
        return cx + 2 * sc, cy - 1 * sc
    if k == "O":
        return cx + 11 * sc, cy - 4 * sc
    i = ORDER.index(n)
    r = {"T": 103, "D": 166, "S": 135}[k]
    a = math.radians(_ang(i) + jitter * 4)
    return cx + r * sc * math.cos(a), cy + r * sc * math.sin(a)


def board(cx, cy, size, rot=0.0, hl=(), glow=0.0, numbers=True, uid="bd"):
    """Dartboard; size = Radius Doppelring (px). hl = Liste Felder ('T20'), die aufleuchten."""
    k = size / R_D2
    s = [f'<g transform="rotate({rot:.2f} {cx:.1f} {cy:.1f})">',
         f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{size*1.28:.1f}" fill="#111"/>',
         f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{size*1.28:.1f}" fill="none" stroke="#3a3a3a" stroke-width="{size*0.03:.1f}"/>']
    hls = {parse(h)[:2] for h in hl}
    for i, n in enumerate(ORDER):
        a0, a1 = _ang(i) - 9, _ang(i) + 9
        single = BLACK if i % 2 == 0 else CREAM
        ring = BRED if i % 2 == 0 else BGREEN
        for r0, r1, col, kind in ((R_OBULL, R_T1, single, "S"), (R_T1, R_T2, ring, "T"),
                                  (R_T2, R_D1, single, "S"), (R_D1, R_D2, ring, "D")):
            on = (kind, n) in hls
            s.append(_sector(cx, cy, r0 * k, r1 * k, a0, a1, "#fff6a8" if on and glow > 0.5 else col, 1))
            if on and 0 < glow <= 0.5:
                s.append(_sector(cx, cy, r0 * k, r1 * k, a0, a1, "#fff6a8", 1).replace("/>", f' opacity="{glow*2:.2f}"/>'))
    # Draht
    wire = f'stroke="#bfc4cc" stroke-width="{max(1.2, size*0.006):.1f}" fill="none" opacity="0.9"'
    for r in (R_OBULL, R_T1, R_T2, R_D1, R_D2):
        s.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r*k:.1f}" {wire}/>')
    for i in range(20):
        a = math.radians(_ang(i) - 9)
        s.append(f'<line x1="{cx + R_OBULL*k*math.cos(a):.1f}" y1="{cy + R_OBULL*k*math.sin(a):.1f}" '
                 f'x2="{cx + R_D2*k*math.cos(a):.1f}" y2="{cy + R_D2*k*math.sin(a):.1f}" {wire}/>')
    bon = ("B", 50) in hls and glow > 0.5
    oon = ("O", 25) in hls and glow > 0.5
    wire2 = wire.replace('fill="none"', "")
    ofill = "#fff6a8" if oon else BGREEN
    s.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{R_OBULL*k:.1f}" fill="{ofill}" {wire2}/>')
    s.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{R_BULL*k:.1f}" fill="{"#fff6a8" if bon else BRED}"/>')
    if numbers:
        for i, n in enumerate(ORDER):
            a = math.radians(_ang(i))
            x, y = cx + size * 1.14 * math.cos(a), cy + size * 1.14 * math.sin(a)
            s.append(f'<text x="{x:.1f}" y="{y + size*0.045:.1f}" font-family="{FONT}" font-weight="800" font-size="{size*0.13:.1f}" '
                     f'fill="#f4f4f4" text-anchor="middle">{n}</text>')
    s.append('</g>')
    return "".join(s)


def dart(x, y, scale=1.0, flight=NEON, ang=-35, blur=0.0):
    """Dart, Spitze bei (x, y), schräg nach rechts unten zum Betrachter."""
    a = ang
    s = scale
    return (f'<g transform="translate({x:.1f} {y:.1f}) rotate({a}) scale({s:.3f})">'
            f'<ellipse cx="4" cy="8" rx="10" ry="4" fill="#000" opacity="0.35"/>'
            f'<line x1="0" y1="0" x2="0" y2="38" stroke="#d9dde3" stroke-width="5" stroke-linecap="round"/>'
            f'<rect x="-9" y="36" width="18" height="70" rx="7" fill="#9aa3ad"/>'
            + "".join(f'<rect x="-9" y="{44 + j*12}" width="18" height="4" fill="#5b636d"/>' for j in range(5))
            + f'<rect x="-4" y="104" width="8" height="46" fill="#2b2f36"/>'
            f'<path d="M0 140 L-30 205 L-4 190 Z M0 140 L30 205 L4 190 Z" fill="{flight}" stroke="#000" stroke-width="3"/>'
            f'<path d="M0 140 L0 210" stroke="{flight}" stroke-width="8"/></g>')


def scoreboard(x, y, score, name="REST", t_flash=-9, t=0.0, w=420):
    """Klassisches Darts-Scoreboard (schwarz, gelbe Ziffern)."""
    k = clamp(1 - (t - t_flash) / 0.45) if t >= t_flash else 0
    sc = 1 + 0.3 * k
    return (f'<g transform="translate({x:.1f} {y:.1f})">'
            f'<rect x="{-w/2}" y="-95" width="{w}" height="190" rx="26" fill="#05070c" stroke="{NEON}" stroke-width="6"/>'
            + txt(0, -52, name, 30, "#9aa3ad", 800, extra='letter-spacing="8"')
            + f'<g transform="translate(0 72) scale({sc:.2f})">' + txt(0, 0, str(score), 108, "#ffd23f", 900) + '</g></g>')


def flag_chip(x, y, code, w=110):
    return (f'<rect x="{x - w/2:.0f}" y="{y-26:.0f}" width="{w}" height="52" rx="12" fill="#ffffff22" stroke="#ffffff66" stroke-width="2"/>'
            + txt(x, y + 12, esc(code.upper()[:3]), 32, "#fff", 800))


def spot(cx, cy, r, color="#ffffff", a=0.12):
    return (f'<radialGradient id="sp{int(cx)}{int(cy)}"><stop offset="0" stop-color="{color}" stop-opacity="{a}"/>'
            f'<stop offset="1" stop-color="{color}" stop-opacity="0"/></radialGradient>'
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="url(#sp{int(cx)}{int(cy)})"/>')


def stage_bg(p, t, tint="#1b0f2e"):
    """Bühne/Ally-Pally-Stimmung: dunkler Verlauf, Lichtkegel, Publikumspunkte."""
    beams = "".join(
        f'<polygon points="{x},0 {x - 260 + 120*math.sin(t*0.8 + x):.0f},{H} {x + 260 + 120*math.sin(t*0.8 + x):.0f},{H}" '
        f'fill="#ffffff" opacity="0.035"/>' for x in (180, 540, 900))
    crowd = "".join(f'<circle cx="{(i*37) % 1120 - 20}" cy="{1500 + (i*53) % 300 + math.sin(t*4 + i)*4:.0f}" r="{16 + i % 7}" '
                    f'fill="{["#2a1f45", "#3a2a5c", "#1f2a4a"][i % 3]}"/>' for i in range(70))
    return (f'<defs><radialGradient id="{p}stg" cx="50%" cy="35%" r="85%"><stop offset="0" stop-color="{tint}"/>'
            f'<stop offset="1" stop-color="{INK}"/></radialGradient></defs>'
            f'<rect width="{W}" height="{H}" fill="url(#{p}stg)"/>' + beams + crowd)
