#!/usr/bin/env python3
"""Cúria Festa: tutorial (1920x1080 @ 60 fps) de como exportar os eventos para o Cúria Online, seguindo o roteiro
gravado (VIDEO EXPORTAÇÃO CURIA FESTA.mp4), mais curto e sem a exportação das taxas (não serão mais usadas).

Reaproveita os componentes de curia_video.py, festa_video.py e estoque_video.py. As prints vêm de --imagens (47.png a
59.png, na ordem do passo a passo; 15.png é o logo do Cúria Festa e 5.png o do Cúria Online) e a narração de --vo:
  python narracao.py --video exportacao --rate +8% --dir narracao_exportacao
e narracao_exportacao2 é essa mesma narração sem a 7ª fala (a das taxas), copiada sem sintetizar de novo.

A página de fundo é sempre a 47 (lista de exportações, com o nome da tabela trocado por um fictício); das outras prints
entram só o modal, os avisos e o diálogo, recortados e posicionados pelo deslocamento de cada captura. Assim o fundo não
"pula" entre as prints, e as rolagens do modal são feitas aqui, deslizando o conteúdo.

Uso:
  python exportacao_video.py --imagens prints --vo narracao_exportacao2 [--out arquivo.mp4] [--workers 6]
  python exportacao_video.py --imagens prints --vo narracao_exportacao2 --stills 3,12.5 --dir PASTA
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
import festa_video as fv
from curia_video import (PI, TAU, W, H, FPS, prog, lerp, out3, io3, bump, oback, P, col, font, adv, text, head_lines,
                         synced_words, pill, rrect, stroke_poly, glow, shadow, ripple, cursor, licon, focus_box,
                         spotlight, keyed_rect, smooth, decode, write_wav, loudness, mf, norm, SR, build_logo)
from festa_video import (MIN_P, S0, CHW, keyed, to_screen, rect_screen, bg_navy, bg_light, festa_logo, logo_shine,
                         sweep, chapter, topbar)

LEAD = 0.7
GAPS = [1.0, 0.5, 1.0, 0.6, 0.55, 0.7, 0.95, 0.75]
TAIL = 1.6
DUR = 70.0  # recalculado em load_assets: fim da última fala + TAIL
NF = int(round(FPS * DUR))

# ───────────────────────────── prints e elementos da interface ─────────────────────────────
SHOTS = {}
SHOT47E = None   # a 47 "vazia" (antes do clique em Exportação)
# deslocamento de cada print em relação à 47 (print = página + OFF), medido pela barra do topo e pelo título
OFF = {47: (0, 0), 48: (-8, -2), 49: (-12, -13), 50: (-22, -19), 51: (-1, -10), 52: (-22, -3), 53: (-23, -4),
       54: (-14, -3), 57: (-4, -3), 58: (-8, -2), 59: (-192, -51)}
PW, PH = 1889, 933          # a página é a 47 inteira
OV = ((960 - 100) / S0, (600 - 190) / S0, 1.0)
BACKDROP = 0.161            # fundo dos modais: preto a 16% (branco 255 vira 214 nas prints)
DIALOG_BACK = 0.40          # fundo do diálogo "Informação": preto a 40% (branco vira 153 na 59)
M48 = (633, 238, 1273, 709)  # caixa do modal "Nova Exportação" antes da busca (página)
COL = (626, 1266)           # depois da busca o modal fica mais alto que a tela: só essa faixa vertical dele aparece
MODAL_R = 6
GROW = (-7, -215)           # o modal sobe 215 px (e 7 para a esquerda, com a barra de rolagem) quando os dados chegam
TOAST_DX = -12              # os avisos encostam na borda direita da captura: entram 12 px para dentro
SBW = 198                   # largura da barra lateral (fixa)

EL = {  # retângulos medidos em cada print (coordenadas da própria print)
    "menu_exp": (47, (8, 332, 187, 364)), "novo": (47, (253, 230, 445, 265)),
    "d1": (48, (645, 330, 932, 365)), "d1_txt": (48, (656, 343, 718, 351)),
    "d2": (48, (958, 330, 1245, 365)), "d2_txt": (48, (969, 343, 1031, 351)),
    "ev": (48, (645, 412, 1245, 447)), "ev_txt": (48, (658, 424, 1212, 437)),
    "mod": (48, (645, 487, 1244, 522)), "panel": (48, (638, 483, 1252, 560)), "opt1": (48, (643, 487, 1248, 520)),
    "busca": (48, (656, 561, 1234, 596)),
    "totais": (49, (633, 636, 861, 666)),
    "h_cartao": (50, (623, 698, 1224, 736)), "h_pix": (50, (623, 737, 1224, 774)), "h_din": (50, (623, 775, 1224, 812)),
    "azul": (51, (684, 318, 1206, 745)),
    "fin": (57, (1067, 878, 1149, 913)),
    "toast58": (58, (1650, 9, 1890, 90)), "toast58_txt": (58, (1660, 40, 1866, 78)),
    "dlg": (59, (556, 284, 966, 562)), "ok": (59, (738, 507, 784, 542)), "dlg_msg": (59, (596, 416, 924, 486)),
}
# campos preenchidos campo a campo: recebimentos do cartão (51 vazia, 52 preenchida)
F51 = [(694, 399, 1195, 433), (694, 471, 1195, 505), (694, 543, 1195, 577), (694, 615, 1195, 649), (694, 687, 1195, 721)]
F52 = [(673, 417, 1174, 451), (673, 489, 1174, 523), (673, 561, 1174, 595), (673, 633, 1174, 667), (673, 705, 1174, 739)]
# conta financeira de cada forma, como no roteiro (nas prints de teste ela é "CAIXA TESTE"/"CAIXA FESTA TESTE"):
# print -> (texto antigo apagado, texto novo, origem); mesma fonte do campo (Segoe UI 12, medida contra a print 52)
CONTAS = {52: ((682, 426, 757, 442), "OPERAÇÕES VIA CARTÃO", (683.5, 438.5)),
          54: ((690, 620, 765, 636), "OPERAÇÕES VIA PIX", (691.5, 632.5)),
          57: ((700, 416, 810, 432), "CAIXA PAROQUIAL", (701.5, 428.5))}
CONTA_COLOR = (24, 44, 78)
# recortes da conta financeira para os cartões da fala 7: (print, recorte, rótulo, cor)
CONTA_CARDS = [(52, (664, 383, 1183, 457), "CARTÕES", "b_in"), (54, (672, 577, 1191, 652), "PIX", "#32BCAD"),
               (57, (682, 372, 1201, 447), "DINHEIRO", "f_green")]


def pr(n, r):
    """Retângulo da print n em coordenadas de página."""
    ox, oy = OFF[n]
    return r[0] - ox, r[1] - oy, r[2] - ox, r[3] - oy


def ew(name):
    return pr(*EL[name])


def ec(name, fx=0.5, fy=0.5):
    r = ew(name)
    return lerp(r[0], r[2], fx), lerp(r[1], r[3], fy)


def rc(r, fx=0.5, fy=0.5):
    return lerp(r[0], r[2], fx), lerp(r[1], r[3], fy)


FALAS, T, M, E = [], [], [], []
K = {}
CAM, CUR, CLICKS, FOC, SECS, CARDS, MEV, TYPED, FILLS = [], [], [], [], [], [], [], [], {}


def WT(i, word, n=1):
    """Instante absoluto em que a n-ésima ocorrência de `word` é falada na fala i (1 a 9)."""
    k = 0
    for w in FALAS[i - 1]["palavras"]:
        if norm(w["palavra"]) == norm(word):
            k += 1
            if k == n:
                return M[i - 1] + w["ini"]
    raise KeyError(f"palavra '{word}' não encontrada na fala {i}")


# ───────────────────────────── preparo das prints ─────────────────────────────
def contas_do_roteiro(surf, n):
    erase, s, (ox, base) = CONTAS[n]
    c = cairo.Context(surf)
    c.rectangle(erase[0], erase[1], erase[2] - erase[0], erase[3] - erase[1])
    c.set_source_rgb(1, 1, 1)
    c.fill()
    anonimizar.ui_text(c)
    c.set_source_rgb(*(v / 255 for v in CONTA_COLOR))
    c.move_to(ox, base)
    c.show_text(s)
    c.new_path()
    surf.flush()


def fill_rows(surf, x0, x1, y0, y1, xl, xr):
    """Apaga [x0, x1) nas linhas [y0, y1) interpolando as cores das colunas xl e xr (o fundo é um degradê)."""
    a = cv._view(surf)
    for y in range(y0, y1):
        cl, cr = a[y, xl, :3].astype(float), a[y, xr, :3].astype(float)
        k = (np.arange(x0, x1) - xl) / (xr - xl)
        a[y, x0:x1, :3] = np.clip(cl[None] * (1 - k[:, None]) + cr[None] * k[:, None] + 0.5, 0, 255).astype(np.uint8)


def empty_page(src):
    """A 47 antes de abrir a Exportação: sem título, sem o conteúdo do cartão, sem a migalha do topo e com o item do
    menu sem o realce de ativo (o texto e o ícone voltam à cor dos outros itens)."""
    w, h = src.get_width(), src.get_height()
    out = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h)
    c = cairo.Context(out)
    c.set_source_surface(src, 0, 0)
    c.paint()
    out.flush()
    fill_rows(out, 220, 840, 100, 192, 215, 845)          # título e subtítulo da faixa azul
    a = cv._view(out)
    a[216:h, 232:1859, :3] = 255                          # conteúdo do cartão
    a[18:48, 260:332, :3] = 255                           # "Curia Festa / Exportação"
    # item ativo -> item normal: tinta azul sobre o realce vira a cor cinza dos outros itens sobre branco
    x0, y0, x1, y1 = EL["menu_exp"][1]
    reg = a[y0:y1, x0:x1, :3].astype(float)
    bg = np.array((252, 242, 237), float)                 # BGR do realce (237, 242, 252)
    ink = np.array((136, 72, 35), float)                  # BGR do texto ativo (35, 72, 136)
    normal = np.array((138, 114, 100), float)             # BGR do texto normal (100, 114, 138)
    al = np.clip(((bg - reg) / (bg - ink)).mean(2), 0, 1)[..., None]
    a[y0:y1, x0:x1, :3] = np.clip(255 * (1 - al) + normal * al + 0.5, 0, 255).astype(np.uint8)
    a[y0:y1, x0 - 3:x0 + 3, :3] = 255                    # barra azul da esquerda
    out.mark_dirty()
    return out


def load_assets(img_dir, vo_dir):
    global DUR, NF, SHOT47E
    for n in OFF:
        SHOTS[n] = anonimizar.load_rgb(os.path.join(img_dir, f"{n}.png"))
    anonimizar.anonymize_47(SHOTS[47])
    for n in CONTAS:
        contas_do_roteiro(SHOTS[n], n)
    SHOT47E = empty_page(SHOTS[47])
    fv.init_visuals(img_dir)
    cv.LOGO = build_logo(os.path.join(img_dir, "5.png"))

    with open(os.path.join(vo_dir, "narracao.json"), encoding="utf-8") as f:
        FALAS[:] = json.load(f)["falas"]
    assert len(FALAS) == len(GAPS) + 1 == 9, "a narração tem de ter as 9 falas de narracao.py --video exportacao2"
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
    assert DUR <= 72, f"vídeo passaria de 72 s ({DUR:.2f}s)"
    build_timeline()


# ───────────────────────────── roteiro visual (tudo amarrado às palavras da narração) ─────────────────────────────
def build_timeline():
    K.clear()
    K["app"] = E[0] + 0.1
    K["card1"] = (K["app"] + 0.05, T[1] + 0.1)
    K["clk_menu"] = WT(2, "exportação")
    K["load"] = K["clk_menu"] + 0.08
    K["clk_novo"] = WT(2, "realizar")
    K["open"] = K["clk_novo"] + 0.06
    K["typ_d1"] = (WT(3, "inicial") - 0.08, WT(3, "inicial") + 0.38)
    K["typ_d2"] = (WT(3, "final") - 0.05, WT(3, "final") + 0.35)
    K["sel_ev"] = (WT(3, "evento") - 0.02, WT(3, "evento") + 0.28)
    K["foc_mod"] = WT(3, "modelo")
    K["clk_mod"] = WT(3, "selecione")
    K["clk_opt"] = WT(3, "cúria")
    K["clk_busca"] = WT(3, "buscar")
    K["grow"] = K["clk_busca"] + 1.2
    K["card2"] = (E[2] + 0.15, T[3] + 0.55)
    K["scroll50"] = WT(4, "forma") - 0.35
    K["clk_cartao"] = WT(5, "parametrize") + 0.12
    K["slide51"] = K["clk_cartao"] + 0.08
    K["fills51"] = [WT(5, "financeira") - 0.05, WT(5, "contábil") - 0.05, WT(5, "centro") - 0.05,
                    WT(5, "classe") - 0.05, WT(5, "histórico") - 0.05]
    K["skip"] = (WT(6, "classe") + 0.1, WT(6, "pular") - 0.05, E[5] + 0.45)
    K["cards"] = [WT(7, "cartão") - 0.25, WT(7, "pix") - 0.25, WT(7, "caixa") - 0.25]
    K["card3"] = (E[6] + 0.15, T[7] + 0.55)
    K["to57"] = K["card3"][0] + 0.3
    K["clk_fin"] = WT(8, "finalizar")
    K["close"] = K["clk_fin"] + 0.08
    K["toast58"] = K["close"] + 0.3
    K["dlg"] = WT(8, "segundo") - 0.3
    K["clk_ok"] = WT(8, "terminar") + 0.15
    K["outro"] = T[8] - 0.5

    MEV[:] = [
        (K["open"], 0.38, "open", None, "m48", 0),
        (K["grow"], 0.55, "grow", "m48", "m49", 0),
        (K["scroll50"], 0.55, "slide", "m49", "m50", 134),
        (K["slide51"], 0.6, "slide", "m50", "m51", 604),
        (K["to57"], 0.6, "slide", "m51", "m57", 800),                  # do cartão direto para o dinheiro
        (K["close"], 0.35, "close", "m57", None, 0),
    ]
    for (a0, d0, ka, *_), (b0, _, kb, *_) in zip(MEV, MEV[1:]):
        assert a0 + d0 <= b0, f"transição '{kb}' em {b0:.2f}s começa antes de '{ka}' terminar"
    FILLS.clear()
    FILLS["m51"] = [(tf, pr(51, F51[k]), 52, F52[k]) for k, tf in enumerate(K["fills51"])]

    mx = (COL[0] + COL[1]) / 2
    m48c = ((M48[0] + M48[2]) / 2, (M48[1] + M48[3]) / 2)
    CAM[:] = [
        (0.0, OV, 0.0),
        (K["clk_menu"] - 0.1, (650, 400, 1.5), 0.75),                 # menu lateral e o botão da nova exportação
        (K["open"] + 0.5, (m48c[0], 450, 1.85), 0.5),                 # modal: período e evento
        (K["foc_mod"] + 0.05, (m48c[0], 530, 1.85), 0.45),            # modelo e o botão verde
        (K["grow"] + 0.6, (1000, 470, 1.15), 0.6),                    # resultados
        (K["scroll50"] + 0.6, (mx, 700, 1.7), 0.6),                   # formas de pagamento
        (K["slide51"] + 0.65, (mx, 470, 1.7), 0.6),                   # recebimentos do cartão
        (K["fills51"][2] - 0.05, (mx, 590, 1.75), 0.5),
        (WT(6, "classe") - 0.05, (1110, 620, 1.62), 0.55),            # classe gerencial, com o aviso à direita
        (WT(7, "conta") - 0.1, (mx, 480, 1.6), 0.5),                  # conta financeira do cartão
        (K["cards"][0] + 0.1, (1270, 560, 1.18), 0.65),               # abre espaço para os cartões à direita
        (K["to57"] + 0.45, (mx, 640, 1.45), 0.4),                     # (sob o cartão do passo 3) Dinheiro
        (K["clk_fin"] - 0.1, (1040, 760, 1.75), 0.6),                 # botão Finalizar
        (K["close"] + 0.45, (1250, 400, 1.3), 0.55),                  # aviso e diálogo
        (WT(8, "mensagem") - 0.1, (1380, 330, 1.5), 0.5),             # aviso: será notificado ao concluir
    ]
    mod48 = ew("mod")
    CUR[:] = [
        (T[1] - 0.2, (980, 640), 0.0),
        (K["clk_menu"] - 0.05, ec("menu_exp", 0.42), 0.6),
        (K["clk_novo"] - 0.05, ec("novo", 0.5), 0.55),
        (K["typ_d1"][0] - 0.1, ec("d1", 0.25), 0.5),
        (K["typ_d2"][0] - 0.06, ec("d2", 0.25), 0.4),
        (K["sel_ev"][0] - 0.05, ec("ev", 0.62), 0.4),
        (K["clk_mod"] - 0.05, rc(mod48, 0.3), 0.55),
        (K["clk_opt"] - 0.05, ec("opt1", 0.12), 0.35),
        (K["clk_busca"] - 0.05, ec("busca", 0.5), 0.55),
        (WT(4, "cartões") - 0.05, ec("h_cartao", 0.82), 0.55),
        (WT(4, "pix") - 0.05, ec("h_pix", 0.82), 0.35),
        (WT(4, "dinheiro") - 0.05, ec("h_din", 0.82), 0.3),
        (K["clk_cartao"] - 0.05, ec("h_cartao", 0.55), 0.45),
    ]
    for tf, r, _, _ in FILLS["m51"]:
        CUR.append((tf, rc(r, 0.3), 0.4))
    CUR.extend([(WT(6, "classe") - 0.05, rc(FILLS["m51"][3][1], 0.62), 0.5),
                (WT(7, "conta") - 0.05, rc(FILLS["m51"][0][1], 0.3), 0.45),
                (K["clk_fin"] - 0.05, ec("fin"), 0.6),
                (K["clk_ok"] - 0.05, ec("ok"), 0.55),
                (WT(8, "mensagem") - 0.05, (ew("toast58")[0] + TOAST_DX + 120, ew("toast58")[3] + 26), 0.5)])
    for name, keys in (("câmera", CAM), ("cursor", CUR)):
        for (ta, _, _), (tb, _, mv) in zip(keys, keys[1:]):
            assert tb - mv >= ta - 1e-6, f"{name}: movimento que chega em {tb:.2f}s começa antes de {ta:.2f}s"
    CLICKS[:] = ([K["clk_menu"], K["clk_novo"], K["typ_d1"][0] - 0.1, K["typ_d2"][0] - 0.06, K["sel_ev"][0] - 0.05,
                  K["clk_mod"], K["clk_opt"], K["clk_busca"], K["clk_cartao"]] + K["fills51"]
                 + [K["clk_fin"], K["clk_ok"]])
    toast = ew("toast58")
    toast = (toast[0] + TOAST_DX, toast[1], toast[2] + TOAST_DX, toast[3])
    tmsg = ew("toast58_txt")
    tmsg = (tmsg[0] + TOAST_DX, tmsg[1], tmsg[2] + TOAST_DX, tmsg[3])
    FOC[:] = [
        (K["clk_menu"] - 0.4, K["clk_menu"] + 0.02, 0.3, [(K["clk_menu"] - 0.05, ew("menu_exp"))]),
        (K["clk_novo"] - 0.4, K["clk_novo"] + 0.02, 0.3, [(K["clk_novo"] - 0.05, ew("novo"))]),
        (K["typ_d1"][0] - 0.2, K["clk_busca"] + 0.05, 0.28,
         [(K["typ_d1"][0] - 0.1, ew("d1")), (K["typ_d2"][0] - 0.06, ew("d2")), (K["sel_ev"][0] - 0.05, ew("ev")),
          (K["foc_mod"] - 0.05, mod48), (K["clk_mod"] + 0.05, ew("panel")), (K["clk_opt"] + 0.12, mod48),
          (K["clk_busca"] - 0.05, ew("busca"))]),
        (WT(4, "recebimentos") - 0.15, K["scroll50"] + 0.05, 0.3, [(WT(4, "recebimentos") - 0.05, ew("totais"))]),
        (WT(4, "cartões") - 0.2, K["clk_cartao"] + 0.05, 0.28,
         [(WT(4, "cartões") - 0.05, ew("h_cartao")), (WT(4, "pix") - 0.05, ew("h_pix")),
          (WT(4, "dinheiro") - 0.05, ew("h_din")), (K["clk_cartao"] - 0.05, ew("h_cartao"))]),
        (WT(5, "recebimentos") - 0.15, E[5] + 0.1, 0.28,
         [(WT(5, "recebimentos") - 0.05, ew("azul"))] + [(tf, r) for tf, r, _, _ in FILLS["m51"]]
         + [(WT(6, "classe") - 0.05, FILLS["m51"][3][1])]),
        (WT(7, "conta") - 0.15, K["cards"][0] + 0.05, 0.3, [(WT(7, "conta") - 0.05, FILLS["m51"][0][1])]),
        (K["clk_fin"] - 0.4, K["clk_fin"] + 0.05, 0.3, [(K["clk_fin"] - 0.05, ew("fin"))]),
        (K["dlg"] + 0.3, K["clk_ok"] + 0.05, 0.3, [(K["dlg"] + 0.35, ew("dlg_msg")), (K["clk_ok"] - 0.05, ew("ok"))]),
        (WT(8, "mensagem") - 0.15, K["outro"] - 0.3, 0.3, [(WT(8, "mensagem") - 0.05, tmsg)]),
    ]
    CARDS[:] = [(K["card1"][0], K["card1"][1], "PASSO 1", "Nova exportação"),
                (K["card2"][0], K["card2"][1], "PASSO 2", "Parametrização"),
                (K["card3"][0], K["card3"][1], "PASSO 3", "Concluir")]
    SECS[:] = [
        (K["card1"][1] - 0.15, K["card2"][0] + 0.1, "PASSO 1", "Nova exportação",
         [("Exportação", K["clk_menu"]), ("Nova Exportação", K["clk_novo"]), ("Período", WT(3, "período")),
          ("Evento", WT(3, "evento")), ("Cúria Online", K["clk_opt"]), ("Buscar Dados", K["clk_busca"])]),
        (K["card2"][1] - 0.15, K["card3"][0] + 0.1, "PASSO 2", "Parametrização",
         [("Formas de pagamento", WT(4, "forma")), ("Recebimentos", WT(5, "recebimentos")),
          ("Conta financeira", WT(7, "conta"))]),
        (K["card3"][1] - 0.15, K["outro"], "PASSO 3", "Concluir",
         [("Conferir", WT(8, "confira")), ("Finalizar", K["clk_fin"]), ("Segundo plano", WT(8, "segundo"))]),
    ]
    TYPED[:] = [(*K["typ_d1"], 10), (*K["typ_d2"], 10)]


# ───────────────────────────── página: fundo, modal, avisos e diálogo ─────────────────────────────
def draw_print(c, n, pad=False):
    """Print n na posição da página (o chamador recorta)."""
    c.save()
    c.translate(-OFF[n][0], -OFF[n][1])
    c.set_source_surface(SHOTS[n], 0, 0)
    pat = c.get_source()
    pat.set_filter(cairo.FILTER_GOOD)
    if pad:  # fora da captura, repete a borda (o modal continua acima e abaixo da tela)
        pat.set_extend(cairo.EXTEND_PAD)
    c.paint()
    c.restore()


def white(c, r, a=1.0):
    c.rectangle(r[0], r[1], r[2] - r[0], r[3] - r[1])
    col(c, "white", a)
    c.fill()


def base_page(c, t):
    """Antes do clique em Exportação a página está vazia; depois o conteúdo entra subindo um pouco."""
    p = prog(t, K["load"], K["load"] + 0.42)
    if p < 1:
        c.set_source_surface(SHOT47E, 0, 0)
        c.paint()
    if p > MIN_P:
        e = out3(p)
        c.push_group()
        c.save()
        c.rectangle(0, 0, SBW, PH)                    # menu lateral: o realce aparece no lugar
        c.clip()
        draw_print(c, 47)
        c.restore()
        c.save()
        c.rectangle(SBW, 0, PW - SBW, PH)
        c.clip()
        c.translate(0, 14 * (1 - e))
        draw_print(c, 47)
        c.restore()
        c.pop_group_to_source()
        c.paint_with_alpha(min(1.0, p * 1.6))


def caret(c, x, cy, t, color=(0.2, 0.2, 0.25)):
    if int(t * 3) % 2 == 0:
        c.rectangle(x, cy - 7, 1.2, 14)
        c.set_source_rgb(*color)
        c.fill()


def reveal(c, t, t0, t1, txt, pad=(3, 4), show_caret=True, done_until=None):
    """Texto da própria print 48 aparecendo da esquerda para a direita (campo vazio antes de t0); coordenadas da 48."""
    x0, y0, x1, y1 = txt
    if t >= (done_until if done_until is not None else t1 + 0.45):
        return
    white(c, (x0 - pad[0], y0 - pad[1], x1 + pad[0], y1 + pad[1]))
    if t < t0:
        return
    xe = lerp(x0, x1, prog(t, t0, t1))
    c.save()
    c.rectangle(x0 - pad[0], y0 - pad[1], xe - x0 + pad[0], y1 - y0 + 2 * pad[1])
    c.clip()
    c.set_source_surface(SHOTS[48], 0, 0)
    c.paint()
    c.restore()
    if show_caret:
        caret(c, xe + 1.5, (y0 + y1) / 2, t if t < t1 else t)


def model_field(c, filled):
    """Campo "Modelo de Exportação" fechado, recortado da 49 (que já mostra "Curia Online"); coordenadas da 48."""
    c.save()
    c.translate(11, 226)                              # 49 -> posição do campo na 48 (o modal da 48 está 226 px abaixo)
    c.rectangle(632, 259, 603, 39)
    c.clip()
    c.set_source_surface(SHOTS[49], 0, 0)
    c.paint()
    if not filled:
        white(c, (641, 269, 708, 285))
    c.restore()


def spinner(c, cx, cy, t, a):
    if a <= MIN_P:
        return
    c.save()
    c.push_group()
    shadow(c, cx - 40, cy - 40, 80, 80, 14, 16, 0.25, 6)
    rrect(c, cx - 40, cy - 40, 80, 80, 14)
    col(c, "white")
    c.fill()
    ang = t * TAU * 1.6
    c.arc(cx, cy, 19, ang, ang + 4.4)
    col(c, "f_navy")
    c.set_line_width(4.5)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.stroke()
    c.pop_group_to_source()
    c.paint_with_alpha(a)
    c.restore()


def overlays48(c, t):
    """Campos da Nova Exportação sendo preenchidos (coordenadas da 48)."""
    reveal(c, t, *K["typ_d1"], EL["d1_txt"][1])
    reveal(c, t, *K["typ_d2"], EL["d2_txt"][1])
    reveal(c, t, *K["sel_ev"], EL["ev_txt"][1], pad=(3, 4), show_caret=False)
    # modelo: fechado e vazio -> lista aberta (a da print) -> fechado com "Curia Online"
    t_open, t_pick = K["clk_mod"] + 0.05, K["clk_opt"] + 0.1
    po = prog(t, t_open, t_open + 0.16)
    pc = prog(t, t_pick, t_pick + 0.14)
    if po < 1 or pc > 0:
        white(c, (636, 481, 1254, 561))
        model_field(c, t >= t_pick)
    if po > 0 and pc < 1:
        x0, y0, x1, y1 = EL["panel"][1]
        c.save()
        c.rectangle(x0 - 2, y0, x1 - x0 + 4, (y1 - y0 + 3) * out3(po))
        c.clip()
        c.push_group()
        c.set_source_surface(SHOTS[48], 0, 0)
        c.paint()
        c.pop_group_to_source()
        c.paint_with_alpha(1 - pc)
        c.restore()
    # carregando: depois do clique em Buscar
    tb = K["clk_busca"] + 0.12
    a = prog(t, tb, tb + 0.15) * (1 - prog(t, K["grow"], K["grow"] + 0.18))
    if a > MIN_P:
        x0, y0, x1, y1 = EL["busca"][1]
        white(c, (625, 236, 1265, 707), 0.45 * a)
        spinner(c, 945, 471, t, a)


def modal48(c, t, dx=0.0, dy=0.0, k=1.0, alpha=1.0):
    x0, y0, x1, y1 = M48
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    c.save()
    c.translate(dx + cx, dy + cy)
    c.scale(k, k)
    c.translate(-cx, -cy)
    c.push_group()
    shadow(c, x0, y0, x1 - x0, y1 - y0, MODAL_R, 22, 0.40, 10)
    shadow(c, x0, y0, x1 - x0, y1 - y0, MODAL_R, 8, 0.25, 3)
    c.save()
    rrect(c, x0, y0, x1 - x0, y1 - y0, MODAL_R)
    c.clip()
    draw_print(c, 48)
    c.translate(-OFF[48][0], -OFF[48][1])
    overlays48(c, t)
    c.restore()
    c.pop_group_to_source()
    c.paint_with_alpha(alpha)
    c.restore()


MSHOT = {"m49": 49, "m50": 50, "m51": 51, "m57": 57}
MTOP = {"m49": 23}  # topo do modal na página quando ele aparece (nos outros estados ele começa acima da tela)


def fills(c, state, t):
    """Campos preenchidos um a um: o valor (recortado da print preenchida) aparece da esquerda para a direita."""
    for tf, dst, src, sr in FILLS.get(state, ()):
        p = prog(t, tf + 0.05, tf + 0.4)
        if p <= MIN_P:
            continue
        x0, y0, x1, y1 = dst
        xe = lerp(x0 + 6, x1, out3(p))
        c.save()
        c.rectangle(x0, y0, xe - x0, y1 - y0)
        c.clip()
        c.translate(x0 - sr[0], y0 - sr[1])
        c.set_source_surface(SHOTS[src], 0, 0)
        c.get_source().set_filter(cairo.FILTER_GOOD)
        c.paint()
        c.restore()


def column(c, state, t, dx=0.0, dy=0.0, alpha=1.0):
    n = MSHOT[state]
    c.save()
    c.push_group()
    shadow(c, COL[0] + dx, 0, COL[1] - COL[0], PH + 200, MODAL_R, 22, 0.40, 10)
    c.rectangle(COL[0] + dx, 0, COL[1] - COL[0], PH)
    c.clip()
    c.translate(dx, dy)
    # fora da captura o modal continua branco (repetir a borda da print riscaria o fundo durante as rolagens)
    top = MTOP.get(state, -2000)
    c.rectangle(COL[0], top, COL[1] - COL[0], 4000)
    col(c, "white")
    c.fill()
    draw_print(c, n)
    fills(c, state, t)
    c.pop_group_to_source()
    c.paint_with_alpha(alpha)
    c.restore()


def draw_mstate(c, s, t, dx=0.0, dy=0.0, alpha=1.0, k=1.0):
    if s == "m48":
        modal48(c, t, dx, dy, k, alpha)
    elif s:
        column(c, s, t, dx, dy, alpha)


def modal_layer(c, t):
    """Modal e transições: abrir, crescer (os dados chegam), rolar e fechar. Devolve a opacidade do fundo escuro."""
    state = None
    for t0, d, kind, a, b, delta in MEV:
        if t < t0:
            break
        if t < t0 + d:
            e = io3((t - t0) / d)
            if kind == "open":
                draw_mstate(c, b, t, k=lerp(0.95, 1.0, out3(e)), alpha=min(1.0, e * 3))
                return e
            if kind == "close":
                draw_mstate(c, a, t, k=lerp(1.0, 0.96, e), alpha=1 - e)
                return 1 - e
            # os dois estados deslizam juntos (o conteúdo comum fica no lugar) e a troca acontece no meio do
            # movimento: o novo aparece e o antigo some, sem os dois ficarem sobrepostos por muito tempo
            u = (t - t0) / d
            aa = 1 - smooth(prog(u, 0.25, 0.7))
            ab = smooth(prog(u, 0.1, 0.55))
            if kind == "grow":
                if aa > MIN_P:
                    draw_mstate(c, a, t, GROW[0] * e, GROW[1] * e, alpha=aa)
                draw_mstate(c, b, t, -GROW[0] * (1 - e), -GROW[1] * (1 - e), alpha=ab)
                return 1.0
            if aa > MIN_P:
                draw_mstate(c, a, t, 0, -delta * e, alpha=aa)
            draw_mstate(c, b, t, 0, delta * (1 - e), alpha=ab)
            return 1.0
        state = b
    draw_mstate(c, state, t)
    return 1.0 if state else 0.0


def toast(c, n, r, t, t_in, t_out=None):
    """Aviso (toast) recortado da print, entrando pela direita."""
    p = prog(t, t_in, t_in + 0.45)
    q = 0.0 if t_out is None else prog(t, t_out, t_out + 0.35)
    if p <= MIN_P or q >= 1:
        return
    x0, y0, x1, y1 = pr(n, r)
    x0 += TOAST_DX
    x1 += TOAST_DX
    c.save()
    c.translate(260 * (1 - out3(p)) + 220 * in3_(q), 0)
    c.push_group()
    shadow(c, x0, y0, x1 - x0, y1 - y0, 4, 12, 0.3, 4)
    c.rectangle(x0, y0, x1 - x0, y1 - y0)
    c.clip()
    c.translate(TOAST_DX, 0)
    draw_print(c, n)
    c.pop_group_to_source()
    c.paint_with_alpha(min(1.0, p * 2) * (1 - q))
    c.restore()


def in3_(x):
    return x * x * x


def dialog(c, t):
    """Diálogo "Informação: Exportação iniciada" (print 59), com o fundo escuro dele."""
    p = prog(t, K["dlg"], K["dlg"] + 0.45)
    q = prog(t, K["clk_ok"] + 0.06, K["clk_ok"] + 0.3)
    if p <= MIN_P or q >= 1:
        return 0.0
    a = min(1.0, p * 2.2) * (1 - q)
    x0, y0, x1, y1 = ew("dlg")
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    k = lerp(0.72, 1.0, oback(p, 1.8)) * lerp(1.0, 0.92, q)
    c.save()
    c.translate(cx, cy)
    c.scale(k, k)
    c.translate(-cx, -cy)
    c.push_group()
    shadow(c, x0, y0, x1 - x0, y1 - y0, 8, 20, 0.35, 8)
    c.save()
    rrect(c, x0, y0, x1 - x0, y1 - y0, 8)
    c.clip()
    c.translate(-OFF[59][0], -OFF[59][1])
    c.set_source_surface(SHOTS[59], 0, 0)
    c.get_source().set_filter(cairo.FILTER_GOOD)
    c.paint()
    c.restore()
    c.pop_group_to_source()
    c.paint_with_alpha(a)
    c.restore()
    return a


def page_layer(c, t):
    base_page(c, t)
    # o fundo escuro do modal acompanha a abertura e o fechamento
    mev_open, mev_close = MEV[0], MEV[-1]
    if t >= mev_open[0]:
        ab = prog(t, mev_open[0], mev_open[0] + mev_open[1]) * (1 - prog(t, mev_close[0], mev_close[0] + mev_close[1]))
        if ab > 0:
            c.rectangle(0, 0, PW, PH)
            c.set_source_rgba(0, 0, 0, BACKDROP * ab)
            c.fill()
    modal_layer(c, t)
    # fim: o aviso de processo iniciado e o diálogo de exportação iniciada
    da = prog(t, K["dlg"], K["dlg"] + 0.3) * (1 - prog(t, K["clk_ok"] + 0.06, K["clk_ok"] + 0.3))
    if da > 0:
        c.rectangle(0, 0, PW, PH)
        c.set_source_rgba(0, 0, 0, DIALOG_BACK * da)
        c.fill()
    toast(c, *EL["toast58"], t, K["toast58"])
    dialog(c, t)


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


# ───────────────────────────── grafismos sobre a tela ─────────────────────────────
def skip_note(c, t, st):
    """Fala 6: classe gerencial é opcional. Uma seta passa por cima do campo (de Centro de Custo a Histórico) e um
    aviso aparece ao lado."""
    t_in, t_arc, t_out = K["skip"]
    a = out3(prog(t, t_in, t_in + 0.3)) * (1 - prog(t, t_out - 0.25, t_out))
    if a <= MIN_P:
        return
    fs = FILLS["m51"]
    r3, r4, r5 = fs[2][1], fs[3][1], fs[4][1]
    xr = r4[2]
    ax, ay = to_screen(st, xr + 12, (r3[1] + r3[3]) / 2)
    bx, by = to_screen(st, xr + 12, (r5[1] + r5[3]) / 2)
    pa = prog(t, t_arc, t_arc + 0.45)
    if pa > MIN_P:  # seta "pulando" o campo
        bulge = 58
        n = 40
        pts = []
        for i in range(n + 1):
            u = i / n * out3(pa)
            x = lerp(ax, bx, u) + bulge * math.sin(PI * u)
            y = lerp(ay, by, u)
            pts.append((x, y))
        c.save()
        c.move_to(*pts[0])
        for q in pts[1:]:
            c.line_to(*q)
        col(c, "f_orange", a)
        c.set_line_width(4)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.set_dash([10, 8])
        c.stroke()
        c.set_dash([])
        if pa > 0.85:
            (x1, y1), (x2, y2) = pts[-2], pts[-1]
            ang = math.atan2(y2 - y1, x2 - x1)
            c.translate(x2, y2)
            c.rotate(ang)
            c.move_to(4, 0)
            c.line_to(-12, -8)
            c.line_to(-12, 8)
            c.close_path()
            col(c, "f_orange", a * prog(pa, 0.85, 1.0))
            c.fill()
        c.restore()
    # aviso ao lado do campo
    title, sub_ = "Opcional", "pode pular este campo"
    font(c, 25, bold=True)
    tw = adv(c, title)
    font(c, 23)
    w = tw + adv(c, "  " + sub_) + 92
    h = 62
    x, y = to_screen(st, xr + 12, (r4[1] + r4[3]) / 2)
    x += 96
    e = oback(prog(t, t_in, t_in + 0.45), 1.6)
    c.save()
    c.translate(x + 24 * (1 - out3(prog(t, t_in, t_in + 0.4))), y)
    c.scale(e, e)
    c.push_group()
    shadow(c, 0, -h / 2, w, h, h / 2, 16, 0.3, 8)
    rrect(c, 0, -h / 2, w, h, h / 2)
    col(c, "white")
    c.fill()
    c.arc(32, 0, 20, 0, TAU)
    col(c, "f_orange")
    c.fill()
    stroke_poly(c, [(23, 5), (28, -4), (33, 5)], "white", 3)       # "pula" (arco com seta)
    stroke_poly(c, [(36, -3), (41, 4)], "white", 3)
    stroke_poly(c, [(22, 7), (42, 7)], "white", 2.4)
    font(c, 25, bold=True)
    text(c, title, 64, 9, "f_orange")
    font(c, 23)
    text(c, "  " + sub_, 64 + tw, 9, "f_text")
    c.pop_group_to_source()
    c.paint_with_alpha(a)
    c.restore()


def conta_cards(c, t):
    """Fala 7: a conta financeira de cada forma de pagamento, em três cartões (recortes das prints) à direita."""
    t_out = K["card3"][0] + 0.25
    for k, (n, r, label, cc) in enumerate(CONTA_CARDS):
        t0 = K["cards"][k]
        p = prog(t, t0, t0 + 0.5)
        q = prog(t, t_out - 0.3 + 0.05 * k, t_out + 0.05 * k)
        if p <= MIN_P or q >= 1:
            continue
        cw = 620
        sk = (cw - 36) / (r[2] - r[0])
        ch = (r[3] - r[1]) * sk + 78
        x, y = 1480, 300 + k * 214
        e = oback(p, 1.5)
        c.save()
        c.translate(x + 140 * (1 - out3(p)) + 80 * in3_(q), y)
        c.scale(e, e)
        c.rotate(0.05 * (1 - out3(p)))
        c.push_group()
        shadow(c, -cw / 2, -ch / 2, cw, ch, 18, 22, 0.3, 12)
        rrect(c, -cw / 2, -ch / 2, cw, ch, 18)
        col(c, "white")
        c.fill()
        font(c, 20, bold=True)
        pw_ = cv.twidth(c, label, 2.4) + 44
        rrect(c, -cw / 2 + 18, -ch / 2 + 16, pw_, 36, 18)
        col(c, cc)
        c.fill()
        text(c, label, -cw / 2 + 40, -ch / 2 + 41, "white", track=2.4)
        font(c, 20)
        text(c, "Conta financeira", cw / 2 - 20, -ch / 2 + 41, "f_sub", align="r")
        c.save()
        c.translate(-cw / 2 + 18, -ch / 2 + 64)
        rrect(c, 0, 0, (r[2] - r[0]) * sk, (r[3] - r[1]) * sk, 10)
        c.clip()
        c.scale(sk, sk)
        c.set_source_surface(SHOTS[n], -r[0], -r[1])
        c.get_source().set_filter(cairo.FILTER_GOOD)
        c.paint()
        c.restore()
        c.pop_group_to_source()
        c.paint_with_alpha(min(1.0, p * 2.2) * (1 - q))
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
    skip_note(c, t, st)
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
    conta_cards(c, t)
    topbar(c, t, SECS)
    for t0, t1, tag, title in CARDS:
        chapter(c, t, t0, t1, tag, title)


# ───────────────────────────── abertura e fechamento ─────────────────────────────
# recortes reais das telas, flutuando dos lados do título: (print, recorte, escala, legenda, x, y, giro)
DOCS = [(48, (625, 236, 1265, 707), 0.36, "Nova Exportação", 300, 330, -0.06),
        (50, (623, 690, 1226, 815), 0.5, "Formas de pagamento", 285, 800, 0.05),
        (52, (663, 312, 1185, 752), 0.33, "Parametrização", 1620, 330, 0.06),
        (58, (1650, 9, 1890, 90), 1.05, "Exportação iniciada", 1650, 800, -0.05)]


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


def flow_chip(c, t):
    """Abertura: Cúria Festa -> Cúria Online, com pontos andando pela seta."""
    t0 = WT(1, "cúria", 1) - 0.15
    t2 = WT(1, "cúria", 2) - 0.1
    p = prog(t, t0, t0 + 0.45)
    if p <= MIN_P:
        return
    fs, os_ = 0.21, 0.33
    fw, ow = 471 * fs, 376 * os_
    aw = 150
    w = 40 + fw + 34 + aw + 34 + ow + 40
    h = 92
    e = oback(p, 1.6)
    c.save()
    c.translate(W / 2, 852)
    c.scale(e, e)
    c.push_group()
    shadow(c, -w / 2, -h / 2, w, h, h / 2, 18, 0.2, 8)
    rrect(c, -w / 2, -h / 2, w, h, h / 2)
    col(c, "white")
    c.fill()
    x = -w / 2 + 40
    festa_logo(c, x, -178 * fs / 2 + 2, fs)
    x += fw + 34
    pa = prog(t, t0 + 0.2, t0 + 0.7)
    c.move_to(x, 0)
    c.line_to(x + aw * out3(pa), 0)
    col(c, "line")
    c.set_line_width(4)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.stroke()
    if pa > 0.9:
        stroke_poly(c, [(x + aw - 12, -10), (x + aw, 0), (x + aw - 12, 10)], "f_orange", 4)
        for j in range(3):  # "dados" indo de um sistema para o outro
            u = (t * 0.9 + j / 3) % 1
            c.arc(x + 8 + (aw - 26) * u, 0, 5, 0, TAU)
            col(c, "f_orange", math.sin(PI * u))
            c.fill()
    x += aw + 34
    po = prog(t, t2, t2 + 0.4)
    if po > MIN_P:
        cv.logo(c, x, -110 * os_ / 2, os_, a=min(1.0, po * 2))
    c.pop_group_to_source()
    c.paint_with_alpha(min(1.0, p * 2.2))
    c.restore()


def intro(c, t):
    bg_light(c, t)
    lx, ly = W / 2 - 471 * LSI / 2, 186
    glow(c, lx + 229 * LSI, ly + 66 * LSI, 260, "orange", 0.2 * out3(prog(t, 0.05, 0.6)) * (1 - prog(t, 0.9, 2.0)))
    festa_logo(c, lx, ly, LSI, cross=oback(prog(t, 0.05, 0.65), 1.6), word=out3(prog(t, 0.25, 0.8)),
               sub=out3(prog(t, 0.55, 0.95)))
    pill(c, W / 2, 494, "TUTORIAL", "orange", "f_orange", t, 0.7, size=24, align="c")
    head_lines(c, ["Exportação dos eventos"], W / 2, 652, 86, 0, "f_navy", t, 0.8, align="c")
    tq = WT(1, "exportar")
    q = out3(prog(t, tq - 0.1, tq + 0.35))
    font(c, 46)
    text(c, "do Cúria Festa para o Cúria Online", W / 2, 732 + 16 * (1 - q), "f_sub", q, align="c")
    flow_chip(c, t)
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


RECAP = [("1", "Nova Exportação"), ("2", "Buscar Dados"), ("3", "Parametrizar cada forma"), ("4", "Finalizar")]


def outro(c, t):
    bg_light(c, t)
    s0 = K["outro"]
    lx, ly = W / 2 - 471 * LSO / 2, 188
    glow(c, lx + 229 * LSO, ly + 66 * LSO, 340, "orange", 0.22 * out3(prog(t, s0, s0 + 0.6)) * (1 - prog(t, s0 + 0.9, s0 + 2.3)))
    festa_logo(c, lx, ly, LSO, cross=oback(prog(t, s0 + 0.1, s0 + 0.75), 1.6), word=out3(prog(t, s0 + 0.3, s0 + 0.95)),
               sub=out3(prog(t, s0 + 0.65, s0 + 1.1)))
    w_ = FALAS[8]["palavras"]
    shown = [("Cúria Festa:", 0, "f_orange", True), ("a", 2, "f_text", False), ("solução", 3, "f_navy", True),
             ("inteligente", 4, "f_navy", True), ("para", 5, "f_text", False), ("o", 6, "f_text", False),
             ("seu", 7, "f_text", False), ("evento.", 8, "f_text", False)]
    items = [(s, M[8] + w_[i]["ini"], cc, b) for s, i, cc, b in shown]
    synced_words(c, items, W / 2, 660, 50, t)
    font(c, 22, bold=True)
    ws = [adv(c, s) + 88 for _, s in RECAP]
    gap = 24
    x = W / 2 - (sum(ws) + gap * (len(ws) - 1)) / 2
    tr = WT(9, "evento") + 0.25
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
            col(c, "f_orange" if num == "4" else "f_navy")
            c.fill()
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
    rng = np.random.default_rng(41)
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
    for i, m in enumerate((67, 71, 74, 79, 83)):  # acorde de fechamento logo depois da última fala
        add(music, pluck(m, 0.9, 2.2), E[-1] + 0.08 + i * 0.05, 0.13, -0.35 + i * 0.17)

    # ── efeitos
    add(sfx, whoosh(0.6, 0.3, 300, 5000), 0.0, 0.16)
    add(sfx, bell(79), 0.2, 0.1, -0.2)
    add(sfx, bell(86), 0.32, 0.05, 0.25)
    add(sfx, blip(83, 0.08), WT(1, "cúria", 1) - 0.1, 0.05, -0.2)
    add(sfx, blip(88, 0.08), WT(1, "cúria", 2) - 0.05, 0.05, 0.2)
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
    for t0, d, kind, _, _, _ in MEV:
        if kind in ("open", "grow"):
            add(sfx, whoosh(0.5, 0.22, 300, 3500), t0 - 0.05, 0.1)
            add(sfx, blip(86, 0.07), t0 + 0.2, 0.04)
        elif kind == "slide":
            add(sfx, whoosh(0.6, d * 0.5, 200, 2500), t0, 0.08)
            for i in range(5):  # "dentes" da roda do mouse
                add(sfx, key_tick(), t0 + 0.03 + i * d / 6, 0.05, -0.1)
        else:
            add(sfx, whoosh(0.45, 0.2, 300, 3000), t0, 0.07)
    add(sfx, blip(81, 0.05), K["clk_mod"] + 0.08, 0.04, 0.2)           # a lista abre
    add(sfx, blip(88, 0.08), K["toast58"] + 0.15, 0.05, 0.4)           # processo iniciado
    add(sfx, bell(84, 1.6), K["dlg"] + 0.05, 0.07, 0.0)                # diálogo
    add(sfx, blip(83, 0.07), K["skip"][0] + 0.05, 0.05, 0.3)
    add(sfx, whoosh(0.5, 0.25, 500, 5000), K["skip"][1], 0.06, 0.3)
    for k, t0 in enumerate(K["cards"]):
        add(sfx, whoosh(0.5, 0.25, 400, 4500), t0 - 0.05, 0.1, 0.35)
        add(sfx, blip((81, 84, 88)[k], 0.07), t0 + 0.2, 0.05, 0.35)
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
    rng = np.random.default_rng(800 + k)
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
                                                  "curia-festa-tutorial-exportacao.mp4"))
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
            if isinstance(v, (list, tuple)):
                return "(" + ", ".join(fmt(x) for x in v) + ")"
            return f"{v:.2f}"
        print(f"duração {DUR:.2f}s | marcos:", ", ".join(f"{k}={fmt(v)}" for k, v in K.items()))
        print("falas:", ", ".join(f"{a:.2f}-{b:.2f}" for a, b in zip(T, E)))
        return
    tmp = tempfile.mkdtemp(prefix="exportacao_video_")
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
