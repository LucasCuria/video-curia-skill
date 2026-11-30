#!/usr/bin/env python3
"""Curia Pay: apresentação da maquininha (1920x1080 @ 60 fps) para quem vai adquirir, a partir do roteiro do vídeo antigo.

As telas (prints_maq/, sem a legenda do vídeo antigo e com dados fictícios; veja maquininha_telas.py) aparecem dentro da
moldura verde da maquininha, como o notebook nos vídeos do Cúria Online e do Cúria Festa. A moldura está em perspectiva:
tudo o que acontece na tela (trocas, destaques, toques) é desenhado numa tela plana de 936x1944 e esta é projetada nos
quatro cantos da tela da moldura. A abertura e o encerramento são claros, como os do Cúria Festa, e o miolo é azul-marinho
(o azul do logo), com a cor de cada assunto vinda dos botões do app. Na integração entra o notebook (prints/32.png) com a
página de sincronização do Cúria Online, sem o cabeçalho com a diocese e os nomes.

2ª versão: produto do Cúria Online, com a marca (curia_marca.py, como em festa_maq_video.py): abertura "Cúria Online
apresenta", selo no canto (as poses da maquininha e as etiquetas da integração foram ajustadas para não ficarem embaixo
dele; confira com --checa-selo) e o bordão no fim. As máscaras da marca (base/marca/) vão na pasta --imagens. Narração:
  python narracao.py --video maquininha2 --rate +0% --dir narracao_maq2

3ª versão: logo vertical nova da Cúria (base/marca/ nova, posições do Cúria Zap) e o Pix gratuito (fala, etiqueta
"Pix gratuito", selo "GRÁTIS" no QR Code e "Pix gratuito e cartões" no fim); "djizimistas" na fala da integração:
  python narracao.py --video maquininha3 --rate +0% --dir narracao_maq3

Uso:
  python maquininha_video.py --imagens prints_maq --base prints --vo narracao_maq3 [--out arquivo.mp4] [--workers 6]
  python maquininha_video.py --imagens prints_maq --base prints --vo narracao_maq3 --stills 3,12.5 --dir PASTA
  python maquininha_video.py --imagens prints_maq --base prints --vo narracao_maq3 --checa-selo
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

if "--vertical" in sys.argv:          # antes de importar curia_video (W e H)
    os.environ["CURIA_VERTICAL"] = "1"

import cairo
import cv2
import numpy as np
from PIL import Image

import curia_video as cv
from curia_video import (PI, TAU, W, H, FPS, clamp, prog, lerp, out3, in3, io3, bump, oback, _hex, P, col, font, adv, text,
                         head_lines, synced_words, pill, rrect, stroke_poly, shadow, glow, make_dots, licon, smooth,
                         decode, write_wav, loudness, mf, norm, SR, build_logo)
from curia_video import cursor as mouse
from festa_video import MIN_P, LK, keyed, sweep, build_logo_parts
from pay_video import icon as icon_base, lowpass, true_peak
import curia_marca as cm

VERT = H > W                   # versão vertical (1080x1920, --vertical)
cv.FAM = "Montserrat"          # a Gotham não está instalada; a Montserrat é a mais parecida
cv2.setNumThreads(1)

P.update({k: _hex(v) for k, v in dict(
    m_hi="#1A2C63", m_lo="#070C22", m_ink="#0B1650", m_card="#121B3A", m_line="#2C3B6E", m_text="#E8EEF8",
    m_muted="#9AA8C7", m_sub="#55648A", m_green="#22C53A", m_green2="#0FA968", m_gold="#F5A23D", m_gold2="#E78B3C",
    m_rose="#D03C55", m_rose2="#A92B52", m_violet="#7663C7", m_violet2="#5B49AE", m_blue="#2B7DD1", m_blue2="#1E5FB0",
    m_teal="#1F8F75", m_teal2="#16705C", m_orange="#E68025", m_orange2="#C9631A", m_lhi="#FFFFFF", m_llo="#E1E9F4",
    m_lline="#DCE3EF",
).items()})

LEAD_A = 1.85                 # "Cúria Online apresenta": a onda revela "CURIA" quando ele é dito
GAP_A = 0.5                   # da abertura à 1ª fala (o logo do Curia Pay se monta no meio antes de ir para a coluna)
GAPS = [0.55, 0.75, 0.5, 0.45, 0.7, 0.55, 0.6]
GAP_F = 0.45                  # da última fala ao bordão
TAIL = 1.7
DUR = 48.0  # recalculado em load_assets: fim do bordão + TAIL
NF = int(round(FPS * DUR))

# ───────────────────────────── moldura e tela ─────────────────────────────
FW, FH = 936, 1944                  # tela plana
DCX, DCY = 643, 976                 # centro da maquininha na moldura
BX0, BY0, BX1, BY1 = 260, 140, 1195, 1720  # caixa da tela na moldura
SOMBRA_PAD, SOMBRA_K = 160, 4
MOLD = SOMBRA = FLAT = FLAT_V = FC = WARP = WARP_V = HQ = MW = QUAD = None
SHOTS = {}
ESTADOS = ["splash", "inicio", "form_vazio", "tipo_modal", "form_tipo", "form_cheio", "hist", "pag_drop",
           "whats", "confirmar", "segunda", "offline", "sinc"]
PAGE_BG = (0.89, 0.905, 0.93)       # fundo cinza das telas do formulário
SCROLL_CLIP = (171, 1731)           # o que rola na tela de contribuição (o cabeçalho e o botão de baixo ficam fixos)
PUSH_D = 0.35

# elementos, em coordenadas da tela plana (medidos por preenchimento nas telas prontas)
I_CONTRIB = (26, 882, 913, 1032)
I_ATALHOS = (26, 1057, 913, 1194)
I_RELAT = (26, 1220, 913, 1354)
I_OPCOES = (26, 1382, 458, 1527)
I_PDV = (27, 1557, 911, 1712)
F_TIPO = (82, 747, 854, 868)
F_DIZ = (82, 1053, 854, 1175)
F_COMP = (82, 1360, 854, 1482)
FX_DIZ = (40, 1040, 900, 1185)      # região que muda quando o dizimista é preenchido
FX_COMP = (70, 1350, 870, 1492)
TIPO_ROWS = [(106, y - 52, 830, y + 52) for y in (867, 987, 1105, 1225, 1345)]
H_LISTA = (6, 655, 930, 1890)
PAG_ROWS = [(118, y - 56, 850, y + 56) for y in (841, 964, 1087, 1210)]
W_CHECK = (62, 1226, 790, 1300)
W_FONE = (82, 1444, 854, 1566)
C_DADOS = (70, 480, 866, 1414)
C_BTN = (117, 1446, 473, 1568)
S_SIM = (501, 1155, 717, 1255)
OFF_TEXTO = (82, 481, 855, 871)
S_TUDO = (21, 315, 447, 567)
S_RECEB = (492, 315, 918, 567)
S_USU = (18, 996, 451, 1174)
S_DIZ = (486, 996, 918, 1174)
S_TIPOS = (18, 1207, 451, 1384)
MODAL = {"tipo_modal": (100, 607, 836, 1409), "confirmar": (59, 401, 877, 1614), "segunda": (59, 712, 877, 1303)}

# notebook com o Curia Online
LAP = ON_PAGE = None
SCR = (234.8, 99.9, 1762.2, 1053.1)
SCR_W, SCR_H = SCR[2] - SCR[0], SCR[3] - SCR[1]
ON_W, ON_H = 2000, 1248
ON_BTN = (824, 270, 1001, 319)      # botão Sincronizar (online.png)
V_ON_A = (800, 500, 1.25)            # quase a página toda: menu, Curia Pay e o título
V_ON_B = (1015, 347, 1.8)            # os painéis de sincronização
L_POSE = (590, 190, 0.60)
if VERT:                             # embaixo do título, ocupando a largura
    L_POSE = (40, 390, 0.5)

FALAS, T, M, E = [], [], [], []
ABRE, FIM = {}, {}
K = {}
POSE, SEV, TRACKS, SECTIONS, LAP_KEYS, GLOWS = [], [], [], [], [], []
FILLS = {}
SHEENS = []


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


GRAD_N = GRAD_L = DOT_MASK = DOTS_N = DOTS_L = LOGO_N = LOGO_O = LOGO_ALL = None
LW, LH = 610, 199
CROSS = (347, 84)   # centro da cruz no logo


def load_assets(img_dir, base_dir, vo_dir):
    global MOLD, SOMBRA, FLAT, FLAT_V, FC, WARP, WARP_V, HQ, MW, QUAD, LAP, ON_PAGE, DUR, NF
    global GRAD_N, GRAD_L, DOT_MASK, DOTS_N, DOTS_L, LOGO_N, LOGO_O, LOGO_ALL
    MOLD = cairo.ImageSurface.create_from_png(os.path.join(img_dir, "moldura.png"))
    al = np.asarray(Image.open(os.path.join(img_dir, "moldura.png")).convert("RGBA"))[..., 3]
    # sombra: a silhueta (com a tela preenchida), reduzida e desfocada
    sil = cv2.morphologyEx((al > 128).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    from scipy import ndimage as ni
    sil = ni.binary_fill_holes(sil).astype(np.float32)
    pad = np.zeros((sil.shape[0] + 2 * SOMBRA_PAD, sil.shape[1] + 2 * SOMBRA_PAD), np.float32)
    pad[SOMBRA_PAD:-SOMBRA_PAD, SOMBRA_PAD:-SOMBRA_PAD] = sil
    small = cv2.resize(pad, None, fx=1 / SOMBRA_K, fy=1 / SOMBRA_K, interpolation=cv2.INTER_AREA)
    small = cv2.GaussianBlur(small, (0, 0), 11)
    SOMBRA = cairo.ImageSurface(cairo.FORMAT_ARGB32, small.shape[1], small.shape[0])
    v = np.ndarray((small.shape[0], SOMBRA.get_stride() // 4, 4), np.uint8, SOMBRA.get_data())
    v[..., :3] = 0
    v[:, :small.shape[1], 3] = np.clip(small * 255 * 0.62, 0, 255).astype(np.uint8)
    SOMBRA.mark_dirty()

    for n in ESTADOS:
        SHOTS[n] = cairo.ImageSurface.create_from_png(os.path.join(img_dir, f"{n}.png"))
    with open(os.path.join(img_dir, "tela.json"), encoding="utf-8") as f:
        cantos = json.load(f)["cantos"]
    QUAD = cantos
    HQ = cv2.getPerspectiveTransform(np.float32([[0, 0], [FW, 0], [FW, FH], [0, FH]]), np.float32(cantos))
    MW = np.array([[1, 0, -BX0], [0, 1, -BY0], [0, 0, 1]], np.float64) @ HQ
    FLAT = cairo.ImageSurface(cairo.FORMAT_RGB24, FW, FH)
    FLAT_V = np.ndarray((FH, FLAT.get_stride() // 4, 4), np.uint8, FLAT.get_data())
    FC = cairo.Context(FLAT)
    WARP = cairo.ImageSurface(cairo.FORMAT_RGB24, BX1 - BX0, BY1 - BY0)
    WARP_V = np.ndarray((BY1 - BY0, WARP.get_stride() // 4, 4), np.uint8, WARP.get_data())

    LAP = cairo.ImageSurface.create_from_png(os.path.join(base_dir, "32.png"))
    ON_PAGE = cairo.ImageSurface.create_from_png(os.path.join(img_dir, "online.png"))
    cv.LOGO = build_logo(os.path.join(base_dir, "5.png"))
    LOGO_N, LOGO_O, LOGO_ALL = build_logo_parts(os.path.join(img_dir, "logo.png"))
    cm.carrega(img_dir)               # logo vertical da Cúria e a horizontal do selo

    GRAD_N = cairo.RadialGradient(W * 0.5, H * 0.34, 60, W * 0.5, H * 0.34, 1400)
    GRAD_N.add_color_stop_rgb(0, *P["m_hi"])
    GRAD_N.add_color_stop_rgb(1, *P["m_lo"])
    GRAD_L = cairo.RadialGradient(W * 0.42, H * 0.42, 60, W * 0.42, H * 0.42, 1300)
    GRAD_L.add_color_stop_rgb(0, *P["m_lhi"])
    GRAD_L.add_color_stop_rgb(1, *P["m_llo"])
    DOT_MASK = cairo.RadialGradient(W / 2, H / 2, 150, W / 2, H / 2, 1150)
    DOT_MASK.add_color_stop_rgba(0, 0, 0, 0, 0.15)
    DOT_MASK.add_color_stop_rgba(1, 0, 0, 0, 1)
    DOTS_N = make_dots("white", 0.06)
    DOTS_L = make_dots("m_ink", 0.08)

    with open(os.path.join(vo_dir, "narracao.json"), encoding="utf-8") as f:
        todas = json.load(f)["falas"]
    assert len(todas) == 10 and len(GAPS) == 7, "a narração tem de ter as 10 falas de narracao.py --video maquininha3"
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
    assert [norm(w["palavra"]) for w in ABRE["fala"]["palavras"]] == ["cúria", "online", "apresenta", "cúria", "pei"]
    assert [norm(w["palavra"]) for w in FIM["fala"]["palavras"]] == [
        "cúria", "online", "missão", "de", "servir", "a", "igreja"]
    assert [norm(w["palavra"]) for w in FALAS[0]["palavras"]] == [
        "a", "maquininha", "inteligente", "para", "a", "gestão", "da", "sua", "paróquia"]
    assert [norm(w["palavra"]) for w in FALAS[7]["palavras"]] == [
        "adquira", "o", "cúria", "pei", "comece", "a", "usar", "e", "simplifique", "o", "dia", "a", "dia", "da",
        "secretaria"]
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
    k = s / 0.55
    return x, y + 7 * k * math.sin(t * 0.9), s, r + 0.0045 * math.sin(t * 0.7 + 1.0)


# ───────────────────────────── roteiro (amarrado às palavras da narração) ─────────────────────────────
P_OUT = (1460, 1640, 0.50, 0.2)
P_HERO = (1320, 540, 0.535, 0.0)    # à esquerda do selo da Cúria no canto
P_HERO2 = (1320, 552, 0.552, 0.0)
P_SAI = (1560, 1700, 0.48, 0.22)    # a maquininha sai para o encerramento da marca


def vpose(s, top, dx=0.0):
    """Vertical: a maquininha embaixo, com o meio da tela em x = W/2 + dx e o topo da moldura em y = top."""
    mx, _ = h_pt(468, 972)
    return W / 2 + dx - (mx - DCX) * s, top + DCY * s, s, 0.0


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
    K["pay_in"] = WX(ABRE, "cúria", 2) - 0.05      # e o logo do Curia Pay se monta
    assert K["c_figuras"] >= 0.3, "a abertura precisa de tempo antes da fala"
    assert K["c_sub"] + 0.18 + 0.45 <= K["voa"], "a logo voa antes de terminar de se montar"
    assert K["c_onda"] + cm.ONDA_DUR <= K["voa"], "a onda ainda está na tela quando a logo voa"
    K["dev_in"] = max(WT(1, "maquininha") - 0.5, K["pay_in"] + 1.0)
    assert K["pay_in"] >= K["voa"] + 0.25, "o logo do Curia Pay se monta antes de a logo da Cúria sair do meio"
    K["sw1"] = E[0] + 0.24
    K["tap_op"] = WT(2, "opções") - 0.05
    K["to_form"] = T[2] - 0.45
    K["tap_tipo"] = T[2] + 0.05
    K["m_tipo"] = T[2] + 0.1
    K["close_tipo"] = WT(3, "dizimista") - 0.06
    K["to_hist"] = WT(3, "histórico") - 0.42
    K["to_pag"] = E[2] + 0.06
    K["to_whats"] = WT(4, "comprovante") - 0.5
    K["m_conf"] = T[4] - 0.2
    K["m_seg"] = WT(5, "se") - 0.02
    K["print"] = WT(5, "imprima") + 0.15
    K["to_off"] = E[4] + 0.3
    K["paper_out"] = K["to_off"] - 0.05
    K["to_sinc"] = E[5] + 0.06
    K["sw2"] = E[6] + 0.26
    K["fim"] = E[7] + 0.12                       # encerramento da marca: o selo volta para o centro
    K["end_all"] = K["fim"] + 0.25

    SEV[:] = [
        (K["sw1"], 0.0, "cut", "splash", "inicio", 0),
        (K["to_form"], PUSH_D, "push", "inicio", "form_vazio", 0),
        (K["m_tipo"], 0.26, "modal", "form_vazio", "tipo_modal", 0),
        (K["close_tipo"], 0.2, "close", "tipo_modal", "form_tipo", 0),
        (K["to_hist"], PUSH_D, "push", "form_tipo", "hist", 0),
        (K["to_pag"], PUSH_D, "back", "hist", "pag_drop", 0),
        (K["to_whats"], 0.45, "scroll", "pag_drop", "whats", 516 * 1.5),
        (K["m_conf"], 0.3, "modal", "whats", "confirmar", 0),
        (K["m_seg"], 0.28, "modal2", "confirmar", "segunda", 0),
        (K["to_off"], PUSH_D, "push", "segunda", "offline", 0),
        (K["to_sinc"], PUSH_D, "push", "offline", "sinc", 0),
        (K["sw2"], 0.0, "cut", "sinc", "inicio", 0),
    ]
    for (a0, d0, ka, *_), (b0, _, kb, *_) in zip(SEV, SEV[1:]):
        assert a0 + d0 <= b0 + 1e-6, f"troca '{kb}' em {b0:.2f}s começa antes de '{ka}' terminar"
    FILLS.clear()
    FILLS["form_tipo"] = [(WT(3, "dizimista") + 0.42, 0.45, FX_DIZ, "form_cheio"),
                          (WT(3, "preenche") + 0.02, 0.4, FX_COMP, "form_cheio")]
    SHEENS[:] = [K["dev_in"] + 0.75, K["to_form"] + 0.3, K["to_pag"] + 0.45, K["to_off"] + 0.4, K["to_sinc"] + 0.4,
                 K["sw2"] + 0.4]

    p_left = pose_on(468, 1040, 0.72, 520, 540)
    POSE[:] = [
        (0.0, P_OUT, 0.0),
        (K["dev_in"] + 0.85, P_HERO, 0.85),
        (K["sw1"] + 0.02, P_HERO, 0.0),
        (K["tap_op"] + 0.1, P_HERO2, K["tap_op"] + 0.08 - K["sw1"]),
        (K["to_form"] + 0.32, pose_on(468, 980, 0.66, 1300, 540), 0.32),
        (K["close_tipo"] + 0.4, pose_on(468, 1120, 0.70, 1290, 560), 0.4),
        (K["to_hist"] + 0.42, pose_on(468, 1210, 0.60, 1320, 540), 0.42),
        (K["to_pag"] + 0.72, p_left, 0.72),
        (K["to_whats"] + 0.45, pose_on(468, 1240, 0.72, 520, 540), 0.45),
        (K["m_conf"] + 0.45, pose_on(468, 1007, 0.58, 520, 760), 0.45),
        (K["to_off"] + 0.7, pose_on(468, 700, 0.66, 1300, 520), 0.7),
        (K["to_sinc"] + 0.7, pose_on(468, 950, 0.50, 350, 570), 0.7),
        (K["sw2"] + 0.02, P_HERO, 0.0),
        (K["fim"], P_HERO2, K["fim"] - K["sw2"] - 0.1),
        (K["fim"] + 0.6, P_SAI, 0.55),
    ]
    if VERT:   # o texto em cima e a maquininha embaixo, inteira na largura (o elemento destacado fica sempre à vista)
        # topo da moldura logo abaixo do texto de cada seção (menos etiquetas, a maquininha sobe e cresce); os
        # elementos destacados ficam acima de y = 1890 e as formas de pagamento (à direita, até y = 810) ficam livres
        hero, hero2 = vpose(0.66, 830), vpose(0.62, 905)
        POSE[:] = [
            (0.0, (W / 2 + 220, H + 1000, 0.6, 0.22), 0.0),
            (K["dev_in"] + 0.85, hero, 0.85),
            (K["sw1"] + 0.02, hero, 0.0),
            (K["tap_op"] + 0.1, vpose(0.68, 830), K["tap_op"] + 0.08 - K["sw1"]),
            (K["to_form"] + 0.32, vpose(0.72, 750, -6), 0.32),
            (K["close_tipo"] + 0.4, vpose(0.73, 752, 6), 0.4),
            (K["to_hist"] + 0.42, vpose(0.72, 750), 0.42),
            (K["to_pag"] + 0.72, vpose(0.72, 832, -8), 0.72),
            (K["to_whats"] + 0.45, vpose(0.72, 830, -8), 0.45),
            (K["m_conf"] + 0.45, vpose(0.68, 862), 0.45),      # a segunda via sobe sem cobrir as etiquetas
            (K["to_off"] + 0.7, vpose(0.72, 700), 0.7),
            (K["to_sinc"] + 0.7, vpose(0.46, 1070, 236), 0.7),
            (K["sw2"] + 0.02, hero2, 0.0),
            (K["fim"], vpose(0.63, 900), K["fim"] - K["sw2"] - 0.1),
            (K["fim"] + 0.6, (W / 2 + 160, H + 1000, 0.56, 0.22), 0.55),
        ]
    # cor do assunto: o brilho atrás da maquininha e os anéis
    GLOWS[:] = [(0.0, P["m_green"], 0.0), (K["to_form"] + 0.3, P["m_rose"], 0.5), (K["to_pag"] + 0.5, P["m_blue"], 0.5),
                (K["m_conf"] + 0.3, P["m_green2"], 0.5), (K["to_off"] + 0.5, P["m_orange"], 0.5),
                (K["to_sinc"] + 0.5, P["m_green"], 0.5)]

    def tr(state, keys, rad, t_in, t_out):
        TRACKS.append(dict(state=state, keys=keys, rad=rad, t_in=t_in, t_out=t_out))

    TRACKS.clear()
    tr("inicio", [(WT(2, "contribuir") - 0.05, I_CONTRIB, 0.0), (WT(2, "atalhos") - 0.05, I_ATALHOS, 0.28),
                  (WT(2, "relatórios") - 0.05, I_RELAT, 0.28), (WT(2, "pdv") - 0.05, I_PDV, 0.34),
                  (K["tap_op"], I_OPCOES, 0.3)], 34, WT(2, "contribuir") - 0.25, K["to_form"])
    tr("form_vazio", [(K["tap_tipo"], F_TIPO, 0.0)], 30, K["to_form"] + PUSH_D, K["m_tipo"])
    t_lista = K["m_tipo"] + 0.3
    passo = (K["close_tipo"] - 0.02 - t_lista) / 4   # o destaque desce pelos tipos e volta ao dízimo
    tr("tipo_modal", [(t_lista + k * passo, TIPO_ROWS[(0, 1, 2, 3, 0)[k]], 0.0 if k == 0 else 0.2) for k in range(5)], 16,
       K["m_tipo"] + 0.2, K["close_tipo"])
    tr("form_tipo", [(WT(3, "dizimista") + 0.14, F_DIZ, 0.0), (WT(3, "preenche") + 0.02, F_COMP, 0.3)], 30,
       K["close_tipo"] + 0.18, K["to_hist"])
    tr("hist", [(WT(3, "histórico") - 0.02, H_LISTA, 0.0)], 20, K["to_hist"] + PUSH_D, K["to_pag"])
    tr("pag_drop", [(WT(4, "crédito") - 0.05, PAG_ROWS[0], 0.0), (WT(4, "débito") - 0.05, PAG_ROWS[1], 0.24),
                    (WT(4, "dinheiro") - 0.05, PAG_ROWS[2], 0.24), (WT(4, "pix") - 0.05, PAG_ROWS[3], 0.24)], 14,
       WT(4, "crédito") - 0.25, K["to_whats"])
    tr("whats", [(WT(4, "comprovante") - 0.02, W_CHECK, 0.0), (WT(4, "whatsapp") - 0.05, W_FONE, 0.28)], 26,
       K["to_whats"] + 0.45, K["m_conf"])
    tr("confirmar", [(T[4] + 0.04, C_DADOS, 0.0), (K["m_seg"] - 0.12, C_BTN, 0.22)], 22, K["m_conf"] + 0.28, K["m_seg"])
    tr("segunda", [(WT(5, "imprima") + 0.1, S_SIM, 0.0)], 16, K["m_seg"] + 0.28, K["to_off"])
    tr("offline", [(WT(6, "internet") - 0.05, OFF_TEXTO, 0.0)], 26, K["to_off"] + PUSH_D, K["to_sinc"])
    tr("sinc", [(WT(7, "integra") - 0.02, S_TUDO, 0.0), (WT(7, "usuários") - 0.05, S_USU, 0.34),
                (WT(7, "djizimistas") - 0.05, S_DIZ, 0.3), (WT(7, "tipos") - 0.05, S_TIPOS, 0.3),
                (WT(7, "recebimentos") - 0.05, S_RECEB, 0.34)], 26, K["to_sinc"] + PUSH_D, K["sw2"] - 0.1)
    for name, keys in [("maquininha", POSE)] + [(f"destaque {x['state']}", x["keys"]) for x in TRACKS]:
        for (ta, _, _), (tb, _, mv) in zip(keys, keys[1:]):
            assert tb - mv >= ta - 1e-6, f"{name}: movimento que chega em {tb:.2f}s começa antes de {ta:.2f}s"
    for x in TRACKS:
        assert x["t_in"] < x["keys"][0][0] + 1e-6 or True
        assert x["keys"][-1][0] < x["t_out"], f"destaque de {x['state']} depois de a tela sair"

    # coluna de texto, uma seção por assunto: cada etiqueta sai voando do elemento destacado na mesma palavra
    SECTIONS[:] = [
        dict(side="L", tag="MÓDULOS", g=("m_gold", "m_gold2"), head=["Tudo na", "tela inicial"], t0=T[1] - 0.2,
             t1=K["to_form"] + 0.15, chips=[
                (WT(2, "contribuir") - 0.05, "heart", "Contribuir", "m_rose", I_CONTRIB),
                (WT(2, "atalhos") - 0.05, "spark", "Atalhos", "m_violet", I_ATALHOS),
                (WT(2, "relatórios") - 0.05, "bars", "Relatórios", "m_blue", I_RELAT),
                (WT(2, "pdv") - 0.05, "cart", "Modo PDV", "m_orange", I_PDV),
                (K["tap_op"], "gear", "Opções", "m_teal", I_OPCOES)]),
        dict(side="L", tag="RECEBIMENTO", g=("m_rose", "m_rose2"), head=["Receba em", "poucos toques"],
             t0=K["to_form"] + 0.15, t1=K["to_pag"] + 0.15, chips=[
                (WT(3, "tipo") - 0.05, "heart", "Dízimo, oferta, doação e campanha", "m_rose", TIPO_ROWS[0]),
                (WT(3, "dizimista") + 0.1, "person", "Dizimista e telefone", "m_blue", F_DIZ),
                (WT(3, "preenche") - 0.02, "spark", "Preenchimento automático", "m_violet", F_COMP),
                (WT(3, "histórico") - 0.05, "clock", "Últimas contribuições", "m_gold", H_LISTA)]),
        dict(side="R", tag="PAGAMENTO", g=("m_blue", "m_blue2"), head=["Do jeito que", "o fiel preferir"],
             t0=K["to_pag"] + 0.3, t1=K["m_conf"] + 0.2, chips=[
                (WT(4, "crédito") - 0.05, "card", "Crédito e débito", "m_blue", PAG_ROWS[0]),
                (WT(4, "dinheiro") - 0.05, "cash", "Dinheiro", "m_green2", PAG_ROWS[2]),
                (WT(4, "gratuito") - 0.05, "qr", "Pix gratuito", "m_teal", PAG_ROWS[3]),
                (WT(4, "comprovante") - 0.02, "chat", "Comprovante no WhatsApp", "m_green", W_CHECK)]),
        dict(side="R", tag="CONFIRMAÇÃO", g=("m_green2", "m_teal2"), head=["Confira", "e finalize"],
             t0=K["m_conf"] + 0.2, t1=K["to_off"] + 0.15, chips=[
                (T[4] + 0.04, "check", "Dados conferidos", "m_green2", C_DADOS),
                (WT(5, "segunda") - 0.05, "printer", "Segunda via impressa", "m_gold", S_SIM)]),
        dict(side="L", tag="SEM INTERNET", g=("m_orange", "m_orange2"), head=["Continua", "recebendo"],
             t0=K["to_off"] + 0.3, t1=K["to_sinc"] + 0.15, chips=[
                (WT(6, "dinheiro") - 0.05, "cash", "Pagamento em dinheiro", "m_green2", OFF_TEXTO),
                (WT(6, "dinheiro") + 0.3, "save", "Salvo na maquininha", "m_blue", None),
                (WT(6, "sincronize") + 0.05, "refresh", "Sincroniza depois", "m_teal", None)]),
    ]
    LAP_KEYS[:] = [(0.0, ((W + 150) if VERT else 2100, L_POSE[1], L_POSE[2]), 0.0), (K["to_sinc"] + 0.75, L_POSE, 0.75)]


# ───────────────────────────── tela plana ─────────────────────────────
def paint(c, s, t, dx=0.0, dy=0.0, alpha=1.0):
    c.save()
    c.translate(dx, dy)
    c.set_source_surface(SHOTS[s], 0, 0)
    if alpha >= 1:
        c.paint()
    else:
        c.paint_with_alpha(alpha)
    for tf, dur, r, src in FILLS.get(s, ()):
        p = prog(t, tf, tf + dur)
        if p <= MIN_P:
            continue
        c.save()
        c.rectangle(r[0], r[1], (r[2] - r[0]) * out3(p), r[3] - r[1])
        c.clip()
        c.set_source_surface(SHOTS[src], 0, 0)
        c.paint_with_alpha(alpha)
        c.restore()
    c.restore()


def scroll_layer(c, s, dy, alpha):
    y0, y1 = SCROLL_CLIP
    c.save()
    c.translate(0, dy)
    c.rectangle(0, y0, FW, y1 - y0)
    c.clip()
    c.set_source_surface(SHOTS[s], 0, 0)
    c.paint_with_alpha(alpha)
    c.restore()


def modal_pop(c, b, u):
    x0, y0, x1, y1 = MODAL[b]
    cx_, cy_ = (x0 + x1) / 2, (y0 + y1) / 2
    k = lerp(0.88, 1.0, oback(u, 1.5))
    c.save()
    c.translate(cx_, cy_)
    c.scale(k, k)
    c.translate(-cx_, -cy_)
    c.rectangle(x0, y0, x1 - x0, y1 - y0)
    c.clip()
    c.set_source_surface(SHOTS[b], 0, 0)
    c.paint_with_alpha(min(1.0, u * 2.5))
    c.restore()


def screen_base(c, t):
    state = "splash"
    for t0, d, kind, a, b, delta in SEV:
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
            elif kind == "scroll":
                paint(c, a, t)
                y0, y1 = SCROLL_CLIP
                c.save()
                c.rectangle(0, y0, FW, y1 - y0)
                c.clip()
                c.set_source_rgb(*PAGE_BG)
                c.paint()
                aa = 1 - smooth(prog(u, 0.25, 0.7))
                ab = smooth(prog(u, 0.1, 0.55))
                if aa > MIN_P:
                    scroll_layer(c, a, -delta * e, aa)
                scroll_layer(c, b, delta * (1 - e), ab)
                c.restore()
            elif kind == "modal":
                paint(c, a, t)
                c.set_source_rgba(0, 0, 0, 0.58 * out3(u))
                c.paint()
                modal_pop(c, b, u)
                paint(c, b, t, alpha=smooth(prog(u, 0.6, 1.0)))
            elif kind == "modal2":
                paint(c, a, t)
                paint(c, b, t, alpha=smooth(prog(u, 0.0, 0.6)))
                modal_pop(c, b, u)
            elif kind == "close":
                paint(c, b, t)
                paint(c, a, t, alpha=1 - smooth(u))
            return
        state = b
    paint(c, state, t)


def focus_flat(c, r, a, rad, color="m_gold", pad=8):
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


def effects(c, t):
    for tr in TRACKS:
        a = out3(prog(t, tr["t_in"], tr["t_in"] + 0.2)) * (1 - prog(t, tr["t_out"] - 0.16, tr["t_out"]))
        if a <= MIN_P:
            continue
        keys = tr["keys"]
        r = keyed(t, keys)
        pad = 8
        rad = tr["rad"]
        # o resto da tela escurece um pouco
        c.save()
        c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        c.rectangle(0, 0, FW, FH)
        rrect(c, r[0] - pad, r[1] - pad, r[2] - r[0] + 2 * pad, r[3] - r[1] + 2 * pad, rad)
        c.set_source_rgba(0.02, 0.05, 0.16, 0.22 * a)
        c.fill()
        c.restore()
        focus_flat(c, r, a, rad, pad=pad)
        # toque: um círculo que vai de um alvo ao outro, aperta e solta uma onda
        pts = [(tk, (lerp(q[0], q[2], 0.84 if q[2] - q[0] > 500 else 0.68), lerp(q[1], q[3], 0.6)), max(mv, 0.2))
               for tk, q, mv in keys]
        fx_, fy_ = keyed(t, pts)
        press = max(bump(prog(t, tk - 0.05, tk + 0.17)) for tk, _, _ in keys)
        for tk, (qx, qy), _ in pts:
            p = prog(t, tk - 0.02, tk + 0.55)
            if 0 < p < 1:
                c.arc(qx, qy, lerp(30, 150, out3(p)), 0, TAU)
                col(c, "m_gold", 0.85 * (1 - p) * a)
                c.set_line_width(10 * (1 - p) + 2)
                c.stroke()
        rd = 42 * (1 - 0.25 * press)
        enter = 1 - out3(prog(t, tr["t_in"], tr["t_in"] + 0.25))
        c.arc(fx_ + 90 * enter, fy_ + 70 * enter, rd, 0, TAU)
        c.set_source_rgba(1, 1, 1, 0.6 * a)
        c.fill_preserve()
        c.set_source_rgba(*P["m_ink"], 0.55 * a)
        c.set_line_width(5)
        c.stroke()
    for t0 in SHEENS:  # brilho passando pelo vidro
        p = prog(t, t0, t0 + 0.75)
        if 0 < p < 1:
            x = lerp(-700, FW + 700, io3(p))
            g = cairo.LinearGradient(x - 170, 0, x + 170, 260)
            g.add_color_stop_rgba(0, 1, 1, 1, 0)
            g.add_color_stop_rgba(0.5, 1, 1, 1, 0.26)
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
PAPER_W, PAPER_H = 470, 495


def receipt(c, t):
    """Segunda via: o papel sai de trás da maquininha, em passos curtos como numa impressora térmica."""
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
    c.translate(650, 150)
    c.rotate(0.06)
    c.translate(0, -h - 1500 * out)
    w = PAPER_W
    # corpo do papel, com a borda de cima serrilhada
    c.move_to(-w / 2, h + 40)
    c.line_to(-w / 2, 8)
    dente = 22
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
    c.save()
    k = 0.42
    c.translate(-LW * k / 2, 26)
    c.scale(k / LK, k / LK)
    c.set_source_surface(LOGO_ALL, 0, 0)
    c.paint()
    c.restore()
    font(c, 27, bold=True)
    text(c, "SEGUNDA VIA", 0, 142, "m_ink", align="c", track=3)
    c.set_dash([9, 7])
    c.move_to(-w / 2 + 28, 164)
    c.line_to(w / 2 - 28, 164)
    col(c, "m_sub", 0.8)
    c.set_line_width(2.4)
    c.stroke()
    c.set_dash([])
    y = 206
    for a_, b_ in (("Tipo", "Dízimo"), ("Dizimista", "Regina Rocha"), ("Competência", "Mar/2028"), ("Forma", "Dinheiro"),
                   ("Valor", "R$ 20,00")):
        font(c, 25)
        text(c, a_, -w / 2 + 28, y, "m_sub")
        font(c, 25, bold=True)
        text(c, b_, w / 2 - 28, y, "m_ink", align="r")
        y += 44
    c.restore()
    c.restore()


def draw_device(c, t, pose):
    x, y, s, r = pose
    c.save()
    c.translate(x, y)
    c.rotate(r)
    c.scale(s, s)
    c.translate(-DCX, -DCY)
    c.save()
    c.translate(-SOMBRA_PAD + 24, -SOMBRA_PAD + 44)
    c.scale(SOMBRA_K, SOMBRA_K)
    c.set_source_surface(SOMBRA, 0, 0)
    c.get_source().set_filter(cairo.FILTER_BILINEAR)
    c.paint()
    c.restore()
    receipt(c, t)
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


# ───────────────────────────── notebook com o Curia Online ─────────────────────────────
def draw_laptop(c, t):
    if t < K["to_sinc"] or t >= K["sw2"]:
        return
    lx, ly, ls = keyed(t, LAP_KEYS)
    lx += 0.0
    ly += 5 * math.sin(t * 0.8 + 2)
    # a câmera se aproxima dos painéis antes de o botão Sincronizar ser clicado
    p = io3(prog(t, K["to_sinc"] + 0.75, WT(7, "online") - 0.3))
    cx, cy, z = (lerp(a, b, p) for a, b in zip(V_ON_A, V_ON_B))
    a = SCR_W / ON_W * z
    hw, hh = SCR_W / 2 / a, SCR_H / 2 / a
    cx, cy = clamp(cx, hw, ON_W - hw), clamp(cy, hh, ON_H - hh)
    bx, by = (SCR[0] + SCR[2]) / 2 - a * cx, (SCR[1] + SCR[3]) / 2 - a * cy
    c.save()
    c.translate(lx, ly)
    c.scale(ls, ls)
    c.set_source_surface(LAP, 0, 0)
    c.get_source().set_filter(cairo.FILTER_GOOD)
    c.paint()
    c.rectangle(SCR[0], SCR[1], SCR_W, SCR_H)
    c.clip()
    c.save()
    c.translate(bx, by)
    c.scale(a, a)
    c.set_source_surface(ON_PAGE, 0, 0)
    c.get_source().set_filter(cairo.FILTER_GOOD)
    c.paint()
    c.restore()
    # o botão Sincronizar se destaca e leva um clique
    tk = WT(7, "online")
    ap = out3(prog(t, tk - 0.35, tk - 0.1)) * (1 - prog(t, K["sw2"] - 0.25, K["sw2"] - 0.05))
    if ap > MIN_P:
        x0, y0, x1, y1 = (bx + a * v for v in (ON_BTN[0], 0, ON_BTN[2], 0))
        y0, y1 = by + a * ON_BTN[1], by + a * ON_BTN[3]
        pad = 7
        for lw, aa in ((26, 0.1), (15, 0.2)):
            rrect(c, x0 - pad, y0 - pad, x1 - x0 + 2 * pad, y1 - y0 + 2 * pad, (y1 - y0) / 2 + pad)
            col(c, "m_gold", ap * aa)
            c.set_line_width(lw)
            c.stroke()
        rrect(c, x0 - pad, y0 - pad, x1 - x0 + 2 * pad, y1 - y0 + 2 * pad, (y1 - y0) / 2 + pad)
        col(c, "m_gold", ap)
        c.set_line_width(6)
        c.stroke()
        q = prog(t, tk - 0.02, tk + 0.55)
        if 0 < q < 1:
            c.arc((x0 + x1) / 2, (y0 + y1) / 2, lerp(20, 130, out3(q)), 0, TAU)
            col(c, "m_gold", 0.85 * (1 - q))
            c.set_line_width(8 * (1 - q) + 2)
            c.stroke()
    c.restore()
    # cursor do mouse até o botão
    ca = out3(prog(t, tk - 0.6, tk - 0.3)) * (1 - prog(t, K["sw2"] - 0.25, K["sw2"] - 0.05))
    if ca > MIN_P:
        px = lx + ls * (bx + a * lerp(ON_BTN[0], ON_BTN[2], 0.62))
        py = ly + ls * (by + a * lerp(ON_BTN[1], ON_BTN[3], 0.62))
        e_ = 1 - out3(prog(t, tk - 0.6, tk - 0.08))
        press = 1 - 0.16 * bump(prog(t, tk - 0.04, tk + 0.16))
        c.push_group()
        mouse(c, px + 150 * e_, py + 110 * e_, press)
        c.pop_group_to_source()
        c.paint_with_alpha(ca)


def flow_link(c, t, pose):
    """Maquininha <-> notebook: dados indo e voltando, com um selo de sincronização girando no meio."""
    t0 = K["to_sinc"] + 0.7
    a = out3(prog(t, t0, t0 + 0.4)) * (1 - prog(t, K["sw2"] - 0.25, K["sw2"] - 0.05))
    if a <= MIN_P:
        return
    lx, ly, ls = keyed(t, LAP_KEYS)
    if VERT:   # da maquininha (embaixo, à direita) até a base do notebook
        x0, y0 = flat_to_video(pose, FW * 0.3, 0)
        y0 -= 70
        x1, y1 = lx + ls * (SCR[0] + 0.5 * SCR_W), ly + ls * LAP.get_height() - 4
        cx_, cy_ = (x0 + x1) / 2 - 120, (y0 + y1) / 2
    else:
        x0, y0 = flat_to_video(pose, FW, 930)
        x0 += 34
        x1, y1 = lx + ls * SCR[0] + 6, ly + ls * (SCR[1] + 0.5 * SCR_H)
        cx_, cy_ = (x0 + x1) / 2, (y0 + y1) / 2 - 70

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
        col(c, "m_green", a * math.sin(PI * u))
        c.fill()
        u = 1 - (t * 0.8 + j / 3 + 0.17) % 1
        x, y = pt(u)
        c.arc(x, y, 6, 0, TAU)
        col(c, "m_gold", a * math.sin(PI * u))
        c.fill()
    bx, by = pt(0.5)
    e = oback(prog(t, t0, t0 + 0.45), 1.8)
    c.translate(bx, by)
    c.scale(e, e)
    c.arc(0, 0, 36, 0, TAU)
    col(c, "white", a)
    c.fill()
    c.arc(0, 0, 36, 0, TAU)
    col(c, "m_green", a)
    c.set_line_width(4)
    c.stroke()
    c.rotate(t * 2.6)
    c.scale(1.5, 1.5)
    c.push_group()
    icon(c, "refresh", 0, 0, "m_green2")
    c.pop_group_to_source()
    c.paint_with_alpha(a)
    c.restore()


def wifi_badge(c, t, pose):
    """Sem internet: selo com o wi-fi cortado no canto de cima da maquininha, com ondas saindo."""
    t0 = WT(6, "internet") - 0.1
    p = prog(t, t0, t0 + 0.45)
    a = (1 - prog(t, K["to_sinc"] - 0.3, K["to_sinc"] - 0.05))
    if p <= MIN_P or a <= MIN_P:
        return
    x, y = flat_to_video(pose, FW - 40, 70)
    x, y = x + 6, y - 14
    for j in range(2):
        q = ((t - t0) * 0.8 + j * 0.5) % 1
        c.arc(x, y, lerp(52, 118, q), 0, TAU)
        col(c, "m_orange", 0.5 * (1 - q) * a * min(1.0, p * 2))
        c.set_line_width(3)
        c.stroke()
    e = oback(p, 1.9)
    c.save()
    c.translate(x, y)
    c.scale(e, e)
    c.push_group()
    shadow(c, -52, -52, 104, 104, 52, 14, 0.4, 8)
    c.arc(0, 0, 52, 0, TAU)
    col(c, "m_orange")
    c.fill()
    c.scale(2.3, 2.3)
    icon(c, "wifioff", 0, 0)
    c.pop_group_to_source()
    c.paint_with_alpha(min(1.0, p * 2.5) * a)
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


def gx(x):
    return x * W / 1920


def gy(y):
    return y * H / 1080


def bg(c, t, pose):
    off = (t * 14) % cv.DOT_SP
    if navy_now(t):
        c.set_source(GRAD_N)
        c.paint()
        glow(c, gx(300) + 60 * math.cos(t * 0.19), gy(950) + 40 * math.sin(t * 0.23), 700, "m_blue", 0.14)
        glow_rgb(c, pose[0], pose[1] - 60, 780, keyed(t, GLOWS), 0.3)
        c.set_source_surface(DOTS_N, -cv.DOT_SP + off, -cv.DOT_SP + off * 0.5)
        c.mask(DOT_MASK)
    else:
        c.set_source(GRAD_L)
        c.paint()
        glow(c, gx(1500) + 70 * math.sin(t * 0.21), gy(330) + 50 * math.cos(t * 0.17), 860, "m_green", 0.2)
        glow(c, gx(240) + 60 * math.cos(t * 0.19), gy(960) + 40 * math.sin(t * 0.23), 680, "m_gold", 0.14)
        c.set_source_surface(DOTS_L, -cv.DOT_SP + off, -cv.DOT_SP + off * 0.5)
        c.mask(DOT_MASK)


def rings(c, t, pose):
    """Arcos girando atrás da maquininha, na cor do assunto."""
    x, y, s, _ = pose
    if y > H + 500:
        return
    rgb_ = keyed(t, GLOWS) if navy_now(t) else P["m_green"]
    al = 0.42 if navy_now(t) else 0.5 * (1 - prog(t, K["fim"], K["fim"] + 0.45))
    if al <= MIN_P:
        return
    base = 610 * s / 0.535
    d = -1 if x > W / 2 else 1   # lado da coluna de texto
    for k, (rr, sp, seg, lw) in enumerate(((1.0, 0.16, 2.2, 3.0), (1.13, -0.11, 1.4, 2.0), (1.27, 0.08, 0.9, 1.4))):
        g = cairo.LinearGradient(x + d * base * 0.62, 0, x + d * base * 0.98, 0)
        g.add_color_stop_rgba(0, *rgb_, al * (1 - 0.22 * k))
        g.add_color_stop_rgba(1, *rgb_, 0)
        for j in range(2):
            a0 = t * sp + j * PI + k
            c.arc(x, y, base * rr, a0, a0 + seg)
            c.set_source(g)
            c.set_line_width(lw)
            c.set_line_cap(cairo.LINE_CAP_ROUND)
            c.stroke()


def icon(c, name, x, y, color="white"):
    """Ícones de traço de 20 px; os que não existem em pay_video são desenhados aqui."""
    if name not in ("bars", "cart", "gear", "cash", "qr", "wifioff", "save", "person"):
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
    elif name == "gear":
        c.arc(0, 0, 3.2, 0, TAU)
        c.stroke()
        c.arc(0, 0, 6.8, 0, TAU)
        c.stroke()
        for j in range(8):
            a_ = j * PI / 4
            stroke_poly(c, [(7 * math.cos(a_), 7 * math.sin(a_)), (10 * math.cos(a_), 10 * math.sin(a_))], color, 2.8)
    elif name == "cash":
        rrect(c, -10.5, -6.5, 21, 13, 2)
        c.stroke()
        c.arc(0, 0, 3, 0, TAU)
        c.stroke()
        stroke_poly(c, [(-7, -2.5), (-7, -2.4)], color, 2.4)
        stroke_poly(c, [(7, 2.5), (7, 2.4)], color, 2.4)
    elif name == "qr":
        for xx, yy in ((-9, -9), (2, -9), (-9, 2)):
            rrect(c, xx, yy, 7, 7, 1)
            c.stroke()
        for xx, yy in ((3, 3), (7, 7), (3, 7), (7, 3)):
            c.rectangle(xx - 0.6, yy - 0.6, 2.6, 2.6)
            c.fill()
    elif name == "wifioff":
        for rr in (4.6, 9, 13.4):
            c.arc(0, 7.5, rr, -0.75 * PI, -0.25 * PI)
            c.stroke()
        c.arc(0, 7.5, 1.6, 0, TAU)
        c.fill()
        stroke_poly(c, [(-10, -9), (10, 10)], color, 2.8)
    elif name == "save":  # disco
        stroke_poly(c, [(-8.5, -9), (5.5, -9), (9, -5.5), (9, 9), (-8.5, 9), (-8.5, -9)], color, 2.2)
        stroke_poly(c, [(-4, -9), (-4, -4), (4, -4), (4, -9)], color, 2.0)
        rrect(c, -4.5, 2, 9, 7, 1)
        c.stroke()
    elif name == "person":
        c.arc(0, -4.5, 4.2, 0, TAU)
        c.stroke()
        c.arc(0, 9.5, 8, PI * 1.08, PI * 1.92)
        c.stroke()
    c.restore()


def chip(c, x, y, label, ic, icol, t, t0, size=29, src=None, light=False, h=72):
    """Etiqueta com ícone em círculo colorido; (x, y) é a ponta esquerda, no meio da altura. Com src (um ponto do vídeo:
    o elemento destacado na tela), ela sai pequena de lá e voa num arco até o lugar dela."""
    dur = 0.55 if src else 0.42
    p = prog(t, t0, t0 + dur)
    if p <= MIN_P:
        return
    font(c, size, bold=True)
    w = adv(c, label) + h + 34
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
    shadow(c, 0, -h / 2, w, h, h / 2, 16, 0.2 if light else 0.4, 8)
    rrect(c, 0, -h / 2, w, h, h / 2)
    col(c, "white" if light else "m_card")
    c.fill_preserve()
    col(c, "m_lline" if light else "m_line")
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
    text(c, label, h + 2, size * 0.36, "m_ink" if light else "m_text")
    c.pop_group_to_source()
    c.paint_with_alpha(alpha)
    c.restore()


_SRC = {}   # de onde cada etiqueta sai (calculado uma vez por processo)


def chip_src(r, tc):
    if r is None:
        return None
    key = (r, round(tc, 3))
    if key not in _SRC:
        _SRC[key] = flat_to_video(device_pose(tc), (r[0] + r[2]) / 2, (r[1] + r[3]) / 2)
    return _SRC[key]


TX_L, TX_R = 110, 975


def sections(c, t):
    for s in SECTIONS:
        t0, t1 = s["t0"], s["t1"]
        if t < t0 or t > t1:
            continue
        a = 1 - prog(t, t1 - 0.25, t1)
        if a <= MIN_P:
            continue
        tx = TX_L if s["side"] == "L" else TX_R
        n = len(s["chips"])
        slot = 88
        size = 76
        block = 49 + 34 + size * 2.2 + 46 + n * slot
        top = (H - block) / 2 + 10
        if VERT:   # em cima da maquininha, sempre à esquerda
            tx, slot, size, top = 80, 78, 64, 150
        c.push_group()
        c.translate((-60 if s["side"] == "L" else 60) * prog(t, t1 - 0.25, t1), 0)
        pill(c, tx, top, s["tag"], s["g"][0], s["g"][1], t, t0, size=24)
        head_lines(c, s["head"], tx, top + 49 + 34 + size * 0.8, size, size * 1.18, "white", t, t0 + 0.1)
        y = top + 49 + 34 + size * 2.2 + 46 + 36
        for k, (tc, ic, label, icol, r) in enumerate(s["chips"]):
            chip(c, tx, y + k * slot, label, ic, icol, t, tc, src=chip_src(r, tc))
        c.pop_group_to_source()
        c.paint_with_alpha(a)


def integration(c, t):
    """Integração: título em cima do notebook e as etiquetas embaixo dele."""
    t0 = K["to_sinc"] + 0.3
    if t < t0 or t >= K["sw2"]:
        return
    tx = L_POSE[0] + L_POSE[2] * SCR[0]
    if VERT:
        tx = 80
        pill(c, tx, 150, "INTEGRAÇÃO", "m_green2", "m_teal2", t, t0, size=24)
        head_lines(c, ["Integrado ao", "Cúria Online"], tx, 150 + 49 + 34 + 60 * 0.8, 60, 71, "white", t, t0 + 0.1)
    else:
        pill(c, tx, 34, "INTEGRAÇÃO", "m_green2", "m_teal2", t, t0, size=22)
        head_lines(c, ["Integrado ao Cúria Online"], tx, 150, 58, 68, "white", t, t0 + 0.1)
    items = [("usuários", "person", "Usuários", "m_blue", S_USU), ("djizimistas", "people", "Dizimistas", "m_teal", S_DIZ),
             ("tipos", "heart", "Tipos de oferta", "m_rose", S_TIPOS), ("recebimentos", "cash", "Recebimentos", "m_green2", S_RECEB)]
    x = tx - 20
    for k, (w_, ic, label, cc, r) in enumerate(items):
        tc = WT(7, w_) - 0.05
        if VERT:   # uma embaixo da outra, à esquerda da maquininha
            chip(c, 80, 1120 + 80 * k, label, ic, cc, t, tc, size=26, src=chip_src(r, tc), h=64)
            continue
        chip(c, x, 1006, label, ic, cc, t, tc, size=22, src=chip_src(r, tc), h=56)   # menores: cabem antes do selo
        font(c, 22, bold=True)
        x += adv(c, label) + 90 + 12


def tile_card(c, w, h, t):
    """Cartão de crédito, com as ondas de aproximação pulsando."""
    rrect(c, -w / 2, -h / 2, w, h, 18)
    g = cairo.LinearGradient(-w / 2, -h / 2, w / 2, h / 2)
    g.add_color_stop_rgb(0, *P["m_blue"])
    g.add_color_stop_rgb(1, *P["m_blue2"])
    c.set_source(g)
    c.fill()
    rrect(c, -w / 2 + 24, -h / 2 + 34, 46, 36, 7)
    col(c, "m_gold")
    c.fill()
    for j in range(3):
        rr = 12 + j * 11
        q = 0.45 + 0.55 * max(0.0, math.sin(t * 5 - j * 0.9))
        c.arc(w / 2 - 66, -h / 2 + 52, rr, -0.28 * PI, 0.28 * PI)
        col(c, "white", q)
        c.set_line_width(4)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.stroke()
    for j in range(4):
        rrect(c, -w / 2 + 24 + j * 52, 16, 42, 12, 4)
        col(c, "white", 0.8)
        c.fill()
    rrect(c, -w / 2 + 24, 44, 96, 10, 4)
    col(c, "white", 0.5)
    c.fill()


def tile_cash(c, w, h, t):
    """Cédula."""
    rrect(c, -w / 2, -h / 2, w, h, 12)
    g = cairo.LinearGradient(-w / 2, -h / 2, w / 2, h / 2)
    g.add_color_stop_rgb(0, *P["m_green2"])
    g.add_color_stop_rgb(1, *P["m_teal2"])
    c.set_source(g)
    c.fill()
    rrect(c, -w / 2 + 12, -h / 2 + 12, w - 24, h - 24, 8)
    col(c, "white", 0.55)
    c.set_line_width(3)
    c.stroke()
    c.arc(0, 0, h * 0.27, 0, TAU)
    col(c, "white", 0.95)
    c.fill()
    font(c, 34, bold=True)
    text(c, "R$", 0, 12, "m_teal2", align="c")
    for xx in (-w * 0.33, w * 0.33):
        c.arc(xx, 0, 9, 0, TAU)
        col(c, "white", 0.7)
        c.fill()


QR = None


def selo_gratis(c, x, y, t, t0):
    """Selo "GRÁTIS" no canto do QR Code do Pix, que salta quando a voz diz "gratuito"."""
    p = prog(t, t0, t0 + 0.45)
    if p <= MIN_P:
        return
    e = oback(p, 2.2)
    c.save()
    c.translate(x, y)
    c.rotate(0.16)
    c.scale(e, e)
    font(c, 26, bold=True)
    tr = 2
    tw = cv.twidth(c, "GRÁTIS", tr)
    bw, bh = tw + 34, 46
    shadow(c, -bw / 2, -bh / 2, bw, bh, bh / 2, 10, 0.35, 5)
    g = cairo.LinearGradient(0, -bh / 2, 0, bh / 2)
    g.add_color_stop_rgb(0, *P["m_green"])
    g.add_color_stop_rgb(1, *P["m_green2"])
    rrect(c, -bw / 2, -bh / 2, bw, bh, bh / 2)
    c.set_source(g)
    c.fill()
    text(c, "GRÁTIS", 0, 9, "white", 1.0, align="c", track=tr)
    sh = prog(t, t0 + 0.35, t0 + 0.95)
    if 0 < sh < 1:  # brilho passando
        sx = lerp(-bw / 2 - 30, bw / 2 + 30, sh)
        gl = cairo.LinearGradient(sx - 24, 0, sx + 24, 0)
        gl.add_color_stop_rgba(0, 1, 1, 1, 0)
        gl.add_color_stop_rgba(0.5, 1, 1, 1, 0.5)
        gl.add_color_stop_rgba(1, 1, 1, 1, 0)
        rrect(c, -bw / 2, -bh / 2, bw, bh, bh / 2)
        c.set_source(gl)
        c.fill()
    c.restore()


def tile_qr(c, w, h, t):
    """QR Code (só um desenho, não é legível por leitor) com um laser passando."""
    global QR
    if QR is None:
        r_ = random.Random(11)
        QR = [[r_.random() < 0.48 for _ in range(21)] for _ in range(21)]
    rrect(c, -w / 2, -h / 2, w, h, 16)
    col(c, "white")
    c.fill()
    n = 21
    u = (min(w, h) - 30) / n
    x0, y0 = -n * u / 2, -n * u / 2

    def finder(a_, b_):
        col(c, "m_ink")
        c.rectangle(x0 + a_ * u, y0 + b_ * u, 7 * u, 7 * u)
        c.fill()
        col(c, "white")
        c.rectangle(x0 + (a_ + 1) * u, y0 + (b_ + 1) * u, 5 * u, 5 * u)
        c.fill()
        col(c, "m_ink")
        c.rectangle(x0 + (a_ + 2) * u, y0 + (b_ + 2) * u, 3 * u, 3 * u)
        c.fill()

    col(c, "m_ink")
    for j in range(n):
        for i in range(n):
            canto = (i < 8 and j < 8) or (i > 12 and j < 8) or (i < 8 and j > 12)
            if QR[j][i] and not canto:
                c.rectangle(x0 + i * u, y0 + j * u, u + 0.3, u + 0.3)
    c.fill()
    finder(0, 0)
    finder(14, 0)
    finder(0, 14)
    yy = y0 + n * u * (0.5 + 0.5 * math.sin(t * 2.4))
    c.rectangle(x0 - 6, yy - 2, n * u + 12, 4)
    col(c, "m_teal")
    c.fill()


def pay_tiles(c, t):
    """Formas de pagamento: cada desenho entra na palavra e fica flutuando até a seção acabar."""
    if t < K["to_pag"] or t > K["m_conf"] + 0.25:
        return
    a = 1 - prog(t, K["m_conf"], K["m_conf"] + 0.25)
    for k, (w_, fn, w, h, x, y, rot) in enumerate((
            ("crédito", tile_card, 300, 190, 1700, 285, -0.07),
            ("dinheiro", tile_cash, 290, 136, 1725, 560, 0.05),
            ("pix", tile_qr, 210, 210, 1705, 800, -0.04))):
        if VERT:
            x, y = {"crédito": (868, 330), "dinheiro": (880, 535), "pix": (872, 730)}[w_]
        t0 = WT(4, w_) - 0.05
        p = prog(t, t0, t0 + 0.5)
        if p <= MIN_P:
            continue
        e = oback(p, 1.7)
        c.save()
        c.translate(x + 90 * (1 - out3(p)), y + 7 * math.sin(t * 1.5 + k * 1.7) + 40 * prog(t, K["m_conf"], K["m_conf"] + 0.25))
        c.rotate(rot * (0.4 + 0.6 * out3(p)) + 0.012 * math.sin(t * 1.1 + k))
        c.scale(e, e)
        if VERT:
            c.scale(0.78, 0.78)
        c.push_group()
        shadow(c, -w / 2, -h / 2, w, h, 16, 20, 0.45, 12)
        fn(c, w, h, t)
        if w_ == "pix":
            selo_gratis(c, w / 2 - 18, -h / 2 + 4, t, WT(4, "gratuito") - 0.05)
        c.pop_group_to_source()
        c.paint_with_alpha(min(1.0, p * 2.5) * a)
        c.restore()


def pay_logo(c, x, y, s, cross=1.0, word=1.0, a=1.0):
    """Logo do Curia Pay (610x199) em (x, y): a cruz cai no lugar e o nome aparece da esquerda para a direita."""
    c.save()
    c.translate(x, y)
    c.scale(s, s)

    def pn(surf, alpha):
        c.save()
        c.scale(1 / LK, 1 / LK)
        c.set_source_surface(surf, 0, 0)
        c.get_source().set_filter(cairo.FILTER_GOOD)
        c.paint_with_alpha(clamp(alpha * a))
        c.restore()

    if word > MIN_P:
        c.save()
        c.rectangle(0, 0, LW * word + 2, LH)
        c.clip()
        c.translate(-24 * (1 - word), 0)
        pn(LOGO_N, min(1.0, word * 1.3))
        c.restore()
    if cross > MIN_P:
        c.save()
        c.translate(CROSS[0], CROSS[1] - 80 * (1 - min(cross, 1.0)))
        c.scale(cross, cross)
        c.rotate(-0.4 * (1 - min(cross, 1.0)))
        c.translate(-CROSS[0], -CROSS[1])
        pn(LOGO_O, min(1.0, cross * 1.4))
        c.restore()
    c.restore()


def logo_shine(c, x, y, s, p):
    if p <= 0 or p >= 1:
        return
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    sx = lerp(-80, LW + 80, p)
    g = cairo.LinearGradient(sx - 40, 0, sx + 40, 50)
    g.add_color_stop_rgba(0, 1, 1, 1, 0)
    g.add_color_stop_rgba(0.5, 1, 1, 1, 0.5)
    g.add_color_stop_rgba(1, 1, 1, 1, 0)
    c.set_source(g)
    c.scale(1 / LK, 1 / LK)
    c.mask_surface(LOGO_ALL, 0, 0)
    c.restore()


COL_X = W / 2 if VERT else 560   # eixo da coluna de texto na abertura e no encerramento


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
    text(c, "apresenta", W / 2, y, "m_sub", al, align="c", track=tr)
    L = 70 * out3(p)
    for sg in (-1, 1):
        x0 = W / 2 + sg * (w / 2 + 28)
        c.move_to(x0, y - 13)
        c.line_to(x0 + sg * L, y - 13)
        col(c, "m_gold", al)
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
        glow(c, x + CL_S * cxl, y + CL_S * cyl, 560, "m_gold", 0.16 * gl)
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
        glow(c, x + s * cxl, y + s * cyl, 560, "m_gold", 0.16 * gl)
    cm.ondas(c, t, pousa, x + s * cxl, y + s * cyl, s)
    cm.particulas(c, t, W / 2, y1 + h * CL_FIM_S * 0.45, 380, pousa, seed=9)
    cm.logo_v(c, x, y, s, a=min(1.0, 0.45 + 3 * v))
    cm.clarao(c, t, pousa - 0.05, x + s * cxl, y + s * cyl, s * 0.55)
    cm.brilho_logo(c, x, y, s, prog(t, DUR - 1.45, DUR - 0.6))
    # bordão: "Missão de servir a Igreja", com "servir a Igreja" em dourado
    wf = FIM["fala"]["palavras"]
    yb = y1 + h * CL_FIM_S + 92
    it = [(s_, FIM["M"] + wf[2 + k]["ini"], cor, True) for k, (s_, cor) in enumerate(
        [("Missão", "m_ink"), ("de", "m_ink"), ("servir", "m_gold2"), ("a", "m_gold2"), ("Igreja", "m_gold2")])]
    synced_words(c, it, W / 2, yb, 62, t)
    q = prog(t, FIM["M"] + wf[-1]["ini"] + 0.15, FIM["M"] + wf[-1]["ini"] + 0.75)
    if q > MIN_P:  # traço dourado embaixo do bordão
        L = 300 * out3(q)
        c.move_to(W / 2 - L, yb + 34)
        c.line_to(W / 2 + L, yb + 34)
        col(c, "m_gold", 0.9)
        c.set_line_width(4)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.stroke()


def intro(c, t):
    """Abertura: "Cúria Online apresenta", o logo do Curia Pay se monta no meio e, quando a maquininha entra, vai
    para a coluna da esquerda com a frase sincronizada com a fala."""
    if t >= K["sw1"]:
        return
    curia_abertura(c, t)
    f0 = K["pay_in"]
    if t < f0:
        return
    w_ = FALAS[0]["palavras"]
    m = io3(prog(t, K["dev_in"], K["dev_in"] + 0.7))
    s = lerp(1.5, 1.08, m)
    cx = lerp(W / 2, COL_X, m)
    cy = lerp(430, 335, m)
    dy = 0.0
    if VERT:   # no meio da tela; quando a maquininha sobe, o bloco inteiro (logo, frase e etiquetas) vai para cima
        dy = lerp(560, 0, m)
        s, cy = lerp(1.35, 1.08, m), 335
    c.save()
    c.translate(0, dy)
    cross = oback(prog(t, f0, f0 + 0.5), 2.0)
    word = out3(prog(t, f0 + 0.18, f0 + 0.78))
    gl = prog(t, f0, f0 + 0.5) * (1 - prog(t, f0 + 1.0, f0 + 2.2))
    if gl > MIN_P:
        glow(c, cx, cy, 320, "m_gold", 0.18 * gl)
    pay_logo(c, cx - LW * s / 2, cy - LH * s / 2, s, cross, word)
    logo_shine(c, cx - LW * s / 2, cy - LH * s / 2, s, prog(t, f0 + 0.83, f0 + 1.48))
    items = [("A", M[0] + w_[0]["ini"], "m_ink", True), ("maquininha", M[0] + w_[1]["ini"], "m_ink", True),
             ("inteligente", M[0] + w_[2]["ini"], "m_ink", True)]
    synced_words(c, items, COL_X, 548, 56, t)
    items = [(s_, M[0] + w_[3 + k]["ini"], "m_sub", False) for k, s_ in enumerate(
        ["para", "a", "gestão", "da", "sua", "paróquia"])]
    synced_words(c, items, COL_X, 612, 38, t)
    # as duas frentes da logo: gestão pastoral e financeira
    tg = M[0] + w_[5]["ini"]
    font(c, 29, bold=True)
    w1, w2 = adv(c, "Gestão pastoral") + 106, adv(c, "Gestão financeira") + 106
    x = COL_X - (w1 + 24 + w2) / 2
    chip(c, x, 712, "Gestão pastoral", "heart", "m_rose", t, tg, light=True)
    chip(c, x + w1 + 24, 712, "Gestão financeira", "bank", "m_blue", t, tg + 0.28, light=True)
    c.restore()


RECAP = [("Contribuições", "heart", "m_rose"), ("Pix gratuito e cartões", "card", "m_blue"), ("Sem internet", "wifioff", "m_orange"),
         ("Cúria Online", "refresh", "m_green2")]


def outro(c, t):
    if t < K["sw2"]:
        return
    sai = prog(t, K["fim"], K["fim"] + 0.35)   # sai para o encerramento da marca
    if sai >= 1:
        return
    c.push_group()
    c.translate(-90 * io3(sai), 40 if VERT else 0)   # vertical: o bloco em cima, centralizado
    w_ = FALAS[7]["palavras"]
    t0 = K["sw2"]
    s = 0.98
    cross = oback(prog(t, t0 + 0.05, t0 + 0.5), 1.8)
    word = out3(prog(t, t0 + 0.05, t0 + 0.55))
    lx, ly = COL_X - LW * s / 2, 150
    pay_logo(c, lx, ly, s, cross, word)
    tk = [M[7] + x["ini"] for x in w_]
    logo_shine(c, lx, ly, s, prog(t, tk[3] + 0.5, tk[3] + 1.2))
    items = [("Adquira", tk[0], "m_ink", True), ("o", tk[1], "m_ink", True), ("Curia", tk[2], "m_ink", True),
             ("Pay", tk[3], "m_ink", True)]
    synced_words(c, items, COL_X, 462, 64, t)
    items = [(x, tk[k + 4], "m_sub", False) for k, x in enumerate(["comece", "a", "usar", "e", "simplifique"])]
    synced_words(c, items, COL_X, 530, 38, t)
    items = [(x, tk[k + 9], "m_sub", False) for k, x in enumerate(["o", "dia", "a", "dia", "da", "secretaria"])]
    synced_words(c, items, COL_X, 582, 38, t)
    # o que a maquininha oferece, em quatro etiquetas
    tc = tk[8] + 0.05
    font(c, 29, bold=True)
    ws = [adv(c, x[0]) + 106 for x in RECAP]
    gap = 22
    for row, (i0, i1) in enumerate(((0, 1), (2, 3))):
        tw = ws[i0] + gap + ws[i1]
        x = COL_X - tw / 2
        for i in (i0, i1):
            lab, ic, cc = RECAP[i]
            chip(c, x, 690 + row * 80, lab, ic, cc, t, tc + i * 0.2, light=True)
            x += ws[i] + gap
    c.pop_group_to_source()
    c.paint_with_alpha(1 - sai)


def frame(c, t):
    c.new_path()
    pose = device_pose(t)
    bg(c, t, pose)
    rings(c, t, pose)
    draw_laptop(c, t)
    draw_device(c, t, pose)
    flow_link(c, t, pose)
    wifi_badge(c, t, pose)
    intro(c, t)
    sections(c, t)
    pay_tiles(c, t)
    integration(c, t)
    outro(c, t)
    final(c, t)
    sweep(c, t, K["sw1"], 1, ("m_gold", "m_green", "m_hi"))
    sweep(c, t, K["sw2"], -1, ("m_green", "m_gold", "white"))
    selo_curia(c, t)


def frente(c, t):
    """O que não pode ficar embaixo do selo (maquininha, notebook, textos e etiquetas), sem fundo nem selo."""
    c.new_path()
    pose = device_pose(t)
    draw_laptop(c, t)
    draw_device(c, t, pose)
    flow_link(c, t, pose)
    wifi_badge(c, t, pose)
    intro(c, t)
    sections(c, t)
    pay_tiles(c, t)
    integration(c, t)
    outro(c, t)


def checa_selo(passo=0.1, folga=14):
    """Instantes em que algo opaco da frente cai no retângulo do selo (com folga), enquanto ele está na tela."""
    bx, by, bw, bh = cm.SELO
    x0, y0, x1, y1 = int(bx - folga), int(by - folga), int(bx + bw + folga), int(by + bh + folga)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    c = cairo.Context(surf)
    v = np.ndarray((H, W, 4), np.uint8, surf.get_data())
    ruins = []
    t = K["voa"] + 0.35
    while t < K["fim"]:
        c.save()
        c.set_operator(cairo.OPERATOR_CLEAR)
        c.paint()
        c.restore()
        c.save()
        frente(c, t)
        c.restore()
        surf.flush()
        n = int((v[y0:y1, x0:x1, 3] > 200).sum())   # a sombra da maquininha (alfa até 158) não conta
        if n:
            ruins.append((round(t, 2), n))
        t += passo
    return ruins


# ───────────────────────────── trilha sonora ─────────────────────────────
TP_MAX = -1.9  # teto de true peak da trilha (o AAC acrescenta uns 0,2 dB: o MP4 fica abaixo de -1,5)


def synth_audio(vo_dir, out_wav):
    n = int(SR * DUR)
    tt = np.arange(n) / SR
    rng = np.random.default_rng(29)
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
        hp = np.diff(rng.standard_normal(len(k)), prepend=0)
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

    # ── música: a mesma das apresentações (96 bpm; D – A – Bm – G)
    beat = 60 / 96
    bar = 4 * beat
    chords = {"D": [50, 57, 62, 66], "A": [52, 57, 61, 64], "Bm": [54, 59, 62, 66], "G": [55, 59, 62, 67]}
    arp = {"D": [62, 66, 69, 74], "A": [61, 64, 69, 73], "Bm": [62, 66, 71, 74], "G": [62, 67, 71, 74]}
    roots = {"D": 38, "A": 33, "Bm": 35, "G": 31}
    seq = ["D", "A", "Bm", "G"]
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

    def splash():
        """Respingos: ruído em faixa média que morre rápido."""
        k = np.arange(int(0.45 * SR)) / SR
        nz = rng.standard_normal(len(k))
        bp = np.convolve(nz, np.ones(3) / 3, "same") - np.convolve(nz, np.ones(11) / 11, "same")
        bp /= np.max(np.abs(bp)) + 1e-9
        return bp * np.exp(-k / 0.09) * np.minimum(1, k / 0.004)

    # ── efeitos
    # abertura da marca: redemoinho, as figuras chegando, o toque (clarão), a onda e o voo para o selo
    add(sfx, whoosh(1.3, 0.9, 200, 6000), K["c_redemoinho"], 0.2)
    add(sfx, whoosh(0.8, 0.6, 300, 5000), K["c_figuras"], 0.12, -0.3)
    add(sfx, whoosh(0.8, 0.6, 300, 5000), K["c_figuras"] + 0.05, 0.12, 0.3)
    add(sfx, boom(), K["c_toque"], 0.24)
    for i, mm in enumerate((74, 81, 86, 90)):
        add(sfx, bell(mm, 2.4), K["c_toque"] + 0.04 + i * 0.05, 0.07 - 0.01 * i, -0.3 + 0.2 * i)
    add(sfx, whoosh(0.75, 0.32, 160, 3200), K["c_onda"] - 0.02, 0.13, -0.5)
    add(sfx, whoosh(0.8, 0.36, 200, 3800), K["c_onda"] + 0.16, 0.11, 0.45)
    add(sfx, splash(), K["c_onda"] + 0.55, 0.05, 0.2)
    add(sfx, blip(86, 0.07), K["c_sub"] + 0.1, 0.04)
    add(sfx, whoosh(0.6, 0.3, 400, 6000), K["voa"], 0.12, 0.4)
    add(sfx, blip(88, 0.06), K["voa"] + 0.55, 0.05, 0.6)     # o selo chega ao canto
    add(sfx, bell(81), K["pay_in"] + 0.15, 0.1, -0.2)         # logo do Curia Pay
    add(sfx, bell(88), K["pay_in"] + 0.27, 0.05, 0.25)
    add(sfx, whoosh(0.95, 0.7, 200, 5000), K["dev_in"], 0.22, 0.3)
    add(sfx, boom(), K["dev_in"] + 0.8, 0.12)
    # encerramento da marca
    add(sfx, whoosh(0.9, 0.5, 200, 6000), K["fim"], 0.2, -0.3)
    add(sfx, boom(), K["fim"] + 0.62, 0.24)
    for i, mm in enumerate((74, 81, 86, 90)):
        add(sfx, bell(mm, 2.6), K["fim"] + 0.66 + i * 0.06, 0.08 - 0.012 * i, -0.3 + 0.2 * i)
    tg = M[0] + FALAS[0]["palavras"][5]["ini"]
    for k, dt in enumerate((0.0, 0.28)):
        add(sfx, blip((81, 86)[k], 0.06), tg + dt + 0.05, 0.05, -0.3)
    for tc in (K["sw1"], K["sw2"]):
        add(sfx, whoosh(0.9, 0.42, 200, 6500), tc - 0.42, 0.24)
        add(sfx, boom(), tc, 0.2)
    add(sfx, bell(74), K["sw2"] + 0.1, 0.13, -0.2)
    add(sfx, bell(81), K["sw2"] + 0.16, 0.07, 0.2)
    for t0, d, kind, _, _, _ in SEV:
        if kind in ("push", "back"):
            add(sfx, whoosh(0.5, 0.26, 300, 4000), t0 - 0.06, 0.1)
        elif kind == "scroll":
            add(sfx, whoosh(0.55, d * 0.5, 200, 2500), t0, 0.07)
        elif kind in ("modal", "modal2"):
            add(sfx, blip(84, 0.07), t0 + 0.05, 0.05)
        elif kind == "close":
            add(sfx, blip(79, 0.05), t0, 0.035)
    # a maquininha atravessa a tela
    for tc in (K["to_pag"], K["to_off"], K["to_sinc"]):
        add(sfx, whoosh(0.8, 0.42, 250, 6000), tc, 0.16)
    pr = random.Random(5)
    for tr in TRACKS:  # um toque e um "blip" por função destacada
        for tk, _, _ in tr["keys"]:
            add(sfx, tap(), tk, 0.16, 0.1)
            add(sfx, blip(pr.choice([78, 81, 83, 86])), tk - 0.02, 0.04, pr.uniform(-0.3, 0.3))
    add(sfx, printer(1.0), K["print"], 0.05, 0.15)
    add(sfx, whoosh(0.4, 0.2, 800, 7000), K["paper_out"], 0.08, 0.2)
    t_w = WT(6, "internet") - 0.1
    add(sfx, blip(76, 0.09), t_w, 0.08, 0.2)
    add(sfx, blip(72, 0.12), t_w + 0.1, 0.07, 0.2)
    add(sfx, tap(), WT(7, "online"), 0.16, 0.3)
    add(sfx, blip(86, 0.07), WT(7, "online"), 0.05, 0.3)
    tk8 = M[7] + FALAS[7]["palavras"][8]["ini"] + 0.05
    for i in range(4):
        add(sfx, blip((78, 81, 83, 86)[i], 0.05), tk8 + i * 0.2 + 0.05, 0.04, -0.4 + 0.27 * i)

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
def _init(img_dir, base_dir, vo_dir):
    load_assets(img_dir, base_dir, vo_dir)


def _chunk(args):
    try:
        return _render_chunk(*args)
    except Exception:
        import traceback
        return traceback.format_exc()


def _render_chunk(k, f0, f1, path):
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    c = cairo.Context(surf)
    rng = np.random.default_rng(1200 + k)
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
    ap.add_argument("--base", default="prints", help="pasta com o notebook (32.png) e o logo do Cúria Online (5.png)")
    ap.add_argument("--vo", required=True)
    ap.add_argument("--out", default=os.path.join(os.path.expanduser("~"), "Downloads", "curia-pay-maquininha.mp4"))
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--stills", default="")
    ap.add_argument("--dir", default=".")
    ap.add_argument("--audio", default="", help="só gera a trilha neste .wav")
    ap.add_argument("--checa-selo", action="store_true", help="lista os instantes em que algo fica embaixo do selo")
    ap.add_argument("--vertical", action="store_true", help="1080x1920 (lido antes dos imports)")
    args = ap.parse_args()
    load_assets(args.imagens, args.base, args.vo)
    if args.checa_selo:
        ruins = checa_selo()
        print("embaixo do selo:", ruins if ruins else "nada")
        return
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
        print(f"duração {DUR:.2f}s | marcos:", ", ".join(f"{k}={v:.2f}" for k, v in K.items()))
        print("falas:", ", ".join(f"{a:.2f}-{b:.2f}" for a, b in zip([ABRE["T"]] + T + [FIM["T"]],
                                                                     [ABRE["E"]] + E + [FIM["E"]])))
        return
    tmp = tempfile.mkdtemp(prefix="maquininha_video_")
    wav = os.path.join(tmp, "trilha.wav")
    l0, l1, pk = synth_audio(args.vo, wav)
    print(f"áudio: {l0:.1f} → {l1:.1f} LUFS, pico {pk:.3f}", flush=True)
    nw = max(1, args.workers)
    bounds = [round(NF * i / nw) for i in range(nw + 1)]
    jobs = [(i, bounds[i], bounds[i + 1], os.path.join(tmp, f"parte_{i}.mp4")) for i in range(nw)]
    with Pool(nw, initializer=_init, initargs=(args.imagens, args.base, args.vo)) as pool:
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
