#!/usr/bin/env python3
"""Cúria Festa: tutorial (1920x1080 @ 60 fps) de como cadastrar produtos e adicioná-los ao evento.

Reaproveita os componentes de desenho de curia_video.py. As prints vêm de --imagens (8.png a 15.png, na ordem
do passo a passo; 15.png é o logo) e a narração de --vo, gerada com:
  python narracao.py --video festa --rate +8% --dir narracao_festa

Uso:
  python festa_video.py --imagens prints --vo narracao_festa [--out arquivo.mp4] [--workers 6]
  python festa_video.py --imagens prints --vo narracao_festa --stills 3,12.5 --dir PASTA
"""
import argparse
import json
import math
import os
import random
import subprocess
import sys
import tempfile
from multiprocessing import Pool

import cairo
import numpy as np

import curia_video as cv
from curia_video import (PI, TAU, W, H, FPS, clamp, prog, lerp, out3, in3, io3, bump, oback, _hex, P, col, hgrad,
                         font, adv, twidth, text, head_lines, synced_words, pill, rrect, stroke_poly, glow,
                         cubic_resize, _view, _surface, shadow, make_dots, ripple, cursor, licon, focus_box,
                         spotlight, keyed_rect, smooth, decode, write_wav, loudness, mf, norm, SR)

P.update({k: _hex(v) for k, v in dict(
    f_navy="#132156", f_head1="#293667", f_head2="#2F417F", f_deep="#151E45", f_text="#172B4D",
    f_green="#2DCE89", f_orange="#FB6340", f_input="#32325D", f_sub="#5E6B8C", f_bg_hi="#F9FAFE",
    f_bg_lo="#E4E8F4",
).items()})

LEAD = 0.9
GAPS = [1.0, 0.6, 0.9, 0.6, 0.7, 0.9]
TAIL = 2.1
DUR = 36.0  # recalculado em load_assets: fim da última fala + TAIL
NF = int(round(FPS * DUR))

# abaixo disso o elemento ainda não aparece: escalas ~1e-15 (arredondamento no 1º quadro) quebram o Cairo
MIN_P = 0.004

# ───────────────────────────── prints e elementos da interface ─────────────────────────────
SHOTS = {}
# deslocamento de cada print em relação à 8 (medido pela barra lateral): a mesma tela aparece alguns pixels
# para o lado em cada captura, e sem isso os modais "pulariam" ao abrir
OFF = {8: (0, 0), 9: (-2, -1), 10: (-3, 0), 11: (-2, -2), 12: (-5, -2), 13: (0, 5), 14: (-2, -5)}
PW, PH = 1882, 916  # área de página comum a todas as prints

# retângulos medidos em cada print (coordenadas da própria print)
EL = {
    "cadastros": (8, (14, 366, 190, 390)), "produtos_menu": (8, (20, 481, 190, 503)),
    "eventos_menu": (8, (14, 128, 190, 150)), "novo": (9, (252, 226, 329, 260)),
    "modal10": (10, (456, 62, 1448, 876)), "nome10": (10, (649, 386, 988, 423)),
    "valor10": (10, (492, 648, 699, 685)), "cat10": (10, (974, 648, 1412, 685)),
    "salvar10": (10, (1296, 830, 1427, 865)), "img10": (10, (1006, 369, 1412, 513)),
    "sel10": (10, (1018, 469, 1205, 503)), "img13": (13, (655, 229, 1256, 340)), "sel13": (13, (1097, 248, 1242, 281)), "detalhes11": (11, (1755, 413, 1826, 434)),
    "cadprod12": (12, (742, 434, 886, 468)), "addvarios12": (12, (902, 434, 1087, 468)),
    "modal13": (13, (635, 136, 1275, 818)), "nota13": (13, (651, 170, 912, 184)),
    "nome13": (13, (654, 380, 1256, 417)), "valor13": (13, (654, 462, 943, 498)),
    "valor13_ph": (13, (880, 468, 938, 494)), "cad13": (13, (1117, 764, 1256, 798)),
    "modal14": (14, (633, 302, 1273, 632)), "prod14": (14, (652, 394, 1254, 431)),
    "prod14_ph": (14, (660, 400, 1000, 425)), "salvar14": (14, (1092, 578, 1161, 613)),
}
MODAL = {10: "modal10", 13: "modal13", 14: "modal14"}


def ew(name):
    """Retângulo do elemento em coordenadas de página (as da print 8, menos a margem de 4 px)."""
    n, r = EL[name]
    ox, oy = OFF[n][0] + 4, OFF[n][1] + 4
    return r[0] - ox, r[1] - oy, r[2] - ox, r[3] - oy


def ec(name, fx=0.5, fy=0.5):
    r = ew(name)
    return lerp(r[0], r[2], fx), lerp(r[1], r[3], fy)


LOGO_N = LOGO_O = LOGO_ALL = BTN13 = None
LK = 4  # o logo é ampliado 4x
FALAS, T, M, E = [], [], [], []
K = {}
CAM, CUR, CLICKS, FOC, SECS, CARDS, EVENTS, TYPED = [], [], [], [], [], [], [], []
GRAD_NAVY = GRAD_LIGHT = DOT_MASK = DOTS_NAVY = DOTS_LIGHT = None


def build_logo_parts(path):
    """Separa o logo (fundo branco) nas tintas marinho e laranja, amplia 4x e reafia as bordas."""
    s = cairo.ImageSurface.create_from_png(path)
    rgb_ = _view(s)[..., [2, 1, 0]].astype(np.float64) / 255
    navy, orange = np.array(_hex("#05144F")), np.array(_hex("#F5A23D"))
    m = np.stack([1 - navy, 1 - orange], 1)
    coef = np.linalg.lstsq(m, (1 - rgb_).reshape(-1, 3).T, rcond=None)[0]
    masks = [np.clip(coef[i].reshape(rgb_.shape[:2]), 0, 1) for i in (0, 1)]

    def sharpen(mk):
        up = np.clip(cubic_resize(mk, LK), 0, 1)
        lo, hi = 0.5 - 0.8 / LK, 0.5 + 0.8 / LK
        x = np.clip((up - lo) / (hi - lo), 0, 1)
        return x * x * (3 - 2 * x)

    an, ao = sharpen(masks[0]), sharpen(masks[1])
    tot = an + ao
    k = np.where(tot > 1, 1 / np.maximum(tot, 1e-9), 1.0)
    an, ao = an * k, ao * k

    def surf(*parts):
        out = np.zeros(an.shape + (4,))
        for a_, c_ in parts:
            for ch, idx in ((0, 2), (1, 1), (2, 0)):
                out[..., ch] += a_ * c_[idx]
            out[..., 3] += a_
        return _surface(out)

    return surf((an, navy)), surf((ao, orange)), surf((an, navy), (ao, orange))


def enabled_button(shot, r):
    """O botão 'Cadastrar produto' aparece desabilitado na print; recolore para o verde habilitado do sistema."""
    x0, y0, x1, y1 = r
    px = _view(shot)[y0:y1, x0:x1, [2, 1, 0]].astype(np.float64) / 255
    dis, en = np.array(_hex("#76DFB2")), np.array(_hex("#2DCE89"))
    k = np.clip(((px - dis) / np.maximum(1 - dis, 1e-6)).mean(axis=2), 0, 1)
    new = en + k[..., None] * (1 - en)
    out = np.ones(px.shape[:2] + (4,))
    out[..., :3] = new[..., [2, 1, 0]]
    return _surface(out)


def WT(i, word, n=1):
    k = 0
    for w in FALAS[i - 1]["palavras"]:
        if norm(w["palavra"]) == norm(word):
            k += 1
            if k == n:
                return M[i - 1] + w["ini"]
    raise KeyError(f"palavra '{word}' não encontrada na fala {i}")


def init_visuals(img_dir):
    """Logo e fundos do Cúria Festa (também usados por relatorios_video.py)."""
    global LOGO_N, LOGO_O, LOGO_ALL, GRAD_NAVY, GRAD_LIGHT, DOT_MASK, DOTS_NAVY, DOTS_LIGHT
    LOGO_N, LOGO_O, LOGO_ALL = build_logo_parts(os.path.join(img_dir, "15.png"))
    GRAD_NAVY = cairo.RadialGradient(W * 0.55, H * 0.3, 60, W * 0.55, H * 0.3, 1400)
    GRAD_NAVY.add_color_stop_rgb(0, *P["f_head2"])
    GRAD_NAVY.add_color_stop_rgb(1, *P["f_deep"])
    GRAD_LIGHT = cairo.RadialGradient(W * 0.5, H * 0.4, 60, W * 0.5, H * 0.4, 1300)
    GRAD_LIGHT.add_color_stop_rgb(0, *P["f_bg_hi"])
    GRAD_LIGHT.add_color_stop_rgb(1, *P["f_bg_lo"])
    DOT_MASK = cairo.RadialGradient(W / 2, H / 2, 150, W / 2, H / 2, 1150)
    DOT_MASK.add_color_stop_rgba(0, 0, 0, 0, 0.2)
    DOT_MASK.add_color_stop_rgba(1, 0, 0, 0, 1)
    DOTS_NAVY = make_dots("white", 0.07)
    DOTS_LIGHT = make_dots("f_navy", 0.09)


def load_assets(img_dir, vo_dir):
    global BTN13, DUR, NF
    for n in OFF:
        SHOTS[n] = cairo.ImageSurface.create_from_png(os.path.join(img_dir, f"{n}.png"))
    init_visuals(img_dir)
    BTN13 = enabled_button(SHOTS[13], EL["cad13"][1])

    with open(os.path.join(vo_dir, "narracao.json"), encoding="utf-8") as f:
        FALAS[:] = json.load(f)["falas"]
    T.clear(), M.clear(), E.clear()
    t = LEAD
    for i, fa in enumerate(FALAS):
        w = fa["palavras"]
        m = t - w[0]["ini"]
        T.append(t)
        M.append(m)
        E.append(m + w[-1]["fim"])
        if i < len(GAPS):
            t = E[-1] + GAPS[i]
    DUR = math.ceil((E[-1] + TAIL) * FPS) / FPS
    NF = int(round(DUR * FPS))
    assert DUR <= 40, f"vídeo passaria de 40 s ({DUR:.2f}s)"
    build_timeline()


# ───────────────────────────── roteiro visual (tudo amarrado às palavras da narração) ─────────────────────────────
S0 = 0.914           # escala da página na visão geral
CHW = 40 / S0        # barra do navegador, em unidades de página
OV = ((960 - 100) / S0, (600 - 190) / S0, 1.0)


def build_timeline():
    K.clear()
    K["app"] = T[1] - 0.75
    K["card1"] = (K["app"] + 0.05, T[1] + 0.7)
    K["hover_cad"] = WT(2, "cadastros")
    K["clk_prod"] = WT(2, "produtos")
    K["clk_novo"] = WT(2, "novo")
    K["typ_nome10"] = (T[2] + 0.05, T[2] + 0.62)
    K["typ_valor10"] = (WT(3, "valor") - 0.02, WT(3, "valor") + 0.24)
    K["img10"] = WT(3, "imagem")
    K["clk_cat10"] = WT(3, "categorias")
    K["clk_salvar10"] = WT(3, "salvar")
    K["card2"] = (E[2] + 0.1, T[3] + 0.6)
    K["clk_eventos"] = WT(4, "eventos")
    K["clk_detalhes"] = WT(4, "detalhes")
    K["clk_cad12"] = WT(4, "cadastrar")
    K["typ_nome13"] = (K["clk_cad12"] + 0.66, K["clk_cad12"] + 1.24)
    K["typ_valor13"] = (K["clk_cad12"] + 1.4, K["clk_cad12"] + 1.72)
    K["img13"] = WT(5, "imagem")
    K["nota13"] = WT(5, "paróquia")
    K["clk_cad13"] = WT(5, "opção")
    K["callout"] = (WT(5, "adicioná-lo") - 0.2, E[4] + 0.1)
    K["card3"] = (E[4] + 0.12, T[5] + 0.65)
    K["clk_add"] = WT(6, "adicionar")
    K["clk_sel14"] = WT(6, "selecione")
    K["clk_salvar14"] = WT(6, "salve")
    K["outro"] = T[6] - 0.55

    EVENTS[:] = [
        (K["clk_prod"] + 0.08, 0.32, "page", 8, 9),
        (K["clk_novo"] + 0.06, 0.38, "open", 9, 10),
        (K["clk_salvar10"] + 0.14, 0.32, "close", 10, 9),
        (K["clk_eventos"] + 0.08, 0.32, "page", 9, 11),
        (K["clk_detalhes"] + 0.08, 0.32, "page", 11, 12),
        (K["clk_cad12"] + 0.06, 0.38, "open", 12, 13),
        (K["card3"][0] + 0.05, 0.32, "close", 13, 12),
        (K["clk_add"] + 0.06, 0.38, "open", 12, 14),
        (K["clk_salvar14"] + 0.14, 0.32, "close", 14, 12),
    ]
    m10 = ew("modal10")
    c10 = ((m10[0] + m10[2]) / 2, (m10[1] + m10[3]) / 2)
    m13 = ew("modal13")
    c13 = ((m13[0] + m13[2]) / 2, (m13[1] + m13[3]) / 2)
    m14 = ew("modal14")
    c14 = ((m14[0] + m14[2]) / 2, (m14[1] + m14[3]) / 2)
    CAM[:] = [
        (0.0, OV, 0.0),
        (K["hover_cad"] - 0.15, (520, 360, 1.45), 0.75),
        (K["clk_novo"] + 0.47, (c10[0], c10[1], 1.22), 0.5),
        (K["typ_nome10"][0] - 0.05, (800, 420, 1.55), 0.42),
        (K["typ_valor10"][0] - 0.05, (830, 600, 1.45), 0.4),
        (K["clk_salvar10"] - 0.25, (1120, 700, 1.45), 0.5),
        (K["card2"][0] + 0.3, OV, 0.55),
        (K["clk_eventos"] - 0.25, (520, 300, 1.45), 0.6),
        (K["clk_detalhes"] - 0.3, (1250, 430, 1.3), 0.5),
        (K["clk_cad12"] - 0.85, (820, 420, 1.35), 0.5),
        (K["clk_cad12"] + 0.5, (c13[0], c13[1], 1.36), 0.42),
        (K["typ_nome13"][0] + 0.2, (900, 420, 1.6), 0.32),
        (K["nota13"] - 0.35, (c13[0], c13[1], 1.36), 0.5),
        (K["card3"][0] + 0.3, (820, 420, 1.35), 0.4),
        (K["clk_add"] + 0.55, (c14[0], c14[1], 1.6), 0.45),
        (K["outro"] - 0.4, OV, 0.45),
    ]
    CUR[:] = [
        (K["app"] + 0.9, (1300, 760), 0.0),
        (K["hover_cad"] - 0.05, ec("cadastros", 0.35), 0.55),
        (K["clk_prod"] - 0.05, ec("produtos_menu", 0.35), 0.45),
        (K["clk_novo"] - 0.05, ec("novo"), 0.55),
        (K["typ_nome10"][0] - 0.08, ec("nome10", 0.25), 0.45),
        (K["typ_valor10"][0] - 0.06, ec("valor10", 0.4), 0.22),
        (K["img10"] - 0.05, ec("sel10", 0.55, 0.6), 0.45),
        (K["clk_cat10"] - 0.05, ec("cat10", 0.3), 0.38),
        (K["clk_salvar10"] - 0.05, ec("salvar10"), 0.6),
        (K["clk_eventos"] - 0.05, ec("eventos_menu", 0.35), 0.6),
        (K["clk_detalhes"] - 0.05, ec("detalhes11"), 0.6),
        (K["clk_cad12"] - 0.05, ec("cadprod12"), 0.55),
        (K["typ_nome13"][0] - 0.08, ec("nome13", 0.2), 0.4),
        (K["typ_valor13"][0] - 0.06, ec("valor13", 0.45), 0.3),
        (K["img13"] - 0.05, ec("sel13", 0.55, 0.6), 0.45),
        (K["nota13"] - 0.05, ec("nota13", 0.92, 1.4), 0.45),
        (K["clk_cad13"] - 0.05, ec("cad13"), 0.5),
        (K["clk_add"] - 0.05, ec("addvarios12"), 0.6),
        (K["clk_sel14"] - 0.05, ec("prod14", 0.3), 0.45),
        (K["clk_salvar14"] - 0.05, ec("salvar14"), 0.45),
    ]
    CLICKS[:] = [K["clk_prod"], K["clk_novo"], K["typ_nome10"][0] - 0.08, K["typ_valor10"][0] - 0.06,
                 K["clk_cat10"], K["clk_salvar10"], K["clk_eventos"], K["clk_detalhes"], K["clk_cad12"],
                 K["typ_nome13"][0] - 0.08, K["typ_valor13"][0] - 0.06, K["clk_cad13"], K["clk_add"],
                 K["clk_sel14"], K["clk_salvar14"]]
    FOC[:] = [
        (K["hover_cad"] - 0.15, K["clk_novo"] + 0.02, 0.3,
         [(K["hover_cad"] - 0.05, ew("cadastros")), (K["clk_prod"] - 0.05, ew("produtos_menu")),
          (K["clk_novo"] - 0.05, ew("novo"))]),
        (K["typ_nome10"][0] - 0.1, K["clk_salvar10"] + 0.08, 0.22,
         [(K["typ_nome10"][0] - 0.08, ew("nome10")), (K["typ_valor10"][0] - 0.06, ew("valor10")),
          (K["img10"] - 0.05, ew("img10")), (K["clk_cat10"] - 0.05, ew("cat10")),
          (K["clk_salvar10"] - 0.05, ew("salvar10"))]),
        (K["clk_eventos"] - 0.2, K["clk_detalhes"] + 0.02, 0.3,
         [(K["clk_eventos"] - 0.05, ew("eventos_menu")), (K["clk_detalhes"] - 0.05, ew("detalhes11"))]),
        # depois do clique em Detalhes a página muda: o destaque some e reaparece no botão da página do evento
        (K["clk_cad12"] - 0.45, K["clk_cad12"] + 0.02, 0.3, [(K["clk_cad12"] - 0.05, ew("cadprod12"))]),
        (K["typ_nome13"][0] - 0.1, K["card3"][0], 0.3,
         [(K["typ_nome13"][0] - 0.08, ew("nome13")), (K["typ_valor13"][0] - 0.06, ew("valor13")),
          (K["img13"] - 0.05, ew("img13")), (K["nota13"] - 0.05, ew("nota13")), (K["clk_cad13"] - 0.05, ew("cad13"))]),
        (K["clk_add"] - 0.2, K["clk_add"] + 0.02, 0.3, [(K["clk_add"] - 0.05, ew("addvarios12"))]),
        (K["clk_sel14"] - 0.3, K["clk_salvar14"] + 0.08, 0.3,
         [(K["clk_sel14"] - 0.05, ew("prod14")), (K["clk_salvar14"] - 0.05, ew("salvar14"))]),
    ]
    CARDS[:] = [(K["card1"][0], K["card1"][1], "FORMA 1", "Pelo cadastro"),
                (K["card2"][0], K["card2"][1], "FORMA 2", "Pelo evento"),
                (K["card3"][0], K["card3"][1], "ADICIONAR AO EVENTO", "Produto criado em Cadastros?")]
    SECS[:] = [
        (K["card1"][1] - 0.15, K["card2"][0] + 0.1, "FORMA 1", "Pelo cadastro",
         [("Cadastros", K["hover_cad"]), ("Produtos", K["clk_prod"]), ("Novo", K["clk_novo"]),
          ("Salvar produto", K["clk_salvar10"])]),
        (K["card2"][1] - 0.15, K["card3"][0] + 0.1, "FORMA 2", "Pelo evento",
         [("Eventos", K["clk_eventos"]), ("Detalhes", K["clk_detalhes"]), ("Cadastrar produto", K["clk_cad12"])]),
        (K["card3"][1] - 0.15, K["outro"], "ADICIONAR AO EVENTO", "Produto de Cadastros",
         [("Adicionar Vários Produtos", K["clk_add"]), ("Selecione", K["clk_sel14"]),
          ("Salvar", K["clk_salvar14"])]),
    ]
    TYPED[:] = [(K["typ_nome10"], "Pastel de carne"), (K["typ_valor10"], "8,00"),
                (K["typ_nome13"], "Pastel de queijo"), (K["typ_valor13"], "8,00")]


def keyed(t, keys):
    """keys: [(chegada, valor, duração do movimento)]; valores são tuplas interpoladas com io3."""
    st = keys[0][1]
    for t1, s1, mv in keys[1:]:
        if t < t1 - mv:
            return st
        if t < t1:
            e = io3(prog(t, t1 - mv, t1))
            return tuple(lerp(a, b, e) for a, b in zip(st, s1))
        st = s1
    return st


def to_screen(st, x, y):
    s = S0 * st[2]
    return 960 + (x - st[0]) * s, 600 + (y - st[1]) * s


def rect_screen(st, r):
    x0, y0 = to_screen(st, r[0], r[1])
    x1, y1 = to_screen(st, r[2], r[3])
    return x0, y0, x1, y1


# ───────────────────────────── desenho ─────────────────────────────
def ui_font(c, size, bold=False):
    c.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    c.set_font_size(size)


def bg_navy(c, t):
    c.set_source(GRAD_NAVY)
    c.paint()
    glow(c, 1560 + 60 * math.sin(t * 0.2), 160, 760, "b_in", 0.12)
    glow(c, 260, 1000, 700, "orange", 0.09)
    off = (t * 14) % cv.DOT_SP
    c.set_source_surface(DOTS_NAVY, -cv.DOT_SP + off, -cv.DOT_SP + off * 0.5)
    c.mask(DOT_MASK)


def bg_light(c, t):
    c.set_source(GRAD_LIGHT)
    c.paint()
    glow(c, 1560 + 70 * math.sin(t * 0.21), 170 + 50 * math.cos(t * 0.17), 760, "f_head2", 0.12)
    glow(c, 260 + 60 * math.cos(t * 0.19), 940 + 40 * math.sin(t * 0.23), 680, "orange", 0.13)
    off = (t * 14) % cv.DOT_SP
    c.set_source_surface(DOTS_LIGHT, -cv.DOT_SP + off, -cv.DOT_SP + off * 0.5)
    c.mask(DOT_MASK)


def festa_logo(c, x, y, s, cross=1.0, word=1.0, sub=1.0, a=1.0):
    """Logo do Cúria Festa (471x178 no PNG original) em (x, y), montado em três partes."""
    c.save()
    c.translate(x, y)
    c.scale(s, s)

    def paint(surf, alpha):
        c.save()
        c.scale(1 / LK, 1 / LK)
        c.set_source_surface(surf, 0, 0)
        c.get_source().set_filter(cairo.FILTER_GOOD)
        c.paint_with_alpha(clamp(alpha * a))
        c.restore()

    if word > 0:
        c.save()
        c.rectangle(0, 0, 471 * word + 2, 136)
        c.clip()
        c.translate(-24 * (1 - word), 0)
        paint(LOGO_N, min(1.0, word * 1.3))
        c.restore()
    if sub > 0:
        c.save()
        c.rectangle(0, 136, 471, 42)
        c.clip()
        c.translate(0, 12 * (1 - sub))
        paint(LOGO_N, sub)
        c.restore()
    if cross > MIN_P:
        c.save()
        c.translate(229, 66 - 70 * (1 - min(cross, 1.0)))
        c.scale(cross, cross)
        c.rotate(-0.35 * (1 - min(cross, 1.0)))
        c.translate(-229, -66)
        paint(LOGO_O, min(1.0, cross * 1.4))
        c.restore()
    c.restore()


def logo_shine(c, x, y, s, p):
    if p <= 0 or p >= 1:
        return
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    sx = lerp(-80, 560, p)
    g = cairo.LinearGradient(sx - 36, 0, sx + 36, 44)
    g.add_color_stop_rgba(0, 1, 1, 1, 0)
    g.add_color_stop_rgba(0.5, 1, 1, 1, 0.45)
    g.add_color_stop_rgba(1, 1, 1, 1, 0)
    c.set_source(g)
    c.scale(1 / LK, 1 / LK)
    c.mask_surface(LOGO_ALL, 0, 0)
    c.restore()


def sweep(c, t, tc, direction=1, bands=("orange", "f_head2", "f_navy")):
    skew, De, Dx, st = 340, 0.32, 0.32, 0.05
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


# ── página (prints alinhadas, modais e o que é digitado) ──
def typed(c, s, t, t0, t1, x, y, size=14.5, align="l", caret_until=None, prefix=""):
    """Texto digitado num campo; com align="r" o texto cresce para a esquerda (campo de valor)."""
    if t < t0:
        return
    n = int(round(len(s) * prog(t, t0, t1)))
    ui_font(c, size)
    shown = prefix + s[:n]
    w = text(c, shown, x, y, "f_input", align="r" if align == "r" else "l")
    if caret_until is not None and t < caret_until and (t < t1 or int(t * 3) % 2 == 0):
        cx = x + w + 2 if align == "l" else x + 2
        c.rectangle(cx, y - size * 0.82, 1.4, size * 1.05)
        col(c, "f_input")
        c.fill()


def overlays(c, n, t):
    if n == 10:
        r = ew("nome10")
        typed(c, "Pastel de carne", t, *K["typ_nome10"], r[0] + 13, (r[1] + r[3]) / 2 + 5,
              caret_until=K["typ_valor10"][0] - 0.06)
        r = ew("valor10")
        typed(c, "8,00", t, *K["typ_valor10"], r[0] + 13, (r[1] + r[3]) / 2 + 5, caret_until=K["clk_cat10"] - 0.05)
    elif n == 13:
        r = ew("nome13")
        typed(c, "Pastel de queijo", t, *K["typ_nome13"], r[0] + 13, (r[1] + r[3]) / 2 + 5,
              caret_until=K["typ_valor13"][0] - 0.06)
        if t >= K["typ_valor13"][0]:
            ph = ew("valor13_ph")
            c.rectangle(ph[0], ph[1], ph[2] - ph[0], ph[3] - ph[1])
            col(c, "white")
            c.fill()
            r = ew("valor13")
            typed(c, "8,00", t, *K["typ_valor13"], r[2] - 11, (r[1] + r[3]) / 2 + 5, 13.5, "r",
                  caret_until=K["nota13"] - 0.3, prefix="R$ ")
        a = prog(t, K["typ_valor13"][1], K["typ_valor13"][1] + 0.15)
        if a > 0:
            r = ew("cad13")
            c.set_source_surface(BTN13, r[0], r[1])
            c.paint_with_alpha(a)
    elif n == 14:
        a = prog(t, K["clk_sel14"] + 0.1, K["clk_sel14"] + 0.28)
        if a > MIN_P:
            ph = ew("prod14_ph")
            c.rectangle(ph[0], ph[1], ph[2] - ph[0], ph[3] - ph[1])
            col(c, "white", a)
            c.fill()
            r = ew("prod14")
            cy = (r[1] + r[3]) / 2
            ui_font(c, 13, bold=True)
            w = adv(c, "Pastel de carne") + 40
            e = oback(a, 1.8)
            c.save()
            c.translate(r[0] + 12, cy)
            c.scale(e, e)
            rrect(c, 0, -12.5, w, 25, 6)
            col(c, "f_navy", a)
            c.fill()
            text(c, "Pastel de carne", 10, 4.6, "white", a)
            stroke_poly(c, [(w - 17, -4), (w - 9, 4)], "white", 1.6, a)
            stroke_poly(c, [(w - 17, 4), (w - 9, -4)], "white", 1.6, a)
            c.restore()


def draw_shot(c, n, t):
    c.save()
    c.translate(-OFF[n][0] - 4, -OFF[n][1] - 4)
    c.set_source_surface(SHOTS[n], 0, 0)
    c.get_source().set_filter(cairo.FILTER_GOOD)
    c.paint()
    c.restore()
    overlays(c, n, t)


def draw_modal(c, base, shot, p, t):
    """Abre o modal da print `shot` sobre a página `base`: o fundo escurece e o cartão cresce."""
    draw_shot(c, base, t)
    if p <= 0:
        return
    m = ew(MODAL[shot])
    c.save()
    c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
    c.rectangle(0, 0, PW, PH)
    c.rectangle(m[0], m[1], m[2] - m[0], m[3] - m[1])
    c.clip()
    c.push_group()
    draw_shot(c, shot, t)
    c.pop_group_to_source()
    c.paint_with_alpha(p)
    c.restore()
    cx, cy = (m[0] + m[2]) / 2, (m[1] + m[3]) / 2
    k = lerp(0.94, 1.0, out3(p))
    c.save()
    c.translate(cx, cy)
    c.scale(k, k)
    c.translate(-cx, -cy)
    c.rectangle(m[0], m[1], m[2] - m[0], m[3] - m[1])
    c.clip()
    c.push_group()
    draw_shot(c, shot, t)
    c.pop_group_to_source()
    c.paint_with_alpha(min(1.0, p * 1.6))
    c.restore()


def page_layer(c, t):
    cur = 8
    for t0, d, kind, a, b in EVENTS:
        if t < t0:
            break
        if t < t0 + d:
            p = io3((t - t0) / d)
            if kind == "page":
                draw_shot(c, a, t)
                c.push_group()
                draw_shot(c, b, t)
                c.pop_group_to_source()
                c.paint_with_alpha(p)
            elif kind == "open":
                draw_modal(c, a, b, p, t)
            else:
                draw_modal(c, b, a, 1 - p, t)
            return
        cur = b
    draw_shot(c, cur, t)


def browser(c, t):
    """Janela do navegador em coordenadas de página."""
    shadow(c, 0, -CHW, PW, PH + CHW, 18, 30, 0.5, 26)
    rad = 14 / S0
    c.save()
    rrect(c, 0, -CHW, PW, PH + CHW, rad)
    c.clip()
    c.rectangle(0, -CHW, PW, CHW)
    col(c, "chrome")
    c.fill()
    for j, cc in enumerate(("#FF5F57", "#FEBC2E", "#28C840")):
        c.arc((26 + j * 22) / S0, -CHW / 2, 6.5 / S0, 0, TAU)
        col(c, cc)
        c.fill()
    uw, uh = 440 / S0, 24 / S0
    rrect(c, PW / 2 - uw / 2, -CHW / 2 - uh / 2, uw, uh, uh / 2)
    col(c, "white")
    c.fill()
    c.save()
    c.translate(PW / 2 - uw / 2 + 22 / S0, -CHW / 2 + 1 / S0)
    c.scale(1 / S0, 1 / S0)
    licon(c, "lock", 0, 0, "muted", 2)
    c.restore()
    font(c, 16 / S0)
    text(c, "Cúria Festa", PW / 2 - uw / 2 + 38 / S0, -CHW / 2 + 6 / S0, "muted")
    c.rectangle(0, 0, PW, PH)
    c.clip()
    col(c, "white")
    c.paint()
    page_layer(c, t)
    c.restore()
    rrect(c, 0, -CHW, PW, PH + CHW, rad)
    col(c, "white", 0.25)
    c.set_line_width(1.5 / S0)
    c.stroke()


def callout(c, t, st):
    t0, t1 = K["callout"]
    a = out3(prog(t, t0, t0 + 0.3)) * (1 - prog(t, t1 - 0.2, t1))
    if a <= MIN_P:
        return
    bx0, by0, bx1, by1 = rect_screen(st, ew("cad13"))
    label = "Opção de adicionar direto ao evento"
    font(c, 24, bold=True)
    w = adv(c, label) + 96
    h = 60
    x = bx1 + 26
    y = (by0 + by1) / 2
    if x + w > W - 24:
        x = W - 24 - w
    e = oback(prog(t, t0, t0 + 0.45), 1.6)
    c.save()
    c.translate(x, y)
    c.scale(e, e)
    c.push_group()
    shadow(c, 0, -h / 2, w, h, h / 2, 16, 0.35, 10)
    c.move_to(2, -11)
    c.line_to(-14, 0)
    c.line_to(2, 11)
    c.close_path()
    col(c, "f_orange")
    c.fill()
    rrect(c, 0, -h / 2, w, h, h / 2)
    c.set_source(hgrad(0, w, "f_orange", "orange"))
    c.fill()
    c.arc(32, 0, 18, 0, TAU)
    col(c, "white")
    c.fill()
    stroke_poly(c, [(24, 0), (40, 0)], "f_orange", 3.4)
    stroke_poly(c, [(32, -8), (32, 8)], "f_orange", 3.4)
    text(c, label, 62, 8.5, "white")
    c.pop_group_to_source()
    c.paint_with_alpha(a)
    c.restore()


def topbar(c, t, secs=None):
    for t0, t1, tag, title, steps in SECS if secs is None else secs:
        a = out3(prog(t, t0, t0 + 0.35)) * (1 - prog(t, t1 - 0.25, t1))
        if a <= 0:
            continue
        font(c, 19, bold=True)
        tr = 2.6
        pw = twidth(c, tag, tr) + 40
        font(c, 26, bold=True)
        tw = adv(c, title)
        font(c, 23)
        sep = adv(c, "  ›  ")
        items = []
        for k, (s, ts) in enumerate(steps):
            e = out3(prog(t, ts - 0.05, ts + 0.3))
            if e <= 0:
                break
            font(c, 23, bold=True)
            items.append((s, ts, e, adv(c, s)))
        crumbs_w = sum((sep if k else 0) + w_ for k, (_, _, _, w_) in enumerate(items)) if items else 0
        ce = items[-1][2] if items else 0
        x0, y0, h = 56, 34, 64
        width = 18 + pw + 18 + tw + (34 + crumbs_w) * (1 if items else 0)
        c.push_group()
        shadow(c, x0, y0, width + 26, h, h / 2, 18, 0.35, 10)
        rrect(c, x0, y0, width + 26, h, h / 2)
        col(c, "f_navy", 0.94)
        c.fill_preserve()
        col(c, "white", 0.14)
        c.set_line_width(1.5)
        c.stroke()
        px = x0 + 14
        rrect(c, px, y0 + 13, pw, h - 26, (h - 26) / 2)
        c.set_source(hgrad(px, px + pw, "orange", "f_orange"))
        c.fill()
        font(c, 19, bold=True)
        text(c, tag, px + 20, y0 + h / 2 + 7, "white", track=tr)
        font(c, 26, bold=True)
        tx = px + pw + 18
        text(c, title, tx, y0 + h / 2 + 9, "white")
        x = tx + tw + 34
        if items:
            c.move_to(x - 17, y0 + 18)
            c.line_to(x - 17, y0 + h - 18)
            col(c, "white", 0.25)
            c.set_line_width(1.5)
            c.stroke()
        for k, (s, ts, e, w_) in enumerate(items):
            if k:
                font(c, 23)
                text(c, "  ›  ", x, y0 + h / 2 + 8, "white", 0.5 * e)
                x += sep
            last = k == len(items) - 1
            font(c, 23, bold=True)
            text(c, s, x + 10 * (1 - e), y0 + h / 2 + 8, "orange" if last else "white", e if last else 0.92)
            x += w_
        c.pop_group_to_source()
        c.paint_with_alpha(a)


def chapter(c, t, t0, t1, tag, title):
    a = out3(prog(t, t0, t0 + 0.35)) * (1 - prog(t, t1 - 0.3, t1))
    if a <= 0:
        return
    c.rectangle(0, 0, W, H)
    col(c, "f_deep", 0.62 * a)
    c.fill()
    k = lerp(0.9, 1.0, oback(prog(t, t0, t0 + 0.5), 1.4)) * lerp(1.0, 0.95, prog(t, t1 - 0.3, t1))
    c.save()
    c.translate(W / 2, H / 2 - 20)
    c.scale(k, k)
    pill(c, 0, -118, tag, "orange", "f_orange", t, t0, size=28, align="c", a=a)
    font(c, 78, bold=True)
    text(c, title, 0, 30, "white", a, align="c")
    c.restore()


def app(c, t):
    bg_navy(c, t)
    st = keyed(t, CAM)
    c.save()
    s = S0 * st[2]
    c.translate(960 - st[0] * s, 600 - st[1] * s)
    c.scale(s, s)
    browser(c, t)
    c.restore()
    win = rect_screen(st, (0, 0, PW, PH))
    for t0, t1, mv, keys in FOC:
        a = out3(prog(t, t0 - 0.15, t0 + 0.1)) * (1 - prog(t, t1, t1 + 0.12))
        if a <= 0:
            continue
        r = rect_screen(st, keyed_rect(t, keys, mv))
        c.save()
        c.rectangle(*win[:2], win[2] - win[0], win[3] - win[1])
        c.clip()
        spotlight(c, win, r, 0.22 * a, 6, 9)
        c.restore()
        focus_box(c, r, a, "orange", 6, 9)
    callout(c, t, st)
    for tc in CLICKS:
        if tc - 0.05 <= t <= tc + 0.6:
            x, y = to_screen(st, *keyed(tc, CUR))
            ripple(c, x, y, t, tc, "orange", 44)
    ca = prog(t, CUR[0][0] - 0.3, CUR[0][0]) * (1 - prog(t, K["outro"] - 0.6, K["outro"] - 0.3))
    if ca > 0:
        x, y = to_screen(st, *keyed(t, CUR))
        press = 1.0
        for tc in CLICKS:
            press = min(press, 1 - 0.14 * bump(prog(t, tc - 0.04, tc + 0.14)))
        c.push_group()
        cursor(c, x, y, press)
        c.pop_group_to_source()
        c.paint_with_alpha(ca)
    topbar(c, t)
    for t0, t1, tag, title in CARDS:
        chapter(c, t, t0, t1, tag, title)


# ── abertura e fechamento ──
CHIPS = [("Pipoca Doce", "R$ 5,00", 250, 330), ("Água sem gás", "R$ 4,00", 186, 600), ("Quentão", "R$ 7,00", 300, 860),
         ("Suco 300 ml", "R$ 8,00", 1670, 330), ("Arroz", "R$ 8,00", 1734, 600), ("Cerveja", "R$ 5,00", 1620, 860)]


def product_chip(c, name, price):
    w, h = 252, 92
    shadow(c, -w / 2, -h / 2, w, h, 20, 18, 0.22, 10)
    rrect(c, -w / 2, -h / 2, w, h, 20)
    col(c, "white")
    c.fill()
    c.arc(-w / 2 + 44, 0, 24, 0, TAU)
    col(c, "f_orange", 0.14)
    c.fill()
    # etiqueta de preço
    c.save()
    c.translate(-w / 2 + 44, 0)
    c.rotate(-0.5)
    c.move_to(-11, -7)
    c.line_to(6, -7)
    c.line_to(12, 0)
    c.line_to(6, 7)
    c.line_to(-11, 7)
    c.close_path()
    col(c, "f_orange")
    c.fill()
    c.arc(4, 0, 2.2, 0, TAU)
    col(c, "white")
    c.fill()
    c.restore()
    font(c, 22, bold=True)
    text(c, name, -w / 2 + 82, -4, "f_navy")
    font(c, 20)
    text(c, price, -w / 2 + 82, 24, "f_orange")


LSI = 560 / 471
LSO = 780 / 471


def intro(c, t):
    bg_light(c, t)
    lx, ly = W / 2 - 471 * LSI / 2, 186
    glow(c, lx + 229 * LSI, ly + 66 * LSI, 260, "orange", 0.2 * out3(prog(t, 0.1, 0.7)) * (1 - prog(t, 1.0, 2.2)))
    festa_logo(c, lx, ly, LSI, cross=oback(prog(t, 0.12, 0.75), 1.6), word=out3(prog(t, 0.35, 0.95)),
               sub=out3(prog(t, 0.7, 1.15)))
    pill(c, W / 2, 494, "TUTORIAL", "orange", "f_orange", t, 0.9, size=24, align="c")
    head_lines(c, ["Como cadastrar produtos"], W / 2, 652, 86, 0, "f_navy", t, 1.0, align="c")
    q = out3(prog(t, WT(1, "adicioná-los") - 0.15, WT(1, "adicioná-los") + 0.3))
    font(c, 46)
    text(c, "e adicioná-los ao seu evento", W / 2, 732 + 16 * (1 - q), "f_sub", q, align="c")
    for k, (name, price, x, y) in enumerate(CHIPS):
        p = prog(t, 1.4 + k * 0.1, 1.95 + k * 0.1)
        if p <= MIN_P:
            continue
        c.save()
        c.translate(x, y + 9 * math.sin(t * 1.3 + k * 1.1))
        e = oback(p, 1.6)
        c.scale(e, e)
        c.rotate((-0.05 if k < 3 else 0.05) * (1 - out3(p)))
        c.push_group()
        product_chip(c, name, price)
        c.pop_group_to_source()
        c.paint_with_alpha(min(1.0, p * 2))
        c.restore()


RECAP = [("1", "Cadastros  ›  Produtos  ›  Novo"), ("2", "Evento  ›  Cadastrar produto"),
         ("+", "Adicionar Vários Produtos")]


def outro(c, t):
    bg_light(c, t)
    s0 = K["outro"]
    lx, ly = W / 2 - 471 * LSO / 2, 188
    glow(c, lx + 229 * LSO, ly + 66 * LSO, 340, "orange", 0.22 * out3(prog(t, s0, s0 + 0.6)) * (1 - prog(t, s0 + 0.9, s0 + 2.3)))
    festa_logo(c, lx, ly, LSO, cross=oback(prog(t, s0 + 0.1, s0 + 0.75), 1.6), word=out3(prog(t, s0 + 0.3, s0 + 0.95)),
               sub=out3(prog(t, s0 + 0.65, s0 + 1.1)))
    shown = ["Pronto!", "Seus", "produtos", "já", "estão", "na", "festa."]
    falas = FALAS[6]["palavras"]
    items = [(s, M[6] + w["ini"], "f_orange" if k == 0 else ("f_navy" if k >= 5 else "f_text"), k == 0 or k >= 5)
             for k, (s, w) in enumerate(zip(shown, falas))]
    synced_words(c, items, W / 2, 660, 50, t)
    font(c, 22, bold=True)
    ws = [adv(c, s) + 88 for _, s in RECAP]
    gap = 26
    x = W / 2 - (sum(ws) + gap * (len(ws) - 1)) / 2
    tr = WT(7, "festa") + 0.25
    for k, ((num, s), w) in enumerate(zip(RECAP, ws)):
        p = prog(t, tr + k * 0.12, tr + k * 0.12 + 0.45)
        if p > MIN_P:
            e = oback(p, 1.6)
            c.save()
            c.translate(x + w / 2, 794)
            c.scale(e, e)
            c.push_group()
            shadow(c, -w / 2, -32, w, 64, 32, 16, 0.2, 8)
            rrect(c, -w / 2, -32, w, 64, 32)
            col(c, "white")
            c.fill()
            c.arc(-w / 2 + 34, 0, 20, 0, TAU)
            col(c, "f_orange" if num == "+" else "f_navy")
            c.fill()
            text(c, num, -w / 2 + 34, 8, "white", align="c")
            text(c, s, -w / 2 + 66, 8, "f_navy")
            c.pop_group_to_source()
            c.paint_with_alpha(min(1.0, p * 2.2))
            c.restore()
        x += w + gap
    logo_shine(c, lx, ly, LSO, prog(t, DUR - 1.5, DUR - 0.6))


def frame(c, t):
    c.new_path()
    if t < K["app"]:
        intro(c, t)
    elif t < K["outro"]:
        app(c, t)
    else:
        outro(c, t)
    for tc, d in ((K["app"], 1), (K["outro"], -1)):
        if abs(t - tc) < 0.5:
            sweep(c, t, tc, d)


# ───────────────────────────── trilha sonora ─────────────────────────────
def synth_audio(vo_dir, out_wav):
    n = int(SR * DUR)
    tt = np.arange(n) / SR
    rng = np.random.default_rng(23)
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
        sig[len(sig) - tail:] *= np.linspace(1, 0, tail)
        buf[0, i0:i0 + len(sig)] += sig * gain * math.cos((pan + 1) * PI / 4)
        buf[1, i0:i0 + len(sig)] += sig * gain * math.sin((pan + 1) * PI / 4)

    def env_ar(m, att, dec):
        k = np.arange(m) / SR
        return np.minimum(1, k / att) * np.exp(-k / dec)

    def pluck(m, dec=0.32, dur=1.0):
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
        ph = TAU * np.cumsum(48 + 80 * np.exp(-k / 0.035)) / SR
        return np.sin(ph) * np.exp(-k / 0.16) * np.minimum(1, k / 0.002)

    def clap():
        k = np.arange(int(0.3 * SR)) / SR
        hp = np.diff(rng.standard_normal(len(k)), prepend=0)
        return (0.6 * hp * np.exp(-k / 0.07) + 0.4 * np.sin(TAU * 200 * k) * np.exp(-k / 0.04)) * np.minimum(1, k / 0.001)

    def hat(dec=0.022):
        k = np.arange(int(0.12 * SR)) / SR
        nz = np.diff(rng.standard_normal(len(k) + 1))
        return np.diff(nz, prepend=0) * np.exp(-k / dec)

    def blip(m, dec=0.06):
        k = np.arange(int(0.3 * SR)) / SR
        ph = TAU * np.cumsum(mf(m) * (1 + 0.04 * np.minimum(1, k / 0.02))) / SR
        return np.sin(ph) * env_ar(len(k), 0.002, dec)

    def bell(m, length=2.6):
        k = np.arange(int(length * SR)) / SR
        f = mf(m)
        v = sum(a * np.sin(TAU * f * r * k) * np.exp(-k / d)
                for r, a, d in ((1, 1, 1.4), (2, 0.4, 0.9), (3.01, 0.18, 0.5), (4.2, 0.1, 0.3), (5.43, 0.06, 0.2)))
        return v * np.minimum(1, k / 0.003)

    def boom():
        k = np.arange(int(1.4 * SR)) / SR
        ph = TAU * np.cumsum(36 + 60 * np.exp(-k / 0.09)) / SR
        return np.sin(ph) * np.exp(-k / 0.5) * np.minimum(1, k / 0.004)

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

    def mouse_click():
        k = np.arange(int(0.05 * SR)) / SR
        nz = np.diff(rng.standard_normal(len(k) + 1))
        body = np.sin(TAU * 2400 * k) * np.exp(-k / 0.004)
        return (0.7 * nz * np.exp(-k / 0.003) + 0.5 * body)

    def key_tick():
        k = np.arange(int(0.03 * SR)) / SR
        nz = np.diff(rng.standard_normal(len(k) + 1))
        return nz * np.exp(-k / 0.004) + 0.3 * np.sin(TAU * 1500 * k) * np.exp(-k / 0.006)

    # ── música: 104 bpm, G – D – Em – C
    beat = 60 / 104
    bar = 4 * beat
    chords = {"G": [55, 59, 62, 67], "D": [50, 57, 62, 66], "Em": [52, 59, 64, 67], "C": [48, 55, 60, 64]}
    arp = {"G": [67, 71, 74, 79], "D": [66, 69, 74, 78], "Em": [64, 67, 71, 76], "C": [64, 67, 72, 76]}
    roots = {"G": 43, "D": 38, "Em": 40, "C": 36}
    seq = ["G", "D", "Em", "C"]
    t_end = K["outro"]
    last_bar = int(t_end // bar)
    for b in range(last_bar + 1):
        name = seq[b % 4]
        t0 = b * bar
        seg0, seg1 = max(0, int((t0 - 0.2) * SR)), min(n, int((t0 + bar + 0.8) * SR))
        k = tt[seg0:seg1]
        stop = min(t0 + bar, t_end + 0.1)
        envp = smooth((k - (t0 - 0.15)) / 0.45) * (1 - smooth((k - (stop - 0.1)) / 0.6))
        if b == 0:
            envp = smooth(k / 1.4) * (1 - smooth((k - (stop - 0.1)) / 0.6))
        for j, m in enumerate(chords[name]):
            f = mf(m)
            for side, det in ((0, -1), (1, 1)):
                ph = TAU * f * (1 + det * 0.0025) * k + j * 1.3 + side
                music[side, seg0:seg1] += (np.sin(ph) + 0.22 * np.sin(2 * ph) + 0.07 * np.sin(3 * ph)) * envp * 0.045
        pat = [0, 2, 1, 3, 2, 1, 3, 2]
        for e_, idx in enumerate(pat):
            te = t0 + e_ * beat / 2
            if te < t_end - 0.05:
                add(music, pluck(arp[name][idx]), te, (0.55 if b == 0 else 0.8) * (1.0 if e_ % 2 == 0 else 0.75) * 0.2,
                    -0.35 if e_ % 2 else 0.35)
        if b >= 1:
            for tb_, mm, dd, g in ((0, roots[name], 1.8, 0.5), (2, roots[name], 0.9, 0.42),
                                   (3.5, roots[name] + 7, 0.45, 0.3)):
                if t0 + tb_ * beat < t_end - 0.05:
                    add(music, bassn(mm, beat * dd), t0 + tb_ * beat, g)
            for bt in (0, 2):
                if t0 + bt * beat < t_end - 0.05:
                    add(music, kick(), t0 + bt * beat, 0.5)
            for bt in (1, 3):
                if t0 + bt * beat < t_end - 0.05:
                    add(music, clap(), t0 + bt * beat, 0.14, 0.05)
            for e_ in range(8):
                te = t0 + e_ * beat / 2
                if te < t_end - 0.05:
                    add(music, hat(), te, 0.045 if e_ % 2 else 0.022, 0.3 if e_ % 2 else -0.3)
    for j, m in enumerate([55, 62, 67, 71, 74, 79]):
        f = mf(m)
        e_ = smooth((tt - (t_end - 0.05)) / 0.3) * (1 - smooth((tt - (DUR - 1.6)) / 1.5))
        for side, det in ((0, -1), (1, 1)):
            ph = TAU * f * (1 + det * 0.002) * tt + j
            music[side] += (np.sin(ph) + 0.2 * np.sin(2 * ph)) * e_ * 0.05
    for i, m in enumerate((79, 83, 86, 91)):
        add(music, pluck(m, 0.6, 1.6), t_end + 0.7 + i * 0.09, 0.11, -0.3 + i * 0.2)
    # acorde de fechamento logo depois da última fala
    for i, m in enumerate((67, 71, 74, 79, 83)):
        add(music, pluck(m, 0.9, 2.2), E[-1] + 0.08 + i * 0.05, 0.13, -0.35 + i * 0.17)

    # ── efeitos
    add(sfx, whoosh(0.6, 0.3, 300, 5000), 0.0, 0.16)
    add(sfx, bell(79), 0.3, 0.1, -0.2)
    add(sfx, bell(86), 0.42, 0.05, 0.25)
    for tc in (K["app"], K["outro"]):
        add(sfx, whoosh(0.8, 0.4), tc - 0.4, 0.24)
    for t0, _, _, _ in CARDS:
        add(sfx, whoosh(0.6, 0.3, 400, 4000), t0 - 0.1, 0.12)
        add(sfx, blip(83, 0.08), t0 + 0.1, 0.05)
    add(sfx, boom(), K["outro"], 0.25)
    add(sfx, bell(79), K["outro"] + 0.1, 0.12, -0.2)
    add(sfx, bell(86), K["outro"] + 0.16, 0.06, 0.2)
    for tc in CLICKS:
        add(sfx, mouse_click(), tc, 0.22, 0.1)
    for (t0, t1), s in TYPED:
        nchar = len(s)
        for i in range(nchar):
            add(sfx, key_tick(), t0 + (t1 - t0) * (i + 0.5) / nchar, 0.07, 0.15 * math.sin(i))
    add(sfx, blip(88, 0.07), K["callout"][0] + 0.1, 0.05)
    pr = random.Random(5)
    for t0_, t1_, tag, title, steps in SECS:
        for s, ts in steps:
            add(sfx, blip(pr.choice([81, 83, 86]), 0.05), ts + 0.05, 0.025, 0.2)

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
    vo *= 0.12 / math.sqrt(np.mean(vo[act > 0] ** 2))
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
    on = act > 0
    md = music * duck
    print(f"voz rms {20 * math.log10(np.sqrt(np.mean(vo[on] ** 2))):.1f} dB | música sob a voz "
          f"{20 * math.log10(np.sqrt(np.mean(md[:, on] ** 2))):.1f} dB | música sem voz "
          f"{20 * math.log10(np.sqrt(np.mean(md[:, ~on] ** 2))):.1f} dB | efeitos pico {np.max(np.abs(sfx)):.2f}")
    bus = md + sfx
    ir_n = int(1.4 * SR)
    kk = np.arange(ir_n) / SR
    size = 1 << int(math.ceil(math.log2(n + ir_n)))
    wet = np.zeros_like(bus)
    for side in (0, 1):
        ir = rng.standard_normal(ir_n) * np.exp(-kk / 0.34)
        ir /= math.sqrt(np.sum(ir ** 2))
        wet[side] = np.fft.irfft(np.fft.rfft(bus[side], size) * np.fft.rfft(ir, size), size)[:n]
    mix = bus + 0.2 * wet + vo[None, :]
    mix *= np.minimum(1, tt / 0.02) * (1 - smooth((tt - (DUR - 1.3)) / 1.3))
    write_wav(out_wav, mix)
    lufs = loudness(out_wav)
    mix *= 10 ** ((-14.0 - lufs) / 20)
    if np.max(np.abs(mix)) > 0.8:
        kn, ceil = 0.68, 0.84
        a_ = np.abs(mix)
        mix = np.where(a_ > kn, np.sign(mix) * (kn + (ceil - kn) * np.tanh((a_ - kn) / (ceil - kn))), mix)
    write_wav(out_wav, mix)
    return lufs, loudness(out_wav), float(np.max(np.abs(mix)))


# ───────────────────────────── saída ─────────────────────────────
def _init(img_dir, vo_dir):
    load_assets(img_dir, vo_dir)


def _chunk(args):
    try:
        return _render_chunk(*args)
    except Exception:
        import traceback
        return traceback.format_exc()


def _render_chunk(k, f0, f1, path):
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    c = cairo.Context(surf)
    rng = np.random.default_rng(300 + k)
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
    ap.add_argument("--out", default=os.path.join(os.path.expanduser("~"), "Downloads", "curia-festa-tutorial-produtos.mp4"))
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
        print("marcos:", ", ".join(f"{k}={v:.2f}" if isinstance(v, float) else f"{k}={v[0]:.2f}-{v[1]:.2f}"
                                   for k, v in K.items()))
        return
    tmp = tempfile.mkdtemp(prefix="festa_video_")
    wav = os.path.join(tmp, "trilha.wav")
    l0, l1, pk = synth_audio(args.vo, wav)
    print(f"áudio: {l0:.1f} → {l1:.1f} LUFS, pico {pk:.3f}", flush=True)
    nw = max(1, args.workers)
    bounds = [round(NF * i / nw) for i in range(nw + 1)]
    jobs = [(i, bounds[i], bounds[i + 1], os.path.join(tmp, f"parte_{i}.mp4")) for i in range(nw)]
    with Pool(nw, initializer=_init, initargs=(args.imagens, args.vo)) as pool:
        codes = pool.map(_chunk, jobs)
    if any(codes):
        sys.exit("falha ao renderizar partes:\n" + "\n".join(str(x) for x in codes if x))
    lst = os.path.join(tmp, "partes.txt")
    with open(lst, "w", encoding="utf-8") as f:
        for _, _, _, p in jobs:
            f.write(f"file '{p.replace(os.sep, '/')}'\n")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-i", wav,
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-movflags", "+faststart", args.out], check=True)
    print("ok:", args.out)


if __name__ == "__main__":
    main()
