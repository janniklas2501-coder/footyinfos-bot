"""Torabschluss als „Kamera hinter dem Schützen“: dieselben Positionen wie in der Taktikansicht,
perspektivisch projiziert, mit animierten Männchen (Laufen, Schuss, Kopfball, Jubel) und Torwart-Parade."""
import math
from gfx import W, H, GOLD, NAVY, txt, otxt, ball, clamp, ease_out, kf, kf_lin, lum, GOAL_Y

F = 1720.0        # Brennweite
HOR = 420.0       # Horizont (Bildschirm-y)
CAM_H = 95.0      # Kamerahöhe (Welt-Einheiten)
BAR = 55.0        # Torlatte
PLAYER = 40.0     # Spielergröße
BALL_H = 80.0     # Ballhöhe h=1 -> 80 Einheiten
GX0, GX1 = 455, 625


class Cam:
    def __init__(self, cx, cy):
        self.cx, self.cy = cx, cy
        self.f = 540.0 * (cy - GOAL_Y) / (GX1 - GX0)   # Tor immer ~540 px breit

    def z(self, y):
        return self.cy - y

    def p(self, x, y, h=0.0):
        z = max(25.0, self.cy - y)
        return 540 + self.f * (x - self.cx) / z, HOR + self.f * (CAM_H - h) / z, self.f / z


def ground(cam, t, p):
    out = [f'<rect width="{W}" height="{H}" fill="#0c1424"/>']
    # Tribüne hinter dem Tor
    yb = GOAL_Y - 90
    _, gy, s = cam.p(540, yb, 0)
    _, ty, _ = cam.p(540, yb, 260)
    out.append(f'<rect x="0" y="{ty:.0f}" width="{W}" height="{gy-ty+2:.0f}" fill="#1b2238"/>')
    rows = 6
    for r in range(rows):
        yy = ty + (gy - ty) * (r + 0.5) / rows
        for i in range(30):
            x = i * 38 + (r % 2) * 19 + math.sin(t * 5 + i + r) * 2
            out.append(f'<circle cx="{x:.0f}" cy="{yy + math.sin(t*6+i*1.3+r)*3:.0f}" r="{s*5:.1f}" '
                       f'fill="{["#c8102e", "#f4f4f4", "#ffd23f", "#2b6cb0", "#8a0b20"][(i*3+r) % 5]}" opacity="0.85"/>')
    # Rasen mit Streifen
    out.append(f'<rect x="0" y="{gy:.0f}" width="{W}" height="{H-gy:.0f}" fill="#2a8f4a"/>')
    y = yb
    k = 0
    while y < cam.cy - 40:
        _, a, _ = cam.p(540, y, 0)
        _, b, _ = cam.p(540, min(y + 60, cam.cy - 40), 0)
        if k % 2 == 0:
            out.append(f'<rect x="0" y="{a:.1f}" width="{W}" height="{b-a:.1f}" fill="#33a157"/>')
        y += 60; k += 1

    def line(x1, y1, x2, y2):
        y1, y2 = min(y1, cam.cy - 40), min(y2, cam.cy - 40)
        a, b = cam.p(x1, y1), cam.p(x2, y2)
        return f'<line x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}" stroke="#fff" stroke-width="{max(2, 5*a[2]/4):.1f}" opacity="0.9"/>'
    for seg in [(-400, GOAL_Y, 1480, GOAL_Y), (250, GOAL_Y, 250, GOAL_Y + 300), (830, GOAL_Y, 830, GOAL_Y + 300),
                (250, GOAL_Y + 300, 830, GOAL_Y + 300), (390, GOAL_Y, 390, GOAL_Y + 100), (690, GOAL_Y, 690, GOAL_Y + 100),
                (390, GOAL_Y + 100, 690, GOAL_Y + 100)]:
        out.append(line(*seg))
    sx, sy, s = cam.p(540, GOAL_Y + 210)
    out.append(f'<ellipse cx="{sx:.1f}" cy="{sy:.1f}" rx="{6*s:.1f}" ry="{2.5*s:.1f}" fill="#fff"/>')
    return "".join(out)


def goal_back(cam, ripple):
    d = 35 + ripple * 14
    pts = lambda x, y, h: "%.1f,%.1f" % cam.p(x, y, h)[:2]
    net = (f'<polygon points="{pts(GX0, GOAL_Y, BAR)} {pts(GX1, GOAL_Y, BAR)} {pts(GX1 - 8, GOAL_Y - d, BAR*0.8)} '
           f'{pts(GX1 - 8, GOAL_Y - d, 0)} {pts(GX0 + 8, GOAL_Y - d, 0)} {pts(GX0 + 8, GOAL_Y - d, BAR*0.8)}" fill="#ffffff" fill-opacity="0.16"/>')
    for i in range(1, 12):
        x = GX0 + (GX1 - GX0) * i / 12
        a, b = cam.p(x, GOAL_Y - d, BAR * 0.8), cam.p(x, GOAL_Y - d, 0)
        net += f'<line x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}" stroke="#fff" stroke-width="1.5" opacity="0.45"/>'
    for j in range(1, 6):
        h = BAR * 0.8 * j / 6
        a, b = cam.p(GX0 + 8, GOAL_Y - d, h), cam.p(GX1 - 8, GOAL_Y - d, h)
        net += f'<line x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}" stroke="#fff" stroke-width="1.5" opacity="0.45"/>'
    return net


def goal_front(cam):
    a, b = cam.p(GX0, GOAL_Y, 0), cam.p(GX0, GOAL_Y, BAR)
    c, e = cam.p(GX1, GOAL_Y, 0), cam.p(GX1, GOAL_Y, BAR)
    w = max(5, 2.2 * a[2])
    return (f'<path d="M{a[0]:.1f} {a[1]:.1f} L{b[0]:.1f} {b[1]:.1f} L{e[0]:.1f} {e[1]:.1f} L{c[0]:.1f} {c[1]:.1f}" '
            f'fill="none" stroke="#fff" stroke-width="{w:.1f}" stroke-linejoin="round"/>')


def player(px, py, s, color, num, pose, phase, label=None):
    """Spieler von hinten. Füße bei (px,py), s = Pixel pro Welt-Einheit."""
    k = PLAYER * s / 100.0
    leg = math.sin(phase) * 28
    arm = -math.sin(phase) * 30
    lift = 0
    rl, ll = leg, -leg
    if pose == "kick":
        rl, ll, arm = -55, 10, 40
    elif pose == "head":
        lift, rl, ll, arm = 26, 35, -20, -150
    elif pose == "cheer":
        lift, rl, ll, arm = 10 + 8 * abs(math.sin(phase)), 15, -15, -165
    shorts = "#1b1b1b" if lum(color) > 0.6 else "#ffffff"
    numc = "#111" if lum(color) > 0.6 else "#fff"
    g = (f'<g transform="translate({px:.1f} {py:.1f}) scale({k:.3f})">'
         f'<ellipse cx="0" cy="0" rx="20" ry="5" fill="#000" opacity="0.3"/>'
         f'<g transform="translate(0 {-lift})">'
         f'<rect x="-13" y="-44" width="11" height="44" rx="5" fill="#f1c39b" transform="rotate({ll:.0f} -7 -44)"/>'
         f'<rect x="2" y="-44" width="11" height="44" rx="5" fill="#f1c39b" transform="rotate({rl:.0f} 7 -44)"/>'
         f'<rect x="-15" y="-52" width="30" height="16" rx="5" fill="{shorts}"/>'
         f'<rect x="-28" y="-80" width="9" height="34" rx="4.5" fill="{color}" transform="rotate({arm:.0f} -23 -78)"/>'
         f'<rect x="19" y="-80" width="9" height="34" rx="4.5" fill="{color}" transform="rotate({-arm:.0f} 23 -78)"/>'
         f'<rect x="-19" y="-84" width="38" height="38" rx="12" fill="{color}" stroke="#000" stroke-opacity="0.15" stroke-width="2"/>'
         f'<text x="0" y="-56" font-family="Montserrat" font-weight="900" font-size="20" fill="{numc}" text-anchor="middle">{num}</text>'
         f'<circle cx="0" cy="-95" r="12" fill="#f1c39b"/><path d="M-12 -95 A12 12 0 0 1 12 -95 L12 -90 Q0 -86 -12 -90Z" fill="#3b2a20"/>'
         f'</g></g>')
    if label:
        g += (f'<g transform="translate({px:.1f} {py - (PLAYER + 14) * s - lift*k:.1f})">'
              f'<rect x="{-len(label)*11-16}" y="-22" width="{len(label)*22+32}" height="40" rx="20" fill="{NAVY}" stroke="{GOLD}" stroke-width="3"/>'
              + txt(0, 6, label, 24, "#fff", 800) + '</g>')
    return g


def events(spec):
    """Ballkontakte aus den Keyframes ableiten: (u, Token-Index, 'kick'|'head')."""
    if spec.get("touch_events"):
        return spec["touch_events"]
    bp = spec["ball"]
    ev = []
    for i in range(1, len(bp) - 1):
        u, x, y, h = bp[i]
        v0 = (x - bp[i - 1][1], y - bp[i - 1][2])
        v1 = (bp[i + 1][1] - x, bp[i + 1][2] - y)
        if math.hypot(*v1) < 8:
            continue
        best, bd = None, 70
        for j, tk in enumerate(spec["tokens"]):
            v = tk.get("vis", (0, 1))
            if not v[0] <= u <= v[1] or tk.get("keeper"):
                continue
            px, py = kf(tk["path"], u)
            dd = math.hypot(px - x, py - y)
            if dd < bd:
                best, bd = j, dd
        if best is not None:
            ev.append((u, best, "head" if h > 0.2 else "kick"))
    return ev


def finish_view(spec, u, t, p, ripple, cam_xy):
    cam = Cam(*cam_xy)
    gu = spec["goal_u"]
    ev = events(spec)
    bx, by, bh = kf_lin(spec["ball"], u)
    ents = []
    for j, tk in enumerate(spec["tokens"]):
        v = tk.get("vis", (0, 1))
        if not v[0] <= u <= v[1]:
            continue
        x, y = kf(tk["path"], u)
        if cam.z(y) < 150 and not any(e[1] == j for e in ev):
            continue
        x2, y2 = kf(tk["path"], min(1, u + 0.01))
        moving = math.hypot(x2 - x, y2 - y) > 0.6
        ents.append((y, "p", j, x, moving))
    ents.append((by, "b", None, bx, False))
    ents.sort(key=lambda e: e[0])          # weit weg zuerst
    out = ground(cam, t, p) + goal_back(cam, ripple)
    if by < GOAL_Y:                         # Ball im Netz: hinter den Pfosten
        out += draw_ball(cam, bx, by, bh, t, p)
    out += goal_front(cam)
    for y, kind, j, x, moving in ents:
        if kind == "b":
            if by >= GOAL_Y:
                out += draw_ball(cam, bx, by, bh, t, p)
            continue
        tk = spec["tokens"][j]
        px, py, s = cam.p(x, y)
        if tk.get("keeper"):
            from episode_istanbul import keeper_front
            # Parade Richtung Ball, sobald der Schuss unterwegs ist
            g_ref = gu if gu <= 1 else spec.get("sync", (None, 0.62))[1]
            shot = max([e[0] for e in ev if e[0] < g_ref and not spec["tokens"][e[1]].get("keeper")] or [0])
            tx = kf_lin(spec["ball"], min(1.0, g_ref))[0]
            dive = ease_out((u - shot - 0.02) / max(0.05, (g_ref - shot) * 0.8)) if u > shot + 0.02 else 0
            if spec.get("keeper_dive") is not None:
                dive = spec["keeper_dive"](u)
            side = 1 if tx > x else -1
            k = PLAYER * s / 285.0
            out += (f'<g transform="translate({px:.1f} {py:.1f}) scale({k * (-side):.3f} {k:.3f})">'
                    + keeper_front(0, -130, dive, t, 8, p, tk["color"]) + '</g>')
            continue
        pose, ph = "run", (t * 11 + j) if moving else 0
        for eu, ej, kindk in ev:
            if ej == j and eu - 0.035 <= u <= eu + 0.03:
                pose = kindk
        if gu <= 1 and u > gu + 0.04 and tk["color"] == spec.get("att_color"):
            pose, ph = "cheer", t * 9 + j
        lab = tk.get("label") if tk.get("label") and tk["label_u"][0] <= u <= tk["label_u"][1] else None
        out += player(px, py, s, tk["color"], tk["num"], pose, ph, lab)
    return out


def draw_ball(cam, x, y, h, t, p):
    gx, gy, s = cam.p(x, y, 0)
    bx, byy, _ = cam.p(x, y, h * BALL_H)
    r = max(6, 1.6 * s * 2.2)
    return (f'<ellipse cx="{gx:.1f}" cy="{gy:.1f}" rx="{r*0.9:.1f}" ry="{r*0.3:.1f}" fill="#000" opacity="0.3"/>'
            + ball(bx, byy - r, r, t * 700, p + "pb"))
