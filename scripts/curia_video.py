#!/usr/bin/env python3
"""Cúria Online: vídeo de apresentação de 60 s (1920x1080 @ 60 fps).

Cada quadro é desenhado com Cairo a partir das prints do sistema. A narração (gerada por narracao.py)
fica sincronizada palavra a palavra com as animações; trilha e efeitos são sintetizados com numpy.

Uso:
  python curia_video.py --imagens PRINTS --vo NARRACAO [--out arquivo.mp4] [--workers 6]
  python curia_video.py --imagens PRINTS --vo NARRACAO --stills 2,10.5 --dir PASTA
"""
import argparse
import json
import math
import os
import random
import re
import subprocess
import sys
import tempfile
import unicodedata
import wave
from multiprocessing import Pool

import cairo
import numpy as np

W, H, FPS, DUR = 1920, 1080, 60, 60.0
if os.environ.get("CURIA_VERTICAL") == "1":   # versão vertical (1080x1920), ligada pelo --vertical dos scripts
    W, H = 1080, 1920
NF = int(round(FPS * DUR))
PI, TAU = math.pi, 2 * math.pi


# ───────────────────────────── easing ─────────────────────────────
def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def prog(t, t0, t1):
    return clamp((t - t0) / (t1 - t0))


def lerp(a, b, k):
    return a + (b - a) * k


def out3(x): return 1 - (1 - x) ** 3
def out5(x): return 1 - (1 - x) ** 5
def in3(x): return x ** 3
def io3(x): return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2
def bump(x): return math.sin(PI * clamp(x))


def oback(x, s=1.70158):
    x -= 1
    return 1 + (s + 1) * x ** 3 + s * x ** 2


# ───────────────────────────── paleta (tirada das prints) ─────────────────────────────
def _hex(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


P = {k: _hex(v) for k, v in dict(
    navy="#3D5896", navy2="#536A9F", navy_dk="#253761", navy_deep="#1B2A52", ink="#05144F",
    orange="#F5A23D", orange2="#E78B3C",
    text="#2D3748", muted="#718096", line="#D5DCE8", white="#FFFFFF", chrome="#EEF2F8",
    bg_hi="#F8FAFD", bg_lo="#E2E9F4",
    blue="#2980B9", dark="#24271F", red="#C0392B", gold="#F39C12", green="#27AE60",
    b_in="#4299E1", b_out="#E53E3E", b_tr="#2D3748", b_rec="#9F7AEA",
    mod1="#4CA2CB", mod2="#66B16F", his1="#FE6801", his2="#EE0977",
    receita="#3FBFA0", despesa="#D9534F",
).items()}


def rgb(name):
    return P[name] if name in P else _hex(name)


def col(c, name, a=1.0):
    r, g, b = rgb(name) if isinstance(name, str) else name
    c.set_source_rgba(r, g, b, a)


def hgrad(x0, x1, c1, c2, a=1.0):
    g = cairo.LinearGradient(x0, 0, x1, 0)
    g.add_color_stop_rgba(0, *rgb(c1), a)
    g.add_color_stop_rgba(1, *rgb(c2), a)
    return g


# ───────────────────────────── texto ─────────────────────────────
FAM = "Gotham"


def font(c, size, bold=False):
    c.select_font_face(FAM, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    c.set_font_size(size)


def adv(c, s):
    return c.text_extents(s).x_advance if s else 0.0


def twidth(c, s, track=0.0):
    return sum(adv(c, ch) for ch in s) + track * (len(s) - 1) if track else adv(c, s)


def text(c, s, x, y, color, a=1.0, align="l", track=0.0):
    if not s or a <= 0:
        return 0.0
    w = twidth(c, s, track)
    if align == "c":
        x -= w / 2
    elif align == "r":
        x -= w
    col(c, color, a)
    if track:
        for ch in s:
            c.move_to(x, y)
            c.show_text(ch)
            x += adv(c, ch) + track
    else:
        c.move_to(x, y)
        c.show_text(s)
    c.new_path()  # show_text deixa um ponto atual; sem isso o próximo arc() puxa uma linha até ele
    return w


def head_lines(c, lines, x, base, size, lh, color, t, t0, align="l", a=1.0, stagger=0.1):
    """Títulos: cada linha sobe de trás de uma máscara."""
    if a <= 0:
        return
    font(c, size, bold=True)
    for i, s in enumerate(lines):
        p = out3(prog(t, t0 + i * stagger, t0 + i * stagger + 0.6))
        if p <= 0:
            continue
        y = base + i * lh
        w = adv(c, s)
        xx = x - w / 2 if align == "c" else x
        c.save()
        c.rectangle(xx - 30, y - size * 1.05, w + 60, size * 1.32)
        c.clip()
        text(c, s, xx, y + (1 - p) * size * 1.15, color, a * min(1.0, p * 1.4))
        c.restore()


def synced_words(c, items, x, y, size, t, align="c"):
    """items: (palavra, instante, cor, negrito). Cada palavra entra quando é falada."""
    ws = []
    for s, _, _, b in items:
        font(c, size, bold=b)
        ws.append(adv(c, s))
    font(c, size)
    sp = adv(c, " ")
    total = sum(ws) + sp * (len(items) - 1)
    xx = x - total / 2 if align == "c" else x
    for (s, ti, cc, b), w in zip(items, ws):
        p = out3(prog(t, ti - 0.06, ti + 0.3))
        if p > 0:
            font(c, size, bold=b)
            text(c, s, xx, y + 16 * (1 - p), cc, p)
        xx += w + sp


def pill(c, x, y, label, g1, g2, t, t0, size=21, align="l", a=1.0):
    p = prog(t, t0, t0 + 0.45)
    if p <= 0 or a <= 0:
        return
    font(c, size, bold=True)
    tr = size * 0.14
    h = size * 2.05
    w = twidth(c, label, tr) + size * 2.0
    if align == "c":
        x -= w / 2
    c.save()
    c.rectangle(x - 4, y - 4, (w + 8) * out3(p), h + 8)
    c.clip()
    rrect(c, x, y, w, h, h / 2)
    c.set_source(hgrad(x, x + w, g1, g2, a))
    c.fill()
    text(c, label, x + size, y + h / 2 + size * 0.36, "white", a, track=tr)
    c.restore()


# ───────────────────────────── formas ─────────────────────────────
def rrect(c, x, y, w, h, r):
    r = max(0.0, min(r, w / 2, h / 2))
    c.new_sub_path()
    c.arc(x + w - r, y + r, r, -PI / 2, 0)
    c.arc(x + w - r, y + h - r, r, 0, PI / 2)
    c.arc(x + r, y + h - r, r, PI / 2, PI)
    c.arc(x + r, y + r, r, PI, 1.5 * PI)
    c.close_path()


def stroke_poly(c, pts, color, lw, a=1.0):
    c.move_to(*pts[0])
    for p in pts[1:]:
        c.line_to(*p)
    c.set_line_width(lw)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    col(c, color, a)
    c.stroke()


def check(c, x, y, s, p, color, lw, a=1.0):
    if p <= 0:
        return
    pts = [(-0.42, 0.02), (-0.12, 0.32), (0.45, -0.32)]
    l1, l2 = math.dist(pts[0], pts[1]), math.dist(pts[1], pts[2])
    L = (l1 + l2) * clamp(p)
    c.move_to(x + pts[0][0] * s, y + pts[0][1] * s)
    if L <= l1:
        k = L / l1
        c.line_to(x + lerp(pts[0][0], pts[1][0], k) * s, y + lerp(pts[0][1], pts[1][1], k) * s)
    else:
        k = (L - l1) / l2
        c.line_to(x + pts[1][0] * s, y + pts[1][1] * s)
        c.line_to(x + lerp(pts[1][0], pts[2][0], k) * s, y + lerp(pts[1][1], pts[2][1], k) * s)
    c.set_line_width(lw)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    col(c, color, a)
    c.stroke()


def glow(c, x, y, r, color, a):
    if a <= 0:
        return
    g = cairo.RadialGradient(x, y, 0, x, y, r)
    rr, gg, bb = rgb(color)
    g.add_color_stop_rgba(0, rr, gg, bb, a)
    g.add_color_stop_rgba(1, rr, gg, bb, 0)
    c.set_source(g)
    c.paint()


def arch_path(c, xL, xR, ys, R, base):
    """Arco gótico (ogiva) de xL a xR, nascendo em ys; devolve o comprimento do traço."""
    w = xR - xL
    h = math.sqrt(R * R - (R - w / 2) ** 2)
    aL = math.atan2(-h, w / 2 - R) + TAU
    aR = math.atan2(-h, R - w / 2)
    c.move_to(xL, base)
    c.line_to(xL, ys)
    c.arc(xL + R, ys, R, PI, aL)
    c.arc(xR - R, ys, R, aR, 0)
    c.line_to(xR, base)
    return 2 * (base - ys) + R * (aL - PI) + R * (-aR)


def big_arch(c, t, t0, t1, color="navy", a=0.13):
    p = io3(prog(t, t0, t1))
    if p <= 0:
        return
    for xL, xR, R, aa in ((380, 1540, 760, 1.0), (420, 1500, 728, 0.55)):
        L = arch_path(c, xL, xR, 760, R, 1080)
        c.set_dash([L, L], L * (1 - p))
        col(c, color, a * aa)
        c.set_line_width(3)
        c.stroke()
        c.set_dash([])


# ───────────────────────────── recursos ─────────────────────────────
SHOT, ICONS, SHADOWS = {}, {}, {}
LOGO = None
LOGO_K = 5
ICON_K = 3
FALAS, T, M, E, S = [], [], [], [], []
GRAD_LIGHT = GRAD_NAVY = DOT_MASK = DOTS_LIGHT = DOTS_NAVY = ARCADE = None

ICON_BOX = {
    "intencao": (97, 193, 177, 258), "dizimo": (364, 195, 404, 257), "financeiro": (600, 195, 662, 257),
    "recibo": (848, 194, 908, 258), "agenda": (1097, 195, 1155, 257), "catequese": (100, 329, 174, 385),
    "batismo": (358, 326, 410, 388), "eucaristia": (598, 326, 664, 388), "crisma": (848, 326, 909, 388),
    "matrimonio": (1097, 326, 1155, 388),
}


def _view(s):
    return np.ndarray((s.get_height(), s.get_stride() // 4, 4), np.uint8, s.get_data())[:, :s.get_width()]


def _surface(bgra):
    """bgra: float [0,1] pré-multiplicado, HxWx4 → ImageSurface ARGB32."""
    h, w = bgra.shape[:2]
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    _view(s)[:] = np.clip(bgra * 255 + 0.5, 0, 255).astype(np.uint8)
    s.mark_dirty()
    return s


def cubic_resize(img, k):
    def wgt(x):
        x = np.abs(x)
        a = -0.5
        return np.where(x <= 1, (a + 2) * x ** 3 - (a + 3) * x ** 2 + 1,
                        np.where(x < 2, a * x ** 3 - 5 * a * x ** 2 + 8 * a * x - 4 * a, 0.0))

    def along(im, ax):
        n_in = im.shape[ax]
        n_out = int(round(n_in * k))
        xs = (np.arange(n_out) + 0.5) / k - 0.5
        i0 = np.floor(xs).astype(int)
        out = 0
        for o in (-1, 0, 1, 2):
            idx = np.clip(i0 + o, 0, n_in - 1)
            shape = [1] * im.ndim
            shape[ax] = n_out
            out = out + np.take(im, idx, axis=ax) * wgt(xs - (i0 + o)).reshape(shape)
        return out

    return along(along(img, 0), 1)


def build_logo(path):
    """O logo veio pequeno (376x110, fundo branco). Separa as duas tintas (marinho e laranja), amplia cada
    máscara 5x com interpolação cúbica e reafia as bordas: fica nítido em qualquer tamanho."""
    s = cairo.ImageSurface.create_from_png(path)
    rgb_ = _view(s)[..., [2, 1, 0]].astype(np.float64) / 255
    navy, orange = np.array(_hex("#05144F")), np.array(_hex("#F5A23D"))
    m = np.stack([1 - navy, 1 - orange], 1)
    coef = np.linalg.lstsq(m, (1 - rgb_).reshape(-1, 3).T, rcond=None)[0]
    masks = [np.clip(coef[i].reshape(rgb_.shape[:2]), 0, 1) for i in (0, 1)]

    def sharpen(mk):
        up = np.clip(cubic_resize(mk, LOGO_K), 0, 1)
        lo, hi = 0.5 - 0.8 / LOGO_K, 0.5 + 0.8 / LOGO_K
        x = np.clip((up - lo) / (hi - lo), 0, 1)
        return x * x * (3 - 2 * x)

    an, ao = sharpen(masks[0]), sharpen(masks[1])
    tot = an + ao
    k = np.where(tot > 1, 1 / np.maximum(tot, 1e-9), 1.0)
    an, ao = an * k, ao * k
    out = np.zeros(an.shape + (4,))
    for ch, idx in ((0, 2), (1, 1), (2, 0)):
        out[..., ch] = an * navy[idx] + ao * orange[idx]
    out[..., 3] = an + ao
    return _surface(out)


def build_icon(dash, box):
    """Recorta o ícone do módulo na print do painel, tira o fundo do card (#F9F8F7) e amplia 3x."""
    x0, y0, x1, y1 = box[0] - 3, box[1] - 3, box[2] + 4, box[3] + 4
    px = _view(dash)[y0:y1, x0:x1, [2, 1, 0]].astype(np.float64) / 255
    bg = np.array([0xF9, 0xF8, 0xF7]) / 255
    a = np.where(px < bg, (bg - px) / bg, (px - bg) / np.maximum(1 - bg, 1e-6)).max(axis=2)
    a = np.clip(a, 0, 1)
    colr = np.where(a[..., None] > 1e-4, (px - bg) / np.maximum(a[..., None], 1e-4) + bg, 0)
    pre = np.clip(colr, 0, 1) * a[..., None]
    rgba = np.concatenate([pre, a[..., None]], axis=2)
    up = np.clip(cubic_resize(rgba, ICON_K), 0, 1)
    up[..., :3] = np.minimum(up[..., :3], up[..., 3:4])
    bgra = up[..., [2, 1, 0, 3]]
    return _surface(bgra), (x1 - x0, y1 - y0)


def _box(a, r, axis):
    pad = [(0, 0), (0, 0)]
    pad[axis] = (r + 1, r)
    cs = np.cumsum(np.pad(a, pad, mode="edge"), axis=axis)
    if axis == 0:
        return (cs[2 * r + 1:] - cs[:-2 * r - 1]) / (2 * r + 1)
    return (cs[:, 2 * r + 1:] - cs[:, :-2 * r - 1]) / (2 * r + 1)


def make_shadow(w, h, r, blur, alpha):
    pad = blur * 3
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w + 2 * pad, h + 2 * pad)
    cc = cairo.Context(s)
    rrect(cc, pad, pad, w, h, r)
    cc.set_source_rgba(0, 0, 0, 1)
    cc.fill()
    s.flush()
    v = _view(s)
    a = v[..., 3].astype(np.float32)
    for _ in range(3):
        a = _box(_box(a, max(1, blur // 2), 0), max(1, blur // 2), 1)
    v[..., :3] = 0
    v[..., 3] = np.clip(a * alpha, 0, 255).astype(np.uint8)
    s.mark_dirty()
    return s, pad


def shadow(c, x, y, w, h, r=18, blur=24, alpha=0.26, dy=16):
    key = (int(round(w)), int(round(h)), int(r), int(blur), round(alpha, 3))
    if key not in SHADOWS:
        SHADOWS[key] = make_shadow(*key)
    s, pad = SHADOWS[key]
    c.set_source_surface(s, x - pad, y - pad + dy)
    c.paint()


DOT_SP = 46


def make_dots(color, a):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W + DOT_SP * 2, H + DOT_SP * 2)
    cc = cairo.Context(s)
    col(cc, color, a)
    for y in range(0, H + DOT_SP * 2, DOT_SP):
        for x in range(0, W + DOT_SP * 2, DOT_SP):
            cc.arc(x + DOT_SP / 2, y + DOT_SP / 2, 1.7, 0, TAU)
            cc.fill()
    return s


def make_arcade():
    """Arcada de ogivas em linha fina, ao pé das cenas azuis (o cabeçalho do sistema mostra uma nave de igreja)."""
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    cc = cairo.Context(s)
    cc.set_line_width(2.4)
    for i in range(-1, 8):
        xL = -60 + i * 290
        arch_path(cc, xL, xL + 250, 820, 200, H + 10)
        col(cc, "white", 0.07)
        cc.stroke()
        arch_path(cc, xL + 22, xL + 228, 838, 182, H + 10)
        col(cc, "white", 0.035)
        cc.stroke()
    return s


def norm(s):
    s = unicodedata.normalize("NFC", s.lower())
    return re.sub(r"[^\w]", "", s)


def WT(i, word, n=1):
    """Instante absoluto em que a n-ésima ocorrência de `word` é falada na fala i (1 a 8)."""
    k = 0
    for w in FALAS[i - 1]["palavras"]:
        if norm(w["palavra"]) == norm(word):
            k += 1
            if k == n:
                return M[i - 1] + w["ini"]
    raise KeyError(f"palavra '{word}' não encontrada na fala {i}")


LEAD = 1.0
GAPS = [1.3, 1.3, 1.2, 1.2, 1.2, 1.2, 1.3]


def load_assets(img_dir, vo_dir):
    global LOGO, GRAD_LIGHT, GRAD_NAVY, DOT_MASK, DOTS_LIGHT, DOTS_NAVY, ARCADE
    for n in (1, 2, 3, 4, 7):
        SHOT[n] = cairo.ImageSurface.create_from_png(os.path.join(img_dir, f"{n}.png"))
    LOGO = build_logo(os.path.join(img_dir, "5.png"))
    for name, box in ICON_BOX.items():
        ICONS[name] = build_icon(SHOT[1], box)
    GRAD_LIGHT = cairo.RadialGradient(W * 0.5, H * 0.38, 60, W * 0.5, H * 0.38, 1300)
    GRAD_LIGHT.add_color_stop_rgb(0, *P["bg_hi"])
    GRAD_LIGHT.add_color_stop_rgb(1, *P["bg_lo"])
    GRAD_NAVY = cairo.RadialGradient(W * 0.6, H * 0.35, 60, W * 0.6, H * 0.35, 1400)
    GRAD_NAVY.add_color_stop_rgb(0, *P["navy"])
    GRAD_NAVY.add_color_stop_rgb(1, *P["navy_deep"])
    DOT_MASK = cairo.RadialGradient(W / 2, H / 2, 150, W / 2, H / 2, 1150)
    DOT_MASK.add_color_stop_rgba(0, 0, 0, 0, 0.2)
    DOT_MASK.add_color_stop_rgba(1, 0, 0, 0, 1)
    DOTS_LIGHT = make_dots("navy", 0.10)
    DOTS_NAVY = make_dots("white", 0.07)
    ARCADE = make_arcade()

    with open(os.path.join(vo_dir, "narracao.json"), encoding="utf-8") as f:
        FALAS[:] = json.load(f)["falas"]
    T.clear(), M.clear(), E.clear(), S.clear()
    t = LEAD
    for i, fa in enumerate(FALAS):
        w = fa["palavras"]
        m = t - w[0]["ini"]
        T.append(t)
        M.append(m)
        E.append(m + w[-1]["fim"])
        if i < len(GAPS):
            t = E[-1] + GAPS[i]
    assert E[-1] < DUR - 0.9, f"narração longa demais: termina em {E[-1]:.2f}s"
    S[:] = [0.0] + [T[i] - 0.5 for i in range(1, 8)] + [DUR]
    esperado = ["a", "gestão", "completa", "da", "sua", "paróquia", "em", "um", "só", "lugar"]
    assert [norm(w["palavra"]) for w in FALAS[0]["palavras"][11:]] == esperado
    assert [norm(w["palavra"]) for w in FALAS[7]["palavras"][2:]] == ["tecnologia", "a", "serviço", "da", "sua",
                                                                      "paróquia"]


# ───────────────────────────── componentes ─────────────────────────────
def bg_light(c, t):
    c.set_source(GRAD_LIGHT)
    c.paint()
    glow(c, 1560 + 70 * math.sin(t * 0.21), 170 + 50 * math.cos(t * 0.17), 760, "navy", 0.11)
    glow(c, 260 + 60 * math.cos(t * 0.19), 940 + 40 * math.sin(t * 0.23), 680, "orange", 0.12)
    off = (t * 14) % DOT_SP
    c.set_source_surface(DOTS_LIGHT, -DOT_SP + off, -DOT_SP + off * 0.5)
    c.mask(DOT_MASK)


def bg_navy(c, t):
    c.set_source(GRAD_NAVY)
    c.paint()
    c.set_source_surface(ARCADE, 0, 0)
    c.paint()
    glow(c, 1500 + 60 * math.sin(t * 0.2), 240, 820, "b_in", 0.13)
    glow(c, 230, 990, 700, "orange", 0.08)
    off = (t * 14) % DOT_SP
    c.set_source_surface(DOTS_NAVY, -DOT_SP + off, -DOT_SP + off * 0.5)
    c.mask(DOT_MASK)


def logo(c, x, y, s, sym=1.0, word=1.0, sub=1.0, a=1.0):
    """Logo em (x, y) com escala s em relação ao PNG original (376x110), montado em três partes."""
    c.save()
    c.translate(x, y)
    c.scale(s, s)

    def paint(alpha):
        c.save()
        c.scale(1 / LOGO_K, 1 / LOGO_K)
        c.set_source_surface(LOGO, 0, 0)
        c.get_source().set_filter(cairo.FILTER_GOOD)
        c.paint_with_alpha(clamp(alpha * a))
        c.restore()

    if sym > 0:
        c.save()
        c.translate(47, 56)
        c.scale(sym, sym)
        c.rotate(-0.45 * (1 - min(sym, 1.0)))
        c.translate(-47, -56)
        c.rectangle(0, 0, 94, 110)
        c.clip()
        paint(min(1.0, sym * 1.4))
        c.restore()
    if word > 0:
        c.save()
        c.rectangle(94, 0, 282 * word + 2, 74.5)
        c.clip()
        c.translate(-26 * (1 - word), 0)
        paint(min(1.0, word * 1.3))
        c.restore()
    if sub > 0:
        c.save()
        c.rectangle(94, 74.5, 284, 36)
        c.clip()
        c.translate(0, 14 * (1 - sub))
        paint(sub)
        c.restore()
    c.restore()


def logo_shine(c, x, y, s, p):
    if p <= 0 or p >= 1:
        return
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    sx = lerp(-80, 470, p)
    g = cairo.LinearGradient(sx - 32, 0, sx + 32, 36)
    g.add_color_stop_rgba(0, 1, 1, 1, 0)
    g.add_color_stop_rgba(0.5, 1, 1, 1, 0.45)
    g.add_color_stop_rgba(1, 1, 1, 1, 0)
    c.set_source(g)
    c.scale(1 / LOGO_K, 1 / LOGO_K)
    c.mask_surface(LOGO, 0, 0)
    c.restore()


def watermark(c, a=1.0):
    if a > 0:
        logo(c, 1880 - 376 * 0.36, 1040 - 110 * 0.36, 0.36, a=0.9 * a)


def icon(c, name, cx, cy, size, a=1.0):
    s, (w, h) = ICONS[name]
    k = size / max(w, h)
    c.save()
    c.translate(cx - w * k / 2, cy - h * k / 2)
    c.scale(k / ICON_K, k / ICON_K)
    c.set_source_surface(s, 0, 0)
    c.get_source().set_filter(cairo.FILTER_GOOD)
    c.paint_with_alpha(a)
    c.restore()


def any_icon(c, name, cx, cy, size, a=1.0):
    if name in ICONS:
        icon(c, name, cx, cy, size, a)
    else:
        vicon(c, name, cx, cy, size, a)


def vicon(c, name, cx, cy, size, a=1.0):
    """Ícones vetoriais no estilo chapado dos módulos (para o que não tem ícone no painel)."""
    c.save()
    c.translate(cx, cy)
    c.scale(size / 100, size / 100)
    if a < 1:
        c.push_group()
    if name == "chancelaria":
        rrect(c, -34, -44, 68, 88, 7)
        col(c, "#E8EEF8")
        c.fill_preserve()
        col(c, "navy")
        c.set_line_width(3)
        c.stroke()
        for i, w in enumerate((44, 36, 44, 26)):
            rrect(c, -24, -28 + i * 13, w, 5, 2.5)
            col(c, "navy")
            c.fill()
        for ang in (-0.35, 0.35):
            c.save()
            c.translate(20, 34)
            c.rotate(ang)
            c.move_to(-6, 0)
            c.line_to(6, 0)
            c.line_to(6, 26)
            c.line_to(0, 20)
            c.line_to(-6, 26)
            c.close_path()
            col(c, "orange2")
            c.fill()
            c.restore()
        c.arc(20, 30, 16, 0, TAU)
        col(c, "orange")
        c.fill()
        c.arc(20, 30, 9, 0, TAU)
        col(c, "white")
        c.set_line_width(2.5)
        c.stroke()
    elif name == "patrimonial":
        c.rectangle(-40, -6, 80, 52)
        col(c, "#E8EEF8")
        c.fill_preserve()
        col(c, "navy")
        c.set_line_width(3)
        c.stroke()
        c.move_to(-48, -4)
        c.line_to(0, -34)
        c.line_to(48, -4)
        c.close_path()
        col(c, "navy")
        c.fill()
        c.move_to(-12, -26)
        c.line_to(0, -50)
        c.line_to(12, -26)
        c.close_path()
        col(c, "orange")
        c.fill()
        stroke_poly(c, [(0, -50), (0, -64)], "navy", 4)
        stroke_poly(c, [(-6, -58), (6, -58)], "navy", 4)
        c.move_to(-11, 46)
        c.line_to(-11, 26)
        c.arc(0, 26, 11, PI, TAU)
        c.line_to(11, 46)
        c.close_path()
        col(c, "orange")
        c.fill()
        for wx in (-29, 19):
            c.move_to(wx, 22)
            c.line_to(wx, 10)
            c.arc(wx + 5, 10, 5, PI, TAU)
            c.line_to(wx + 10, 22)
            c.close_path()
            col(c, "#9FB4D8")
            c.fill()
    elif name == "lgpd":
        c.move_to(0, -48)
        c.curve_to(14, -38, 28, -36, 40, -36)
        c.line_to(40, -2)
        c.curve_to(40, 24, 22, 40, 0, 50)
        c.curve_to(-22, 40, -40, 24, -40, -2)
        c.line_to(-40, -36)
        c.curve_to(-28, -36, -14, -38, 0, -48)
        c.close_path()
        col(c, "navy")
        c.fill()
        c.arc(0, -2, 11, PI, TAU)
        col(c, "white")
        c.set_line_width(5)
        c.stroke()
        rrect(c, -17, -3, 34, 28, 5)
        col(c, "orange")
        c.fill()
        c.arc(0, 8, 4, 0, TAU)
        col(c, "navy")
        c.fill()
        c.rectangle(-1.6, 9, 3.2, 8)
        c.fill()
    if a < 1:
        c.pop_group_to_source()
        c.paint_with_alpha(a)
    c.restore()


def licon(c, name, x, y, color="white", lw=2.6):
    """Ícones de traço, 20 px, centrados em (x, y)."""
    c.save()
    c.translate(x, y)
    c.set_line_width(lw)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    col(c, color)
    if name == "check":
        stroke_poly(c, [(-7, 0), (-2, 5), (7, -5)], color, lw)
    elif name == "up":
        stroke_poly(c, [(-9, 6), (-3, 0), (1, 3), (8, -5)], color, lw)
        stroke_poly(c, [(2, -5), (8, -5), (8, 1)], color, lw)
    elif name == "down":
        stroke_poly(c, [(-9, -6), (-3, 0), (1, -3), (8, 5)], color, lw)
        stroke_poly(c, [(2, 5), (8, 5), (8, -1)], color, lw)
    elif name == "transfer":
        stroke_poly(c, [(-8, -4), (8, -4)], color, lw)
        stroke_poly(c, [(4, -8), (8, -4), (4, 0)], color, lw)
        stroke_poly(c, [(8, 4), (-8, 4)], color, lw)
        stroke_poly(c, [(-4, 0), (-8, 4), (-4, 8)], color, lw)
    elif name == "receipt":
        stroke_poly(c, [(-7, -9), (7, -9), (7, 9), (4.5, 7), (2, 9), (-0.5, 7), (-3, 9), (-5, 7), (-7, 9), (-7, -9)],
                    color, lw * 0.85)
        stroke_poly(c, [(-3.5, -4), (3.5, -4)], color, lw * 0.85)
        stroke_poly(c, [(-3.5, 1), (3.5, 1)], color, lw * 0.85)
    elif name == "calendar":
        rrect(c, -9, -7, 18, 16, 3)
        c.stroke()
        stroke_poly(c, [(-9, -2), (9, -2)], color, lw * 0.85)
        stroke_poly(c, [(-4, -10), (-4, -5)], color, lw)
        stroke_poly(c, [(4, -10), (4, -5)], color, lw)
    elif name == "clipboard":
        rrect(c, -8, -8, 16, 18, 3)
        c.stroke()
        stroke_poly(c, [(-3.5, -9.5), (3.5, -9.5)], color, lw * 1.2)
        stroke_poly(c, [(-4, 1), (-1, 4), (4, -2)], color, lw * 0.9)
    elif name == "doc":
        stroke_poly(c, [(3, -10), (-7, -10), (-7, 10), (7, 10), (7, -6), (3, -10), (3, -6), (7, -6)], color, lw * 0.85)
        stroke_poly(c, [(-3.5, 0), (3.5, 0)], color, lw * 0.85)
        stroke_poly(c, [(-3.5, 4.5), (3.5, 4.5)], color, lw * 0.85)
    elif name == "printer":
        rrect(c, -10, -4, 20, 11, 2.5)
        c.stroke()
        stroke_poly(c, [(-6, -4), (-6, -10), (6, -10), (6, -4)], color, lw * 0.9)
        stroke_poly(c, [(-6, 4), (-6, 10), (6, 10), (6, 4)], color, lw * 0.9)
    elif name == "lock":
        rrect(c, -6, -1, 12, 9, 2)
        c.fill()
        c.arc(0, -1, 4, PI, TAU)
        c.stroke()
    c.restore()


def bubble(c, name, x, y, e, a):
    """Ícone de módulo dentro de um círculo branco (raio 66) com sombra."""
    if e <= 0 or a <= 0:
        return
    c.save()
    c.translate(x, y)
    c.scale(e, e)
    if a < 1:
        c.push_group()
    shadow(c, -66, -66, 132, 132, 66, 20, 0.22, 12)
    c.arc(0, 0, 66, 0, TAU)
    col(c, "white")
    c.fill()
    any_icon(c, name, 0, 0, 86)
    if a < 1:
        c.pop_group_to_source()
        c.paint_with_alpha(a)
    c.restore()


CH = 46


def window(c, n, crop, scale, chrome=True, label="Cúria Online"):
    """Janela de navegador com o recorte `crop` da print `n`, canto superior esquerdo em (0, 0)."""
    x0, y0, x1, y1 = crop
    w = (x1 - x0) * scale
    h = (y1 - y0) * scale + (CH if chrome else 0)
    shadow(c, 0, 0, w, h, 16, 26, 0.30, 18)
    c.save()
    rrect(c, 0, 0, w, h, 14)
    c.clip()
    col(c, "white")
    c.paint()
    oy = 0
    if chrome:
        c.rectangle(0, 0, w, CH)
        col(c, "chrome")
        c.fill()
        for j, cc in enumerate(("#FF5F57", "#FEBC2E", "#28C840")):
            c.arc(26 + j * 22, CH / 2, 6.5, 0, TAU)
            col(c, cc)
            c.fill()
        uw = min(420, w - 240)
        ux = w / 2 - uw / 2
        rrect(c, ux, 9, uw, CH - 18, (CH - 18) / 2)
        col(c, "white")
        c.fill()
        licon(c, "lock", ux + 22, CH / 2 + 1, "muted", 2)
        font(c, 16)
        text(c, label, ux + 38, CH / 2 + 6, "muted")
        oy = CH
    c.translate(0, oy)
    c.scale(scale, scale)
    c.set_source_surface(SHOT[n], -x0, -y0)
    c.get_source().set_filter(cairo.FILTER_GOOD)
    c.rectangle(0, 0, x1 - x0, y1 - y0)
    c.fill()
    c.restore()
    rrect(c, 0, 0, w, h, 14)
    col(c, "line")
    c.set_line_width(1.5)
    c.stroke()
    return w, h, oy


def crop_img(c, n, r, x, y, scale, a=1.0):
    """Desenha só o retângulo r da print n, com canto em (x, y)."""
    c.save()
    c.translate(x, y)
    c.scale(scale, scale)
    c.set_source_surface(SHOT[n], -r[0], -r[1])
    c.get_source().set_filter(cairo.FILTER_GOOD)
    c.rectangle(0, 0, r[2] - r[0], r[3] - r[1])
    c.clip()
    c.paint_with_alpha(a)
    c.restore()


def wmap(r, crop, scale, oy=0.0, ox=0.0):
    return (ox + (r[0] - crop[0]) * scale, oy + (r[1] - crop[1]) * scale,
            ox + (r[2] - crop[0]) * scale, oy + (r[3] - crop[1]) * scale)


def focus_box(c, r, a, color="orange", pad=5, rad=10):
    if a <= 0:
        return
    x0, y0, x1, y1 = r[0] - pad, r[1] - pad, r[2] + pad, r[3] + pad
    for lw, aa in ((18, 0.08), (11, 0.14), (6, 0.24)):
        rrect(c, x0, y0, x1 - x0, y1 - y0, rad)
        col(c, color, a * aa)
        c.set_line_width(lw)
        c.stroke()
    rrect(c, x0, y0, x1 - x0, y1 - y0, rad)
    col(c, color, a)
    c.set_line_width(3.5)
    c.stroke()


def spotlight(c, area, r, a, pad=5, rad=10):
    if a <= 0:
        return
    c.save()
    c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
    c.rectangle(area[0], area[1], area[2] - area[0], area[3] - area[1])
    rrect(c, r[0] - pad, r[1] - pad, r[2] - r[0] + 2 * pad, r[3] - r[1] + 2 * pad, rad)
    col(c, "navy_deep", a)
    c.fill()
    c.restore()


def keyed_rect(t, keys, move=0.38):
    """keys: [(instante, retângulo)]; cada retângulo chega ao seu lugar no instante dado."""
    if t <= keys[0][0]:
        return keys[0][1]
    for (_, r0), (t1, r1) in zip(keys, keys[1:]):
        if t < t1:
            e = io3(prog(t, t1 - move, t1))
            return tuple(lerp(a, b, e) for a, b in zip(r0, r1))
    return keys[-1][1]


def ripple(c, x, y, t, t0, color, rmax=46):
    p = prog(t, t0, t0 + 0.55)
    if 0 < p < 1:
        c.arc(x, y, lerp(8, rmax, out3(p)), 0, TAU)
        col(c, color, 0.85 * (1 - p))
        c.set_line_width(4 * (1 - p) + 1)
        c.stroke()


def chip(c, x, y, label, ic, icol, t, t0, dark=False, size=25):
    """Etiqueta com ícone em círculo colorido; (x, y) é a ponta esquerda, no meio da altura."""
    p = prog(t, t0, t0 + 0.42)
    if p <= 0:
        return 0
    font(c, size, bold=True)
    w = adv(c, label) + 96
    h = 62
    e = oback(p, 1.7)
    c.save()
    c.translate(x + 30 * (1 - out3(p)), y)
    c.scale(e, e)
    c.push_group()
    if not dark:
        shadow(c, 0, -h / 2, w, h, h / 2, 14, 0.16, 6)
    rrect(c, 0, -h / 2, w, h, h / 2)
    col(c, "white", 1.0 if not dark else 0.12)
    c.fill_preserve()
    col(c, "line" if not dark else "white", 1.0 if not dark else 0.22)
    c.set_line_width(1.5)
    c.stroke()
    c.arc(32, 0, 21, 0, TAU)
    col(c, icol)
    c.fill()
    licon(c, ic, 32, 0, "white")
    text(c, label, 64, size * 0.36, "white" if dark else "text")
    c.pop_group_to_source()
    c.paint_with_alpha(min(1.0, p * 2.5))
    c.restore()
    return w


def chips_row(c, items, cx, y, t, dark=False, gap=26):
    font(c, 25, bold=True)
    ws = [adv(c, lab) + 96 for _, lab, _, _ in items]
    x = cx - (sum(ws) + gap * (len(ws) - 1)) / 2
    for (ic, lab, icol, t0), w in zip(items, ws):
        chip(c, x, y, lab, ic, icol, t, t0, dark)
        x += w + gap


def version_pill(c, cx, cy, t, t_pop, t_digits=None, size=32, digits=("2", ".0", ".1")):
    p = prog(t, t_pop, t_pop + 0.5)
    if p <= 0:
        return
    font(c, size, bold=True)
    tr = 3.0
    label = "VERSÃO"
    wl = twidth(c, label, tr)
    wd = [twidth(c, d, tr) for d in digits]
    gap = size * 0.45
    total = wl + gap + sum(wd) + tr * (len(digits) - 1)
    pw, ph = total + size * 2.1, size * 2.05
    e = oback(p, 1.7)
    c.save()
    c.translate(cx, cy)
    c.scale(e, e)
    shadow(c, -pw / 2, -ph / 2, pw, ph, ph / 2, 16, 0.25, 10)
    rrect(c, -pw / 2, -ph / 2, pw, ph, ph / 2)
    c.set_source(hgrad(-pw / 2, pw / 2, "orange", "orange2"))
    c.fill()
    x = -total / 2
    base = size * 0.36
    text(c, label, x, base, "white", track=tr)
    x += wl + gap
    for k, d in enumerate(digits):
        q = 1.0 if t_digits is None else out3(prog(t, t_digits[k] - 0.04, t_digits[k] + 0.22))
        if q > 0:
            text(c, d, x, base + 14 * (1 - q), "white", q, track=tr)
        x += wd[k] + tr
    c.restore()


def sweep(c, t, tc, direction=1):
    """Faixas inclinadas laranja, azul e marinho cruzando a tela; a troca de cena acontece em tc."""
    skew, De, Dx, st = 340, 0.32, 0.32, 0.05
    bands = ("orange", "navy", "ink")
    n = len(bands)
    for k, cc in enumerate(bands):
        lead_end = tc - (n - 1 - k) * st
        trail_start = tc + (n - 1 - k) * st
        lead = lerp(-skew, W + skew, io3(prog(t, lead_end - De, lead_end)))
        trail = lerp(-skew, W + skew, io3(prog(t, trail_start, trail_start + Dx)))
        if lead <= trail:
            continue
        pts = [(trail - skew / 2, H), (trail + skew / 2, 0), (lead + skew / 2, 0), (lead - skew / 2, H)]
        if direction < 0:
            pts = [(W - x, y) for x, y in pts]
        c.move_to(*pts[0])
        for p in pts[1:]:
            c.line_to(*p)
        c.close_path()
        col(c, cc)
        c.fill()


# ───────────────────────────── cena 1: abertura ─────────────────────────────
BUBBLES = [("dizimo", 250, 268), ("batismo", 162, 560), ("agenda", 292, 852),
           ("matrimonio", 1670, 268), ("financeiro", 1758, 560), ("crisma", 1628, 852)]
LS1 = 880 / 376


def s1_content(c, t):
    big_arch(c, t, 0.0, 1.9)
    for k, (nm, x, y) in enumerate(BUBBLES):
        p = prog(t, 1.2 + k * 0.09, 1.75 + k * 0.09)
        bubble(c, nm, x, y + 9 * math.sin(t * 1.3 + k * 1.1), oback(p, 1.6), min(1.0, p * 2))
    lx, ly = W / 2 - 376 * LS1 / 2, 405 - 110 * LS1 / 2
    glow(c, lx + 47 * LS1, ly + 56 * LS1, 300, "orange", 0.22 * out3(prog(t, 0.2, 0.8)) * (1 - prog(t, 0.9, 2.2)))
    logo(c, lx, ly, LS1, sym=oback(prog(t, 0.15, 0.85), 1.6), word=out3(prog(t, 0.5, 1.15)),
         sub=out3(prog(t, 0.85, 1.35)))
    tc = WT(1, "cúria")
    logo_shine(c, lx, ly, LS1, prog(t, tc - 0.1, tc + 0.75))
    version_pill(c, W / 2, 628, t, WT(1, "versão") - 0.12, [WT(1, "dois"), WT(1, "zero"), WT(1, "um")])
    shown = ["A", "gestão", "completa", "da", "sua", "paróquia,", "em", "um", "só", "lugar."]
    falas = FALAS[0]["palavras"][11:]
    items = [(s, M[0] + w["ini"], "ink" if k >= 6 else "text", k >= 6) for k, (s, w) in enumerate(zip(shown, falas))]
    synced_words(c, items, W / 2, 762, 42, t)


# ───────────────────────────── cena 2: painel inicial ─────────────────────────────
MON_X, MON_Y, MON_W = 784, 214, 1036
MON_S = MON_W / 1893
MON_H = 946 * MON_S
R_MODS, R_RES, R_FIN, R_BAT = (27, 128, 1236, 431), (1290, 128, 1868, 432), (1290, 450, 1868, 837), (274, 316, 494, 430)
TILES = [(x0, y0, x1, y1) for (y0, y1) in ((185, 298), (316, 430))
         for (x0, x1) in ((27, 246), (274, 494), (522, 741), (769, 988), (1016, 1235))]
STATS = [(1290, 185, 1566, 298), (1593, 185, 1868, 298), (1290, 317, 1566, 431), (1593, 317, 1868, 431)]


def mon(r):
    return (MON_X + r[0] * MON_S, MON_Y + r[1] * MON_S, MON_X + r[2] * MON_S, MON_Y + r[3] * MON_S)


def cam2(t):
    z = io3(prog(t, S[2] - 0.62, S[2]))
    r = mon(R_BAT)
    p0 = ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2)
    return p0, (lerp(p0[0], W / 2, z), lerp(p0[1], H / 2, z)), lerp(1.0, 4.5, z)


def zoom_rect2(t, e):
    p0, f, sc = cam2(t)
    r = mon(R_BAT)
    rr = (f[0] + (r[0] - p0[0]) * sc, f[1] + (r[1] - p0[1]) * sc, f[0] + (r[2] - p0[0]) * sc, f[1] + (r[3] - p0[1]) * sc)
    x0, y0 = lerp(rr[0], 0, e), lerp(rr[1], 0, e)
    return x0, y0, lerp(rr[2], W, e) - x0, lerp(rr[3], H, e) - y0


def pop_crop(c, r, t, t0, amp=0.12, dur=0.45):
    """Recorte da print do painel que 'pula' um pouco (dentro do monitor)."""
    b = bump(prog(t, t0, t0 + dur))
    if b <= 0:
        return
    rr = mon(r)
    cx, cy = (rr[0] + rr[2]) / 2, (rr[1] + rr[3]) / 2
    k = 1 + amp * b
    c.save()
    c.translate(cx, cy)
    c.scale(k, k)
    c.translate(-cx, -cy)
    shadow(c, rr[0], rr[1], rr[2] - rr[0], rr[3] - rr[1], 6, 10, 0.25 * b, 6)
    crop_img(c, 1, r, rr[0], rr[1], MON_S)
    c.restore()


def monitor(c, t):
    s0 = S[1]
    bz = 16
    x, y, w, h = MON_X, MON_Y, MON_W, MON_H
    nx = x + w / 2
    neck_top = y + h + bz - 4
    c.move_to(nx - 62, neck_top)
    c.line_to(nx + 62, neck_top)
    c.line_to(nx + 84, neck_top + 96)
    c.line_to(nx - 84, neck_top + 96)
    c.close_path()
    g = cairo.LinearGradient(nx - 84, 0, nx + 84, 0)
    g.add_color_stop_rgb(0, *_hex("#AEB6C4"))
    g.add_color_stop_rgb(0.5, *_hex("#D3D9E3"))
    g.add_color_stop_rgb(1, *_hex("#AEB6C4"))
    c.set_source(g)
    c.fill()
    shadow(c, nx - 200, neck_top + 92, 400, 20, 10, 12, 0.3, 6)
    rrect(c, nx - 200, neck_top + 92, 400, 20, 10)
    col(c, "#C3CAD6")
    c.fill()
    shadow(c, x - bz, y - bz, w + 2 * bz, h + 2 * bz, 24, 30, 0.35, 26)
    rrect(c, x - bz, y - bz, w + 2 * bz, h + 2 * bz, 24)
    col(c, "#161A24")
    c.fill()
    c.save()
    c.rectangle(x, y, w, h)
    c.clip()
    crop_img(c, 1, (0, 0, 1893, 946), x, y, MON_S)
    keys = [(WT(2, "módulos") - 0.05, mon(R_MODS)), (WT(2, "resumo") - 0.05, mon(R_RES)),
            (WT(2, "financeiro") - 0.05, mon(R_FIN)), (S[2] - 0.62, mon(R_BAT))]
    fa = out3(prog(t, keys[0][0] - 0.35, keys[0][0])) * (1 - prog(t, S[2] - 0.3, S[2] - 0.08))
    fr = keyed_rect(t, keys, 0.42)
    spotlight(c, (x, y, x + w, y + h), fr, 0.42 * fa, 4, 8)
    for k, r in enumerate(TILES):
        pop_crop(c, r, t, keys[0][0] + 0.05 + k * 0.05)
    for k, r in enumerate(STATS):
        pop_crop(c, r, t, keys[1][0] + 0.05 + k * 0.07, 0.1)
    focus_box(c, fr, fa, "orange", 4, 8)
    on = out3(prog(t, s0 + 0.45, s0 + 1.0))
    if on < 1:
        c.rectangle(x, y, w, h)
        col(c, "navy_deep", 1 - on)
        c.fill()
    g = cairo.LinearGradient(x, y, x + w * 0.6, y + h)
    g.add_color_stop_rgba(0, 1, 1, 1, 0.07)
    g.add_color_stop_rgba(0.5, 1, 1, 1, 0.0)
    c.set_source(g)
    c.paint()
    c.restore()


BUL2 = [("Acesso a todos os módulos", "módulos"), ("Resumo pastoral do ano", "resumo"),
        ("Histórico financeiro", "financeiro")]


def s2_content(c, t):
    s0 = S[1]
    fade = 1 - prog(t, S[2] - 0.9, S[2] - 0.55)
    if fade > 0:
        c.push_group()
        pill(c, 120, 318, "PAINEL INICIAL", "mod1", "mod2", t, s0 + 0.25)
        head_lines(c, ["Visão geral", "da paróquia"], 120, 456, 66, 78, "ink", t, s0 + 0.35)
        for k, (s, wd) in enumerate(BUL2):
            tb = WT(2, wd) - 0.12
            p = prog(t, tb, tb + 0.4)
            if p <= 0:
                continue
            y = 628 + k * 64
            e = oback(p, 1.8)
            c.save()
            c.translate(138, y - 10)
            c.scale(e, e)
            c.arc(0, 0, 17, 0, TAU)
            col(c, "orange")
            c.fill()
            check(c, 0, 0, 20, 1, "white", 3.2)
            c.restore()
            font(c, 30)
            text(c, s, 172 + 18 * (1 - out3(p)), y, "text", min(1.0, p * 2))
        watermark(c)
        c.pop_group_to_source()
        c.paint_with_alpha(fade)
    p0, f, sc = cam2(t)
    rise = out3(prog(t, s0 + 0.05, s0 + 0.85))
    c.save()
    c.translate(f[0], f[1])
    c.scale(sc, sc)
    c.translate(-p0[0], -p0[1] + 160 * (1 - rise))
    if rise < 1:
        c.push_group()
    monitor(c, t)
    if rise < 1:
        c.pop_group_to_source()
        c.paint_with_alpha(rise)
    c.restore()


# ───────────────────────────── cena 3: sacramentos ─────────────────────────────
SAC = [("batismo", "BATISMO", "blue", "batismos"), ("eucaristia", "EUCARISTIA", "dark", "eucaristias"),
       ("crisma", "CRISMA", "red", "crismas"), ("matrimonio", "MATRIMÔNIO", "gold", "matrimônios")]
CW3, CH3, G3 = 344, 392, 40
CROP_BAT = (0, 72, 1889, 470)
CROP_MAT = (0, 0, 1888, 700)
TAB_AG, TAB_PREP, TAB_CERT = (541, 111, 665, 151), (409, 111, 533, 151), (672, 111, 796, 151)


def sac_card(c, nm, label, cc):
    shadow(c, -CW3 / 2, -CH3 / 2, CW3, CH3, 28, 26, 0.38, 20)
    rrect(c, -CW3 / 2, -CH3 / 2, CW3, CH3, 28)
    col(c, "white")
    c.fill()
    c.arc(0, -52, 98, 0, TAU)
    col(c, cc, 0.08)
    c.fill()
    icon(c, nm, 0, -52, 160)
    font(c, 32, bold=True)
    text(c, label, 0, 114, "ink", align="c", track=1.0)
    rrect(c, -48, 148, 96, 8, 4)
    col(c, cc)
    c.fill()


def s3_content(c, t):
    s0 = S[2]
    pill(c, 120, 118, "SACRAMENTOS", "mod1", "mod2", t, s0 + 0.2)
    head_lines(c, ["Registro completo dos sacramentos"], 120, 250, 58, 0, "white", t, s0 + 0.3)
    t_out = WT(3, "com") - 0.34
    x0 = W / 2 - (4 * CW3 + 3 * G3) / 2
    for k, (nm, label, cc, wd) in enumerate(SAC):
        tw = WT(3, wd) - 0.12
        p = prog(t, tw, tw + 0.55)
        q = in3(prog(t, t_out + k * 0.05, t_out + k * 0.05 + 0.34))
        if p <= 0 or q >= 1:
            continue
        e = oback(p, 1.5)
        a = min(1.0, p * 2.2) * (1 - q)
        c.save()
        c.translate(x0 + k * (CW3 + G3) + CW3 / 2,
                    392 + CH3 / 2 + 80 * (1 - out3(p)) - 150 * q + 6 * math.sin(t * 1.6 + k))
        sc = lerp(0.75, 1.0, e)
        c.scale(sc, sc)
        c.push_group()
        sac_card(c, nm, label, cc)
        c.pop_group_to_source()
        c.paint_with_alpha(a)
        c.restore()
    # telas reais: matrimônio atrás, batismo na frente
    tb = t_out + 0.08
    pb = out3(prog(t, tb, tb + 0.6))
    if pb > 0:
        c.save()
        c.translate(856 + 120 * (1 - pb), 292 - 40 * (1 - pb))
        c.rotate(0.035)
        c.push_group()
        window(c, 3, CROP_MAT, 0.5)
        c.pop_group_to_source()
        c.paint_with_alpha(pb)
        c.restore()
    pf = out3(prog(t, tb + 0.1, tb + 0.7))
    if pf > 0:
        sc = 0.78
        ww = (CROP_BAT[2] - CROP_BAT[0]) * sc
        c.save()
        c.translate(W / 2, 372 + 90 * (1 - pf))
        k = lerp(0.94, 1.0, pf)
        c.scale(k, k)
        c.translate(-ww / 2, 0)
        c.push_group()
        window(c, 4, CROP_BAT, sc)
        tabs = [(WT(3, "agendamento") - 0.06, TAB_AG), (WT(3, "preparação") - 0.06, TAB_PREP),
                (WT(3, "certidões") - 0.06, TAB_CERT)]
        keys = [(tk, wmap(r, CROP_BAT, sc, CH)) for tk, r in tabs]
        fa = out3(prog(t, keys[0][0] - 0.3, keys[0][0]))
        fr = keyed_rect(t, keys, 0.36)
        for tk, r in tabs:
            b = bump(prog(t, tk, tk + 0.5))
            if b > 0:
                rr = wmap(r, CROP_BAT, sc, CH)
                cx, cy = (rr[0] + rr[2]) / 2, (rr[1] + rr[3]) / 2
                kk = 1 + 0.18 * b
                c.save()
                c.translate(cx, cy)
                c.scale(kk, kk)
                c.translate(-cx, -cy)
                shadow(c, rr[0], rr[1], rr[2] - rr[0], rr[3] - rr[1], 6, 10, 0.3 * b, 5)
                crop_img(c, 4, r, rr[0], rr[1], sc)
                c.restore()
        focus_box(c, fr, fa, "orange", 5, 9)
        c.pop_group_to_source()
        c.paint_with_alpha(pf)
        c.restore()
        chips_row(c, [("calendar", "Agendamento", "orange", WT(3, "agendamento") - 0.06),
                      ("clipboard", "Preparação", "orange", WT(3, "preparação") - 0.06),
                      ("doc", "Certidões", "orange", WT(3, "certidões") - 0.06)], W / 2, 852, t, dark=True)


# ───────────────────────────── cena 4: dízimo ─────────────────────────────
CROP_LANC = (315, 488, 1574, 728)
LANC_S = 0.83
ROWS = [(570, 600), (601, 632), (633, 663), (664, 695), (696, 727)]
BARS4 = [("Mai", 0.52), ("Jun", 0.60), ("Jul", 0.56), ("Ago", 0.72), ("Set", 0.66), ("Out", 0.88)]


def s4_content(c, t):
    s0 = S[3]
    p = prog(t, s0 + 0.2, s0 + 0.7)
    bubble(c, "dizimo", 178, 228, 0.92 * oback(p, 1.6), min(1.0, p * 2))
    pill(c, 120, 330, "DÍZIMO", "his1", "his2", t, s0 + 0.3)
    head_lines(c, ["Contribuições", "sob controle"], 120, 462, 64, 76, "ink", t, s0 + 0.4)
    ts = WT(4, "contribuição") - 0.25
    for k, s in enumerate(("Cada lançamento registrado,", "com histórico mês a mês.")):
        q = out3(prog(t, ts + k * 0.12, ts + k * 0.12 + 0.45))
        font(c, 28)
        text(c, s, 120, 612 + k * 42 + 14 * (1 - q), "muted", q)
    # lista de lançamentos de dízimo (print do financeiro)
    pa = out3(prog(t, s0 + 0.35, s0 + 0.95))
    if pa > 0:
        c.save()
        c.translate(790 + 140 * (1 - pa), 214)
        c.push_group()
        w, h, _ = window(c, 2, CROP_LANC, LANC_S, chrome=False)
        t_r = WT(4, "cada")
        for k, (y0, y1) in enumerate(ROWS):
            ry0, ry1 = (y0 - CROP_LANC[1]) * LANC_S, (y1 - CROP_LANC[1]) * LANC_S
            b = bump(prog(t, t_r + k * 0.2, t_r + k * 0.2 + 0.55))
            if b > 0:
                c.rectangle(0, ry0, w, ry1 - ry0)
                col(c, "orange", 0.18 * b)
                c.fill()
                c.rectangle(0, ry0, 5, ry1 - ry0)
                col(c, "orange", b)
                c.fill()
        c.pop_group_to_source()
        c.paint_with_alpha(pa)
        for k, (y0, y1) in enumerate(ROWS):
            ry = ((y0 + y1) / 2 - CROP_LANC[1]) * LANC_S
            q = prog(t, t_r + k * 0.2 + 0.12, t_r + k * 0.2 + 0.47)
            if q > 0:
                e = oback(q, 2.0)
                c.save()
                c.translate(w, ry)
                c.scale(e, e)
                c.arc(0, 0, 14, 0, TAU)
                col(c, "green")
                c.fill()
                check(c, 0, 0, 16, 1, "white", 2.8)
                c.restore()
        c.restore()
    # histórico mensal
    pb = out3(prog(t, s0 + 0.55, s0 + 1.15))
    if pb > 0:
        cw, chh = 1045, 400
        c.save()
        c.translate(790, 470 + 70 * (1 - pb))
        c.push_group()
        shadow(c, 0, 0, cw, chh, 18, 24, 0.22, 14)
        rrect(c, 0, 0, cw, chh, 18)
        col(c, "white")
        c.fill()
        font(c, 27, bold=True)
        text(c, "Histórico de contribuições", 40, 62, "ink")
        rrect(c, cw - 170, 44, 22, 22, 6)
        c.set_source(hgrad(cw - 170, cw - 148, "his1", "his2"))
        c.fill()
        font(c, 21)
        text(c, "Dízimo", cw - 138, 62, "muted")
        x0, x1, ytop, ybot = 70, cw - 60, 110, 330
        for j in range(4):
            yy = lerp(ybot, ytop, j / 3)
            c.move_to(x0, yy)
            c.line_to(x1, yy)
            col(c, "line", 0.8)
            c.set_line_width(1.5)
            c.stroke()
        bw = 92
        gap = (x1 - x0 - bw * len(BARS4)) / (len(BARS4) - 1)
        tg = WT(4, "histórico") - 0.15
        for j, (mes, v) in enumerate(BARS4):
            g = oback(prog(t, tg + j * 0.09, tg + j * 0.09 + 0.5), 1.3)
            bx = x0 + j * (bw + gap)
            hh = (ybot - ytop) * v * g
            if hh > 1:
                rrect(c, bx, ybot - hh, bw, hh, 10)
                gr = cairo.LinearGradient(0, ybot - hh, 0, ybot)
                gr.add_color_stop_rgb(0, *P["his1"])
                gr.add_color_stop_rgb(1, *P["his2"])
                c.set_source(gr)
                c.fill()
            font(c, 21)
            text(c, mes, bx + bw / 2, ybot + 38, "muted", align="c")
        c.pop_group_to_source()
        c.paint_with_alpha(pb)
        c.restore()
    watermark(c)


# ───────────────────────────── cena 5: financeiro ─────────────────────────────
CROP_FIN = (0, 0, 1600, 745)
FIN_S, FIN_X, FIN_Y = 0.69, 752, 236
R_CAIXA = (1262, 118, 1574, 406)
BTN = {"entrada": (471, 429, 613, 463), "saida": (333, 429, 462, 463), "transf": (622, 429, 765, 463),
       "recibo": (774, 429, 883, 463)}
CH5 = [("up", "Entradas", "b_in", "entradas", "entrada"), ("down", "Saídas", "b_out", "saídas", "saida"),
       ("transfer", "Transferências", "b_tr", "transferências", "transf"),
       ("receipt", "Recibos", "b_rec", "recibos", "recibo")]
REC = [0.32, 0.62, 0.37, 0.06]
DES = [0.72, 0.11, 0.25, 0.04]


def line_chart(c, xs, ys, p, color):
    if p <= 0:
        return
    seg = [math.dist((xs[i], ys[i]), (xs[i + 1], ys[i + 1])) for i in range(len(xs) - 1)]
    L = sum(seg) * clamp(p)
    c.move_to(xs[0], ys[0])
    pts = [(xs[0], ys[0])]
    for i, sl in enumerate(seg):
        if L >= sl:
            c.line_to(xs[i + 1], ys[i + 1])
            pts.append((xs[i + 1], ys[i + 1]))
            L -= sl
        else:
            k = L / sl
            c.line_to(lerp(xs[i], xs[i + 1], k), lerp(ys[i], ys[i + 1], k))
            break
    col(c, color)
    c.set_line_width(4)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.stroke()
    for (x, y) in pts:
        c.arc(x, y, 7, 0, TAU)
        col(c, "white")
        c.fill_preserve()
        col(c, color)
        c.set_line_width(3)
        c.stroke()


def s5_content(c, t):
    s0 = S[4]
    pill(c, 120, 268, "FINANCEIRO", "navy", "b_in", t, s0 - 1.5)
    head_lines(c, ["Finanças", "em ordem"], 120, 402, 66, 78, "ink", t, s0 - 1.5)
    for k, (ic, lab, cc, wd, _) in enumerate(CH5):
        chip(c, 120, 572 + k * 76, lab, ic, cc, t, WT(5, wd) - 0.08)
    c.save()
    c.translate(FIN_X, FIN_Y)
    w, h, oy = window(c, 2, CROP_FIN, FIN_S)
    keys = [(WT(5, "financeiro") - 0.05, wmap(R_CAIXA, CROP_FIN, FIN_S, oy))]
    for _, _, _, wd, b in CH5:
        keys.append((WT(5, wd) - 0.08, wmap(BTN[b], CROP_FIN, FIN_S, oy)))
    fa = out3(prog(t, keys[0][0] - 0.3, keys[0][0])) * (1 - prog(t, WT(5, "compare") - 0.1, WT(5, "compare") + 0.3))
    fr = keyed_rect(t, keys, 0.36)
    spotlight(c, (0, oy, w, h), fr, 0.32 * fa, 5, 8)
    focus_box(c, fr, fa, "orange", 5, 8)
    for _, _, cc, wd, b in CH5:
        r = wmap(BTN[b], CROP_FIN, FIN_S, oy)
        ripple(c, (r[0] + r[2]) / 2, (r[1] + r[3]) / 2, t, WT(5, wd) - 0.02, cc)
    c.restore()
    # receitas x despesas
    tr = WT(5, "receitas")
    pc = out3(prog(t, tr - 0.4, tr + 0.15))
    if pc > 0:
        cw, chh = 660, 350
        c.save()
        c.translate(1190, 606 + 80 * (1 - pc))
        c.push_group()
        shadow(c, 0, 0, cw, chh, 18, 26, 0.28, 16)
        rrect(c, 0, 0, cw, chh, 18)
        col(c, "white")
        c.fill()
        font(c, 25, bold=True)
        text(c, "Receitas x Despesas", 34, 54, "ink")
        font(c, 18)
        for j, (lab, cc) in enumerate((("Receita", "receita"), ("Despesa", "despesa"))):
            lx = cw - 250 + j * 122
            rrect(c, lx, 38, 18, 18, 5)
            col(c, cc)
            c.fill()
            text(c, lab, lx + 26, 54, "muted")
        x0, x1, ytop, ybot = 60, cw - 50, 96, 284
        for j in range(4):
            yy = lerp(ybot, ytop, j / 3)
            c.move_to(x0, yy)
            c.line_to(x1, yy)
            col(c, "line", 0.8)
            c.set_line_width(1.5)
            c.stroke()
        xs = [lerp(x0, x1, j / 3) for j in range(4)]
        line_chart(c, xs, [lerp(ybot, ytop, v) for v in REC], io3(prog(t, tr, tr + 0.85)), "receita")
        td = WT(5, "despesas")
        line_chart(c, xs, [lerp(ybot, ytop, v) for v in DES], io3(prog(t, td, td + 0.85)), "despesa")
        font(c, 19)
        for x, mes in zip(xs, ("Jul", "Ago", "Set", "Out")):
            text(c, mes, x, ybot + 40, "muted", align="c")
        c.pop_group_to_source()
        c.paint_with_alpha(pc)
        c.restore()
    watermark(c)


# ───────────────────────────── cena 6: relatórios e impressos ─────────────────────────────
STRIP = (0, 100, 1065, 163)
TAB_PC, TAB_RZ, TAB_DM = (410, 111, 533, 151), (805, 111, 928, 151), (936, 111, 1059, 151)
RCARDS = [(x0, y0, x0 + 601, y0 + 65) for y0 in (276, 361, 445, 530, 615) for x0 in (336, 957)]
RC_S = 0.85
CH6 = [("check", "Prestação de contas", "prestação"), ("check", "Razão", "razão"),
       ("check", "Demonstrativos", "demonstrativos"), ("doc", "Certidões", "certidões"),
       ("doc", "Declarações", "declarações")]
PR_CX, PR_TOP = 1330, 640
BTN6 = (846, 728, 216, 66)


def doc_sheet(c, title):
    w, h = 300, 390
    shadow(c, -w / 2, -h / 2, w, h, 8, 18, 0.3, 10)
    rrect(c, -w / 2, -h / 2, w, h, 8)
    col(c, "white")
    c.fill()
    c.rectangle(-w / 2, -h / 2, w, 10)
    c.set_source(hgrad(-w / 2, w / 2, "orange", "orange2"))
    c.fill()
    stroke_poly(c, [(0, -150), (0, -118)], "orange", 6)
    stroke_poly(c, [(-11, -139), (11, -139)], "orange", 6)
    font(c, 19, bold=True)
    text(c, title, 0, -84, "ink", align="c", track=0.6)
    for i, frac in enumerate((0.86, 0.78, 0.82, 0.6, 0.84, 0.7, 0.5)):
        rrect(c, -w * 0.4, -54 + i * 26, w * 0.8 * frac, 8, 4)
        col(c, "#DCE3EE")
        c.fill()
    c.arc(-78, 140, 26, 0, TAU)
    col(c, "orange")
    c.set_line_width(3)
    c.stroke()
    c.arc(-78, 140, 17, 0, TAU)
    col(c, "orange", 0.35)
    c.fill()
    stroke_poly(c, [(20, 150), (120, 150)], "muted", 2)


def printer(c, t, busy):
    cx, top = PR_CX, PR_TOP
    sh = 1.3 * math.sin(t * 95) if busy else 0.0
    c.save()
    c.translate(sh, 0)
    shadow(c, cx - 240, top + 40, 480, 190, 28, 24, 0.35, 18)
    rrect(c, cx - 240, top + 40, 480, 190, 28)
    g = cairo.LinearGradient(0, top + 40, 0, top + 230)
    g.add_color_stop_rgb(0, *_hex("#F2F5FA"))
    g.add_color_stop_rgb(1, *_hex("#D3DAE6"))
    c.set_source(g)
    c.fill()
    rrect(c, cx - 200, top, 400, 70, 20)
    col(c, "#C4CDDC")
    c.fill()
    rrect(c, cx - 170, top + 58, 340, 12, 6)
    col(c, "#2D3748")
    c.fill()
    rrect(c, cx + 90, top + 104, 110, 40, 10)
    col(c, "navy")
    c.fill()
    led = (0.5 + 0.5 * math.sin(t * 18)) if busy else 0.25
    c.arc(cx + 180, top + 124, 6, 0, TAU)
    col(c, "green", 0.4 + 0.6 * led)
    c.fill()
    rrect(c, cx - 190, top + 170, 380, 16, 8)
    col(c, "#B9C2D2")
    c.fill()
    c.restore()


def cursor(c, x, y, s=1.0):
    pts = [(0, 0), (0, 27), (7, 21), (12, 32), (17, 30), (12, 19), (21, 19)]
    c.save()
    c.translate(x, y)
    c.scale(1.6 * s, 1.6 * s)
    c.move_to(*pts[0])
    for p in pts[1:]:
        c.line_to(*p)
    c.close_path()
    col(c, "white")
    c.fill_preserve()
    col(c, "ink")
    c.set_line_width(1.6)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.stroke()
    c.restore()


def doc_flight(c, t, td, title, final, rot):
    e1 = io3(prog(t, td, td + 0.6))
    if e1 <= 0:
        return
    e2 = io3(prog(t, td + 0.55, td + 1.15))
    slot = PR_TOP + 64
    hh = 390
    cy0 = slot + hh / 2 - hh * e1
    x = lerp(PR_CX, final[0], e2)
    y = lerp(cy0, final[1], e2)
    c.save()
    if e2 <= 0:
        c.rectangle(0, 0, W, slot)
        c.clip()
    c.translate(x, y + 5 * math.sin(t * 1.5 + rot * 20) * e2)
    c.rotate(rot * e2)
    doc_sheet(c, title)
    c.restore()


def s6_content(c, t):
    s0 = S[5]
    pill(c, 120, 268, "RELATÓRIOS E IMPRESSOS", "orange", "his1", t, s0 + 0.25)
    head_lines(c, ["Documentos em", "poucos cliques"], 120, 402, 62, 74, "white", t, s0 + 0.35)
    for k, (ic, lab, wd) in enumerate(CH6):
        chip(c, 120, 562 + k * 68, lab, ic, "orange", t, WT(6, wd) - 0.08, dark=True, size=24)
    t_imp = WT(6, "imprima")
    ta = t_imp - 0.55
    qa = in3(prog(t, ta, ta + 0.4))
    if qa < 1:
        pa = out3(prog(t, s0 + 0.25, s0 + 0.85))
        c.save()
        c.translate(770 + 90 * (1 - pa), 246 - 120 * qa)
        c.push_group()
        sw, sh = STRIP[2] - STRIP[0], STRIP[3] - STRIP[1]
        shadow(c, 0, 0, sw, sh, 12, 20, 0.35, 12)
        c.save()
        rrect(c, 0, 0, sw, sh, 12)
        c.clip()
        crop_img(c, 7, STRIP, 0, 0, 1.0)
        c.restore()
        rrect(c, 0, 0, sw, sh, 12)
        col(c, "white", 0.25)
        c.set_line_width(1.5)
        c.stroke()
        keys = [(WT(6, "prestação") - 0.06, wmap(TAB_PC, STRIP, 1.0)), (WT(6, "razão") - 0.06, wmap(TAB_RZ, STRIP, 1.0)),
                (WT(6, "demonstrativos") - 0.06, wmap(TAB_DM, STRIP, 1.0))]
        fa = out3(prog(t, keys[0][0] - 0.3, keys[0][0]))
        focus_box(c, keyed_rect(t, keys, 0.32), fa, "orange", 3, 8)
        t_rel = WT(6, "relatórios") - 0.25
        for k, r in enumerate(RCARDS):
            p = out3(prog(t, t_rel + k * 0.055, t_rel + k * 0.055 + 0.45))
            if p <= 0:
                continue
            col_, row = k % 2, k // 2
            x = col_ * (511 + 24) + 60 * (1 - p)
            y = 98 + row * 72
            rw, rh = (r[2] - r[0]) * RC_S, (r[3] - r[1]) * RC_S
            c.save()
            c.push_group()
            shadow(c, x, y, rw, rh, 6, 14, 0.3, 8)
            crop_img(c, 7, r, x, y, RC_S)
            c.pop_group_to_source()
            c.paint_with_alpha(p)
            c.restore()
        c.pop_group_to_source()
        c.paint_with_alpha(pa * (1 - qa))
        c.restore()
    # impressão
    pp = out3(prog(t, ta + 0.1, ta + 0.6))
    if pp > 0:
        td1, td2 = WT(6, "certidões") - 0.25, WT(6, "declarações") - 0.25
        busy = td1 <= t <= td1 + 0.7 or td2 <= t <= td2 + 0.7
        c.save()
        c.translate(0, 160 * (1 - pp))
        c.push_group()
        doc_flight(c, t, td1, "CERTIDÃO DE BATISMO", (1172, 360), -0.10)
        doc_flight(c, t, td2, "DECLARAÇÃO", (1492, 378), 0.09)
        printer(c, t, busy)
        bx, by, bw, bh = BTN6
        click = prog(t, t_imp - 0.02, t_imp + 0.16)
        k = 1 - 0.07 * bump(click)
        c.save()
        c.translate(bx + bw / 2, by + bh / 2)
        c.scale(k, k)
        shadow(c, -bw / 2, -bh / 2, bw, bh, bh / 2, 16, 0.35, 10)
        rrect(c, -bw / 2, -bh / 2, bw, bh, bh / 2)
        c.set_source(hgrad(-bw / 2, bw / 2, "orange", "orange2"))
        c.fill()
        licon(c, "printer", -bw / 2 + 40, 0, "white", 2.6)
        font(c, 25, bold=True)
        text(c, "Imprimir", -bw / 2 + 66, 9, "white")
        c.restore()
        ripple(c, bx + bw / 2, by + bh / 2, t, t_imp, "orange", 70)
        c.pop_group_to_source()
        c.paint_with_alpha(pp)
        c.restore()
        mv = io3(prog(t, ta + 0.35, t_imp - 0.06))
        out_ = io3(prog(t, t_imp + 0.6, t_imp + 1.1))
        if mv > 0 and out_ < 1:
            x = lerp(1120, bx + bw * 0.62, mv) + 160 * out_
            y = lerp(1010, by + bh * 0.55, mv) + 140 * out_
            press = 1 - 0.12 * bump(prog(t, t_imp - 0.02, t_imp + 0.16))
            c.push_group()
            cursor(c, x, y, press)
            c.pop_group_to_source()
            c.paint_with_alpha(min(1.0, mv * 3) * (1 - out_))


# ───────────────────────────── cena 7: e muito mais ─────────────────────────────
TILE7 = [("catequese", "CATEQUESE", None, "catequese"), ("chancelaria", "CHANCELARIA", None, "chancelaria"),
         ("agenda", "AGENDA", None, "agenda"), ("intencao", "INTENÇÕES DE MISSA", None, "intenções"),
         ("patrimonial", "PATRIMONIAL", None, "patrimonial"), ("lgpd", "LGPD", "Proteção de dados", "lei")]
TW7, TH7, G7 = 380, 222, 40
LS8 = 860 / 376
SYM8 = (W / 2 - 376 * LS8 / 2 + 47 * LS8, 400 - 110 * LS8 / 2 + 56 * LS8)  # centro do símbolo do logo final
X7 = W / 2 - (3 * TW7 + 2 * G7) / 2
Y7 = (342, 604)


def tile7(c, nm, label, sub):
    shadow(c, -TW7 / 2, -TH7 / 2, TW7, TH7, 24, 22, 0.22, 14)
    rrect(c, -TW7 / 2, -TH7 / 2, TW7, TH7, 24)
    col(c, "white")
    c.fill()
    any_icon(c, nm, 0, -30, 104)
    font(c, 24, bold=True)
    text(c, label, 0, 66 if sub else 74, "ink", align="c", track=0.8)
    if sub:
        font(c, 19)
        text(c, sub, 0, 94, "muted", align="c")


def s7_content(c, t):
    s0, s8 = S[6], S[7]
    q = io3(prog(t, s8 - 0.3, s8 + 0.28))
    if q < 1:
        c.push_group()
        pill(c, W / 2, 110, "E MUITO MAIS", "mod1", "mod2", t, s0 + 0.25, align="c")
        head_lines(c, ["Recursos para toda a rotina paroquial"], W / 2, 254, 56, 0, "ink", t, s0 + 0.35, align="c")
        watermark(c)
        c.pop_group_to_source()
        c.paint_with_alpha(1 - min(1.0, q * 2))
    for k, (nm, label, sub, wd) in enumerate(TILE7):
        tw = WT(7, wd) - 0.12
        p = prog(t, tw, tw + 0.5)
        if p <= 0:
            continue
        e = oback(p, 1.6)
        cx = X7 + (k % 3) * (TW7 + G7) + TW7 / 2
        cy = Y7[k // 3] + TH7 / 2 + 5 * math.sin(t * 1.5 + k)
        qk = io3(prog(t, s8 - 0.3 + (5 - k) * 0.025, s8 + 0.2 + (5 - k) * 0.025))
        x, y = lerp(cx, SYM8[0], qk), lerp(cy + 60 * (1 - out3(p)), SYM8[1], qk)
        sc = lerp(0.6, 1.0, e) * (1 - 0.9 * qk)
        a = min(1.0, p * 2.2) * (1 - qk)
        if a <= 0:
            continue
        c.save()
        c.translate(x, y)
        c.scale(sc, sc)
        c.rotate(0.06 * (1 - out3(p)) * (1 if k % 2 else -1))
        c.push_group()
        tile7(c, nm, label, sub)
        c.pop_group_to_source()
        c.paint_with_alpha(a)
        c.restore()


# ───────────────────────────── cena 8: encerramento ─────────────────────────────


def s8_content(c, t):
    s0 = S[7]
    big_arch(c, t, s0 + 0.05, s0 + 1.4)
    lx, ly = W / 2 - 376 * LS8 / 2, 400 - 110 * LS8 / 2
    glow(c, lx + 47 * LS8, ly + 56 * LS8, 320, "orange", 0.22 * out3(prog(t, s0, s0 + 0.6)) * (1 - prog(t, s0 + 0.8, s0 + 2.2)))
    logo(c, lx, ly, LS8, sym=oback(prog(t, s0 + 0.05, s0 + 0.65), 1.6), word=out3(prog(t, s0 + 0.3, s0 + 0.9)),
         sub=out3(prog(t, s0 + 0.55, s0 + 1.0)))
    version_pill(c, W / 2, 620, t, s0 + 0.8)
    shown = ["Tecnologia", "a", "serviço", "da", "sua", "paróquia."]
    falas = FALAS[7]["palavras"][2:]
    items = [(s, M[7] + w["ini"], "ink" if k >= 4 else "text", k >= 4) for k, (s, w) in enumerate(zip(shown, falas))]
    synced_words(c, items, W / 2, 752, 46, t)
    logo_shine(c, lx, ly, LS8, prog(t, DUR - 1.3, DUR - 0.5))


# ───────────────────────────── composição ─────────────────────────────
def frame(c, t):
    c.new_path()
    s1, s2, s3, s4, s5, s6, s7, s8 = S[:8]
    if t < s2:
        bg_light(c, t)
        s1_content(c, t)
    elif t < s3:
        bg_light(c, t)
        s2_content(c, t)
        e = io3(prog(t, s3 - 0.45, s3))
        if e > 0:
            x, y, w, h = zoom_rect2(t, e)
            c.save()
            rrect(c, x, y, w, h, lerp(14, 0, e))
            c.clip()
            bg_navy(c, t)
            s3_content(c, t)
            c.restore()
    elif t < s4:
        bg_navy(c, t)
        s3_content(c, t)
    elif t < s5 - 0.4:
        bg_light(c, t)
        s4_content(c, t)
    elif t < s5 + 0.4:
        e = io3(prog(t, s5 - 0.4, s5 + 0.4))
        bg_light(c, t)
        c.save()
        c.translate(-W * e, 0)
        s4_content(c, t)
        c.restore()
        c.save()
        c.translate(W * (1 - e), 0)
        s5_content(c, t)
        c.restore()
    elif t < s6:
        bg_light(c, t)
        s5_content(c, t)
    elif t < s7 + 0.3:
        bg_navy(c, t)
        s6_content(c, t)
        p = prog(t, s7 - 0.45, s7 + 0.3)
        if p > 0:
            r = 1180 * out3(p)
            c.arc(W / 2, H / 2, r + 46, 0, TAU)
            col(c, "orange")
            c.fill()
            c.save()
            c.arc(W / 2, H / 2, r, 0, TAU)
            c.clip()
            bg_light(c, t)
            s7_content(c, t)
            c.restore()
    elif t < s8 - 0.3:
        bg_light(c, t)
        s7_content(c, t)
    else:
        bg_light(c, t)
        if t < s8 + 0.5:
            s7_content(c, t)
        s8_content(c, t)
    for tc, d in ((s2, 1), (s4, -1), (s6, 1)):
        if abs(t - tc) < 0.62:
            sweep(c, t, tc, d)


# ───────────────────────────── áudio ─────────────────────────────
SR = 48000


def decode(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).astype(np.float64)


def mf(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def synth_audio(vo_dir, out_wav):
    n = int(SR * DUR)
    tt = np.arange(n) / SR
    rng = np.random.default_rng(11)
    music = np.zeros((2, n))
    sfx = np.zeros((2, n))

    def add(buf, sig, t0, gain=1.0, pan=0.0):
        i0 = int(round(t0 * SR))
        if i0 >= n or gain == 0:
            return
        if i0 < 0:
            sig = sig[-i0:]
            i0 = 0
        sig = sig[: n - i0].copy()
        tail = min(len(sig), int(0.04 * SR))
        sig[len(sig) - tail:] *= np.linspace(1, 0, tail)  # sem corte seco no fim (evita estalo)
        buf[0, i0:i0 + len(sig)] += sig * gain * math.cos((pan + 1) * PI / 4)
        buf[1, i0:i0 + len(sig)] += sig * gain * math.sin((pan + 1) * PI / 4)

    def env_ar(m, att, dec):
        k = np.arange(m) / SR
        return np.minimum(1, k / att) * np.exp(-k / dec)

    def pluck(m, dec=0.35, dur=1.0):
        k = np.arange(int(dur * SR)) / SR
        f = mf(m)
        v = (np.sin(TAU * f * k) + 0.45 * np.sin(2 * TAU * f * k) * np.exp(-k / 0.12)
             + 0.18 * np.sin(3 * TAU * f * k) * np.exp(-k / 0.06))
        return v * env_ar(len(k), 0.004, dec)

    def bassn(m, dur):
        k = np.arange(int((dur + 0.15) * SR)) / SR
        f = mf(m)
        v = np.sin(TAU * f * k) + 0.3 * np.sin(2 * TAU * f * k)
        return v * np.minimum(1, k / 0.006) * np.exp(-k / 0.5) * (1 - smooth((k - dur) / 0.15))

    def kick():
        k = np.arange(int(0.5 * SR)) / SR
        ph = TAU * np.cumsum(46 + 80 * np.exp(-k / 0.035)) / SR
        return np.sin(ph) * np.exp(-k / 0.17) * np.minimum(1, k / 0.002)

    def clap():
        k = np.arange(int(0.3 * SR)) / SR
        nz = rng.standard_normal(len(k))
        hp = np.diff(nz, prepend=0)
        body = np.sin(TAU * 190 * k) * np.exp(-k / 0.04)
        return (0.6 * hp * np.exp(-k / 0.07) + 0.4 * body) * np.minimum(1, k / 0.001)

    def hat(dec=0.025):
        k = np.arange(int(0.12 * SR)) / SR
        nz = np.diff(rng.standard_normal(len(k) + 1))
        return np.diff(nz, prepend=0) * np.exp(-k / dec)

    def blip(m, dec=0.06):
        k = np.arange(int(0.3 * SR)) / SR
        ph = TAU * np.cumsum(mf(m) * (1 + 0.04 * np.minimum(1, k / 0.02))) / SR
        return np.sin(ph) * env_ar(len(k), 0.002, dec)

    def bell(m, length=2.8):
        k = np.arange(int(length * SR)) / SR
        f = mf(m)
        v = sum(a * np.sin(TAU * f * r * k) * np.exp(-k / d)
                for r, a, d in ((1, 1, 1.5), (2, 0.4, 0.9), (3.01, 0.18, 0.5), (4.2, 0.1, 0.3), (5.43, 0.06, 0.2)))
        return v * np.minimum(1, k / 0.003)

    def boom():
        k = np.arange(int(1.6 * SR)) / SR
        ph = TAU * np.cumsum(34 + 60 * np.exp(-k / 0.09)) / SR
        return np.sin(ph) * np.exp(-k / 0.55) * np.minimum(1, k / 0.004)

    def whoosh(dur, peak, f_lo=250, f_hi=6500):
        m = int(dur * SR)
        k = np.arange(m) / SR
        nz = rng.standard_normal(m)
        a = np.exp(-TAU * f_lo * (f_hi / f_lo) ** np.clip(k / peak, 0, 1) / SR)
        y = np.empty(m)
        s = 0.0
        for i in range(m):
            s = (1 - a[i]) * nz[i] + a[i] * s
            y[i] = s
        y /= np.max(np.abs(y)) + 1e-9
        return y * np.where(k < peak, (k / peak) ** 2.2, np.exp(-(k - peak) / 0.13))

    # ── música: 96 bpm, 24 compassos = 60 s; D – A – Bm – G
    beat = 60 / 96
    bar = 4 * beat
    chords = {"D": [50, 57, 62, 66], "A": [52, 57, 61, 64], "Bm": [54, 59, 62, 66], "G": [55, 59, 62, 67]}
    arp = {"D": [62, 66, 69, 74], "A": [61, 64, 69, 73], "Bm": [62, 66, 71, 74], "G": [62, 67, 71, 74]}
    roots = {"D": 38, "A": 33, "Bm": 35, "G": 31}
    seq = ["D", "A", "Bm", "G"]
    t_end = S[7]
    last_bar = int(t_end // bar)
    for b in range(last_bar):
        name = seq[b % 4]
        t0 = b * bar
        seg0, seg1 = max(0, int((t0 - 0.2) * SR)), min(n, int((t0 + bar + 0.8) * SR))
        k = tt[seg0:seg1]
        envp = smooth((k - (t0 - 0.15)) / 0.45) * (1 - smooth((k - (t0 + bar - 0.1)) / 0.6))
        if b == 0:
            envp = smooth(k / 1.6) * (1 - smooth((k - (t0 + bar - 0.1)) / 0.6))
        for j, m in enumerate(chords[name]):
            f = mf(m)
            for side, det in ((0, -1), (1, 1)):
                ph = TAU * f * (1 + det * 0.0025) * k + j * 1.3 + side
                music[side, seg0:seg1] += (np.sin(ph) + 0.22 * np.sin(2 * ph) + 0.07 * np.sin(3 * ph)) * envp * 0.05
        pat = [0, 2, 1, 3, 2, 1, 3, 2]
        vel = 0.55 if b == 0 else 0.8
        for e_, idx in enumerate(pat):
            add(music, pluck(arp[name][idx]), t0 + e_ * beat / 2, vel * (1.0 if e_ % 2 == 0 else 0.75) * 0.22,
                -0.35 if e_ % 2 else 0.35)
        if b >= 1:
            add(music, bassn(roots[name], beat * 1.8), t0, 0.5)
            add(music, bassn(roots[name], beat * 0.9), t0 + 2 * beat, 0.42)
            add(music, bassn(roots[name] + 7, beat * 0.45), t0 + 3.5 * beat, 0.32)
        if b >= 2:
            for bt in (0, 2):
                add(music, kick(), t0 + bt * beat, 0.55)
            if b % 2 == 1:
                add(music, kick(), t0 + 2.5 * beat, 0.35)
            for bt in (1, 3):
                add(music, clap(), t0 + bt * beat, 0.16, 0.05)
            for e_ in range(8):
                add(music, hat(), t0 + e_ * beat / 2, 0.05 if e_ % 2 else 0.025, 0.3 if e_ % 2 else -0.3)
    k = tt
    for j, m in enumerate([50, 57, 62, 66, 69, 74]):
        f = mf(m)
        e_ = smooth((k - (t_end - 0.05)) / 0.3) * (1 - smooth((k - (DUR - 1.6)) / 1.5))
        for side, det in ((0, -1), (1, 1)):
            ph = TAU * f * (1 + det * 0.002) * k + j
            music[side] += (np.sin(ph) + 0.2 * np.sin(2 * ph)) * e_ * 0.035
    for i, m in enumerate((74, 78, 81, 86)):
        add(music, pluck(m, 0.6, 1.6), t_end + 0.62 + i * 0.09, 0.12, -0.3 + i * 0.2)

    # ── efeitos
    add(sfx, whoosh(0.7, 0.35, 300, 5000), 0.0, 0.18)
    add(sfx, boom(), 0.2, 0.24)
    add(sfx, bell(81), 0.3, 0.12, -0.2)
    add(sfx, bell(88), 0.42, 0.06, 0.25)
    for w_ in ("dois", "zero", "um"):
        add(sfx, blip(93, 0.04), WT(1, w_), 0.07)
    for tc in (S[1], S[3], S[5]):
        add(sfx, whoosh(0.8, 0.4), tc - 0.4, 0.24)
    add(sfx, whoosh(1.0, 0.62, 200, 7000), S[2] - 0.62, 0.3)
    add(sfx, boom(), S[2], 0.22)
    add(sfx, whoosh(0.8, 0.42, 300, 4000), S[4] - 0.42, 0.18)
    add(sfx, whoosh(0.9, 0.5, 250, 6000), S[6] - 0.5, 0.26)
    add(sfx, whoosh(1.6, 1.2, 150, 7000), S[7] - 1.2, 0.22)
    add(sfx, boom(), S[7], 0.32)
    add(sfx, bell(74), S[7] + 0.05, 0.14, -0.2)
    add(sfx, bell(81), S[7] + 0.1, 0.08, 0.2)
    pops = [WT(3, w_) for w_ in ("batismos", "eucaristias", "crismas", "matrimônios")]
    pops += [WT(7, w_) for _, _, _, w_ in TILE7]
    pops += [WT(3, w_) for w_ in ("agendamento", "preparação", "certidões")]
    pops += [WT(5, w_) for _, _, _, w_, _ in CH5]
    pops += [WT(6, w_) for _, _, w_ in CH6]
    pr = random.Random(5)
    for tp in pops:
        add(sfx, blip(pr.choice([78, 81, 83, 86])), tp - 0.1, 0.05, pr.uniform(-0.3, 0.3))
    t_imp = WT(6, "imprima")
    clk = np.diff(rng.standard_normal(int(0.012 * SR)), prepend=0) * np.exp(-np.arange(int(0.012 * SR)) / SR / 0.003)
    add(sfx, clk, t_imp, 0.5)
    add(sfx, clk, t_imp + 0.09, 0.35)
    for td in (WT(6, "certidões") - 0.25, WT(6, "declarações") - 0.25):
        m_ = int(0.62 * SR)
        k_ = np.arange(m_) / SR
        nz = rng.standard_normal(m_)
        lp = np.convolve(nz, np.ones(24) / 24, mode="same")
        mech = lp * (0.6 + 0.4 * np.sign(np.sin(TAU * 22 * k_))) + 0.3 * np.sin(TAU * 110 * k_)
        add(sfx, mech * smooth(k_ / 0.05) * (1 - smooth((k_ - 0.5) / 0.12)), td, 0.14)

    # ── narração
    vo = np.zeros(n)
    for i, fa in enumerate(FALAS):
        x = decode(os.path.join(vo_dir, fa["arquivo"]))
        i0 = int(round(M[i] * SR))
        x = x[: n - i0]
        vo[i0:i0 + len(x)] += x
    act = np.zeros(n)
    for i in range(len(FALAS)):
        act[int((T[i] - 0.1) * SR):int((E[i] + 0.15) * SR)] = 1
    vo_rms = math.sqrt(np.mean(vo[act > 0] ** 2))
    vo *= 0.12 / vo_rms

    # ── abaixa a música quando há voz (envelope calculado a 1 kHz)
    cr = 1000
    a_ctl = act[:: SR // cr]
    envc = np.zeros(len(a_ctl))
    s_ = 0.0
    up, down = 1 - math.exp(-1 / (0.12 * cr)), 1 - math.exp(-1 / (0.45 * cr))
    for i, v in enumerate(a_ctl):
        s_ += (v - s_) * (up if v > s_ else down)
        envc[i] = s_
    duck = 1 - 0.68 * np.interp(tt, np.arange(len(envc)) / cr, envc)
    music *= 0.06 / math.sqrt(np.mean(music ** 2))
    bus = music * duck + sfx
    ir_n = int(1.6 * SR)
    kk = np.arange(ir_n) / SR
    size = 1 << int(math.ceil(math.log2(n + ir_n)))
    wet = np.zeros_like(bus)
    for side in (0, 1):
        ir = rng.standard_normal(ir_n) * np.exp(-kk / 0.38)
        ir /= math.sqrt(np.sum(ir ** 2))
        wet[side] = np.fft.irfft(np.fft.rfft(bus[side], size) * np.fft.rfft(ir, size), size)[:n]
    on = act > 0
    md = music * duck
    print(f"voz rms {20 * math.log10(np.sqrt(np.mean(vo[on] ** 2))):.1f} dB | música sob a voz "
          f"{20 * math.log10(np.sqrt(np.mean(md[:, on] ** 2))):.1f} dB | música sem voz "
          f"{20 * math.log10(np.sqrt(np.mean(md[:, ~on] ** 2))):.1f} dB | efeitos pico {np.max(np.abs(sfx)):.2f}")
    mix = bus + 0.22 * wet + vo[None, :]
    mix *= np.minimum(1, tt / 0.02) * (1 - smooth((tt - (DUR - 1.2)) / 1.2))
    write_wav(out_wav, mix)
    lufs = loudness(out_wav)
    mix *= 10 ** ((-14.0 - lufs) / 20)
    peak = np.max(np.abs(mix))
    if peak > 0.8:
        kn, ceil = 0.68, 0.84
        a_ = np.abs(mix)
        mix = np.where(a_ > kn, np.sign(mix) * (kn + (ceil - kn) * np.tanh((a_ - kn) / (ceil - kn))), mix)
    write_wav(out_wav, mix)
    return lufs, loudness(out_wav), float(np.max(np.abs(mix)))


def write_wav(path, mix):
    pcm = (np.clip(mix, -1, 1).T * 32767).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def loudness(path):
    out = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", "ebur128", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    vals = re.findall(r"I:\s+(-?[\d.]+) LUFS", out)
    return float(vals[-1])


# ───────────────────────────── saída ─────────────────────────────
def _init(img_dir, vo_dir):
    load_assets(img_dir, vo_dir)


def _chunk(args):
    k, f0, f1, path = args
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    c = cairo.Context(surf)
    rng = np.random.default_rng(100 + k)
    noise = [rng.integers(-1, 2, size=(H, W, 3), dtype=np.int16) for _ in range(3)]
    view = np.ndarray((H, W, 4), np.uint8, surf.get_data())
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr0", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p",
           "-profile:v", "high", "-x264-params", "aq-mode=3", "-threads", "3", path]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in range(f0, f1):
        c.save()
        frame(c, f / FPS)
        c.restore()
        surf.flush()
        px = view[..., :3].astype(np.int16)
        px += noise[f % 3]
        np.clip(px, 0, 255, out=px)
        view[..., :3] = px
        surf.mark_dirty()
        ff.stdin.write(surf.get_data())
    ff.stdin.close()
    return ff.wait()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--imagens", required=True)
    ap.add_argument("--vo", required=True)
    ap.add_argument("--out", default=os.path.join(os.path.expanduser("~"), "Downloads", "curia-online-apresentacao.mp4"))
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--stills", default="")
    ap.add_argument("--dir", default=".")
    ap.add_argument("--audio", default="", help="só gera a trilha neste .wav")
    args = ap.parse_args()
    load_assets(args.imagens, args.vo)
    if args.audio:
        l0, l1, pk = synth_audio(args.vo, args.audio)
        print(f"áudio: {l0:.1f} → {l1:.1f} LUFS, pico {pk:.3f}")
        return

    if args.stills:
        os.makedirs(args.dir, exist_ok=True)
        surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
        c = cairo.Context(surf)
        for s in args.stills.split(","):
            t = float(s)
            c.save()
            frame(c, t)
            c.restore()
            surf.write_to_png(os.path.join(args.dir, f"q_{t:06.2f}.png"))
        print("cenas:", " ".join(f"{x:.2f}" for x in S))
        return

    tmp = tempfile.mkdtemp(prefix="curia_video_")
    wav = os.path.join(tmp, "trilha.wav")
    l0, l1, pk = synth_audio(args.vo, wav)
    print(f"áudio: {l0:.1f} → {l1:.1f} LUFS, pico {pk:.3f}", flush=True)
    nw = max(1, args.workers)
    bounds = [round(NF * i / nw) for i in range(nw + 1)]
    jobs = [(i, bounds[i], bounds[i + 1], os.path.join(tmp, f"parte_{i}.mp4")) for i in range(nw)]
    with Pool(nw, initializer=_init, initargs=(args.imagens, args.vo)) as pool:
        codes = pool.map(_chunk, jobs)
    if any(codes):
        sys.exit(f"falha ao codificar partes: {codes}")
    lst = os.path.join(tmp, "partes.txt")
    with open(lst, "w", encoding="utf-8") as f:
        for _, _, _, p in jobs:
            f.write(f"file '{p.replace(os.sep, '/')}'\n")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-i", wav,
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-movflags", "+faststart", "-shortest", args.out], check=True)
    print("ok:", args.out)


if __name__ == "__main__":
    main()
