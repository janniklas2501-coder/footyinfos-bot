"""Zeichen-Bausteine (SVG) für Footyinfos."""
import math

W, H, FPS = 1080, 1920, 30
FONT = "Montserrat"
RED, WHITE, GOLD, NAVY = "#d0122f", "#f4f4f4", "#ffd23f", "#101828"


def lum(c):
    c = c.lstrip("#")
    if len(c) == 3:
        c = "".join(x * 2 for x in c)
    try:
        r, g, b = (int(c[i:i + 2], 16) / 255 for i in (0, 2, 4))
    except ValueError:
        return 0.5
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def smooth(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def ease_out(x):
    x = clamp(x)
    return 1 - (1 - x) ** 3


def ease_in_out(x):
    x = clamp(x)
    return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


def ease_back(x):
    x = clamp(x)
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2


def lerp(a, b, u):
    return a + (b - a) * u


def kf(path, u):
    """Keyframes [(u, a, b, ...)] -> interpolierte Werte (smoothstep je Abschnitt)."""
    if u <= path[0][0]:
        return path[0][1:]
    for p0, p1 in zip(path, path[1:]):
        if u <= p1[0]:
            v = smooth((u - p0[0]) / max(1e-6, p1[0] - p0[0]))
            return tuple(lerp(a, b, v) for a, b in zip(p0[1:], p1[1:]))
    return path[-1][1:]


def kf_lin(path, u):
    if u <= path[0][0]:
        return path[0][1:]
    for p0, p1 in zip(path, path[1:]):
        if u <= p1[0]:
            v = clamp((u - p0[0]) / max(1e-6, p1[0] - p0[0]))
            return tuple(lerp(a, b, v) for a, b in zip(p0[1:], p1[1:]))
    return path[-1][1:]


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def txt(x, y, s, size, fill="#fff", weight=900, anchor="middle", extra=""):
    s = esc(s)
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="{FONT}" font-weight="{weight}" '
            f'font-size="{size}" fill="{fill}" text-anchor="{anchor}" {extra}>{s}</text>')


def otxt(x, y, s, size, fill="#fff", weight=900, stroke="#000", sw=10):
    return txt(x, y, s, size, fill, weight,
               extra=f'stroke="{stroke}" stroke-width="{sw}" paint-order="stroke" stroke-linejoin="round"')


def pop(x, y, t0, t, inner, dur=0.6, rot=0):
    s = ease_back((t - t0) / dur) if t >= t0 else 0
    if s <= 0.001:
        return ""
    return f'<g transform="translate({x:.1f} {y:.1f}) rotate({rot}) scale({s:.3f})">{inner}</g>'


def fade(t0, t, inner, dur=0.5, dy=30):
    a = ease_out((t - t0) / dur) if t >= t0 else 0
    if a <= 0.001:
        return ""
    return f'<g opacity="{a:.2f}" transform="translate(0 {(1-a)*dy:.1f})">{inner}</g>'


def defs_common(p):
    return (f'<defs><filter id="{p}sh" x="-50%" y="-50%" width="200%" height="200%">'
            f'<feDropShadow dx="0" dy="8" stdDeviation="8" flood-color="#000" flood-opacity="0.35"/></filter>'
            f'<radialGradient id="{p}vig" cx="50%" cy="45%" r="75%"><stop offset="0.6" stop-color="#000" stop-opacity="0"/>'
            f'<stop offset="1" stop-color="#000" stop-opacity="0.55"/></radialGradient>'
            f'<radialGradient id="{p}glow"><stop offset="0" stop-color="#fff6c2"/>'
            f'<stop offset="1" stop-color="#fff6c2" stop-opacity="0"/></radialGradient></defs>')


def vignette(p):
    return f'<rect width="{W}" height="{H}" fill="url(#{p}vig)"/>'


def ball(cx, cy, r, rot=0.0, uid="b"):
    def pent(px, py, pr, a0):
        pts = " ".join(f"{px + pr*math.cos(math.radians(a0 + i*72 - 90)):.1f},"
                       f"{py + pr*math.sin(math.radians(a0 + i*72 - 90)):.1f}" for i in range(5))
        return f'<polygon points="{pts}" fill="#1b1b1b"/>'
    s = [f'<clipPath id="{uid}c"><circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}"/></clipPath>',
         f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="#fff"/>', f'<g clip-path="url(#{uid}c)">',
         pent(cx, cy, r * 0.36, rot)]
    for i in range(5):
        a = math.radians(rot + i * 72 + 36 + 90)
        s.append(pent(cx + r * 0.98 * math.cos(a), cy + r * 0.98 * math.sin(a), r * 0.34, rot + 36))
        a2 = math.radians(rot + i * 72 - 90)
        s.append(f'<line x1="{cx + r*0.36*math.cos(a2):.1f}" y1="{cy + r*0.36*math.sin(a2):.1f}" '
                 f'x2="{cx + r*0.72*math.cos(a2):.1f}" y2="{cy + r*0.72*math.sin(a2):.1f}" '
                 f'stroke="#1b1b1b" stroke-width="{r*0.05:.1f}"/>')
    s.append('</g>')
    s.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="none" stroke="#1b1b1b" stroke-width="{r*0.06:.1f}"/>')
    return "".join(s)


def face(cx, cy, r, mood=0.0):
    """mood: 0 neutral, 1 jubelnd, -1 traurig"""
    mouth = (f'<path d="M{cx-r*0.3:.1f} {cy+r*0.3:.1f} Q{cx:.1f} {cy+r*0.3+r*0.35*mood:.1f} '
             f'{cx+r*0.3:.1f} {cy+r*0.3:.1f}" stroke="#2a1a12" stroke-width="{r*0.1:.1f}" fill="none" stroke-linecap="round"/>')
    if mood > 0.5:
        mouth = (f'<path d="M{cx-r*0.32:.1f} {cy+r*0.22:.1f} Q{cx:.1f} {cy+r*0.75:.1f} {cx+r*0.32:.1f} {cy+r*0.22:.1f}Z" '
                 f'fill="#7a1f1f"/>')
    return (f'<circle cx="{cx-r*0.32:.1f}" cy="{cy-r*0.05:.1f}" r="{r*0.12:.1f}" fill="#2a1a12"/>'
            f'<circle cx="{cx+r*0.32:.1f}" cy="{cy-r*0.05:.1f}" r="{r*0.12:.1f}" fill="#2a1a12"/>'
            f'<circle cx="{cx-r*0.55:.1f}" cy="{cy+r*0.25:.1f}" r="{r*0.13:.1f}" fill="#ff8a8a" opacity="0.5"/>'
            f'<circle cx="{cx+r*0.55:.1f}" cy="{cy+r*0.25:.1f}" r="{r*0.13:.1f}" fill="#ff8a8a" opacity="0.5"/>' + mouth)


def fan(x, y, shirt, t, phase, arms_up=0.0, scale=1.0, skin="#f1c39b", hair="#4a3222", scarf=None):
    bob = math.sin(t * 5 + phase) * 8 * (0.4 + arms_up)
    arm = -150 * arms_up + math.sin(t * 7 + phase) * 15 * arms_up
    s = (f'<g transform="translate({x:.1f} {y + bob:.1f}) scale({scale})">'
         f'<rect x="-62" y="-40" width="26" height="90" rx="13" fill="{shirt}" transform="rotate({-arm:.1f} -49 -30)"/>'
         f'<rect x="36" y="-40" width="26" height="90" rx="13" fill="{shirt}" transform="rotate({arm:.1f} 49 -30)"/>'
         f'<path d="M-58 120 Q-60 -40 0 -45 Q60 -40 58 120Z" fill="{shirt}"/>'
         f'<circle cx="0" cy="-90" r="48" fill="{skin}"/>'
         f'<path d="M-48 -98 Q-40 -150 0 -146 Q42 -150 48 -98 Q30 -120 0 -118 Q-30 -120 -48 -98Z" fill="{hair}"/>'
         + face(0, -86, 48, 1.0 if arms_up > 0.5 else 0.3))
    if scarf:
        s += (f'<g transform="translate(0 -230) rotate({math.sin(t*3+phase)*10:.1f})">'
              f'<rect x="-120" y="-24" width="240" height="48" rx="8" fill="{scarf}"/>'
              + "".join(f'<rect x="{-120 + i*40}" y="-24" width="20" height="48" fill="#fff" opacity="0.9"/>' for i in range(1, 6, 2))
              + '</g>')
    return s + '</g>'


# ---------- Taktik-Ansicht (von oben, Angriff nach oben) ----------
GOAL_Y = 300


def pitch_top(p):
    stripes = "".join(f'<rect x="40" y="{GOAL_Y + i*130}" width="1000" height="65" fill="#2f9a55"/>' for i in range(9))
    return (f'<rect width="{W}" height="{H}" fill="#0f2d1d"/>'
            f'<rect x="40" y="{GOAL_Y-40}" width="1000" height="1180" rx="24" fill="#289048"/>{stripes}'
            f'<g stroke="#fff" stroke-width="6" fill="none" opacity="0.9">'
            f'<rect x="70" y="{GOAL_Y}" width="940" height="1100"/>'
            f'<rect x="250" y="{GOAL_Y}" width="580" height="300"/>'
            f'<rect x="390" y="{GOAL_Y}" width="300" height="100"/>'
            f'<path d="M430 {GOAL_Y+300} A120 120 0 0 0 650 {GOAL_Y+300}"/>'
            f'<line x1="70" y1="{GOAL_Y+1100}" x2="1010" y2="{GOAL_Y+1100}"/>'
            f'<circle cx="540" cy="{GOAL_Y+1100}" r="140"/></g>'
            f'<circle cx="540" cy="{GOAL_Y+210}" r="7" fill="#fff"/>')


def goal_top(ripple=0.0):
    """Tor oben, ripple 0..1 = Netz beult aus."""
    bul = ripple * 26
    net = "".join(f'<line x1="{x}" y1="{GOAL_Y}" x2="{x + (x-540)*0.05:.0f}" y2="{GOAL_Y-60-bul*(1-abs(x-540)/90):.0f}" '
                  f'stroke="#fff" stroke-width="2" opacity="0.6"/>' for x in range(462, 620, 14))
    return (f'<path d="M455 {GOAL_Y} L455 {GOAL_Y-60} Q540 {GOAL_Y-60-bul:.0f} 625 {GOAL_Y-60} L625 {GOAL_Y}" '
            f'fill="#ffffff" fill-opacity="0.18" stroke="#fff" stroke-width="3"/>{net}'
            f'<line x1="450" y1="{GOAL_Y}" x2="630" y2="{GOAL_Y}" stroke="#fff" stroke-width="12" stroke-linecap="round"/>')


def token(x, y, color, num, p, label=None, label_t=1.0, numcol=None, ring=0.0, label_offset=None):
    numcol = numcol or ("#111" if lum(color) > 0.6 else "#fff")
    s = (f'<ellipse cx="{x:.1f}" cy="{y+30:.1f}" rx="30" ry="9" fill="#000" opacity="0.25"/>'
         f'<circle cx="{x:.1f}" cy="{y:.1f}" r="32" fill="{color}" stroke="#fff" stroke-width="5"/>'
         + txt(x, y + 12, str(num), 32, numcol, 900))
    if ring > 0:
        s += (f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{32 + ring*30:.1f}" fill="none" stroke="{GOLD}" '
              f'stroke-width="5" opacity="{1-ring:.2f}"/>')
    if label and label_t > 0:
        a = ease_back(label_t)
        wl = len(label) * 21 + 34
        dx, dy = label_offset or (0, 0)
        if dx or dy:
            edge = x + dx + (wl / 2 if dx < 0 else -wl / 2)
            s += (f'<line x1="{x + (-32 if dx < 0 else 32):.1f}" y1="{y:.1f}" '
                  f'x2="{edge:.1f}" y2="{y-62+dy:.1f}" stroke="{GOLD}" stroke-width="2" '
                  f'opacity="{clamp(label_t):.2f}"/>')
        s += (f'<g transform="translate({x+dx:.1f} {y-62+dy:.1f}) scale({a:.2f})">'
              f'<rect x="{-wl/2:.0f}" y="-26" width="{wl:.0f}" height="44" rx="22" fill="{NAVY}" stroke="{GOLD}" stroke-width="3"/>'
              + txt(0, 6, label, 26, "#fff", 800) + '</g>')
    return s


def ball_top(x, y, h, rot, p, trail=()):
    s = ""
    for i, (tx, ty, th) in enumerate(trail):
        a = (i + 1) / (len(trail) + 1) * 0.35
        s += f'<circle cx="{tx:.1f}" cy="{ty - th*70:.1f}" r="{14 + th*8:.1f}" fill="#fff" opacity="{a:.2f}"/>'
    s += f'<ellipse cx="{x:.1f}" cy="{y+6:.1f}" rx="{16 - h*4:.1f}" ry="{6 - h*2:.1f}" fill="#000" opacity="{0.35 - h*0.15:.2f}"/>'
    s += ball(x, y - h * 70, 17 + h * 9, rot, p + "tb")
    return s


TEAMS = {"A": dict(short="LIV", color=RED, text="#fff"), "B": dict(short="MIL", color=WHITE, text="#111")}


def scorebug(score, minute, t_goal, t, p, teams=None):
    teams = teams or TEAMS
    A, B = teams["A"], teams["B"]
    k = clamp(1 - (t - t_goal) / 0.5) if t >= t_goal else 0
    sc = 1 + 0.35 * k
    return (f'<g filter="url(#{p}sh)"><rect x="250" y="70" width="580" height="150" rx="34" fill="{NAVY}"/>'
            f'<circle cx="320" cy="145" r="40" fill="{A["color"]}" stroke="#fff" stroke-width="3"/>' + txt(320, 157, A["short"], 28, A["text"])
            + f'<circle cx="760" cy="145" r="40" fill="{B["color"]}" stroke="#fff" stroke-width="3"/>' + txt(760, 157, B["short"], 28, B["text"])
            + f'<g transform="translate(540 180) scale({sc:.2f})">' + txt(0, 0, score, 96) + '</g></g>'
            + (f'<rect x="470" y="225" width="140" height="56" rx="28" fill="{GOLD}"/>' + txt(540, 265, minute, 36, NAVY)
               if minute else ""))


def subtitle(words, t):
    """words: [(start, end, word)] -> 2-zeilige Untertitel im unteren Drittel."""
    # Wörter in Blöcke à max ~24 Zeichen x 2 Zeilen
    blocks, cur = [], []
    for w in words:
        cur.append(w)
        if len(" ".join(x[2] for x in cur)) > 34 or (w[2].endswith((".", "!", "?")) and not w[2][:-1].isdigit()):
            blocks.append(cur); cur = []
    if cur:
        blocks.append(cur)
    for bi, b in enumerate(blocks):
        end = blocks[bi + 1][0][0] if bi + 1 < len(blocks) else b[-1][1] + 0.4
        if b[0][0] - 0.05 <= t < end:
            lines, line = [], []
            for w in b:
                if line and len(" ".join(x[2] for x in line + [w])) > 18:
                    lines.append(line); line = []
                line.append(w)
            lines.append(line)
            out = ""
            y0 = 1660 - (len(lines) - 1) * 42
            for li, ln in enumerate(lines):
                spans = " ".join(f'<tspan fill="{GOLD if w[0] <= t else "#fff"}">{esc(w[2])}</tspan>' for w in ln)
                out += (f'<text x="540" y="{y0 + li*84}" font-family="{FONT}" font-weight="900" font-size="64" '
                        f'text-anchor="middle" xml:space="preserve" stroke="#000" stroke-width="13" '
                        f'paint-order="stroke" stroke-linejoin="round">{spans}</text>')
            return out
    return ""
