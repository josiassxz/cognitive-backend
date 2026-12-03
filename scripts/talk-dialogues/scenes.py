"""Cenários ilustrados do Talk (um por lugar), em vetor, exportados como WebP.

Cada lugar tem duas camadas de 1920x1080 que o app empilha com os personagens no meio:
  <lugar>.webp        fundo (sala, rua, paisagem), levemente desfocado no que está longe
  <lugar>-front.webp  primeiro plano transparente (balcão, mesa, painel) que esconde o peito
                      dos personagens: a borda de cima fica por volta de y = 0.80 da altura.
O app sempre mostra o palco com proporção entre 4:3 e 16:9 e escala pela ALTURA, então as
alturas daqui valem na tela: personagens em pé entre ~0.30 e 0.80; o que importa fica no centro.

Uso: uv run python scenes.py [lugar ...]   (sem argumentos: todos)
Renderiza com o Chrome sem janela (filtros e gradientes completos) e converte com o ImageMagick.
"""
import math, os, random, subprocess, sys, tempfile

W, H = 1920, 1080
OUT = "out/media/talk/scenes"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
FLOOR = 760  # linha do chão nos interiores
TOP = 864    # borda de cima do primeiro plano (0.80 H)


# ---------------------------------------------------------------- primitivas
def rect(x, y, w, h, fill, rx=0, extra=""):
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" fill="{fill}" {extra}/>'


def circ(x, y, r, fill, extra=""):
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{fill}" {extra}/>'


def ell(x, y, rx, ry, fill, extra=""):
    return f'<ellipse cx="{x:.1f}" cy="{y:.1f}" rx="{rx:.1f}" ry="{ry:.1f}" fill="{fill}" {extra}/>'


def poly(pts, fill, extra=""):
    return f'<polygon points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in pts)}" fill="{fill}" {extra}/>'


def path(d, fill, extra=""):
    return f'<path d="{d}" fill="{fill}" {extra}/>'


def line(x1, y1, x2, y2, stroke, w=2, extra=""):
    return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{stroke}" stroke-width="{w}" stroke-linecap="round" {extra}/>'


class Defs:
    def __init__(self):
        self.items, self.n = [], 0

    def lin(self, stops, x1=0, y1=0, x2=0, y2=1):
        self.n += 1
        gid = f"g{self.n}"
        st = "".join(f'<stop offset="{o}" stop-color="{c}" stop-opacity="{a}"/>' for o, c, a in _stops(stops))
        self.items.append(f'<linearGradient id="{gid}" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}">{st}</linearGradient>')
        return f"url(#{gid})"

    def rad(self, stops, cx=0.5, cy=0.5, r=0.5):
        self.n += 1
        gid = f"g{self.n}"
        st = "".join(f'<stop offset="{o}" stop-color="{c}" stop-opacity="{a}"/>' for o, c, a in _stops(stops))
        self.items.append(f'<radialGradient id="{gid}" cx="{cx}" cy="{cy}" r="{r}">{st}</radialGradient>')
        return f"url(#{gid})"

    def svg(self):
        blur = "".join(f'<filter id="b{b}" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="{b}"/></filter>' for b in (2, 4, 8, 16, 30))
        return f"<defs>{blur}{''.join(self.items)}</defs>"


def _stops(stops):
    for s in stops:
        if len(s) == 2:
            yield s[0], s[1], 1
        else:
            yield s


def blur(content, b):
    return f'<g filter="url(#b{b})">{content}</g>'


def glow(D, x, y, r, color, a=0.55):
    return circ(x, y, r, D.rad([(0, color, a), (0.45, color, a * 0.35), (1, color, 0)]))


def shade(hexc, k):
    """k < 0 escurece, k > 0 clareia."""
    hexc = hexc.lstrip("#")
    r, g, b = (int(hexc[i:i + 2], 16) for i in (0, 2, 4))
    if k < 0:
        r, g, b = (int(c * (1 + k)) for c in (r, g, b))
    else:
        r, g, b = (int(c + (255 - c) * k) for c in (r, g, b))
    return f"#{r:02x}{g:02x}{b:02x}"


# ---------------------------------------------------------------- peças de cenário
def sky(D, top="#8ec5e8", bottom="#f3e3c8", h=H):
    return rect(0, 0, W, h, D.lin([(0, top), (1, bottom)]))


def clouds(rnd, y0=80, y1=320, n=6, color="#ffffff", a=0.8):
    out = []
    for _ in range(n):
        x, y, s = rnd.uniform(-100, W), rnd.uniform(y0, y1), rnd.uniform(0.6, 1.4)
        for dx, dy, r in ((0, 0, 46), (50, -18, 56), (110, 0, 44), (60, 14, 50)):
            out.append(ell(x + dx * s, y + dy * s, r * s * 1.4, r * s * 0.8, color, f'opacity="{a}"'))
    return "".join(out)


def skyline(rnd, base, color, hmin=120, hmax=420, lit=None, x0=-40, x1=W + 40):
    out, x = [], x0
    while x < x1:
        w = rnd.uniform(70, 170)
        h = rnd.uniform(hmin, hmax)
        out.append(rect(x, base - h, w, h + 4, color))
        if rnd.random() < 0.3:
            out.append(rect(x + w * 0.4, base - h - 40, 6, 40, color))
        if lit:
            for wy in range(int(base - h + 20), int(base - 20), 34):
                for wx in range(int(x + 12), int(x + w - 20), 26):
                    if rnd.random() < 0.45:
                        out.append(rect(wx, wy, 12, 16, lit, extra=f'opacity="{rnd.uniform(0.35, 0.9):.2f}"'))
        x += w + rnd.uniform(-10, 14)
    return "".join(out)


def hills(D, base, colors, rnd, amp=60):
    out = []
    for i, c in enumerate(colors):
        y = base - 40 * (len(colors) - i)
        pts = [(-20, H)]
        for x in range(-20, W + 80, 80):
            pts.append((x, y - amp * (0.5 + 0.5 * math.sin(x / (180 + 70 * i) + i * 1.7 + rnd.random() * 0.4))))
        pts.append((W + 20, H))
        out.append(poly(pts, c))
    return "".join(out)


def tree(x, y, s, trunk, leaf, leaf2=None):
    leaf2 = leaf2 or shade(leaf, 0.12)
    return (rect(x - 9 * s, y - 120 * s, 18 * s, 125 * s, trunk, 4)
            + circ(x - 40 * s, y - 150 * s, 62 * s, leaf)
            + circ(x + 42 * s, y - 160 * s, 66 * s, leaf)
            + circ(x, y - 215 * s, 78 * s, leaf2)
            + circ(x - 10 * s, y - 120 * s, 50 * s, leaf))


def pine(x, y, s, c):
    return "".join(poly([(x, y - (60 + 70 * i) * s - 90 * s), (x - (70 - 14 * i) * s, y - (60 + 70 * i) * s + 10 * s), (x + (70 - 14 * i) * s, y - (60 + 70 * i) * s + 10 * s)], c) for i in range(4)) + rect(x - 7 * s, y - 70 * s, 14 * s, 70 * s, shade(c, -0.4))


def wall(D, color, y1=FLOOR, panel=None):
    out = rect(0, 0, W, y1, D.lin([(0, shade(color, -0.12)), (0.6, color), (1, shade(color, 0.05))]))
    if panel:  # lambri
        out += rect(0, y1 - 230, W, 230, panel) + rect(0, y1 - 236, W, 10, shade(panel, 0.18))
        for x in range(40, W, 180):
            out += rect(x, y1 - 205, 140, 170, "none", 6, f'stroke="{shade(panel, -0.18)}" stroke-width="4"')
    return out


def floor_planks(D, color, y0=FLOOR):
    out = rect(0, y0, W, H - y0, D.lin([(0, shade(color, -0.2)), (1, color)]))
    for i in range(1, 9):
        y = y0 + (H - y0) * (i / 9) ** 1.6
        out += line(0, y, W, y, shade(color, -0.25), 2, 'opacity="0.5"')
    return out


def floor_tiles(D, a, b, y0=FLOOR):
    out = rect(0, y0, W, H - y0, a)
    rows = 7
    for r in range(rows):
        ya, yb = y0 + (H - y0) * (r / rows) ** 1.5, y0 + (H - y0) * ((r + 1) / rows) ** 1.5
        n = 10 + r * 2
        for c in range(n):
            if (r + c) % 2 == 0:
                xa, xb = W * c / n, W * (c + 1) / n
                out += poly([(xa, ya), (xb, ya), (xb, yb), (xa, yb)], b)
    return out


def window(D, x, y, w, h, scene, frame="#f4efe6", mull=True, rnd=None):
    """scene: função (D) -> conteúdo do lado de fora, recortado na janela."""
    D.n += 1
    cid = f"c{D.n}"
    D.items.append(f'<clipPath id="{cid}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6"/></clipPath>')
    out = f'<g clip-path="url(#{cid})">{scene(D)}</g>'
    out += rect(x, y, w, h, D.lin([(0, "#ffffff", 0.18), (0.5, "#ffffff", 0), (1, "#ffffff", 0.08)], 0, 0, 1, 1), 6)
    out += rect(x - 14, y - 14, w + 28, h + 28, "none", 10, f'stroke="{frame}" stroke-width="16"')
    if mull:
        out += rect(x + w / 2 - 5, y, 10, h, frame) + rect(x, y + h * 0.45, w, 10, frame)
    out += rect(x - 30, y + h + 10, w + 60, 18, shade(frame, -0.08), 4)
    return out


def outside_street(D, rnd, night=False):
    def f(D):
        top, bot = ("#1b2340", "#3c3a5c") if night else ("#9fd0ee", "#f6e7cf")
        o = sky(D, top, bot)
        o += blur(skyline(rnd, 700, "#5d6f8a" if not night else "#232a45", 200, 520, "#ffd98a" if night else None), 4)
        o += blur(rect(0, 620, W, 400, "#8f8c88" if not night else "#2a2b38"), 2)
        for x in range(0, W, 260):
            o += blur(tree(x + rnd.uniform(0, 80), 650, 0.9, "#6b5040", "#6f9b5a" if not night else "#2d4236"), 4)
        return o
    return f


def outside_green(D, rnd):
    def f(D):
        o = sky(D, "#a9d8f0", "#eef3da")
        o += blur(hills(D, 760, ["#a8c79a", "#8cb57c", "#77a568"], rnd), 4)
        for x in range(-50, W, 210):
            o += blur(tree(x + rnd.uniform(0, 60), 700, rnd.uniform(0.8, 1.2), "#6b5040", "#5f9050"), 4)
        return o
    return f


def pendant(D, x, y, color="#2f2a26", light="#ffd59a", cord=0):
    return (line(x, cord, x, y - 40, "#2b2622", 3)
            + glow(D, x, y + 30, 260, light, 0.35)
            + path(f"M{x - 60},{y + 10} Q{x},{y - 70} {x + 60},{y + 10} Z", color)
            + ell(x, y + 10, 60, 10, shade(light, 0.2)))


def shelf(D, rnd, x, y, w, wood="#7a5539", items="jars"):
    out = rect(x, y, w, 16, wood, 3) + rect(x, y + 16, w, 6, shade(wood, -0.3), 2)
    cx = x + 14
    while cx < x + w - 40:
        if items == "jars":
            iw, ih = rnd.uniform(34, 52), rnd.uniform(46, 80)
            c = rnd.choice(["#c98b5a", "#8a5a3c", "#e6d2b0", "#6f8f74", "#d9a441", "#b55d4c"])
            out += rect(cx, y - ih, iw, ih, c, 7) + rect(cx + 3, y - ih - 8, iw - 6, 10, shade(c, -0.3), 3) + rect(cx + 6, y - ih * 0.6, iw - 12, ih * 0.3, "#f6efe2", 3, 'opacity="0.8"')
        elif items == "bottles":
            iw, ih = rnd.uniform(22, 30), rnd.uniform(80, 120)
            c = rnd.choice(["#2f6b4f", "#7a3b2e", "#c7a24a", "#3b4f7a", "#9b6b3a", "#6e2c4f"])
            out += rect(cx, y - ih * 0.7, iw, ih * 0.7, c, 6, 'opacity="0.95"') + rect(cx + iw * 0.32, y - ih, iw * 0.36, ih * 0.34, c, 3) + rect(cx + 3, y - ih * 0.5, iw - 6, ih * 0.22, "#efe6d2", 2, 'opacity="0.85"')
        elif items == "books":
            iw, ih = rnd.uniform(16, 30), rnd.uniform(70, 110)
            c = rnd.choice(["#8a3b34", "#2f5d6b", "#c49a3c", "#4b6b3a", "#6b4b7a", "#d0c2a4", "#2e3a52", "#b4603a"])
            tilt = rnd.random() < 0.08
            out += rect(cx, y - ih, iw, ih, c, 2, f'transform="rotate({-8 if tilt else 0} {cx} {y})"') + rect(cx + 3, y - ih + 12, iw - 6, 5, shade(c, 0.35), 1)
            iw -= 2
        elif items == "boxes":
            iw, ih = rnd.uniform(60, 110), rnd.uniform(50, 90)
            c = rnd.choice(["#c9a27a", "#b98f66", "#d8b892", "#a77d58"])
            out += rect(cx, y - ih, iw, ih, c, 3) + rect(cx, y - ih, iw, 10, shade(c, -0.12), 2)
        elif items == "plates":
            iw = rnd.uniform(50, 70)
            out += ell(cx + iw / 2, y - iw / 2, iw / 2, iw / 2, "#f2ede4") + ell(cx + iw / 2, y - iw / 2, iw / 3.2, iw / 3.2, "#e2dacd")
        cx += iw + rnd.uniform(4, 14)
    return out


def plant(x, y, s=1.0, pot="#c86f4a", leaf="#4f8a57"):
    out = ""
    for i, a in enumerate(range(-70, 80, 20)):
        r = math.radians(a)
        lx, ly = x + math.sin(r) * 70 * s, y - 60 * s - math.cos(r) * 90 * s
        out += ell(lx, ly, 18 * s, 52 * s, shade(leaf, 0.12 * (i % 2)), f'transform="rotate({a} {lx} {ly})"')
    return out + poly([(x - 46 * s, y - 70 * s), (x + 46 * s, y - 70 * s), (x + 34 * s, y), (x - 34 * s, y)], pot) + rect(x - 50 * s, y - 80 * s, 100 * s, 16 * s, shade(pot, -0.1), 4)


def frame_art(D, rnd, x, y, w, h, frame="#3b2f28"):
    inner = rect(x, y, w, h, rnd.choice(["#e9d8b8", "#cfe0e6", "#efe1d3"]))
    for _ in range(3):
        inner += circ(x + rnd.uniform(0.2, 0.8) * w, y + rnd.uniform(0.3, 0.8) * h, rnd.uniform(0.12, 0.3) * min(w, h), rnd.choice(["#d48a5a", "#6f9b8a", "#e1b65a", "#7d6aa0", "#c8574a"]), 'opacity="0.85"')
    return inner + rect(x, y, w, h, "none", 2, f'stroke="{frame}" stroke-width="12"') + rect(x + 10, y + 10, w - 20, h - 20, "none", 0, 'stroke="#ffffff" stroke-opacity="0.5" stroke-width="3"')


def rays(D, x, y, color="#fff3d6", a=0.18, spread=420, length=1100):
    return poly([(x, y), (x + spread, y + length), (x + spread + 320, y + length), (x + 160, y)], D.lin([(0, color, a), (1, color, 0)]))


def bunting(rnd, x0, y0, x1, y1, sag=60):
    out = f'<path d="M{x0},{y0} Q{(x0 + x1) / 2},{max(y0, y1) + sag} {x1},{y1}" stroke="#4a3a30" stroke-width="3" fill="none"/>'
    n = int(abs(x1 - x0) / 60)
    for i in range(1, n):
        t = i / n
        x = (1 - t) ** 2 * x0 + 2 * (1 - t) * t * (x0 + x1) / 2 + t * t * x1
        y = (1 - t) ** 2 * y0 + 2 * (1 - t) * t * (max(y0, y1) + sag) + t * t * y1
        out += poly([(x - 20, y), (x + 20, y), (x, y + 44)], rnd.choice(["#e2574c", "#f2b63c", "#4aa3a2", "#6c7fd8", "#f08a5d"]))
    return out


def fairy(rnd, x0, y0, x1, sag, color="#ffd27a"):
    out = f'<path d="M{x0},{y0} Q{(x0 + x1) / 2},{y0 + sag} {x1},{y0}" stroke="#3a3330" stroke-width="2" fill="none"/>'
    for i in range(1, 24):
        t = i / 24
        x = (1 - t) ** 2 * x0 + 2 * (1 - t) * t * (x0 + x1) / 2 + t * t * x1
        y = (1 - t) ** 2 * y0 + 2 * (1 - t) * t * (y0 + sag) + t * t * y0
        out += circ(x, y + 6, 16, color, 'opacity="0.25"') + circ(x, y + 6, 6, color)
    return out


def vignette(D, a=0.35):
    return rect(0, 0, W, H, D.rad([(0.55, "#000000", 0), (1, "#000000", a)], 0.5, 0.45, 0.75))


# ---------------------------------------------------------------- primeiros planos
def counter(D, top, front, y=TOP, lip=True, items=""):
    out = rect(0, y + 22, W, H - y, D.lin([(0, front), (1, shade(front, -0.25))]))
    out += rect(0, y, W, 28, D.lin([(0, shade(top, 0.15)), (1, top)]), 4)
    if lip:
        out += rect(0, y + 28, W, 6, shade(front, -0.35))
    return out + items


def table_front(D, top, y=TOP):
    return rect(-20, y, W + 40, H - y, D.lin([(0, shade(top, 0.1)), (0.08, top), (1, shade(top, -0.3))]), 18) + rect(-20, y, W + 40, 8, shade(top, 0.3), 4, 'opacity="0.6"')


def cup(x, y, s=1.0, c="#f4efe8", coffee="#5a3a28"):
    return (ell(x, y + 4 * s, 58 * s, 12 * s, "#000000", 'opacity="0.15"') + ell(x, y, 54 * s, 11 * s, shade(c, -0.08))
            + path(f"M{x - 32 * s},{y - 62 * s} L{x + 32 * s},{y - 62 * s} L{x + 26 * s},{y - 4 * s} Q{x},{y + 4 * s} {x - 26 * s},{y - 4 * s} Z", c)
            + ell(x, y - 62 * s, 32 * s, 8 * s, coffee) + path(f"M{x + 30 * s},{y - 50 * s} q{26 * s},{4 * s} {14 * s},{30 * s}", "none", f'stroke="{c}" stroke-width="{8 * s}"'))


def steam(x, y, s=1.0):
    return "".join(f'<path d="M{x + dx},{y} q-14,-30 0,-60 q14,-30 0,-60" stroke="#ffffff" stroke-width="{5 * s}" fill="none" opacity="0.35" stroke-linecap="round"/>' for dx in (-12 * s, 10 * s))


# ---------------------------------------------------------------- os lugares
def sc_cafe(D, rnd):
    b = wall(D, "#e9d3b5", panel="#7b5a43")
    b += window(D, 1160, 150, 560, 430, outside_street(D, rnd), "#f3ece1", rnd=rnd) + rays(D, 1180, 150, a=0.2)
    b += shelf(D, rnd, 120, 300, 720, items="jars") + shelf(D, rnd, 120, 470, 720, items="plates")
    b += rect(260, 120, 420, 110, "#2c2a28", 8) + "".join(rect(290 + i * 130, 150, 90, 8, "#efe7da", 3) + rect(290 + i * 130, 175, 70, 6, "#cfc6b8", 3) for i in range(3))
    b += plant(980, FLOOR - 10, 1.3) + plant(1820, FLOOR, 1.1, "#e0c9a6", "#5d9a64")
    b += floor_planks(D, "#9b6e4c")
    for x in (520, 1000, 1500):
        b += pendant(D, x, 120)
    f = counter(D, "#c79a6b", "#6f4a33", items=cup(380, TOP + 6, 1.0) + steam(380, TOP - 70) + cup(1600, TOP + 6, 0.9, "#dfe9ea") + rect(780, TOP - 150, 210, 160, "#4c4f52", 14) + rect(800, TOP - 130, 170, 60, "#2a2c2e", 8) + circ(885, TOP - 40, 18, "#c0c4c7"))
    return b, f


def sc_restaurant(D, rnd):
    b = wall(D, "#6b2f2c", panel="#3a2220")
    for x in (220, 1500):
        b += frame_art(D, rnd, x, 210, 260, 200, "#c4a067")
    b += window(D, 700, 170, 520, 380, outside_street(D, rnd, night=True), "#3a2220", rnd=rnd)
    b += floor_tiles(D, "#3b2a24", "#4a352d")
    for x in (360, 1560):
        b += blur(rect(x - 150, 600, 300, 18, "#f2ece1", 4) + rect(x - 140, 618, 280, 150, "#efe8dc", 2), 4) + blur(circ(x, 560, 14, "#ffd27a") + glow(D, x, 560, 90, "#ffcf7a", 0.6), 2)
    for x in (480, 960, 1440):
        b += pendant(D, x, 110, "#c4a067", "#ffd59a")
    b += vignette(D, 0.3)
    f = table_front(D, "#f4efe6") + "".join(ell(x, TOP + 60, 120, 26, "#ffffff") + ell(x, TOP + 56, 80, 16, "#ece4d6") for x in (520, 1400)) + rect(950, TOP - 110, 20, 120, "#e8e2d6", 6) + glow(D, 960, TOP - 120, 60, "#ffd27a", 0.7) + ell(960, TOP - 126, 8, 16, "#ffcf6a")
    return b, f


def sc_pub(D, rnd):
    b = wall(D, "#4a3326", panel="#2e1f17")
    b += rect(0, 140, W, 470, "#2c1d15")
    for y in (260, 400, 540):
        b += shelf(D, rnd, 60, y, W - 120, "#6b4a33", "bottles")
    b += rect(820, 100, 280, 70, "#1e1510", 10) + f'<text x="960" y="148" font-family="Georgia" font-size="40" fill="#e8c67a" text-anchor="middle">THE ANCHOR</text>'
    for x in (300, 960, 1620):
        b += pendant(D, x, 90, "#6d4b2a", "#ffc46b")
    b += floor_planks(D, "#4a3121")
    taps = "".join(rect(x - 8, TOP - 120, 16, 110, "#c9a54a", 6) + rect(x - 14, TOP - 140, 28, 34, rnd.choice(["#2f5d3a", "#8a2f2a", "#24345a"]), 6) for x in range(760, 1180, 70))
    f = counter(D, "#7a4f30", "#3d2618", items=taps + rect(300, TOP - 120, 70, 120, "#d9a441", 10, 'opacity="0.9"') + rect(300, TOP - 130, 70, 20, "#fff8e6", 8) + rect(1560, TOP - 100, 60, 100, "#3a1f14", 8, 'opacity="0.9"') + rect(1560, TOP - 106, 60, 14, "#e8dcc4", 6))
    return b, f


def sc_kitchen(D, rnd):
    b = wall(D, "#dfe6e4")
    for y in range(0, FLOOR, 60):  # azulejos
        for x in range(-((y // 60) % 2) * 60, W, 120):
            b += rect(x + 2, y + 2, 116, 56, "#e9efed", 4)
    b += rect(0, 120, W, 40, "#9aa6a8") + "".join(line(x, 160, x, 250 + rnd.uniform(0, 40), "#6f7a7c", 3) + ell(x, 270, 46, 46, "#3a3f42") + rect(x - 6, 220, 12, 30, "#3a3f42") for x in range(300, W - 200, 230))
    b += rect(1300, 300, 520, 330, "#b8c2c4", 10) + rect(1330, 330, 460, 270, "#cfd8da", 8)
    b += floor_tiles(D, "#7c8486", "#8b9395")
    b += blur(steam(600, 520, 2) + steam(1500, 560, 2), 4)
    f = counter(D, "#d6dcde", "#8e989b", items="".join(rect(x, TOP - 70, 160, 70, "#4b5154", 12) + rect(x - 20, TOP - 82, 200, 16, "#5c6366", 6) for x in (260, 1480)) + steam(340, TOP - 90) + steam(1560, TOP - 90) + rect(900, TOP - 20, 220, 22, "#c8a074", 6) + "".join(circ(930 + i * 40, TOP - 30, 14, c) for i, c in enumerate(["#d6473c", "#e9b23a", "#5aa05a", "#f2efe6", "#d6473c"])))
    return b, f


def sc_home(D, rnd, party=False):
    b = wall(D, "#c9d6cf")
    b += window(D, 760, 150, 420, 440, outside_green(D, rnd), "#f7f4ee", rnd=rnd) + rays(D, 780, 150, a=0.22)
    b += rect(700, 120, 30, 520, "#d98b6a", 6) + rect(1210, 120, 30, 520, "#d98b6a", 6)
    b += frame_art(D, rnd, 230, 230, 200, 160) + frame_art(D, rnd, 1500, 200, 160, 220)
    b += shelf(D, rnd, 1400, 480, 380, "#8b6a4c", "books") + plant(220, FLOOR - 5, 1.2)
    b += blur(rect(200, 560, 520, 140, "#6b7fa6", 30) + rect(180, 520, 560, 70, "#7c90b6", 30), 2)
    b += floor_planks(D, "#b98a62") + blur(ell(960, 900, 620, 90, "#d7c2a0"), 2)
    b += glow(D, 1650, 420, 220, "#ffe2a8", 0.35)
    if party:
        b += bunting(rnd, 60, 90, W - 60, 90, 90) + "".join(circ(x, y, 44, c) + line(x, y + 44, x + 10, y + 200, "#6d5e54", 2) for x, y, c in ((140, 260, "#e2574c"), (210, 330, "#f2b63c"), (1780, 280, "#4aa3a2"), (1710, 350, "#6c7fd8")))
    f = table_front(D, "#8b5e3c") + cup(520, TOP + 30, 0.8, "#f3d9c4") + rect(1300, TOP + 10, 260, 30, "#e9e3d6", 4) + rect(1310, TOP - 6, 240, 18, "#5f7da0", 3)
    if party:
        f += path(f"M820,{TOP + 20} h280 v-90 q-140,-60 -280,0 Z", "#f4d6dd") + rect(820, TOP - 74, 280, 20, "#e98aa0") + "".join(rect(860 + i * 50, TOP - 130, 10, 50, "#ffffff", 3) + ell(865 + i * 50, TOP - 140, 6, 10, "#ffcf5a") for i in range(5))
    return b, f


def sc_office(D, rnd, tone="#dfe3e8", blinds=False, board=False):
    b = wall(D, tone)
    if blinds:
        b += window(D, 1120, 140, 640, 430, outside_street(D, rnd), "#c9ced6", False, rnd) + "".join(rect(1120, y, 640, 14, "#e6e8eb", 2, 'opacity="0.92"') for y in range(140, 570, 26))
    else:
        b += window(D, 1120, 140, 640, 430, lambda D: sky(D, "#9cc9e6", "#e9eef2") + blur(skyline(rnd, 600, "#8a9bb3", 220, 560), 4), "#c9ced6", True, rnd)
    if board:
        b += rect(160, 170, 700, 420, "#b48a5e", 8) + rect(176, 186, 668, 388, "#c99d6c", 4)
        pins = [(260 + rnd.uniform(-20, 20) + (i % 4) * 150, 240 + (i // 4) * 160 + rnd.uniform(-10, 10)) for i in range(8)]
        for i, (x, y) in enumerate(pins):
            b += rect(x, y, 110, 120, "#f4f1ea" if i % 3 else "#d8dde2", 2, f'transform="rotate({rnd.uniform(-6, 6):.1f} {x} {y})"') + circ(x + 55, y + 8, 8, "#d6473c")
        b += "".join(line(*pins[a], *pins[c], "#c0392b", 3, 'opacity="0.8"') for a, c in ((0, 5), (5, 2), (2, 7), (3, 6)))
    else:
        b += rect(180, 200, 560, 330, "#f6f7f8", 10) + rect(200, 220, 520, 290, "#ffffff", 6) + "".join(rect(240, 260 + i * 46, rnd.uniform(200, 420), 14, "#c3cbd6", 7) for i in range(5)) + rect(560, 400, 120, 90, "#6c9bd2", 6)
    b += plant(980, FLOOR - 10, 1.2, "#e6e2da", "#4f8a57") + shelf(D, rnd, 160, 650, 520, "#8a8f96", "boxes")
    b += floor_tiles(D, "#9aa3ad", "#a3acb6")
    b += "".join(rect(x, 60, 300, 20, "#ffffff", 8) + glow(D, x + 150, 90, 200, "#ffffff", 0.25) for x in (300, 1300))
    f = table_front(D, "#e7e3dc") + rect(260, TOP - 160, 280, 170, "#2c3138", 10) + rect(272, TOP - 148, 256, 140, "#3f6d9a", 6) + rect(380, TOP + 8, 50, 20, "#2c3138") + rect(1400, TOP + 14, 220, 24, "#f4f4f0", 3) + rect(1420, TOP + 4, 200, 14, "#dcdcd6", 2) + cup(1720, TOP + 40, 0.7, "#ffffff")
    return b, f


def sc_police(D, rnd):
    b, f = sc_office(D, rnd, "#b9c3c9", blinds=True, board=True)
    b += rect(0, 0, W, H, "#1c2a3a", 0, 'opacity="0.12"')
    return b, f


def sc_clinic(D, rnd):
    b = wall(D, "#e3eef0")
    b += rect(0, FLOOR - 260, W, 10, "#8fc3c7")
    b += window(D, 1200, 160, 520, 400, outside_green(D, rnd), "#ffffff", True, rnd)
    b += rect(200, 180, 460, 380, "#ffffff", 12) + rect(380, 230, 100, 280, "#e86a6a", 8) + rect(290, 320, 280, 100, "#e86a6a", 8)
    b += rect(820, 220, 220, 380, "#f6f8f8", 10, 'stroke="#c9d6d8" stroke-width="6"') + circ(1010, 410, 10, "#9aa8aa")
    b += plant(1780, FLOOR - 8, 1.1, "#ffffff")
    b += floor_tiles(D, "#cfe0e2", "#d8e8ea")
    b += "".join(rect(x, 60, 300, 20, "#ffffff", 8) + glow(D, x + 150, 90, 200, "#ffffff", 0.3) for x in (300, 1300))
    f = table_front(D, "#f2f5f5") + rect(380, TOP + 10, 200, 26, "#d9e6f2", 4) + circ(1500, TOP + 20, 30, "#7fa7c9") + line(1500, TOP + 20, 1620, TOP - 40, "#4a5a66", 6) + rect(1640, TOP - 10, 80, 50, "#ffffff", 6)
    return b, f


def sc_library(D, rnd, museum=False):
    b = wall(D, "#5a4636")
    for y in (210, 340, 470, 600, 730):
        b += shelf(D, rnd, 40, y, 760, "#3f2e22", "books") + shelf(D, rnd, 1120, y, 760, "#3f2e22", "books")
    b += rect(820, 80, 280, 520, "#2d2219", 140) + window(D, 860, 130, 200, 420, outside_green(D, rnd), "#3f2e22", True, rnd) + rays(D, 880, 140, "#fff1cc", 0.25, 300)
    b += floor_planks(D, "#6e4c34")
    b += "".join(pendant(D, x, 130, "#2f5d4a", "#ffe0a0") for x in (420, 1500))
    b = blur(b, 2) if False else b
    f = table_front(D, "#5b3d29") + rect(380, TOP - 10, 260, 30, "#e9dfc8", 3) + rect(390, TOP - 4, 120, 18, "#f6efe0", 2) + rect(1300, TOP - 120, 16, 130, "#c9a54a", 4) + path(f"M1250,{TOP - 120} h116 l-30,-60 h-56 z", "#2f6b4f") + glow(D, 1308, TOP - 100, 120, "#ffe3a0", 0.5)
    return b, f


def sc_campus(D, rnd):
    b = wall(D, "#e8dcc6")
    b += rect(200, 170, 900, 430, "#2f4a3c", 10) + rect(190, 160, 920, 450, "none", 12, 'stroke="#8b6a4c" stroke-width="20"')
    b += "".join(f'<text x="{260}" y="{250 + i * 70}" font-family="Chalkboard, Comic Sans MS" font-size="44" fill="#e9efe8" opacity="0.85">{t}</text>' for i, t in enumerate(["Present perfect:", "I have lived here", "for two years.", "since 2023 ✓"]))
    b += window(D, 1300, 160, 440, 400, outside_green(D, rnd), "#f4efe6", True, rnd) + rays(D, 1320, 160, a=0.2)
    b += floor_planks(D, "#a8794f")
    b += "".join(rect(x, 60, 300, 20, "#ffffff", 8) + glow(D, x + 150, 90, 200, "#ffffff", 0.25) for x in (300, 1300))
    f = table_front(D, "#c69a6c") + rect(380, TOP + 6, 240, 30, "#f6f1e6", 3) + "".join(line(400, TOP + 14 + i * 7, 600, TOP + 14 + i * 7, "#9ab0c6", 2) for i in range(3)) + rect(1380, TOP - 60, 40, 70, "#3b5f8a", 4) + rect(1430, TOP - 80, 34, 90, "#b4603a", 4) + rect(1470, TOP - 50, 44, 60, "#c49a3c", 4)
    return b, f


def sc_studio(D, rnd):
    b = rect(0, 0, W, H, D.lin([(0, "#20222b"), (1, "#2d3040")]))
    b += rect(560, 120, 800, 640, D.lin([(0, "#3a3f55"), (1, "#2b2f40")]), 20)
    for x, a in ((260, -25), (1660, 25)):
        b += line(x, 700, x, 260, "#555a6a", 8) + f'<g transform="rotate({a} {x} 220)">' + rect(x - 90, 170, 180, 110, "#3a3d48", 14) + rect(x - 76, 182, 152, 86, "#fff6e0", 10) + "</g>" + glow(D, x, 230, 320, "#fff2d6", 0.3)
    b += blur(rect(820, 260, 280, 160, "#121318", 12) + circ(960, 340, 50, "#2c3a52"), 2)
    b += f'<text x="960" y="560" font-family="Helvetica" font-weight="bold" font-size="64" fill="#ff5a5a" text-anchor="middle" opacity="0.9">● ON AIR</text>'
    b += floor_planks(D, "#2b2c33")
    f = table_front(D, "#3a3d48") + rect(560, TOP - 150, 24, 160, "#2a2b30", 6) + ell(572, TOP - 170, 34, 46, "#1c1d22") + rect(1300, TOP + 4, 300, 40, "#22242b", 6) + "".join(rect(1320 + i * 26, TOP + 12, 14, 24, rnd.choice(["#ff6b6b", "#ffd166", "#6bd18f"]), 3) for i in range(10))
    return b, f


def sc_shop(D, rnd):
    b = wall(D, "#efe6da")
    b += rect(80, 180, 600, 500, "#f7f2ea", 6)
    for x in range(110, 660, 90):  # cabide com roupas
        c = rnd.choice(["#b4603a", "#2f5d6b", "#c49a3c", "#4b6b3a", "#7a4b6b", "#2e3a52", "#d0c2a4"])
        b += path(f"M{x},{230} l-34,30 v170 h68 v-170 z", c) + line(x, 205, x, 232, "#7a7a7a", 3)
    b += line(90, 205, 670, 205, "#7a7a7a", 6)
    b += shelf(D, rnd, 1200, 300, 600, "#c9b49a", "boxes") + shelf(D, rnd, 1200, 470, 600, "#c9b49a", "boxes") + shelf(D, rnd, 1200, 640, 600, "#c9b49a", "boxes")
    b += window(D, 760, 150, 360, 380, outside_street(D, rnd), "#2f3a40", True, rnd)
    b += floor_tiles(D, "#d8cfc3", "#e2dace")
    b += "".join(pendant(D, x, 110, "#2f3a40", "#fff0cc") for x in (420, 960, 1500))
    f = counter(D, "#e9e1d5", "#a88f72", items=rect(820, TOP - 110, 200, 120, "#3a3f44", 10) + rect(836, TOP - 96, 168, 60, "#a6d6b2", 6) + rect(330, TOP - 40, 160, 46, "#e8d6c0", 6) + path(f"M330,{TOP - 40} q80,-60 160,0", "none", 'stroke="#c49a6c" stroke-width="6"') + rect(1450, TOP - 70, 120, 76, "#d9a441", 8))
    return b, f


def sc_hotel(D, rnd):
    b = wall(D, "#e9dcc8", panel="#8a6a4f")
    b += rect(560, 120, 800, 430, "#6b4c36", 12) + "".join(rect(600 + (i % 6) * 125, 160 + (i // 6) * 120, 100, 90, "#5a3e2c", 6) + circ(650 + (i % 6) * 125, 200 + (i // 6) * 120, 8, "#d9b35a") for i in range(18))
    b += f'<text x="960" y="110" font-family="Georgia" font-size="46" fill="#7a5a3a" text-anchor="middle" letter-spacing="8">RECEPTION</text>'
    b += plant(300, FLOOR - 5, 1.6, "#e9e1d4") + plant(1640, FLOOR - 5, 1.6, "#e9e1d4")
    b += floor_tiles(D, "#d9cdb9", "#cfc2ad")
    b += glow(D, 960, 80, 600, "#ffe5b0", 0.3) + "".join(pendant(D, x, 100, "#c9a54a", "#ffe0a0") for x in (360, 1560))
    f = counter(D, "#3b2a1f", "#6b4c36", items=rect(780, TOP - 30, 80, 34, "#c9a54a", 8) + circ(820, TOP - 36, 14, "#e0c26a") + rect(1260, TOP - 10, 200, 14, "#f2ece1", 2) + rect(400, TOP - 160, 18, 170, "#c9a54a", 4) + ell(409, TOP - 175, 70, 30, "#f6f0e2"))
    return b, f


def sc_court(D, rnd):  # sala de reunião
    b = wall(D, "#d9dde3")
    b += window(D, 120, 140, 1680, 470, lambda D: sky(D, "#8fbfe0", "#e9eef2") + blur(skyline(rnd, 620, "#7f91aa", 260, 600), 4), "#59626e", False, rnd)
    b += "".join(rect(120 + i * 420, 140, 12, 470, "#59626e") for i in range(1, 4))
    b += floor_tiles(D, "#7a828c", "#838b96")
    b += rect(760, 120, 400, 240, "#1f2329", 8) + rect(776, 136, 368, 208, "#33506e", 4) + "".join(rect(810 + i * 70, 300 - h, 44, h, "#7fb3e0", 3) for i, h in enumerate((60, 110, 90, 150, 130)))
    f = table_front(D, "#5a4a3e") + "".join(rect(x, TOP + 10, 150, 24, "#f4f2ec", 2) for x in (320, 860, 1420)) + cup(700, TOP + 40, 0.7, "#ffffff") + rect(1200, TOP + 8, 60, 36, "#2c2f35", 6)
    return b, f


def sc_phone(D, rnd):  # em casa, à noite, falando ao telefone
    b = wall(D, "#33384f")
    b += window(D, 1160, 150, 520, 420, outside_street(D, rnd, night=True), "#4b5068", True, rnd)
    b += shelf(D, rnd, 160, 360, 620, "#5b4a3a", "books") + frame_art(D, rnd, 260, 160, 170, 140, "#1e2130")
    b += floor_planks(D, "#4a3a30")
    b += glow(D, 520, 600, 520, "#ffcf8a", 0.4) + rect(480, 520, 80, 220, "#2a2220", 8) + path("M440,520 h160 l-40,-90 h-80 z", "#e8d2a6")
    b += vignette(D, 0.45)
    f = table_front(D, "#6b4c36") + rect(820, TOP + 4, 120, 210, "#1c1f26", 18) + rect(830, TOP + 16, 100, 170, "#3b6ea6", 10) + cup(1300, TOP + 40, 0.8, "#e9e4dc") + rect(1450, TOP + 16, 200, 26, "#f2ece1", 3)
    return b, f


def sc_street(D, rnd, market=False, festival=False, night=False):
    b = sky(D, "#9fd0ee", "#f6e7cf") if not night else sky(D, "#1b2340", "#4a3c5c")
    b += blur(skyline(rnd, 560, "#8fa3b8" if not night else "#2a3150", 160, 380, "#ffd98a" if night else None), 8)
    x = -40
    houses = ["#d98b6a", "#e9c46a", "#8ab0a3", "#c97b84", "#a3b6d9", "#e2a96b", "#9bbf8a"]
    while x < W:  # fachadas
        w = rnd.uniform(240, 340)
        h = rnd.uniform(380, 520)
        c = rnd.choice(houses)
        if night:
            c = shade(c, -0.45)
        b += rect(x, 700 - h, w, h + 60, c) + poly([(x - 10, 700 - h), (x + w / 2, 700 - h - 70), (x + w + 10, 700 - h)], shade(c, -0.3))
        for wy in (700 - h + 50, 700 - h + 190):
            if wy < 560:
                for wx in (x + 40, x + w - 110):
                    b += rect(wx, wy, 70, 90, "#ffe7a8" if night and rnd.random() < 0.6 else "#cfe4ef", 4) + rect(wx - 6, wy + 90, 82, 10, shade(c, -0.25), 2)
        b += rect(x + w / 2 - 45, 590, 90, 120, shade(c, -0.35), 40)
        x += w
    b += rect(0, 700, W, 18, "#9a948a" if not night else "#34323c")
    b += floor_tiles(D, "#c9c1b4", "#d3ccc0", 718) if not night else floor_tiles(D, "#3a3842", "#42404a", 718)
    for x in (260, 1660):
        b += rect(x - 6, 360, 12, 400, "#3b3f45") + rect(x - 30, 330, 60, 40, "#3b3f45", 8) + glow(D, x, 380, 160 if night else 0.1, "#ffd98a", 0.6 if night else 0)
    if market:
        for i, x in enumerate((120, 760, 1400)):
            c = ["#e2574c", "#4aa3a2", "#f2b63c"][i]
            b += blur("".join(rect(x + j * 80, 470, 80, 70, c if j % 2 == 0 else "#f6efe2") for j in range(5)) + rect(x, 540, 400, 200, "#9b6e4c") + "".join(circ(x + 40 + k * 46, 560, 22, rnd.choice(["#e2574c", "#f2b63c", "#6aa84f", "#f08a5d"])) for k in range(8)), 2)
    if festival:
        b += bunting(rnd, -20, 200, 980, 260, 120) + bunting(rnd, 940, 260, W + 20, 180, 120) + fairy(rnd, 0, 420, W, 140)
    b += vignette(D, 0.25 if not night else 0.5)
    if market:
        f = counter(D, "#b48a5e", "#7a5439", items="".join(circ(x, TOP - 14, 30, rnd.choice(["#e2574c", "#f2b63c", "#6aa84f", "#f08a5d", "#b65fcf"])) for x in range(300, 760, 56)) + "".join(ell(x, TOP - 18, 40, 24, rnd.choice(["#6aa84f", "#8fbf5a"])) for x in range(1200, 1640, 70)) + rect(860, TOP - 60, 180, 64, "#2f3a40", 6) + f'<text x="950" y="{TOP - 18}" font-family="Chalkboard" font-size="32" fill="#f4efe6" text-anchor="middle">£2 / kg</text>')
    elif festival:
        f = table_front(D, "#8b5e3c") + "".join(cup(x, TOP + 40, 0.7, "#f4d6dd" if i % 2 else "#d8e9f2") for i, x in enumerate((420, 1500)))
    else:
        f = rect(0, TOP + 40, W, H - TOP, D.lin([(0, "#3b3f45", 0), (0.3, "#3b3f45", 0.5), (1, "#2a2d31", 0.9)]))
    return b, f


def sc_park(D, rnd):
    b = sky(D, "#9fd4f2", "#f3f1d8") + clouds(rnd, 60, 260, 5)
    b += blur(hills(D, 640, ["#b3d39c", "#9fc68a"], rnd, 40), 4)
    for x in range(-60, W + 60, 170):
        b += blur(tree(x + rnd.uniform(-30, 30), 620, rnd.uniform(0.9, 1.3), "#6b5040", rnd.choice(["#6aa25a", "#5d9a50", "#7fb36a"])), 4)
    b += rect(0, 620, W, H - 620, D.lin([(0, "#8fc074"), (1, "#6ea558")]))
    b += path(f"M760,{H} Q900,700 980,620 L1040,620 Q1060,700 1260,{H} Z", "#e3d3b0")
    b += blur(ell(1560, 560, 220, 30, "#a8d4ea"), 2)
    f = rect(-20, TOP + 20, W + 40, 34, "#8b5e3c", 8) + rect(-20, TOP + 74, W + 40, 34, "#7a5233", 8) + "".join(rect(x, TOP + 20, 26, H - TOP, "#3b3f45", 4) for x in (240, 1650))
    return b, f


def sc_beach(D, rnd):
    b = sky(D, "#7cc4ec", "#fbe9cd") + clouds(rnd, 80, 240, 4)
    b += circ(1540, 230, 90, "#fff3c8") + glow(D, 1540, 230, 300, "#fff0b0", 0.5)
    b += rect(0, 560, W, 120, D.lin([(0, "#3fa3c9"), (1, "#7fcbe0")])) + "".join(path(f"M{x},{600 + rnd.uniform(0, 60)} q30,-10 60,0", "none", 'stroke="#ffffff" stroke-width="4" opacity="0.6"') for x in range(0, W, 140))
    b += rect(0, 670, W, H - 670, D.lin([(0, "#f3dcae"), (1, "#e6c58f")])) + path("M0,690 Q480,660 960,690 T1920,680 V700 H0Z", "#ffffff", 'opacity="0.5"')
    b += line(320, 760, 460, 380, "#6b5040", 8) + path("M220,420 Q460,300 700,420 Z", "#e2574c") + path("M340,420 Q460,330 580,420 Z", "#f6efe2")
    b += blur(tree(1760, 700, 1.2, "#8b6a4c", "#4f9a57"), 2)
    f = rect(-20, TOP + 30, W + 40, H, D.lin([(0, "#e8c991"), (1, "#d6b177")])) + ell(500, TOP + 100, 180, 30, "#e2574c", 'opacity="0.9"') + "".join(circ(x, TOP + 70 + rnd.uniform(0, 80), rnd.uniform(4, 9), "#c9a26a") for x in range(100, W, 90)) + path(f"M1400,{TOP + 60} q60,-80 120,0 z", "#f2b63c")
    return b, f


def sc_nature(D, rnd, farm=False):
    b = sky(D, "#8cc3e8", "#f4ead2") + clouds(rnd, 60, 220, 4)
    b += blur(poly([(0, 620), (300, 300), (520, 520), (800, 220), (1120, 560), (1400, 280), (1700, 520), (1920, 360), (1920, 700), (0, 700)], "#8ea7bf"), 4)
    b += blur(poly([(780, 250), (800, 220), (830, 260)], "#ffffff"), 2)
    b += blur(hills(D, 720, ["#9cbf86", "#86b071"], rnd, 50), 2)
    if farm:
        b += rect(1240, 400, 360, 260, "#b6453c") + poly([(1220, 400), (1420, 280), (1620, 400)], "#7a2f2a") + rect(1370, 520, 100, 140, "#f4efe6", 4) + "".join(line(0, y, W, y, "#7aa45a", 6, 'opacity="0.6"') for y in range(720, H, 40))
        b += rect(0, 690, W, H - 690, D.lin([(0, "#a9c46a"), (1, "#86a54f")]))
        b += "".join(line(0, 720 + i * 50, W, 700 + i * 60, "#8fb055", 8, 'opacity="0.7"') for i in range(8))
    else:
        for x in range(-40, W + 40, 120):
            b += blur(pine(x + rnd.uniform(-30, 30), 720, rnd.uniform(0.9, 1.5), rnd.choice(["#3f6b4c", "#4a7a56", "#355e43"])), 2)
        b += rect(0, 700, W, H - 700, D.lin([(0, "#6f9a5a"), (1, "#557f45")]))
    f = rect(-20, TOP + 10, W + 40, 30, "#7a5233", 6) + "".join(rect(x, TOP - 60, 22, H - TOP + 60, "#6b4a33", 4) for x in range(80, W, 360))
    if farm:
        f = rect(-20, TOP + 10, W + 40, 26, "#c9a26a", 6) + rect(-20, TOP + 70, W + 40, 26, "#c9a26a", 6) + "".join(rect(x, TOP - 40, 24, H, "#b48a5e", 4) for x in range(80, W, 300))
    return b, f


def sc_airport(D, rnd):
    b = rect(0, 0, W, H, "#d9dee4")
    b += window(D, 0, 80, W, 560, lambda D: sky(D, "#8cc3ea", "#eef1ec") + clouds(rnd, 100, 300, 5) + blur(rect(0, 520, W, 100, "#9aa1a8"), 2)
        + blur(path("M1150,420 l420,-20 q60,0 60,20 q0,20 -60,22 l-420,10 z", "#f4f6f8") + poly([(1340, 405), (1260, 300), (1300, 300), (1420, 405)], "#e9edf0") + poly([(1300, 440), (1220, 520), (1260, 520), (1380, 440)], "#e1e5e9") + rect(1560, 396, 26, 6, "#2f6bb0"), 2), "#5d6670", False, rnd)
    b += "".join(rect(i * 320 - 8, 80, 16, 560, "#5d6670") for i in range(1, 6))
    b += rect(140, 120, 520, 220, "#1d2128", 8) + "".join(f'<text x="170" y="{170 + i * 46}" font-family="Menlo" font-size="30" fill="{c}">{t}</text>' for i, (t, c) in enumerate([("LISBON     10:40  BOARDING", "#7fe08a"), ("NEW YORK   11:15  ON TIME", "#ffd166"), ("DUBLIN     11:30  DELAYED", "#ff7a7a"), ("SEATTLE    12:05  ON TIME", "#ffd166")]))
    b += floor_tiles(D, "#c9ced4", "#d2d7dc", 640)
    f = counter(D, "#e9ecef", "#6f7f92", items=rect(820, TOP - 140, 260, 150, "#2c3138", 10) + rect(834, TOP - 126, 232, 112, "#4a7fb5", 6) + rect(300, TOP - 30, 200, 40, "#f4f4f0", 4) + rect(1500, TOP - 70, 90, 76, "#3b5f8a", 10))
    return b, f


def sc_station(D, rnd):
    b = rect(0, 0, W, H, D.lin([(0, "#3d4a57"), (1, "#5d6a77")]))
    b += "".join(path(f"M{x},0 Q{x + 160},120 {x + 320},0", "none", 'stroke="#2c3540" stroke-width="14"') for x in range(-160, W, 320))
    b += rect(0, 0, W, 60, "#2c3540") + rect(0, 140, W, 20, "#2c3540")
    b += blur(rect(-20, 330, W + 40, 300, D.lin([(0, "#c84a3c"), (1, "#9c3328")]), 30) + "".join(rect(x, 380, 180, 120, "#bfe0ef", 10) for x in range(40, W, 260)) + rect(-20, 560, W + 40, 20, "#f2d24a"), 4)
    b += rect(820, 170, 280, 90, "#1d2128", 8) + f'<text x="960" y="230" font-family="Menlo" font-size="40" fill="#ffd166" text-anchor="middle">PLATFORM 2</text>'
    b += circ(1600, 230, 60, "#f4f2ec") + circ(1600, 230, 60, "none", 'stroke="#2c3540" stroke-width="8"') + line(1600, 230, 1600, 192, "#2c3540", 6) + line(1600, 230, 1630, 240, "#2c3540", 5)
    b += rect(0, 640, W, H - 640, D.lin([(0, "#8a8f96"), (1, "#6c7178")])) + rect(0, 640, W, 26, "#f2d24a")
    f = rect(-20, TOP + 10, W + 40, 34, "#3b3f45", 8) + "".join(rect(x, TOP + 44, 26, H, "#2c2f35", 4) for x in (300, 1600)) + rect(1400, TOP - 110, 140, 120, "#a87b4f", 10) + rect(1400, TOP - 110, 140, 26, "#8a6240", 8)
    return b, f


def sc_train(D, rnd):
    b = rect(0, 0, W, H, "#c9bfae")
    for x in (120, 760, 1400):
        b += window(D, x, 150, 420, 330, lambda D, x=x: sky(D, "#9fd0ee", "#eef1d8") + blur(hills(D, 330, ["#a8c79a", "#88b277"], rnd, 40), 8) + blur("".join(rect(i * 40 - 20, 0, 4, H, "#ffffff", extra='opacity="0.08"') for i in range(60)), 2), "#8a7a66", False, rnd)
    b += rect(0, 90, W, 26, "#8a7a66") + rect(0, 560, W, 200, "#3f5a78") + "".join(rect(x, 520, 300, 260, "#2f4a68", 40) for x in (80, 720, 1360))
    b += rect(0, 760, W, H - 760, "#5a5248")
    f = table_front(D, "#e9e1d2") + cup(560, TOP + 40, 0.75, "#ffffff", "#7a4a2a") + rect(1260, TOP + 8, 240, 30, "#2f3a40", 4) + rect(1270, TOP - 2, 220, 14, "#f4efe6", 2)
    return b, f


def sc_car(D, rnd):
    b = sky(D, "#94cbee", "#f6e8cc") + clouds(rnd, 60, 220, 4)
    b += blur(hills(D, 600, ["#a9c79b", "#8fb880"], rnd, 50), 4)
    b += poly([(860, 560), (1060, 560), (1600, H), (320, H)], "#5f6268") + poly([(955, 560), (965, 560), (1000, H), (920, H)], "#f2efe6")
    b += rect(0, 560, 860, 520, "#7fae6c") + rect(1060, 560, 860, 520, "#7fae6c")
    for x in (140, 1700):
        b += blur(tree(x, 640, 1.2, "#6b5040", "#5d9a50"), 2)
    # moldura do para-brisa
    b += path(f"M0,0 H{W} V{H} H0 Z M180,120 Q960,40 1740,120 L1820,{H} H100 Z", "#2a2c31", 'fill-rule="evenodd"')
    b += rect(880, 100, 160, 50, "#1d1f24", 10)
    f = path(f"M-20,{TOP - 20} Q960,{TOP - 90} {W + 20},{TOP - 20} V{H} H-20 Z", D.lin([(0, "#3a3d44"), (1, "#24262b")])) + circ(560, TOP + 110, 150, "none", 'stroke="#1b1c20" stroke-width="30"') + rect(860, TOP + 20, 200, 90, "#1b1c20", 12) + rect(880, TOP + 34, 160, 60, "#3f7fb0", 8)
    return b, f


def sc_boat(D, rnd):
    b = sky(D, "#86c1ea", "#f2ecd9") + clouds(rnd, 60, 260, 5)
    b += blur(hills(D, 560, ["#8aa7a0"], rnd, 30), 8)
    b += rect(0, 520, W, H - 520, D.lin([(0, "#3d8fb8"), (1, "#1f5f86")])) + "".join(path(f"M{x},{y} q40,-14 80,0", "none", 'stroke="#ffffff" stroke-width="4" opacity="0.45"') for x, y in ((rnd.uniform(0, W), rnd.uniform(560, 900)) for _ in range(30)))
    b += blur(path("M1400,500 l200,0 l-30,40 h-140 z", "#f4f2ec") + line(1500, 500, 1500, 380, "#6b5040", 4) + poly([(1500, 380), (1500, 490), (1580, 490)], "#f6efe2"), 2)
    f = rect(-20, TOP + 20, W + 40, H, D.lin([(0, "#b9875c"), (1, "#8a6240")])) + "".join(line(0, TOP + 20 + i * 40, W, TOP + 20 + i * 40, "#7a5233", 3, 'opacity="0.6"') for i in range(6)) + rect(-20, TOP - 70, W + 40, 18, "#e9e5dc", 9) + "".join(rect(x, TOP - 70, 16, 100, "#e9e5dc", 6) for x in range(60, W, 220)) + circ(1700, TOP - 10, 60, "none", 'stroke="#e2574c" stroke-width="22"')
    return b, f


def sc_garage(D, rnd):
    b = wall(D, "#9aa3a8")
    b += rect(160, 170, 760, 360, "#c9a77a", 6) + "".join(circ(x, y, 6, "#6b5a45") for x in range(190, 900, 40) for y in range(200, 520, 40))
    for i, x in enumerate(range(220, 880, 110)):
        b += rect(x, 230, 16, 150 + (i % 3) * 30, "#4a4f55", 4) + rect(x - 16, 230, 48, 24, "#c0392b" if i % 2 else "#4a4f55", 6)
    b += rect(1100, 120, 700, 560, "#6f777d", 6) + "".join(rect(1100, y, 700, 8, "#5d6469") for y in range(160, 680, 50))
    b += rect(1180, 470, 140, 210, "#c0392b", 10) + rect(1200, 450, 100, 30, "#a33227", 6)
    b += floor_tiles(D, "#5f6468", "#696e72")
    b += "".join(rect(x, 60, 300, 20, "#ffffff", 8) + glow(D, x + 150, 90, 200, "#ffffff", 0.25) for x in (300, 1300))
    f = counter(D, "#6a6f74", "#4a4f55", items=rect(380, TOP - 40, 160, 46, "#c0392b", 6) + rect(395, TOP - 54, 130, 16, "#a33227", 6) + "".join(rect(1300 + i * 40, TOP - 16 - (i % 3) * 8, 30, 20 + (i % 3) * 8, "#b8bec4", 3) for i in range(6)))
    return b, f


def sc_stage(D, rnd):
    b = rect(0, 0, W, H, "#1a0f14")
    b += rect(0, 0, W, H, D.rad([(0, "#5a2030", 0.9), (1, "#1a0f14", 1)], 0.5, 0.55, 0.6))
    b += "".join(path(f"M{x},0 q40,{H / 2} 0,{H} h80 q-40,{-H / 2} 0,{-H} z", shade("#8a1f2c", 0.08 * (i % 2))) for i, x in enumerate(list(range(-40, 380, 80)) + list(range(1540, W + 40, 80))))
    b += path(f"M0,0 H{W} V130 Q960,220 0,130 Z", "#9b2333")
    b += "".join(glow(D, x, 0, 900, "#ffe9b8", 0.18) + poly([(x - 40, 0), (x + 40, 0), (x + 360 * s, H), (x - 160 * s + 200 * s, H)], D.lin([(0, "#fff1cc", 0.25), (1, "#fff1cc", 0)])) for x, s in ((700, -1), (1220, 1)))
    b += rect(0, 760, W, H - 760, D.lin([(0, "#5a3a26"), (1, "#3a2418")]))
    f = rect(-20, TOP + 40, W + 40, H, "#140b0f") + "".join(circ(x, TOP + 70 + rnd.uniform(0, 30), 60, "#0d0709") + ell(x, TOP + 180, 90, 80, "#0d0709") for x in range(60, W, 150))
    return b, f


SCENES = {
    "cafe": sc_cafe, "restaurant": sc_restaurant, "pub": sc_pub, "kitchen": sc_kitchen, "home": sc_home, "office": sc_office,
    "police": sc_police, "clinic": sc_clinic, "library": sc_library, "campus": sc_campus, "studio": sc_studio, "shop": sc_shop,
    "hotel": sc_hotel, "court": sc_court, "phone": sc_phone, "street": sc_street,
    "market": lambda D, r: sc_street(D, r, market=True), "festival": lambda D, r: sc_street(D, r, festival=True, night=True),
    "park": sc_park, "beach": sc_beach, "nature": sc_nature, "farm": lambda D, r: sc_nature(D, r, farm=True),
    "airport": sc_airport, "station": sc_station, "train": sc_train, "car": sc_car, "boat": sc_boat, "garage": sc_garage,
    "stage": sc_stage,
}


def svg_doc(D, body):
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">{D.svg()}{body}</svg>'


def render(svg, out_png, transparent):
    with tempfile.TemporaryDirectory() as tmp:
        html = os.path.join(tmp, "s.html")
        bg = "transparent" if transparent else "#000"
        open(html, "w").write(f'<!doctype html><html><body style="margin:0;background:{bg}">{svg}</body></html>')
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--window-size={W},{H}",
                        "--default-background-color=00000000", f"--screenshot={out_png}", f"file://{html}"],
                       check=True, capture_output=True)


def build(name):
    rnd = random.Random(name)
    D = Defs()
    back, front = SCENES[name](D, rnd)
    os.makedirs(OUT, exist_ok=True)
    tmp = f"{OUT}/.{name}"
    render(svg_doc(D, back), tmp + ".png", False)
    render(svg_doc(D, front), tmp + "-front.png", True)
    subprocess.run(["magick", tmp + ".png", "-quality", "82", f"{OUT}/{name}.webp"], check=True)
    subprocess.run(["magick", tmp + "-front.png", "-quality", "85", "-define", "webp:alpha-quality=90", f"{OUT}/{name}-front.webp"], check=True)
    os.remove(tmp + ".png")
    os.remove(tmp + "-front.png")
    return os.path.getsize(f"{OUT}/{name}.webp") + os.path.getsize(f"{OUT}/{name}-front.webp")


if __name__ == "__main__":
    names = sys.argv[1:] or list(SCENES)
    for n in names:
        print(n, f"{build(n) // 1024} KB", flush=True)
