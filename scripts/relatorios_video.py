#!/usr/bin/env python3
"""Cúria Festa: tutorial (1920x1080 @ 60 fps) de como gerar os relatórios de recebimentos e de produtos.

Reaproveita os componentes de curia_video.py e festa_video.py. As prints vêm de --imagens (8.png e 18.png a 24.png,
na ordem do passo a passo; 15.png é o logo) e a narração de --vo, gerada com:
  python narracao.py --video relatorios --rate +8% --dir narracao_relatorios

Uso:
  python relatorios_video.py --imagens prints --vo narracao_relatorios [--out arquivo.mp4] [--workers 6]
  python relatorios_video.py --imagens prints --vo narracao_relatorios --stills 3,12.5 --dir PASTA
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

import curia_video as cv
import festa_video as fv
from curia_video import (PI, TAU, W, H, FPS, prog, lerp, out3, io3, bump, oback, P, col, hgrad, font, adv, text,
                         head_lines,
                         synced_words, pill, rrect, glow, shadow, ripple, cursor, licon, focus_box, spotlight, keyed_rect,
                         smooth, decode, write_wav, loudness, mf, norm, SR)
from festa_video import (MIN_P, S0, CHW, OV, keyed, to_screen, rect_screen, bg_navy, bg_light, festa_logo, logo_shine,
                         sweep, chapter, topbar)

LEAD = 0.7
GAPS = [1.1, 0.35, 0.95, 0.45, 0.6]
TAIL = 1.6
DUR = 30.0  # recalculado em load_assets: fim da última fala + TAIL
NF = int(round(FPS * DUR))

# ───────────────────────────── prints e elementos da interface ─────────────────────────────
SHOTS = {}
# deslocamento de cada print em relação à 8, medido por correlação (cabeçalho, barra lateral e barra do visualizador)
OFF = {8: (0, 0), 18: (-5, 2), 22: (-4, -1), 19: (2, 2), 20: (-5, -1), 21: (-6, 0), 23: (-4, -5), 24: (-10, -7)}
MX = max(-ox for ox, _ in OFF.values())
MY = max(-oy for _, oy in OFF.values())
PW = PH = 0  # área de página comum a todas as prints, calculada em load_assets

# retângulos medidos em cada print (coordenadas da própria print)
EL = {
    "relatorios8": (8, (14, 566, 190, 590)),
    "recb_menu": (18, (20, 503, 183, 542)), "prod_menu": (18, (20, 636, 183, 664)),
    "evento18": (18, (246, 294, 766, 331)), "datas18": (18, (246, 464, 1038, 501)),
    "hora_ini18": (18, (321, 473, 359, 491)), "hora_fim18": (18, (729, 473, 766, 491)),  # "00:00" e "23:59"
    "gerar18": (18, (1470, 464, 1854, 501)), "ph18": (18, (257, 303, 363, 321)),
    "x18": (18, (989, 379, 1004, 393)),  # o "×" de limpar a seleção, no campo Formas de Pagamento
    "viewer19": (19, (10, 11, 1889, 932)), "pdf19": (19, (20, 79, 1864, 921)),
    "tab19": (19, (535, 355, 1349, 670)), "canc20": (20, (528, 117, 1341, 441)),
    "resumo21": (21, (527, 343, 780, 663)), "totais21": (21, (527, 749, 780, 910)),
    "fechar21": (21, (1790, 21, 1870, 53)),
    "evento22": (22, (607, 291, 1495, 328)), "ini22": (22, (607, 366, 1039, 403)),
    "fim22": (22, (1063, 366, 1495, 403)), "gerar22": (22, (619, 441, 1483, 476)),
    "ph22": (22, (617, 300, 724, 318)),
    "tab23": (23, (530, 303, 1342, 653)), "cat23": (23, (874, 304, 997, 329)),
    "totais24": (24, (523, 356, 733, 497)),
    "baixar24": (24, (1498, 14, 1577, 46)), "imprimir24": (24, (1583, 14, 1676, 46)),
}
X_AT = {18: (716, 303), 22: (1445, 300)}  # onde o "×" aparece no campo Evento depois da escolha
# o select de evento do sistema mostra "evento - (paróquia) - ..." (ver o painel do evento, print 8)
LABEL = "Evento de Testes - (Paróquia Sagrado Coração de Jesus (Testes))"
DATE_PH = "dd/mm/aaaa --:--"
DATE_FONT, DATE_SIZE, DATE_TRACK = "Segoe UI", 12, 0.27  # como o navegador mostra o campo de data e hora
DATE_INI, DATE_FIM = "07/05/2026 15:07", "21/10/2026 15:07"  # o período impresso no relatório de produtos (23.png)

SBW, FOOT, DY = 190, 878, 114  # barra lateral: largura, início do rodapé fixo e quanto ela rola ao abrir Relatórios
SCROLL_D = 0.36  # duração de cada rolagem dentro do relatório
BLUR_TAPS = 25   # amostras do desfoque de movimento na rolagem (obturador de 180°)


def ease_scroll(x):
    """Rolagem com pico de velocidade menor que io3 (smoothstep): o desfoque fica curto e liso."""
    return x * x * (3 - 2 * x)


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
CAM, CUR, CLICKS, FOC, SECS, CARDS, EVENTS, TYPED, SCROLLS, HORAS, BANNERS = [], [], [], [], [], [], [], [], [], [], []


def WT(i, word, n=1):
    """Instante absoluto em que a n-ésima ocorrência de `word` é falada na fala i (1 a 6)."""
    k = 0
    for w in FALAS[i - 1]["palavras"]:
        if norm(w["palavra"]) == norm(word):
            k += 1
            if k == n:
                return M[i - 1] + w["ini"]
    raise KeyError(f"palavra '{word}' não encontrada na fala {i}")


def load_assets(img_dir, vo_dir):
    global DUR, NF, PW, PH
    for n in OFF:
        SHOTS[n] = cairo.ImageSurface.create_from_png(os.path.join(img_dir, f"{n}.png"))
    PW = min(s.get_width() - OFF[n][0] - MX for n, s in SHOTS.items())
    PH = min(s.get_height() - OFF[n][1] - MY for n, s in SHOTS.items())
    fv.init_visuals(img_dir)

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
    assert DUR <= 34, f"vídeo passaria de 34 s ({DUR:.2f}s)"
    build_timeline()


# ───────────────────────────── roteiro visual (tudo amarrado às palavras da narração) ─────────────────────────────
def build_timeline():
    K.clear()
    K["app"] = E[0] + 0.1
    K["card1"] = (K["app"] + 0.05, T[1] + 0.1)
    K["clk_rel"] = WT(2, "relatórios") + 0.2
    K["clk_recb"] = WT(2, "recebimentos")
    K["clk_evento"] = WT(2, "evento") - 0.2
    K["data18"] = WT(2, "data") - 0.1
    K["hora18"] = WT(2, "hora") - 0.05
    K["clk_gerar"] = WT(2, "gerar")
    K["scroll20"] = WT(3, "cancelados") - 0.4
    K["scroll21"] = WT(3, "resumo") - 0.3
    K["clk_fechar"] = E[2] + 0.45
    K["card2"] = (K["clk_fechar"] + 0.4, T[3] + 0.9)
    K["clk_prod_menu"] = WT(4, "produtos", 2)
    K["clk_evento2"] = WT(4, "evento") - 0.25
    K["clk_ini"] = WT(4, "informe") - 0.05
    # a data entra quando a narração diz "data" e a hora quando diz "hora"
    K["typ_ini"] = ((WT(4, "data") - 0.15, WT(4, "data") + 0.35), (WT(4, "hora") - 0.1, WT(4, "hora") + 0.25))
    K["clk_fim"] = WT(4, "sem")
    K["typ_fim"] = ((K["clk_fim"] + 0.08, K["clk_fim"] + 0.55), (K["clk_fim"] + 0.62, K["clk_fim"] + 0.97))
    K["aviso"] = (WT(4, "pois") - 0.1, E[3] - 0.2)
    K["clk_gerar2"] = E[3] - 0.05
    K["scroll24"] = WT(5, "totais") - 0.4
    K["outro"] = T[5] - 0.5

    EVENTS[:] = [
        (K["clk_rel"] + 0.08, 0.42, "sidebar", "dash", "menu"),
        (K["clk_recb"] + 0.08, 0.32, "page", "menu", "recb"),
        (K["clk_gerar"] + 0.06, 0.4, "open", "recb", "v19"),
        (K["scroll20"], SCROLL_D, "scroll", "v19", "v20"),
        (K["scroll21"], SCROLL_D, "scroll", "v20", "v21"),
        (K["clk_fechar"] + 0.1, 0.32, "close", "v21", "recb"),
        (K["clk_prod_menu"] + 0.08, 0.32, "page", "recb", "prod"),
        (K["clk_gerar2"] + 0.06, 0.4, "open", "prod", "v23"),
        (K["scroll24"], SCROLL_D, "scroll", "v23", "v24"),
    ]
    SCROLLS[:] = [K["scroll20"], K["scroll21"], K["scroll24"]]
    CAM[:] = [
        (0.0, OV, 0.0),
        (K["clk_rel"] - 0.12, (470, 500, 1.45), 0.75),
        (K["clk_recb"] + 0.75, (800, 400, 1.3), 0.55),
        (K["data18"] + 0.1, (640, 470, 1.7), 0.5),
        (K["clk_gerar"] - 0.12, (1180, 420, 1.3), 0.5),
        (WT(3, "recebimento") - 0.1, (930, 400, 1.75), 0.7),
        (K["scroll21"] + SCROLL_D + 0.45, (760, 600, 1.6), 0.45),
        (K["clk_fechar"] - 0.05, (1500, 330, 1.45), 0.5),
        (K["card2"][1] - 0.1, (470, 560, 1.45), 0.7),
        (K["clk_prod_menu"] + 0.75, (1000, 400, 1.25), 0.55),
        (K["clk_ini"] + 0.15, (1045, 430, 1.65), 0.5),
        (WT(5, "vendidos") - 0.1, (930, 470, 1.8), 0.7),
        (K["scroll24"] + SCROLL_D + 0.45, (850, 300, 1.75), 0.45),
        (WT(5, "baixar") - 0.1, (1420, 300, 1.45), 0.5),
    ]
    CUR[:] = [
        (T[1] - 0.3, (900, 700), 0.0),
        (K["clk_rel"] - 0.05, ec("relatorios8", 0.35), 0.55),
        (K["clk_recb"] - 0.05, ec("recb_menu", 0.5), 0.6),
        (K["clk_evento"] - 0.05, ec("evento18", 0.3), 0.6),
        (K["data18"] - 0.05, ec("datas18", 0.25), 0.45),
        (K["clk_gerar"] - 0.05, ec("gerar18"), 0.6),
        (WT(3, "recebimento") - 0.1, (1180, 620), 0.5),
        (K["clk_fechar"] - 0.05, ec("fechar21"), 0.5),
        (K["clk_prod_menu"] - 0.05, ec("prod_menu", 0.5), 0.8),
        (K["clk_evento2"] - 0.05, ec("evento22", 0.3), 0.55),
        (K["clk_ini"] - 0.05, ec("ini22", 0.3), 0.45),
        (K["clk_fim"] - 0.05, ec("fim22", 0.3), 0.5),
        (K["clk_gerar2"] - 0.05, ec("gerar22"), 0.55),
        (WT(5, "vendidos") - 0.1, (1180, 600), 0.5),
        (WT(5, "baixar") - 0.05, ec("baixar24", 0.6, 0.6), 0.5),
        (WT(5, "imprimir") - 0.05, ec("imprimir24", 0.6, 0.6), 0.35),
    ]
    for name, keys in (("câmera", CAM), ("cursor", CUR)):
        for (ta, _, _), (tb, _, mv) in zip(keys, keys[1:]):
            assert tb - mv >= ta - 1e-6, f"{name}: movimento que chega em {tb:.2f}s começa antes de {ta:.2f}s"
    CLICKS[:] = [K["clk_rel"], K["clk_recb"], K["clk_evento"], K["clk_gerar"], K["clk_fechar"], K["clk_prod_menu"],
                 K["clk_evento2"], K["clk_ini"], K["clk_fim"], K["clk_gerar2"]]
    FOC[:] = [
        (K["clk_rel"] - 0.4, K["clk_rel"] + 0.05, 0.3, [(K["clk_rel"] - 0.05, ew("relatorios8"))]),
        # depois do clique a barra lateral rola: o destaque some e reaparece no item do relatório
        (K["clk_recb"] - 0.5, K["clk_recb"] + 0.02, 0.3, [(K["clk_recb"] - 0.05, ew("recb_menu"))]),
        (K["clk_evento"] - 0.3, K["hora18"] + 0.05, 0.3,
         [(K["clk_evento"] - 0.05, ew("evento18")), (K["data18"] - 0.05, ew("datas18"))]),
        # na palavra "hora" o destaque passa para a hora de cada campo (HORAS) e depois vai para o Gerar
        (K["clk_gerar"] - 0.45, K["clk_gerar"] + 0.02, 0.3, [(K["clk_gerar"] - 0.05, ew("gerar18"))]),
        (WT(3, "recebimento") - 0.15, K["scroll20"] - 0.12, 0.3, [(WT(3, "recebimento") - 0.05, ew("tab19"))]),
        (K["scroll20"] + SCROLL_D + 0.15, K["scroll21"] - 0.12, 0.3, [(K["scroll20"] + SCROLL_D, ew("canc20"))]),
        (K["scroll21"] + SCROLL_D + 0.15, K["clk_fechar"] - 0.5, 0.3,
         [(K["scroll21"] + SCROLL_D, ew("resumo21")), (WT(3, "totais") - 0.05, ew("totais21"))]),
        (K["clk_fechar"] - 0.4, K["clk_fechar"] + 0.02, 0.3, [(K["clk_fechar"] - 0.05, ew("fechar21"))]),
        (K["clk_prod_menu"] - 0.5, K["clk_prod_menu"] + 0.02, 0.3, [(K["clk_prod_menu"] - 0.05, ew("prod_menu"))]),
        (K["clk_evento2"] - 0.3, K["clk_gerar2"] + 0.02, 0.25,
         [(K["clk_evento2"] - 0.05, ew("evento22")), (K["clk_ini"] - 0.05, ew("ini22")),
          (K["clk_fim"] - 0.05, ew("fim22")), (K["clk_gerar2"] - 0.05, ew("gerar22"))]),
        (WT(5, "vendidos") - 0.15, K["scroll24"] - 0.12, 0.3,
         [(WT(5, "vendidos") - 0.05, ew("tab23")), (WT(5, "categoria") - 0.05, ew("cat23"))]),
        (K["scroll24"] + SCROLL_D + 0.15, WT(5, "baixar") - 0.6, 0.3, [(K["scroll24"] + SCROLL_D, ew("totais24"))]),
        (WT(5, "baixar") - 0.2, K["outro"] - 0.25, 0.25,
         [(WT(5, "baixar") - 0.05, ew("baixar24")), (WT(5, "imprimir") - 0.05, ew("imprimir24"))]),
    ]
    CARDS[:] = [(K["card1"][0], K["card1"][1], "RELATÓRIO 1", "Recebimentos"),
                (K["card2"][0], K["card2"][1], "RELATÓRIO 2", "Produtos mais vendidos")]
    SECS[:] = [
        (K["card1"][1] - 0.15, K["card2"][0] + 0.1, "RELATÓRIO 1", "Recebimentos",
         [("Relatórios", K["clk_rel"]), ("Rel. de Recebimentos", K["clk_recb"]), ("Evento", K["clk_evento"]),
          ("Data e hora", K["data18"]), ("Gerar", K["clk_gerar"])]),
        (K["card2"][1] - 0.15, K["outro"], "RELATÓRIO 2", "Produtos",
         [("Relatórios", K["card2"][1] + 0.1), ("Rel. de Produtos", K["clk_prod_menu"]), ("Evento", K["clk_evento2"]),
          ("Data e hora", K["clk_ini"]), ("Gerar", K["clk_gerar2"])]),
    ]
    TYPED[:] = [(*K["typ_ini"][0], 8), (*K["typ_ini"][1], 4), (*K["typ_fim"][0], 8), (*K["typ_fim"][1], 4)]
    HORAS[:] = [
        (K["hora18"], K["clk_gerar"] - 0.45, ew("hora_ini18")),
        (K["hora18"] + 0.08, K["clk_gerar"] - 0.45, ew("hora_fim18")),
        (K["typ_ini"][1][0] - 0.05, K["clk_gerar2"] - 0.25, hora_rect("ini22", DATE_INI)),
        (K["typ_fim"][1][0] - 0.05, K["clk_gerar2"] - 0.25, hora_rect("fim22", DATE_FIM)),
    ]
    d18, i22, f22, g22 = ew("datas18"), ew("ini22"), ew("fim22"), ew("gerar22")
    BANNERS[:] = [
        (K["hora18"] + 0.05, K["clk_gerar"] - 0.1, ((d18[0] + d18[2]) / 2, d18[3] + 55), "clock",
         "Confira também a hora", None),
        # abaixo do rodapé da página ("© 2026 Desenvolvido por..."), para não cobri-lo
        (*K["aviso"], ((i22[0] + f22[2]) / 2, g22[3] + 122), "alert",
         "Informe também a hora", "Sem ela, alguns relatórios não são gerados."),
    ]


# ───────────────────────────── página (prints alinhadas, menus, campos e relatórios) ─────────────────────────────
def draw_shot(c, n):
    c.save()
    c.translate(-OFF[n][0] - MX, -OFF[n][1] - MY)
    c.set_source_surface(SHOTS[n], 0, 0)
    c.get_source().set_filter(cairo.FILTER_GOOD)
    c.paint()
    c.restore()


def paste(c, src, dst_n, dst_xy):
    """Copia o retângulo `src` (de EL) para a posição dst_xy da print dst_n."""
    s = ew(src)
    d = pr(dst_n, (*dst_xy, *dst_xy))
    c.save()
    c.translate(d[0] - s[0], d[1] - s[1])
    c.rectangle(s[0], s[1], s[2] - s[0], s[3] - s[1])
    c.clip()
    draw_shot(c, EL[src][0])
    c.restore()


def sidebar_menu(c):
    """Barra lateral com Relatórios aberto (print 18) sem relatório ativo: na 18 'Rel. de Recebimentos' está em
    negrito porque é a página aberta, então essa linha vem da 22, onde ela aparece normal."""
    draw_shot(c, 18)
    r = ew("recb_menu")
    c.save()
    c.rectangle(r[0], r[1] - 3, r[2] - r[0], r[3] - r[1] + 6)
    c.clip()
    col(c, "white")
    c.paint()
    draw_shot(c, 22)
    c.restore()


def clip_sidebar(c, y0=0, y1=None):
    c.rectangle(0, y0, SBW, (PH if y1 is None else y1) - y0)
    c.clip()


def state_menu(c):
    draw_shot(c, 8)
    c.save()
    clip_sidebar(c)
    col(c, "white")
    c.paint()
    sidebar_menu(c)
    c.restore()


def sidebar_scroll(c, e):
    """Relatórios se abre e a barra lateral rola para mostrar os itens; o rodapé (versão) fica parado."""
    draw_shot(c, 8)
    c.save()
    clip_sidebar(c)
    col(c, "white")
    c.paint()
    c.save()
    clip_sidebar(c, 0, FOOT)
    c.save()
    c.translate(0, -DY * e)
    draw_shot(c, 8)
    c.restore()
    c.push_group()
    c.translate(0, DY * (1 - e))
    sidebar_menu(c)
    c.pop_group_to_source()
    c.paint_with_alpha(e)
    c.restore()
    c.save()
    clip_sidebar(c, FOOT)
    c.push_group()
    sidebar_menu(c)
    c.pop_group_to_source()
    c.paint_with_alpha(e)
    c.restore()
    c.restore()


def select_value(c, field, ph, n, a):
    """Valor escolhido no select de evento: some o placeholder, entra o nome (fonte e cor do campo Formas de
    Pagamento) e o × de limpar."""
    if a <= MIN_P:
        return
    r, p = ew(field), ew(ph)
    c.push_group()
    c.rectangle(p[0], p[1], p[2] - p[0], p[3] - p[1])
    col(c, "white")
    c.fill()
    paste(c, "x18", n, X_AT[n])
    xg = pr(n, (*X_AT[n], *X_AT[n]))[0]
    c.select_font_face("Segoe UI", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    c.set_font_size(14)
    x0 = r[0] + 13
    s = LABEL
    if adv(c, s) > xg - 6 - x0:
        while adv(c, s + "…") > xg - 6 - x0:
            s = s[:-1]
        s = s.rstrip() + "…"
    text(c, s, x0, (r[1] + r[3]) / 2 + 4.5, "f_text")
    c.pop_group_to_source()
    c.paint_with_alpha(a)


def date_font(c):
    c.select_font_face(DATE_FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    c.set_font_size(DATE_SIZE)


def hora_rect(field, value):
    """Retângulo (em coordenadas de página) da hora digitada no campo, para destacá-la."""
    c = cairo.Context(cairo.ImageSurface(cairo.FORMAT_RGB24, 8, 8))
    date_font(c)
    r = ew(field)
    cy = (r[1] + r[3]) / 2
    x = r[0] + 11.3 + sum(adv(c, ch) + DATE_TRACK for ch in value[:11])
    w = sum(adv(c, ch) + DATE_TRACK for ch in value[11:]) - DATE_TRACK
    return x - 4, cy - 9, x + w + 4, cy + 9


def date_value(c, t, value, field, t_date, t_time):
    """Campo de data e hora sendo digitado: cada dígito ocupa o lugar do placeholder (dd/mm/aaaa --:--);
    os 8 dígitos da data entram em t_date e os 4 da hora em t_time."""
    if t < t_date[0]:
        return
    k = int(8 * prog(t, *t_date) + 1e-6) + int(4 * prog(t, *t_time) + 1e-6)
    shown, i = [], 0
    for ch, ph in zip(value, DATE_PH):
        if ch.isdigit():
            shown.append(ch if i < k else ph)
            i += 1
        else:
            shown.append(ch)
    r = ew(field)
    cy = (r[1] + r[3]) / 2
    c.rectangle(r[0] + 8, cy - 10, 108, 19)
    col(c, "white")
    c.fill()
    date_font(c)
    text(c, "".join(shown), r[0] + 11.3, cy + 3.5, "#8898AA", track=DATE_TRACK)


def draw_state(c, s, t):
    if s == "dash":
        draw_shot(c, 8)
    elif s == "menu":
        state_menu(c)
    elif s == "recb":
        draw_shot(c, 18)
        select_value(c, "evento18", "ph18", 18, prog(t, K["clk_evento"] + 0.06, K["clk_evento"] + 0.2))
    elif s == "prod":
        draw_shot(c, 22)
        select_value(c, "evento22", "ph22", 22, prog(t, K["clk_evento2"] + 0.06, K["clk_evento2"] + 0.2))
        date_value(c, t, DATE_INI, "ini22", *K["typ_ini"])
        date_value(c, t, DATE_FIM, "fim22", *K["typ_fim"])
    else:
        draw_shot(c, int(s[1:]))


def draw_viewer(c, base, viewer, p, t):
    """Abre o visualizador de relatório sobre a página: o fundo escurece e o painel cresce."""
    draw_state(c, base, t)
    if p <= 0:
        return
    c.rectangle(0, 0, PW, PH)
    c.set_source_rgba(0, 0, 0, 0.4 * p)
    c.fill()
    m = ew("viewer19")
    cx, cy = (m[0] + m[2]) / 2, (m[1] + m[3]) / 2
    k = lerp(0.96, 1.0, out3(p))
    c.save()
    c.translate(cx, cy)
    c.scale(k, k)
    c.translate(-cx, -cy)
    c.rectangle(m[0], m[1], m[2] - m[0], m[3] - m[1])
    c.clip()
    c.push_group()
    draw_state(c, viewer, t)
    c.pop_group_to_source()
    c.paint_with_alpha(min(1.0, p * 1.6))
    c.restore()


def pdf_strip(c, a, b, e, t):
    """Área do PDF no meio da rolagem: a página atual sobe e a próxima vem logo abaixo, como uma faixa contínua."""
    r = ew("pdf19")
    hgt = r[3] - r[1]
    col(c, "#282828")
    c.paint()
    for s, dy in ((a, -hgt * e), (b, hgt * (1 - e))):
        c.save()
        c.translate(0, dy)
        c.rectangle(r[0], r[1], r[2] - r[0], r[3] - r[1])
        c.clip()
        draw_state(c, s, t)
        c.restore()


def scroll_viewer(c, a, b, t0, d, t):
    """Rolagem dentro do relatório: o cabeçalho fica parado e as páginas passam, com desfoque de movimento."""
    e = ease_scroll(prog(t, t0, t0 + d))
    draw_state(c, a, t)
    c.push_group()
    draw_state(c, b, t)
    c.pop_group_to_source()
    c.paint_with_alpha(e)
    r = ew("pdf19")
    c.save()
    c.rectangle(r[0], r[1], r[2] - r[0], r[3] - r[1])
    c.clip()
    c.push_group()
    c.set_operator(cairo.OPERATOR_ADD)
    for i in range(BLUR_TAPS):
        dt = (i / (BLUR_TAPS - 1) - 0.5) / (2 * FPS)
        c.push_group()
        pdf_strip(c, a, b, ease_scroll(prog(t + dt, t0, t0 + d)), t)
        c.pop_group_to_source()
        c.paint_with_alpha(1 / BLUR_TAPS)
    c.pop_group_to_source()
    c.paint()
    c.restore()


def page_layer(c, t):
    cur = "dash"
    for t0, d, kind, a, b in EVENTS:
        if t < t0:
            break
        if t < t0 + d:
            p = io3((t - t0) / d)
            if kind == "sidebar":
                sidebar_scroll(c, p)
            elif kind == "page":
                draw_state(c, a, t)
                c.push_group()
                draw_state(c, b, t)
                c.pop_group_to_source()
                c.paint_with_alpha(p)
            elif kind == "open":
                draw_viewer(c, a, b, p, t)
            elif kind == "close":
                draw_viewer(c, b, a, 1 - p, t)
            else:
                scroll_viewer(c, a, b, t0, d, t)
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


def clock_icon(c, x, y, r, color, lw):
    c.save()
    c.translate(x, y)
    c.arc(0, 0, r, 0, TAU)
    col(c, color)
    c.set_line_width(lw)
    c.stroke()
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.move_to(0, 0)
    c.line_to(0, -r * 0.6)
    c.move_to(0, 0)
    c.line_to(r * 0.45, r * 0.2)
    c.stroke()
    c.restore()


def banner(c, t, st, t0, t1, anchor, icon, title, sub_):
    """Aviso laranja preso a um ponto da página (o tamanho na tela não depende do zoom)."""
    a = out3(prog(t, t0, t0 + 0.3)) * (1 - prog(t, t1 - 0.2, t1))
    if a <= MIN_P:
        return
    x, y = to_screen(st, *anchor)
    font(c, 26, bold=True)
    tw = adv(c, title)
    if sub_:
        font(c, 21)
        tw = max(tw, adv(c, sub_))
    w, h = tw + 110, 96 if sub_ else 66
    rad = 28 if sub_ else h / 2
    e = oback(prog(t, t0, t0 + 0.45), 1.6)
    if icon == "alert":  # pulso leve enquanto o aviso está na tela
        e *= 1 + 0.018 * math.sin(TAU * 1.4 * max(0.0, t - t0 - 0.45))
    c.save()
    c.translate(x, y)
    c.scale(e, e)
    c.push_group()
    shadow(c, -w / 2, -h / 2, w, h, rad, 16, 0.35, 10)
    rrect(c, -w / 2, -h / 2, w, h, rad)
    c.set_source(hgrad(-w / 2, w / 2, "f_orange", "orange"))
    c.fill()
    ix = -w / 2 + 46
    c.arc(ix, 0, 23, 0, TAU)
    col(c, "white")
    c.fill()
    if icon == "clock":
        clock_icon(c, ix, 0, 12, "f_orange", 3)
    else:
        font(c, 30, bold=True)
        text(c, "!", ix, 11, "f_orange", align="c")
    tx = -w / 2 + 84
    font(c, 26, bold=True)
    if sub_:
        text(c, title, tx, -7, "white")
        font(c, 21)
        text(c, sub_, tx, 25, "white", 0.95)
    else:
        text(c, title, tx, 9, "white")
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
    for t0, t1, r in HORAS:
        a = out3(prog(t, t0 - 0.1, t0 + 0.15)) * (1 - prog(t, t1, t1 + 0.12))
        if a > 0:
            focus_box(c, rect_screen(st, r), a, "orange", 3, 6)
    for t0, t1, anchor, icon, title, sub_ in BANNERS:
        banner(c, t, st, t0, t1, anchor, icon, title, sub_)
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
# recortes reais dos relatórios, flutuando dos lados do título: (print, recorte, escala, legenda, x, y, giro)
DOCS = [(19, (493, 81, 1391, 430), 0.30, "Recebimentos", 300, 330, -0.06),
        (20, (528, 117, 1341, 441), 0.33, "Cancelados", 270, 790, 0.05),
        (23, (487, 74, 1385, 430), 0.30, "Mais vendidos", 1620, 330, 0.06),
        (24, (523, 356, 733, 497), 1.25, "Totais", 1650, 790, -0.05)]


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


LSI = 560 / 471
LSO = 780 / 471


def intro(c, t):
    bg_light(c, t)
    lx, ly = W / 2 - 471 * LSI / 2, 186
    glow(c, lx + 229 * LSI, ly + 66 * LSI, 260, "orange", 0.2 * out3(prog(t, 0.05, 0.6)) * (1 - prog(t, 0.9, 2.0)))
    festa_logo(c, lx, ly, LSI, cross=oback(prog(t, 0.05, 0.65), 1.6), word=out3(prog(t, 0.25, 0.8)),
               sub=out3(prog(t, 0.55, 0.95)))
    pill(c, W / 2, 494, "TUTORIAL", "orange", "f_orange", t, 0.7, size=24, align="c")
    head_lines(c, ["Como gerar relatórios"], W / 2, 652, 86, 0, "f_navy", t, 0.8, align="c")
    tq = WT(1, "relatórios")
    q = out3(prog(t, tq - 0.1, tq + 0.35))
    font(c, 46)
    text(c, "de recebimentos e de produtos", W / 2, 732 + 16 * (1 - q), "f_sub", q, align="c")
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


RECAP = [("1", "Relatórios  ›  Rel. de Recebimentos"), ("2", "Relatórios  ›  Rel. de Produtos"),
         ("clock", "Período com data e hora"), ("printer", "Baixar ou imprimir")]


def outro(c, t):
    bg_light(c, t)
    s0 = K["outro"]
    lx, ly = W / 2 - 471 * LSO / 2, 188
    glow(c, lx + 229 * LSO, ly + 66 * LSO, 340, "orange", 0.22 * out3(prog(t, s0, s0 + 0.6)) * (1 - prog(t, s0 + 0.9, s0 + 2.3)))
    festa_logo(c, lx, ly, LSO, cross=oback(prog(t, s0 + 0.1, s0 + 0.75), 1.6), word=out3(prog(t, s0 + 0.3, s0 + 0.95)),
               sub=out3(prog(t, s0 + 0.65, s0 + 1.1)))
    shown = ["Pronto!", "Seus", "relatórios", "em", "poucos", "cliques."]
    falas = FALAS[5]["palavras"]
    items = [(s, M[5] + w["ini"], "f_orange" if k == 0 else ("f_navy" if k >= 4 else "f_text"), k == 0 or k >= 4)
             for k, (s, w) in enumerate(zip(shown, falas))]
    synced_words(c, items, W / 2, 660, 50, t)
    font(c, 22, bold=True)
    ws = [adv(c, s) + 88 for _, s in RECAP]
    gap = 26
    x = W / 2 - (sum(ws) + gap * (len(ws) - 1)) / 2
    tr = WT(6, "cliques") + 0.2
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
            col(c, "f_orange" if num in ("printer", "clock") else "f_navy")
            c.fill()
            if num == "printer":
                licon(c, "printer", -w / 2 + 34, 0, "white", 2.4)
            elif num == "clock":
                clock_icon(c, -w / 2 + 34, 0, 10, "white", 2.4)
            else:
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
    rng = np.random.default_rng(31)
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

    # ── música: 104 bpm, G – D – Em – C (a mesma base do tutorial de produtos)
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
    for t0, _, _, icon, _, _ in BANNERS:
        add(sfx, blip(88 if icon == "alert" else 83, 0.08), t0 + 0.05, 0.05)
    for t0, _, kind, _, _ in EVENTS:
        if kind == "open":
            add(sfx, whoosh(0.5, 0.22, 300, 3500), t0 - 0.05, 0.1)
            add(sfx, blip(86, 0.07), t0 + 0.2, 0.04)
    for ts in SCROLLS:
        add(sfx, whoosh(0.45, SCROLL_D * 0.5, 200, 2500), ts, 0.08)
        for i in range(4):  # "dentes" da roda do mouse
            add(sfx, key_tick(), ts + 0.03 + i * SCROLL_D / 5, 0.05, -0.1)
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
    rng = np.random.default_rng(500 + k)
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
                                                  "curia-festa-tutorial-relatorios.mp4"))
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
    tmp = tempfile.mkdtemp(prefix="relatorios_video_")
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
