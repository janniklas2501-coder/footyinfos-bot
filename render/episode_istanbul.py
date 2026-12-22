"""Folge: Das Wunder von Istanbul (CL-Finale 2005)."""
import math
from gfx import *

TITLE = "0:3 zur Pause – und trotzdem Champion? 🤯 Das Wunder von Istanbul"
HASHTAGS = "#fußball #championsleague #liverpool #acmilan #istanbul2005 #footyinfos #fussballgeschichte"
SOURCES = ["https://www.uefa.com/uefachampionsleague/news/025d-0f782b45c942-3e20b8c30dfa-1000--miracle-of-istanbul-in-their-words/",
           "https://uefa.com/uefachampionsleague/news/0250-0c50f2820ac1-0d73022c807f-1000--liverpool-triumph-in-turkey"]

# (Untertitel-Text, Sprechtext für die Stimme)
SEGMENTS = [
    ("Null zu drei zur Pause. Und trotzdem holt dieses Team am Ende den Pokal.", None),
    ("Istanbul, 25. Mai 2005. Champions-League-Finale: Liverpool gegen den großen AC Mailand.",
     "Istanbul, fünfundzwanzigster Mai zweitausendfünf. Champions-League-Finale: Liverpool gegen den großen AC Mailand."),
    ("Und Mailand legt los wie im Rausch: Maldini trifft schon in der ersten Minute. Kurz vor der Pause schlägt Crespo zweimal zu.", None),
    ("Null zu drei. Das Spiel scheint gelaufen. Doch in der Halbzeit singen die Liverpool-Fans lauter als je zuvor.", None),
    ("54. Minute: Riise flankt von links, Gerrard steigt hoch und köpft ins lange Eck. Eins zu drei.",
     "Vierundfünfzigste Minute: Riise flankt von links, Gerrard steigt hoch und köpft ins lange Eck. Eins zu drei."),
    ("Nur zwei Minuten später zieht Šmicer aus der Distanz ab. Flach, platziert, Dida ist zu spät. Zwei zu drei!",
     "Nur zwei Minuten später zieht Schmitzer aus der Distanz ab. Flach, platziert, Dida ist zu spät. Zwei zu drei!"),
    ("Dann stürmt Gerrard in den Strafraum, Gattuso bringt ihn zu Fall. Elfmeter! Alonso scheitert an Dida, doch den Nachschuss hämmert er rein. Drei zu drei!", None),
    ("Drei Tore in sechs Minuten! In der Verlängerung rettet Dudek dann sogar doppelt gegen Schewtschenko.", None),
    ("Elfmeterschießen. Dudek zappelt auf der Linie wie ein Gummimann. Serginho schießt drüber, Hamann trifft. Dudek hält gegen Pirlo, Cissé trifft. Tomasson trifft, Riise scheitert an Dida. Kaká und Šmicer treffen. Jetzt muss Schewtschenko treffen …",
     "Elfmeterschießen. Dudek zappelt auf der Linie wie ein Gummimann. Serginho schießt drüber, Hamann trifft. Dudek hält gegen Pirlo, Cissé trifft. Tomasson trifft, Riise scheitert an Dida. Kaká und Schmitzer treffen. Jetzt muss Schewtschenko treffen …"),
    ("… doch Dudek hält! Liverpool gewinnt das Elfmeterschießen mit 3:2 und ist Champions-League-Sieger!",
     "… doch Dudek hält! Liverpool gewinnt das Elfmeterschießen mit drei zu zwei und ist Champions-League-Sieger!"),
    ("Das Wunder von Istanbul. Größtes Comeback aller Zeiten – oder kennst du ein besseres? Schreib's in die Kommentare!", None),
]


def trophy(p, s=1.0):
    return (f'<defs><linearGradient id="{p}gold" x1="0" x2="1"><stop offset="0" stop-color="#d9ad3c"/>'
            f'<stop offset="0.45" stop-color="#fff3bf"/><stop offset="1" stop-color="#b8892a"/></linearGradient></defs>'
            f'<g transform="scale({s})" stroke="#7d5c14" stroke-width="6">'
            f'<path d="M-150 -320 Q-270 -330 -255 -170 Q-240 -50 -105 -40" fill="none" stroke="url(#{p}gold)" stroke-width="42"/>'
            f'<path d="M150 -320 Q270 -330 255 -170 Q240 -50 105 -40" fill="none" stroke="url(#{p}gold)" stroke-width="42"/>'
            f'<path d="M-165 -345 L165 -345 Q155 -60 32 0 L32 120 L-32 120 L-32 0 Q-155 -60 -165 -345Z" fill="url(#{p}gold)"/>'
            f'<ellipse cx="0" cy="-345" rx="165" ry="26" fill="#f6e08a"/>'
            f'<rect x="-110" y="120" width="220" height="60" rx="10" fill="url(#{p}gold)"/>'
            f'<rect x="-145" y="180" width="290" height="75" rx="12" fill="#3a2a10"/></g>')


def stars(t, n=40, seed=3):
    s = ""
    for i in range(n):
        x = (i * 263 + seed * 97) % W
        y = (i * 151 + seed * 31) % 900
        a = 0.4 + 0.6 * abs(math.sin(t * 1.5 + i))
        s += f'<circle cx="{x}" cy="{y}" r="{2 + i % 3}" fill="#fff" opacity="{a:.2f}"/>'
    return s


def confetti(t, n=60, cols=(RED, GOLD, "#ffffff")):
    s = ""
    for i in range(n):
        x = (i * 137) % W + math.sin(t * 2 + i) * 30
        y = ((i * 211) % 1700 + t * (180 + (i % 5) * 50)) % 1900 - 100
        s += (f'<rect x="{x:.0f}" y="{y:.0f}" width="18" height="30" rx="4" fill="{cols[i % len(cols)]}" '
              f'transform="rotate({(t*160 + i*40) % 360:.0f} {x+9:.0f} {y+15:.0f})"/>')
    return s


WT = {}  # wird von build.py gesetzt: Szene -> [(lokale Zeit, Wort)]


def wt(p, key, default, nth=1):
    """Zeitpunkt (lokal) an dem ein Wort in der Szene gesprochen wird."""
    i = int(p[1:-1])
    key = key.lower().strip(".,!?:;…")
    words = [(t0, w.lower().strip(".,!?:;…")) for t0, w in WT.get(i, [])]
    exact = [t0 for t0, word in words if word == key]
    matches = exact or [t0 for t0, word in words if key in word]
    return matches[nth - 1] if 0 < nth <= len(matches) else default


# ---------------- Szenen: f(t, d, p) ----------------
def s_hook(t, d, p):
    shake = math.sin(t * 50) * 10 * clamp(1 - abs(t - 0.6) / 0.25)
    bg = (f'<defs><radialGradient id="{p}bg" cx="50%" cy="40%" r="80%"><stop offset="0" stop-color="#4a0d18"/>'
          f'<stop offset="1" stop-color="#12030a"/></radialGradient></defs>'
          f'<rect width="{W}" height="{H}" fill="url(#{p}bg)"/>')
    rays = "".join(f'<polygon points="540,700 {540+1500*math.cos(math.radians(a+t*8)):.0f},{700+1500*math.sin(math.radians(a+t*8)):.0f} '
                   f'{540+1500*math.cos(math.radians(a+7+t*8)):.0f},{700+1500*math.sin(math.radians(a+7+t*8)):.0f}" fill="#fff" opacity="0.04"/>'
                   for a in range(0, 360, 18))
    board = (f'<rect x="-430" y="-190" width="860" height="380" rx="44" fill="{NAVY}" stroke="{GOLD}" stroke-width="10"/>'
             + txt(0, -110, "HALBZEIT", 46, GOLD, 800, extra='letter-spacing="10"')
             + f'<circle cx="-290" cy="30" r="78" fill="{RED}"/>' + txt(-290, 46, "LIV", 46)
             + f'<circle cx="290" cy="30" r="78" fill="{WHITE}"/>' + txt(290, 46, "MIL", 46, "#111")
             + txt(0, 85, "0 : 3", 170))
    tro = ""
    k = wt(p, "trotzdem", d * 0.5) - 0.2
    if t > k:
        u = ease_out((t - k) / 0.9)
        glow = f'<circle cx="0" cy="-120" r="330" fill="url(#{p}glow)" opacity="{0.5*u:.2f}"/>'
        tro = (f'<g transform="translate(540 {1450 - 120*u:.0f}) scale({0.55*u:.2f})">{glow}{trophy(p)}</g>'
               + fade(k + 0.3, t, otxt(540, 1080, "…und trotzdem Champion?", 64, GOLD)))
    return bg + rays + pop(540 + shake, 640, 0.1, t, board, 0.7) + tro + vignette(p)


def s_istanbul(t, d, p):
    sky = (f'<defs><linearGradient id="{p}sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#070d24"/>'
           f'<stop offset="0.7" stop-color="#1c2e5c"/><stop offset="1" stop-color="#3b3f75"/></linearGradient></defs>'
           f'<rect width="{W}" height="{H}" fill="url(#{p}sky)"/>' + stars(t)
           + f'<circle cx="820" cy="260" r="70" fill="#fdf3c4"/><circle cx="850" cy="240" r="62" fill="#0f1a3d"/>')

    def skyline(off, y, col, sc):
        s = f'<g transform="translate({off:.0f} {y}) scale({sc})" fill="{col}">'
        for bx in range(-200, 1500, 520):
            s += (f'<rect x="{bx}" y="-60" width="420" height="160"/>'
                  f'<path d="M{bx+60} -60 A150 150 0 0 1 {bx+360} -60Z"/>'
                  f'<path d="M{bx+150} -150 A60 60 0 0 1 {bx+270} -150 L{bx+270} -60 L{bx+150} -60Z"/>'
                  f'<rect x="{bx+10}" y="-330" width="22" height="300"/><path d="M{bx+8} -330 L{bx+21} -390 L{bx+34} -330Z"/>'
                  f'<rect x="{bx+390}" y="-300" width="22" height="270"/><path d="M{bx+388} -300 L{bx+401} -360 L{bx+414} -300Z"/>')
        return s + '</g>'
    city = skyline(-t * 12, 1000, "#141c3e", 1.0) + skyline(-260 - t * 25, 1090, "#0c1230", 1.25)
    stadium = (f'<path d="M-50 1250 Q540 1080 1130 1250 L1130 1920 L-50 1920Z" fill="#1a2138"/>'
               f'<path d="M60 1290 Q540 1160 1020 1290 L1020 1400 Q540 1320 60 1400Z" fill="#2c7a3f"/>'
               + "".join(f'<circle cx="{x}" cy="{1180 - abs(x-540)*0.12:.0f}" r="90" fill="url(#{p}glow)" opacity="{0.5+0.2*math.sin(t*3+x):.2f}"/>'
                         f'<rect x="{x-30}" y="{1160 - abs(x-540)*0.12:.0f}" width="60" height="30" rx="6" fill="#fff8d6"/>'
                         for x in (140, 400, 680, 940)))
    title = (pop(540, 520, 0.3, t, otxt(0, 0, "CHAMPIONS-LEAGUE-FINALE", 50, GOLD, 900, sw=8))
             + pop(540, 640, 0.6, t, otxt(0, 0, "ISTANBUL 2005", 96))
             + pop(300, 800, 1.2, t, f'<circle r="80" fill="{RED}" stroke="#fff" stroke-width="8"/>' + txt(0, 14, "LIV", 44))
             + pop(540, 815, 1.4, t, otxt(0, 0, "vs", 54, "#fff"))
             + pop(780, 800, 1.6, t, f'<circle r="80" fill="{WHITE}" stroke="#111" stroke-width="8"/>' + txt(0, 14, "MIL", 44, "#111")))
    return sky + city + stadium + title + vignette(p)


def s_milan(t, d, p):
    bg = pitch_top(p) + f'<rect width="{W}" height="{H}" fill="#06140c" opacity="0.72"/>'
    goals = [(wt(p, "Maldini", d*0.22), "1'", "MALDINI", "0 : 1"), (wt(p, "Crespo", d*0.66), "39'", "CRESPO", "0 : 2"),
             (wt(p, "zweimal", d*0.82) + 0.2, "44'", "CRESPO", "0 : 3")]
    u = t
    score, tg = "0 : 0", -9
    cards = ""
    for i, (g, m, n, sc) in enumerate(goals):
        if u >= g:
            score, tg = sc, g
            k = ease_back((t - g) / 0.6)
            x = lerp(1300, 540, clamp(k, 0, 1.2))
            y = 560 + i * 200
            cards += (f'<g transform="translate({x:.0f} {y})" filter="url(#{p}sh)">'
                      f'<rect x="-400" y="-75" width="800" height="150" rx="40" fill="{WHITE}"/>'
                      f'<rect x="-400" y="-75" width="170" height="150" rx="40" fill="#111"/>'
                      + txt(-315, 18, m, 54, "#fff") + txt(60, 20, n, 64, "#111")
                      + ball(320, 0, 42, t * 90 + i * 30, f"{p}c{i}") + '</g>')
    sad = fade(d * 0.85, t, otxt(540, 1300, "Liverpool am Boden", 56, "#ff8a8a"))
    return bg + defs_common(p) + scorebug(score, "", tg, t, p) + cards + sad + vignette(p)


def s_halftime(t, d, p):
    u = t / d
    bg = (f'<rect width="{W}" height="{H}" fill="#0b1226"/>' + stars(t, 25, 7)
          + "".join(f'<circle cx="{x}" cy="160" r="170" fill="url(#{p}glow)" opacity="0.45"/>' for x in (180, 900)))
    up = smooth((t - wt(p, 'singen', d * 0.35) + 0.3) / 0.8)
    rows = ""
    for r, (yy, sc, n) in enumerate([(820, 0.8, 7), (1080, 0.95, 6), (1360, 1.15, 5)]):
        off = math.sin(t * 0.8 + r) * 20
        for i in range(n):
            x = (i + 0.5) * W / n + off + (r % 2) * 40
            rows += fan(x, yy, RED if (i + r) % 3 else "#a50d25", t, i + r * 3, up, sc,
                        skin=["#f1c39b", "#d9a27a", "#8d5a3b"][(i + r) % 3], hair=["#4a3222", "#c98b3b", "#1d1410"][(i * 2 + r) % 3],
                        scarf=RED if up > 0.3 and (i + r) % 2 == 0 else None)
    notes = ""
    if up > 0:
        for i in range(10):
            yy = 900 - ((t * 120 + i * 90) % 700)
            x = 100 + i * 95 + math.sin(t * 2 + i) * 30
            notes += (f'<g opacity="{up*0.9:.2f}" transform="translate({x:.0f} {yy:.0f}) rotate({math.sin(t*3+i)*15:.0f})">'
                      f'<ellipse cx="0" cy="0" rx="20" ry="15" fill="{GOLD}"/><rect x="16" y="-70" width="7" height="70" fill="{GOLD}"/>'
                      f'<path d="M23 -70 Q50 -55 40 -30" stroke="{GOLD}" stroke-width="7" fill="none"/></g>')
    banner = pop(540, 330, 0.2, t, f'<rect x="-380" y="-80" width="760" height="160" rx="40" fill="{NAVY}" stroke="{GOLD}" stroke-width="8"/>'
                 + txt(0, 25, "HALBZEIT  0 : 3", 74))
    return bg + defs_common(p) + notes + rows + banner + vignette(p)


# ----- Tor-Nachstellungen (von oben) -----
def replay(t, d, p, spec, off=0.0):
    a0, a1 = 0.5, d - 1.6
    if "sync" in spec:
        ts = wt(p, spec["sync"][0], None)
        if ts is not None:
            ts -= off
            a1 = max(a0 + 1.5, a0 + (ts + 0.05 - a0) / spec["sync"][1])
    u = clamp((t - a0) / (a1 - a0))
    gu = spec["goal_u"]
    t_goal = a0 + gu * (a1 - a0)
    fin = None
    if spec.get("finish"):
        import persp
        ev = persp.events(spec)
        g_ref = gu if gu <= 1 else spec["sync"][1]
        before = [e for e in ev if e[0] < g_ref - 0.01] or ev
        if before:
            shot = before[-1]
            prev = before[-2] if len(before) > 1 else None
            fu = max(prev[0] - 0.03, shot[0] - 0.25) if prev and shot[0] - prev[0] < 0.25 else shot[0] - 0.1
            fu = clamp(fu, 0.05, g_ref - 0.04)
            t_ref = a0 + g_ref * (a1 - a0)
            FD = min(2.8, max(1.6, (g_ref - fu) * (a1 - a0) * 2.2))
            t_f = max(a0 + 0.9, t_ref - FD)
            FD = t_ref - t_f
            if t <= t_f:
                u = fu * clamp((t - a0) / max(0.1, t_f - a0))
            else:
                u = clamp(fu + (g_ref - fu) * (t - t_f) / FD)
            t_goal = t_ref if gu <= 1 else 1e9
            sx, sy = kf(spec["tokens"][shot[1]]["path"], shot[0])
            fin = dict(t_f=t_f, t_ref=t_ref, cam=(540 + (sx - 540) * 0.6, clamp(sy + 330, GOAL_Y + 380, 1350)))
    zoom = 1.32 + 0.12 * ease_in_out(u / min(gu, 1)) - 0.06 * ease_out((u - gu) / 0.3) * (u > gu)
    cx, cy = 540, GOAL_Y + 250
    out = pitch_top(p)
    ripple = math.sin(clamp((t - t_goal) / 0.6) * math.pi) if t >= t_goal else 0
    out += goal_top(ripple)
    for tk in spec["tokens"]:
        v0, v1 = tk.get("vis", (0, 1))
        if not (v0 <= u <= v1):
            continue
        x, y = kf(tk["path"], u)
        lab = tk.get("label")
        lt = 0.0
        if lab:
            l0, l1 = tk["label_u"]
            lt = clamp((u - l0) / 0.06) if l0 <= u <= l1 else 0
        ring = ((u * 8) % 1.0) if lab and lt > 0 else 0
        out += token(x, y, tk["color"], tk["num"], p, lab, lt, ring=ring,
                     label_offset=tk.get("label_offset"))
    bp = spec["ball"]
    bx, by, bh = kf_lin(bp, u)
    trail = [kf_lin(bp, max(0, u - k * 0.012)) for k in range(6, 0, -1)]
    out += ball_top(bx, by, bh, t * 600, p, trail)
    for ev in spec.get("events", []):
        eu, kind = ev[0], ev[1]
        te = a0 + eu * (a1 - a0)
        if kind == "foul" and te <= t < te + 1.4:
            out += pop(ev[2], ev[3] - 120, te, t, f'<circle r="60" fill="{GOLD}"/>' + txt(0, 20, "!", 70, NAVY), 0.4)
        if kind == "banner" and te <= t < te + 1.3:
            out += pop(540, 900, te, t, f'<rect x="-330" y="-85" width="660" height="170" rx="40" fill="{RED}" stroke="#fff" stroke-width="8"/>'
                       + txt(0, 30, ev[2], 86), 0.45, rot=-4)
        if kind == "save" and te <= t < te + 1.3:
            out += pop(ev[3], ev[4], te, t, f'<rect x="-190" y="-55" width="380" height="110" rx="30" fill="{GOLD}" stroke="{NAVY}" stroke-width="6"/>'
                       + txt(0, 20, ev[2], 52, NAVY), 0.4, rot=-6)
    out = f'<g transform="translate(540 340) scale({zoom:.3f}) translate(-540 {-(GOAL_Y - 40)})">{out}</g>'
    if fin and t >= fin["t_f"]:
        import persp
        out = persp.finish_view(spec, u, t, p, ripple, fin["cam"])
        cut = clamp(1 - (t - fin["t_f"]) / 0.18)
        if cut > 0:
            out += f'<rect width="{W}" height="{H}" fill="#fff" opacity="{cut*0.8:.2f}"/>'
        if t < t_goal:
            out += txt(1000, 330, "NAHAUFNAHME", 28, "#fff", 800, anchor="end", extra='opacity="0.75"')
        if spec["goal_u"] > 1:   # keine Tor-Szene: Ergebnis (gehalten/Pfosten/daneben) groß einblenden
            labs = [ev for ev in spec.get("events", []) if ev[1] == "save"]
            if labs and u >= spec["sync"][1]:
                out += pop(540, 1080, fin["t_ref"], t, f'<rect x="-280" y="-80" width="560" height="160" rx="44" fill="{GOLD}" stroke="{NAVY}" stroke-width="10"/>'
                           + txt(0, 30, labs[-1][2], 76, NAVY), 0.5, rot=-5)
    out = (out +
           f'<defs><linearGradient id="{p}fb" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#06140c" stop-opacity="0"/>'
           f'<stop offset="1" stop-color="#06140c" stop-opacity="0.95"/></linearGradient></defs>'
           f'<rect y="1380" width="{W}" height="540" fill="url(#{p}fb)"/>')
    out = defs_common(p) + out
    if t >= t_goal:
        f = clamp(1 - (t - t_goal) / 0.4)
        if f > 0:
            out += f'<rect width="{W}" height="{H}" fill="#fff" opacity="{f*0.7:.2f}"/>'
        out += pop(540, 1180, t_goal + 0.15, t, f'<rect x="-300" y="-95" width="600" height="190" rx="50" fill="{GOLD}" stroke="{NAVY}" stroke-width="10"/>'
                   + txt(0, 38, spec.get("goal_text", "TOR!"), 110, NAVY), 0.5, rot=-5)
        out += confetti(t - t_goal, 30)
    scored = t >= t_goal
    if fin and gu <= 1 and t >= fin["t_f"]:
        # Match the full projected ball crossing the goal plane in the finish view.
        # draw_ball uses max(6 screen pixels, 1.6 * scale * 2.2).
        cam = persp.Cam(*fin["cam"])
        scale = cam.p(bx, by, 0)[2]
        radius = max(6 / scale, 1.6 * 2.2)
        scored = by + radius < GOAL_Y
    score = spec["score_after"] if scored else spec["score_before"]
    minute_label = (spec.get("goal_clock") or spec["minute"]) if scored else spec["minute"]
    out += scorebug(score, minute_label, t_goal, t, p)
    return out + vignette(p)


MIL_K = "#9aa3ad"  # Mailänder Torwart
LIV_K = "#9ad14b"  # Liverpooler Torwart

GERRARD = dict(goal_u=0.76, sync=("Eck", 0.76), score_before="0 : 3", score_after="1 : 3", minute="54'", tokens=[
    dict(color=RED, num=6, path=[(0, 250, 980), (0.3, 215, 690)], label="RIISE", label_u=(0.1, 0.5)),
    dict(color=RED, num=8, path=[(0, 720, 860), (0.35, 660, 640), (0.58, 565, 430), (1, 560, 420)], label="GERRARD", label_u=(0.42, 1)),
    dict(color=RED, num=10, path=[(0, 430, 760), (0.6, 420, 500)]),
    dict(color=RED, num=5, path=[(0, 820, 820), (0.6, 760, 620)]),
    dict(color=WHITE, num=2, path=[(0, 340, 600), (0.35, 275, 670)]),
    dict(color=WHITE, num=13, path=[(0, 500, 520), (0.6, 520, 470)]),
    dict(color=WHITE, num=31, path=[(0, 640, 540), (0.6, 610, 480)]),
    dict(color=WHITE, num=3, path=[(0, 430, 600), (0.6, 450, 540)]),
    dict(color=MIL_K, num=1, path=[(0, 540, 345), (0.45, 500, 345), (0.7, 560, 335), (0.77, 600, 325)]),
], ball=[(0, 265, 1000, 0), (0.3, 228, 705, 0), (0.34, 235, 690, 0), (0.47, 370, 540, 0.9), (0.6, 560, 430, 0.3),
         (0.76, 602, 300, 0.25), (0.82, 605, 268, 0.1), (1, 605, 265, 0)])

SMICER = dict(goal_u=0.62, sync=("platziert", 0.62), score_before="1 : 3", score_after="2 : 3", minute="56'", tokens=[
    dict(color=RED, num=16, path=[(0, 780, 860), (0.3, 720, 780)]),
    dict(color=RED, num=11, path=[(0, 400, 860), (0.25, 465, 730), (1, 470, 715)], label="ŠMICER", label_u=(0.18, 1)),
    dict(color=RED, num=8, path=[(0, 640, 900), (0.6, 660, 640)]),
    dict(color=WHITE, num=8, path=[(0, 540, 580), (0.45, 505, 620)]),
    dict(color=WHITE, num=13, path=[(0, 650, 520), (0.5, 620, 500)]),
    dict(color=WHITE, num=31, path=[(0, 400, 500), (0.4, 430, 520)]),
    dict(color=WHITE, num=3, path=[(0, 300, 640), (0.4, 340, 660)]),
    dict(color=MIL_K, num=1, path=[(0, 540, 345), (0.45, 515, 345), (0.6, 560, 335), (0.68, 590, 335)], label="DIDA", label_u=(0.5, 0.75)),
], ball=[(0, 750, 840, 0), (0.25, 475, 712, 0.05), (0.38, 482, 695, 0), (0.62, 598, 302, 0.05), (0.68, 600, 270, 0), (1, 600, 268, 0)])

ALONSO = dict(goal_u=0.74, sync=("rein", 0.74), score_before="2 : 3", score_after="3 : 3", minute="60'", tokens=[
    dict(color=RED, num=8, path=[(0, 740, 920), (0.25, 610, 590), (0.28, 612, 600)], vis=(0, 0.36), label="GERRARD", label_u=(0.02, 0.3)),
    dict(color=WHITE, num=8, path=[(0, 480, 720), (0.25, 585, 600)], vis=(0, 0.36), label="GATTUSO", label_u=(0.18, 0.3)),
    dict(color=WHITE, num=13, path=[(0, 520, 470), (0.3, 560, 520)], vis=(0, 0.36)),
    dict(color=RED, num=14, path=[(0.38, 545, 660), (0.5, 545, 560), (0.64, 515, 430), (1, 505, 380)], vis=(0.38, 1), label="ALONSO", label_u=(0.4, 1)),
    dict(color=WHITE, num=13, path=[(0.38, 640, 640), (1, 600, 520)], vis=(0.38, 1)),
    dict(color=RED, num=10, path=[(0.38, 430, 640), (0.7, 450, 470)], vis=(0.38, 1)),
    dict(color=MIL_K, num=1, path=[(0, 540, 345), (0.5, 540, 345), (0.57, 470, 345), (0.75, 480, 350)], label="DIDA", label_u=(0.52, 0.66)),
], ball=[(0, 760, 900, 0), (0.25, 620, 575, 0), (0.3, 625, 560, 0), (0.36, 625, 560, 0), (0.37, 540, 510, 0), (0.5, 540, 510, 0),
         (0.57, 475, 360, 0.2), (0.64, 505, 420, 0.1), (0.66, 505, 420, 0), (0.74, 495, 300, 0.7), (0.8, 495, 268, 0.5), (1, 495, 266, 0)],
    events=[(0.26, "foul", 610, 590), (0.3, "banner", "ELFMETER!"), (0.57, "save", "GEHALTEN …", 560, 640)])

DUDEK = dict(goal_u=2.0, sync=("doppelt", 0.62), score_before="3 : 3", score_after="3 : 3", minute="117'", tokens=[
    dict(color=WHITE, num=7, path=[(0, 600, 640), (0.5, 560, 420), (0.6, 548, 395), (0.68, 565, 400)], label="SCHEWTSCHENKO", label_u=(0.4, 1)),
    dict(color=RED, num=23, path=[(0, 480, 600), (0.6, 500, 430)]),
    dict(color=RED, num=4, path=[(0, 700, 520), (0.6, 640, 440)]),
    dict(color=WHITE, num=22, path=[(0, 840, 720), (0.38, 820, 560)]),
    dict(color=LIV_K, num=1, path=[(0, 540, 345), (0.55, 548, 345), (0.75, 548, 340)], label="DUDEK", label_u=(0.58, 1)),
], ball=[(0, 840, 760, 0), (0.38, 820, 575, 0), (0.55, 552, 395, 0.6), (0.62, 548, 368, 0.2), (0.66, 562, 395, 0.05),
         (0.74, 550, 352, 0.4), (0.86, 520, 200, 1.0), (1, 500, 120, 1.3)],
    events=[(0.62, "save", "PARADE!", 430, 620), (0.75, "save", "UND NOCHMAL!", 650, 760)])


def s_gerrard(t, d, p):
    return replay(t, d, p, GERRARD)


def s_smicer(t, d, p):
    return replay(t, d, p, SMICER)


def s_alonso(t, d, p):
    return replay(t, d, p, ALONSO)


def s_dudek(t, d, p):
    k = wt(p, "Verlängerung", d * 0.32) - 0.4
    if t < k:
        bg = f'<rect width="{W}" height="{H}" fill="{RED}"/>' + confetti(t, 40, ("#fff", GOLD))
        n = min(6, int(t / (k * 0.8) * 6) + 1)
        return (bg + defs_common(p) + pop(540, 640, 0.0, t, otxt(0, 0, "3 TORE", 150, "#fff", sw=14))
                + pop(540, 820, 0.4, t, otxt(0, 0, f"in {n} Minuten", 90, GOLD, sw=12)) + vignette(p))
    sub = replay(t - k, d - k, p, DUDEK, off=k)
    return sub


def keeper_front(x, y, dive, t, wob_amp, p, shirt=LIV_K, skin="#f1c39b", hair="#6b4a2a", num=1, mirror=1):
    wob = math.sin(t * 13) * wob_amp * (1 - dive)
    return (f'<g transform="translate({x:.0f} {y}) rotate({-75*dive + wob*0.25:.1f})">'
            f'<rect x="-28" y="40" width="22" height="90" rx="11" fill="#1b1b1b" transform="rotate({wob:.1f} -16 40)"/>'
            f'<rect x="6" y="40" width="22" height="90" rx="11" fill="#1b1b1b" transform="rotate({-wob:.1f} 16 40)"/>'
            f'<rect x="-55" y="-65" width="110" height="120" rx="40" fill="{shirt}"/>'
            f'<rect x="-120" y="-60" width="80" height="26" rx="13" fill="{shirt}" transform="rotate({-35 + wob*1.5:.1f} -45 -48)"/>'
            f'<rect x="40" y="-60" width="80" height="26" rx="13" fill="{shirt}" transform="rotate({35 - wob*1.5:.1f} 45 -48)"/>'
            f'<circle cx="-122" cy="{-47}" r="20" fill="#f4f4f4" transform="rotate({-35 + wob*1.5:.1f} -45 -48)"/>'
            f'<circle cx="122" cy="{-47}" r="20" fill="#f4f4f4" transform="rotate({35 - wob*1.5:.1f} 45 -48)"/>'
            + f'<g transform="scale({mirror} 1)">' + txt(0, 15, str(num), 54, "#1b1b1b") + '</g>'   # Nummer nie spiegelverkehrt
            + f'<circle cx="0" cy="-108" r="46" fill="{skin}"/>'
            + (f'<path d="M-46 -116 Q0 -170 46 -116 Q20 -136 0 -134 Q-20 -136 -46 -116Z" fill="{hair}"/>' if hair else "")
            + face(0, -104, 46, 1.0 if dive >= 1 else 0.2) + '</g>')


def goal_front(t):
    net = "".join(f'<line x1="{x}" y1="420" x2="{x}" y2="830" stroke="#fff" stroke-width="2" opacity="0.3"/>' for x in range(170, 920, 36))
    net += "".join(f'<line x1="160" y1="{y}" x2="920" y2="{y}" stroke="#fff" stroke-width="2" opacity="0.3"/>' for y in range(430, 830, 36))
    crowd = "".join(f'<circle cx="{i*56+20}" cy="{290 + math.sin(t*6+i)*8 + (i%2)*30:.0f}" r="30" '
                    f'fill="{[RED, WHITE, "#8a0b20", "#222"][i % 4]}"/>' for i in range(20))
    return (f'<rect width="{W}" height="{H}" fill="#0f2a1c"/><rect y="220" width="{W}" height="200" fill="#161b30"/>{crowd}'
            f'<rect y="830" width="{W}" height="1100" fill="#289048"/>'
            + "".join(f'<rect y="{830 + i*140}" width="{W}" height="70" fill="#2f9a55"/>' for i in range(8))
            + f'{net}<rect x="150" y="410" width="780" height="430" fill="none" stroke="#fff" stroke-width="24"/>'
            f'<line x1="100" y1="842" x2="980" y2="842" stroke="#fff" stroke-width="8"/>')


KICKS = [  # (Stichwort, Team, Ergebnis, Ziel-x, Ziel-y, Torwart-Richtung, Name, Nummer)
    ("Serginho", "M", "over", 610, 300, 1, "SERGINHO", 27),
    ("Hamann", "L", "goal", 770, 540, -1, "HAMANN", 16),
    ("Pirlo", "M", "saved", 370, 620, -1, "PIRLO", 21),
    ("Cissé", "L", "goal", 300, 700, 1, "CISSÉ", 9),
    ("Tomasson", "M", "goal", 780, 720, -1, "TOMASSON", 15),
    ("Riise", "L", "saved", 720, 560, 1, "RIISE", 6),
    ("Kaká", "M", "goal", 310, 540, 1, "KAKÁ", 22),
    ("Šmicer", "L", "goal", 770, 760, -1, "ŠMICER", 11),
]


def ticker(n, p, extra=None):
    out = (f'<rect x="120" y="40" width="840" height="170" rx="30" fill="{NAVY}" filter="url(#{p}sh)"/>'
           + txt(215, 108, "MIL", 36, "#fff", 800) + txt(215, 172, "LIV", 36, RED, 800))
    mi = li = 0
    ms = ls = 0
    for k in KICKS[:n] + ([extra] if extra else []):
        team, res = k[1], k[2]
        ok = res == "goal"
        if team == "M":
            x, y = 320 + mi * 92, 96; mi += 1; ms += ok
        else:
            x, y = 320 + li * 92, 160; li += 1; ls += ok
        out += f'<circle cx="{x}" cy="{y}" r="27" fill="{"#2ecc71" if ok else "#e74c3c"}"/>' + txt(x, y + 13, "✓" if ok else "✗", 36, "#fff")
    out += txt(880, 150, f"{ms}:{ls}", 64, GOLD)
    return out


def kick_anim(t, tk, k, p, wob):
    """Ein Elfmeter: Schütze unten, Ball fliegt ab tk, Torwart taucht."""
    key, team, res, tx, ty, dirn, name, num = k
    dudek = team == "M"
    kcol = LIV_K if dudek else MIL_K
    dive = ease_out((t - tk - 0.12) / 0.35) if t > tk + 0.12 else 0
    if res == "goal":
        dive *= 0.8
    reach = 230 if res == "saved" else 200
    kx = 540 + dirn * reach * dive
    u = clamp((t - tk) / 0.42)
    if res == "saved" and t > tk + 0.42:
        v = clamp((t - tk - 0.42) / 0.7)
        bx, by, br = tx - dirn * 300 * v, ty + 380 * v - 250 * math.sin(v * math.pi), 38 + 12 * v
    else:
        bx, by, br = lerp(540, tx, ease_out(u)), lerp(1180, ty, ease_out(u)), lerp(60, 34, u)
    shooter_y = 1330 + (1 - smooth((t - tk + 0.8) / 0.6)) * 0
    out = f'<g transform="translate({kx:.0f} 700) scale({-1 if dirn > 0 else 1} 1) translate({-kx:.0f} -700)">'            + keeper_front(kx, 700, dive, t, wob if dudek else 6, p, kcol) + '</g>'
    out += txt(kx, 540 - 90 * (1 - dive), "DUDEK" if dudek else "DIDA", 34, "#fff", 800,
               extra='stroke="#000" stroke-width="7" paint-order="stroke"') if dive < 0.3 else ""
    col = WHITE if team == "M" else RED
    out += (f'<g opacity="{1 - smooth((t - tk) / 0.4) * 0.6:.2f}"><circle cx="540" cy="{shooter_y:.0f}" r="70" fill="{col}" stroke="{"#111" if team == "M" else "#fff"}" stroke-width="8"/>'
            + txt(540, shooter_y + 22, str(num), 66, "#111" if team == "M" else "#fff") + '</g>'
            + otxt(540, shooter_y + 135, name, 50, "#fff", sw=9))
    out += ball(bx, by, br, t * 700 * (u > 0), f"{p}k{num}")
    if t > tk + 0.42:
        lab, c = {"goal": ("TOR", "#2ecc71"), "saved": ("GEHALTEN!", GOLD), "over": ("DRÜBER!", "#e74c3c")}[res]
        out += pop(540, 1010, tk + 0.42, t, f'<rect x="-230" y="-60" width="460" height="120" rx="34" fill="{c}" stroke="{NAVY}" stroke-width="8"/>'
                   + txt(0, 24, lab, 62, NAVY), 0.35, rot=-4)
    return out


def s_shootout(t, d, p):
    times = [wt(p, k[0], d * (0.3 + 0.08 * i)) + 0.25 for i, k in enumerate(KICKS)]
    cur = -1
    for i, tk in enumerate(times):
        if t >= tk - 0.9:
            cur = i
    n = sum(1 for tk in times if t > tk + 0.45)
    if cur < 0:
        body = (keeper_front(540 + math.sin(t * 2.4) * 140, 700, 0, t, 34, p, LIV_K)
                + pop(540, 1200, 0.3, t, otxt(0, 0, "DUDEK", 80, LIV_K, sw=12) + otxt(0, 80, "der Gummimann", 54, "#fff", sw=9)))
    else:
        body = kick_anim(t, times[cur], KICKS[cur], p, 30)
    return defs_common(p) + goal_front(t) + body + ticker(n, p) + vignette(p)


SHEVA = ("Schewtschenko", "M", "saved", 470, 640, -1, "SCHEWTSCHENKO", 7)


def s_save(t, d, p):
    ts = wt(p, "hält", 1.0) - 0.45
    k = ts + 1.9
    if t < k:
        scene = goal_front(t) + kick_anim(t, ts, SHEVA, p, 30)
        done = t > ts + 0.45
        scene += ticker(len(KICKS), p, SHEVA if done else None)
    else:
        w = ease_out((t - k) / 0.8)
        scene = (goal_front(t) + f'<rect width="{W}" height="{H}" fill="{RED}" opacity="{w:.2f}"/>' + confetti(t - k, 70)
                 + f'<g transform="translate(540 {1300 - 520*w:.0f}) scale({0.9*w:.2f})"><circle cx="0" cy="-120" r="360" fill="url(#{p}glow)" opacity="0.7"/>{trophy(p)}</g>'
                 + pop(540, 1240, k + 0.5, t, otxt(0, 0, "CHAMPION!", 120, GOLD, sw=14))
                 + pop(540, 1360, k + 0.8, t, otxt(0, 0, "3:2 i.E.", 64, "#fff", sw=10)))
    return defs_common(p) + scene + vignette(p)


def star_pts(ro, ri):
    return " ".join(f"{(ro if i % 2 == 0 else ri)*math.cos(math.radians(i*18)):.0f},"
                    f"{(ro if i % 2 == 0 else ri)*math.sin(math.radians(i*18))*0.55:.0f}" for i in range(20))


def s_outro(t, d, p):
    by = 470 - abs(math.sin(t * 3.2)) * 170
    sq = 1 - 0.15 * (1 - abs(math.sin(t * 3.2))) ** 6
    return (f'<defs><radialGradient id="{p}bg" cx="50%" cy="35%" r="80%"><stop offset="0" stop-color="#1f8a4c"/>'
            f'<stop offset="1" stop-color="#062615"/></radialGradient></defs><rect width="{W}" height="{H}" fill="url(#{p}bg)"/>'
            + f'<ellipse cx="540" cy="570" rx="{90 - abs(math.sin(t*3.2))*40:.0f}" ry="16" fill="#000" opacity="0.3"/>'
            + f'<g transform="translate(540 {by:.0f}) scale(1 {sq:.2f}) translate(-540 {-by:.0f})">{ball(540, by, 95, t*100, p+"b")}</g>'
            + pop(540, 780, 0.2, t, otxt(0, 0, "DAS WUNDER", 104, "#fff", sw=12) + otxt(0, 115, "VON ISTANBUL", 104, GOLD, sw=12))
            + pop(540, 1110, d * 0.45, t, f'<rect x="-420" y="-70" width="840" height="140" rx="70" fill="#fff"/>'
                  + txt(0, 20, "Besseres Comeback? 👇", 56, NAVY, 900))
            + pop(540, 1290, d * 0.6, t, txt(0, 0, "@footyinfos", 60, GOLD, 800)))


CHEERS = (4, 5, 6, 9)
SCENES = [s_hook, s_istanbul, s_milan, s_halftime, s_gerrard, s_smicer, s_alonso, s_dudek, s_shootout, s_save, s_outro]
WIPES = ["circle", "slide", "ball", "circle", "slide", "slide", "ball", "circle", "ball", "circle"]
