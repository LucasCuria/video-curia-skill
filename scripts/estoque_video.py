#!/usr/bin/env python3
"""Cúria Festa: tutorial (1920x1080 @ 60 fps) de como adicionar estoque aos produtos do evento e ajustá-lo com
movimentações de entrada e saída.

Reaproveita os componentes de curia_video.py e festa_video.py. As prints vêm de --imagens (25.png a 30.png, na ordem
do passo a passo; 15.png é o logo) e a narração de --vo, gerada com:
  python narracao.py --video estoque --rate +8% --dir narracao_estoque

Uso:
  python estoque_video.py --imagens prints --vo narracao_estoque [--out arquivo.mp4] [--workers 6]
  python estoque_video.py --imagens prints --vo narracao_estoque --stills 3,12.5 --dir PASTA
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
from multiprocessing import Pool

import cairo
import numpy as np

import festa_video as fv
from curia_video import (PI, TAU, W, H, FPS, prog, lerp, out3, io3, bump, oback, P, col, hgrad, font, adv, text,
                         head_lines, synced_words, pill, rrect, stroke_poly, glow, shadow, ripple, cursor, licon,
                         focus_box, spotlight, keyed_rect, smooth, decode, write_wav, loudness, mf, norm, SR)
from festa_video import (MIN_P, S0, CHW, OV, keyed, to_screen, rect_screen, bg_navy, bg_light, festa_logo, logo_shine,
                         sweep, chapter, topbar)

LEAD = 0.7
GAPS = [1.0, 0.9, 1.05, 0.45, 0.75]
TAIL = 1.6
DUR = 30.0  # recalculado em load_assets: fim da última fala + TAIL
NF = int(round(FPS * DUR))

# ───────────────────────────── prints e elementos da interface ─────────────────────────────
SHOTS = {}
# deslocamento de cada print em relação à 25, medido pela barra lateral (fixa); a 27 tem a barra do navegador em cima
OFF = {25: (0, 0), 26: (2, -8), 27: (-10, 33), 28: (-3, -9), 29: (5, -11), 30: (-1, -3)}
MX = max(-ox for ox, _ in OFF.values())
MY = max(-oy for _, oy in OFF.values())
PW = PH = 0  # área de página comum a todas as prints, calculada em load_assets

SBW = 188        # largura da barra lateral: só o conteúdo à direita dela rola
ROLL = 200       # nas prints 27 a 29 a página do evento está rolada 200 px (medido pela faixa das abas)
SEAM = 210       # na página sem rolagem, a 26 vai até aqui e a 27 continua daqui (diferença < 1 nível de cor)
SCROLL_D = 0.55  # duração da rolagem até a lista do estoque
BACKDROP = 0.161  # fundo dos modais: preto a 16% (branco 255 vira 214 nas prints)
MODAL_R = 5      # raio dos cantos dos modais

# retângulos medidos em cada print (coordenadas da própria print)
EL = {
    "detalhes25": (25, (1755, 423, 1826, 446)),
    "aba26": (26, (452, 236, 574, 270)),  # aba "Estoque"
    "novo27": (27, (328, 416, 400, 451)),
    "arroz27": (27, (320, 671, 1749, 712)),  # linha "Arroz - Porção"
    "modal28": (28, (630, 313, 1270, 629)),
    "sel28": (28, (649, 406, 1251, 442)), "sel28_in": (28, (652, 409, 1219, 439)),  # interior até antes da seta
    "almoco28": (28, (661, 414, 708, 435)), "x28": (28, (1201, 414, 1218, 432)),
    "qtd28": (28, (649, 481, 1251, 518)), "salvar28": (28, (1089, 575, 1158, 610)),
    "info29": (29, (316, 458, 582, 512)),  # "Produto selecionado: Arroz - Porção / Estoque atual: 310"
    "mov29": (29, (344, 635, 497, 670)),
    "modal30": (30, (632, 316, 1272, 638)),
    "tipo30": (30, (648, 405, 1256, 448)), "qtd30": (30, (651, 490, 1253, 527)),
    "salvar30": (30, (1091, 584, 1160, 619)),
}
FIELD_FONT, FIELD_SIZE, FIELD_COLOR = "Segoe UI", 14, "#172B4D"  # como o "Almoço" aparece no campo
QTD1, QTD2 = "50", "20"  # quantidades digitadas (os campos estão vazios nas prints)


def pr(n, r):
    """Retângulo da print n em coordenadas de página."""
    ox, oy = OFF[n][0] + MX, OFF[n][1] + MY
    return r[0] - ox, r[1] - oy, r[2] - ox, r[3] - oy


def ew(name):
    return pr(*EL[name])


def ec(name, fx=0.5, fy=0.5):
    r = ew(name)
    return lerp(r[0], r[2], fx), lerp(r[1], r[3], fy)


FALAS, T, M, E = [], [], [], []
K = {}
CAM, CUR, CLICKS, FOC, SECS, CARDS, EVENTS, TYPED = [], [], [], [], [], [], [], []
LETTERS = []  # limites (em x de página) de cada letra de "Almoço", para revelá-lo como se fosse digitado


def WT(i, word, n=1):
    """Instante absoluto em que a n-ésima ocorrência de `word` é falada na fala i (1 a 6)."""
    k = 0
    for w in FALAS[i - 1]["palavras"]:
        if norm(w["palavra"]) == norm(word):
            k += 1
            if k == n:
                return M[i - 1] + w["ini"]
    raise KeyError(f"palavra '{word}' não encontrada na fala {i}")


def field_font(c):
    c.select_font_face(FIELD_FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    c.set_font_size(FIELD_SIZE)


def load_assets(img_dir, vo_dir):
    global DUR, NF, PW, PH
    for n in OFF:
        SHOTS[n] = cairo.ImageSurface.create_from_png(os.path.join(img_dir, f"{n}.png"))
    PW = min(s.get_width() - OFF[n][0] - MX for n, s in SHOTS.items())
    PH = min(s.get_height() - OFF[n][1] - MY for n, s in SHOTS.items())
    fv.init_visuals(img_dir)

    # "Almoço" vem da própria print; as larguras das letras (Segoe UI 14) dizem onde cortar a cada tecla
    c = cairo.Context(cairo.ImageSurface(cairo.FORMAT_RGB24, 8, 8))
    field_font(c)
    word = "Almoço"
    cum = [adv(c, word[:k]) for k in range(len(word) + 1)]
    x0, _, x1, _ = ew("almoco28")
    LETTERS[:] = [x0 + (x1 - x0) * v / cum[-1] for v in cum]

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
    assert DUR <= 32, f"vídeo passaria de 32 s ({DUR:.2f}s)"
    build_timeline()


# ───────────────────────────── roteiro visual (tudo amarrado às palavras da narração) ─────────────────────────────
def build_timeline():
    K.clear()
    K["app"] = E[0] + 0.1
    K["card1"] = (K["app"] + 0.05, T[1] + 0.1)
    K["clk_det"] = WT(2, "detalhes")
    K["clk_aba"] = WT(2, "estoque")
    K["scroll"] = K["clk_aba"] + 0.42
    K["clk_novo"] = WT(3, "novo")
    K["clk_sel"] = WT(3, "escolha") + 0.05
    K["typ_sel"] = (K["clk_sel"] + 0.08, WT(3, "produto") + 0.4)
    K["clk_qtd"] = WT(3, "informe")
    K["typ_qtd"] = (WT(3, "quantidade") - 0.05, WT(3, "quantidade") + 0.2)
    K["clk_salvar"] = WT(3, "salve")
    K["card2"] = (E[2] + 0.2, T[3] + 0.75)
    K["clk_row"] = WT(4, "produto")
    K["info"] = WT(4, "movimentação")
    K["clk_mov"] = WT(5, "movimentação")
    K["tipo"] = WT(5, "escolha")
    K["chips"] = (WT(5, "entrada") - 0.05, WT(5, "saída") - 0.05)
    K["clk_qtd2"] = WT(5, "informe")
    K["typ_qtd2"] = (WT(5, "quantidade") - 0.05, WT(5, "quantidade") + 0.2)
    K["clk_salvar2"] = WT(5, "salve")
    K["outro"] = T[5] - 0.5

    EVENTS[:] = [
        (K["clk_det"] + 0.08, 0.32, "page", "eventos", "ev0"),
        (K["clk_aba"] + 0.06, 0.3, "page", "ev0", "est0"),
        (K["scroll"], SCROLL_D, "scroll", "est0", "est"),
        (K["clk_novo"] + 0.06, 0.38, "open", "est", "m28"),
        (K["clk_salvar"] + 0.12, 0.3, "close", "m28", "est"),
        (K["clk_row"] + 0.08, 0.32, "page", "est", "mov"),
        (K["clk_mov"] + 0.06, 0.38, "open", "mov", "m30"),
        (K["clk_salvar2"] + 0.12, 0.3, "close", "m30", "mov"),
    ]
    m28, m30 = ew("modal28"), ew("modal30")
    CAM[:] = [
        (0.0, OV, 0.0),
        (K["clk_det"] - 0.1, (1150, 420, 1.15), 0.7),
        (K["clk_aba"] - 0.1, (650, 330, 1.35), 0.6),
        (K["scroll"] + SCROLL_D, (700, 420, 1.3), 0.5),
        (K["clk_novo"] + 0.45, ((m28[0] + m28[2]) / 2, (m28[1] + m28[3]) / 2, 1.55), 0.45),
        (T[3] - 0.1, (900, 560, 1.25), 0.6),
        (K["info"] - 0.15, (700, 540, 1.35), 0.6),
        (K["clk_mov"] + 0.5, (1060, (m30[1] + m30[3]) / 2, 1.45), 0.45),
    ]
    CUR[:] = [
        (T[1] - 0.3, (1300, 700), 0.0),
        (K["clk_det"] - 0.05, ec("detalhes25"), 0.6),
        (K["clk_aba"] - 0.05, ec("aba26"), 0.7),
        (K["clk_novo"] - 0.05, ec("novo27"), 0.55),
        (K["clk_sel"] - 0.05, ec("sel28", 0.3), 0.4),
        (K["clk_qtd"] - 0.05, ec("qtd28", 0.3), 0.35),
        (K["clk_salvar"] - 0.05, ec("salvar28"), 0.45),
        (K["clk_row"] - 0.05, ec("arroz27", 0.05, 0.55), 0.6),
        (K["clk_mov"] - 0.05, ec("mov29"), 0.55),
        (K["tipo"] - 0.05, ec("tipo30", 0.35), 0.4),
        (K["clk_qtd2"] - 0.05, ec("qtd30", 0.3), 0.35),
        (K["clk_salvar2"] - 0.05, ec("salvar30"), 0.45),
    ]
    for name, keys in (("câmera", CAM), ("cursor", CUR)):
        for (ta, _, _), (tb, _, mv) in zip(keys, keys[1:]):
            assert tb - mv >= ta - 1e-6, f"{name}: movimento que chega em {tb:.2f}s começa antes de {ta:.2f}s"
    CLICKS[:] = [K["clk_det"], K["clk_aba"], K["clk_novo"], K["clk_sel"], K["clk_qtd"], K["clk_salvar"],
                 K["clk_row"], K["clk_mov"], K["clk_qtd2"], K["clk_salvar2"]]
    FOC[:] = [
        (K["clk_det"] - 0.4, K["clk_det"] + 0.02, 0.3, [(K["clk_det"] - 0.05, ew("detalhes25"))]),
        (K["clk_aba"] - 0.4, K["clk_aba"] + 0.02, 0.3, [(K["clk_aba"] - 0.05, ew("aba26"))]),
        (K["clk_novo"] - 0.4, K["clk_novo"] + 0.02, 0.3, [(K["clk_novo"] - 0.05, ew("novo27"))]),
        (K["clk_sel"] - 0.2, K["clk_salvar"] + 0.02, 0.25,
         [(K["clk_sel"] - 0.05, ew("sel28")), (K["clk_qtd"] - 0.05, ew("qtd28")),
          (K["clk_salvar"] - 0.05, ew("salvar28"))]),
        (K["clk_row"] - 0.45, K["clk_row"] + 0.02, 0.3, [(K["clk_row"] - 0.05, ew("arroz27"))]),
        (K["info"] - 0.15, K["clk_mov"] + 0.02, 0.3,
         [(K["info"] - 0.05, ew("info29")), (K["clk_mov"] - 0.05, ew("mov29"))]),
        (K["tipo"] - 0.15, K["clk_salvar2"] + 0.02, 0.25,
         [(K["tipo"] - 0.05, ew("tipo30")), (K["clk_qtd2"] - 0.05, ew("qtd30")),
          (K["clk_salvar2"] - 0.05, ew("salvar30"))]),
    ]
    CARDS[:] = [(K["card1"][0], K["card1"][1], "PASSO 1", "Adicionar ao estoque"),
                (K["card2"][0], K["card2"][1], "PASSO 2", "Entrada ou saída")]
    SECS[:] = [
        (K["card1"][1] - 0.15, K["card2"][0] + 0.1, "PASSO 1", "Adicionar ao estoque",
         [("Detalhes", K["clk_det"]), ("Estoque", K["clk_aba"]), ("Novo", K["clk_novo"]), ("Produto", K["clk_sel"]),
          ("Quantidade", K["clk_qtd"]), ("Salvar", K["clk_salvar"])]),
        (K["card2"][1] - 0.15, K["outro"], "PASSO 2", "Entrada ou saída",
         [("Produto", K["clk_row"]), ("Nova Movimentação", K["clk_mov"]), ("Tipo", K["tipo"]),
          ("Quantidade", K["clk_qtd2"]), ("Salvar", K["clk_salvar2"])]),
    ]
    TYPED[:] = [(*K["typ_sel"], 6), (*K["typ_qtd"], len(QTD1)), (*K["typ_qtd2"], len(QTD2))]


# ───────────────────────────── página (prints alinhadas, rolagem, modais e campos) ─────────────────────────────
def draw_shot(c, n):
    c.save()
    c.translate(-OFF[n][0] - MX, -OFF[n][1] - MY)
    c.set_source_surface(SHOTS[n], 0, 0)
    c.get_source().set_filter(cairo.FILTER_GOOD)
    c.paint()
    c.restore()


def event_page(c, s):
    """Página do evento com a aba Estoque aberta e rolada s px (0 a ROLL): acima de SEAM vem a 26 (sem rolagem),
    abaixo vem a 27 (rolada ROLL px). A barra lateral é fixa."""
    draw_shot(c, 27)
    c.save()
    c.rectangle(SBW, 0, PW - SBW, PH)
    c.clip()
    c.save()
    c.translate(0, -s)
    c.rectangle(SBW, 0, PW - SBW, SEAM)
    c.clip()
    draw_shot(c, 26)
    c.restore()
    c.translate(0, ROLL - s)
    c.rectangle(SBW, SEAM - ROLL, PW - SBW, PH + ROLL)
    c.clip()
    draw_shot(c, 27)
    c.restore()


def white(c, r, a=1.0):
    c.rectangle(r[0], r[1], r[2] - r[0], r[3] - r[1])
    col(c, "white", a)
    c.fill()


def caret(c, x, cy, t):
    if int(t * 3) % 2 == 0:
        c.rectangle(x, cy - 8, 1.3, 16)
        col(c, FIELD_COLOR)
        c.fill()


def typed_value(c, t, value, field, t0, t1, caret_until):
    """Valor digitado num campo vazio da print (fonte e cor do texto dos campos do sistema)."""
    if t < t0:
        return
    n = int(len(value) * prog(t, t0, t1) + 1e-6)
    r = ew(field)
    cy = (r[1] + r[3]) / 2
    field_font(c)
    w = text(c, value[:n], r[0] + 13, cy + 5, FIELD_COLOR)
    if t < caret_until and (t < t1 or int(t * 3) % 2 == 0):
        c.rectangle(r[0] + 14 + w, cy - 8, 1.3, 16)
        col(c, FIELD_COLOR)
        c.fill()


def modal_overlays(c, n, t):
    if n == 28:
        t0, t1 = K["typ_sel"]
        if t < t1 + 0.3:
            # antes da escolha o campo está vazio; "Almoço" aparece letra a letra (são os pixels da própria print)
            # e o "×" de limpar surge quando a escolha termina
            white(c, ew("sel28_in"))
            if t >= t0:
                k = int(6 * prog(t, t0, t1) + 1e-6)
                xe = LETTERS[k]
                lr = ew("almoco28")
                c.save()
                c.rectangle(lr[0] - 1, lr[1], xe - lr[0] + 1, lr[3] - lr[1])
                c.clip()
                draw_shot(c, 28)
                c.restore()
                if t < t1:
                    caret(c, xe + 1.5, (lr[1] + lr[3]) / 2, t if t < t1 - 0.05 else 0)
                else:
                    a = prog(t, t1, t1 + 0.15)
                    c.save()
                    xr = ew("x28")
                    c.rectangle(xr[0], xr[1], xr[2] - xr[0], xr[3] - xr[1])
                    c.clip()
                    c.push_group()
                    draw_shot(c, 28)
                    c.pop_group_to_source()
                    c.paint_with_alpha(a)
                    c.restore()
        typed_value(c, t, QTD1, "qtd28", *K["typ_qtd"], K["clk_salvar"])
    elif n == 30:
        typed_value(c, t, QTD2, "qtd30", *K["typ_qtd2"], K["clk_salvar2"])


MODAL_OF = {"m28": (28, "modal28", "est"), "m30": (30, "modal30", "mov")}


def modal_box(c, n, name, t, k, alpha):
    """A caixa do modal vem da print (só o retângulo dela; a sombra é desenhada aqui, como a do sistema)."""
    x0, y0, x1, y1 = ew(name)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    c.save()
    c.translate(cx, cy)
    c.scale(k, k)
    c.translate(-cx, -cy)
    c.push_group()
    # medida contra a print 28 (onde o fundo é o mesmo da 27): diferença média < 2 níveis em volta do modal
    shadow(c, x0, y0, x1 - x0, y1 - y0, MODAL_R, 22, 0.40, 10)
    shadow(c, x0, y0, x1 - x0, y1 - y0, MODAL_R, 8, 0.25, 3)
    c.save()
    rrect(c, x0, y0, x1 - x0, y1 - y0, MODAL_R)
    c.clip()
    draw_shot(c, n)
    modal_overlays(c, n, t)
    c.restore()
    c.pop_group_to_source()
    c.paint_with_alpha(alpha)
    c.restore()


def draw_modal(c, mstate, p, t):
    n, name, base = MODAL_OF[mstate]
    draw_state(c, base, t)
    if p <= 0:
        return
    c.rectangle(0, 0, PW, PH)
    c.set_source_rgba(0, 0, 0, BACKDROP * p)
    c.fill()
    modal_box(c, n, name, t, lerp(0.95, 1.0, out3(p)), min(1.0, p * 1.6))


def draw_state(c, s, t):
    if s == "eventos":
        draw_shot(c, 25)
    elif s == "ev0":
        draw_shot(c, 26)
    elif s == "est0":
        event_page(c, 0)
    elif s == "est":
        draw_shot(c, 27)
    elif s == "mov":
        draw_shot(c, 29)
    else:
        draw_modal(c, s, 1.0, t)


def page_layer(c, t):
    cur = "eventos"
    for t0, d, kind, a, b in EVENTS:
        if t < t0:
            break
        if t < t0 + d:
            p = io3((t - t0) / d)
            if kind == "page":
                draw_state(c, a, t)
                c.push_group()
                draw_state(c, b, t)
                c.pop_group_to_source()
                c.paint_with_alpha(p)
            elif kind == "scroll":
                event_page(c, ROLL * smooth(prog(t, t0, t0 + d)))
            elif kind == "open":
                draw_modal(c, b, p, t)
            else:
                draw_modal(c, a, 1 - p, t)
            return
        cur = b
    draw_state(c, cur, t)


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


def type_chips(c, t, st):
    """Explica o Tipo de Movimentação ao lado do modal: Entrada soma ao estoque, Saída retira."""
    end = K["clk_salvar2"] - 0.1
    x0, y0, x1, y1 = ew("tipo30")
    m = ew("modal30")
    ax, ay = to_screen(st, m[2] + 22, (y0 + y1) / 2)
    items = [(K["chips"][0], "f_green", "+", "Entrada", "soma ao estoque", -40),
             (K["chips"][1], "b_out", "−", "Saída", "retira do estoque", 40)]
    for t0, cc, sym, title, sub_, dy in items:
        a = out3(prog(t, t0, t0 + 0.3)) * (1 - prog(t, end - 0.2, end))
        if a <= MIN_P:
            continue
        font(c, 25, bold=True)
        tw = adv(c, title)
        font(c, 23)
        w = tw + adv(c, "  " + sub_) + 92
        h = 62
        e = oback(prog(t, t0, t0 + 0.45), 1.6)
        c.save()
        c.translate(ax + 24 * (1 - out3(prog(t, t0, t0 + 0.4))), ay + dy)
        c.scale(e, e)
        c.push_group()
        shadow(c, 0, -h / 2, w, h, h / 2, 16, 0.3, 8)
        rrect(c, 0, -h / 2, w, h, h / 2)
        col(c, "white")
        c.fill()
        c.arc(32, 0, 20, 0, TAU)
        col(c, cc)
        c.fill()
        stroke_poly(c, [(24, 0), (40, 0)], "white", 3.6)
        if sym == "+":
            stroke_poly(c, [(32, -8), (32, 8)], "white", 3.6)
        font(c, 25, bold=True)
        text(c, title, 64, 9, cc)
        font(c, 23)
        text(c, "  " + sub_, 64 + tw, 9, "f_text")
        c.pop_group_to_source()
        c.paint_with_alpha(a)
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
    type_chips(c, t, st)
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
    topbar(c, t, SECS)
    for t0, t1, tag, title in CARDS:
        chapter(c, t, t0, t1, tag, title)


# ───────────────────────────── abertura e fechamento ─────────────────────────────
# recortes reais das telas, flutuando dos lados do título: (print, recorte, escala, legenda, x, y, giro)
DOCS = [(27, (320, 632, 1320, 960), 0.30, "Estoque", 300, 330, -0.06),
        (28, (630, 313, 1270, 629), 0.40, "Novo item", 270, 790, 0.05),
        (29, (300, 380, 900, 512), 0.52, "Movimentação", 1620, 330, 0.06),
        (30, (632, 316, 1272, 638), 0.40, "Entrada ou saída", 1650, 790, -0.05)]


def doc_card(c, n, r, k, label):
    w, h = (r[2] - r[0]) * k, (r[3] - r[1]) * k
    cw, ch = w + 28, h + 70
    shadow(c, -cw / 2, -ch / 2, cw, ch, 16, 20, 0.24, 12)
    rrect(c, -cw / 2, -ch / 2, cw, ch, 16)
    col(c, "white")
    c.fill()
    c.save()
    c.translate(-w / 2, -ch / 2 + 14)
    c.rectangle(0, 0, w, h)
    c.clip()
    c.scale(k, k)
    c.set_source_surface(SHOTS[n], -r[0], -r[1])
    c.get_source().set_filter(cairo.FILTER_GOOD)
    c.paint()
    c.restore()
    c.rectangle(-w / 2, -ch / 2 + 14, w, h)
    col(c, "line")
    c.set_line_width(1)
    c.stroke()
    c.arc(-w / 2 + 9, ch / 2 - 27, 6, 0, TAU)
    col(c, "f_orange")
    c.fill()
    font(c, 20, bold=True)
    text(c, label, -w / 2 + 24, ch / 2 - 20, "f_navy")


def toggle_icon(c, x, y):
    """Interruptor ligado, como os do sistema."""
    rrect(c, x - 22, y - 12, 44, 24, 12)
    col(c, "f_navy")
    c.fill()
    c.arc(x + 10, y, 8.5, 0, TAU)
    col(c, "white")
    c.fill()


LSI = 560 / 471
LSO = 780 / 471


def intro(c, t):
    bg_light(c, t)
    lx, ly = W / 2 - 471 * LSI / 2, 186
    glow(c, lx + 229 * LSI, ly + 66 * LSI, 260, "orange", 0.2 * out3(prog(t, 0.05, 0.6)) * (1 - prog(t, 0.9, 2.0)))
    festa_logo(c, lx, ly, LSI, cross=oback(prog(t, 0.05, 0.65), 1.6), word=out3(prog(t, 0.25, 0.8)),
               sub=out3(prog(t, 0.55, 0.95)))
    pill(c, W / 2, 494, "TUTORIAL", "orange", "f_orange", t, 0.7, size=24, align="c")
    head_lines(c, ["Como adicionar estoque"], W / 2, 652, 86, 0, "f_navy", t, 0.8, align="c")
    tq = WT(1, "adicionar")
    q = out3(prog(t, tq - 0.1, tq + 0.35))
    font(c, 46)
    text(c, "aos produtos do evento", W / 2, 732 + 16 * (1 - q), "f_sub", q, align="c")
    tl = WT(1, "ligado") - 0.1
    p = prog(t, tl, tl + 0.45)
    if p > MIN_P:
        label = "Controle de estoque ligado"
        font(c, 26, bold=True)
        w, h = adv(c, label) + 104, 64
        e = oback(p, 1.6)
        c.save()
        c.translate(W / 2, 846)
        c.scale(e, e)
        c.push_group()
        shadow(c, -w / 2, -h / 2, w, h, h / 2, 16, 0.2, 8)
        rrect(c, -w / 2, -h / 2, w, h, h / 2)
        col(c, "white")
        c.fill()
        toggle_icon(c, -w / 2 + 46, 0)
        text(c, label, -w / 2 + 84, 9, "f_navy")
        c.pop_group_to_source()
        c.paint_with_alpha(min(1.0, p * 2.2))
        c.restore()
    for k, (n, r, kk, label, x, y, rot) in enumerate(DOCS):
        p = prog(t, 1.0 + k * 0.12, 1.55 + k * 0.12)
        if p <= MIN_P:
            continue
        c.save()
        c.translate(x, y + 8 * math.sin(t * 1.3 + k * 1.3))
        e = oback(p, 1.5)
        c.scale(e, e)
        c.rotate(rot * (0.4 + 0.6 * out3(p)))
        c.push_group()
        doc_card(c, n, r, kk, label)
        c.pop_group_to_source()
        c.paint_with_alpha(min(1.0, p * 2))
        c.restore()


RECAP = [("1", "Detalhes  ›  Estoque  ›  Novo"), ("2", "Produto  ›  Nova Movimentação"),
         ("pm", "Entrada ou Saída")]


def outro(c, t):
    bg_light(c, t)
    s0 = K["outro"]
    lx, ly = W / 2 - 471 * LSO / 2, 188
    glow(c, lx + 229 * LSO, ly + 66 * LSO, 340, "orange", 0.22 * out3(prog(t, s0, s0 + 0.6)) * (1 - prog(t, s0 + 0.9, s0 + 2.3)))
    festa_logo(c, lx, ly, LSO, cross=oback(prog(t, s0 + 0.1, s0 + 0.75), 1.6), word=out3(prog(t, s0 + 0.3, s0 + 0.95)),
               sub=out3(prog(t, s0 + 0.65, s0 + 1.1)))
    shown = ["Pronto!", "Seu", "estoque", "sempre", "em", "dia."]
    falas = FALAS[5]["palavras"]
    items = [(s, M[5] + w["ini"], "f_orange" if k == 0 else ("f_navy" if k >= 3 else "f_text"), k == 0 or k >= 3)
             for k, (s, w) in enumerate(zip(shown, falas))]
    synced_words(c, items, W / 2, 660, 50, t)
    font(c, 22, bold=True)
    ws = [adv(c, s) + 88 for _, s in RECAP]
    gap = 26
    x = W / 2 - (sum(ws) + gap * (len(ws) - 1)) / 2
    tr = WT(6, "dia") + 0.2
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
            ix = -w / 2 + 34
            c.arc(ix, 0, 20, 0, TAU)
            col(c, "f_orange" if num == "pm" else "f_navy")
            c.fill()
            if num == "pm":  # mais em cima, menos embaixo
                stroke_poly(c, [(ix - 6, -5), (ix + 6, -5)], "white", 2.6)
                stroke_poly(c, [(ix, -11), (ix, 1)], "white", 2.6)
                stroke_poly(c, [(ix - 6, 7), (ix + 6, 7)], "white", 2.6)
            else:
                text(c, num, ix, 8, "white", align="c")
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
TP_MAX = -1.5  # teto de true peak da trilha (o AAC acrescenta alguns décimos)


def lowpass(x, fc=17000.0, width=2500.0):
    """Passa-baixa no domínio da frequência, com transição suave de fc a fc + width."""
    n = x.shape[-1]
    f = np.fft.rfftfreq(n, 1 / SR)
    g = smooth((fc + width - f) / width)
    return np.fft.irfft(np.fft.rfft(x, axis=-1) * g, n, axis=-1)


def true_peak(path):
    out = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", "ebur128=peak=true", "-f", "null",
                          "-"], capture_output=True, text=True, stdin=subprocess.DEVNULL).stderr
    return float(re.findall(r"Peak:\s+(-?[\d.]+|-inf) dBFS", out)[-1])


def synth_audio(vo_dir, out_wav):
    n = int(SR * DUR)
    tt = np.arange(n) / SR
    rng = np.random.default_rng(37)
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

    # ── música: 104 bpm, G – D – Em – C (a mesma base dos outros tutoriais do Cúria Festa)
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
    add(sfx, bell(79), 0.2, 0.1, -0.2)
    add(sfx, bell(86), 0.32, 0.05, 0.25)
    add(sfx, blip(83, 0.08), WT(1, "ligado") - 0.05, 0.05)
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
    for t0, t1, nd in TYPED:
        for i in range(nd):
            add(sfx, key_tick(), t0 + (t1 - t0) * (i + 0.5) / nd, 0.07, 0.15 * math.sin(i))
    for t0, d, kind, _, _ in EVENTS:
        if kind == "open":
            add(sfx, whoosh(0.5, 0.22, 300, 3500), t0 - 0.05, 0.1)
            add(sfx, blip(86, 0.07), t0 + 0.2, 0.04)
        elif kind == "scroll":
            add(sfx, whoosh(0.6, d * 0.5, 200, 2500), t0, 0.08)
            for i in range(5):  # "dentes" da roda do mouse
                add(sfx, key_tick(), t0 + 0.03 + i * d / 6, 0.05, -0.1)
    add(sfx, blip(88, 0.07), K["chips"][0] + 0.05, 0.05, 0.3)
    add(sfx, blip(81, 0.07), K["chips"][1] + 0.05, 0.05, 0.3)
    pr_ = random.Random(5)
    for t0_, t1_, tag, title, steps in SECS:
        for s, ts in steps:
            add(sfx, blip(pr_.choice([81, 83, 86]), 0.05), ts + 0.05, 0.025, 0.2)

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
    mix *= np.minimum(1, tt / 0.02) * (1 - smooth((tt - (DUR - 1.2)) / 1.2))
    # cliques, teclas e chimbal são ruído com muita energia perto de 24 kHz: isso cria picos entre as amostras
    # (true peak) que o AAC deixa passar de -1 dBTP; o passa-baixa remove essa faixa antes e depois do limitador
    mix = lowpass(mix)
    write_wav(out_wav, mix)
    lufs = loudness(out_wav)
    mix *= 10 ** ((-14.0 - lufs) / 20)
    if np.max(np.abs(mix)) > 0.8:
        kn, ceil = 0.68, 0.84
        a_ = np.abs(mix)
        mix = np.where(a_ > kn, np.sign(mix) * (kn + (ceil - kn) * np.tanh((a_ - kn) / (ceil - kn))), mix)
    mix = lowpass(mix)
    write_wav(out_wav, mix)
    tp = true_peak(out_wav)
    if tp > TP_MAX:
        mix *= 10 ** ((TP_MAX - tp) / 20)
        write_wav(out_wav, mix)
    print(f"true peak: {tp:.1f} → {true_peak(out_wav):.1f} dBTP")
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
    rng = np.random.default_rng(700 + k)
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
    ap.add_argument("--out", default=os.path.join(os.path.expanduser("~"), "Downloads",
                                                  "curia-festa-tutorial-estoque.mp4"))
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

        def fmt(v):
            return f"{v:.2f}" if isinstance(v, float) else "(" + ", ".join(fmt(x) for x in v) + ")"
        print(f"duração {DUR:.2f}s | página {PW}x{PH} | marcos:", ", ".join(f"{k}={fmt(v)}" for k, v in K.items()))
        return
    tmp = tempfile.mkdtemp(prefix="estoque_video_")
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
                    "-movflags", "+faststart", args.out], check=True, stdin=subprocess.DEVNULL)
    print("ok:", args.out)


if __name__ == "__main__":
    main()
