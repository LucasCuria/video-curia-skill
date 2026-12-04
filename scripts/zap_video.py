#!/usr/bin/env python3
"""Cúria Zap: apresentação (1920x1080 @ 60 fps) do chat de autoatendimento da paróquia no WhatsApp, como produto do
Cúria Online.

Roteiro (curto, a pedido do usuário: só o mais importante do bot). 4ª versão (04/12/2026): sem a alfinetada aos
sistemas de identidade genérica (o usuário mandou tirar); logo depois da marca, a frase "chiclete", quase igual à do fim:
"Só o Cúria Zap dá a identidade visual da sua paróquia" (o logo do Zap sobe e a frase entra embaixo, com "Em parceria
com" + a logo da Cresol). Depois o Cúria Zap "atende com o nome e a foto da paróquia" (câmera perto do contato no alto da
conversa, com o destaque só na foto e no nome), o menu (liturgia diária, santo do dia, agenda e localização), a
contribuição (dízimo ou doações) na própria conversa "pelo Pix dinâmico, que é gratuito em parceria com a Cresol: sem
taxa por Pix recebido" (etiquetas "Pix dinâmico gratuito" com o símbolo da Cresol, "Em parceria com" + logo e "Sem taxa
por Pix recebido"; sem o fundo laranja da Cresol, que o usuário ainda não quer aqui), a integração com o Cúria Online
(dizimistas, tipos de oferta e recebimentos sincronizados; sem nenhuma tela do Curia Pay, a pedido do usuário) e a frase
"Só no Cúria Zap o atendimento tem a identidade da sua paróquia", com "Em parceria com" + Cresol embaixo; essa tela fica
1,5 s a mais para dar tempo de ler. Capa (--capa / --thumb): fundo claro, logo, a frase e o celular com o contato.

As telas do WhatsApp vêm da gravação do celular (zap_telas.py: quadros parados, sem as barras do Android, com o nome da
contato e a saudação da Concatedral Nossa Senhora da Glória, que o usuário
mandou usar como exemplo, e o QR Code fictício) e passam num iPhone desenhado em vetor, como no Fiel Online (a moldura
moldura.png do usuário tem as mesmas proporções da 68.png). As animações (balão chegando, folhas subindo, toques,
destaques) são feitas aqui. A barra de status do iPhone é desenhada (hora da conversa).

Marca Cúria Online (curia_marca.py, com a logo vertical nova): abertura "Cúria Online apresenta", selo no canto e o
bordão no fim. Logo do Cúria Zap em partes (zap_logo.py): o símbolo, "curia", "zap", os dois balões (os três pontos do
marinho "digitam") e "Chat de Autoatendimento". Narração:
  python narracao.py --video zap --rate +5% --dir narracao_zap

Uso:
  python zap_video.py --imagens prints_zap --vo narracao_zap [--out arquivo.mp4] [--workers 6]
  python zap_video.py --imagens prints_zap --vo narracao_zap --stills 3,12.5 --dir PASTA
  python zap_video.py ... --thumb capa.png   só a capa (miniatura)
  python zap_video.py ... --capa             o 1º quadro do vídeo é a capa
  python zap_video.py ... --cresol           versão Cresol (seção "Estilo Cresol" do SKILL.md): laranja da Cresol do
                                             logo do Zap até o encerramento da Cúria, logo do Zap e textos em branco,
                                             pílulas verdes, etiquetas brancas, "Em parceria com" + Cresol em branco
  python zap_video.py ... --vertical      versão vertical (1080x1920, Reels): texto em cima, celular embaixo no meio e
                                          o selo no canto de cima (mesma narração e mesma trilha)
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
from curia_video import (PI, TAU, W, H, FPS, clamp, prog, lerp, out3, in3, io3, bump, oback, _hex, P, col, font, adv,
                         text, head_lines, synced_words, pill, rrect, stroke_poly, shadow, glow, make_dots, smooth,
                         decode, write_wav, loudness, mf, norm, SR)
from festa_video import MIN_P, keyed, sweep
from pay_video import icon as icon_base, lowpass, true_peak
import curia_marca as cm
import cresol_logo as crl

cv.FAM = "Montserrat"          # a Gotham não está instalada; a Montserrat é a mais parecida
cv2.setNumThreads(1)

P.update({k: _hex(v) for k, v in dict(
    z_hi="#1B2A6B", z_lo="#060B24", z_navy2="#2F417F", z_ink="#05144F", z_card="#121B3A", z_line="#2C3B6E",
    z_text="#E8EEF8", z_muted="#9AA8C7", z_sub="#55648A", z_orange="#F5A23D", z_orange2="#E07B2A",
    z_green="#25D366", z_green2="#128C7E", z_teal="#14A38B", z_teal2="#0C7A67", z_blue="#3B82C4",
    z_blue2="#24609E", z_violet="#7C5CC4", z_violet2="#5B3FA6", z_red="#E5493A", z_gold="#F5B23D",
    z_lhi="#FFFFFF", z_llo="#E3E9F4", z_lline="#DCE3EF", z_metal="#D3D7DD", z_metal2="#8F959F",
    g_body="#C4C9D1", g_body2="#9EA6B2", g_screen="#EDF0F4", g_bar="#B7BEC9", g_line="#D5DAE1", g_text="#8E97A5",
    m_hi="#F9A04A", m_lo="#D45F0C", m_clara="#FFF1E2", m_cresol="#F4831F", m_cresolg="#035D45", m_cresolg2="#03795A",
).items()})
CREME = (1.0, 0.95, 0.86)      # brilho e anéis claros sobre o laranja da Cresol

LEAD_A = 1.85                 # "Cúria Online apresenta": a onda revela "CURIA" quando ele é dito
GAP_A = 0.35                  # da abertura à 1ª fala
GAPS = [0.55, 0.8, 0.7, 0.55, 0.65]
GAP_F = 1.95                  # da última fala ao bordão (+1,5 s na 4ª versão: tempo para ler a tela do fim)
TAIL = 1.7
DUR = 40.0                    # recalculado em load_assets: fim do bordão + TAIL
NF = int(round(FPS * DUR))

# ───────────────────────────── iPhone e telas ─────────────────────────────
FW, FH = 800, 1740            # tela plana do iPhone (a moldura do usuário: as mesmas proporções da 68.png do Fiel)
FCX, FCY = FW / 2, FH / 2
BZ, AR, RS = 26, 9, 92        # moldura preta, aro de metal e raio do canto da tela
BOTOES = [(-1, 314, 381), (-1, 444, 577), (-1, 620, 750), (1, 540, 750)]
KZ = FW / 576                 # px da gravação -> px da tela plana
APP_Y = 72                    # a área do app começa abaixo da barra de status desenhada
APP_H = int(round(1173 * KZ))
COR_TOPO = (10 / 255, 15 / 255, 21 / 255)      # cabeçalho do WhatsApp (escuro)
TELAS = ("oi", "saudacao", "menu", "menu_sel", "contrib", "contrib_doa", "pix")
FOLHAS = ("menu", "menu_sel", "contrib", "contrib_doa")
SURF, LAYER = {}, {}
INFO = {}
COR_BAIXO = None


def fp(x, y):
    """Ponto da gravação (área do app) -> tela plana."""
    return x * KZ, APP_Y + y * KZ


def fr(r):
    return (r[0] * KZ, APP_Y + r[1] * KZ, r[2] * KZ, APP_Y + r[3] * KZ)


# elementos das telas, em coordenadas da gravação (área do app: y = y do quadro - 40), medidos nos quadros
R_ESCOLHER = (24, 668, 390, 733)            # botão Escolher do balão de saudação
MENU_Y0, MENU_ROW = 427, 91                 # 1ª linha do menu e altura de cada uma


def menu_row(i):
    return (6, MENU_Y0 + i * MENU_ROW + 3, 570, MENU_Y0 + (i + 1) * MENU_ROW - 3)


R_CONTRIBUIR, R_LOCAL, R_FALAR, R_LITURGIA, R_AGENDA, R_SANTO, R_CONVIDAR = (menu_row(i) for i in range(7))
R_ENVIAR = (26, 1091, 550, 1147)
R_DIZIMO = (6, 886, 570, 971)
R_DOACOES = (6, 977, 570, 1062)
R_QR = (29, 552, 432, 957)
R_PIXMSG = (24, 115, 424, 360)
R_TOPO = (0, 0, 576, 72)
R_CONTATO = None                               # foto e nome do contato (de telas.json)

FALAS, T, M, E = [], [], [], []
ABRE, FIM = {}, {}
K = {}
POSE, SEV, TRACKS, SECTIONS, GLOWS, SHEENS = [], [], [], [], [], []
GRAD_N = GRAD_L = DOT_MASK = DOTS_N = DOTS_L = None
ZS, ZGEO = {}, {}


def WT(i, word, n=1):
    """Instante absoluto em que a n-ésima ocorrência de `word` é falada na fala i (1 a 6)."""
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


def surf_rgba(a):
    """numpy RGB(A) uint8 -> superfície cairo (ARGB pré-multiplicado)."""
    h, w = a.shape[:2]
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    v = np.ndarray((h, s.get_stride() // 4, 4), np.uint8, s.get_data())
    if a.shape[2] == 3:
        al = np.full((h, w), 255, np.uint8)
    else:
        al = a[..., 3]
    k = al.astype(np.float32) / 255
    for ch_out, ch_in in ((0, 2), (1, 1), (2, 0)):
        v[:, :w, ch_out] = np.clip(a[..., ch_in] * k + 0.5, 0, 255).astype(np.uint8)
    v[:, :w, 3] = al
    s.mark_dirty()
    return s


def surf_a8(a):
    h, w = a.shape
    s = cairo.ImageSurface(cairo.FORMAT_A8, w, h)
    v = np.ndarray((h, s.get_stride()), np.uint8, s.get_data())
    v[:, :w] = a
    s.mark_dirty()
    return s


def escala(a):
    """Imagem da gravação -> escala da tela plana."""
    h, w = a.shape[:2]
    return cv2.resize(a, (int(round(w * KZ)), int(round(h * KZ))), interpolation=cv2.INTER_LANCZOS4)


def load_assets(img_dir, vo_dir):
    global GRAD_N, GRAD_L, DOT_MASK, DOTS_N, DOTS_L, DUR, NF, COR_BAIXO
    with open(os.path.join(img_dir, "telas.json"), encoding="utf-8") as f:
        INFO.update(json.load(f))
    for n in TELAS:
        a = np.asarray(Image.open(os.path.join(img_dir, f"tela_{n}.png")).convert("RGB"))
        if n == "oi":
            COR_BAIXO = tuple(float(v) / 255 for v in np.median(a[-6:, 200:376].reshape(-1, 3), 0))
        SURF[n] = surf_rgba(escala(a))
    b = INFO["balao"]
    LAYER["balao"] = (surf_rgba(escala(np.asarray(Image.open(os.path.join(img_dir, "balao.png")).convert("RGBA")))),
                      fp(b[0], b[1]))
    for n in FOLHAS:
        a = np.asarray(Image.open(os.path.join(img_dir, f"folha_{n}.png")).convert("RGBA"))
        LAYER[n] = (surf_rgba(escala(a)), fp(0, INFO["topos"][n]))
    cm.carrega(img_dir)               # logo vertical da Cúria e a horizontal do selo
    crl.carrega(os.path.join(img_dir, "cresol.svg"))
    with open(os.path.join(img_dir, "zap.json"), encoding="utf-8") as f:
        ZGEO.update(json.load(f))
    for n in ("anel_ouro", "anel_navy", "estrela", "navy", "ouro", "curia", "zap", "balao_o", "balao_n", "sub"):
        a = np.asarray(Image.open(os.path.join(img_dir, f"zs_{n}.png")).convert("L")).copy()
        if n == "balao_n":            # sem os três pontos: eles são desenhados à parte, "digitando"
            yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]]
            for px, py, pr in ZGEO["pontos"]:
                a[np.hypot(xx - px, yy - py) < pr + 3] = 0
        ZS[n] = surf_a8(a)
    if CRESOL:                        # logo branca oficial (precisa do ZGEO e das partes do colorido)
        carrega_zap_branca(os.path.join(img_dir, "zap_branca.png"), img_dir)

    GRAD_N = cairo.RadialGradient(W * 0.5, H * 0.34, 60, W * 0.5, H * 0.34, 1400)
    GRAD_N.add_color_stop_rgb(0, *P["m_hi" if CRESOL else "z_hi"])
    GRAD_N.add_color_stop_rgb(1, *P["m_lo" if CRESOL else "z_lo"])
    GRAD_L = cairo.RadialGradient(W * 0.42, H * 0.42, 60, W * 0.42, H * 0.42, 1300)
    GRAD_L.add_color_stop_rgb(0, *P["z_lhi"])
    GRAD_L.add_color_stop_rgb(1, *P["z_llo"])
    DOT_MASK = cairo.RadialGradient(W / 2, H / 2, 150, W / 2, H / 2, 1150)
    DOT_MASK.add_color_stop_rgba(0, 0, 0, 0, 0.15)
    DOT_MASK.add_color_stop_rgba(1, 0, 0, 0, 1)
    DOTS_N = make_dots("white", 0.06)
    DOTS_L = make_dots("z_ink", 0.08)

    with open(os.path.join(vo_dir, "narracao.json"), encoding="utf-8") as f:
        todas = json.load(f)["falas"]
    assert len(todas) == 8 and len(GAPS) == 5, "a narração tem de ter as 8 falas de narracao.py --video zap"
    FALAS[:] = todas[1:7]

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
    marca(FIM, todas[7], E[-1] + GAP_F)
    DUR = math.ceil((FIM["E"] + TAIL) * FPS) / FPS
    NF = int(round(DUR * FPS))
    assert DUR <= 60, f"vídeo passaria de 1 minuto ({DUR:.2f}s)"
    assert [norm(w["palavra"]) for w in ABRE["fala"]["palavras"]] == ["cúria", "online", "apresenta", "cúria", "zap"]
    assert [norm(w["palavra"]) for w in FALAS[0]["palavras"]] == CHICLETE, "a 2ª fala mudou: refaça frase_chiclete"
    assert [norm(w["palavra"]) for w in FALAS[5]["palavras"]] == [
        "só", "no", "cúria", "zap", "o", "atendimento", "tem", "a", "identidade", "da", "sua", "paróquia"]
    assert [norm(w["palavra"]) for w in FIM["fala"]["palavras"]] == [
        "cúria", "online", "missão", "de", "servir", "a", "igreja"]
    build_timeline()


CHICLETE = ["só", "o", "cúria", "zap", "dá", "a", "identidade", "visual", "da", "sua", "paróquia"]
CAPA = False      # --capa: o 1º quadro do vídeo é a capa (a miniatura que WhatsApp e redes mostram)
# --cresol: ligado só pelo main/_init deste script (eventos_video e escala_video importam este módulo e têm o seu
# próprio --cresol; aqui ele não pode ser lido do sys.argv na importação)
CRESOL = False
LAR_D = 0.7       # duração dos círculos que abrem o laranja (no logo do Zap) e, no fim, o claro (no logo da Cúria)


def liga_cresol():
    global CRESOL, ZNAVY, ZOURO
    CRESOL = True
    ZNAVY = ZOURO = (1.0, 1.0, 1.0)     # (o logo do Zap no laranja é a logo branca oficial: zap_logo_branca)


def tinta():        # texto principal: marinho no claro, branco no laranja
    return "white" if CRESOL else "z_ink"


def tinta2():       # destaque: laranja no claro, creme no laranja
    return "m_clara" if CRESOL else "z_orange2"


def traco():        # traço embaixo das frases
    return "m_clara" if CRESOL else "z_orange"


# ───────────────────────────── geometria ─────────────────────────────
def pose_on(fx, fy, s, vx, vy):
    """Pose (centro x, centro y, escala, giro) que leva o ponto (fx, fy) da tela plana a (vx, vy) no vídeo."""
    return vx - (fx - FCX) * s, vy - (fy - FCY) * s, s, 0.0


def flat_to_video(pose, fx, fy):
    x, y, s, r = pose
    dx, dy = (fx - FCX) * s, (fy - FCY) * s
    return x + dx * math.cos(r) - dy * math.sin(r), y + dx * math.sin(r) + dy * math.cos(r)


def phone_pose(t):
    x, y, s, r = keyed(t, POSE)
    k = s / 0.52
    return x, y + 6 * k * math.sin(t * 0.9), s, r + 0.004 * math.sin(t * 0.7 + 1.0)


# ───────────────────────────── roteiro (amarrado às palavras da narração) ─────────────────────────────
P_FORA = (1380, 1900, 0.84, 0.16)
P_INT = (470, 560, 0.46, 0.0)
P_SAI = (1500, 1900, 0.62, 0.2)
# poses com a câmera perto da tela (o texto da conversa fica legível): o ponto (x, y) da tela plana vai para (vx, vy).
# A borda direita do celular fica antes do selo do canto (x 1688) quando ele passa da borda de baixo do vídeo
FOCO_BALAO = (281, 794)            # meio do balão de saudação (tela plana)
FOCO_CONTATO = (400, 122)          # meio da barra do contato (foto e nome), no alto da conversa
FOCO_MENU = (400, 1107)            # meio do menu (e, na mesma pose, a folha de contribuição e o QR Code)
CARD = (1290, 500, 330, 410)       # cartão do Cúria Online na integração: centro x, centro y, largura, altura
COL_X = 560                        # eixo da coluna de texto no encerramento

# vertical (1080x1920, Reels): o texto fica em cima (de TOPO_TX para baixo, abaixo do selo do canto de cima) e o
# celular embaixo, no meio, com o topo em V_TOPO
VERT = H > W
TOPO_TX, TX_V = 200, 90
V_TOPO = 830
V_FIM = 950                        # topo da moldura no encerramento (vertical)
if VERT:
    P_FORA = (760, H + 1150, 0.9, 0.12)
    P_INT = (W / 2, 1495, 0.42, 0.0)
    P_SAI = (760, H + 1150, 0.8, 0.12)
    CARD = (300, 720, 330, 410)
    COL_X = W / 2


def build_timeline():
    K.clear()
    # abertura da marca (como no Cúria Festa): a onda revela "CURIA" quando ele é dito
    K["c_onda"] = WX(ABRE, "cúria") - 0.3
    K["c_toque"] = K["c_onda"] - 0.45
    K["c_figuras"] = K["c_toque"] - 0.7
    K["c_redemoinho"] = max(0.0, K["c_figuras"] - 0.4)
    K["c_sub"] = WX(ABRE, "online") + 0.05
    K["apresenta"] = WX(ABRE, "apresenta") - 0.05
    K["voa"] = WX(ABRE, "apresenta") + 0.5        # a logo vai para o selo do canto
    K["zap_in"] = WX(ABRE, "cúria", 2) - 0.05     # e o logo do Cúria Zap se monta
    assert K["c_figuras"] >= 0.3, "a abertura precisa de tempo antes da fala"
    assert K["c_sub"] + 0.18 + 0.45 <= K["voa"], "a logo voa antes de terminar de se montar"
    assert K["c_onda"] + cm.ONDA_DUR <= K["voa"], "a onda ainda está na tela quando a logo voa"
    # frase "chiclete" (quase igual à do fim): o logo do Zap sobe e a frase entra embaixo, palavra por palavra;
    # embaixo, "Em parceria com" + Cresol
    K["zap_sobe"] = T[0] - 0.5                   # já parado quando ela diz "Só"
    assert K["zap_sobe"] + 0.5 <= T[0] - 0.05 + FALAS[0]["palavras"][0]["ini"], "a frase entra com o logo subindo"
    K["par_ini"] = K["zap_sobe"] + 0.35
    K["sw1"] = E[0] + 0.22
    K["dev_in"] = K["sw1"] + 0.05
    # personalidade: o balão chega e o nome da paróquia se destaca
    K["balao"] = max(WT(2, "atende") - 0.3, K["dev_in"] + 0.95)    # o celular já parou
    K["contato"] = WT(2, "nome") - 0.08
    K["nome"] = WT(2, "paróquia") - 0.12
    K["whats"] = WT(2, "whatsapp") - 0.05
    K["app"] = WT(2, "aplicativo") - 0.2
    # menu: o celular vai para a esquerda, toque em Escolher e a folha sobe
    K["mv_l"] = E[1] + 0.05
    K["tap_esc"] = E[1] + 0.3
    K["menu"] = K["tap_esc"] + 0.08
    assert K["menu"] + 0.35 <= WT(3, "liturgia") - 0.02, "o menu não abriu antes de 'liturgia'"
    # contribuição: toque em Contribuir, a folha troca; dízimo e doações; o Pix
    K["tap_ctb"] = E[2] + 0.1
    K["troca"] = K["tap_ctb"] + 0.16
    assert K["troca"] + 0.55 <= WT(4, "dízimo") - 0.02, "a folha de contribuição não abriu antes de 'dízimo'"
    K["tap_doa"] = WT(4, "doações") + 0.1
    K["pix"] = WT(4, "conversa") - 0.3              # a mensagem do Pix chega quando ela diz "conversa"
    assert K["tap_doa"] + 0.15 <= K["pix"], "o Pix entra antes do toque em Doações"
    K["msg"] = K["pix"] + 0.5                       # destaque na mensagem (depois de a conversa parar de subir)
    K["qr"] = WT(4, "pix") + 0.03                   # e no QR Code em "Pix dinâmico"
    assert K["qr"] - 0.3 >= K["msg"], "o destaque vai para o QR Code antes de pousar na mensagem"
    K["cresol"] = WT(4, "cressol") - 0.05           # "em parceria com a Cresol"
    K["taxa"] = WT(4, "taxa") - 0.05
    # integração
    K["int"] = E[3] + 0.15
    K["sinc"] = WT(5, "sincronizados") - 0.05
    K["sw2"] = E[4] + 0.26
    K["fim_nome"] = WT(6, "identidade") - 0.1
    K["fim"] = FIM["T"] - 0.33                   # encerramento da marca: o selo volta para o centro (a tela do
    assert K["fim"] >= E[5] + 1.6                # Zap fica 1,5 s a mais que na 3ª versão, para dar tempo de ler)
    K["end_all"] = K["fim"] + 0.25

    # telas: (início, duração, tipo, de, para)
    SEV[:] = [
        (0.0, 0.0, "cut", "oi", "oi"),
        (K["balao"], 0.42, "balao", "oi", "saudacao"),
        (K["menu"], 0.36, "sobe", "saudacao", "menu"),
        (K["tap_ctb"] + 0.06, 0.0, "cut", "menu", "menu_sel"),
        (K["troca"], 0.55, "troca", "menu_sel", "contrib"),
        (K["tap_doa"] + 0.06, 0.0, "cut", "contrib", "contrib_doa"),
        (K["pix"], 0.45, "pix", "contrib_doa", "pix"),
        (K["sw2"], 0.0, "cut", "pix", "saudacao"),
    ]
    for (a0, d0, ka, *_), (b0, _, kb, *_) in zip(SEV, SEV[1:]):
        assert a0 + d0 <= b0 + 1e-6, f"troca '{kb}' em {b0:.2f}s começa antes de '{ka}' terminar"
    SHEENS[:] = [K["dev_in"] + 0.9, K["menu"] + 0.4, K["pix"] + 0.5, K["sw2"] + 0.45]

    if VERT:   # o celular embaixo do texto: o topo da moldura em V_TOPO (no fim, um pouco mais embaixo)
        z_balao = pose_on(*FOCO_CONTATO, 1.0, W / 2, V_TOPO + (FOCO_CONTATO[1] + BZ + AR) * 1.0)
        z_menu = pose_on(FW / 2, 0, 0.62, W / 2, V_TOPO + (BZ + AR) * 0.62)       # a tela inteira
        z_fim = pose_on(*FOCO_CONTATO, 0.8, W / 2, V_FIM + (FOCO_CONTATO[1] + BZ + AR) * 0.8)
    else:
        z_balao = pose_on(*FOCO_CONTATO, 1.0, 1240, 270)   # a câmera no contato (foto e nome da paróquia)
        z_menu = pose_on(*FOCO_MENU, 0.62, 530, 600)
        z_fim = pose_on(*FOCO_BALAO, 0.66, 1300, 560)
        for nome_, ps_ in (("balão", z_balao), ("fim", z_fim)):
            dir_ = flat_to_video(ps_, FW + BZ + AR, 0)[0]
            assert dir_ <= cm.SELO[0] - 8, f"o celular ({nome_}) encosta no selo do canto: borda direita em {dir_:.0f}"
    POSE[:] = [
        (0.0, P_FORA, 0.0),
        (K["dev_in"], P_FORA, 0.0),
        (K["dev_in"] + 0.9, z_balao, 0.9),
        (K["mv_l"] + 0.7, z_menu, 0.7),
        (K["int"] + 0.7, P_INT, 0.7),
        (K["sw2"] + 0.02, z_fim, 0.0),
        (K["fim"] - 0.22, z_fim, 0.0),
        (K["fim"] + 0.3, P_SAI, 0.52),            # sai antes de a logo do selo passar por cima dele
    ]
    GLOWS[:] = [(0.0, P["z_green"], 0.0), (K["mv_l"] + 0.3, P["z_orange"], 0.5),
                (K["troca"] + 0.2, P["z_teal"], 0.5), (K["int"] + 0.3, P["z_blue"], 0.5)]

    def tr(keys, rad, t_in, t_out, fino=False):
        """keys: (instante, retângulo (gravação), duração do movimento, toque?, ponto do toque (fração)). fino: contorno
        mais fino e colado (para palavras dentro do texto, onde as linhas são próximas)"""
        TRACKS.append(dict(keys=[(k[0], fr(k[1]), k[2], k[3]) + tuple(k[4:]) for k in keys], rad=rad, t_in=t_in,
                           t_out=t_out, fino=fino))

    TRACKS.clear()
    cc = INFO["contato_caixa"]
    rc = (cc[0] - 4, cc[1] - 5, cc[2] + 6, cc[3] + 5)
    tr([(K["contato"], rc, 0.0, False)], 14, K["contato"] - 0.2, K["mv_l"] + 0.1)
    tr([(K["fim_nome"], rc, 0.0, False)], 14, K["fim_nome"] - 0.2, K["fim"] + 0.1)
    tr([(K["tap_esc"], R_ESCOLHER, 0.0, True, (0.5, 0.5))], 18, K["tap_esc"] - 0.3, K["menu"] + 0.1)
    tr([(WT(3, "liturgia") - 0.05, R_LITURGIA, 0.0, False), (WT(3, "santo") - 0.05, R_SANTO, 0.3, False),
        (WT(3, "agenda") - 0.05, R_AGENDA, 0.3, False), (WT(3, "localização") - 0.05, R_LOCAL, 0.35, False),
        (K["tap_ctb"], R_CONTRIBUIR, 0.3, True, (0.88, 0.5))], 18,
       max(WT(3, "liturgia") - 0.25, K["menu"] + 0.36), K["troca"])           # só depois de a folha parar
    tr([(WT(4, "dízimo") - 0.05, R_DIZIMO, 0.0, False), (WT(4, "doações") - 0.05, R_DOACOES, 0.25, False),
        (K["tap_doa"], R_DOACOES, 0.0, True, (0.88, 0.5))], 18,
       max(WT(4, "dízimo") - 0.25, K["troca"] + 0.55), K["pix"] + 0.05)
    tr([(K["msg"], R_PIXMSG, 0.0, False), (K["qr"], R_QR, 0.3, False)], 20,
       K["pix"] + 0.47, K["int"] + 0.05)     # depois de a conversa parar de subir
    for x in TRACKS:
        for (ta, *_), (tb, _, mv, *_) in zip(x["keys"], x["keys"][1:]):
            assert tb - mv >= ta - 1e-6, f"destaque: movimento que chega em {tb:.2f}s começa antes de {ta:.2f}s"
        assert x["keys"][-1][0] < x["t_out"], f"destaque em {x['keys'][-1][0]:.2f}s depois de a tela sair"
    for (ta, _, _), (tb, _, mv) in zip(POSE, POSE[1:]):
        assert tb - mv >= ta - 1e-6, f"celular: movimento que chega em {tb:.2f}s começa antes de {ta:.2f}s"

    # coluna de texto, uma seção por assunto: cada etiqueta sai voando do elemento destacado na mesma palavra
    contato = (cc[0], cc[1], cc[2], cc[3])
    SECTIONS[:] = [
        dict(side="L", tag="PERSONALIZADO", g=("z_orange", "z_orange2"), head=["Com a identidade", "da sua paróquia"],
             t0=T[1] + 0.1, t1=K["mv_l"] + 0.15, chips=[
                (WT(2, "foto") - 0.05, "church", "Nome e foto da paróquia", "z_orange", contato),
                (K["whats"], "chat", "Direto no WhatsApp", "z_green2", R_TOPO),
                (K["app"], "noapp", "Sem instalar aplicativo", "z_blue", None)]),
        dict(side="R", tag="SUA PARÓQUIA", g=("z_teal", "z_teal2"), head=["Sempre presente"],
             t0=K["mv_l"] + 0.55, t1=E[2] + 0.3, chips=[
                (WT(3, "liturgia") - 0.05, "book", "Liturgia diária", "z_violet", R_LITURGIA),
                (WT(3, "santo") - 0.05, "halo", "Santo do dia", "z_orange", R_SANTO),
                (WT(3, "agenda") - 0.05, "cal", "Agenda paroquial", "z_blue", R_AGENDA),
                (WT(3, "localização") - 0.05, "pin", "Localização", "z_red", R_LOCAL)]),
        dict(side="R", tag="CONTRIBUIÇÕES", g=("z_green2", "z_teal2"), head=["Direto na conversa"],
             t0=E[2] + 0.45, t1=K["int"] + 0.1, chips=[
                (WT(4, "dízimo") - 0.05, "hand", "Dízimo e doações", "z_orange", R_DIZIMO),
                (K["qr"] + 0.05, "cresol", "Pix dinâmico gratuito", "white", R_QR),
                (K["cresol"], "parceria", "Em parceria com", "white", None),     # etiqueta branca com a logo
                (K["taxa"], "coin", "Sem taxa por Pix recebido", "z_teal", None)]),
    ]


# ───────────────────────────── tela do celular ─────────────────────────────
def pinta(c, nome, alpha=1.0, dy=0.0):
    c.save()
    c.rectangle(0, APP_Y, FW, APP_H)
    c.clip()
    c.set_source_surface(SURF[nome], 0, APP_Y + dy)
    if alpha >= 1:
        c.paint()
    else:
        c.paint_with_alpha(alpha)
    c.restore()


def escurece(c, a):
    """O fundo atrás das folhas escurece (0,68x, medido na gravação)."""
    if a <= MIN_P:
        return
    c.rectangle(0, APP_Y, FW, APP_H)
    c.set_source_rgba(0, 0, 0, (1 - INFO["escurece"]) * a)
    c.fill()


def folha(c, nome, e):
    """Folha que sobe de baixo: e = 0 (fora) a 1 (no lugar)."""
    if e <= MIN_P:
        return
    s, (x, y) = LAYER[nome]
    c.save()
    c.rectangle(0, APP_Y, FW, APP_H)
    c.clip()
    c.set_source_surface(s, x, y + (1 - e) * (APP_Y + APP_H - y))
    c.paint()
    c.restore()


CONVERSA = (72, 1092)          # faixa da conversa na gravação (entre o cabeçalho e a barra de digitação)


def empurra(c, a, b, e):
    """Mensagens novas chegando: a conversa de a sobe e a de b entra por baixo; cabeçalho e barra de digitação ficam
    parados (são iguais nas duas telas)."""
    pinta(c, b)
    y0, y1 = APP_Y + CONVERSA[0] * KZ, APP_Y + CONVERSA[1] * KZ
    D = y1 - y0
    corte = y1 - e * D
    c.save()
    c.rectangle(0, y0, FW, corte - y0)          # em cima: a conversa de a, subindo
    c.clip()
    c.set_source_surface(SURF[a], 0, APP_Y - e * D)
    c.paint()
    c.restore()
    c.save()
    c.rectangle(0, corte, FW, y1 - corte)       # embaixo: a conversa de b, entrando
    c.clip()
    c.set_source_surface(SURF[b], 0, APP_Y + (1 - e) * D)
    c.paint()
    c.restore()


def balao(c, u):
    """O balão da saudação chega: cresce a partir do bico (canto de cima à esquerda) e aparece."""
    s, (x, y) = LAYER["balao"]
    e = oback(clamp(u), 1.4)
    k = lerp(0.72, 1.0, e)
    c.save()
    c.translate(x, y)
    c.scale(k, k)
    c.translate(-x, -y)
    c.set_source_surface(s, x, y)
    c.paint_with_alpha(min(1.0, u * 2.5))
    c.restore()


def conteudo(c, t):
    state = SEV[0][4]
    for t0, d, kind, a, b in SEV:
        if t < t0:
            break
        if t < t0 + d:
            u = (t - t0) / d
            if kind == "balao":
                pinta(c, a)
                balao(c, u)
            elif kind == "sobe":
                pinta(c, a)
                escurece(c, smooth(u))
                folha(c, b, out3(u))
            elif kind == "troca":                  # a folha do menu desce e a da contribuição sobe
                pinta(c, "saudacao")
                escurece(c, 1.0)
                if u < 0.4:
                    folha(c, a, 1 - in3(u / 0.4))
                else:
                    folha(c, b, out3((u - 0.4) / 0.6))
            elif kind == "pix":                    # a folha desce e as mensagens novas (o Pix) empurram a conversa
                if u < 0.35:
                    pinta(c, "saudacao")
                    escurece(c, 1 - smooth(u / 0.35))
                    folha(c, a, 1 - in3(u / 0.35))
                else:
                    empurra(c, "saudacao", b, io3((u - 0.35) / 0.65))
            return
        state = b
    pinta(c, state)


def barra_status(c, t):
    """Barra de status do iPhone (desenhada): hora da conversa, sinal, wi-fi e bateria."""
    c.rectangle(0, 0, FW, APP_Y + 1)
    c.set_source_rgb(*COR_TOPO)
    c.fill()
    hora = "13:35" if K["pix"] + 0.2 <= t < K["sw2"] else "13:34"
    c.select_font_face("Segoe UI", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    c.set_font_size(29)
    e = c.text_extents(hora)
    c.move_to(150 - e.x_advance / 2, 48)
    c.set_source_rgb(1, 1, 1)
    c.show_text(hora)
    c.new_path()
    x0, yb = 586, 48                                    # sinal: quatro barras
    for i in range(4):
        h = 8 + 4.5 * i
        rrect(c, x0 + i * 9, yb - h, 6, h, 1.6)
        c.fill()
    cx, cy = 652, 49                                    # wi-fi: três arcos e o ponto
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    for r in (8, 15, 22):
        c.arc(cx, cy, r, -PI * 0.75, -PI * 0.25)
        c.set_line_width(4.2)
        c.stroke()
    c.arc(cx, cy - 1, 2.4, 0, TAU)
    c.fill()
    bx, by = 688, 31                                    # bateria
    rrect(c, bx, by, 44, 21, 6)
    c.set_source_rgba(1, 1, 1, 0.45)
    c.set_line_width(2.2)
    c.stroke()
    rrect(c, bx + 3.5, by + 3.5, 32, 14, 3.5)
    c.set_source_rgb(1, 1, 1)
    c.fill()
    rrect(c, bx + 46, by + 7, 3.5, 7, 1.5)
    c.set_source_rgba(1, 1, 1, 0.45)
    c.fill()


def rodape(c):
    """Abaixo da área do app: a cor da parede e o indicador de início do iPhone."""
    c.rectangle(0, APP_Y + APP_H - 1, FW, FH - (APP_Y + APP_H) + 1)
    c.set_source_rgb(*COR_BAIXO)
    c.fill()
    rrect(c, FW / 2 - 135, FH - 24, 270, 9, 4.5)
    c.set_source_rgba(1, 1, 1, 0.85)
    c.fill()


def foco(c, r, a, rad, pad=8, fino=False):
    x0, y0, x1, y1 = r[0] - pad, r[1] - pad, r[2] + pad, r[3] + pad
    halo = ((16, 0.10), (9, 0.2)) if fino else ((40, 0.08), (26, 0.14), (15, 0.24))
    for lw, aa in halo:
        rrect(c, x0, y0, x1 - x0, y1 - y0, rad)
        col(c, "z_gold", a * aa)
        c.set_line_width(lw)
        c.stroke()
    rrect(c, x0, y0, x1 - x0, y1 - y0, rad)
    col(c, "z_gold", a)
    c.set_line_width(4 if fino else 7)
    c.stroke()


def tap_pt(r, k):
    fx, fy = k[4] if len(k) > 4 else (0.5, 0.55)
    return lerp(r[0], r[2], fx), lerp(r[1], r[3], fy)


def efeitos(c, t):
    # o resto da tela escurece (uma vez, com todos os destaques vazados)
    ativos = []
    for tr in TRACKS:
        a = out3(prog(t, tr["t_in"], tr["t_in"] + 0.2)) * (1 - prog(t, tr["t_out"] - 0.16, tr["t_out"]))
        if a > MIN_P:
            ativos.append((tr, a, keyed(t, [(k[0], k[1], k[2]) for k in tr["keys"]])))
    if ativos:
        amax = max(a for _, a, _ in ativos)
        c.save()
        c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        c.rectangle(-50, -50, FW + 100, FH + 100)
        for tr, a, r in ativos:
            pad = 3 if tr["fino"] else 8
            rrect(c, r[0] - pad, r[1] - pad, r[2] - r[0] + 2 * pad, r[3] - r[1] + 2 * pad, tr["rad"])
        c.set_source_rgba(0.02, 0.05, 0.16, 0.24 * amax)
        c.fill()
        c.restore()
    for tr, a, r in ativos:
        foco(c, r, a, tr["rad"], pad=3 if tr["fino"] else 8, fino=tr["fino"])
        for k in tr["keys"]:
            if not k[3]:
                continue
            tk = k[0]
            fx_, fy_ = tap_pt(k[1], k)
            p = prog(t, tk - 0.02, tk + 0.55)
            if 0 < p < 1:
                c.arc(fx_, fy_, lerp(30, 150, out3(p)), 0, TAU)
                col(c, "z_gold", 0.85 * (1 - p) * a)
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
            c.set_source_rgba(*P["z_ink"], 0.55 * a * vis)
            c.set_line_width(5)
            c.stroke()
    # QR do Pix: uma linha de leitura passa duas vezes quando ele é destacado
    p = prog(t, K["qr"] + 0.1, K["qr"] + 1.2)
    if 0 < p < 1:
        x0, y0, x1, y1 = fr(R_QR)
        yy = lerp(y0 + 25, y1 - 25, 0.5 - 0.5 * math.cos(p * TAU))
        c.rectangle(x0 + 12, yy - 3, x1 - x0 - 24, 6)
        col(c, "z_gold", 0.9 * math.sin(PI * p))
        c.fill()


def reflexo(c, t):
    g = cairo.LinearGradient(0, 0, FW, FH * 0.6)
    g.add_color_stop_rgba(0, 1, 1, 1, 0.07)
    g.add_color_stop_rgba(0.45, 1, 1, 1, 0.0)
    c.set_source(g)
    c.paint()
    for t0 in SHEENS:
        p = prog(t, t0, t0 + 0.75)
        if 0 < p < 1:
            x = lerp(-700, FW + 700, io3(p))
            g = cairo.LinearGradient(x - 170, 0, x + 170, 260)
            g.add_color_stop_rgba(0, 1, 1, 1, 0)
            g.add_color_stop_rgba(0.5, 1, 1, 1, 0.22)
            g.add_color_stop_rgba(1, 1, 1, 1, 0)
            c.set_source(g)
            c.paint()


def tela(c, t):
    barra_status(c, t)
    conteudo(c, t)
    rodape(c)


def iphone(c, t, pose):
    x, y, s, r = pose
    if y - s * (FH / 2 + 60) > H + 10:
        return
    c.save()
    c.translate(x, y)
    c.rotate(r)
    c.scale(s, s)
    c.translate(-FCX, -FCY)
    x0, y0 = -BZ - AR, -BZ - AR
    w0, h0 = FW + 2 * (BZ + AR), FH + 2 * (BZ + AR)
    R = RS + BZ + AR
    shadow(c, x0, y0, w0, h0, R, 34, 0.42, 30)
    for lado, ya, yb in BOTOES:
        bx = x0 - 8 if lado < 0 else x0 + w0 - 3
        rrect(c, bx, ya, 11, yb - ya, 4)
        col(c, "z_metal2")
        c.fill()
    rrect(c, x0, y0, w0, h0, R)
    g = cairo.LinearGradient(x0, y0, x0 + w0, y0 + h0)
    g.add_color_stop_rgb(0, *P["z_metal"])
    g.add_color_stop_rgb(0.5, *P["z_metal2"])
    g.add_color_stop_rgb(1, *P["z_metal"])
    c.set_source(g)
    c.fill()
    rrect(c, x0 + 2.5, y0 + 2.5, w0 - 5, h0 - 5, R - 2.5)
    c.set_source_rgba(1, 1, 1, 0.5)
    c.set_line_width(2)
    c.stroke()
    rrect(c, -BZ, -BZ, FW + 2 * BZ, FH + 2 * BZ, RS + BZ)
    c.set_source_rgb(0.035, 0.035, 0.045)
    c.fill()
    c.save()
    rrect(c, 0, 0, FW, FH, RS)
    c.clip()
    tela(c, t)
    efeitos(c, t)
    reflexo(c, t)
    c.restore()
    c.restore()


# ───────────────────────────── logo do Cúria Zap ─────────────────────────────
ZNAVY, ZOURO = cm.NAVY, cm.LARANJA
# logo branca oficial do Cúria Zap (do usuário, 2374x1149, com os dois balões vazados e "Chat de Autoatendimento"):
# na versão Cresol ela entra no lugar do logo colorido. Tem o mesmo desenho do colorido: reduzida para 1272x616 cai em
# cima do quadro do ZGEO, e cada pixel vai para a parte do colorido mais próxima (símbolo, curia, zap, os dois balões e
# o subtítulo), para ela se montar igual.
ZB = {}
ZB_GRUPOS = {"simbolo": ("anel_ouro", "anel_navy", "estrela", "navy", "ouro"), "curia": ("curia",), "zap": ("zap",),
             "balao_o": ("balao_o",), "balao_n": ("balao_n",), "sub": ("sub",)}


def carrega_zap_branca(path, img_dir):
    from scipy import ndimage
    im = Image.open(path).convert("RGBA")
    assert abs(im.width / im.height - 1272 / 616) < 0.01, f"logo branca do Zap com outra proporção: {im.size}"
    a = np.asarray(im.resize((1272, 616), Image.LANCZOS))[..., 3].astype(np.float32)
    ms = {}
    for g, ns in ZB_GRUPOS.items():
        m = np.zeros((616, 1272), bool)
        for n in ns:
            m |= np.asarray(Image.open(os.path.join(img_dir, f"zs_{n}.png")).convert("L")) > 40
        ms[g] = m
    ms["balao_o"] &= ~ms["balao_n"]          # o balão marinho fica por cima do laranja
    nomes = list(ms)
    lab = np.stack([ndimage.distance_transform_edt(~ms[n]) for n in nomes]).argmin(0)
    yy, xx = np.mgrid[0:616, 0:1272]
    for i, n in enumerate(nomes):
        q = np.where(lab == i, a, 0)
        if n == "balao_n":                   # sem os três pontos: eles são desenhados à parte, "digitando"
            for px, py, pr in ZGEO["pontos"]:
                q[np.hypot(xx - px, yy - py) < pr + 3] = 0
        ZB[n] = surf_a8(q.astype(np.uint8))


def zap_logo_branca(c, x, y, s, t, t0, a=1.0, pontos=True):
    """A logo branca do Zap montada como a colorida: o símbolo cresce girando, "curia" e "zap" entram da esquerda, os
    balões saltam (o dos textos e depois o dos três pontos digitando) e "Chat de Autoatendimento" sobe."""
    if a <= MIN_P or t < t0:
        return
    G = ZGEO
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    c.push_group()

    def mb(nome, al):
        if al > MIN_P:
            c.set_source_rgba(1, 1, 1, al)
            c.mask_surface(ZB[nome], 0, 0)

    cx, cy = G["centro"]
    ps = prog(t, t0, t0 + 0.55)
    if ps > MIN_P:
        k = oback(ps, 1.6)
        c.save()
        cm.em_volta(c, cx, cy + 120, max(k, 0.01), -0.5 * (1 - min(k, 1.0)))
        mb("simbolo", min(1.0, ps * 2.5))
        c.restore()
    for nome, d0, d1 in (("curia", 0.12, 0.6), ("zap", 0.3, 0.75)):
        p = out3(prog(t, t0 + d0, t0 + d1))
        if p > MIN_P:
            x0, y0, x1, y1 = G[f"zs_{nome}"]
            c.save()
            c.rectangle(x0 - 10, y0 - 10, (x1 - x0 + 20) * p, y1 - y0 + 20)
            c.clip()
            c.translate(-40 * (1 - p), 0)
            mb(nome, min(1.0, p * 1.4))
            c.restore()
    for nome, d0, piv in (("balao_o", 0.5, (1000, 445)), ("balao_n", 0.64, (1135, 515))):
        p = prog(t, t0 + d0, t0 + d0 + 0.45)
        if p > MIN_P:
            k = oback(p, 2.0)
            al = min(1.0, p * 3)
            c.save()
            cm.em_volta(c, piv[0], piv[1], max(k, 0.01))
            mb(nome, al)
            if nome == "balao_n":
                for i, (px, py, pr) in enumerate(G["pontos"]):
                    fase = (t - (t0 + 0.95) - i * 0.14) / 0.42
                    pulo = bump(fase % 1.0) if pontos and fase > 0 and t < t0 + 3.2 else 0.0
                    c.arc(px, py - 11 * pulo, pr - 0.6, 0, TAU)
                    c.set_source_rgba(1, 1, 1, al)
                    c.fill()
            c.restore()
    p = out3(prog(t, t0 + 0.78, t0 + 1.25))
    if p > MIN_P:
        c.save()
        c.translate(0, 26 * (1 - p))
        mb("sub", p)
        c.restore()
    c.pop_group_to_source()
    c.paint_with_alpha(a)
    c.restore()


def zmask(c, nome, rgb, a=1.0):
    if a <= MIN_P:
        return
    c.set_source_rgba(*rgb, a)
    c.mask_surface(ZS[nome], 0, 0)


def zap_logo(c, x, y, s, t, t0, a=1.0, pontos=True):
    """Logo do Cúria Zap (1272x616) com o canto de cima à esquerda em (x, y), montado a partir de t0: o símbolo cresce
    girando, "curia" e "zap" aparecem da esquerda, os balões saltam (o laranja e depois o marinho, com os três pontos
    digitando) e "Chat de Autoatendimento" sobe. Na versão Cresol, a logo branca oficial (zap_logo_branca)."""
    if CRESOL:
        zap_logo_branca(c, x, y, s, t, t0, a, pontos)
        return
    if a <= MIN_P or t < t0:
        return
    G = ZGEO
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    c.push_group()
    cx, cy = G["centro"]
    ps = prog(t, t0, t0 + 0.55)
    if ps > MIN_P:
        k = oback(ps, 1.6)
        c.save()
        cm.em_volta(c, cx, cy + 120, max(k, 0.01), -0.5 * (1 - min(k, 1.0)))
        al = min(1.0, ps * 2.5)
        zmask(c, "anel_ouro", ZOURO, al)
        zmask(c, "anel_navy", ZNAVY, al)
        zmask(c, "estrela", (1, 1, 1), al)
        zmask(c, "navy", ZNAVY, al)
        zmask(c, "ouro", ZOURO, al)
        c.restore()
    for nome, cor, d0, d1 in (("curia", ZNAVY, 0.12, 0.6), ("zap", ZOURO, 0.3, 0.75)):
        p = out3(prog(t, t0 + d0, t0 + d1))
        if p > MIN_P:
            x0, y0, x1, y1 = G[f"zs_{nome}"]
            c.save()
            c.rectangle(x0 - 10, y0 - 10, (x1 - x0 + 20) * p, y1 - y0 + 20)
            c.clip()
            c.translate(-40 * (1 - p), 0)
            zmask(c, nome, cor, min(1.0, p * 1.4))
            c.restore()
    for nome, cor, d0, piv in (("balao_o", ZOURO, 0.5, (1000, 445)), ("balao_n", ZNAVY, 0.64, (1135, 515))):
        p = prog(t, t0 + d0, t0 + d0 + 0.45)
        if p > MIN_P:
            k = oback(p, 2.0)
            c.save()
            cm.em_volta(c, piv[0], piv[1], max(k, 0.01))
            zmask(c, nome, cor, min(1.0, p * 3))
            if nome == "balao_n":
                for i, (px, py, pr) in enumerate(G["pontos"]):
                    fase = (t - (t0 + 0.95) - i * 0.14) / 0.42
                    pulo = bump(fase % 1.0) if pontos and fase > 0 and t < t0 + 3.2 else 0.0
                    c.arc(px, py - 11 * pulo, pr, 0, TAU)
                    c.set_source_rgba(*ZNAVY, min(1.0, p * 3))
                    c.fill()
            c.restore()
    p = out3(prog(t, t0 + 0.78, t0 + 1.25))
    if p > MIN_P:
        c.save()
        c.translate(0, 26 * (1 - p))
        zmask(c, "sub", ZNAVY, p)
        c.restore()
    c.pop_group_to_source()
    c.paint_with_alpha(a)
    c.restore()


def zap_brilho(c, x, y, s, p):
    if p <= 0 or p >= 1 or CRESOL:     # brilho branco na logo branca não aparece
        return
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    sx = lerp(-200, 1272 + 200, p)
    g = cairo.LinearGradient(sx - 90, 0, sx + 90, 160)
    g.add_color_stop_rgba(0, 1, 1, 1, 0)
    g.add_color_stop_rgba(0.5, 1, 1, 1, 0.5)
    g.add_color_stop_rgba(1, 1, 1, 1, 0)
    c.push_group()
    for n in ("anel_ouro", "anel_navy", "navy", "ouro", "curia", "zap", "balao_o", "balao_n", "sub"):
        c.set_source_rgb(1, 1, 1)
        c.mask_surface(ZS[n], 0, 0)
    m = c.pop_group()
    c.set_source(g)
    c.mask(m)
    c.restore()


# ───────────────────────────── integração com o Cúria Online ─────────────────────────────
def integracao(c, t, pose):
    """O cartão do Cúria Online à direita, ligado ao celular por uma linha com dados indo e voltando e um selo de
    sincronização girando; as etiquetas (dizimistas, tipos de oferta e recebimentos) saem do celular e pousam ao lado do
    cartão. Sem nenhuma tela do Curia Pay (pedido do usuário)."""
    t0 = K["int"] + 0.3
    if t < t0 or t >= K["sw2"]:
        return
    a = 1 - prog(t, K["sw2"] - 0.3, K["sw2"] - 0.05)
    ccx, ccy, cw, ch = CARD
    p = prog(t, t0, t0 + 0.5)
    e = oback(p, 1.5)
    # título
    c.push_group()
    if VERT:
        pill(c, TX_V, TOPO_TX, "INTEGRAÇÃO", *(("m_cresolg", "m_cresolg2") if CRESOL else ("z_blue", "z_blue2")), t, t0,
             size=24)
        head_lines(c, ["Integrado ao", "Cúria Online"], TX_V, TOPO_TX + 49 + 34 + 56, 70, 82, "white", t, t0 + 0.1)
    else:
        pill(c, 760, 70, "INTEGRAÇÃO", *(("m_cresolg", "m_cresolg2") if CRESOL else ("z_blue", "z_blue2")), t, t0,
             size=22)
        head_lines(c, ["Integrado ao Cúria Online"], 760, 176, 56, 66, "white", t, t0 + 0.1)
    c.pop_group_to_source()
    c.paint_with_alpha(a)
    # linha celular -> cartão
    if VERT:   # do alto do celular (embaixo) até a base do cartão (em cima, à esquerda)
        x0, y0 = flat_to_video(pose, FW / 2, -60)
        x1, y1 = ccx, ccy + ch / 2 + 18
        cx_, cy_ = x0, (y0 + y1) / 2 - 30
    else:
        x0, y0 = flat_to_video(pose, FW + 30, FH * 0.45)
        x1, y1 = ccx - cw / 2 - 18, ccy
        cx_, cy_ = (x0 + x1) / 2, (y0 + y1) / 2 - 90

    def pt(u):
        mu = 1 - u
        return (mu * mu * x0 + 2 * mu * u * cx_ + u * u * x1, mu * mu * y0 + 2 * mu * u * cy_ + u * u * y1)

    la = out3(prog(t, t0 + 0.15, t0 + 0.55)) * a
    if la > MIN_P:
        c.save()
        n = 48
        um = out3(prog(t, t0 + 0.15, t0 + 0.6))
        pts = [pt(um * i / n) for i in range(n + 1)]
        c.move_to(*pts[0])
        for q in pts[1:]:
            c.line_to(*q)
        c.set_dash([10, 10], -t * 60)
        col(c, "white", 0.6 * la)
        c.set_line_width(4)
        c.stroke()
        c.set_dash([])
        rapido = 1.6 if K["sinc"] <= t < K["sinc"] + 1.0 else 1.0
        for j in range(3):
            u = (t * 0.75 * rapido + j / 3) % 1
            x, y = pt(u * um)
            c.arc(x, y, 9, 0, TAU)
            col(c, "m_cresolg" if CRESOL else "z_green", la * math.sin(PI * u))
            c.fill()
            u = 1 - (t * 0.75 * rapido + j / 3 + 0.17) % 1
            x, y = pt(u * um)
            c.arc(x, y, 7, 0, TAU)
            col(c, "white" if CRESOL else "z_orange", la * math.sin(PI * u))
            c.fill()
        # selo de sincronização no meio
        bx, by = pt(0.5)
        es = oback(prog(t, t0 + 0.35, t0 + 0.8), 1.8)
        pul = 1 + 0.18 * bump(prog(t, K["sinc"], K["sinc"] + 0.45))
        c.translate(bx, by)
        c.scale(max(es * pul, 0.01), max(es * pul, 0.01))
        c.arc(0, 0, 44, 0, TAU)
        col(c, "white", la)
        c.fill()
        c.arc(0, 0, 44, 0, TAU)
        col(c, "z_orange", la)
        c.set_line_width(5)
        c.stroke()
        ok = prog(t, K["sinc"] + 0.2, K["sinc"] + 0.6)
        c.save()
        c.rotate(t * 2.6)
        c.scale(1.8, 1.8)
        c.push_group()
        icon(c, "refresh", 0, 0, "z_orange2")
        c.pop_group_to_source()
        c.paint_with_alpha(la * (1 - ok))
        c.restore()
        if ok > MIN_P:
            cv.check(c, 0, 1, 52, out3(ok), "z_green2", 7, la)
        c.restore()
    # cartão com a logo vertical
    if p > MIN_P:
        c.save()
        c.translate(ccx, ccy)
        c.scale(max(e, 0.01), max(e, 0.01))
        c.push_group()
        shadow(c, -cw / 2, -ch / 2, cw, ch, 34, 30, 0.35, 16)
        rrect(c, -cw / 2, -ch / 2, cw, ch, 34)
        c.set_source_rgb(1, 1, 1)
        c.fill()
        lw_, lh_ = cm.GEO["tamanho"]
        s = 0.66
        lx, ly = -lw_ * s / 2, -lh_ * s / 2 - 4
        cm.logo_v(c, lx, ly, s)
        cm.brilho_logo(c, lx, ly, s, prog(t, t0 + 0.6, t0 + 1.4))
        c.pop_group_to_source()
        c.paint_with_alpha(min(1.0, p * 2.5) * a)
        c.restore()
    # etiquetas: saem do celular e pousam empilhadas à direita do cartão
    itens = [(WT(5, "djizimistas") - 0.05, "user", "Dizimistas", "z_violet"),
             (WT(5, "tipos") - 0.05, "tag", "Tipos de oferta", "z_orange"),
             (WT(5, "recebimentos") - 0.05, "coin", "Recebimentos", "z_green2")]
    c.push_group()
    for k, (tc, ic, lab, cc) in enumerate(itens):
        src = flat_to_video(phone_pose(tc), FW * 0.5, FH * 0.5)
        chip(c, ccx + cw / 2 + 40, ccy - 100 + k * 100, lab, ic, cc, t, tc, size=27, src=src, h=68, light=CRESOL)
    c.pop_group_to_source()
    c.paint_with_alpha(a)


# ───────────────────────────── grafismos ─────────────────────────────
def navy_now(t):
    return K["sw1"] <= t < K["sw2"]


def glow_rgb(c, x, y, r, rgb_, a):
    g = cairo.RadialGradient(x, y, 0, x, y, r)
    g.add_color_stop_rgba(0, *rgb_, a)
    g.add_color_stop_rgba(1, *rgb_, 0)
    c.set_source(g)
    c.paint()


def lar_ini():
    return K["zap_in"] - 0.25


def escuro_now(t):
    """Fundo escuro (marinho) ou, na versão Cresol, laranja: do logo do Zap até o encerramento da Cúria."""
    return lar_ini() <= t < K["fim"] if CRESOL else navy_now(t)


def bg(c, t, pose):
    if not CRESOL:
        bg_cor(c, t, pose, navy_now(t))
        return
    t0, t1 = lar_ini(), K["fim"]
    R = math.hypot(W, H) * 1.05
    zw, zh = ZGEO["tamanho"]
    _, h = cm.GEO["tamanho"]
    if t0 <= t < t0 + LAR_D:       # o laranja se abre em círculo a partir do logo do Zap
        bg_cor(c, t, pose, False)
        c.save()
        c.arc(W / 2, ZL_Y + zh * ZL_S * 0.45, max(1.0, R * io3(prog(t, t0, t0 + LAR_D))), 0, TAU)
        c.clip()
        bg_cor(c, t, pose, True)
        c.restore()
    elif t1 <= t < t1 + LAR_D:     # e o claro volta em círculo a partir do logo da Cúria
        bg_cor(c, t, pose, True)
        c.save()
        c.arc(W / 2, CL_FIM_TOPO + h * CL_FIM_S / 2, max(1.0, R * io3(prog(t, t1, t1 + LAR_D))), 0, TAU)
        c.clip()
        bg_cor(c, t, pose, False)
        c.restore()
    else:
        bg_cor(c, t, pose, t0 <= t < t1)


def bg_cor(c, t, pose, escuro):
    off = (t * 14) % cv.DOT_SP
    if escuro and CRESOL:
        c.set_source(GRAD_N)
        c.paint()
        gx, gy = (W * 0.2, H * 0.3) if VERT else (300, 950)
        glow(c, gx + 60 * math.cos(t * 0.19), gy + 40 * math.sin(t * 0.23), 700, "white", 0.08)
        glow_rgb(c, pose[0], pose[1] - 60, 780, P["m_hi"], 0.45)
        c.set_source_surface(DOTS_N, -cv.DOT_SP + off, -cv.DOT_SP + off * 0.5)
        c.mask(DOT_MASK)
    elif escuro:
        c.set_source(GRAD_N)
        c.paint()
        gx, gy = (W * 0.2, H * 0.3) if VERT else (300, 950)
        glow(c, gx + 60 * math.cos(t * 0.19), gy + 40 * math.sin(t * 0.23), 700, "z_blue", 0.12)
        glow_rgb(c, pose[0], pose[1] - 60, 780, keyed(t, GLOWS), 0.28)
        c.set_source_surface(DOTS_N, -cv.DOT_SP + off, -cv.DOT_SP + off * 0.5)
        c.mask(DOT_MASK)
    else:
        c.set_source(GRAD_L)
        c.paint()
        (ox, oy), (nx, ny) = ((W * 0.85, 380), (W * 0.15, H * 0.75)) if VERT else ((1500, 330), (240, 960))
        glow(c, ox + 70 * math.sin(t * 0.21), oy + 50 * math.cos(t * 0.17), 860, "z_orange", 0.16)
        glow(c, nx + 60 * math.cos(t * 0.19), ny + 40 * math.sin(t * 0.23), 680, "z_navy2", 0.10)
        c.set_source_surface(DOTS_L, -cv.DOT_SP + off, -cv.DOT_SP + off * 0.5)
        c.mask(DOT_MASK)


def rings(c, t, pose):
    """Arcos girando atrás do celular, na cor do assunto."""
    x, y, s, _ = pose
    if y > H + 500:
        return
    rgb_ = CREME if CRESOL else (keyed(t, GLOWS) if navy_now(t) else P["z_orange"])
    al = 0.42 if navy_now(t) else 0.5 * (1 - prog(t, K["fim"], K["fim"] + 0.45))
    if al <= MIN_P:
        return
    base = 600 * s / 0.52
    d = -1 if x > W / 2 else 1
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
    """Ícones de traço de 20 px; os que não existem em pay_video são desenhados aqui."""
    novos = ("church", "noapp", "book", "halo", "cal", "pin", "hand", "pix", "user", "tag", "coin")
    if name == "cresol":        # símbolo da Cresol (o anel) no círculo branco da etiqueta
        crl.simbolo(c, x, y, 46)
        return
    if name not in novos:
        icon_base(c, name, x, y, color)
        return
    c.save()
    c.translate(x, y)
    c.set_line_width(2.4)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    col(c, color)
    if name == "church":
        stroke_poly(c, [(-8, 9), (-8, -1), (0, -7), (8, -1), (8, 9), (-8, 9)], color, 2.2)
        stroke_poly(c, [(0, -7), (0, -12)], color, 2.0)
        stroke_poly(c, [(-2.4, -10), (2.4, -10)], color, 2.0)
        stroke_poly(c, [(-2.5, 9), (-2.5, 4), (2.5, 4), (2.5, 9)], color, 2.0)
    elif name == "noapp":       # celular com um "x" de "sem baixar"
        rrect(c, -6.5, -10, 13, 20, 2.5)
        c.stroke()
        stroke_poly(c, [(-2.5, 7), (2.5, 7)], color, 1.8)
        c.arc(7, -6, 5.2, 0, TAU)
        c.set_source_rgba(*P["z_blue"], 1)
        c.fill_preserve()
        col(c, color)
        c.set_line_width(1.8)
        c.stroke()
        stroke_poly(c, [(5, -8), (9, -4)], color, 1.8)
        stroke_poly(c, [(9, -8), (5, -4)], color, 1.8)
    elif name == "book":        # livro aberto (liturgia)
        c.move_to(0, -6)
        c.curve_to(-4, -9, -8, -9, -10, -7)
        c.line_to(-10, 8)
        c.curve_to(-8, 6, -4, 6, 0, 9)
        c.curve_to(4, 6, 8, 6, 10, 8)
        c.line_to(10, -7)
        c.curve_to(8, -9, 4, -9, 0, -6)
        c.close_path()
        c.stroke()
        stroke_poly(c, [(0, -6), (0, 9)], color, 2.0)
    elif name == "halo":        # santo: cabeça com auréola
        c.save()
        c.scale(1, 0.38)
        c.arc(0, -30, 7.5, 0, TAU)
        c.restore()
        c.stroke()
        c.arc(0, -2.5, 4.2, 0, TAU)
        c.stroke()
        c.arc(0, 11.5, 8, PI * 1.1, PI * 1.9)
        c.stroke()
    elif name == "cal":
        rrect(c, -9.5, -7, 19, 17, 3)
        c.stroke()
        stroke_poly(c, [(-9.5, -1.5), (9.5, -1.5)], color, 2.0)
        stroke_poly(c, [(-4.5, -10), (-4.5, -5)], color, 2.2)
        stroke_poly(c, [(4.5, -10), (4.5, -5)], color, 2.2)
        for xx, yy in ((-4.5, 3.5), (0, 3.5), (4.5, 3.5), (-4.5, 7)):
            c.arc(xx, yy, 1.2, 0, TAU)
            c.fill()
    elif name == "pin":
        c.move_to(0, 10)
        c.curve_to(-3, 5, -8, 0, -8, -3)
        c.arc(0, -3, 8, PI, 0)
        c.curve_to(8, 0, 3, 5, 0, 10)
        c.close_path()
        c.stroke()
        c.arc(0, -3, 3, 0, TAU)
        c.stroke()
    elif name == "hand":        # mão com um coração (contribuir)
        c.move_to(0, 1)
        c.curve_to(-6, -3, -5, -9, -1.5, -8)
        c.curve_to(-0.6, -7.8, 0, -7, 0, -6)
        c.curve_to(0, -7, 0.6, -7.8, 1.5, -8)
        c.curve_to(5, -9, 6, -3, 0, 1)
        c.close_path()
        c.fill()
        stroke_poly(c, [(-10, 4), (-5, 4), (0, 8), (6, 6), (10, 3)], color, 2.2)
        stroke_poly(c, [(-10, 9), (3, 10), (10, 6)], color, 2.2)
    elif name == "pix":
        stroke_poly(c, [(0, -10), (10, 0), (0, 10), (-10, 0), (0, -10)], color, 2.2)
        c.move_to(0, -4.5)
        c.line_to(4.5, 0)
        c.line_to(0, 4.5)
        c.line_to(-4.5, 0)
        c.close_path()
        c.fill()
    elif name == "user":
        c.arc(0, -4.5, 4.2, 0, TAU)
        c.stroke()
        c.arc(0, 9.5, 8, PI * 1.08, PI * 1.92)
        c.stroke()
    elif name == "tag":         # etiqueta (tipos de oferta)
        c.move_to(-9, -9)
        c.line_to(1, -9)
        c.line_to(10, 0)
        c.line_to(1, 9)
        c.line_to(-9, 9)
        c.close_path()
        c.stroke()
        c.arc(-3.5, -3.5, 1.9, 0, TAU)
        c.fill()
    elif name == "coin":
        c.arc(0, 0, 9, 0, TAU)
        c.stroke()
        font(c, 12, bold=True)
        text(c, "$", 0, 4.5, color, align="c")
    c.restore()


def chip(c, x, y, label, ic, icol, t, t0, size=29, src=None, light=False, h=72):
    """Etiqueta com ícone em círculo colorido; (x, y) é a ponta esquerda, no meio da altura. Com src (um ponto do vídeo:
    o elemento destacado), ela sai pequena de lá e voa num arco até o lugar dela."""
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
        c.scale(max(e, 0.01), max(e, 0.01))
        alpha = min(1.0, p * 2.5)
    c.push_group()
    shadow(c, 0, -h / 2, w, h, h / 2, 16, 0.2 if light else 0.4, 8)
    rrect(c, 0, -h / 2, w, h, h / 2)
    col(c, "white" if light else "z_card")
    c.fill_preserve()
    col(c, "z_lline" if light else "z_line")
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
    text(c, label, h + 2, size * 0.36, "z_ink" if light else "z_text")
    c.pop_group_to_source()
    c.paint_with_alpha(alpha)
    c.restore()


def chip_parceria(c, x, y, t, t0, h=72, size=27, light=False):
    """Etiqueta branca "Em parceria com" + a logo da Cresol em cores, no lugar de uma etiqueta da coluna."""
    p = prog(t, t0, t0 + 0.42)
    if p <= MIN_P:
        return
    font(c, size)
    tw = adv(c, "Em parceria com")
    lh = 40
    w = 32 + tw + 16 + lh * crl.LARG_H + 32
    e = oback(p, 1.7)
    c.save()
    c.translate(x + 30 * (1 - out3(p)), y)
    c.scale(max(e, 0.01), max(e, 0.01))
    c.push_group()
    shadow(c, 0, -h / 2, w, h, h / 2, 16, 0.2 if light else 0.4, 8)
    rrect(c, 0, -h / 2, w, h, h / 2)
    c.set_source_rgb(1, 1, 1)
    c.fill_preserve()
    col(c, "z_lline")
    c.set_line_width(1.5)
    c.stroke()
    text(c, "Em parceria com", 32, size * 0.36, "z_sub")
    crl.horizontal(c, 32 + tw + 16, -lh / 2 - 1, lh)
    c.pop_group_to_source()
    c.paint_with_alpha(min(1.0, p * 2.5))
    c.restore()


def parceria(c, x, y, t, t0, size=32, lh=62, a=1.0, align="c", escuro=False):
    """"Em parceria com" + a logo da Cresol (como no Cúria Festa); y = meio da linha; align "c" (x = centro) ou "l".
    escuro: sobre o laranja da Cresol (texto creme e logo branca)."""
    p = prog(t, t0, t0 + 0.5)
    if p <= MIN_P or a <= MIN_P:
        return
    font(c, size)
    tw = adv(c, "Em parceria com")
    lw = lh * crl.LARG_H
    x0 = x - (tw + 20 + lw) / 2 if align == "c" else x
    c.save()
    c.translate(0, 16 * (1 - out3(p)))
    text(c, "Em parceria com", x0, y + size * 0.36, "m_clara" if escuro else "z_sub", out3(p) * a)
    crl.horizontal(c, x0 + tw + 20, y - lh / 2, lh, "branco" if escuro else "cor", out3(p) * a)
    c.restore()


_SRC = {}   # de onde cada etiqueta sai (calculado uma vez por processo)


def chip_src(r, tc):
    if r is None:
        return None
    key = (tuple(r), round(tc, 3))
    if key not in _SRC:
        q = fr(r)
        _SRC[key] = flat_to_video(phone_pose(tc), (q[0] + q[2]) / 2, (q[1] + q[3]) / 2)
    return _SRC[key]


TX_L, TX_R = 110, 900


def sections(c, t):
    for s in SECTIONS:
        t0, t1 = s["t0"], s["t1"]
        if t < t0 or t > t1:
            continue
        a = 1 - prog(t, t1 - 0.25, t1)
        if a <= MIN_P:
            continue
        tx = TX_V if VERT else (TX_L if s["side"] == "L" else TX_R)
        maxw = W - 2 * TX_V if VERT else (900 if s["side"] == "L" else W - TX_R - 110)
        font(c, 70, bold=True)
        size = min(70.0, 70.0 * maxw / max(adv(c, ln) for ln in s["head"]))
        n = len(s["chips"])
        slot = 90
        alt = size * (1.02 + 1.18 * (len(s["head"]) - 1))
        block = 49 + 34 + alt + 46 + n * slot
        top = TOPO_TX if VERT else (H - block) / 2 + 10
        if VERT:
            assert top + block <= V_TOPO - 30, f"o texto ({s['tag']}) chega no celular: {top + block:.0f}"
        c.push_group()
        c.translate((-60 if s["side"] == "L" or VERT else 60) * prog(t, t1 - 0.25, t1), 0)
        g_ = ("m_cresolg", "m_cresolg2") if CRESOL else s["g"]
        pill(c, tx, top, s["tag"], g_[0], g_[1], t, t0, size=24)
        head_lines(c, s["head"], tx, top + 49 + 34 + size * 0.8, size, size * 1.18, "white", t, t0 + 0.1)
        y = top + 49 + 34 + alt + 46 + 36
        for k, (tc, ic, label, icol, r) in enumerate(s["chips"]):
            if ic == "parceria":
                chip_parceria(c, tx, y + k * slot, t, tc, light=CRESOL)
            elif CRESOL and ic == "cresol":     # a logo já vem na etiqueta "Em parceria com": não repetir o símbolo
                chip(c, tx, y + k * slot, label, "pix", "m_cresolg", t, tc, src=chip_src(r, tc), light=True)
            else:
                chip(c, tx, y + k * slot, label, ic, icol, t, tc, src=chip_src(r, tc), light=CRESOL)
        c.pop_group_to_source()
        c.paint_with_alpha(a)


# ───────────────────────────── marca Cúria Online e logo do Cúria Zap ─────────────────────────────
CL_S, CL_TOPO = 1.25, 120           # logo vertical da Cúria na abertura (escala e topo)
CL_FIM_S, CL_FIM_TOPO = 1.08, 140   # e no encerramento
ZL_S, ZL_Y = 0.78, 330              # logo do Cúria Zap na abertura (escala e topo)
ZL_S2, ZL_Y2 = 0.6, 150             # e depois de subir para a frase chiclete
FR_Y, FR_SIZE, PAR_Y = (668, 760), 70, 944     # linhas da frase, tamanho e a linha "Em parceria com" + Cresol
PAR_S, PAR_LH = 32, 62              # tamanho do texto e altura da logo na linha da parceria
FIM_Y, FIM_SIZE, FIM_PAR = (640, 712), 50, 850  # tela do fim: linhas da frase, tamanho e a parceria
FIM_LS, FIM_LY = 0.56, 170          # e o logo do Zap
if VERT:                            # no meio da altura
    CL_TOPO, CL_FIM_TOPO = 560, 590
    ZL_S, ZL_Y = 0.74, 700
    ZL_S2, ZL_Y2 = 0.62, 420
    FR_Y, FR_SIZE, PAR_Y = (968, 1060, 1152), 76, 1330
    PAR_S, PAR_LH = 36, 70
    FIM_Y, FIM_SIZE, FIM_PAR = (610, 678, 746), 52, 864
    FIM_LS, FIM_LY = 0.56, 175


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
    text(c, "apresenta", W / 2, y, "z_sub", al, align="c", track=tr)
    L = 70 * out3(p)
    for sg in (-1, 1):
        x0 = W / 2 + sg * (w / 2 + 28)
        c.move_to(x0, y - 13)
        c.line_to(x0 + sg * L, y - 13)
        col(c, "z_orange", al)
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
        glow(c, x + CL_S * cxl, y + CL_S * cyl, 560, "z_orange", 0.16 * gl)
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
        glow(c, x + s * cxl, y + s * cyl, 560, "z_orange", 0.16 * gl)
    cm.ondas(c, t, pousa, x + s * cxl, y + s * cyl, s)
    cm.particulas(c, t, W / 2, y1 + h * CL_FIM_S * 0.45, 380, pousa, seed=9)
    cm.logo_v(c, x, y, s, a=min(1.0, 0.45 + 3 * v))
    cm.clarao(c, t, pousa - 0.05, x + s * cxl, y + s * cyl, s * 0.55)
    cm.brilho_logo(c, x, y, s, prog(t, DUR - 1.45, DUR - 0.6))
    # bordão: "Missão de servir a Igreja", com "servir a Igreja" em dourado
    wf = FIM["fala"]["palavras"]
    yb = y1 + h * CL_FIM_S + 92
    it = [(s_, FIM["M"] + wf[2 + k]["ini"], cor, True) for k, (s_, cor) in enumerate(
        [("Missão", "z_ink"), ("de", "z_ink"), ("servir", "z_orange2"), ("a", "z_orange2"), ("Igreja", "z_orange2")])]
    synced_words(c, it, W / 2, yb, 62, t)
    q = prog(t, FIM["M"] + wf[-1]["ini"] + 0.15, FIM["M"] + wf[-1]["ini"] + 0.75)
    if q > MIN_P:  # traço dourado embaixo do bordão
        L = 300 * out3(q)
        c.move_to(W / 2 - L, yb + 34)
        c.line_to(W / 2 + L, yb + 34)
        col(c, "z_orange", 0.9)
        c.set_line_width(4)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.stroke()
    parceria(c, W / 2, yb + 140, t, FIM["M"] + wf[-1]["ini"] + 0.3, size=PAR_S, lh=PAR_LH)


def intro(c, t):
    """Abertura: "Cúria Online apresenta" e o logo do Cúria Zap se monta no centro; na 2ª fala ele sobe e a frase
    chiclete entra embaixo, com "Em parceria com" + Cresol; a varredura leva tudo."""
    if t >= K["sw1"]:
        return
    curia_abertura(c, t)
    f0 = K["zap_in"]
    if t < f0:
        return
    sobe = io3(prog(t, K["zap_sobe"], K["zap_sobe"] + 0.5))
    zw, zh = ZGEO["tamanho"]
    s = lerp(ZL_S, ZL_S2, sobe)
    x = W / 2 - zw * s / 2
    y = lerp(ZL_Y, ZL_Y2, sobe)
    gl = prog(t, f0, f0 + 0.5) * (1 - prog(t, f0 + 1.0, f0 + 2.2))
    if gl > MIN_P:
        glow(c, x + 195 * s, y + 160 * s, 360, "z_orange", 0.22 * gl)
    zap_logo(c, x, y, s, t, f0)
    zap_brilho(c, x, y, s, prog(t, f0 + 1.3, f0 + 2.0))
    frase_chiclete(c, t)
    parceria(c, W / 2, PAR_Y, t, K["par_ini"], size=PAR_S, lh=PAR_LH, escuro=CRESOL)


def frase_chiclete(c, t):
    """"Só o Cúria Zap dá a identidade visual da sua paróquia", palavra por palavra, com um traço laranja no fim."""
    w_ = FALAS[0]["palavras"]
    rot = ["Só", "o", "Cúria", "Zap", "dá", "a", "identidade", "visual", "da", "sua", "paróquia"]
    it = [(s_, M[0] + w_[j]["ini"], tinta() if j < 6 else tinta2(), True) for j, s_ in enumerate(rot)]
    linhas = (it[:6], it[6:]) if not VERT else (it[:6], it[6:8], it[8:])
    for ln, y in zip(linhas, FR_Y):
        synced_words(c, ln, W / 2, y, FR_SIZE, t)
    q = prog(t, M[0] + w_[-1]["fim"] - 0.1, M[0] + w_[-1]["fim"] + 0.5)
    if q > MIN_P:
        L = 300 * out3(q)
        c.move_to(W / 2 - L, FR_Y[-1] + 48)
        c.line_to(W / 2 + L, FR_Y[-1] + 48)
        col(c, traco(), 0.9)
        c.set_line_width(4)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.stroke()


def outro(c, t):
    """Encerramento do produto: o logo do Cúria Zap e a frase "Só no Cúria Zap o atendimento tem a identidade da sua
    paróquia", com o celular à direita mostrando a saudação com o nome da paróquia em destaque."""
    if t < K["sw2"]:
        return
    sai = prog(t, K["fim"], K["fim"] + 0.35)
    if sai >= 1:
        return
    c.push_group()
    c.translate(-90 * io3(sai), 0)
    w_ = FALAS[5]["palavras"]
    zw, zh = ZGEO["tamanho"]
    s = FIM_LS
    lx, ly = COL_X - zw * s / 2, FIM_LY
    zap_logo(c, lx, ly, s, t, K["sw2"] + 0.05, pontos=True)
    zap_brilho(c, lx, ly, s, prog(t, M[5] + w_[3]["ini"], M[5] + w_[3]["ini"] + 0.8))
    it = [(s_, M[5] + w_[j]["ini"], tinta(), True) for j, s_ in enumerate(
        ["Só", "no", "Cúria", "Zap,", "o", "atendimento", "tem"])]
    it2 = [(s_, M[5] + w_[7 + j]["ini"], cc, True) for j, (s_, cc) in enumerate(
        [("a", tinta()), ("identidade", tinta2()), ("da", tinta2()), ("sua", tinta2()), ("paróquia", tinta2())])]
    linhas = (it[:4], it[4:], it2) if VERT else (it, it2)    # no vertical, três linhas entre o logo e o celular
    for ln, y in zip(linhas, FIM_Y):
        synced_words(c, ln, COL_X, y, FIM_SIZE, t)
    y_tr = FIM_Y[-1] + 40
    q = prog(t, M[5] + w_[-1]["fim"] - 0.1, M[5] + w_[-1]["fim"] + 0.5)
    if q > MIN_P:
        L = 260 * out3(q)
        c.move_to(COL_X - L, y_tr)
        c.line_to(COL_X + L, y_tr)
        col(c, traco(), 0.9)
        c.set_line_width(4)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.stroke()
    parceria(c, COL_X, FIM_PAR, t, M[5] + w_[-1]["fim"] + 0.05, escuro=CRESOL)
    c.pop_group_to_source()
    c.paint_with_alpha(1 - sai)


def capa(c):
    """Capa do vídeo (miniatura): fundo claro, o logo do Cúria Zap, a frase chiclete em letras grandes, a etiqueta
    "Pix dinâmico gratuito" com o símbolo da Cresol, "Em parceria com" + Cresol e o celular direto no fundo, com o
    contato da paróquia em destaque. 16:9: texto à esquerda e celular à direita; 9:16: empilhado.
    Na versão Cresol: fundo laranja, logo branca, pílula verde, título branco e creme, "Em parceria com" + Cresol
    branca e o celular sobre um brilho m_hi, com arcos creme que somem antes dos textos."""
    if CRESOL:
        capa_cresol(c)
        return
    c.set_source(GRAD_L)
    c.paint()
    if VERT:
        glow(c, 300, 520, 900, "z_orange", 0.16)
        glow(c, 860, 1500, 900, "z_navy2", 0.10)
    else:
        glow(c, 500, 430, 900, "z_orange", 0.16)
        glow(c, 1560, 820, 800, "z_navy2", 0.10)
    c.set_source_surface(DOTS_L, -cv.DOT_SP, -cv.DOT_SP)
    c.mask(DOT_MASK)
    if VERT:
        lg, pl, x0, ys, maxw, chip_y, par_y = (84, 96, 0.5), (92, 452), 86, (620, 722, 824), 910, 930, 1040
        pose = pose_on(FW / 2, FH / 2, 0.44, W / 2, 1540)
        pose = (pose[0], pose[1], pose[2], 0.04)
    else:
        lg, pl, x0, ys, maxw, chip_y, par_y = (100, 54, 0.46), (108, 392), 100, (556, 660, 764), 1000, 866, 976
        pose = (1430, 548, 0.53, 0.04)
    zap_logo(c, lg[0], lg[1], lg[2], 1000.0, 0.0)
    pill(c, pl[0], pl[1], "ATENDIMENTO NO WHATSAPP", "z_green2", "z_teal2", 1000.0, 0.0, size=30 if VERT else 28)
    linhas = (("Só o Cúria Zap dá", "z_ink"), ("a identidade visual", "z_orange2"), ("da sua paróquia", "z_orange2"))
    font(c, 100, bold=True)
    fs = min(100.0, 100.0 * maxw / max(adv(c, a) for a, _ in linhas))
    font(c, fs, bold=True)
    for (txt_, cor_), y_ in zip(linhas, ys):
        text(c, txt_, x0, y_, cor_)
    chip(c, x0 + 4, chip_y, "Pix dinâmico gratuito", "cresol", "white", 1000.0, 0.0, size=31, light=True, h=74)
    parceria(c, x0 + 8, par_y, 1000.0, 0.0, size=34, lh=66, align="l")
    t_c = K["contato"] + 0.6                 # a conversa com o contato da paróquia em destaque
    iphone(c, t_c, pose)


def capa_cresol(c):
    c.set_source(GRAD_N)
    c.paint()
    glow(c, W * (0.3 if VERT else 0.28), H * 0.3, 900, "white", 0.08)
    c.set_source_surface(DOTS_N, -cv.DOT_SP, -cv.DOT_SP)
    c.mask(DOT_MASK)
    if VERT:
        lg, pl, x0, ys, maxw, chip_y, par_y = (84, 96, 0.5), (92, 452), 86, (620, 722, 824), 910, 930, 1040
        pose = pose_on(FW / 2, FH / 2, 0.44, W / 2, 1540)
        pose = (pose[0], pose[1], pose[2], 0.04)
        arco = cairo.LinearGradient(0, 1130, 0, 1300)
    else:
        lg, pl, x0, ys, maxw, chip_y, par_y = (100, 54, 0.46), (108, 392), 100, (556, 660, 764), 1000, 866, 976
        pose = (1430, 548, 0.53, 0.04)
        arco = cairo.LinearGradient(1080, 0, 1250, 0)
    zap_logo(c, lg[0], lg[1], lg[2], 1000.0, 0.0)
    pill(c, pl[0], pl[1], "ATENDIMENTO NO WHATSAPP", "m_cresolg", "m_cresolg2", 1000.0, 0.0, size=30 if VERT else 28)
    linhas = (("Só o Cúria Zap dá", "white"), ("a identidade visual", "m_clara"), ("da sua paróquia", "m_clara"))
    font(c, 100, bold=True)
    fs = min(100.0, 100.0 * maxw / max(adv(c, a) for a, _ in linhas))
    font(c, fs, bold=True)
    for (txt_, cor_), y_ in zip(linhas, ys):
        text(c, txt_, x0, y_, cor_)
    chip(c, x0 + 4, chip_y, "Pix dinâmico gratuito", "pix", "m_cresolg", 1000.0, 0.0, size=31, light=True, h=74)
    parceria(c, x0 + 8, par_y, 1000.0, 0.0, size=34, lh=66, align="l", escuro=True)
    # o celular direto no laranja, com um brilho e arcos creme que somem antes dos textos
    glow_rgb(c, pose[0], pose[1] - 40, 620, P["m_hi"], 0.5)
    base = 600 * pose[2] / 0.5
    for k, (rr, a0, seg_, lw) in enumerate(((1.0, 3.6, 2.2, 3.0), (1.13, 0.4, 1.4, 2.0), (1.27, 2.2, 0.9, 1.4))):
        g = cairo.LinearGradient(*arco.get_linear_points())
        g.add_color_stop_rgba(0, *CREME, 0)
        g.add_color_stop_rgba(1, *CREME, 0.5 * (1 - 0.22 * k))
        for j_ in range(2):
            c.arc(pose[0], pose[1], base * rr, a0 + j_ * PI, a0 + j_ * PI + seg_)
            c.set_source(g)
            c.set_line_width(lw)
            c.set_line_cap(cairo.LINE_CAP_ROUND)
            c.stroke()
    iphone(c, K["contato"] + 0.6, pose)


def frame(c, t):
    c.new_path()
    if CAPA and t < 0.5 / FPS:
        capa(c)
        return
    pose = phone_pose(t)
    bg(c, t, pose)
    if escuro_now(t) or t >= K["sw2"]:
        rings(c, t, pose)
    intro(c, t)
    integracao(c, t, pose)
    iphone(c, t, pose)
    sections(c, t)
    outro(c, t)
    final(c, t)
    if CRESOL:   # faixas em verde e laranja (nunca terminam em branco no meio do vídeo)
        sweep(c, t, K["sw1"], 1, ("m_cresolg", "m_cresol", "m_hi"))
        sweep(c, t, K["sw2"], -1, ("m_cresolg", "m_cresol", "m_hi"))
    else:
        sweep(c, t, K["sw1"], 1, ("z_orange", "z_navy2", "z_hi"))
        sweep(c, t, K["sw2"], -1, ("z_navy2", "z_orange", "white"))
    selo_curia(c, t)


# ───────────────────────────── trilha sonora ─────────────────────────────
TP_MAX = -1.8  # teto de true peak da trilha (o AAC acrescenta alguns décimos: -1,5 virou -1,4)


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

    def splash():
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

    def pop():
        """Mensagem chegando: um "plop" curto e suave."""
        k = np.arange(int(0.12 * SR)) / SR
        f = 420 + 900 * np.exp(-k / 0.018)
        ph = TAU * np.cumsum(f) / SR
        return np.sin(ph) * np.exp(-k / 0.035) * np.minimum(1, k / 0.002)

    def thud():
        """Pancada abafada (os celulares genéricos)."""
        k = np.arange(int(0.35 * SR)) / SR
        ph = TAU * np.cumsum(90 + 60 * np.exp(-k / 0.03)) / SR
        return np.sin(ph) * np.exp(-k / 0.08) * np.minimum(1, k / 0.002)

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

    # ── efeitos
    # abertura da marca: redemoinho, as figuras chegando, o toque (clarão), a fita e o voo para o selo
    add(sfx, whoosh(1.3, 0.9, 200, 6000), K["c_redemoinho"], 0.2)
    add(sfx, whoosh(0.8, 0.6, 300, 5000), K["c_figuras"], 0.12, -0.3)
    add(sfx, whoosh(0.8, 0.6, 300, 5000), K["c_figuras"] + 0.05, 0.12, 0.3)
    add(sfx, boom(), K["c_toque"], 0.24)
    for i, mm in enumerate((76, 83, 88, 91)):
        add(sfx, bell(mm, 2.4), K["c_toque"] + 0.04 + i * 0.05, 0.07 - 0.01 * i, -0.3 + 0.2 * i)
    add(sfx, whoosh(0.75, 0.32, 160, 3200), K["c_onda"] - 0.02, 0.13, -0.5)
    add(sfx, whoosh(0.8, 0.36, 200, 3800), K["c_onda"] + 0.16, 0.11, 0.45)
    add(sfx, splash(), K["c_onda"] + 0.55, 0.05, 0.2)
    add(sfx, blip(86, 0.07), K["c_sub"] + 0.1, 0.04)
    add(sfx, whoosh(0.6, 0.3, 400, 6000), K["voa"], 0.12, 0.4)
    add(sfx, blip(88, 0.06), K["voa"] + 0.55, 0.05, 0.6)     # o selo chega ao canto
    # logo do Cúria Zap: o símbolo, os nomes e os balões (dois "plops") e os pontos digitando
    f0 = K["zap_in"]
    add(sfx, bell(79), f0 + 0.15, 0.1, -0.2)
    add(sfx, bell(86), f0 + 0.27, 0.05, 0.25)
    add(sfx, pop(), f0 + 0.55, 0.16, 0.3)
    add(sfx, pop(), f0 + 0.69, 0.13, 0.45)
    for i in range(6):
        add(sfx, blip(93 + (i % 3), 0.03), f0 + 0.95 + i * 0.14, 0.012, 0.45)
    # frase chiclete: o logo do Zap sobe, a frase entra e a parceria com a Cresol aparece embaixo
    add(sfx, whoosh(0.5, 0.3, 300, 3000), K["zap_sobe"], 0.08)
    add(sfx, bell(81, 2.0), WT(1, "identidade"), 0.06, 0.2)
    add(sfx, blip(86, 0.05), K["par_ini"] + 0.05, 0.03, -0.2)
    for tc in (K["sw1"], K["sw2"]):
        add(sfx, whoosh(0.9, 0.42, 200, 6500), tc - 0.42, 0.24)
        add(sfx, boom(), tc, 0.2)
    add(sfx, bell(74), K["sw2"] + 0.1, 0.13, -0.2)
    add(sfx, bell(81), K["sw2"] + 0.16, 0.07, 0.2)
    add(sfx, whoosh(0.95, 0.7, 200, 5000), K["dev_in"], 0.2, 0.3)        # o celular entra
    add(sfx, whoosh(0.8, 0.42, 250, 6000), K["mv_l"], 0.14)              # e atravessa a tela
    add(sfx, whoosh(0.8, 0.42, 250, 6000), K["int"], 0.12)
    add(sfx, pop(), K["balao"] + 0.02, 0.2, 0.3)                         # a saudação chega
    for t0, d, kind, *_ in SEV[1:]:
        if kind in ("sobe", "troca", "pix"):
            add(sfx, whoosh(0.45, 0.24, 400, 5000), t0 - 0.04, 0.08)
            add(sfx, blip(84, 0.07), t0 + 0.12, 0.035)
    add(sfx, pop(), K["pix"] + 0.3, 0.16, 0.3)                           # o Pix chega
    add(sfx, whoosh(0.6, 0.45, 600, 7000), K["qr"] + 0.1, 0.05, 0.3)     # leitura do QR
    pr = random.Random(5)
    for tr in TRACKS:  # um toque e um "blip" por toque na tela
        for k in tr["keys"]:
            if k[3]:
                add(sfx, tap(), k[0], 0.16, 0.1)
                add(sfx, blip(pr.choice([78, 81, 83, 86])), k[0] - 0.02, 0.04, pr.uniform(-0.3, 0.3))
    for s in SECTIONS:
        for tc, *_ in s["chips"]:
            add(sfx, blip(pr.choice([81, 83, 86]), 0.05), tc + 0.05, 0.025, 0.2)
    # integração: o cartão, as etiquetas e a sincronização (blips subindo)
    add(sfx, bell(81, 2.0), K["int"] + 0.35, 0.07, 0.3)
    for w_ in ("djizimistas", "tipos", "recebimentos"):
        add(sfx, blip(pr.choice([81, 84, 88]), 0.06), WT(5, w_), 0.035, 0.2)
    for i, m in enumerate((79, 83, 86, 91)):
        add(sfx, blip(m, 0.07), K["sinc"] + 0.05 + i * 0.07, 0.04, -0.2 + 0.15 * i)
    for i, m in enumerate((72, 79, 84, 88)):
        add(sfx, bell(m, 2.0), K["sinc"] + 0.45 + i * 0.05, 0.05, -0.3 + 0.2 * i)
    # encerramento da marca
    add(sfx, whoosh(0.9, 0.5, 200, 6000), K["fim"], 0.2, -0.3)
    add(sfx, boom(), K["fim"] + 0.62, 0.24)
    for i, mm in enumerate((74, 81, 86, 90)):
        add(sfx, bell(mm, 2.6), K["fim"] + 0.66 + i * 0.06, 0.08 - 0.012 * i, -0.3 + 0.2 * i)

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
def _init(img_dir, vo_dir, capa_=False, cresol_=False):
    global CAPA
    CAPA = capa_
    if cresol_:
        liga_cresol()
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
    ap.add_argument("--out", default="curia-zap-apresentacao.mp4",
                    help="na pasta do projeto: Apresentações/Horizontal ou Apresentações/Vertical")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--stills", default="")
    ap.add_argument("--dir", default=".")
    ap.add_argument("--audio", default="", help="só gera a trilha neste .wav")
    ap.add_argument("--vertical", action="store_true", help="1080x1920 (lido antes dos imports)")
    ap.add_argument("--capa", action="store_true", help="o 1º quadro do vídeo é a capa")
    ap.add_argument("--thumb", default="", help="só grava a capa neste PNG")
    ap.add_argument("--cresol", action="store_true", help="versão Cresol (fundo laranja da Cresol)")
    args = ap.parse_args()
    global CAPA
    CAPA = args.capa
    if args.cresol:
        liga_cresol()
    load_assets(args.imagens, args.vo)
    if args.thumb:
        surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
        c = cairo.Context(surf)
        capa(c)
        surf.write_to_png(args.thumb)
        print("capa:", args.thumb)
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
    tmp = tempfile.mkdtemp(prefix="zap_video_")
    wav = os.path.join(tmp, "trilha.wav")
    l0, l1, pk = synth_audio(args.vo, wav)
    print(f"áudio: {l0:.1f} → {l1:.1f} LUFS, pico {pk:.3f}", flush=True)
    nw = max(1, args.workers)
    bounds = [round(NF * i / nw) for i in range(nw + 1)]
    jobs = [(i, bounds[i], bounds[i + 1], os.path.join(tmp, f"parte_{i}.mp4")) for i in range(nw)]
    with Pool(nw, initializer=_init, initargs=(args.imagens, args.vo, args.capa, args.cresol)) as pool:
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
