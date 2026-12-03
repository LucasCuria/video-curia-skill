#!/usr/bin/env python3
"""Cúria Festa na maquininha: apresentação (1920x1080 @ 60 fps) do app do Cúria Festa na maquininha, como produto do
Cúria Online.

O vídeo gravado no celular (sem as barras do Android e sem o teclado; veja festa_maq_telas.py) passa dentro da moldura
verde da maquininha, como as telas do Curia Pay em maquininha_video.py: tudo o que acontece na tela (trocas, destaques,
toques) é desenhado numa tela plana de 936x1944, projetada nos quatro cantos da tela da moldura. Só os trechos que a
paróquia usa no dia a dia entram: o pedido (os toques reais no +), o pagamento (crédito, débito, Pix e dinheiro, na
ordem em que foram tocados, com o troco), a confirmação e a impressão, o caixa (abertura, sangria, aporte, fechamento e a
diferença), os recebimentos e os relatórios. No fim, a integração com o Cúria Festa na web (o painel do evento num
notebook).

Marca Cúria Online (curia_marca.py): abertura "Cúria Online apresenta", selo no canto e o bordão no fim. Abertura e
encerramento claros; o miolo em azul-marinho, com a cor de cada assunto. Narração:
  python narracao.py --video festa_maq --rate +0% --dir narracao_festa_maq

Uso:
  python festa_maq_video.py --imagens prints_festa_maq --vo narracao_festa_maq [--out arquivo.mp4] [--workers 6]
  python festa_maq_video.py --imagens prints_festa_maq --vo narracao_festa_maq --stills 3,12.5 --dir PASTA
  python festa_maq_video.py ... --vertical      versão vertical (1080x1920): texto em cima, maquininha embaixo e o
                                                selo no canto de cima (mesma narração e mesma trilha)
  python festa_maq_video.py ... --cresol        versão Cresol (dez/2026): a maquininha é a Clover da Cresol
                                                (clover_moldura.py), o Pix é o "Pix dinâmico gratuito" com o logo da
                                                Cresol (cresol_logo.py; cresol.svg na pasta de imagens), o miolo é
                                                laranja com o verde da Cresol e o fim diz "Em parceria com" a Cresol.
                                                Narração: narracao.py --video festa_cresol (só a 4ª fala muda)
  python festa_maq_video.py ... --thumb capa.png só grava a capa (16:9 ou, com --vertical, 9:16)
  python festa_maq_video.py ... --capa          o 1º quadro do vídeo é a capa (a miniatura de WhatsApp e redes)
"""
import argparse
import bisect
import json
import math
import os
import random
import subprocess
import sys
import tempfile
from collections import OrderedDict
from multiprocessing import Pool

if "--vertical" in sys.argv:          # antes de importar curia_video (W e H)
    os.environ["CURIA_VERTICAL"] = "1"
if "--cresol" in sys.argv:            # os processos do render herdam o ambiente
    os.environ["CURIA_CRESOL"] = "1"

import cairo
import cv2
import numpy as np
from PIL import Image

import curia_video as cv
from curia_video import (PI, TAU, W, H, FPS, clamp, prog, lerp, out3, in3, io3, bump, oback, _hex, P, col, font, adv,
                         twidth, text, head_lines, synced_words, pill, rrect, stroke_poly, shadow, glow, make_dots,
                         licon, smooth, decode, write_wav, loudness, mf, norm, SR)
import festa_video as fv
from festa_video import MIN_P, keyed, sweep
from pay_video import icon as icon_base, lowpass, true_peak
import curia_marca as cm
import cresol_logo as crl
from festa_maq_comum import FW, FH, plana, sr, sp

VERT = H > W
CRESOL = os.environ.get("CURIA_CRESOL") == "1"
cv.FAM = "Montserrat"          # a Gotham não está instalada; a Montserrat é a mais parecida
cv2.setNumThreads(1)

P.update({k: _hex(v) for k, v in dict(
    x_hi="#1B2A6B", x_lo="#060B24", x_navy="#132156", x_navy2="#2F417F", x_ink="#0B1650", x_card="#121B3A",
    x_line="#2C3B6E", x_text="#E8EEF8", x_muted="#9AA8C7", x_sub="#55648A",
    x_orange="#F5A23D", x_orange2="#E07B2A", x_green="#2EAD4B", x_green2="#1E8C3A", x_red="#E5493A",
    x_red2="#B83226", x_teal="#178A70", x_teal2="#0F6B57", x_blue="#3B82C4", x_blue2="#24609E", x_violet="#7C5CC4",
    x_violet2="#5B3FA6", x_gold="#F5B23D", x_lhi="#FFFFFF", x_llo="#E3E9F4", x_lline="#DCE3EF",
).items()})
P.update({k: _hex(v) for k, v in dict(x_cgreen="#025C45", x_cgreen2="#03795A", x_corange="#F48321").items()})
if CRESOL:   # miolo laranja da Cresol (antes azul-marinho)
    P.update({k: _hex(v) for k, v in dict(x_hi="#F9A04A", x_lo="#D45F0C").items()})

LEAD_A = 1.85                 # "Cúria Online apresenta": a onda revela "CURIA" quando ele é dito (1,65 na 1ª versão)
GAP_A = 0.35                  # da abertura à 1ª fala
GAPS = [0.55, 0.7, 0.5, 0.9, 0.7, 0.7, 0.6]
GAP_F = 0.45                  # da última fala ao bordão
TAIL = 1.7
DUR = 48.0                    # recalculado em load_assets: fim do bordão + TAIL
NF = int(round(FPS * DUR))

# ───────────────────────────── moldura e tela ─────────────────────────────
MOLD = SOMBRA = FLAT = FLAT_V = FC = WARP = WARP_V = HQ = MW = QUAD = None
DCX = DCY = 0.0
BX0 = BY0 = BX1 = BY1 = 0
SOMBRA_PAD, SOMBRA_K = 128, 4
IMGS = {}
QT, QA = [], []
CACHE = OrderedDict()
PUSH_D = 0.35
PAPEL = [505, 118]

# elementos (coordenadas do vídeo do celular, 480x1068 -> tela plana com sr())
TABS = sr(4, 170, 476, 223)
CARD_CQ = sr(13, 240, 233, 533)
PRECO_CQ = sr(18, 384, 206, 462)
PLUS_ESP = sr(383, 476, 458, 525)
PLUS_CQ = sr(150, 476, 225, 525)
TOTAL = sr(8, 943, 104, 988)
FIN = sr(283, 936, 463, 994)
TOTAL_FIN = sr(6, 934, 465, 996)
# formas de pagamento: com "Parcelas" (crédito) ou o troco (dinheiro) na tela, os botões ficam em x 53; sem eles (débito
# e Pix), o grupo encosta à esquerda (x 16). O destaque acompanha o botão em cada estado
CRED = sr(53, 715, 170, 798)
DEB_C = sr(182, 715, 298, 798)           # débito, na tela com o crédito marcado (onde é tocado)
DEB_D = sr(143, 715, 260, 798)           # débito marcado
PIX_D = sr(16, 811, 131, 894)            # Pix, com o débito ou o Pix marcado
DIN_P = sr(273, 715, 388, 798)           # dinheiro, na tela com o Pix marcado (onde é tocado)
DIN = sr(311, 715, 427, 798)             # dinheiro marcado
DIN_R = sr(311, 593, 427, 676)           # dinheiro marcado, depois de a tela rolar (122 px)
TROCO_B = sr(14, 782, 466, 920)
# rolagem real da tela de pagamento depois do toque em Dinheiro (px do vídeo do celular, quadro a quadro, medida por
# correlação): passa do ponto, volta e para em 122. O destaque do botão segue a tela por ela
ROLA_PAG = [(70.43, 0), (70.535, 21), (70.558, 31), (70.566, 41), (70.59, 52), (70.613, 68), (70.635, 77),
            (70.659, 85), (70.667, 91), (70.687, 99), (70.708, 108), (70.715, 115), (70.739, 120), (70.761, 126),
            (70.82, 141), (70.842, 146), (70.866, 153), (70.887, 157), (70.909, 160), (70.933, 162), (70.961, 166),
            (70.983, 169), (71.004, 171), (71.034, 174), (71.07, 177), (71.101, 180), (71.133, 181), (71.16, 184),
            (71.191, 187), (71.222, 186), (71.257, 177), (71.29, 167), (71.324, 157), (71.356, 149), (71.391, 142),
            (71.425, 137), (71.457, 133), (71.492, 130), (71.525, 128), (71.56, 127), (71.591, 125), (71.651, 124),
            (71.71, 123), (71.8, 122)]
EFETUAR_B = sr(20, 942, 460, 991)
CF_DADOS = sr(40, 455, 335, 556)
CF_BTN = sr(299, 588, 444, 633)
COMP = sr(47, 413, 433, 456)
TOGGLE = sr(196, 508, 284, 550)
TICKETS_B = sr(33, 566, 447, 768)
CX_STATUS = sr(20, 205, 300, 280)
CX_FECHAR = sr(34, 330, 447, 380)
CX_SANGRIA = sr(34, 403, 447, 452)
CX_APORTE = sr(34, 464, 447, 512)
REC1 = sr(6, 102, 475, 215)
REIMP = sr(69, 546, 411, 670)            # Reimprimir Tickets e Cancelar Recebimento
RESUMO = sr(18, 367, 463, 693)
GRAF = sr(17, 344, 463, 986)
REL_ROLA = 415 * 1891 / 980              # rolagem dos Relatórios até os gráficos (415 px no vídeo do celular)
REL_TOPO = sp(0, 98)[1]                   # o que rola fica abaixo do cabeçalho

# notebook com o Cúria Festa na web
LAP = WEB = None
SCR = (234.8, 99.9, 1762.2, 1053.1)
SCR_W, SCR_H = SCR[2] - SCR[0], SCR[3] - SCR[1]
WEB_W, WEB_H = 2542, 914
WEB_EXP = (8, 372, 220, 406)              # menu: Exportação
WEB_REL = (8, 664, 220, 852)              # menu: Relatórios e os quatro relatórios
WEB_KPI = (893, 342, 2512, 520)           # cartões do painel (valores, ticket médio, itens) e a faixa marinho
L_POSE = (40, 400, 0.5) if VERT else (660, 178, 0.56)

FALAS, T, M, E = [], [], [], []
ABRE, FIM = {}, {}
K = {}
POSE, SEV, TRACKS, SECTIONS, GLOWS, SHEENS, WEB_TRACK = [], [], [], [], [], [], []
CLIPS = {}
LOGO_K = None
GRAD_N = GRAD_L = DOT_MASK = DOTS_N = DOTS_L = None


def WT(i, word, n=1):
    """Instante absoluto em que a n-ésima ocorrência de `word` é falada na fala i (1 a 8)."""
    k = 0
    for w in FALAS[i - 1]["palavras"]:
        if norm(w["palavra"]) == norm(word):
            k += 1
            if k == n:
                return M[i - 1] + w["ini"]
    raise KeyError(f"palavra '{word}' não encontrada na fala {i}")


def WX(fala, word, n=1):
    """Instante absoluto em que `word` é falada na abertura (ABRE) ou no bordão (FIM)."""
    k = 0
    for w in fala["fala"]["palavras"]:
        if norm(w["palavra"]) == norm(word):
            k += 1
            if k == n:
                return fala["M"] + w["ini"]
    raise KeyError(f"palavra '{word}' não encontrada")


def surf_rgb(a):
    h, w = a.shape[:2]
    s = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h)
    v = np.ndarray((h, s.get_stride() // 4, 4), np.uint8, s.get_data())
    v[:, :w, 0], v[:, :w, 1], v[:, :w, 2], v[:, :w, 3] = a[..., 2], a[..., 1], a[..., 0], 255
    s.mark_dirty()
    return s


def load_assets(img_dir, vo_dir):
    global MOLD, SOMBRA, FLAT, FLAT_V, FC, WARP, WARP_V, HQ, MW, QUAD, DCX, DCY, BX0, BY0, BX1, BY1, LAP, WEB
    global GRAD_N, GRAD_L, DOT_MASK, DOTS_N, DOTS_L, DUR, NF
    MOLD = cairo.ImageSurface.create_from_png(os.path.join(img_dir, "moldura.png"))
    al = np.asarray(Image.open(os.path.join(img_dir, "moldura.png")).convert("RGBA"))[..., 3]
    # sombra: a silhueta (com a tela preenchida), reduzida e desfocada
    sil = cv2.morphologyEx((al > 128).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    from scipy import ndimage as ni
    sil = ni.binary_fill_holes(sil).astype(np.float32)
    pad = np.zeros((sil.shape[0] + 2 * SOMBRA_PAD, sil.shape[1] + 2 * SOMBRA_PAD), np.float32)
    pad[SOMBRA_PAD:-SOMBRA_PAD, SOMBRA_PAD:-SOMBRA_PAD] = sil
    small = cv2.resize(pad, None, fx=1 / SOMBRA_K, fy=1 / SOMBRA_K, interpolation=cv2.INTER_AREA)
    small = cv2.GaussianBlur(small, (0, 0), 9)
    SOMBRA = cairo.ImageSurface(cairo.FORMAT_ARGB32, small.shape[1], small.shape[0])
    v = np.ndarray((small.shape[0], SOMBRA.get_stride() // 4, 4), np.uint8, SOMBRA.get_data())
    v[..., :3] = 0
    v[:, :small.shape[1], 3] = np.clip(small * 255 * 0.6, 0, 255).astype(np.uint8)
    SOMBRA.mark_dirty()

    with open(os.path.join(img_dir, "tela.json"), encoding="utf-8") as f:
        info = json.load(f)
    QUAD = info["cantos"]
    DCX, DCY = info["centro"]
    xs, ys = [p[0] for p in QUAD], [p[1] for p in QUAD]
    BX0, BY0, BX1, BY1 = int(min(xs)) - 4, int(min(ys)) - 4, int(math.ceil(max(xs))) + 4, int(math.ceil(max(ys))) + 4
    HQ = cv2.getPerspectiveTransform(np.float32([[0, 0], [FW, 0], [FW, FH], [0, FH]]), np.float32(QUAD))
    MW = np.array([[1, 0, -BX0], [0, 1, -BY0], [0, 0, 1]], np.float64) @ HQ
    FLAT = cairo.ImageSurface(cairo.FORMAT_RGB24, FW, FH)
    FLAT_V = np.ndarray((FH, FLAT.get_stride() // 4, 4), np.uint8, FLAT.get_data())
    FC = cairo.Context(FLAT)
    WARP = cairo.ImageSurface(cairo.FORMAT_RGB24, BX1 - BX0, BY1 - BY0)
    WARP_V = np.ndarray((BY1 - BY0, WARP.get_stride() // 4, 4), np.uint8, WARP.get_data())

    for n in ("splash", "caixa"):
        IMGS[n] = surf_rgb(np.asarray(Image.open(os.path.join(img_dir, f"{n}.png")).convert("RGB")))
    with open(os.path.join(img_dir, "quadros.json"), encoding="utf-8") as f:
        qs = sorted(json.load(f)["quadros"], key=lambda q: q["t"])
    QT[:] = [q["t"] for q in qs]
    QA[:] = [os.path.join(img_dir, "quadros", q["arq"]) for q in qs]
    LAP = cairo.ImageSurface.create_from_png(os.path.join(img_dir, "32.png"))
    WEB = surf_rgb(np.asarray(Image.open(os.path.join(img_dir, "web.png")).convert("RGB")))
    fv.init_visuals(img_dir)          # logo do Cúria Festa (15.png)
    cm.carrega(img_dir)               # logo vertical da Cúria e a horizontal do selo
    if CRESOL:
        crl.carrega(os.path.join(img_dir, "cresol.svg"))
    PAPEL[:] = info.get("papel", [505, 118])         # de onde sai o ticket (a impressora, em cima)

    GRAD_N = cairo.RadialGradient(W * 0.5, H * 0.34, 60, W * 0.5, H * 0.34, 1400)
    GRAD_N.add_color_stop_rgb(0, *P["x_hi"])
    GRAD_N.add_color_stop_rgb(1, *P["x_lo"])
    GRAD_L = cairo.RadialGradient(W * 0.42, H * 0.42, 60, W * 0.42, H * 0.42, 1300)
    # Cresol: as partes claras (abertura, apresentação, encerramento, bordão, capa) ficam num laranja claro, suave
    # ("deixa o fundo laranja o vídeo todo, sem forçar muito"), para o texto escuro e as logos continuarem legíveis
    GRAD_L.add_color_stop_rgb(0, *(_hex("#FFF1E3") if CRESOL else P["x_lhi"]))
    GRAD_L.add_color_stop_rgb(1, *(_hex("#F9BE86") if CRESOL else P["x_llo"]))
    DOT_MASK = cairo.RadialGradient(W / 2, H / 2, 150, W / 2, H / 2, 1150)
    DOT_MASK.add_color_stop_rgba(0, 0, 0, 0, 0.15)
    DOT_MASK.add_color_stop_rgba(1, 0, 0, 0, 1)
    DOTS_N = make_dots("white", 0.06)
    DOTS_L = make_dots("x_ink", 0.08)

    with open(os.path.join(vo_dir, "narracao.json"), encoding="utf-8") as f:
        todas = json.load(f)["falas"]
    assert len(todas) == 10 and len(GAPS) == 7, "a narração tem de ter as 10 falas de narracao.py --video festa_maq"
    FALAS[:] = todas[1:9]

    def marca(d, fala, t0):
        w = fala["palavras"]
        d.update(fala=fala, T=t0, M=t0 - w[0]["ini"], E=t0 - w[0]["ini"] + w[-1]["fim"])

    marca(ABRE, todas[0], LEAD_A)
    T.clear(), M.clear(), E.clear()
    t = ABRE["E"] + GAP_A
    for i, fa in enumerate(FALAS):
        w = fa["palavras"]
        m = t - w[0]["ini"]
        T.append(t)
        M.append(m)
        E.append(m + w[-1]["fim"])
        if i < len(GAPS):
            t = E[-1] + GAPS[i]
    marca(FIM, todas[9], E[-1] + GAP_F)
    DUR = math.ceil((FIM["E"] + TAIL) * FPS) / FPS
    NF = int(round(DUR * FPS))
    assert DUR <= 60, f"vídeo passaria de 1 minuto ({DUR:.2f}s)"
    assert [norm(w["palavra"]) for w in ABRE["fala"]["palavras"]] == ["cúria", "online", "apresenta", "cúria", "festa"]
    assert [norm(w["palavra"]) for w in FALAS[0]["palavras"]] == [
        "as", "vendas", "da", "sua", "festa", "paroquial", "direto", "na", "maquininha"]
    assert [norm(w["palavra"]) for w in FALAS[7]["palavras"]] == [
        "cúria", "festa", "mais", "agilidade", "e", "controle", "na", "festa", "da", "sua", "paróquia"]
    assert [norm(w["palavra"]) for w in FIM["fala"]["palavras"]] == [
        "cúria", "online", "missão", "de", "servir", "a", "igreja"]
    build_timeline()


# ───────────────────────────── geometria ─────────────────────────────
def h_pt(x, y):
    """Tela plana -> moldura."""
    d = HQ[2, 0] * x + HQ[2, 1] * y + HQ[2, 2]
    return (HQ[0, 0] * x + HQ[0, 1] * y + HQ[0, 2]) / d, (HQ[1, 0] * x + HQ[1, 1] * y + HQ[1, 2]) / d


def pose_on(fx, fy, s, vx, vy):
    """Pose (centro x, centro y, escala, giro) que leva o ponto (fx, fy) da tela plana a (vx, vy) no vídeo."""
    dx, dy = h_pt(fx, fy)
    return vx - (dx - DCX) * s, vy - (dy - DCY) * s, s, 0.0


def dev_to_video(pose, px, py):
    x, y, s, r = pose
    dx, dy = (px - DCX) * s, (py - DCY) * s
    return x + dx * math.cos(r) - dy * math.sin(r), y + dx * math.sin(r) + dy * math.cos(r)


def flat_to_video(pose, fx, fy):
    return dev_to_video(pose, *h_pt(fx, fy))


def device_pose(t):
    x, y, s, r = keyed(t, POSE)
    k = s / 0.68
    return x, y + 7 * k * math.sin(t * 0.9), s, r + 0.0045 * math.sin(t * 0.7 + 1.0)


def web_view(t):
    """Câmera na página da web: (escala, deslocamento x, deslocamento y) da página na tela do notebook."""
    cx, cy, z = keyed(t, WEB_TRACK)
    a = SCR_H / WEB_H * z
    hw, hh = SCR_W / 2 / a, SCR_H / 2 / a
    cx, cy = clamp(cx, hw, WEB_W - hw), clamp(cy, hh, WEB_H - hh)
    return a, (SCR[0] + SCR[2]) / 2 - a * cx, (SCR[1] + SCR[3]) / 2 - a * cy


def lap_pose(t):
    lx, ly, ls = keyed(t, LAP_KEYS)
    return lx, ly + 5 * math.sin(t * 0.8 + 2), ls


def web_to_video(t, x, y):
    lx, ly, ls = lap_pose(t)
    a, bx, by = web_view(t)
    return lx + ls * (bx + a * x), ly + ls * (by + a * y)


LAP_KEYS = []


# ───────────────────────────── roteiro (amarrado às palavras da narração) ─────────────────────────────
P_OUT = (1680, 1760, 0.6, 0.26)
P_HERO = (1300, 548, 0.68, 0.0)
P_HERO2 = (1300, 560, 0.70, 0.0)
P_SAI = (1560, 1820, 0.56, 0.22)
COL_X = 560        # eixo da coluna de texto na abertura e no encerramento
if VERT:           # vertical: a maquininha embaixo, no meio; o texto em cima
    P_OUT = (760, 2700, 0.6, 0.22)
    P_HERO = (540, 1300, 0.78, 0.0)        # abertura, embaixo do logo do Cúria Festa
    P_HERO2 = (540, 1400, 0.70, 0.0)       # encerramento do Cúria Festa
    P_HERO3 = (540, 1410, 0.72, 0.0)
    if CRESOL:     # embaixo da linha "Em parceria com Cresol"
        P_HERO2 = (540, 1560, 0.68, 0.0)
        P_HERO3 = (540, 1570, 0.70, 0.0)
    P_SAI = (700, 2700, 0.56, 0.22)
    COL_X = W / 2
V_CY = 1375        # vertical: onde fica o meio da tela da maquininha


def build_timeline():
    K.clear()
    # abertura da marca: redemoinho, as figuras se tocam, círculo e estrela; a onda líquida atravessa a tela e o nome
    # aparece atrás dela enquanto a voz diz "Cúria" (o meio de cm.ONDA_REVELA cai no começo da palavra)
    K["c_onda"] = WX(ABRE, "cúria") - 0.3
    K["c_toque"] = K["c_onda"] - 0.45
    K["c_figuras"] = K["c_toque"] - 0.7
    K["c_redemoinho"] = max(0.0, K["c_figuras"] - 0.4)
    K["c_sub"] = WX(ABRE, "online") + 0.05
    K["apresenta"] = WX(ABRE, "apresenta") - 0.05
    K["voa"] = WX(ABRE, "apresenta") + 0.5        # a logo vai para o selo do canto
    K["festa_in"] = WX(ABRE, "cúria", 2) - 0.05    # e o logo do Cúria Festa se monta
    assert K["c_figuras"] >= 0.3, "a abertura precisa de tempo antes da fala"
    assert K["c_sub"] + 0.45 <= K["voa"], "a logo voa antes de terminar de se montar"
    assert K["c_onda"] + cm.ONDA_DUR <= K["voa"], "a onda ainda está na tela quando a logo voa"
    K["dev_in"] = WT(1, "maquininha") - 0.75
    K["sw1"] = E[0] + 0.24
    # vendas: três toques reais no + (o contador sobe e o total aparece) e o Finalizar
    K["tap1"] = WT(2, "tocar") + 0.02
    K["tap2"] = WT(2, "montar") + 0.02
    K["tap3"] = WT(2, "pedido") + 0.05
    K["total"] = K["tap3"] + 0.4
    K["tap_fin"] = E[1] + 0.32
    K["to_pag"] = K["tap_fin"] + 0.1
    # pagamento: crédito já vem marcado; débito, Pix e dinheiro são tocados na ordem do vídeo
    K["tap_deb"] = WT(3, "débito") + 0.02
    K["tap_pix"] = WT(3, "pix") + 0.02
    K["tap_din"] = WT(3, "dinheiro") + 0.02
    K["rola"] = K["tap_din"] + 0.12             # a tela rola até o valor pago
    K["segue1"] = K["rola"] + 0.82             # até aqui o destaque do dinheiro segue a rolagem da tela
    K["troco_hl"] = max(WT(3, "troco") - 0.02, K["segue1"] + 0.3)
    K["tap_efet"] = E[2] + 0.12
    K["modal"] = K["tap_efet"] + 0.1
    # confirmação e impressão
    K["tap_conf"] = WT(4, "imprima") - 0.32
    K["suc"] = K["tap_conf"] + 0.1
    K["tap_tog"] = WT(4, "tickets") - 0.12
    K["print"] = WT(4, "imprima") + 0.2
    # caixa
    K["to_caixa"] = E[3] + 0.3
    K["paper_out"] = K["to_caixa"] - 0.1
    # recebimentos e relatórios
    K["to_rec"] = E[4] + 0.2
    K["tap_rec"] = WT(6, "reimprima") - 0.42
    K["to_rel"] = WT(6, "acompanhe") - 0.1
    K["rola_rel"] = WT(6, "gráficos") - 0.7
    # integração
    K["to_int"] = E[5] + 0.18
    K["sw2"] = E[6] + 0.26
    K["fim"] = E[7] + 0.12                       # encerramento da marca: o selo volta para o centro
    K["end_all"] = K["fim"] + 0.25

    # telas: clipes do vídeo do celular ("v": [(instante no vídeo final, instante no vídeo do celular)]) e telas prontas
    def vid(*keys):
        return ("v", list(keys))

    CLIPS.clear()
    CLIPS.update({
        "splash": ("i", "splash"), "caixa": ("i", "caixa"),
        "cat0": vid((0, 45.0)), "cat1": vid((0, 49.3)), "cat2": vid((0, 50.5)), "cat3": vid((0, 51.9)),
        "pag_c": vid((0, 66.5)), "pag_d": vid((0, 68.4)), "pag_p": vid((0, 69.0)),
        # dinheiro: o troco aparece; a tela rola até o valor pago; o toque em Efetuar Pagamento abre a confirmação
        "pag_m": vid((K["tap_din"], 70.1), (K["rola"], 70.42), (K["rola"] + 0.8, 71.8),
                     (K["modal"], 72.86), (K["modal"] + 0.38, 73.49)),
        # sucesso: o ícone se monta; "Deseja imprimir individualmente?" muda para Sim e aparecem os tickets
        "suc": vid((K["suc"], 75.0), (K["suc"] + 0.95, 75.9), (K["tap_tog"] + 0.06, 75.95),
                   (K["tap_tog"] + 0.5, 76.5), (K["tap_tog"] + 1.1, 77.3)),
        "rec": vid((K["tap_rec"] + 0.06, 106.2), (K["tap_rec"] + 0.36, 107.68)),
        # relatórios: o gráfico de rosca se desenha (sem rolar; a linha com o serial fica parada)
        "rel": vid((K["to_rel"] + 0.1, 117.95), (K["to_rel"] + 1.0, 119.2)),
        "rel2": vid((0, 119.95)),
    })
    SEV[:] = [
        (0.0, 0.0, "cut", "splash", "splash", None),
        (K["sw1"], 0.0, "cut", "splash", "cat0", None),
        (K["tap1"] + 0.06, 0.0, "cut", "cat0", "cat1", None),
        (K["tap2"] + 0.06, 0.0, "cut", "cat1", "cat2", None),
        (K["tap3"] + 0.06, 0.0, "cut", "cat2", "cat3", None),
        (K["to_pag"], PUSH_D, "push", "cat3", "pag_c", None),
        (K["tap_deb"] + 0.06, 0.0, "cut", "pag_c", "pag_d", None),
        (K["tap_pix"] + 0.06, 0.0, "cut", "pag_d", "pag_p", None),
        (K["tap_din"] + 0.06, 0.0, "cut", "pag_p", "pag_m", None),
        (K["suc"], 0.28, "fade", "pag_m", "suc", None),
        (K["to_caixa"], PUSH_D, "push", "suc", "caixa", None),
        (K["to_rec"], PUSH_D, "push", "caixa", "rec", None),
        (K["to_rel"], PUSH_D, "push", "rec", "rel", None),
        (K["rola_rel"], 0.6, "scroll", "rel", "rel2", (REL_ROLA, REL_TOPO)),
        (K["to_int"] + 0.2, 0.4, "fade", "rel2", "cat0", None),
        (K["sw2"], 0.0, "cut", "cat0", "cat3", None),
    ]
    for (a0, d0, ka, *_), (b0, _, kb, *_) in zip(SEV, SEV[1:]):
        assert a0 + d0 <= b0 + 1e-6, f"troca '{kb}' em {b0:.2f}s começa antes de '{ka}' terminar"
    assert K["suc"] + 0.95 < K["tap_tog"], "o ícone de sucesso não termina antes do toque em Sim"
    SHEENS[:] = [K["dev_in"] + 0.8, K["to_pag"] + 0.3, K["to_caixa"] + 0.35, K["to_rec"] + 0.35, K["sw2"] + 0.4]

    # maquininha: à direita nas vendas e no caixa, à esquerda no pagamento e nos recebimentos
    pv = pose_on(468, 990, 0.80, 1300, 548)
    if VERT:
        def vp(s_, dx=0, dy=0):
            return pose_on(468, 972, s_, 540 + dx, V_CY + dy)

        POSE[:] = [
            (0.0, P_OUT, 0.0),
            (K["dev_in"] + 0.85, P_HERO, 0.85),
            (K["sw1"] + 0.02, P_HERO, 0.0),
            (K["sw1"] + 0.6, vp(0.84), 0.58),
            (K["tap1"] - 0.15, vp(0.85, -8), 0.5),
            (K["total"] + 0.3, vp(0.86, -8), 0.45),
            (K["to_pag"] + 0.7, vp(0.85, 10), 0.7),
            (K["rola"] + 0.6, vp(0.86, 10), 0.6),
            (K["suc"] + 0.3, vp(0.70, 0, 120), 0.55),        # desce: o ticket sai por cima
            (K["to_caixa"] + 0.7, vp(0.85, -8), 0.7),
            (K["to_rec"] + 0.7, vp(0.85, 10), 0.7),
            (K["to_rel"] + 0.4, vp(0.86, 10), 0.4),
            (K["to_int"] + 0.75, pose_on(468, 972, 0.46, 770, 1480), 0.75),
            (K["sw2"] + 0.02, P_HERO2, 0.0),
            (K["fim"], P_HERO3, K["fim"] - K["sw2"] - 0.1),
            (K["fim"] + 0.6, P_SAI, 0.55),
        ]
    else:
        POSE[:] = [
            (0.0, P_OUT, 0.0),
            (K["dev_in"] + 0.85, P_HERO, 0.85),
            (K["sw1"] + 0.02, P_HERO, 0.0),
            (K["sw1"] + 0.6, pv, 0.58),
            (K["tap1"] - 0.15, pose_on(468, 1060, 0.84, 1290, 540), 0.5),
            (K["total"] + 0.3, pose_on(468, 1330, 0.84, 1290, 560), 0.45),
            (K["to_pag"] + 0.7, pose_on(468, 1000, 0.84, 620, 545), 0.7),
            (K["rola"] + 0.6, pose_on(468, 1060, 0.86, 620, 540), 0.6),
            (K["suc"] + 0.3, pose_on(468, 900, 0.70, 640, 690), 0.55),
            (K["to_caixa"] + 0.7, pose_on(468, 800, 0.84, 1290, 540), 0.7),
            (K["to_rec"] + 0.7, pose_on(468, 950, 0.84, 620, 540), 0.7),
            (K["to_rel"] + 0.4, pose_on(468, 1050, 0.84, 620, 530), 0.4),
            (K["to_int"] + 0.75, pose_on(468, 972, 0.50, 318, 590), 0.75),
            (K["sw2"] + 0.02, P_HERO, 0.0),
            (K["fim"], P_HERO2, K["fim"] - K["sw2"] - 0.1),
            (K["fim"] + 0.6, P_SAI, 0.55),
        ]
    # cor do assunto: o brilho atrás da maquininha e os anéis
    GLOWS[:] = [(0.0, P["x_orange"], 0.0), (K["to_pag"] + 0.3, P["x_blue"], 0.5), (K["suc"], P["x_green"], 0.5),
                (K["to_caixa"] + 0.3, P["x_teal"], 0.5), (K["to_rec"] + 0.3, P["x_violet"], 0.5),
                (K["to_int"] + 0.3, P["x_orange"], 0.5)]
    if CRESOL:   # no laranja, o brilho e os anéis são claros
        GLOWS[:] = [(0.0, (1.0, 0.95, 0.86), 0.0)]

    def tr(keys, rad, t_in, t_out, segue=None):
        """keys: (instante, retângulo, duração do movimento, toque?, ponto do toque (fração) opcional). segue: (de, até,
        retângulo, clipe): nesse intervalo o destaque acompanha a rolagem real da tela do clipe (ROLA_PAG)."""
        TRACKS.append(dict(keys=keys, rad=rad, t_in=t_in, t_out=t_out, segue=segue))

    TRACKS.clear()
    tr([(WT(2, "foto") - 0.05, CARD_CQ, 0.0, False), (WT(2, "preço") - 0.05, PRECO_CQ, 0.3, False),
        (WT(2, "categoria") - 0.05, TABS, 0.3, False), (K["tap1"], PLUS_ESP, 0.3, True),
        (K["tap2"], PLUS_ESP, 0.2, True), (K["tap3"], PLUS_CQ, 0.3, True), (K["total"], TOTAL_FIN, 0.3, False),
        (K["tap_fin"], FIN, 0.25, True)], 26, WT(2, "foto") - 0.25, K["to_pag"])
    # cada toque é no botão da tela de antes; quando a tela troca, o destaque pula junto com o botão
    tr([(WT(3, "crédito") - 0.05, CRED, 0.0, False),
        (K["tap_deb"], DEB_C, 0.25, True), (K["tap_deb"] + 0.06, DEB_D, 0.0, False),
        (K["tap_pix"], PIX_D, 0.25, True),
        (K["tap_din"], DIN_P, 0.25, True), (K["tap_din"] + 0.06, DIN, 0.0, False),
        (K["segue1"], DIN_R, 0.0, False), (K["troco_hl"], TROCO_B, 0.3, False),
        (K["tap_efet"], EFETUAR_B, 0.3, True)], 22, WT(3, "crédito") - 0.25, K["modal"] + 0.05,
       segue=(K["tap_din"] + 0.06, K["segue1"], DIN, "pag_m"))      # o destaque sobe junto com a tela que rola
    tr([(WT(4, "confirme") - 0.02, CF_DADOS, 0.0, False), (K["tap_conf"], CF_BTN, 0.25, True)], 22,
       K["modal"] + 0.3, K["suc"])
    tr([(WT(4, "comprovante") - 0.05, COMP, 0.0, False), (K["tap_tog"], TOGGLE, 0.3, True),
        (K["tap_tog"] + 0.5, TICKETS_B, 0.3, False)], 22, WT(4, "comprovante") - 0.25, K["to_caixa"])
    tr([(WT(5, "abertura") - 0.05, CX_STATUS, 0.0, False), (WT(5, "sangria") - 0.05, CX_SANGRIA, 0.3, False),
        (WT(5, "aporte") - 0.05, CX_APORTE, 0.3, False), (WT(5, "fechamento") - 0.05, CX_FECHAR, 0.3, False)], 22,
       WT(5, "abertura") - 0.25, K["to_rec"])
    tr([(WT(6, "recebimentos") - 0.05, REC1, 0.0, False), (K["tap_rec"], REC1, 0.0, True),
        (WT(6, "reimprima") - 0.05, REIMP, 0.3, False)], 20, WT(6, "recebimentos") - 0.25, K["to_rel"])
    tr([(WT(6, "relatórios") - 0.05, RESUMO, 0.0, False)], 22, WT(6, "relatórios") - 0.25, K["rola_rel"] + 0.05)
    tr([(WT(6, "gráficos") - 0.02, GRAF, 0.0, False)], 22, WT(6, "gráficos") - 0.08, K["to_int"] + 0.2)
    for x in TRACKS:
        for (ta, *_), (tb, _, mv, *_) in zip(x["keys"], x["keys"][1:]):
            assert tb - mv >= ta - 1e-6, f"destaque: movimento que chega em {tb:.2f}s começa antes de {ta:.2f}s"
        assert x["keys"][-1][0] < x["t_out"], f"destaque em {x['keys'][-1][0]:.2f}s depois de a tela sair"
    for name, keys in [("maquininha", POSE)]:
        for (ta, _, _), (tb, _, mv) in zip(keys, keys[1:]):
            assert tb - mv >= ta - 1e-6, f"{name}: movimento que chega em {tb:.2f}s começa antes de {ta:.2f}s"

    # coluna de texto, uma seção por assunto: cada etiqueta sai voando do elemento destacado na mesma palavra
    SECTIONS[:] = [
        dict(side="L", tag="VENDAS", g=("x_orange", "x_orange2"), head=["Monte o pedido", "em poucos toques"],
             t0=T[1] - 0.2, t1=K["to_pag"] + 0.15, chips=[
                (WT(2, "foto") - 0.05, "photo", "Foto e preço", "x_orange", CARD_CQ),
                (WT(2, "categoria") - 0.05, "grid", "Categorias", "x_violet", TABS),
                (K["tap1"] - 0.05, "plus", "Um toque para adicionar", "x_green", PLUS_ESP),
                (K["total"] - 0.05, "cart", "Total na hora", "x_blue", TOTAL)]),
        dict(side="R", tag="PAGAMENTO", g=("x_blue", "x_blue2"), head=["Receba por:"],
             t0=K["to_pag"] + 0.55, t1=E[2] + 0.25, chips=[
                (WT(3, "crédito") - 0.05, "card", "Crédito e débito", "x_blue", CRED),
                *([(WT(3, "pix") - 0.05, "pix", "Pix dinâmico gratuito", "x_teal", PIX_D,
                    dict(logo=WT(3, "cressol") - 0.08))] if CRESOL else
                  [(WT(3, "pix") - 0.05, "pix", "Pix", "x_teal", PIX_D)]),
                (WT(3, "dinheiro") - 0.05, "cash", "Dinheiro", "x_green", DIN_P),
                (K["troco_hl"] - 0.3, "coin", "Troco calculado", "x_orange", TROCO_B)]),   # junto com o destaque
        dict(side="R", tag="IMPRESSÃO", g=("x_green", "x_green2"), head=["Confirme", "e imprima"],
             t0=E[2] + 0.35, t1=K["to_caixa"] + 0.15, chips=[
                (WT(4, "confirme") - 0.02, "check", "Dados conferidos", "x_green", CF_DADOS),
                (WT(4, "comprovante") - 0.05, "receipt", "Comprovante", "x_blue", COMP),
                (K["tap_tog"] + 0.45, "ticket", "Ticket por produto", "x_orange", TICKETS_B)]),
        dict(side="L", tag="CAIXA", g=("x_teal", "x_teal2"), head=["Caixa sempre", "conferido"],
             t0=K["to_caixa"] + 0.55, t1=K["to_rec"] + 0.15, chips=[
                (WT(5, "abertura") - 0.05, "open", "Abertura", "x_green", CX_STATUS),
                (WT(5, "sangria") - 0.05, "out", "Sangria", "x_red", CX_SANGRIA),
                (WT(5, "aporte") - 0.05, "in", "Aporte", "x_teal", CX_APORTE),
                (WT(5, "fechamento") - 0.05, "lock", "Fechamento", "x_navy2", CX_FECHAR)]),
        dict(side="R", tag="GESTÃO", g=("x_violet", "x_violet2"), head=["Tudo registrado", "e acompanhado"],
             t0=K["to_rec"] + 0.55, t1=K["to_int"] + 0.15, chips=[
                (WT(6, "recebimentos") - 0.05, "list", "Recebimentos", "x_blue", REC1),
                (WT(6, "reimprima") - 0.05, "printer", "Reimprimir ou cancelar", "x_red", REIMP),
                (WT(6, "relatórios") - 0.05, "bars", "Resumo do evento", "x_violet", RESUMO),
                (WT(6, "gráficos") - 0.05, "pie", "Gráficos", "x_orange", GRAF)]),
    ]
    LAP_KEYS[:] = [(0.0, ((W + 150) if VERT else 2150, L_POSE[1], L_POSE[2]), 0.0), (K["to_int"] + 0.8, L_POSE, 0.8),
                   (K["sw2"] - 0.05, L_POSE, 0.0)]
    WEB_TRACK[:] = [(0.0, (732, 457, 1.0), 0.0), (WT(7, "exportações") - 0.1, (430, 600, 1.8), 0.7),
                    (WT(7, "muito") + 0.8, (1560, 457, 1.0), 0.9)]


# ───────────────────────────── tela plana ─────────────────────────────
def src_time(keys, t):
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, s0), (t1, s1) in zip(keys, keys[1:]):
        if t < t1:
            return s0 + (s1 - s0) * (t - t0) / (t1 - t0)
    return keys[-1][1]


FH_K = 1891 / 980          # px da tela plana por px do vídeo do celular


def rolagem(s):
    """Quanto a tela de pagamento rolou no quadro que está na tela no instante s do vídeo do celular."""
    i = bisect.bisect_right([a for a, _ in ROLA_PAG], s + 1e-6) - 1
    return 0.0 if i < 0 else float(ROLA_PAG[i][1])


def quadro_surf(s):
    i = max(0, bisect.bisect_right(QT, s + 1e-6) - 1)
    if i in CACHE:
        CACHE.move_to_end(i)
        return CACHE[i]
    surf = surf_rgb(plana(np.asarray(Image.open(QA[i]).convert("RGB"))))
    CACHE[i] = surf
    if len(CACHE) > 8:
        CACHE.popitem(last=False)
    return surf


def clip_surf(name, t):
    kind, v = CLIPS[name]
    return IMGS[v] if kind == "i" else quadro_surf(src_time(v, t))


def paint(c, name, t, dx=0.0, dy=0.0, alpha=1.0):
    c.save()
    c.set_source_surface(clip_surf(name, t), dx, dy)
    if alpha >= 1:
        c.paint()
    else:
        c.paint_with_alpha(alpha)
    c.restore()


def screen_base(c, t):
    state = SEV[0][4]
    for t0, d, kind, a, b, extra in SEV:
        if t < t0:
            break
        if t < t0 + d:
            u = (t - t0) / d
            e = io3(u)
            if kind == "push":
                paint(c, a, t, -e * FW)
                paint(c, b, t, (1 - e) * FW)
            elif kind == "back":
                paint(c, a, t, e * FW)
                paint(c, b, t, -(1 - e) * FW)
            elif kind == "fade":
                paint(c, a, t)
                paint(c, b, t, alpha=smooth(u))
            elif kind == "scroll":
                delta, topo = extra
                paint(c, b, t)
                c.save()
                c.rectangle(0, topo, FW, FH - topo)
                c.clip()
                paint(c, a, t, 0, -delta * e)
                c.rectangle(0, topo + delta * (1 - e), FW, FH)
                c.clip()
                paint(c, b, t, 0, delta * (1 - e))
                c.restore()
            return
        state = b
    paint(c, state, t)


def focus_flat(c, r, a, rad, color="x_gold", pad=8):
    x0, y0, x1, y1 = r[0] - pad, r[1] - pad, r[2] + pad, r[3] + pad
    for lw, aa in ((44, 0.08), (28, 0.14), (16, 0.24)):
        rrect(c, x0, y0, x1 - x0, y1 - y0, rad)
        col(c, color, a * aa)
        c.set_line_width(lw)
        c.stroke()
    rrect(c, x0, y0, x1 - x0, y1 - y0, rad)
    col(c, color, a)
    c.set_line_width(9)
    c.stroke()


def tap_pt(r, k):
    fx, fy = k[4] if len(k) > 4 else (0.5, 0.55)
    return lerp(r[0], r[2], fx), lerp(r[1], r[3], fy)


def effects(c, t):
    for tr in TRACKS:
        a = out3(prog(t, tr["t_in"], tr["t_in"] + 0.2)) * (1 - prog(t, tr["t_out"] - 0.16, tr["t_out"]))
        if a <= MIN_P:
            continue
        keys = [(k[0], k[1], k[2]) for k in tr["keys"]]
        r = keyed(t, keys)
        sg = tr.get("segue")
        if sg and sg[0] <= t < sg[1]:
            dy = rolagem(src_time(CLIPS[sg[3]][1], t)) * FH_K
            r = (sg[2][0], sg[2][1] - dy, sg[2][2], sg[2][3] - dy)
        pad, rad = 8, tr["rad"]
        # o resto da tela escurece um pouco
        c.save()
        c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        c.rectangle(0, 0, FW, FH)
        rrect(c, r[0] - pad, r[1] - pad, r[2] - r[0] + 2 * pad, r[3] - r[1] + 2 * pad, rad)
        c.set_source_rgba(0.02, 0.05, 0.16, 0.22 * a)
        c.fill()
        c.restore()
        focus_flat(c, r, a, rad, pad=pad)
        # toques: o dedo (círculo) aparece, aperta, solta uma onda e some
        for k in tr["keys"]:
            if not k[3]:
                continue
            tk = k[0]
            fx_, fy_ = tap_pt(k[1], k)
            p = prog(t, tk - 0.02, tk + 0.55)
            if 0 < p < 1:
                c.arc(fx_, fy_, lerp(30, 150, out3(p)), 0, TAU)
                col(c, "x_gold", 0.85 * (1 - p) * a)
                c.set_line_width(10 * (1 - p) + 2)
                c.stroke()
            vis = out3(prog(t, tk - 0.32, tk - 0.12)) * (1 - prog(t, tk + 0.18, tk + 0.4))
            if vis <= MIN_P:
                continue
            press = bump(prog(t, tk - 0.05, tk + 0.17))
            ent = 1 - out3(prog(t, tk - 0.32, tk - 0.06))
            rd = 42 * (1 - 0.25 * press)
            c.arc(fx_ + 70 * ent, fy_ + 60 * ent, rd, 0, TAU)
            c.set_source_rgba(1, 1, 1, 0.62 * a * vis)
            c.fill_preserve()
            c.set_source_rgba(*P["x_ink"], 0.55 * a * vis)
            c.set_line_width(5)
            c.stroke()
    for t0 in SHEENS:  # brilho passando pelo vidro
        p = prog(t, t0, t0 + 0.75)
        if 0 < p < 1:
            x = lerp(-700, FW + 700, io3(p))
            g = cairo.LinearGradient(x - 170, 0, x + 170, 260)
            g.add_color_stop_rgba(0, 1, 1, 1, 0)
            g.add_color_stop_rgba(0.5, 1, 1, 1, 0.24)
            g.add_color_stop_rgba(1, 1, 1, 1, 0)
            c.set_source(g)
            c.paint()


def render_screen(t):
    FC.save()
    screen_base(FC, t)
    FC.restore()
    FC.save()
    effects(FC, t)
    FC.restore()
    FLAT.flush()
    cv2.warpPerspective(FLAT_V, MW, (BX1 - BX0, BY1 - BY0), dst=WARP_V, flags=cv2.INTER_CUBIC,
                        borderMode=cv2.BORDER_REPLICATE)
    WARP.mark_dirty()


# ───────────────────────────── maquininha ─────────────────────────────
PAPER_W, PAPER_H = 330, 420


def ticket(c, t):
    """Ticket impresso: o papel sai de trás da maquininha, em passos curtos como numa impressora térmica."""
    t0 = K["print"]
    if t < t0:
        return
    out = in3(prog(t, K["paper_out"], K["paper_out"] + 0.45))
    if out >= 1:
        return
    n = 10
    p = prog(t, t0, t0 + 0.85) * n
    h = PAPER_H * (math.floor(p) + smooth(p - math.floor(p))) / n
    if h <= 1:
        return
    c.save()
    c.translate(*PAPEL)
    c.rotate(-0.01 if CRESOL else 0.05)
    c.translate(0, -h - 1400 * out)
    w = PAPER_W
    c.move_to(-w / 2, h + 40)
    c.line_to(-w / 2, 8)
    dente = 20
    x = -w / 2
    while x < w / 2:
        c.line_to(x + dente / 2, 0)
        c.line_to(x + dente, 8)
        x += dente
    c.line_to(w / 2, h + 40)
    c.close_path()
    col(c, "white")
    c.fill()
    c.save()
    c.rectangle(-w / 2, 0, w, h + 40)
    c.clip()
    k = 0.5
    fv.festa_logo(c, -471 * k / 2, 22, k)
    font(c, 22, bold=True)
    text(c, "TICKET", 0, 150, "x_sub", align="c", track=5)
    c.set_dash([8, 6])
    for yy in (168, 300):
        c.move_to(-w / 2 + 24, yy)
        c.line_to(w / 2 - 24, yy)
        col(c, "x_sub", 0.7)
        c.set_line_width(2.2)
        c.stroke()
    c.set_dash([])
    font(c, 40, bold=True)
    text(c, "ESPETINHO", 0, 228, "x_ink", align="c")
    font(c, 25)
    text(c, "Ticket 1 de 2", 0, 270, "x_sub", align="c")
    font(c, 25)
    text(c, "Valor", -w / 2 + 26, 342, "x_sub")
    font(c, 25, bold=True)
    text(c, "R$ 8,00", w / 2 - 26, 342, "x_ink", align="r")
    c.restore()
    c.restore()


def draw_device(c, t, pose):
    x, y, s, r = pose
    if y - DCY * s > H + 20:
        return
    c.save()
    c.translate(x, y)
    c.rotate(r)
    c.scale(s, s)
    c.translate(-DCX, -DCY)
    c.save()
    c.translate(-SOMBRA_PAD + 20, -SOMBRA_PAD + 36)
    c.scale(SOMBRA_K, SOMBRA_K)
    c.set_source_surface(SOMBRA, 0, 0)
    c.get_source().set_filter(cairo.FILTER_BILINEAR)
    c.paint()
    c.restore()
    ticket(c, t)
    render_screen(t)
    c.move_to(*QUAD[0])
    for q in QUAD[1:]:
        c.line_to(*q)
    c.close_path()
    c.set_source_surface(WARP, BX0, BY0)
    c.get_source().set_filter(cairo.FILTER_GOOD)
    c.fill()
    c.set_source_surface(MOLD, 0, 0)
    c.get_source().set_filter(cairo.FILTER_GOOD)
    c.paint()
    c.restore()


# ───────────────────────────── notebook com o Cúria Festa na web ─────────────────────────────
def draw_laptop(c, t):
    if t < K["to_int"] or t >= K["sw2"]:
        return
    lx, ly, ls = lap_pose(t)
    a, bx, by = web_view(t)
    c.save()
    c.translate(lx, ly)
    c.scale(ls, ls)
    c.set_source_surface(LAP, 0, 0)
    c.get_source().set_filter(cairo.FILTER_GOOD)
    c.paint()
    c.rectangle(SCR[0], SCR[1], SCR_W, SCR_H)
    c.clip()
    c.set_source_rgb(0.97, 0.976, 0.996)
    c.paint()
    c.save()
    c.translate(bx, by)
    c.scale(a, a)
    c.set_source_surface(WEB, 0, 0)
    c.get_source().set_filter(cairo.FILTER_GOOD)
    c.paint()
    c.restore()
    # destaques no painel: Exportação e Relatórios no menu, depois os cartões do painel
    keys = [(WT(7, "exportações") - 0.05, WEB_EXP, 0.0), (WT(7, "relatórios") - 0.05, WEB_REL, 0.3)]
    # o destaque some antes de a câmera correr pelo painel ("e muito mais")
    ap = out3(prog(t, keys[0][0] - 0.2, keys[0][0])) * (1 - prog(t, WT(7, "muito") - 0.1, WT(7, "muito") + 0.1))
    if ap > MIN_P:
        r = keyed(t, keys)
        x0, y0 = bx + a * r[0], by + a * r[1]
        x1, y1 = bx + a * r[2], by + a * r[3]
        pad = 6 / ls
        c.save()
        c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        c.rectangle(SCR[0], SCR[1], SCR_W, SCR_H)
        rrect(c, x0 - pad, y0 - pad, x1 - x0 + 2 * pad, y1 - y0 + 2 * pad, 14)
        c.set_source_rgba(0.02, 0.05, 0.16, 0.2 * ap)
        c.fill()
        c.restore()
        for lw, aa in ((30, 0.1), (18, 0.18)):
            rrect(c, x0 - pad, y0 - pad, x1 - x0 + 2 * pad, y1 - y0 + 2 * pad, 14)
            col(c, "x_gold", ap * aa)
            c.set_line_width(lw)
            c.stroke()
        rrect(c, x0 - pad, y0 - pad, x1 - x0 + 2 * pad, y1 - y0 + 2 * pad, 14)
        col(c, "x_gold", ap)
        c.set_line_width(7)
        c.stroke()
    c.restore()


def flow_link(c, t, pose):
    """Maquininha <-> notebook: dados indo e voltando, com um selo de sincronização girando no meio."""
    t0 = K["to_int"] + 0.75
    a = out3(prog(t, t0, t0 + 0.4)) * (1 - prog(t, K["sw2"] - 0.25, K["sw2"] - 0.05))
    if a <= MIN_P:
        return
    lx, ly, ls = lap_pose(t)
    if VERT:   # da maquininha (embaixo, à direita) até a base do notebook
        x0, y0 = flat_to_video(pose, FW * 0.35, 0)
        y0 -= 70
        x1, y1 = lx + ls * (SCR[0] + 0.62 * SCR_W), ly + ls * LAP.get_height() - 4
        cx_, cy_ = (x0 + x1) / 2 - 110, (y0 + y1) / 2
    else:
        x0, y0 = flat_to_video(pose, FW, 930)
        x0 += 30
        x1, y1 = lx + ls * SCR[0] + 6, ly + ls * (SCR[1] + 0.55 * SCR_H)
        cx_, cy_ = (x0 + x1) / 2, (y0 + y1) / 2 - 80

    def pt(u):
        mu = 1 - u
        return (mu * mu * x0 + 2 * mu * u * cx_ + u * u * x1, mu * mu * y0 + 2 * mu * u * cy_ + u * u * y1)

    c.save()
    pts = [pt(i / 40) for i in range(41)]
    c.move_to(*pts[0])
    for q in pts[1:]:
        c.line_to(*q)
    c.set_dash([9, 9], -t * 50)
    col(c, "white", 0.55 * a)
    c.set_line_width(3.5)
    c.stroke()
    c.set_dash([])
    for j in range(3):
        u = (t * 0.8 + j / 3) % 1
        x, y = pt(u)
        c.arc(x, y, 8, 0, TAU)
        col(c, "x_cgreen" if CRESOL else "x_green", a * math.sin(PI * u))
        c.fill()
        u = 1 - (t * 0.8 + j / 3 + 0.17) % 1
        x, y = pt(u)
        c.arc(x, y, 6, 0, TAU)
        col(c, "white" if CRESOL else "x_orange", a * math.sin(PI * u))
        c.fill()
    bx, by = pt(0.5)
    e = oback(prog(t, t0, t0 + 0.45), 1.8)
    c.translate(bx, by)
    c.scale(max(e, 0.01), max(e, 0.01))
    c.arc(0, 0, 36, 0, TAU)
    col(c, "white", a)
    c.fill()
    c.arc(0, 0, 36, 0, TAU)
    col(c, "x_orange", a)
    c.set_line_width(4)
    c.stroke()
    c.rotate(t * 2.6)
    c.scale(1.5, 1.5)
    c.push_group()
    icon(c, "refresh", 0, 0, "x_orange2")
    c.pop_group_to_source()
    c.paint_with_alpha(a)
    c.restore()


# ───────────────────────────── grafismos ─────────────────────────────
def navy_now(t):
    return K["sw1"] <= t < K["sw2"]


def glow_rgb(c, x, y, r, rgb_, a):
    g = cairo.RadialGradient(x, y, 0, x, y, r)
    g.add_color_stop_rgba(0, *rgb_, a)
    g.add_color_stop_rgba(1, *rgb_, 0)
    c.set_source(g)
    c.paint()


def laranja(t):
    """Cresol: quanto do laranja forte vai no fundo fora do miolo (do logo do Cúria Festa ao fim do encerramento)."""
    if not CRESOL:
        return 0.0
    return prog(t, K["festa_in"] - 0.45, K["festa_in"] + 0.15) * (1 - prog(t, K["fim"], K["fim"] + 0.5))


def fundo_laranja(c, m, gx, gy):
    c.set_source(GRAD_N)
    c.paint_with_alpha(m)
    glow(c, gx, gy, 760, "x_lhi", 0.10 * m)


def bg(c, t, pose):
    off = (t * 14) % cv.DOT_SP
    if navy_now(t):
        c.set_source(GRAD_N)
        c.paint()
        gx, gy = (180, 1500) if VERT else (300, 950)
        glow(c, gx + 60 * math.cos(t * 0.19), gy + 40 * math.sin(t * 0.23), 700, "x_lhi" if CRESOL else "x_blue",
             0.10 if CRESOL else 0.12)
        glow_rgb(c, pose[0], pose[1] - 60, 780, keyed(t, GLOWS), 0.3)
        c.set_source_surface(DOTS_N, -cv.DOT_SP + off, -cv.DOT_SP + off * 0.5)
        c.mask(DOT_MASK)
    else:
        c.set_source(GRAD_L)
        c.paint()
        (ox, oy), (nx, ny) = ((820, 520), (200, 1500)) if VERT else ((1500, 330), (240, 960))
        glow(c, ox + 70 * math.sin(t * 0.21), oy + 50 * math.cos(t * 0.17), 860, "x_orange", 0.16)
        glow(c, nx + 60 * math.cos(t * 0.19), ny + 40 * math.sin(t * 0.23), 680, *(("white", 0.22) if CRESOL else
                                                                                   ("x_navy2", 0.10)))
        m = laranja(t)
        if m > MIN_P:
            fundo_laranja(c, m, *((180, 1500) if VERT else (300, 950)))
        if m < 1 - MIN_P:
            c.push_group()
            c.set_source_surface(DOTS_L, -cv.DOT_SP + off, -cv.DOT_SP + off * 0.5)
            c.mask(DOT_MASK)
            c.pop_group_to_source()
            c.paint_with_alpha(1 - m)
        if m > MIN_P:
            c.push_group()
            c.set_source_surface(DOTS_N, -cv.DOT_SP + off, -cv.DOT_SP + off * 0.5)
            c.mask(DOT_MASK)
            c.pop_group_to_source()
            c.paint_with_alpha(m)


def rings(c, t, pose):
    """Arcos girando atrás da maquininha, na cor do assunto."""
    x, y, s, _ = pose
    if y > H + 500:
        return
    rgb_ = keyed(t, GLOWS) if navy_now(t) or laranja(t) > 0.5 else P["x_orange"]
    al = 0.42 if navy_now(t) else 0.5 * (1 - prog(t, K["fim"], K["fim"] + 0.45))
    if al <= MIN_P:
        return
    base = 600 * s / 0.68
    d = -1 if x > W / 2 else 1   # lado da coluna de texto
    for k, (rr, sp_, seg, lw) in enumerate(((1.0, 0.16, 2.2, 3.0), (1.13, -0.11, 1.4, 2.0), (1.27, 0.08, 0.9, 1.4))):
        g = cairo.LinearGradient(x + d * base * 0.62, 0, x + d * base * 0.98, 0)
        g.add_color_stop_rgba(0, *rgb_, al * (1 - 0.22 * k))
        g.add_color_stop_rgba(1, *rgb_, 0)
        for j in range(2):
            a0 = t * sp_ + j * PI + k
            c.arc(x, y, base * rr, a0, a0 + seg)
            c.set_source(g)
            c.set_line_width(lw)
            c.set_line_cap(cairo.LINE_CAP_ROUND)
            c.stroke()


def icon(c, name, x, y, color="white"):
    """Ícones de traço de 20 px."""
    novos = ("bars", "cart", "cash", "photo", "grid", "plus", "pix", "coin", "ticket", "open", "out", "in", "calc",
             "list", "pie", "export")
    if name not in novos:
        icon_base(c, name, x, y, color)
        return
    c.save()
    c.translate(x, y)
    c.set_line_width(2.4)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    col(c, color)
    if name == "bars":
        for xx, hh in ((-6.5, 7), (0, 15), (6.5, 10)):
            rrect(c, xx - 2.4, 9 - hh, 4.8, hh, 1.2)
            c.fill()
    elif name == "cart":
        stroke_poly(c, [(-10, -8), (-6.5, -8), (-3.5, 4), (7, 4), (9.5, -4.5), (-5.2, -4.5)], color, 2.3)
        for xx in (-2, 6):
            c.arc(xx, 8, 1.9, 0, TAU)
            c.fill()
    elif name == "cash":
        rrect(c, -10.5, -6.5, 21, 13, 2)
        c.stroke()
        c.arc(0, 0, 3, 0, TAU)
        c.stroke()
    elif name == "photo":
        rrect(c, -10, -8, 20, 16, 2.5)
        c.stroke()
        stroke_poly(c, [(-7, 5), (-2.5, -0.5), (1, 3), (3.5, 0.5), (7.5, 5)], color, 2.0)
        c.arc(4, -3.2, 1.8, 0, TAU)
        c.fill()
    elif name == "grid":
        for xx, yy in ((-9.5, -9.5), (1.5, -9.5), (-9.5, 1.5), (1.5, 1.5)):
            rrect(c, xx, yy, 8, 8, 2)
            c.stroke()
    elif name == "plus":
        stroke_poly(c, [(-8, 0), (8, 0)], color, 3.2)
        stroke_poly(c, [(0, -8), (0, 8)], color, 3.2)
    elif name == "pix":
        stroke_poly(c, [(0, -10), (10, 0), (0, 10), (-10, 0), (0, -10)], color, 2.2)
        c.move_to(0, -4.5)
        c.line_to(4.5, 0)
        c.line_to(0, 4.5)
        c.line_to(-4.5, 0)
        c.close_path()
        c.fill()
    elif name == "coin":
        c.arc(0, 0, 9, 0, TAU)
        c.stroke()
        font(c, 12, bold=True)
        text(c, "$", 0, 4.5, color, align="c")
    elif name == "ticket":
        c.move_to(-10, -6.5)
        c.line_to(10, -6.5)
        c.line_to(10, -2.5)
        c.arc_negative(10, 0, 2.5, -PI / 2, PI / 2)
        c.line_to(10, 6.5)
        c.line_to(-10, 6.5)
        c.line_to(-10, 2.5)
        c.arc_negative(-10, 0, 2.5, PI / 2, -PI / 2)
        c.close_path()
        c.stroke()
        for yy in (-4, 0, 4):
            stroke_poly(c, [(3, yy - 1), (3, yy + 1)], color, 1.8)
    elif name == "open":      # caixa com seta para cima (abertura)
        stroke_poly(c, [(-9, 1), (-9, 9), (9, 9), (9, 1)], color, 2.2)
        stroke_poly(c, [(0, 5), (0, -9)], color, 2.4)
        stroke_poly(c, [(-4, -5), (0, -9), (4, -5)], color, 2.4)
    elif name == "out":       # seta saindo (sangria)
        stroke_poly(c, [(-2, -9), (-9, -9), (-9, 9), (-2, 9)], color, 2.2)
        stroke_poly(c, [(-3, 0), (9, 0)], color, 2.4)
        stroke_poly(c, [(5, -4), (9, 0), (5, 4)], color, 2.4)
    elif name == "in":        # seta entrando (aporte)
        stroke_poly(c, [(2, -9), (9, -9), (9, 9), (2, 9)], color, 2.2)
        stroke_poly(c, [(-9, 0), (3, 0)], color, 2.4)
        stroke_poly(c, [(-1, -4), (3, 0), (-1, 4)], color, 2.4)
    elif name == "calc":
        rrect(c, -8, -10, 16, 20, 2.5)
        c.stroke()
        c.rectangle(-4.5, -6.5, 9, 3.5)
        c.fill()
        for xx in (-3.5, 0, 3.5):
            for yy in (1.5, 5.5):
                c.arc(xx, yy, 1.1, 0, TAU)
                c.fill()
    elif name == "list":
        for yy in (-6, 0, 6):
            c.arc(-7, yy, 1.6, 0, TAU)
            c.fill()
            stroke_poly(c, [(-2.5, yy), (9, yy)], color, 2.2)
    elif name == "pie":
        c.set_line_width(4)
        c.arc(0, 0, 7.5, -PI / 2, PI * 0.9)
        c.stroke()
        c.set_line_width(2)
        c.arc(0, 0, 7.5, PI * 1.05, PI * 1.4)
        c.stroke()
    elif name == "export":
        stroke_poly(c, [(-9, 2), (-9, 9), (9, 9), (9, 2)], color, 2.2)
        stroke_poly(c, [(0, 4), (0, -9)], color, 2.4)
        stroke_poly(c, [(-4, -5), (0, -9), (4, -5)], color, 2.4)
    c.restore()


def chip(c, x, y, label, ic, icol, t, t0, size=29, src=None, light=False, h=72, logo=None):
    """Etiqueta com ícone em círculo colorido; (x, y) é a ponta esquerda, no meio da altura. Com src (um ponto do vídeo:
    o elemento destacado na tela), ela sai pequena de lá e voa num arco até o lugar dela."""
    dur = 0.55 if src else 0.42
    p = prog(t, t0, t0 + dur)
    if p <= MIN_P:
        return
    font(c, size, bold=True)
    w = adv(c, label) + h + 34
    lh = size * 1.1                       # altura do logo da Cresol na etiqueta
    if logo is not None:
        w += 18 + lh * crl.LARG_H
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
        c.scale(max(e, 0.01), max(e, 0.01))
        alpha = min(1.0, p * 2.5)
    c.push_group()
    shadow(c, 0, -h / 2, w, h, h / 2, 16, 0.2 if light else 0.4, 8)
    rrect(c, 0, -h / 2, w, h, h / 2)
    col(c, "white" if light else "x_card")
    c.fill_preserve()
    col(c, "x_lline" if light else "x_line")
    c.set_line_width(1.5)
    c.stroke()
    c.arc(h / 2 + 1, 0, h / 2 - 10, 0, TAU)
    col(c, icol)
    c.fill()
    c.save()
    c.translate(h / 2 + 1, 0)
    c.scale(h / 62, h / 62)
    icon(c, ic, 0, 0)
    c.restore()
    text(c, label, h + 2, size * 0.36, "x_ink" if light else "x_text")
    if logo is not None:
        q = prog(t, logo, logo + 0.35)
        if q > MIN_P:
            lx = h + 2 + adv(c, label) + 18
            e = oback(q, 1.6)
            c.save()
            c.translate(lx + lh * crl.LARG_H / 2, 0)
            c.scale(e, e)
            crl.horizontal(c, -lh * crl.LARG_H / 2, -lh / 2, lh, "cor" if light else "branco", min(1.0, q * 2))
            c.restore()
    c.pop_group_to_source()
    c.paint_with_alpha(alpha)
    c.restore()


_SRC = {}   # de onde cada etiqueta sai (calculado uma vez por processo)


def chip_src(r, tc):
    if r is None:
        return None
    key = (tuple(r), round(tc, 3))
    if key not in _SRC:
        _SRC[key] = flat_to_video(device_pose(tc), (r[0] + r[2]) / 2, (r[1] + r[3]) / 2)
    return _SRC[key]


TX_L, TX_R = 110, 1065


def sections(c, t):
    for s in SECTIONS:
        t0, t1 = s["t0"], s["t1"]
        if t < t0 or t > t1:
            continue
        a = 1 - prog(t, t1 - 0.25, t1)
        if a <= MIN_P:
            continue
        tx = TX_L if s["side"] == "L" else TX_R
        maxw = (870 if s["side"] == "L" else W - TX_R - 110)
        smax, slot = 68.0, 88
        if VERT:   # em cima da maquininha, sempre à esquerda
            tx, maxw, smax, slot = 80, W - 160, 64.0, (94 if len(s["chips"]) <= 4 else 88)
        font(c, smax, bold=True)
        size = min(smax, smax * maxw / max(adv(c, ln) for ln in s["head"]))
        n = len(s["chips"])
        alt = size * (1.02 + 1.18 * (len(s["head"]) - 1))   # altura do título (1 ou 2 linhas)
        block = 49 + 34 + alt + 46 + n * slot
        top = 150 if VERT else (H - block) / 2 + 10
        c.push_group()
        c.translate((-60 if s["side"] == "L" else 60) * prog(t, t1 - 0.25, t1), 0)
        g0, g1 = ("x_cgreen", "x_cgreen2") if CRESOL else s["g"]
        pill(c, tx, top, s["tag"], g0, g1, t, t0, size=24)
        head_lines(c, s["head"], tx, top + 49 + 34 + size * 0.8, size, size * 1.18, "white", t, t0 + 0.1)
        y = top + 49 + 34 + alt + 46 + 36
        for k, (tc, ic, label, icol, r, *extra) in enumerate(s["chips"]):
            chip(c, tx, y + k * slot, label, ic, icol, t, tc, src=chip_src(r, tc), light=CRESOL,
                 **(extra[0] if extra else {}))
        c.pop_group_to_source()
        c.paint_with_alpha(a)


def integration(c, t):
    """Integração: título em cima do notebook e as etiquetas embaixo dele (saindo dos itens destacados na web)."""
    t0 = K["to_int"] + 0.35
    if t < t0 or t >= K["sw2"]:
        return
    a = 1 - prog(t, K["sw2"] - 0.3, K["sw2"] - 0.05)
    c.push_group()
    if VERT:
        tx = 80
        pill(c, tx, 150, "INTEGRAÇÃO", *(("x_cgreen", "x_cgreen2") if CRESOL else ("x_orange", "x_orange2")), t, t0,
             size=24)
        head_lines(c, ["Integrado ao Cúria", "Festa na web"], tx, 150 + 49 + 34 + 60 * 0.8, 60, 71, "white", t,
                   t0 + 0.1)
    else:
        tx = L_POSE[0] + L_POSE[2] * SCR[0]
        pill(c, tx, 22, "INTEGRAÇÃO", *(("x_cgreen", "x_cgreen2") if CRESOL else ("x_orange", "x_orange2")), t,
             t0, size=22)
        head_lines(c, ["Integrado ao Cúria Festa na web"], tx, 118, 50, 60, "white", t, t0 + 0.1)
    items = [(WT(7, "exportações") - 0.05, "export", "Exportações", "x_orange", WEB_EXP),
             (WT(7, "relatórios") - 0.05, "doc", "Relatórios", "x_blue", WEB_REL),
             (WT(7, "muito") + 0.45, "bars", "Painel do evento", "x_green", WEB_KPI)]
    font(c, 24, bold=True)
    ws = [adv(c, lab) + 60 + 34 for _, _, lab, _, _ in items]
    x = L_POSE[0] + L_POSE[2] * (SCR[0] + SCR[2]) / 2 - (sum(ws) + 16 * 2) / 2
    for k, ((tc, ic, lab, cc, r), w) in enumerate(zip(items, ws)):
        src = web_to_video(tc, (r[0] + r[2]) / 2, (r[1] + r[3]) / 2)
        if VERT:   # uma embaixo da outra, à esquerda da maquininha
            chip(c, 80, 1130 + 80 * k, lab, ic, cc, t, tc, size=26, src=src, h=64, light=CRESOL)
            continue
        chip(c, x, 1000, lab, ic, cc, t, tc, size=24, src=src, h=60, light=CRESOL)
        x += w + 16
    c.pop_group_to_source()
    c.paint_with_alpha(a)


# ───────────────────────────── marca Cúria Online e logo do Cúria Festa ─────────────────────────────
CL_S, CL_TOPO = 1.25, 120           # logo vertical da Cúria na abertura (escala e topo)
CL_FIM_S, CL_FIM_TOPO = 1.08, 140   # e no encerramento
if VERT:
    CL_TOPO, CL_FIM_TOPO = 600, 620


def apresenta(c, t, a=1.0, dy=0.0):
    """"apresenta", embaixo da logo da Cúria, com dois traços dourados."""
    p = prog(t, K["apresenta"], K["apresenta"] + 0.45)
    if p <= MIN_P or a <= MIN_P:
        return
    _, h = cm.GEO["tamanho"]
    y = CL_TOPO + h * CL_S + 78 + dy + 14 * (1 - out3(p))
    al = out3(p) * a
    font(c, 40)
    tr = 9
    w = cv.twidth(c, "apresenta", tr)
    text(c, "apresenta", W / 2, y, "x_sub", al, align="c", track=tr)
    L = 70 * out3(p)
    for sg in (-1, 1):
        x0 = W / 2 + sg * (w / 2 + 28)
        c.move_to(x0, y - 13)
        c.line_to(x0 + sg * L, y - 13)
        col(c, "x_orange", al)
        c.set_line_width(3)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.stroke()


def curia_abertura(c, t):
    """"Cúria Online apresenta": a logo da Cúria se monta e depois voa para o selo do canto."""
    if t >= K["voa"] + 0.62:
        return
    w, h = cm.GEO["tamanho"]
    x, y = W / 2 - w * CL_S / 2, CL_TOPO
    cxl, cyl = cm.GEO["centro"]
    v = io3(prog(t, K["voa"], K["voa"] + 0.6))
    gl = prog(t, K["c_toque"], K["c_toque"] + 0.6) * (1 - v)
    if gl > MIN_P:  # brilho quente atrás da logo depois do toque
        glow(c, x + CL_S * cxl, y + CL_S * cyl, 560, "x_orange", 0.16 * gl)
    if v <= 0:
        m = dict(redemoinho=K["c_redemoinho"], figuras=K["c_figuras"], toque=K["c_toque"], onda=K["c_onda"],
                 sub=K["c_sub"])
        cm.abertura(c, t, m, x, y, CL_S)
        cm.particulas(c, t, W / 2, y + CL_S * h * 0.45, 360, K["c_toque"] + 0.2)
        apresenta(c, t)
        return
    bx, by, bw, bh = cm.SELO
    s = lerp(CL_S, 0.22, v)
    cx_ = lerp(W / 2, bx + bw / 2, v)
    cy_ = lerp(y + CL_S * h / 2, by + bh / 2, v)
    cm.logo_v(c, cx_ - w * s / 2, cy_ - h * s / 2, s, a=1 - prog(v, 0.55, 1.0))
    apresenta(c, t, a=1 - prog(v, 0, 0.35), dy=40 * v)


def selo_curia(c, t):
    """Selo "um produto Cúria Online" no canto durante o vídeo, com um brilho passando de tempos em tempos."""
    t0, t1 = K["voa"] + 0.35, K["fim"]
    if t < t0 or t > t1 + 0.3:
        return
    p = prog(t, t0, t0 + 0.3)
    a = min(1.0, p * 1.6) * (1 - prog(t, t1, t1 + 0.15))
    if a <= MIN_P:
        return
    bx, by, bw, bh = cm.SELO
    e = oback(p, 1.6) if p < 1 else 1.0
    c.save()
    c.translate(bx + bw / 2, by + bh / 2)
    c.scale(max(e, 0.01), max(e, 0.01))
    c.translate(-(bx + bw / 2), -(by + bh / 2))
    cm.selo(c, t, a, [t0 + 1.2 + 6.5 * k for k in range(10)])
    c.restore()


def final(c, t):
    """Encerramento da marca: o selo volta para o centro, vira a logo vertical e o bordão entra com a fala."""
    if t < K["fim"]:
        return
    w, h = cm.GEO["tamanho"]
    bx, by, bw, bh = cm.SELO
    v = io3(prog(t, K["fim"], K["fim"] + 0.65))
    s = lerp(0.22, CL_FIM_S, v)
    y1 = CL_FIM_TOPO
    cx_ = lerp(bx + bw / 2, W / 2, v)
    cy_ = lerp(by + bh / 2, y1 + h * CL_FIM_S / 2, v)
    x, y = cx_ - w * s / 2, cy_ - h * s / 2
    cxl, cyl = cm.GEO["centro"]
    pousa = K["fim"] + 0.62
    gl = prog(t, pousa - 0.2, pousa + 0.5)
    if gl > MIN_P:
        glow(c, x + s * cxl, y + s * cyl, 560, "x_orange", 0.16 * gl)
    cm.ondas(c, t, pousa, x + s * cxl, y + s * cyl, s)
    cm.particulas(c, t, W / 2, y1 + h * CL_FIM_S * 0.45, 380, pousa, seed=9)
    cm.logo_v(c, x, y, s, a=min(1.0, 0.45 + 3 * v))
    cm.clarao(c, t, pousa - 0.05, x + s * cxl, y + s * cyl, s * 0.55)
    cm.brilho_logo(c, x, y, s, prog(t, DUR - 1.45, DUR - 0.6))
    # bordão: "Missão de servir a Igreja", com "servir a Igreja" em dourado
    wf = FIM["fala"]["palavras"]
    yb = y1 + h * CL_FIM_S + 92
    it = [(s_, FIM["M"] + wf[2 + k]["ini"], cor, True) for k, (s_, cor) in enumerate(
        [("Missão", "x_ink"), ("de", "x_ink"), ("servir", "x_orange2"), ("a", "x_orange2"), ("Igreja", "x_orange2")])]
    synced_words(c, it, W / 2, yb, 62, t)
    q = prog(t, FIM["M"] + wf[-1]["ini"] + 0.15, FIM["M"] + wf[-1]["ini"] + 0.75)
    if q > MIN_P:  # traço dourado embaixo do bordão
        L = 300 * out3(q)
        c.move_to(W / 2 - L, yb + 34)
        c.line_to(W / 2 + L, yb + 34)
        col(c, "x_orange", 0.9)
        c.set_line_width(4)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.stroke()


def festa_logo_c(c, x, y, s, cross=1.0, word=1.0, sub=1.0, a=1.0, branca=False):
    """Logo do Cúria Festa; com branca=True a cruz (laranja no original) sai branca, para aparecer no fundo laranja."""
    if not branca:
        fv.festa_logo(c, x, y, s, cross, word, sub, a=a)
        return
    fv.festa_logo(c, x, y, s, 0.0, word, sub, a=a)
    if cross <= MIN_P:
        return
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    c.translate(229, 66 - 70 * (1 - min(cross, 1.0)))
    c.scale(cross, cross)
    c.rotate(-0.35 * (1 - min(cross, 1.0)))
    c.translate(-229, -66)
    c.scale(1 / fv.LK, 1 / fv.LK)
    c.set_source_rgba(1, 1, 1, clamp(min(1.0, cross * 1.4) * a))
    c.mask_surface(fv.LOGO_O, 0, 0)
    c.restore()


def festa_logo_anim(c, x, y, s, t, t0, a=1.0):
    """Logo do Cúria Festa se montando a partir de t0: a cruz cai, o nome aparece e o subtítulo sobe."""
    cross = oback(prog(t, t0, t0 + 0.55), 1.8)
    word = out3(prog(t, t0 + 0.12, t0 + 0.75))
    sub = out3(prog(t, t0 + 0.45, t0 + 0.9))
    festa_logo_c(c, x, y, s, cross, word, sub, a=a, branca=laranja(t) > 0.5)


def intro(c, t):
    """Abertura: "Cúria Online apresenta", o logo do Cúria Festa se monta e a frase entra com a fala; quando a
    maquininha entra, o bloco vai para a coluna da esquerda."""
    if t >= K["sw1"]:
        return
    curia_abertura(c, t)
    f0 = K["festa_in"]
    if t < f0:
        return
    m = io3(prog(t, K["dev_in"], K["dev_in"] + 0.8))
    k = lerp(1.0, 0.8, m)
    cy0 = 420
    c.save()
    if VERT:   # no meio da tela; quando a maquininha sobe, o bloco vai para cima
        c.translate(W / 2, lerp(cy0 + 550, cy0 - 10, m))
    else:
        c.translate(lerp(W / 2, COL_X, m), cy0 + lerp(0, -10, m))
    c.scale(k, k)
    c.translate(-W / 2, -cy0)
    s = 1.45
    lx, ly = W / 2 - 471 * s / 2, 160
    gl = prog(t, f0, f0 + 0.5) * (1 - prog(t, f0 + 1.0, f0 + 2.2))
    if gl > MIN_P:
        glow(c, lx + 229 * s, ly + 66 * s, 300, "x_orange", 0.22 * gl)
    festa_logo_anim(c, lx, ly, s, t, f0)
    fv.logo_shine(c, lx, ly, s, prog(t, f0 + 0.95, f0 + 1.6))
    w_ = FALAS[0]["palavras"]
    it = [(s_, M[0] + w_[j]["ini"], cor_txt(t), True) for j, s_ in enumerate(
        ["As", "vendas", "da", "sua", "festa", "paroquial,"])]
    synced_words(c, it, W / 2, 580, 50 if VERT else 58, t)
    it = [(s_, M[0] + w_[6 + j]["ini"], cor_sub(t), False) for j, s_ in enumerate(["direto", "na", "maquininha"])]
    synced_words(c, it, W / 2, 648 if VERT else 654, 40 if VERT else 44, t)
    c.restore()


def parceria(c, cx, y, t, t0, size=30, lh=62, cor="x_sub", modo="cor"):
    """"Em parceria com" e o logo da Cresol, centrados em cx (y = meio da linha)."""
    p = prog(t, t0, t0 + 0.5)
    if p <= MIN_P:
        return
    font(c, size)
    tw = adv(c, "Em parceria com")
    lw = lh * crl.LARG_H
    x0 = cx - (tw + 20 + lw) / 2
    c.save()
    c.translate(0, 16 * (1 - out3(p)))
    text(c, "Em parceria com", x0, y + size * 0.36, cor, out3(p))
    crl.horizontal(c, x0 + tw + 20, y - lh / 2, lh, modo, out3(p))
    c.restore()


def cor_txt(t, escura="x_ink"):
    """Texto das partes do Cúria Festa: escuro no fundo claro, branco no laranja (Cresol)."""
    return "white" if laranja(t) > 0.5 else escura


def cor_sub(t):
    return "#FFEBD6" if laranja(t) > 0.5 else "x_sub"


RECAP = [("Vendas", "cart", "x_orange"), ("Pagamentos", "card", "x_blue"), ("Caixa", "cash", "x_teal"),
         ("Relatórios", "bars", "x_violet")]


def outro(c, t):
    if t < K["sw2"]:
        return
    sai = prog(t, K["fim"], K["fim"] + 0.35)   # sai para o encerramento da marca
    if sai >= 1:
        return
    c.push_group()
    c.translate(-90 * io3(sai), 40 if VERT else 0)   # vertical: o bloco em cima, centralizado
    w_ = FALAS[7]["palavras"]
    s = 1.2
    lx, ly = COL_X - 471 * s / 2, 150
    festa_logo_anim(c, lx, ly, s, t, M[7] + w_[0]["ini"] - 0.08)
    fv.logo_shine(c, lx, ly, s, prog(t, M[7] + w_[1]["ini"] + 0.6, M[7] + w_[1]["ini"] + 1.3))
    it = [(s_, M[7] + w_[2 + j]["ini"], cor_txt(t), True) for j, s_ in enumerate(["Mais", "agilidade", "e",
                                                                                     "controle"])]
    synced_words(c, it, COL_X, 488, 60, t)
    it = [(s_, M[7] + w_[6 + j]["ini"], cor_sub(t), False) for j, s_ in enumerate(["na", "festa", "da", "sua",
                                                                                 "paróquia"])]
    synced_words(c, it, COL_X, 556, 40, t)
    tc = M[7] + w_[5]["ini"] + 0.05
    font(c, 29, bold=True)
    ws = [adv(c, x[0]) + 106 for x in RECAP]
    gap = 22
    for row, (i0, i1) in enumerate(((0, 1), (2, 3))):
        tw = ws[i0] + gap + ws[i1]
        x = COL_X - tw / 2
        for i in (i0, i1):
            lab, ic, cc = RECAP[i]
            chip(c, x, 680 + row * 84, lab, ic, cc, t, tc + i * 0.18, light=True)
            x += ws[i] + gap
    if CRESOL:
        parceria(c, COL_X, 880, t, tc + 0.9, cor=cor_sub(t), modo="branco" if laranja(t) > 0.5 else "cor")
    c.pop_group_to_source()
    c.paint_with_alpha(1 - sai)


CAPA = os.environ.get("CURIA_CAPA") == "1"     # --capa: o 1º quadro do vídeo é a capa (os processos herdam)


def frame(c, t):
    c.new_path()
    if CAPA and t < 0.5 / FPS:
        capa(c)
        return
    pose = device_pose(t)
    bg(c, t, pose)
    rings(c, t, pose)
    intro(c, t)
    draw_laptop(c, t)
    draw_device(c, t, pose)
    flow_link(c, t, pose)
    sections(c, t)
    integration(c, t)
    outro(c, t)
    final(c, t)
    if CRESOL:
        sweep(c, t, K["sw1"], 1, ("x_cgreen", "x_corange", "x_hi"))
        sweep(c, t, K["sw2"], -1, ("x_cgreen", "x_corange", "white"))
    else:
        sweep(c, t, K["sw1"], 1, ("x_orange", "x_navy2", "x_hi"))
        sweep(c, t, K["sw2"], -1, ("x_navy2", "x_orange", "white"))
    selo_curia(c, t)


# ───────────────────────────── capa ─────────────────────────────
def capa(c):
    """Capa do vídeo: fundo claro (Cresol: o laranja do miolo), logo do Cúria Festa, a frase, as etiquetas e a maquininha com o pedido na tela."""
    t = K["sw2"] + 1.0                      # tela com o pedido montado (cat3), sem destaques
    c.set_source(GRAD_L)
    c.paint()
    if CRESOL:     # Cresol: o laranja do miolo, texto branco
        fundo_laranja(c, 1.0, *((180, 1500) if VERT else (300, 950)))
        c.set_source_surface(DOTS_N, -cv.DOT_SP, -cv.DOT_SP)
    else:
        if VERT:
            glow(c, 860, 520, 900, "x_orange", 0.22)
            glow(c, 200, 1500, 700, "x_navy2", 0.10)
        else:
            glow(c, 1450, 300, 900, "x_orange", 0.22)
            glow(c, 240, 960, 680, "x_navy2", 0.10)
        c.set_source_surface(DOTS_L, -cv.DOT_SP, -cv.DOT_SP)
    c.mask(DOT_MASK)
    anel, txt = ("white", "white") if CRESOL else ("x_orange", "x_ink")
    if VERT:
        pose, cx, y0 = (540, 1650, 0.66, 0.0), W / 2, 150
    else:
        pose, cx, y0 = (1395, 560, 0.62, 0.0), 600, 150
    # anéis e brilho atrás da maquininha
    for k, rr in enumerate((1.0, 1.14, 1.29)):
        c.arc(pose[0], pose[1], 600 * pose[2] / 0.68 * rr, 0, TAU)
        col(c, anel, 0.20 - 0.05 * k)
        c.set_line_width(3 - k * 0.7)
        c.stroke()
    glow(c, pose[0], pose[1] - 80, 720, "x_lhi" if CRESOL else "x_orange", 0.18 if CRESOL else 0.25)
    draw_device(c, t, pose)
    s = 1.25 if VERT else 1.35
    festa_logo_c(c, cx - 471 * s / 2, y0, s, branca=CRESOL)
    yl = y0 + 178 * s + 90
    font(c, 64 if VERT else 66, bold=True)
    for j, ln in enumerate(["Vendas da festa", "na maquininha"]):
        text(c, ln, cx, yl + j * 78, txt, align="c")
    itens = [("Pix dinâmico gratuito", "pix", "x_teal", True), ("Crédito e débito", "card", "x_blue", False),
             ("Caixa e relatórios", "bars", "x_violet", False)] if CRESOL else \
        [("Pix e cartões", "card", "x_blue", False), ("Caixa e relatórios", "bars", "x_violet", False)]
    yc = yl + 78 + 100
    font(c, 29, bold=True)
    for k, (lab, ic, cc, lg) in enumerate(itens):
        w = adv(c, lab) + 106 + (18 + 29 * 1.1 * crl.LARG_H if lg else 0)
        chip(c, cx - w / 2, yc + k * 86, lab, ic, cc, 10.0, 0.0, light=True, logo=0.0 if lg else None)
    if CRESOL:
        parceria(c, cx, yc + len(itens) * 86 + 40, 10.0, 0.0, cor="#FFEBD6", modo="branco")
    bx, by, bw, bh = cm.SELO
    cm.selo(c, 10.0, 1.0)


# ───────────────────────────── trilha sonora ─────────────────────────────
TP_MAX = -1.5  # teto de true peak da trilha (o AAC acrescenta alguns décimos)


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
        sig[len(sig) - tail:] *= np.linspace(1, 0, tail)  # sem corte seco no fim (evita estalo)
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
        k = np.arange(int(1.5 * SR)) / SR
        ph = TAU * np.cumsum(34 + 60 * np.exp(-k / 0.09)) / SR
        return np.sin(ph) * np.exp(-k / 0.52) * np.minimum(1, k / 0.004)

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

    def splash():
        """Respingos: ruído em faixa média que morre rápido."""
        k = np.arange(int(0.45 * SR)) / SR
        nz = rng.standard_normal(len(k))
        bp = np.convolve(nz, np.ones(3) / 3, "same") - np.convolve(nz, np.ones(11) / 11, "same")
        bp /= np.max(np.abs(bp)) + 1e-9
        return bp * np.exp(-k / 0.09) * np.minimum(1, k / 0.004)

    def tap():
        k = np.arange(int(0.05 * SR)) / SR
        body = np.sin(TAU * 1800 * k) * np.exp(-k / 0.006)
        nz = np.diff(rng.standard_normal(len(k) + 1))
        return 0.4 * nz * np.exp(-k / 0.002) + 0.6 * body

    def printer(dur):
        k = np.arange(int(dur * SR)) / SR
        hp = np.diff(rng.standard_normal(len(k) + 1))
        am = 0.55 + 0.45 * np.sign(np.sin(TAU * 42 * k))
        env = np.minimum(1, k / 0.02) * np.minimum(1, (dur - k) / 0.05)
        return (0.5 * hp + 0.3 * np.sin(TAU * 1500 * k)) * am * env

    # ── música do Cúria Festa: 104 bpm, G – D – Em – C
    beat = 60 / 104
    bar = 4 * beat
    chords = {"G": [55, 59, 62, 67], "D": [50, 57, 62, 66], "Em": [52, 59, 64, 67], "C": [48, 55, 60, 64]}
    arp = {"G": [67, 71, 74, 79], "D": [66, 69, 74, 78], "Em": [64, 67, 71, 76], "C": [64, 67, 72, 76]}
    roots = {"G": 43, "D": 38, "Em": 40, "C": 36}
    seq = ["G", "D", "Em", "C"]
    t_end = K["end_all"]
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
        if b >= 2:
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
            music[side] += (np.sin(ph) + 0.2 * np.sin(2 * ph)) * e_ * 0.04
    for i, m in enumerate((79, 83, 86, 91)):
        add(music, pluck(m, 0.6, 1.6), t_end + 0.62 + i * 0.09, 0.11, -0.3 + i * 0.2)

    # ── efeitos
    # abertura da marca: redemoinho, as figuras chegando, o toque (clarão), a fita e o voo para o selo
    add(sfx, whoosh(1.3, 0.9, 200, 6000), K["c_redemoinho"], 0.2)
    add(sfx, whoosh(0.8, 0.6, 300, 5000), K["c_figuras"], 0.12, -0.3)
    add(sfx, whoosh(0.8, 0.6, 300, 5000), K["c_figuras"] + 0.05, 0.12, 0.3)
    add(sfx, boom(), K["c_toque"], 0.24)
    for i, mm in enumerate((76, 83, 88, 91)):
        add(sfx, bell(mm, 2.4), K["c_toque"] + 0.04 + i * 0.05, 0.07 - 0.01 * i, -0.3 + 0.2 * i)
    # a onda líquida atravessa da esquerda para a direita e se desfaz em respingos
    add(sfx, whoosh(0.75, 0.32, 160, 3200), K["c_onda"] - 0.02, 0.13, -0.5)
    add(sfx, whoosh(0.8, 0.36, 200, 3800), K["c_onda"] + 0.16, 0.11, 0.45)
    add(sfx, splash(), K["c_onda"] + 0.55, 0.05, 0.2)
    add(sfx, blip(86, 0.07), K["c_sub"] + 0.1, 0.04)
    add(sfx, whoosh(0.6, 0.3, 400, 6000), K["voa"], 0.12, 0.4)
    add(sfx, blip(88, 0.06), K["voa"] + 0.55, 0.05, 0.6)     # o selo chega ao canto
    add(sfx, bell(79), K["festa_in"] + 0.15, 0.1, -0.2)       # logo do Cúria Festa
    add(sfx, bell(86), K["festa_in"] + 0.27, 0.05, 0.25)
    add(sfx, whoosh(0.95, 0.7, 200, 5000), K["dev_in"], 0.2, 0.3)
    add(sfx, boom(), K["dev_in"] + 0.8, 0.1)
    # encerramento da marca
    add(sfx, whoosh(0.9, 0.5, 200, 6000), K["fim"], 0.2, -0.3)
    add(sfx, boom(), K["fim"] + 0.62, 0.24)
    for i, mm in enumerate((74, 81, 86, 90)):
        add(sfx, bell(mm, 2.6), K["fim"] + 0.66 + i * 0.06, 0.08 - 0.012 * i, -0.3 + 0.2 * i)
    for tc in (K["sw1"], K["sw2"]):
        add(sfx, whoosh(0.9, 0.42, 200, 6500), tc - 0.42, 0.24)
        add(sfx, boom(), tc, 0.2)
    add(sfx, bell(79), K["sw2"] + 0.1, 0.12, -0.2)
    add(sfx, bell(86), K["sw2"] + 0.16, 0.06, 0.2)
    for t0, d, kind, *_ in SEV[1:]:
        if kind in ("push", "back"):
            add(sfx, whoosh(0.5, 0.26, 300, 4000), t0 - 0.06, 0.09)
        elif kind == "scroll":
            add(sfx, whoosh(0.55, d * 0.5, 200, 2500), t0, 0.07)
        elif kind == "fade":
            add(sfx, whoosh(0.45, 0.24, 400, 5000), t0 - 0.04, 0.06)
    for tc in (K["to_pag"], K["to_caixa"], K["to_rec"], K["to_int"]):   # a maquininha atravessa a tela
        add(sfx, whoosh(0.8, 0.42, 250, 6000), tc, 0.14)
    pr = random.Random(5)
    for tr in TRACKS:  # um toque e um "blip" por toque na tela; um "blip" mais suave nos destaques
        for k in tr["keys"]:
            if k[3]:
                add(sfx, tap(), k[0], 0.16, 0.1)
                add(sfx, blip(pr.choice([78, 81, 83, 86])), k[0] - 0.02, 0.04, pr.uniform(-0.3, 0.3))
    add(sfx, blip(84, 0.07), K["modal"] + 0.1, 0.05)                      # confirmação
    for i, m in enumerate((72, 79, 84, 88)):                               # pagamento realizado
        add(sfx, bell(m, 2.2), K["suc"] + 0.25 + i * 0.06, 0.07, -0.3 + 0.2 * i)
    add(sfx, printer(0.95), K["print"], 0.05, 0.15)
    add(sfx, whoosh(0.4, 0.2, 800, 7000), K["paper_out"], 0.08, 0.2)
    for s in SECTIONS:
        for tc, *_ in s["chips"]:
            add(sfx, blip(pr.choice([81, 83, 86]), 0.05), tc + 0.05, 0.025, 0.2)
    for w_ in ("exportações", "relatórios"):
        add(sfx, blip(pr.choice([81, 84, 88]), 0.06), WT(7, w_), 0.035, 0.1)
    add(sfx, blip(86, 0.06), WT(7, "muito") + 0.45, 0.035, 0.1)
    tc8 = M[7] + FALAS[7]["palavras"][5]["ini"] + 0.05
    for i in range(4):
        add(sfx, blip((78, 81, 83, 86)[i], 0.05), tc8 + i * 0.18 + 0.05, 0.04, -0.4 + 0.27 * i)

    # ── narração
    vo = np.zeros(n)
    todas = ([(ABRE["fala"], ABRE["M"], ABRE["T"], ABRE["E"])] + [(fa, M[i], T[i], E[i]) for i, fa in enumerate(FALAS)]
             + [(FIM["fala"], FIM["M"], FIM["T"], FIM["E"])])
    for fa, m_, _, _ in todas:
        x = decode(os.path.join(vo_dir, fa["arquivo"]))
        i0 = int(round(m_ * SR))
        x = x[: n - i0]
        vo[i0:i0 + len(x)] += x
    act = np.zeros(n)
    for _, _, t_, e_ in todas:
        act[int((t_ - 0.1) * SR):int((e_ + 0.15) * SR)] = 1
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
    ir_n = int(1.5 * SR)
    kk = np.arange(ir_n) / SR
    size = 1 << int(math.ceil(math.log2(n + ir_n)))
    wet = np.zeros_like(bus)
    for side in (0, 1):
        ir = rng.standard_normal(ir_n) * np.exp(-kk / 0.36)
        ir /= math.sqrt(np.sum(ir ** 2))
        wet[side] = np.fft.irfft(np.fft.rfft(bus[side], size) * np.fft.rfft(ir, size), size)[:n]
    mix = bus + 0.21 * wet + vo[None, :]
    mix *= np.minimum(1, tt / 0.02) * (1 - smooth((tt - (DUR - 1.2)) / 1.2))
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
    rng = np.random.default_rng(1400 + k)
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
                                                  "curia-festa-maquininha.mp4"))
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--stills", default="")
    ap.add_argument("--dir", default=".")
    ap.add_argument("--audio", default="", help="só gera a trilha neste .wav")
    ap.add_argument("--vertical", action="store_true", help="1080x1920 (lido antes dos imports)")
    ap.add_argument("--cresol", action="store_true", help="versão Cresol (lido antes dos imports)")
    ap.add_argument("--thumb", default="", help="só grava a capa neste .png")
    ap.add_argument("--capa", action="store_true", help="o 1º quadro do vídeo é a capa")
    args = ap.parse_args()
    load_assets(args.imagens, args.vo)
    if args.audio:
        l0, l1, pk = synth_audio(args.vo, args.audio)
        print(f"áudio: {l0:.1f} → {l1:.1f} LUFS, pico {pk:.3f}")
        return
    global CAPA
    if args.capa:
        CAPA = True
        os.environ["CURIA_CAPA"] = "1"
    if args.thumb:
        surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
        c = cairo.Context(surf)
        capa(c)
        surf.write_to_png(args.thumb)
        print("capa:", args.thumb)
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
        print(f"duração {DUR:.2f}s | marcos:", ", ".join(f"{k}={v:.2f}" for k, v in K.items()))
        print("falas:", ", ".join(f"{a:.2f}-{b:.2f}" for a, b in zip([ABRE["T"]] + T + [FIM["T"]],
                                                                     [ABRE["E"]] + E + [FIM["E"]])))
        return
    tmp = tempfile.mkdtemp(prefix="festa_maq_video_")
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
    print("ok:", args.out, "| partes em", tmp)


if __name__ == "__main__":
    main()
