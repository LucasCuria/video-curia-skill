#!/usr/bin/env python3
"""Cúria Online: apresentação curta (1920x1080 @ 60 fps) com as telas reais do sistema, versão 2.0.

Abertura e encerramento: o notebook (32.png, de 32.webp) com o painel novo (31.png, de 31.webp) na tela, em alta
resolução. Nas seções, a tela do notebook mostra as telas reais, trocando de tela como um app: primeiro os assuntos
pastorais (um mosaico com Batismo, Eucaristia, Crisma e Matrimônio que se abre no Matrimônio; Catequese, Chancelaria,
Patrimonial e LGPD: prints 36 a 42 e 35) e no fim o financeiro (Dízimo e Financeiro: 34 e 33).
Como na primeira apresentação, cada função principal citada na narração ganha um destaque que desliza até o botão, a
aba ou o cartão dela, com o resto da tela escurecido, e uma etiqueta na coluna de texto.
Dados pessoais das prints viram dados fictícios (anonimizar.py) e o usuário do painel vira genérico. Logo, selo de
versão, etiquetas, música e efeitos seguem a primeira apresentação (curia_video.py). Narração (ver narracao.py):
  online5: falas 1, 2, 7 e 8 da online4 e as 3 a 6 geradas com --so 3,4,5,6

Uso:
  python apresentacao_video.py --imagens prints --vo narracao_online5 [--out arquivo.mp4] [--workers 6]
  python apresentacao_video.py --imagens prints --vo narracao_online5 --stills 3,12.5 --dir PASTA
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

import anonimizar
import curia_video as cv
from curia_video import (PI, TAU, W, H, FPS, clamp, prog, lerp, out3, in3, io3, bump, oback, P, col, font, adv, text,
                         head_lines, synced_words, pill, rrect, stroke_poly, check, shadow, make_dots, licon, focus_box,
                         spotlight, ripple, sweep, smooth, decode, write_wav, loudness, mf, norm, SR, build_logo, logo,
                         logo_shine, version_pill, big_arch, _view)
from curia_video import cursor as mouse
from festa_video import MIN_P, keyed

LEAD = 0.6
GAPS = [0.6, 0.45, 0.45, 0.45, 0.45, 0.9, 0.6, 0.65]  # a pausa de 0,9 s é a virada do pastoral para o financeiro
TAIL = 1.5
DUR = 25.0  # recalculado em load_assets: fim da última fala + TAIL
NF = int(round(FPS * DUR))
VERSION = ("2", ".0")

# ───────────────────────────── notebook e telas ─────────────────────────────
LAP = DASH = None
SCR = (234.8, 99.9, 1762.2, 1053.1)  # tela dentro do notebook (coordenadas da 32)
SCR_W, SCR_H = SCR[2] - SCR[0], SCR[3] - SCR[1]
SCX, SCY = (SCR[0] + SCR[2]) / 2, (SCR[1] + SCR[3]) / 2
DK = 0.765                           # escala painel -> tela do notebook (encaixe medido: correlação 0,989)
DW, DH = 2000, 1252                  # tamanho do painel (31)
PAGES = {}                           # "dash" (painel) e as prints 33..42: superfície, tamanho e escala base

# poses do notebook na tela do vídeo: (x, y, escala) da imagem 32
HERO = (460, 448, 0.50)     # centralizado, abaixo do logo
RIGHT = (600, 105, 0.70)    # à direita, com o texto do lado esquerdo
HIDDEN = (HERO[0], HERO[1] + 760, HERO[2])

# vistas: (centro x, centro y, zoom) na página; zoom 1 = largura da página na largura da tela (no painel, o encaixe
# medido na imagem do notebook). As prints são mais largas que a tela (2,25 x 1,6), então o zoom fica >= 1,4
V_FULL = (1000, 624.2, 1.0)    # painel inteiro
V39 = (500, 296, 2.0)          # Matrimônio: título, abas, subabas e o topo da tabela
V40 = (542, 338.2, 1.75)       # Catequese: abas, subabas, filtros e a tabela até o nome da mãe
V41 = (593.5, 370.4, 1.6)      # Chancelaria: abas, subabas, filtros e a tabela até a descrição
V42 = (948, 442.2, 1.34)       # Patrimonial: os três cartões inteiros, encostado no topo (página estendida: EXTEND)
V35 = (648, 394, 1.5)          # LGPD: menu até Patrimonial, título, subabas, filtros e tabela
V34 = (970, 408, 1.45)         # Dízimo: menu do topo, título, lançamento e histórico
V33 = (574.5, 358.6, 1.65)     # Financeiro: menu do topo, pesquisa e os botões de Nova Saída a NF
# páginas estendidas para baixo repetindo uma linha limpa: (última linha limpa, linhas a mais). No Patrimonial a tela
# mostra mais altura do que a print tem, para caberem os três cartões na largura; a linha repetida é o interior branco
# do cartão de baixo (as últimas linhas da print têm um pedaço de outro elemento no canto direito)
EXTEND = {42: (841, 60)}

MOS = (36, 37, 38, 39)         # mosaico: Batismo, Eucaristia, Crisma e Matrimônio
MPAD, MGAP, MRAD = 20, 18, 12
QW = (SCR_W - 2 * MPAD - MGAP) / 2
QH = (SCR_H - 2 * MPAD - MGAP) / 2
MOS_BG = "#E4EAF3"
PUSH_D = 0.4                   # duração da troca de tela

# funções principais destacadas (coordenadas das prints, medidas pela cor dos botões)
TAB_REG, TAB_PREP, TAB_AG = (202, 51, 316, 96), (324, 51, 449, 96), (457, 51, 592, 96)  # 39: abas do Matrimônio
SUB_CERT = (270, 112, 460, 152)                                                        # 39: subaba Certidão
ROWS40 = [(429, 476), (476, 523), (523, 570), (570, 617)]                             # 40: linhas das inscrições
TABLE40 = (246, 429, 1060, 617)                                                        # ... a parte que cabe na tela
SUB40 = {"grupos": (282, 112, 386, 158), "export": (392, 112, 605, 158)}  # 40: subabas Grupos e Exportar p/ Sacramento
ROW41 = {"licencas": (755, 433, 1192, 506), "dispensas": (755, 506, 1192, 563),
         "nomeacoes": (755, 636, 1192, 709), "provisoes": (755, 766, 1192, 823)}       # 41: tipo e descrição do pedido
BADGE41 = (502, 456, 742, 484)                                                         # 41: "Aguardando Resposta Curia"
CARD42 = {"imoveis": (268, 215, 709, 375), "lotes": (727, 215, 1168, 375), "edif": (1186, 214, 1628, 374)}
CARD42_COL = {"imoveis": "#4D65A0", "lotes": "#6EB3DC", "edif": "#7FB949"}           # bordas coloridas dos cartões
SUB35_CONSENT = (18, 110, 198, 155)                                                    # 35: subaba Consentimentos
TERMO35 = (372, 478, 590, 536)                                                         # 35: termo assinado do titular
NAV34_DIZ = (648, 4, 754, 41)                                                          # 34: item Dízimo do menu do topo
NAV33_FIN = (760, 4, 887, 41)                                                          # 33: item Financeiro
BTN_ES = (67, 444, 377, 481)                                                           # 33: Nova Saída e Nova Entrada

# menus abertos (prints 44 e 46): painel e linhas que separam os itens, em coordenadas da print; o cartão sai do item
# do menu do topo e flutua na frente do notebook em place = (centro x, centro y, escala)
MENU_SRC = {44: dict(panel=(12, 68, 258, 577), place=(1300, 560, 1.35),
                     seps=(68, 107, 146, 185, 224, 263, 304, 343, 382, 421, 460, 499, 538, 577)),
            46: dict(panel=(24, 45, 284, 865), place=(1340, 540, 1.02), seps=tuple(45 + 39 * k for k in range(22)))}
DIZ_ITEM = {"dizimistas": 0, "pay": 1, "receb": 2, "relat": 4, "carta": 9, "carne": 10}   # itens do menu Dízimo
FIN_ITEM = {"contas": 4, "relat": 10, "concil": 12, "notas": 13}                         # itens do menu Financeiro
MENU_IMG = {}


def quad_rect(k):
    col_, row = k % 2, k // 2
    x = SCR[0] + MPAD + col_ * (QW + MGAP)
    y = SCR[1] + MPAD + row * (QH + MGAP)
    return x, y, x + QW, y + QH


def icon_sq(i):
    x0 = 35 + 194.8 * i + 47
    return x0, 188, x0 + 86, 274


FALAS, T, M, E = [], [], [], []
K = {}
POSE, SEG, POPS, SECTIONS = [], [], [], []
TRACKS, BUMPS, MENUS, ROWFX, CUR_WIN = [], [], [], [], []
VIEWS = {}


def WT(i, word, n=1):
    """Instante absoluto em que a n-ésima ocorrência de `word` é falada na fala i (1 a 8)."""
    k = 0
    for w in FALAS[i - 1]["palavras"]:
        if norm(w["palavra"]) == norm(word):
            k += 1
            if k == n:
                return M[i - 1] + w["ini"]
    raise KeyError(f"palavra '{word}' não encontrada na fala {i}")


def generic_user(dash):
    """Troca "Rodrigo Sanchez / PARÓQUIA NOSSA SEN..." e o "R" do avatar por um usuário genérico."""
    A = _view(dash)

    def fill_rows(x0, x1, y0, y1, xl, xr):
        for y in range(y0, y1):
            cl, cr = A[y, xl, :3].astype(float), A[y, xr, :3].astype(float)
            k = (np.arange(x0, x1) - xl) / (xr - xl)
            A[y, x0:x1, :3] = np.clip(cl[None] * (1 - k[:, None]) + cr[None] * k[:, None] + 0.5, 0, 255).astype(np.uint8)

    dash.flush()
    fill_rows(1749, 1936, 15, 57, 1747, 1937)   # nome e paróquia
    fill_rows(1704, 1732, 24, 50, 1702, 1733)   # letra do avatar (acima do ponto verde)
    dash.mark_dirty()
    c = cairo.Context(dash)

    def ctext(s, cx, base, size, color, weight, fam="Segoe UI", track=0.0):
        c.select_font_face(fam, cairo.FONT_SLANT_NORMAL, weight)
        c.set_font_size(size)
        w = sum(adv(c, ch) for ch in s) + track * (len(s) - 1)
        x = cx - w / 2
        col(c, color)
        for ch in s:
            c.move_to(x, base)
            c.show_text(ch)
            x += adv(c, ch) + track
        c.new_path()

    ctext("Usuário", 1848, 33, 18, "#EAF2FB", cairo.FONT_WEIGHT_BOLD)
    ctext("SUA PARÓQUIA", 1842, 51.5, 13.5, "#98A8C1", cairo.FONT_WEIGHT_NORMAL, "Segoe UI Semibold", 0.25)
    ctext("U", 1717, 44.5, 21, "#2F4D65", cairo.FONT_WEIGHT_BOLD)


def load_page(img_dir, n):
    surf = anonimizar.load_rgb(os.path.join(img_dir, f"{n}.png"))
    fix = {39: anonimizar.anonymize_39, 35: anonimizar.anonymize_35, 40: anonimizar.anonymize_40,
           41: anonimizar.anonymize_41, 42: anonimizar.limpar_42}.get(n)
    if fix:
        fix(surf)
    w, h = surf.get_width(), surf.get_height()
    if n in EXTEND:
        y_ok, extra = EXTEND[n]
        big = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h + extra)
        src, dst = _view(surf), _view(big)
        dst[:y_ok + 1] = src[:y_ok + 1]
        dst[y_ok + 1:] = src[y_ok]
        big.mark_dirty()
        surf, h = big, h + extra
    return dict(surf=surf, w=w, h=h, bs=SCR_W / w)


def load_assets(img_dir, vo_dir):
    global LAP, DASH, DUR, NF
    LAP = cairo.ImageSurface.create_from_png(os.path.join(img_dir, "32.png"))
    src = cairo.ImageSurface.create_from_png(os.path.join(img_dir, "31.png"))
    DASH = cairo.ImageSurface(cairo.FORMAT_RGB24, DW, DH)
    c = cairo.Context(DASH)
    col(c, "white")
    c.paint()
    c.set_source_surface(src, 0, 0)
    c.paint()
    generic_user(DASH)
    PAGES["dash"] = dict(surf=DASH, w=DW, h=DH, bs=DK)
    for n in (33, 34, 35, 36, 37, 38, 39, 40, 41, 42):
        PAGES[n] = load_page(img_dir, n)
    for n, m in MENU_SRC.items():  # só o painel do menu aberto
        s = anonimizar.load_rgb(os.path.join(img_dir, f"{n}.png"))
        if n == 46:
            anonimizar.limpar_46(s)
        x0, y0, x1, y1 = m["panel"]
        MENU_IMG[n] = cairo.ImageSurface(cairo.FORMAT_RGB24, x1 - x0, y1 - y0)
        c = cairo.Context(MENU_IMG[n])
        c.set_source_surface(s, -x0, -y0)
        c.paint()

    # visual da primeira apresentação: logo, fundo claro com pontos
    cv.LOGO = build_logo(os.path.join(img_dir, "5.png"))
    cv.GRAD_LIGHT = cairo.RadialGradient(W * 0.5, H * 0.38, 60, W * 0.5, H * 0.38, 1300)
    cv.GRAD_LIGHT.add_color_stop_rgb(0, *P["bg_hi"])
    cv.GRAD_LIGHT.add_color_stop_rgb(1, *P["bg_lo"])
    cv.DOT_MASK = cairo.RadialGradient(W / 2, H / 2, 150, W / 2, H / 2, 1150)
    cv.DOT_MASK.add_color_stop_rgba(0, 0, 0, 0, 0.2)
    cv.DOT_MASK.add_color_stop_rgba(1, 0, 0, 0, 1)
    cv.DOTS_LIGHT = make_dots("navy", 0.10)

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
    assert [norm(w["palavra"]) for w in FALAS[0]["palavras"][:6]] == ["cúria", "online", "versão", "dois", "ponto",
                                                                     "zero"]
    assert [norm(w["palavra"]) for w in FALAS[0]["palavras"][6:]] == ["a", "gestão", "completa", "da", "sua",
                                                                     "paróquia"]
    assert len(FALAS) == len(GAPS) + 1 == 9, "a narração tem de ter as 9 falas da online6"
    assert [norm(w["palavra"]) for w in FALAS[-1]["palavras"][2:]] == ["tecnologia", "a", "serviço", "da", "sua",
                                                                     "paróquia"]
    build_timeline()


# ───────────────────────────── roteiro (amarrado às palavras da narração) ─────────────────────────────
def clamp_view(pid, view):
    """A vista como view_tf a usa (o centro preso para a tela não sair da página)."""
    pg = PAGES[pid]
    cx, cy, z = view
    a = pg["bs"] * z
    hw, hh = SCR_W / 2 / a, SCR_H / 2 / a
    return clamp(cx, hw, pg["w"] - hw), clamp(cy, hh, pg["h"] - hh), z


def follow_cam(pid, overview, t_ready, shots, back=None):
    """Câmera que acompanha os destaques, como nos tutoriais do Cúria Festa: shots = [(instante, (cx, cy, zoom))]. Cada
    movimento termina logo depois do destaque (a câmera vai atrás) e só começa quando o anterior terminou; back é o
    instante em que ela volta à vista geral."""
    keys = [(0.0, clamp_view(pid, overview), 0.0)]
    prev = t_ready
    for tk, v in shots:
        arrive = tk + 0.12
        keys.append((arrive, clamp_view(pid, v), min(0.5, arrive - prev)))
        prev = arrive
    if back is not None:
        keys.append((back, clamp_view(pid, overview), min(0.45, back - prev)))
    return keys


def build_timeline():
    K.clear()
    K["logo_up"] = WT(1, "zero") - 0.05
    K["rise"] = K["logo_up"] + 0.05
    K["to_right"] = E[0] + 0.05
    K["to_hero"] = E[7] + 0.05
    K["mos_in"] = K["to_right"] + 0.2
    K["expand"] = WT(2, "matrimônio") + 0.15
    # assuntos pastorais primeiro: cada tela entra logo depois da fala anterior
    for i, pid in enumerate((40, 41, 42, 35), start=1):
        K[f"push{pid}"] = E[i] + 0.05
    # virada para o financeiro: faixas cruzam o quadro no meio da pausa e a troca de tela acontece debaixo delas
    K["sweep"] = (E[5] + T[6]) / 2
    K["push34"] = K["sweep"] - PUSH_D / 2
    K["push33"] = E[6] + 0.2
    K["push_dash"] = K["to_hero"]
    # menus do topo: o cursor clica no item, o menu abre como um cartão e fecha antes da troca de tela
    K["nav_diz"] = WT(7, "dízimo") - 0.05
    K["nav_fin"] = WT(8, "saídas") + 0.1
    POSE[:] = [(0.0, HIDDEN, 0.0), (K["rise"] + 0.8, HERO, 0.8), (K["to_right"] + 0.8, RIGHT, 0.8),
               (K["to_hero"] + 0.9, HERO, 0.9)]
    pushes = [("push40", 39, 40), ("push41", 40, 41), ("push42", 41, 42), ("push35", 42, 35), ("push34", 35, 34),
              ("push33", 34, 33), ("push_dash", 33, "dash")]
    SEG[:] = [(K["mos_in"], K["mos_in"] + 0.85, "mosaic_in", None),
              (K["expand"], K["expand"] + 0.5, "expand", 3)]
    SEG.extend((K[k], K[k] + PUSH_D, "push", (a, b)) for k, a, b in pushes)
    for (a0, a1, ka, _), (b0, _, kb, _) in zip(SEG, SEG[1:]):
        assert a1 <= b0, f"troca de tela '{kb}' em {b0:.2f}s começa antes de '{ka}' terminar ({a1:.2f}s)"
    ready = {b: K[k] + PUSH_D for k, _, b in pushes}  # quando cada tela termina de entrar

    VIEWS.clear()
    VIEWS.update({
        "dash": [(0.0, V_FULL, 0.0)],
        39: follow_cam(39, V39, K["expand"] + 0.5, [
            (WT(2, "registro"), (259, 73, 2.3)), (WT(2, "preparação"), (386, 73, 2.3)),
            (WT(2, "agendamento"), (524, 73, 2.3)), (WT(2, "certidões"), (365, 132, 2.3))]),
        40: follow_cam(40, V40, ready[40], [
            (WT(3, "inscrições"), (653, 523, 2.0)), (WT(3, "grupos"), (334, 135, 2.15)),
            (WT(3, "exportação"), (499, 135, 2.15))]),
        # na Chancelaria a câmera não passa de x≈1290: a coluna "Atualização" (data vazia: 31/12/1969) fica fora
        41: follow_cam(41, V41, ready[41], [
            (WT(4, "licenças"), (760, 470, 1.85)), (WT(4, "dispensas"), (760, 535, 1.85)),
            (WT(4, "nomeações"), (760, 673, 1.85)), (WT(4, "provisões"), (760, 795, 1.85)),
            (WT(4, "acompanhando"), (622, 470, 2.2))]),
        42: follow_cam(42, V42, ready[42], [
            (WT(5, "imóveis"), (488, 295, 1.75)), (WT(5, "lotes"), (948, 295, 1.75)),
            (WT(5, "edificações"), (1407, 295, 1.75))]),
        35: follow_cam(35, V35, ready[35], [(WT(6, "lgpd"), (108, 132, 2.0)), (WT(6, "termos"), (481, 507, 2.0))]),
        34: [(0.0, clamp_view(34, V34), 0.0)],
        # botões e menu do topo no mesmo enquadramento: aqui o movimento fica com o menu que se abre
        33: [(0.0, clamp_view(33, V33), 0.0)],
    })
    for pid, (_, v, _) in [(p, k) for p, keys in VIEWS.items() for k in keys]:
        pg = PAGES[pid]
        zmin = (SCR_H / pg["h"]) / pg["bs"]
        assert v[2] >= zmin - 1e-9, f"vista {v} da página {pid}: zoom mínimo {zmin:.3f}"

    # funções principais: um destaque por tela que desliza de um elemento ao outro, sincronizado com a palavra,
    # com o resto da tela escurecido (spot) e uma onda na cor do botão (como na primeira apresentação)
    TRACKS[:] = [
        dict(pid=39, spot=0.26, rad=7, grow=0.10, keys=[
            (WT(2, "registro") - 0.05, TAB_REG, 0.0, "orange"),
            (WT(2, "preparação") - 0.05, TAB_PREP, 0.3, "orange"),
            (WT(2, "agendamento") - 0.05, TAB_AG, 0.3, "orange"),
            (WT(2, "certidões") - 0.05, SUB_CERT, 0.3, "orange")]),
        dict(pid=40, spot=0.24, rad=8, grow=0.0, keys=[
            (WT(3, "inscrições") - 0.05, TABLE40, 0.0, "orange"),
            (WT(3, "grupos") - 0.05, SUB40["grupos"], 0.35, "orange"),
            (WT(3, "exportação") - 0.05, SUB40["export"], 0.3, "orange")]),
        dict(pid=41, spot=0.26, rad=6, grow=0.0, keys=[
            (WT(4, "licenças") - 0.05, ROW41["licencas"], 0.0, "orange"),
            (WT(4, "dispensas") - 0.05, ROW41["dispensas"], 0.3, "orange"),
            (WT(4, "nomeações") - 0.05, ROW41["nomeacoes"], 0.3, "orange"),
            (WT(4, "provisões") - 0.05, ROW41["provisoes"], 0.3, "orange"),
            (WT(4, "acompanhando") - 0.05, BADGE41, 0.35, "orange")]),
        dict(pid=42, spot=0.22, rad=16, grow=0.03, keys=[  # cartões grandes: "pulo" menor
            (WT(5, "imóveis") - 0.05, CARD42["imoveis"], 0.0, CARD42_COL["imoveis"]),
            (WT(5, "lotes") - 0.05, CARD42["lotes"], 0.3, CARD42_COL["lotes"]),
            (WT(5, "edificações") - 0.05, CARD42["edif"], 0.3, CARD42_COL["edif"])]),
        dict(pid=35, spot=0.26, rad=7, grow=0.06, keys=[
            (WT(6, "lgpd") - 0.05, SUB35_CONSENT, 0.0, "orange"),
            (WT(6, "termos") - 0.05, TERMO35, 0.35, "orange")]),
        dict(pid=34, spot=0.2, rad=8, grow=0.12, t_out=K["nav_diz"] + 0.5, keys=[
            (K["nav_diz"], NAV34_DIZ, 0.0, "orange")]),
        dict(pid=33, spot=0.3, rad=8, grow=0.06, t_out=K["nav_fin"] + 0.5, keys=[
            (WT(8, "entradas") - 0.05, BTN_ES, 0.0, "b_in"),  # um bloco só: Nova Saída e Nova Entrada
            (K["nav_fin"], NAV33_FIN, 0.35, "orange")]),
    ]
    t_out = {a: K[k] - 0.05 for k, a, _ in pushes}  # cada destaque some antes de a tela sair
    for tr in TRACKS:  # o destaque (e o escurecimento) só começa depois que a tela terminou de entrar
        k0 = tr["keys"][0][0]
        tr["t_in"] = max([k0 - 0.2] + [t1 for t0, t1, _, _ in SEG if t0 <= k0])
        tr.setdefault("t_out", t_out[tr["pid"]])
    # inscrições da catequese: as linhas acendem uma a uma e ganham um "check"
    ROWFX[:] = [dict(pid=40, t0=WT(3, "inscrições") - 0.05, rows=ROWS40, x0=TABLE40[0], x1=TABLE40[2])]
    MENUS[:] = [
        dict(mid=44, pid=34, nav=NAV34_DIZ, t_open=K["nav_diz"] + 0.1, t_close=E[6] - 0.15, keys=[
            (WT(7, "cadastro") - 0.05, DIZ_ITEM["dizimistas"], 0.0),
            (WT(7, "cúria") - 0.05, DIZ_ITEM["pay"], 0.25),
            (WT(7, "recebimento") - 0.05, DIZ_ITEM["receb"], 0.25),
            (WT(7, "relatórios") - 0.05, DIZ_ITEM["relat"], 0.25),
            (WT(7, "cartas") - 0.05, DIZ_ITEM["carta"], 0.3),
            (WT(7, "carnês") - 0.05, DIZ_ITEM["carne"], 0.25)]),
        dict(mid=46, pid=33, nav=NAV33_FIN, t_open=K["nav_fin"] + 0.05, t_close=E[7] - 0.2, keys=[
            (WT(8, "contas") - 0.05, FIN_ITEM["contas"], 0.0),
            (WT(8, "relatórios") - 0.05, FIN_ITEM["relat"], 0.3),
            (WT(8, "conciliação") - 0.05, FIN_ITEM["concil"], 0.3),
            (WT(8, "captura") - 0.05, FIN_ITEM["notas"], 0.25)]),
    ]
    for m in MENUS:
        assert m["keys"][0][0] >= m["t_open"] + 0.4, f"menu {m['mid']}: primeiro item antes de o cartão abrir"
    tracks_kv = [(f"destaque {tr['pid']}", [(tk, r, mv) for tk, r, mv, _ in tr["keys"]]) for tr in TRACKS]
    tracks_kv += [(f"menu {m['mid']}", m["keys"]) for m in MENUS]
    for name, keys in [("notebook", POSE)] + [(f"vista {p}", k) for p, k in VIEWS.items()] + tracks_kv:
        for (ta, _, _), (tb, _, mv) in zip(keys, keys[1:]):
            assert tb - mv >= ta - 1e-6, f"{name}: movimento que chega em {tb:.2f}s começa antes de {ta:.2f}s"

    # cursor: passa pelos mesmos alvos dos destaques e clica em cada um; some entre as telas. Alvo: ("page", página,
    # retângulo, fx, fy) aponta para (x0 + fx·largura, y0 + fy·altura); ("menu", menu, item) aponta para o item
    def aim(pid, r):
        wide = r[2] - r[0] > 380
        # nos cartões do patrimônio o cursor fica no canto de cima, longe do número
        return ("page", pid, r) + ((0.84, 0.3) if pid == 42 else (0.18, 0.6) if wide else (0.62, 0.62))

    CUR_WIN[:] = []
    for tr in TRACKS:
        CUR_WIN.append(dict(pid=tr["pid"], t_in=tr["t_in"], t_out=tr["t_out"],
                            keys=[(tk, max(mv, 0.28), aim(tr["pid"], r)) for tk, r, mv, _ in tr["keys"]]))
    for m in MENUS:  # o menu continua a janela do clique no item do topo
        win = next(w for w in CUR_WIN if w["pid"] == m["pid"])
        win["keys"] += [(tk, max(mv, 0.28), ("menu", m["mid"], idx)) for tk, idx, mv in m["keys"]]
        win["t_out"] = m["t_close"] + 0.1
    target_at = {round(tk, 3): tg for w in CUR_WIN for tk, _, tg in w["keys"]}

    def pp(t0, t1, pid, rect, rad, grow, grp):
        return dict(t0=t0, t1=t1, pid=pid, rect=rect, rad=rad, grow=grow, grp=grp)

    POPS[:] = [  # destaques: rect=None destaca o próprio quadro do mosaico
        pp(WT(2, "batismo") - 0.05, K["expand"] + 0.1, 36, None, MRAD, 0, 0),
        pp(WT(2, "matrimônio") - 0.05, K["expand"] + 0.5, 39, None, MRAD, 0, 0),
    ]
    # o elemento destacado dá um pequeno "pulo": (início, página, retângulo, raio, crescimento)
    BUMPS[:] = [(p["t0"], p["pid"], p["rect"], p["rad"], p["grow"]) for p in POPS if p["rect"] and p["grow"] > 0]
    BUMPS.extend((tk, tr["pid"], r, tr["rad"], tr["grow"]) for tr in TRACKS if tr["grow"] > 0
                 for tk, r, _, _ in tr["keys"])
    # coluna de texto: uma seção por fala (2 a 8); as pastorais com a mesma cor e dízimo e financeiro, no fim, em outra.
    # Cada etiqueta sai voando do elemento destacado na tela (o alvo do cursor na mesma palavra)
    pastoral, finance = ("mod1", "mod2"), ("his1", "his2")
    spec = [
        ("SACRAMENTOS", pastoral, ["Do batismo", "ao matrimônio"], 2,
         [("registro", "clipboard", "Registro", "#425C9C"), ("preparação", "book", "Preparação", "#F69D18"),
          ("agendamento", "calendar", "Agendamento", "#168BE8"), ("certidões", "doc", "Certidões", "#03BA96")]),
        ("CATEQUESE", pastoral, ["Formação", "na fé"], 3,
         [("inscrições", "clipboard", "Inscrições", "#F69D18"), ("grupos", "people", "Grupos", "#168BE8"),
          ("exportação", "transfer", "Exportar p/ sacramentos", "#03BA96")]),
        ("CHANCELARIA", pastoral, ["Atos e", "documentos"], 4,
         [("licenças", "doc", "Licenças", "#425C9C"), ("dispensas", "check", "Dispensas", "#03BA96"),
          ("nomeações", "seal", "Nomeações", "#168BE8"), ("provisões", "clipboard", "Provisões", "#F69D18"),
          ("acompanhando", "refresh", "Acompanhamento", "#715FEF")]),
        ("PATRIMÔNIO", pastoral, ["Bens da", "paróquia"], 5,
         [("imóveis", "bank", "Imóveis", CARD42_COL["imoveis"]), ("lotes", "pin", "Lotes", CARD42_COL["lotes"]),
          ("edificações", "home", "Edificações", CARD42_COL["edif"])]),
        ("LGPD", pastoral, ["Dados", "protegidos"], 6,
         [("lgpd", "check", "Consentimentos", "#E47258"), ("termos", "doc", "Termos assinados", "#715FEF")]),
        ("DÍZIMO", finance, ["Fiéis e", "contribuições"], 7,
         [("cadastro", "people", "Dizimistas", "#168BE8"), ("cúria", "card", "Cúria Pay", "#03BA96"),
          ("recebimento", "receipt", "Recebimento", "#F69D18"), ("relatórios", "doc", "Relatórios", "#425C9C"),
          ("cartas", "mail", "Cartas e carnês", "#E47258")]),
        ("FINANCEIRO", finance, ["Tudo sob", "controle"], 8,
         [("entradas", "updown", "Entradas e saídas", "b_in"),
          ("contas", "calendar", "Contas a pagar e receber", "#F69D18"), ("relatórios", "doc", "Relatórios", "navy"),
          ("conciliação", "bank", "Conciliação bancária", "#03BA96"),
          ("captura", "receipt", "Notas fiscais", "#715FEF")]),
    ]
    bounds = [K["to_right"] + 0.3] + [T[i] - 0.3 for i in range(2, 6)] + [K["sweep"], T[7] - 0.3, K["to_hero"] + 0.1]
    SECTIONS[:] = []
    for (tag, g, head, i, chips), t0, t1 in zip(spec, bounds, bounds[1:]):
        items = []
        for w, ic, lab, cc in chips:
            tc = WT(i, w) - 0.05
            items.append((tc, ic, lab, cc, target_at.get(round(tc, 3))))
        SECTIONS.append(dict(t0=t0, t1=t1, tag=tag, g=g, head=head, chips=items))


# ───────────────────────────── telas no notebook ─────────────────────────────
def view_tf(pid, view):
    """Transformação página -> tela do notebook (escala, deslocamento x, deslocamento y) para a vista dada."""
    pg = PAGES[pid]
    cx, cy, z = view
    a = pg["bs"] * z
    hw, hh = SCR_W / 2 / a, SCR_H / 2 / a
    cx = clamp(cx, hw, pg["w"] - hw)
    cy = clamp(cy, hh, pg["h"] - hh)
    return a, SCX - a * cx, SCY - a * cy


def page_op(pid, t, dx=0.0):
    a, bx, by = view_tf(pid, keyed(t, VIEWS[pid]))
    return dict(pid=pid, tf=(a, bx + dx, by), clip=(SCR[0] + dx, SCR[1], SCR[2] + dx, SCR[3]), alpha=1.0, rad=0.0,
                zoom=None, shadow=False)


def tile_op(k, alpha=1.0, zoom=None):
    pid = MOS[k]
    x0, y0, x1, y1 = quad_rect(k)
    return dict(pid=pid, tf=(QH / PAGES[pid]["h"], x0, y0), clip=(x0, y0, x1, y1), alpha=alpha, rad=MRAD,
                zoom=zoom, shadow=True)


def bg_op():
    return dict(pid=None, fill=MOS_BG, clip=SCR, alpha=1.0, rad=0.0, zoom=None, shadow=False)


def screen_ops(t):
    """O que a tela do notebook mostra no instante t, em camadas."""
    state = ("page", "dash")
    for t0, t1, kind, data in SEG:
        if t < t0:
            break
        if t < t1:
            e = (t - t0) / (t1 - t0)
            if kind == "mosaic_in":
                ops = [bg_op(), page_op("dash", t, -io3(prog(t, t0, t0 + 0.45)) * SCR_W)]
                for k in range(4):  # os quadros surgem quando o painel já saiu quase todo
                    p = prog(t, t0 + 0.22 + 0.07 * k, t0 + 0.57 + 0.07 * k)
                    if p > MIN_P:
                        x0, y0, x1, y1 = quad_rect(k)
                        ops.append(tile_op(k, min(1.0, p * 2),
                                           (lerp(0.85, 1.0, oback(p, 1.4)), (x0 + x1) / 2, (y0 + y1) / 2)))
                return ops
            if kind == "expand":
                f = io3(e)
                ops = [bg_op()]
                for k in range(4):
                    if k != data:
                        x0, y0, x1, y1 = quad_rect(k)
                        ops.append(tile_op(k, 1 - f, (1 - 0.06 * f, (x0 + x1) / 2, (y0 + y1) / 2)))
                a0, bx0, by0 = tile_op(data)["tf"]
                a1, bx1, by1 = view_tf(MOS[data], keyed(t, VIEWS[MOS[data]]))
                q = quad_rect(data)
                ops.append(dict(pid=MOS[data], tf=(lerp(a0, a1, f), lerp(bx0, bx1, f), lerp(by0, by1, f)),
                                clip=tuple(lerp(u, v, f) for u, v in zip(q, SCR)), alpha=1.0, rad=MRAD * (1 - f),
                                zoom=None, shadow=False))
                return ops
            a, b = data
            f = io3(e)
            return [page_op(a, t, -f * SCR_W), page_op(b, t, (1 - f) * SCR_W)]
        state = ("mosaic",) if kind == "mosaic_in" else ("page", MOS[data] if kind == "expand" else data[1])
    if state[0] == "mosaic":
        return [bg_op()] + [tile_op(k) for k in range(4)]
    return [page_op(state[1], t)]


def draw_page(c, pid, t):
    pg = PAGES[pid]
    c.set_source_surface(pg["surf"], 0, 0)
    c.get_source().set_filter(cairo.FILTER_GOOD)
    c.paint()
    for t0, bpid, rect, rad, grow in BUMPS:  # o elemento destacado dá um pequeno "pulo"
        if bpid != pid:
            continue
        b = bump(prog(t, t0, t0 + 0.5))
        if b <= 0:
            continue
        x0, y0, x1, y1 = rect
        cx_, cy_ = (x0 + x1) / 2, (y0 + y1) / 2
        k = 1 + grow * b
        c.save()
        c.translate(cx_, cy_)
        c.scale(k, k)
        c.translate(-cx_, -cy_)
        shadow(c, x0, y0, x1 - x0, y1 - y0, rad, 10, 0.25 * b, 4)
        c.save()
        rrect(c, x0, y0, x1 - x0, y1 - y0, rad)
        c.clip()
        c.set_source_surface(pg["surf"], 0, 0)
        c.get_source().set_filter(cairo.FILTER_GOOD)
        c.paint()
        c.restore()
        c.restore()
    for fx in ROWFX:  # linhas que acendem uma a uma e ganham um "check" verde que fica
        if fx["pid"] != pid:
            continue
        for k, (y0, y1) in enumerate(fx["rows"]):
            tk = fx["t0"] + 0.12 * k
            b = bump(prog(t, tk, tk + 0.6))
            if b > 0:
                c.rectangle(fx["x0"], y0, fx["x1"] - fx["x0"], y1 - y0)
                col(c, "orange", 0.16 * b)
                c.fill()
                c.rectangle(fx["x0"], y0, 5, y1 - y0)
                col(c, "orange", b)
                c.fill()
            q = prog(t, tk + 0.12, tk + 0.45)
            if q > MIN_P:
                c.save()
                c.translate(fx["x0"] + 22, (y0 + y1) / 2)
                e = oback(q, 2.0)
                c.scale(e, e)
                c.arc(0, 0, 11, 0, TAU)
                col(c, "green")
                c.fill()
                check(c, 0, 0, 12, 1, "white", 2.4)
                c.restore()


def draw_op(c, op, t):
    if op["alpha"] <= MIN_P:
        return
    x0, y0, x1, y1 = op["clip"]
    c.save()
    if op["zoom"]:
        s, zx, zy = op["zoom"]
        c.translate(zx, zy)
        c.scale(s, s)
        c.translate(-zx, -zy)
    if op["alpha"] < 1:
        c.push_group()
    if op["shadow"]:
        shadow(c, x0, y0, x1 - x0, y1 - y0, op["rad"], 14, 0.2, 6)
    rrect(c, x0, y0, x1 - x0, y1 - y0, op["rad"])
    c.clip()
    if op["pid"] is None:
        col(c, op["fill"])
        c.paint()
    else:
        a, bx, by = op["tf"]
        c.translate(bx, by)
        c.scale(a, a)
        draw_page(c, op["pid"], t)
    if op["alpha"] < 1:
        c.pop_group_to_source()
        c.paint_with_alpha(op["alpha"])
    c.restore()


def to_frame(pose, op, x, y):
    """Ponto da tela do notebook -> vídeo (considerando o zoom do quadro do mosaico)."""
    if op["zoom"]:
        s, zx, zy = op["zoom"]
        x, y = zx + s * (x - zx), zy + s * (y - zy)
    lx, ly, ls = pose
    return lx + ls * x, ly + ls * y


def draw_laptop(c, t, pose):
    lx, ly, ls = pose
    if ly > H + 20:
        return
    ops = screen_ops(t)
    c.save()
    c.translate(lx, ly)
    c.scale(ls, ls)
    c.set_source_surface(LAP, 0, 0)
    c.get_source().set_filter(cairo.FILTER_GOOD)
    c.paint()
    c.rectangle(SCR[0], SCR[1], SCR_W, SCR_H)
    c.clip()
    for op in ops:
        draw_op(c, op, t)
    c.restore()
    # contornos laranja dos destaques (espessura constante no vídeo)
    sx0, sy0 = lx + ls * SCR[0], ly + ls * SCR[1]
    c.save()
    c.rectangle(sx0, sy0, ls * SCR_W, ls * SCR_H)
    c.clip()
    for tr in TRACKS:  # funções principais: resto da tela escurecido, onda no botão e destaque que desliza
        keys = tr["keys"]
        a = out3(prog(t, tr["t_in"], tr["t_in"] + 0.3)) * (1 - prog(t, tr["t_out"] - 0.3, tr["t_out"]))
        op = next((o for o in reversed(ops) if o["pid"] == tr["pid"]), None)
        if a <= MIN_P or op is None:
            continue
        a *= op["alpha"]
        sa, bx, by = op["tf"]
        zs = op["zoom"][0] if op["zoom"] else 1.0

        def fr(r):
            return (to_frame(pose, op, bx + sa * r[0], by + sa * r[1]) +
                    to_frame(pose, op, bx + sa * r[2], by + sa * r[3]))

        r = keyed(t, [(tk, rr, mv) for tk, rr, mv, _ in keys])
        k = 1 + tr["grow"] * max(bump(prog(t, tk, tk + 0.5)) for tk, _, _, _ in keys)  # acompanha o "pulo"
        cx_, cy_ = (r[0] + r[2]) / 2, (r[1] + r[3]) / 2
        r = (cx_ + (r[0] - cx_) * k, cy_ + (r[1] - cy_) * k, cx_ + (r[2] - cx_) * k, cy_ + (r[3] - cy_) * k)
        rad = tr["rad"] * ls * sa * zs + 4
        clip = op["clip"]
        spotlight(c, to_frame(pose, op, clip[0], clip[1]) + to_frame(pose, op, clip[2], clip[3]), fr(r),
                  tr["spot"] * a, 4, rad)
        for tk, rr, _, rc in keys:
            if rc:
                q = fr(rr)
                ripple(c, (q[0] + q[2]) / 2, (q[1] + q[3]) / 2, t, tk - 0.02, rc, 44)
        focus_box(c, fr(r), a, "orange", 4, rad)
    for p in POPS:
        a = out3(prog(t, p["t0"] - 0.05, p["t0"] + 0.12)) * (1 - prog(t, p["t1"] - 0.3, p["t1"]))
        if a <= 0:
            continue
        later = [q["t0"] for q in POPS if q["grp"] == p["grp"] and q["t0"] > p["t0"]]
        if later and t > min(later) + 0.4:
            a *= 0.5  # os anteriores ficam mais discretos
        op = next((o for o in reversed(ops) if o["pid"] == p["pid"]), None)
        if op is None:
            continue
        a *= op["alpha"]
        zs = op["zoom"][0] if op["zoom"] else 1.0
        if p["rect"] is None:
            x0, y0, x1, y1 = op["clip"]
            rad = op["rad"] * ls * zs + 4
        else:
            sa, bx, by = op["tf"]
            r = p["rect"]
            x0, y0, x1, y1 = bx + sa * r[0], by + sa * r[1], bx + sa * r[2], by + sa * r[3]
            rad = p["rad"] * ls * sa * zs + 4
        fx0, fy0 = to_frame(pose, op, x0, y0)
        fx1, fy1 = to_frame(pose, op, x1, y1)
        focus_box(c, (fx0, fy0, fx1, fy1), a, "orange", 4, rad)
    c.restore()


# ───────────────────────────── menus abertos, cursor e alvos ─────────────────────────────
def page_rect_frame(pid, r, t, pose):
    """Retângulo da página -> vídeo no instante t (vista, troca de tela e pose do notebook), ou None se ela não aparece."""
    op = next((o for o in reversed(screen_ops(t)) if o["pid"] == pid), None)
    if op is None:
        return None
    sa, bx, by = op["tf"]
    return (to_frame(pose, op, bx + sa * r[0], by + sa * r[1]) +
            to_frame(pose, op, bx + sa * r[2], by + sa * r[3]))


def item_rect(mid, idx):
    """Item do menu em coordenadas do painel recortado."""
    src = MENU_SRC[mid]
    x0, y0, x1, _ = src["panel"]
    return 0, src["seps"][idx] - y0, x1 - x0, src["seps"][idx + 1] - y0


def menu_geom(m, t, pose):
    """Cartão do menu: (x, y do canto do painel no vídeo, escala, opacidade) ou None. Abre saindo do item do menu do
    topo, com um leve rebote, e fecha voltando para ele."""
    po = prog(t, m["t_open"], m["t_open"] + 0.45)
    pc = prog(t, m["t_close"], m["t_close"] + 0.35)
    if po <= MIN_P or pc >= 1 - MIN_P:
        return None
    x0, y0, x1, y1 = MENU_SRC[m["mid"]]["panel"]
    pw = x1 - x0
    cx, cy, s1 = MENU_SRC[m["mid"]]["place"]
    ph = (y1 - y0) * s1
    nav = page_rect_frame(m["pid"], m["nav"], t, pose)
    if nav is None:
        nav = (cx - 50, cy - ph / 2 - 20, cx + 50, cy - ph / 2)
    f = oback(po, 1.2) if pc <= 0 else 1 - io3(pc)
    s = lerp((nav[2] - nav[0]) / pw, s1, f)
    ax = lerp((nav[0] + nav[2]) / 2, cx, f)
    ay = lerp(nav[3], cy - ph / 2, f)
    return ax - s * pw / 2, ay, s, min(1.0, po * 4) * (1 - pc ** 2)


def draw_menus(c, t, pose):
    lx, ly, ls = pose
    for m in MENUS:
        g = menu_geom(m, t, pose)
        if g is None:
            continue
        x0, y0, s, a = g
        px0, py0, px1, py1 = MENU_SRC[m["mid"]]["panel"]
        pw, ph = px1 - px0, py1 - py0
        # a tela do notebook escurece atrás do cartão
        c.rectangle(lx + ls * SCR[0], ly + ls * SCR[1], ls * SCR_W, ls * SCR_H)
        col(c, "navy_deep", 0.3 * a)
        c.fill()
        keys = m["keys"]
        r = keyed(t, [(tk, item_rect(m["mid"], idx), mv) for tk, idx, mv in keys])
        ha = out3(prog(t, keys[0][0] - 0.1, keys[0][0] + 0.12))
        c.save()
        c.translate(x0, y0)
        c.scale(s, s)
        c.push_group()
        shadow(c, 0, 0, pw, ph, 8, 28, 0.5, 18)
        c.save()
        rrect(c, 0, 0, pw, ph, 8)
        c.clip()
        c.set_source_surface(MENU_IMG[m["mid"]], 0, 0)
        c.get_source().set_filter(cairo.FILTER_GOOD)
        c.paint()
        if ha > 0:  # realce do item, como o do mouse no sistema: fundo mais claro e marcador laranja à esquerda
            c.rectangle(r[0], r[1] + 1, r[2] - r[0], r[3] - r[1] - 1)
            col(c, "white", 0.13 * ha)
            c.fill()
            c.rectangle(r[0], r[1] + 1, 4, r[3] - r[1] - 1)
            col(c, "orange", ha)
            c.fill()
        c.restore()
        c.pop_group_to_source()
        c.paint_with_alpha(a)
        c.restore()
        fr = (x0 + s * r[0], y0 + s * r[1], x0 + s * r[2], y0 + s * r[3])
        focus_box(c, fr, ha * a, "orange", 3, 6)
        for tk, idx, _ in keys:
            q = item_rect(m["mid"], idx)
            ripple(c, x0 + s * (q[0] + q[2]) / 2, y0 + s * (q[1] + q[3]) / 2, t, tk - 0.02, "orange", 40)


def target_point(tg, t, pose):
    """Ponto do vídeo para onde o cursor aponta (e de onde a etiqueta sai voando)."""
    if tg[0] == "page":
        _, pid, r, fx, fy = tg
        q = page_rect_frame(pid, r, t, pose)
        return None if q is None else (lerp(q[0], q[2], fx), lerp(q[1], q[3], fy))
    _, mid, idx = tg
    m = next(mm for mm in MENUS if mm["mid"] == mid)
    g = menu_geom(m, t, pose)
    if g is None:
        return None
    x0, y0, s, _ = g
    q = item_rect(mid, idx)
    return x0 + s * lerp(q[0], q[2], 0.7), y0 + s * lerp(q[1], q[3], 0.62)


def draw_cursor(c, t, pose):
    for win in CUR_WIN:
        a = out3(prog(t, win["t_in"], win["t_in"] + 0.3)) * (1 - prog(t, win["t_out"] - 0.3, win["t_out"]))
        if a <= MIN_P:
            continue
        keys = win["keys"]
        i = 0  # último alvo já alcançado
        while i + 1 < len(keys) and t >= keys[i + 1][0]:
            i += 1
        pos = target_point(keys[i][2], t, pose)
        if i + 1 < len(keys) and t >= keys[i + 1][0] - keys[i + 1][1]:
            tb, mv, tgb = keys[i + 1]
            pb = target_point(tgb, t, pose)
            if pos is None:
                pos = pb
            elif pb is not None:  # vai de um alvo ao outro num arco leve
                e = io3(prog(t, tb - mv, tb))
                pos = (lerp(pos[0], pb[0], e), lerp(pos[1], pb[1], e) - 26 * math.sin(PI * e))
        if pos is None:
            continue
        enter = 1 - out3(prog(t, win["t_in"], win["t_in"] + 0.35))  # entra deslizando de baixo, à direita
        press = min(1 - 0.16 * bump(prog(t, tk - 0.04, tk + 0.16)) for tk, _, _ in keys)
        c.push_group()
        mouse(c, pos[0] + 70 * enter, pos[1] + 50 * enter, press)
        c.pop_group_to_source()
        c.paint_with_alpha(a)


# ───────────────────────────── abertura e encerramento ─────────────────────────────
LS1, LSH = 880 / 376, 560 / 376
BUBBLES = [(0, 250, 268), (6, 162, 560), (9, 292, 852), (3, 1670, 268), (7, 1758, 560), (4, 1628, 852)]


def icon_card(c, i):
    """Ícone de módulo do painel novo num cartão branco (para a abertura)."""
    shadow(c, -66, -66, 132, 132, 34, 20, 0.22, 12)
    rrect(c, -66, -66, 132, 132, 34)
    col(c, "white")
    c.fill()
    x0, y0, x1, y1 = icon_sq(i)
    k = 96 / 86
    c.save()
    c.scale(k, k)
    rrect(c, -43, -43, 86, 86, 21)
    c.clip()
    c.set_source_surface(DASH, -(x0 + 43), -(y0 + 43))
    c.get_source().set_filter(cairo.FILTER_GOOD)
    c.paint()
    c.restore()


def brand(c, t, logo_y, ls_, pill_y, pill_k, a, t_pill, t_digits, assemble):
    """Logo e selo de versão (abertura e encerramento)."""
    if a <= MIN_P:
        return
    lx = W / 2 - 376 * ls_ / 2
    c.push_group()
    # partes que acabaram de começar a crescer têm escala quase zero, o que faz o cairo falhar (MemoryError)
    sym, word, sub = (v if v > MIN_P else 0.0 for v in assemble)
    logo(c, lx, logo_y, ls_, sym=sym, word=word, sub=sub)
    if prog(t, t_pill, t_pill + 0.5) > MIN_P:
        c.save()
        c.translate(W / 2, pill_y)
        c.scale(pill_k, pill_k)
        version_pill(c, 0, 0, t, t_pill, t_digits, digits=VERSION)
        c.restore()
    c.pop_group_to_source()
    c.paint_with_alpha(a)
    return lx


def intro_outro(c, t):
    # arco e ícones da abertura
    q = prog(t, K["logo_up"], K["logo_up"] + 0.45)
    if q < 1:
        c.push_group()
        big_arch(c, t, 0.0, 1.9)
        c.pop_group_to_source()
        c.paint_with_alpha(1 - q)
    for k, (i, x, y) in enumerate(BUBBLES):
        p = prog(t, 1.0 + k * 0.09, 1.55 + k * 0.09)
        f = in3(prog(t, K["logo_up"] + k * 0.03, K["logo_up"] + 0.4 + k * 0.03))
        if p <= MIN_P or f >= 1:
            continue
        dx = (x - W / 2) * 0.35 * f
        c.save()
        c.translate(x + dx, y + 9 * math.sin(t * 1.3 + k * 1.1) - 40 * f)
        e = oback(p, 1.6) * (1 - 0.6 * f)
        c.scale(e, e)
        c.push_group()
        icon_card(c, i)
        c.pop_group_to_source()
        c.paint_with_alpha(min(1.0, p * 2) * (1 - f))
        c.restore()
    # abertura: logo grande no centro, depois sobe para dar lugar ao notebook; some quando o notebook vai à direita
    m = io3(prog(t, K["logo_up"], K["logo_up"] + 0.6))
    out_ = io3(prog(t, K["to_right"], K["to_right"] + 0.5))
    if out_ < 1:
        ls_ = lerp(LS1, LSH, m)
        ly0 = lerp(405 - 110 * LS1 / 2, 40, m) - 90 * out_
        assemble = (oback(prog(t, 0.15, 0.85), 1.6), out3(prog(t, 0.5, 1.15)), out3(prog(t, 0.85, 1.35)))
        lx = brand(c, t, ly0, ls_, lerp(628, 262, m) - 90 * out_, lerp(1.0, 0.85, m), 1 - out_,
                   WT(1, "versão") - 0.12, [WT(1, "dois"), WT(1, "zero")], assemble)
        tc = WT(1, "cúria")
        logo_shine(c, lx, ly0, ls_, prog(t, tc - 0.1, tc + 0.75))
        shown = ["A", "gestão", "completa", "da", "sua", "paróquia."]
        items = [(s, M[0] + w["ini"], "ink" if k >= 4 else "text", k >= 4)
                 for k, (s, w) in enumerate(zip(shown, FALAS[0]["palavras"][6:]))]
        c.push_group()
        synced_words(c, items, W / 2, 378 - 90 * out_, 44, t)
        c.pop_group_to_source()
        c.paint_with_alpha(1 - out_)
    # encerramento: o mesmo arranjo, com o slogan final
    g = io3(prog(t, K["to_hero"] + 0.15, K["to_hero"] + 0.75))
    if g > 0:
        s0 = K["to_hero"] + 0.15
        assemble = (oback(prog(t, s0, s0 + 0.6), 1.6), out3(prog(t, s0 + 0.2, s0 + 0.8)), out3(prog(t, s0 + 0.45, s0 + 0.9)))
        lx = brand(c, t, 40 - 60 * (1 - g), LSH, 262 - 60 * (1 - g), 0.85, g, s0 + 0.5, None, assemble)
        logo_shine(c, lx, 40, LSH, prog(t, DUR - 1.4, DUR - 0.5))
        shown = ["Tecnologia", "a", "serviço", "da", "sua", "paróquia."]
        items = [(s, M[-1] + w["ini"], "ink" if k >= 4 else "text", k >= 4)
                 for k, (s, w) in enumerate(zip(shown, FALAS[-1]["palavras"][2:]))]
        synced_words(c, items, W / 2, 378, 44, t)


# ───────────────────────────── coluna de texto (seções) ─────────────────────────────
def icon(c, name, x, y, color="white"):
    """Ícones de traço de 20 px; os que não existem em curia_video são desenhados aqui."""
    if name not in ("book", "heart", "seal", "bank", "refresh", "people", "cross", "pin", "home", "card", "mail",
                    "updown"):
        licon(c, name, x, y, color)
        return
    c.save()
    c.translate(x, y)
    c.set_line_width(2.4)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    col(c, color)
    if name == "book":
        stroke_poly(c, [(0, -6), (-4, -8), (-9, -8), (-9, 7), (-4, 7), (0, 9), (4, 7), (9, 7), (9, -8), (4, -8), (0, -6),
                        (0, 9)], color, 2.2)
    elif name == "heart":
        c.move_to(0, 9)
        c.curve_to(-12, 1, -10, -10, -3, -9)
        c.curve_to(-1, -9, 0, -7, 0, -5)
        c.curve_to(0, -7, 1, -9, 3, -9)
        c.curve_to(10, -10, 12, 1, 0, 9)
        c.close_path()
        c.fill()
    elif name == "seal":
        c.arc(0, -2, 7, 0, TAU)
        c.stroke()
        stroke_poly(c, [(-4, 4), (-6, 10), (-2, 8), (0, 10)], color, 2.0)
        stroke_poly(c, [(4, 4), (6, 10), (2, 8), (0, 10)], color, 2.0)
    elif name == "bank":
        stroke_poly(c, [(-10, -3), (0, -9), (10, -3), (-10, -3)], color, 2.0)
        for xx in (-6, 0, 6):
            stroke_poly(c, [(xx, -1), (xx, 6)], color, 2.4)
        stroke_poly(c, [(-10, 9), (10, 9)], color, 2.4)
    elif name == "refresh":  # seta em círculo
        c.arc(0, 0, 7.5, -0.35 * PI, 1.35 * PI)
        c.stroke()
        stroke_poly(c, [(1.5, -10.5), (5.2, -6.6), (0.4, -4.6)], color, 2.2)
    elif name == "people":  # duas pessoas
        for cx_, cy_, r in ((-4, -4.5, 3.2), (5, -3, 2.6)):
            c.arc(cx_, cy_, r, 0, TAU)
            c.stroke()
        c.arc(-4, 8.5, 6.5, PI * 1.05, PI * 1.95)
        c.stroke()
        c.arc(5.5, 8.5, 5, PI * 1.2, PI * 1.95)
        c.stroke()
    elif name == "cross":
        stroke_poly(c, [(0, -10), (0, 10)], color, 2.6)
        stroke_poly(c, [(-6.5, -4), (6.5, -4)], color, 2.6)
    elif name == "pin":  # alfinete de mapa
        c.move_to(0, 10)
        c.curve_to(-4, 5, -8, 1, -8, -3)
        c.arc(0, -3, 8, PI, TAU)
        c.curve_to(8, 1, 4, 5, 0, 10)
        c.close_path()
        c.stroke()
        c.arc(0, -3, 2.6, 0, TAU)
        c.fill()
    elif name == "home":  # casa
        stroke_poly(c, [(-10, -1), (0, -9), (10, -1)], color, 2.4)
        stroke_poly(c, [(-7, -3), (-7, 9), (7, 9), (7, -3)], color, 2.4)
        stroke_poly(c, [(-2.5, 9), (-2.5, 3), (2.5, 3), (2.5, 9)], color, 2.0)
    elif name == "card":  # cartão de pagamento
        rrect(c, -10, -7, 20, 14, 2.5)
        c.stroke()
        stroke_poly(c, [(-10, -2.5), (10, -2.5)], color, 2.6)
        stroke_poly(c, [(-6, 3.5), (-1, 3.5)], color, 2.0)
    elif name == "mail":  # envelope
        rrect(c, -10, -7, 20, 14, 2.5)
        c.stroke()
        stroke_poly(c, [(-9, -6), (0, 1.5), (9, -6)], color, 2.0)
    elif name == "updown":  # entradas e saídas: seta para cima e seta para baixo
        stroke_poly(c, [(-4.5, 9), (-4.5, -8)], color, 2.4)
        stroke_poly(c, [(-9, -3.5), (-4.5, -8.5), (0, -3.5)], color, 2.4)
        stroke_poly(c, [(4.5, -9), (4.5, 8)], color, 2.4)
        stroke_poly(c, [(0, 3.5), (4.5, 8.5), (9, 3.5)], color, 2.4)
    c.restore()


def chip2(c, x, y, label, ic, icol, t, t0, size=25, src=None):
    """Etiqueta branca com ícone em círculo colorido; (x, y) é a ponta esquerda, no meio da altura. Com src (um ponto
    do vídeo: o elemento destacado na tela), ela sai pequena de lá e voa num arco até o lugar dela."""
    dur = 0.55 if src else 0.42
    p = prog(t, t0, t0 + dur)
    if p <= MIN_P:
        return
    font(c, size, bold=True)
    w = adv(c, label) + 96
    h = 62
    c.save()
    if src:
        e = io3(p)
        k = lerp(0.3, 1.0, out3(p)) * (1 + 0.08 * bump(prog(t, t0 + 0.75 * dur, t0 + dur + 0.15)))
        c.translate(lerp(src[0], x + w / 2, e), lerp(src[1], y, e) - 90 * math.sin(PI * e))
        c.scale(k, k)
        c.translate(-w / 2, 0)
        alpha = min(1.0, p * 4)
    else:
        e = oback(p, 1.7)
        c.translate(x + 30 * (1 - out3(p)), y)
        c.scale(e, e)
        alpha = min(1.0, p * 2.5)
    c.push_group()
    shadow(c, 0, -h / 2, w, h, h / 2, 14, 0.16, 6)
    rrect(c, 0, -h / 2, w, h, h / 2)
    col(c, "white")
    c.fill_preserve()
    col(c, "line")
    c.set_line_width(1.5)
    c.stroke()
    c.arc(32, 0, 21, 0, TAU)
    col(c, icol)
    c.fill()
    icon(c, ic, 32, 0)
    text(c, label, 64, size * 0.36, "text")
    c.pop_group_to_source()
    c.paint_with_alpha(alpha)
    c.restore()


TX = 90          # margem esquerda da coluna de texto
HEAD_MAX = 500   # largura máxima do título (o notebook começa em x≈600)
_SRC = {}        # de onde cada etiqueta sai (calculado uma vez por processo)


def chip_src(tg, tc):
    if tg is None:
        return None
    key = (tg, round(tc, 3))
    if key not in _SRC:
        _SRC[key] = target_point(tg, tc, keyed(tc, POSE))
    return _SRC[key]


def sections(c, t):
    for s in SECTIONS:
        t0, t1 = s["t0"], s["t1"]
        if t < t0 or t > t1:
            continue
        a = 1 - prog(t, t1 - 0.3, t1)
        if a <= MIN_P:
            continue
        n = len(s["chips"])
        block = 49 + 34 + 140 + 46 + n * 72
        top = (H - block) / 2 + 20
        font(c, 64, bold=True)
        size = min(64, 64 * HEAD_MAX / max(adv(c, ln) for ln in s["head"]))
        c.push_group()
        c.translate(-60 * prog(t, t1 - 0.3, t1), 0)
        pill(c, TX, top, s["tag"], *s["g"], t, t0, size=24)
        head_lines(c, s["head"], TX, top + 49 + 34 + size * 0.8, size, size * 1.18, "ink", t, t0 + 0.1)
        for k, (tc, ic, label, icol, tg) in enumerate(s["chips"]):
            chip2(c, TX, top + 49 + 34 + 140 + 46 + 31 + k * 72, label, ic, icol, t, tc, src=chip_src(tg, tc))
        c.pop_group_to_source()
        c.paint_with_alpha(a)


def frame(c, t):
    c.new_path()
    cv.bg_light(c, t)
    pose = keyed(t, POSE)
    draw_laptop(c, t, pose)
    draw_menus(c, t, pose)
    draw_cursor(c, t, pose)
    intro_outro(c, t)
    sections(c, t)
    sweep(c, t, K["sweep"])  # virada do pastoral para o financeiro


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

    # ── música: a mesma da primeira apresentação (96 bpm; D – A – Bm – G)
    beat = 60 / 96
    bar = 4 * beat
    chords = {"D": [50, 57, 62, 66], "A": [52, 57, 61, 64], "Bm": [54, 59, 62, 66], "G": [55, 59, 62, 67]}
    arp = {"D": [62, 66, 69, 74], "A": [61, 64, 69, 73], "Bm": [62, 66, 71, 74], "G": [62, 67, 71, 74]}
    roots = {"D": 38, "A": 33, "Bm": 35, "G": 31}
    seq = ["D", "A", "Bm", "G"]
    t_end = K["to_hero"] + 0.4
    last_bar = int(t_end // bar)
    for b in range(last_bar + 1):
        name = seq[b % 4]
        t0 = b * bar
        seg0, seg1 = max(0, int((t0 - 0.2) * SR)), min(n, int((t0 + bar + 0.8) * SR))
        k = tt[seg0:seg1]
        stop = min(t0 + bar, t_end + 0.1)
        envp = smooth((k - (t0 - 0.15)) / 0.45) * (1 - smooth((k - (stop - 0.1)) / 0.6))
        if b == 0:
            envp = smooth(k / 1.6) * (1 - smooth((k - (stop - 0.1)) / 0.6))
        for j, m in enumerate(chords[name]):
            f = mf(m)
            for side, det in ((0, -1), (1, 1)):
                ph = TAU * f * (1 + det * 0.0025) * k + j * 1.3 + side
                music[side, seg0:seg1] += (np.sin(ph) + 0.22 * np.sin(2 * ph) + 0.07 * np.sin(3 * ph)) * envp * 0.05
        pat = [0, 2, 1, 3, 2, 1, 3, 2]
        vel = 0.55 if b == 0 else 0.8
        for e_, idx in enumerate(pat):
            te = t0 + e_ * beat / 2
            if te < t_end - 0.05:
                add(music, pluck(arp[name][idx]), te, vel * (1.0 if e_ % 2 == 0 else 0.75) * 0.22,
                    -0.35 if e_ % 2 else 0.35)
        if b >= 1:
            for tb_, mm, dd, g in ((0, roots[name], 1.8, 0.5), (2, roots[name], 0.9, 0.42),
                                   (3.5, roots[name] + 7, 0.45, 0.32)):
                if t0 + tb_ * beat < t_end - 0.05:
                    add(music, bassn(mm, beat * dd), t0 + tb_ * beat, g)
        if b >= 2:
            for bt in (0, 2):
                if t0 + bt * beat < t_end - 0.05:
                    add(music, kick(), t0 + bt * beat, 0.55)
            if b % 2 == 1 and t0 + 2.5 * beat < t_end - 0.05:
                add(music, kick(), t0 + 2.5 * beat, 0.35)
            for bt in (1, 3):
                if t0 + bt * beat < t_end - 0.05:
                    add(music, clap(), t0 + bt * beat, 0.16, 0.05)
            for e_ in range(8):
                te = t0 + e_ * beat / 2
                if te < t_end - 0.05:
                    add(music, hat(), te, 0.05 if e_ % 2 else 0.025, 0.3 if e_ % 2 else -0.3)
    for j, m in enumerate([50, 57, 62, 66, 69, 74]):
        f = mf(m)
        e_ = smooth((tt - (t_end - 0.05)) / 0.3) * (1 - smooth((tt - (DUR - 1.6)) / 1.5))
        for side, det in ((0, -1), (1, 1)):
            ph = TAU * f * (1 + det * 0.002) * tt + j
            music[side] += (np.sin(ph) + 0.2 * np.sin(2 * ph)) * e_ * 0.035
    for i, m in enumerate((74, 78, 81, 86)):
        add(music, pluck(m, 0.6, 1.6), t_end + 0.62 + i * 0.09, 0.12, -0.3 + i * 0.2)

    # ── efeitos
    add(sfx, whoosh(0.7, 0.35, 300, 5000), 0.0, 0.18)
    add(sfx, boom(), 0.2, 0.24)
    add(sfx, bell(81), 0.3, 0.12, -0.2)
    add(sfx, bell(88), 0.42, 0.06, 0.25)
    for w_ in ("dois", "zero"):
        add(sfx, blip(93, 0.04), WT(1, w_), 0.07)
    add(sfx, whoosh(0.9, 0.5, 200, 5000), K["rise"] - 0.1, 0.2)
    add(sfx, whoosh(0.8, 0.45), K["to_right"] - 0.05, 0.22)
    pr = random.Random(5)
    for t0, t1, kind, _ in SEG:
        if kind == "mosaic_in":  # um "pop" por quadro do mosaico
            for k in range(4):
                add(sfx, blip(pr.choice([78, 81, 83, 86]), 0.05), t0 + 0.24 + 0.07 * k, 0.04, -0.3 + 0.2 * k)
        elif kind == "expand":
            add(sfx, whoosh(0.7, 0.4, 300, 5000), t0 - 0.1, 0.16)
        elif t0 < K["push_dash"]:  # trocas de tela (a última fica com o efeito do encerramento)
            add(sfx, whoosh(0.6, 0.3, 300, 4000), t0 - 0.1, 0.14)
    add(sfx, whoosh(1.1, 0.7, 150, 7000), K["to_hero"] - 0.2, 0.2)
    add(sfx, boom(), K["to_hero"] + 0.5, 0.3)
    add(sfx, bell(74), K["to_hero"] + 0.55, 0.13, -0.2)
    add(sfx, bell(81), K["to_hero"] + 0.6, 0.07, 0.2)
    for p in POPS:
        add(sfx, blip(pr.choice([78, 81, 83, 86])), p["t0"] - 0.02, 0.05, pr.uniform(-0.3, 0.3))
    for tr in TRACKS:  # um "clique" por função destacada
        for tk, _, _, _ in tr["keys"]:
            add(sfx, blip(pr.choice([78, 81, 83, 86])), tk - 0.02, 0.05, pr.uniform(-0.3, 0.3))
    for m in MENUS:  # cartão do menu abrindo e fechando, e um "clique" por item
        add(sfx, whoosh(0.55, 0.3, 400, 6000), m["t_open"] - 0.05, 0.12, 0.2)
        add(sfx, whoosh(0.45, 0.25, 300, 4500), m["t_close"] - 0.05, 0.08, 0.2)
        for tk, _, _ in m["keys"]:
            add(sfx, blip(pr.choice([78, 81, 83, 86])), tk - 0.02, 0.05, pr.uniform(-0.3, 0.3))
    # virada do pastoral para o financeiro: as faixas passam com um "whoosh" mais largo e um baque grave
    add(sfx, whoosh(1.0, 0.45, 180, 7000), K["sweep"] - 0.45, 0.22)
    add(sfx, boom(), K["sweep"] - 0.02, 0.16)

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
    ir_n = int(1.6 * SR)
    kk = np.arange(ir_n) / SR
    size = 1 << int(math.ceil(math.log2(n + ir_n)))
    wet = np.zeros_like(bus)
    for side in (0, 1):
        ir = rng.standard_normal(ir_n) * np.exp(-kk / 0.38)
        ir /= math.sqrt(np.sum(ir ** 2))
        wet[side] = np.fft.irfft(np.fft.rfft(bus[side], size) * np.fft.rfft(ir, size), size)[:n]
    mix = bus + 0.22 * wet + vo[None, :]
    mix *= np.minimum(1, tt / 0.02) * (1 - smooth((tt - (DUR - 1.2)) / 1.2))
    # cliques e chimbal têm muita energia perto de 24 kHz, o que cria picos entre amostras depois do AAC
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
    rng = np.random.default_rng(900 + k)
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
                                                  "curia-online-apresentacao-horizontal.mp4"))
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
        print(f"duração {DUR:.2f}s | marcos:", ", ".join(f"{k}={v:.2f}" for k, v in K.items()),
              "| falas:", ", ".join(f"{a:.2f}-{b:.2f}" for a, b in zip(T, E)))
        return
    tmp = tempfile.mkdtemp(prefix="apresentacao_video_")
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
