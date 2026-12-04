#!/usr/bin/env python3
"""Fiel Online: tutorial (1920x1080 @ 60 fps) de como contribuir com a paróquia pelo celular.

Roteiro: na missa, o fiel aponta a câmera para o QR Code no banco da igreja e a página da paróquia abre; ele toca em
Contribuir agora e escolhe o tipo. Na oferta, o nome é opcional: escolhe o valor e a comunidade, gera o QR Code Pix,
confirma e paga no app do banco (escaneando o QR Code ou copiando e colando o código). No dízimo, ele se identifica
pelo CPF e, sem cadastro, faz o pré-cadastro em três passos; depois da aprovação da paróquia, o dízimo segue o mesmo
caminho da oferta.

As telas reais (prints_fiel/, preparadas por fiel_telas.py) aparecem num iPhone desenhado em vetor (a moldura simples
de 68.png), como o notebook dos vídeos do Cúria Online e do Cúria Festa. A igreja, a placa com o QR Code (o mesmo da
paróquia, 61.webp, desenhado em vetor) e o app do banco (genérico: não imita nenhum banco) são desenhados aqui. Cores
do Fiel Online: o azul-marinho e o dourado do logo, com o verde do botão de contribuir e o rosa dos ícones do site.

O Fiel Online é um produto do Cúria Online: o vídeo abre com "Cúria Online apresenta" (a logo vertical da Cúria se
monta, inspirada na abertura de referência do usuário, e voa para o canto), um selo "um produto Cúria Online" fica no
canto até o fim e o encerramento traz a logo com o bordão "Missão de servir a Igreja" (curia_marca.py; as máscaras
da logo saem de curia_marca.py --ref ... --dir prints_fiel). Narração (as falas 3 a 11 são as 2 a 10 da fiel):
  python narracao.py --video fiel2 --rate +0% --dir narracao_fiel2 --so 1,2,12

Uso:
  python fiel_video.py --imagens prints_fiel --vo narracao_fiel2 [--out arquivo.mp4] [--workers 6]
  python fiel_video.py --imagens prints_fiel --vo narracao_fiel2 --stills 3,12.5 --dir PASTA
Versão em que o QR Code abre direto a página de contribuição (só a 4ª fala muda: narracao.py --video fiel3):
  python fiel_video.py --imagens prints_fiel --vo narracao_fiel3 --direto
Versão vertical (1080x1920, Reels): texto em cima, o celular embaixo no meio (sem os zooms), a igreja ocupando a
altura toda e o selo em cima à direita; a mesma narração e a mesma trilha:
  python fiel_video.py --imagens prints_fiel --vo narracao_fiel2 --vertical
Parceria com a Cresol (narração fiel4: a fala 7 termina com o Pix dinâmico gratuito "em parceria com a Cressol"; a
etiqueta da Cresol, "Em parceria com" no começo e no fim) e capa (--capa: o 1º quadro; --thumb ARQ.png: só a capa):
  python fiel_video.py --imagens base/fiel/prints_fiel --vo base/fiel/narracao_fiel4 --capa [--vertical]
Versão Cresol (Estilo Cresol do SKILL.md: fundo laranja da logo do Fiel Online até o encerramento da marca):
  python fiel_video.py --cresol --imagens base/fiel/prints_fiel --vo base/fiel/narracao_fiel4 --capa [--vertical]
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
import numpy as np

import curia_video as cv
from curia_video import (PI, TAU, W, H, FPS, clamp, prog, lerp, out3, in3, io3, bump, oback, _hex, P, col, font, adv,
                         text, head_lines, synced_words, pill, rrect, stroke_poly, shadow, glow, make_dots, licon,
                         smooth, decode, write_wav, loudness, mf, norm, SR)
from festa_video import MIN_P, LK, keyed, sweep, build_logo_parts
from pay_video import icon as icon_base, lowpass, true_peak
import curia_marca as cm
import cresol_logo as crl          # logo da Cresol em vetor (parceria do Pix dinâmico gratuito)

VERT = H > W
CRESOL = False                     # a narração (fiel4) fala da Cresol: ligado em load_assets
CRESOL_SVG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "base", "marca", "cresol.svg")
CAPA = False                       # --capa: o 1º quadro do vídeo é a capa (a miniatura que WhatsApp e redes mostram)
# --cresol: versão no Estilo Cresol do SKILL.md (fundo laranja da logo do Fiel Online até o encerramento da marca;
# logo do Fiel e da Cresol em branco, títulos brancos, apoio em creme, etiquetas brancas, pílulas verdes). Lido aqui
# (e não só no main) porque os processos do Pool importam o módulo de novo com o mesmo sys.argv
LARANJA = "--cresol" in sys.argv
CREME = (1.0, 0.95, 0.86)
LAR_D = 0.7                        # o círculo que abre o laranja (logo do Fiel) e o que devolve o claro (marca)
cv.FAM = "Montserrat"          # a Gotham não está instalada; a Montserrat é a mais parecida (o 1º render usou a Gotham)

P.update({k: _hex(v) for k, v in dict(
    o_navy="#0B1650", o_navy2="#1C2B6E", o_hi="#1B2A6E", o_lo="#050A26", o_ink="#0A1A5C", o_gold="#F0A038",
    o_gold2="#DC8424", o_green="#22B04C", o_green2="#138A43", o_pink="#EE4D6E", o_pink2="#C7345A",
    o_blue="#4A63C4", o_blue2="#2B3F9C", o_teal="#14A38B", o_teal2="#0C7A67", o_card="#121B47",
    o_line="#2C3A78", o_text="#E9EEF9", o_muted="#9AA6C8", o_sub="#56648C", o_lhi="#FFFFFF", o_llo="#E1E8F5",
    o_lline="#DCE3F0", o_metal="#D3D7DD", o_metal2="#8F959F", o_bank="#2A3A50", o_bank2="#1C2838",
    o_ok="#16A34A", o_wall="#F7EFE1", o_wall2="#EAD8BA", o_chao="#E2CCA6", o_chao2="#CFB088",
    o_pew="#8E5D38", o_pewfar="#D3B994", o_wood="#94613B", o_wood2="#6A4123", o_rail="#7A4A29",
    o_rail2="#55331C", o_carpet="#A13636", o_carpet2="#7C2626", o_stone="#ECDFC6", o_stone2="#C8AE86",
    o_slate="#1B2533", o_gray="#64748B", o_gray2="#94A3B8", o_border="#CBD5E1", o_yellow="#FFD84D",
    m_hi="#F9A04A", m_lo="#D45F0C", m_clara="#FFF1E2", m_cresol="#F4831F", m_cresolg="#035D45", m_cresolg2="#03795A",
).items()})
TX_INK = "white" if LARANJA else "o_ink"        # títulos da abertura e do encerramento do Fiel Online
TX_SUB = "m_clara" if LARANJA else "o_sub"      # e o texto de apoio

LEAD_A = 1.85                # "Cúria Online apresenta": a onda revela "CURIA" quando ele é dito (1,65 na 1ª versão)
GAP_A = 0.35                 # da abertura à 1ª fala do tutorial
GAPS = [0.6, 0.9, 0.45, 0.45, 0.6, 1.4, 0.6, 0.7, 0.6]
GAP_F = 0.45                 # da última fala do tutorial ao bordão
TAIL = 1.7
DUR = 58.0  # recalculado em load_assets: fim do bordão + TAIL
NF = int(round(FPS * DUR))

# ───────────────────────────── iPhone e telas ─────────────────────────────
FW, FH = 800, 1740           # tela plana (as prints em 2x)
FCX, FCY = FW / 2, FH / 2
BZ, AR, RS = 26, 9, 92       # moldura preta, aro de metal e raio do canto da tela (medidos na 68.png, escala 2,89)
# botões laterais (lado, y inicial, y final), em coordenadas da tela plana
BOTOES = [(-1, 314, 381), (-1, 444, 577), (-1, 620, 750), (1, 540, 750)]
SHOTS = {}
IMAGENS = ("pagina", "tipos", "oferta", "pix", "aprovacao")
FOLHAS = ("cpf", "nao_encontrado", "cadastro")
QR = None
CPF_TXT = None
CAMPOS, CAMPOS_FIM = [], []

# elementos das telas (tela plana; medidos por preenchimento a partir de um ponto dentro de cada um)
PG_CARTAO = (27, 161, 773, 582)
PG_BOTAO = (61, 650, 740, 744)
TP_DIZIMO = (27, 402, 774, 664)
TP_OFERTAS = (27, 693, 774, 956)
TP_LISTA = (27, 402, 774, 1538)
TP_TITULO = (20, 250, 530, 364)      # "Realizar Contribuição" e "Escolha o tipo de contribuição"
OF_NOME = (56, 596, 744, 748)        # "Seu nome (opcional)" e o campo
OF_R5 = (62, 844, 391, 917)
OF_VALOR = (62, 1198, 738, 1281)
OF_SELECT = (63, 1382, 738, 1468)
OF_GERAR = (61, 1501, 740, 1589)
CF_DADOS = (63, 722, 737, 968)
CF_BOTAO = (63, 1085, 737, 1183)
PX_QR = (191, 709, 610, 1128)
PX_COPIAR = (212, 1317, 588, 1397)
CPF_CAMPO = (66, 1244, 734, 1326)
CPF_CHECK = (80, 1367, 122, 1410)
CPF_CONT = (65, 1562, 736, 1663)
NE_MSG = (63, 1001, 737, 1293)
NE_SIM = (65, 1395, 736, 1495)
CD_PASSOS = [(165, 268.5), (400, 268.5), (635, 268.5)]
CD_PASSO_R = 26.5
CD_PASSO = (48, 242, 752, 371)
CD_CONT = (48, 1583, 752, 1662)
AP_CARTAO = (28, 401, 772, 888)
# FILLS da oferta: ao tocar em R$ 5,00 e na comunidade, essas regiões vêm da print preenchida (65)
OF_FILLS = [("tap_r5", (55, 838, 398, 924), "fade"), ("tap_r5", (60, 1190, 740, 1290), "wipe"),
            ("tap_select", (50, 1368, 750, 1482), "fade"), ("tap_select", (55, 1495, 745, 1620), "fade")]
# app do banco e câmera (desenhados aqui)
BK_TOPO = 170
BK_CAMPO = (56, 380, 744, 640)
BK_COLAR = (558, 402, 724, 468)
BK_RESUMO = (56, 700, 744, 1040)
BK_PAGAR = (56, 1500, 744, 1630)
BK_OK = (260, 560, 540, 840)
BANNER = (36, 64, 764, 236)
PIX_COD = ("00020126850014br.gov.bcb.pix2563pixqrcode.sicredi.com.br/qr/v2/57638b7fd930401ca9f808d8c984e3c8520400005"
           "3039865802BR5903PIX6006Cidade62070503***6304FFFD")

# igreja (coordenadas do vídeo)
HZ = 520                     # fundo da nave (base do altar)
VPX = 960                    # ponto de fuga
TRILHO = 800                 # topo do encosto do banco da frente
PLACA = (1115, 452, 1385, 790)
QR_V = (1164, 576, 1336, 748)
M_LENTE = 1.44               # a câmera do celular aumenta a cena atrás dele

FALAS, T, M, E = [], [], [], []
ABRE, FIM = {}, {}           # fala de abertura e o bordão: {"fala", "T", "M", "E"}
DIRETO = False               # o QR Code abre direto a página de contribuição (sem a página da paróquia)
K = {}
POSE, SEV, TRACKS, SECTIONS, GLOWS, SHEENS = [], [], [], [], [], []

LOGO_N = LOGO_O = LOGO_ALL = None
LW, LH = 423, 129            # logo do Fiel Online (73.png)
CRUZ = (154, 64)             # centro da cruz no logo
GRAD_N = GRAD_L = DOT_MASK = DOTS_N = DOTS_L = None


def WT(i, word, n=1):
    """Instante absoluto em que a n-ésima ocorrência de `word` é falada na fala i (1 a 10)."""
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


def load_assets(img_dir, base_dir, vo_dir, direto=False):
    global QR, CPF_TXT, LOGO_N, LOGO_O, LOGO_ALL, GRAD_N, GRAD_L, DOT_MASK, DOTS_N, DOTS_L, DUR, NF, DIRETO
    DIRETO = direto
    for n in IMAGENS + FOLHAS + ("tipos_fundo", "oferta_ok", "oferta_fundo", "confirmar", "cpf_texto", "cpf_ativo",
                                 "cadastro_cheio"):
        SHOTS[n] = cairo.ImageSurface.create_from_png(os.path.join(img_dir, f"{n}.png"))
    with open(os.path.join(img_dir, "telas.json"), encoding="utf-8") as f:
        info = json.load(f)
    QR, CPF_TXT = info["qr"], info["cpf"]
    CAMPOS[:], CAMPOS_FIM[:] = info["campos"], info["campos_fim"]
    LOGO_N, LOGO_O, LOGO_ALL = build_logo_parts(os.path.join(img_dir, "logo_fiel.png"))
    cm.carrega(img_dir)
    GRAD_N = cairo.RadialGradient(W * 0.62, H * 0.36, 60, W * 0.62, H * 0.36, 1400)
    GRAD_N.add_color_stop_rgb(0, *P["m_hi" if LARANJA else "o_hi"])
    GRAD_N.add_color_stop_rgb(1, *P["m_lo" if LARANJA else "o_lo"])
    GRAD_L = cairo.RadialGradient(W * 0.4, H * 0.42, 60, W * 0.4, H * 0.42, 1300)
    GRAD_L.add_color_stop_rgb(0, *P["o_lhi"])
    GRAD_L.add_color_stop_rgb(1, *P["o_llo"])
    DOT_MASK = cairo.RadialGradient(W / 2, H / 2, 150, W / 2, H / 2, 1150)
    DOT_MASK.add_color_stop_rgba(0, 0, 0, 0, 0.15)
    DOT_MASK.add_color_stop_rgba(1, 0, 0, 0, 1)
    DOTS_N = make_dots("white", 0.06)
    DOTS_L = make_dots("o_ink", 0.08)

    with open(os.path.join(vo_dir, "narracao.json"), encoding="utf-8") as f:
        todas = json.load(f)["falas"]
    assert len(todas) == 12 and len(GAPS) == 9, "a narração tem de ter as 12 falas de narracao.py --video fiel2"
    FALAS[:] = todas[1:11]
    global CRESOL
    # narração fiel4: a 7ª fala termina com "E a paróquia recebe direto na conta pelo Pix dinâmico, que é gratuito em
    # parceria com a Cressol" (enquanto o banco mostra o Pix pago); então entram a etiqueta da Cresol e a parceria no
    # começo, no fim e na capa
    CRESOL = any(norm(w["palavra"]) == "cressol" for w in FALAS[5]["palavras"])
    gaps = list(GAPS)
    if CRESOL:
        gaps[5] = 0.6        # o Pix pago já aparece na pausa da fala 7 (antes eram 1,4 s depois dela)
        crl.carrega(CRESOL_SVG)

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
        if i < len(gaps):
            t = E[-1] + gaps[i]
    marca(FIM, todas[11], E[-1] + GAP_F)
    DUR = math.ceil((FIM["E"] + TAIL) * FPS) / FPS
    NF = int(round(DUR * FPS))
    # ~1 min; com a frase da Cresol (pedida pelo usuário) fica uns 4 s mais longo
    assert DUR <= (66 if CRESOL else 60), f"vídeo longo demais ({DUR:.2f}s)"
    assert [norm(w["palavra"]) for w in ABRE["fala"]["palavras"]] == ["cúria", "online", "apresenta", "fiel", "online"]
    assert [norm(w["palavra"]) for w in FALAS[0]["palavras"]] == [
        "contribuir", "com", "a", "sua", "paróquia", "ficou", "muito", "mais", "fácil"]
    assert ([norm(w["palavra"]) for w in FALAS[2]["palavras"]][:4] == ["a", "página", "de", "contribuição"]) == DIRETO, \
        "a versão direta (--direto) usa a narração de narracao.py --video fiel3, e a normal a de --video fiel2"
    assert [norm(w["palavra"]) for w in FIM["fala"]["palavras"]] == [
        "cúria", "online", "missão", "de", "servir", "a", "igreja"]
    assert [norm(w["palavra"]) for w in FALAS[9]["palavras"]] == [
        "escaneie", "escolha", "e", "contribua", "com", "o", "fiel", "online"]
    build_timeline()


# ───────────────────────────── geometria ─────────────────────────────
def pose_on(fx, fy, s, vx, vy):
    """Pose (centro x, centro y, escala, giro) que leva o ponto (fx, fy) da tela plana a (vx, vy) no vídeo."""
    return vx - (fx - FCX) * s, vy - (fy - FCY) * s, s, 0.0


def flat_to_video(pose, fx, fy):
    x, y, s, r = pose
    dx, dy = (fx - FCX) * s, (fy - FCY) * s
    return x + dx * math.cos(r) - dy * math.sin(r), y + dx * math.sin(r) + dy * math.cos(r)


def phone_pose(t, poses=None):
    x, y, s, r = keyed(t, poses or POSE)
    k = s / 0.52
    return x, y + 6 * k * math.sin(t * 0.9), s, r + 0.004 * math.sin(t * 0.7 + 1.0)


def phone_pose16(t):
    """Pose do celular no 16:9 (a câmera do celular usa esta, também no vertical)."""
    return phone_pose(t, POSE16)


def lente(pose):
    """Câmera do celular: ponto do vídeo -> tela plana (a cena atrás do celular, aumentada M_LENTE vezes)."""
    x, y, s, r = pose
    k = M_LENTE / s
    cr, sr = math.cos(-r), math.sin(-r)
    return lambda vx, vy: (FCX + k * (cr * (vx - x) - sr * (vy - y)), FCY + k * (sr * (vx - x) + cr * (vy - y)))


# ───────────────────────────── roteiro (amarrado às palavras da narração) ─────────────────────────────
P_FORA = (1250, 1760, 0.5, 0.16)
P_SCAN = (1250, 662, 0.5, 0.0)
P_R = (1390, 545, 0.52, 0.0)
P_L = (530, 545, 0.52, 0.0)
POSE16 = []                  # as poses do 16:9: a câmera do celular sempre mostra a igreja como no 16:9
# vertical: o celular fica embaixo, no meio, do mesmo tamanho o tempo todo (o texto em cima não deixa espaço para os
# zooms); a igreja é desenhada nas coordenadas do 16:9, ampliada para a altura toda e centrada entre o altar e a placa
V_POSE = (540, 1369, 0.62, 0.0)   # embaixo, saindo um pouco da borda (a tela é ~1,2x a do 16:9)
V_FORA = (700, 2800, 0.62, 0.16)
V_SAI = (700, 2760, 0.52, 0.2)
CH_S, CH_X0 = H / 1080, 946   # igreja no vertical: escala e o x do 16:9 na borda esquerda (a placa, x 1250 no
#                               16:9, fica no meio, atrás do celular)


def igreja_v(t_x, t_y):
    """Ponto da igreja (coordenadas do 16:9) -> vídeo."""
    return ((t_x - CH_X0) * CH_S, t_y * CH_S) if VERT else (t_x, t_y)


def build_timeline():
    K.clear()
    # abertura da marca: redemoinho, as figuras se tocam, círculo e estrela; a fita revela "CURIA" quando ele é dito
    K["c_onda"] = WX(ABRE, "cúria") - 0.3       # - 0.1 na 1ª versão (logo antiga)
    K["c_toque"] = K["c_onda"] - 0.45
    K["c_figuras"] = K["c_toque"] - 0.7
    K["c_redemoinho"] = max(0.0, K["c_figuras"] - 0.4)
    K["c_sub"] = WX(ABRE, "online") + 0.05
    K["apresenta"] = WX(ABRE, "apresenta") - 0.05
    K["voa"] = WX(ABRE, "apresenta") + 0.5      # a logo vai para o selo do canto
    K["fiel_in"] = WX(ABRE, "fiel")             # e o logo do Fiel Online se monta
    assert K["c_figuras"] >= 0.3, "a abertura precisa de tempo antes da fala"
    assert K["c_sub"] + 0.18 + 0.45 <= K["voa"], "a logo voa antes de terminar de se montar"
    assert K["c_onda"] + cm.ONDA_DUR <= K["voa"], "a onda ainda está na tela quando a logo voa"
    K["tilt"] = E[0] + 0.12
    K["placa"] = WT(2, "qr") - 0.1
    K["sobe"] = WT(2, "aponte") - 0.3
    K["scan"] = WT(2, "celular") - 0.1
    K["detecta"] = K["scan"] + 0.5
    K["banner"] = K["detecta"] + 0.12
    K["toque_banner"] = E[1] + 0.45
    K["abre"] = K["toque_banner"] + 0.08
    K["sw1"] = T[2] + 0.25
    K["dir"] = T[2] + 0.15
    if not DIRETO:
        K["tap_contrib"] = WT(3, "contribuir")
        K["to_tipos"] = WT(3, "escolha") - 0.3
    K["tap_ofertas"] = WT(4, "oferta") - 0.05
    K["to_oferta"] = K["tap_ofertas"] + 0.15
    K["tap_r5"] = WT(5, "valor")
    K["tap_select"] = WT(5, "comunidade") + 0.1
    K["tap_gerar"] = WT(5, "gerar")
    K["modal"] = WT(5, "confirme") - 0.3
    K["tap_conf"] = E[4] + 0.1
    K["to_pix"] = K["tap_conf"] + 0.12
    K["esq"] = T[5] - 0.05
    K["qr_hl"] = WT(6, "escaneie")
    K["tap_copiar"] = WT(6, "copie")
    K["to_banco"] = WT(6, "cole") - 0.3
    K["tap_colar"] = WT(6, "aplicativo") - 0.1
    K["tap_pagar"] = E[5] + 0.25
    if CRESOL:   # a fala 7 continua depois do "banco": paga na pausa e a frase da Cresol vem com o Pix pago na tela
        K["tap_pagar"] = WT(6, "banco") + 0.69
        K["pix_din"] = WT(6, "pix") - 0.1
        K["cresol"] = WT(6, "cressol") - 0.05
    K["sucesso"] = K["tap_pagar"] + 0.18
    K["dir2"] = T[6] - 0.3
    K["back_tipos"] = T[6] - 0.25
    K["tap_dizimo"] = WT(7, "dízimo") + 0.05
    K["folha_cpf"] = K["tap_dizimo"] + 0.15
    K["digita"] = (WT(7, "identifica") + 0.1, WT(7, "cpf") + 0.45)
    K["tap_check"] = E[6] + 0.05
    K["ativo"] = K["tap_check"] + 0.15
    K["tap_cont"] = K["tap_check"] + 0.42
    K["folha_nao"] = K["tap_cont"] + 0.1
    K["tap_sim"] = WT(8, "fazer") - 0.05
    K["folha_cad"] = K["tap_sim"] + 0.12
    K["campos"] = [(WT(8, "seu") - 0.05, 0.25), (WT(8, "seu") + 0.25, 0.3), (WT(8, "três") - 0.05, 0.45),
                   (WT(8, "passos") + 0.2, 0.55)]
    K["passos"] = [WT(8, "três") - 0.02, WT(8, "passos") - 0.02, WT(8, "rápidos") - 0.02]
    K["tap_cont2"] = E[7] + 0.25
    K["to_aprov"] = K["tap_cont2"] + 0.12
    K["back2"] = WT(9, "dízimo") - 0.35
    K["tap_diz2"] = WT(9, "mesmo") - 0.05
    K["sw2"] = T[9] - 0.3
    K["fim_tela"] = K["sw2"] - 0.25
    K["fim"] = E[9] + 0.12                      # encerramento da marca: o selo volta para o centro
    K["end_all"] = K["fim"] + 0.25

    SEV[:] = [
        (0.0, 0.0, "cut", "camera", "camera"),
        (K["abre"], 0.45, "revela", "camera", "tipos" if DIRETO else "pagina"),
    ] + ([] if DIRETO else [(K["to_tipos"], 0.35, "push", "pagina", "tipos")]) + [
        (K["to_oferta"], 0.35, "push", "tipos", "oferta"),
        (K["modal"], 0.35, "modal", "oferta", "confirmar"),
        (K["to_pix"], 0.4, "pix", "confirmar", "pix"),
        (K["to_banco"], 0.35, "push", "pix", "banco"),
        (K["back_tipos"], 0.35, "back", "banco", "tipos"),
        (K["folha_cpf"], 0.4, "sobe", "tipos", "cpf"),
        (K["folha_nao"], 0.3, "troca", "cpf", "nao_encontrado"),
        (K["folha_cad"], 0.4, "sobe2", "nao_encontrado", "cadastro"),
        (K["to_aprov"], 0.35, "push", "cadastro", "aprovacao"),
        (K["back2"], 0.35, "back", "aprovacao", "tipos"),
    ] + ([] if DIRETO else [(K["fim_tela"], 0.4, "fade", "tipos", "pagina")]) + [
    ]
    for (a0, d0, ka, *_), (b0, _, kb, *_) in zip(SEV, SEV[1:]):
        assert a0 + d0 <= b0 + 1e-6, f"troca '{kb}' em {b0:.2f}s começa antes de '{ka}' terminar"
    SHEENS[:] = [K["sobe"] + 0.7, K["abre"] + 0.35, K["esq"] + 0.55, K["sucesso"] + 0.2, K["dir2"] + 0.6,
                 K["sw2"] + 0.35]

    POSE[:] = [
        (0.0, P_FORA, 0.0),
        (K["sobe"] + 0.8, P_SCAN, 0.8),
        (K["dir"] + 0.85, P_R, 0.85),
        (WT(5, "escolha") + 0.45, pose_on(400, 1150, 0.6, 1390, 560), 0.55),
        (K["esq"] + 0.75, P_L, 0.75),
        (K["to_banco"] + 0.5, pose_on(400, 860, 0.56, 530, 540), 0.5),
        (K["dir2"] + 0.75, P_R, 0.75),
        (K["folha_cpf"] + 0.6, pose_on(400, 1290, 0.6, 1390, 600), 0.55),
        (K["folha_cad"] + 0.5, P_R, 0.5),
        (K["fim"], (1390, 538, 0.535, 0.0), K["fim"] - K["folha_cad"] - 0.55),
        (K["fim"] + 0.6, (1560, 1760, 0.5, 0.2), 0.55),           # sai para o encerramento da marca
    ]
    POSE16[:] = POSE
    if VERT:   # o mesmo roteiro, com o celular sempre no mesmo lugar (sobe da borda de baixo e sai por ela)
        POSE[:] = [(0.0, V_FORA, 0.0), (K["sobe"] + 0.8, V_POSE, 0.8),
                   (K["fim"], V_POSE, 0.5), (K["fim"] + 0.6, V_SAI, 0.55)]
    GLOWS[:] = [(0.0, CREME, 0.0)] if LARANJA else [(0.0, P["o_gold"], 0.0), (K["to_oferta"] + 0.3, P["o_pink"], 0.5),
                (K["esq"] + 0.5, P["o_teal"], 0.5), (K["dir2"] + 0.5, P["o_blue"], 0.5)]

    def tr(keys, rad, t_in, t_out):
        TRACKS.append(dict(keys=keys, rad=rad, t_in=t_in, t_out=t_out))

    # (instante, retângulo, duração do movimento, toque?)
    TRACKS.clear()
    tr([(K["toque_banner"], BANNER, 0.0, True)], 34, K["banner"] + 0.2, K["abre"] + 0.05)
    if DIRETO:   # o QR Code abre direto a página de contribuição
        tr([(WT(3, "contribuição") - 0.05, TP_TITULO, 0.0, False), (WT(3, "tipo") - 0.05, TP_LISTA, 0.32, False),
            (K["tap_ofertas"], TP_OFERTAS, 0.32, True)], 36, K["abre"] + 0.5, K["to_oferta"])
    else:
        tr([(WT(3, "paróquia") - 0.05, PG_CARTAO, 0.0, False), (K["tap_contrib"], PG_BOTAO, 0.3, True)], 40,
           WT(3, "paróquia") - 0.25, K["to_tipos"])
        tr([(WT(3, "tipo") - 0.05, TP_LISTA, 0.0, False), (K["tap_ofertas"], TP_OFERTAS, 0.32, True)], 36,
           K["to_tipos"] + 0.35, K["to_oferta"])
    tr([(WT(4, "nome") - 0.05, OF_NOME, 0.0, False), (K["tap_r5"], OF_R5, 0.3, True),
        (K["tap_select"], OF_SELECT, 0.3, True), (K["tap_gerar"], OF_GERAR, 0.3, True)], 30,
       K["to_oferta"] + 0.35, K["modal"])
    tr([(K["modal"] + 0.45, CF_DADOS, 0.0, False), (K["tap_conf"], CF_BOTAO, 0.3, True)], 30,
       K["modal"] + 0.3, K["to_pix"])
    tr([(K["qr_hl"], PX_QR, 0.0, False), (K["tap_copiar"], PX_COPIAR, 0.32, True)], 30,
       K["to_pix"] + 0.45, K["to_banco"])
    tr([(K["tap_colar"], BK_COLAR, 0.0, True), (WT(6, "banco") - 0.05, BK_RESUMO, 0.3, False),
        (K["tap_pagar"], BK_PAGAR, 0.3, True)], 30, K["to_banco"] + 0.35, K["sucesso"] + 0.08)
    tr([(K["tap_dizimo"], TP_DIZIMO, 0.0, True)], 36, K["back_tipos"] + 0.4, K["folha_cpf"])
    tr([(WT(7, "identifica") - 0.1, CPF_CAMPO, 0.0, False), (K["tap_check"], CPF_CHECK, 0.25, True),
        (K["tap_cont"], CPF_CONT, 0.25, True)], 26, K["folha_cpf"] + 0.4, K["folha_nao"])
    tr([(WT(8, "cadastro") - 0.05, NE_MSG, 0.0, False), (K["tap_sim"], NE_SIM, 0.28, True)], 26,
       K["folha_nao"] + 0.3, K["folha_cad"])
    tr([(K["campos"][0][0] - 0.05, CAMPOS[0], 0.0, True), (K["campos"][1][0] - 0.05, CAMPOS[1], 0.22, True),
        (K["campos"][2][0] - 0.05, CAMPOS[2], 0.22, True), (K["campos"][3][0] - 0.05, CAMPOS[3], 0.22, True),
        (K["tap_cont2"], CD_CONT, 0.3, True)], 26, K["folha_cad"] + 0.4, K["to_aprov"])
    tr([(T[8] + 0.05, AP_CARTAO, 0.0, False)], 30, K["to_aprov"] + 0.35, K["back2"])
    tr([(K["tap_diz2"], TP_DIZIMO, 0.0, True)], 36, K["back2"] + 0.4, K["fim_tela"])
    for name, keys in [("celular", POSE)] + [(f"destaque {i}", [k[:3] for k in x["keys"]]) for i, x in
                                              enumerate(TRACKS)]:
        for (ta, _, _), (tb, _, mv) in zip(keys, keys[1:]):
            assert tb - mv >= ta - 1e-6, f"{name}: movimento que chega em {tb:.2f}s começa antes de {ta:.2f}s"
    for x in TRACKS:
        assert x["keys"][-1][0] < x["t_out"], f"destaque depois de a tela sair ({x['keys'][-1][0]:.2f}s)"

    # coluna de texto: cada etiqueta sai voando do elemento destacado na mesma palavra
    SECTIONS[:] = [
        dict(side="L", light=True, tag="NA MISSA", g=("o_gold", "o_gold2"), head=["QR Code no", "banco da igreja"],
             t0=K["tilt"] + 0.6, t1=K["sw1"] - 0.45, chips=[
                (WT(2, "qr") - 0.05, "qr", "QR Code no banco", "o_gold", ("v", 1250, 662)),
                (WT(2, "câmera") - 0.05, "phone", "Câmera do celular", "o_blue", (300, 770, 500, 970))]),
        dict(side="L", tag="ACESSO", g=("o_gold", "o_gold2"), head=["Direto na", "contribuição"],
             t0=K["sw1"] + 0.3, t1=K["to_oferta"] + 0.1, chips=[
                (WT(3, "contribuição") - 0.05, "hand", "Página de contribuição", "o_green", TP_TITULO),
                (WT(3, "tipo") - 0.05, "heart", "Escolha o tipo", "o_pink", TP_LISTA)]) if DIRETO else
        dict(side="L", tag="ACESSO", g=("o_gold", "o_gold2"), head=["A página da", "sua paróquia"],
             t0=K["sw1"] + 0.3, t1=K["to_oferta"] + 0.1, chips=[
                (WT(3, "paróquia") - 0.05, "church", "Página da paróquia", "o_blue", PG_CARTAO),
                (K["tap_contrib"], "hand", "Contribuir agora", "o_green", PG_BOTAO),
                (WT(3, "tipo") - 0.05, "heart", "Escolha o tipo", "o_pink", TP_LISTA)]),
        dict(side="L", tag="OFERTA", g=("o_pink", "o_pink2"), head=["Rápida e", "até anônima"],
             t0=K["to_oferta"] + 0.2, t1=K["esq"] + 0.1, chips=[
                (WT(4, "nome") - 0.05, "user", "Nome opcional", "o_blue", OF_NOME),
                (K["tap_r5"], "coin", "Valor sugerido", "o_gold", OF_R5),
                (K["tap_select"], "church", "Comunidade", "o_teal", OF_SELECT),
                (K["tap_gerar"], "qr", "Gerar QR Code Pix", "o_green", OF_GERAR),
                (WT(5, "confirme") + 0.1, "check", "Confirme os dados", "o_pink", CF_DADOS)]),
        dict(side="R", tag="PAGAMENTO", g=("o_teal", "o_teal2"), head=["Pague com Pix", "no app do banco"],
             t0=K["esq"] + 0.45, t1=K["dir2"] + 0.05, chips=[
                (K["qr_hl"], "qr", "Escaneie o QR Code", "o_gold", PX_QR),
                (K["tap_copiar"], "copy", "Ou copie o código", "o_blue", PX_COPIAR),
                (K["tap_colar"], "paste", "Cole no app do banco", "o_teal", BK_CAMPO),
                (K["sucesso"] + 0.25, "check", "Pix pago", "o_green", BK_OK)]
             + ([(K["pix_din"], "coin", "Pix dinâmico gratuito{cresol}", "o_gold", BK_OK)] if CRESOL else [])),
        dict(side="L", tag="DÍZIMO", g=("o_blue", "o_blue2"), head=["Identificado", "pelo CPF"],
             t0=K["dir2"] + 0.5, t1=K["sw2"] - 0.45, chips=[
                (WT(7, "identifica") - 0.05, "id", "CPF", "o_gold", CPF_CAMPO),
                (WT(8, "cadastro") - 0.05, "form", "Pré-cadastro", "o_pink", NE_MSG),
                (WT(9, "aprovar") - 0.05, "shield", "Aprovação da paróquia", "o_green", AP_CARTAO),
                (WT(9, "mesmo") - 0.05, "refresh", "Igual à oferta", "o_teal", TP_DIZIMO)],
             sub=(1, [(K["passos"][0], "n1", "Dados pessoais"), (K["passos"][1], "n2", "Endereço"),
                      (K["passos"][2], "n3", "Acesso")])),
    ]


# ───────────────────────────── telas no celular ─────────────────────────────
def img(c, nome, alpha=1.0, dx=0.0, dy=0.0):
    c.save()
    c.translate(dx, dy)
    c.set_source_surface(SHOTS[nome], 0, 0)
    c.get_source().set_filter(cairo.FILTER_GOOD)
    if alpha >= 1:
        c.paint()
    else:
        c.paint_with_alpha(alpha)
    c.restore()


def preenche_oferta(c, t):
    """Ao tocar em R$ 5,00 e na comunidade, as regiões vêm da print preenchida (o valor aparece da esquerda)."""
    for k, r, modo in OF_FILLS:
        p = prog(t, K[k] + 0.05, K[k] + (0.3 if modo == "wipe" else 0.2))
        if p <= MIN_P:
            continue
        x0, y0, x1, y1 = r
        c.save()
        if modo == "wipe":
            c.rectangle(x0, y0, (x1 - x0) * out3(p), y1 - y0)
            c.clip()
            img(c, "oferta_ok")
        else:
            c.rectangle(x0, y0, x1 - x0, y1 - y0)
            c.clip()
            img(c, "oferta_ok", alpha=p)
        c.restore()


def ui(c, size, bold=False):
    c.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    c.set_font_size(size)


def utext(c, s, x, y, rgb_, a=1.0, align="l"):
    w = c.text_extents(s).x_advance
    if align == "c":
        x -= w / 2
    elif align == "r":
        x -= w
    c.move_to(x, y)
    c.set_source_rgba(*rgb_, a)
    c.show_text(s)
    c.new_path()
    return w


def check_path(c, x, y, s, p, lw, rgb_, a=1.0):
    """Visto desenhado da esquerda para a direita (p de 0 a 1), centrado em (x, y), tamanho s."""
    pts = [(-0.45, 0.02), (-0.12, 0.34), (0.48, -0.32)]
    seg = [math.dist(pts[0], pts[1]), math.dist(pts[1], pts[2])]
    tot = sum(seg) * p
    c.move_to(x + pts[0][0] * s, y + pts[0][1] * s)
    for (ax, ay), (bx, by), L in zip(pts, pts[1:], seg):
        if tot <= 0:
            break
        u = min(1.0, tot / L)
        c.line_to(x + lerp(ax, bx, u) * s, y + lerp(ay, by, u) * s)
        tot -= L
    c.set_source_rgba(*rgb_, a)
    c.set_line_width(lw)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.stroke()


def cpf_extra(c, t):
    """CPF digitado (algarismo a algarismo, com o cursor), o desafio marcado e o botão Continuar habilitado."""
    a0, a1 = K["digita"]
    p = prog(t, a0, a1)
    x0, y0, x1, y1 = CPF_TXT
    n = len("203.596.035-62")
    k = min(n, math.floor(p * n + 1e-6))
    xr = x0 + (x1 - x0) * k / n
    if k > 0:
        c.save()
        c.rectangle(x0 - 6, y0 - 4, xr - x0 + 6, y1 - y0 + 8)
        c.clip()
        img(c, "cpf_texto")
        c.restore()
    if a0 - 0.4 <= t < K["tap_check"] and (a0 <= t <= a1 or (t * 2.4) % 1 < 0.6):
        c.rectangle(xr + 3, y0 + 2, 2.6, y1 - y0 - 4)
        col(c, "o_ink")
        c.fill()
    q = prog(t, K["tap_check"] + 0.04, K["tap_check"] + 0.3)
    if q > MIN_P:
        bx0, by0, bx1, by1 = CPF_CHECK
        cx_, cy_ = (bx0 + bx1) / 2, (by0 + by1) / 2
        e = oback(q, 1.8)
        c.save()
        c.translate(cx_, cy_)
        c.scale(e, e)
        rrect(c, -20, -20, 40, 40, 6)
        col(c, "o_ok")
        c.fill()
        check_path(c, 0, 0, 30, q, 5, (1, 1, 1))
        c.restore()
    q = prog(t, K["ativo"], K["ativo"] + 0.25)
    if q > MIN_P:
        x0_, y0_, x1_, y1_ = CPF_CONT
        c.save()
        c.rectangle(x0_, y0_, x1_ - x0_, y1_ - y0_)
        c.clip()
        img(c, "cpf_ativo", alpha=q)
        c.restore()


def cadastro_extra(c, t):
    """Os campos do pré-cadastro preenchidos (com o cursor) e os três passos marcados no topo."""
    for i, ((x0, y0, x1, y1), (t0, d), xf) in enumerate(zip(CAMPOS, K["campos"], CAMPOS_FIM)):
        p = prog(t, t0, t0 + d)
        if p <= MIN_P:
            continue
        if i == 3:  # o texto de exemplo do telefone some assim que começa a digitar
            rrect(c, x0 + 8, y0 + 8, x1 - x0 - 16, y1 - y0 - 16, 10)
            c.set_source_rgb(1, 1, 1)
            c.fill()
        xs = x0 + 30
        xr = lerp(xs, xf + 4, p)
        c.save()
        c.rectangle(xs, y0 + 4, xr - xs, y1 - y0 - 8)
        c.clip()
        img(c, "cadastro_cheio")
        c.restore()
        nxt = K["campos"][i + 1][0] if i + 1 < len(K["campos"]) else K["tap_cont2"] - 0.1
        if t < nxt and (p < 1 or (t * 2.4) % 1 < 0.6):
            c.rectangle(xr + 2, (y0 + y1) / 2 - 17, 2.6, 34)
            col(c, "o_ink")
            c.fill()
    # passo a passo: cada passo vira um círculo azul com um visto; a linha até o próximo se completa
    for k, tk in enumerate(K["passos"]):
        q = prog(t, tk, tk + 0.3)
        if q <= MIN_P:
            continue
        cx_, cy_ = CD_PASSOS[k]
        if k + 1 < len(CD_PASSOS):
            nx = CD_PASSOS[k + 1][0]
            c.move_to(cx_ + CD_PASSO_R + 2, cy_)
            c.line_to(lerp(cx_ + CD_PASSO_R + 2, nx - CD_PASSO_R - 2, out3(prog(t, tk + 0.1, tk + 0.4))), cy_)
            col(c, "o_navy2")
            c.set_line_width(4)
            c.stroke()
        e = oback(q, 1.8)
        c.save()
        c.translate(cx_, cy_)
        c.scale(e, e)
        c.arc(0, 0, CD_PASSO_R + 1, 0, TAU)
        col(c, "o_navy2")
        c.fill()
        check_path(c, 0, 1, 26, prog(t, tk + 0.08, tk + 0.35), 4.5, (1, 1, 1))
        c.restore()


def folha(c, nome, t, dy=0.0, alpha=1.0):
    c.save()
    c.translate(0, dy)
    if alpha < 1:
        c.push_group()
    img(c, nome)
    if nome == "cpf":
        cpf_extra(c, t)
    elif nome == "cadastro":
        cadastro_extra(c, t)
    if alpha < 1:
        c.pop_group_to_source()
        c.paint_with_alpha(alpha)
    c.restore()


def estado(c, nome, t, alpha=1.0):
    if alpha <= MIN_P:
        return
    if alpha < 1:
        c.push_group()
    if nome == "camera":
        camera(c, t)
    elif nome in IMAGENS:
        img(c, nome)
        if nome == "oferta":
            preenche_oferta(c, t)
    elif nome == "confirmar":
        img(c, "oferta_fundo")
        img(c, "confirmar")
    elif nome in FOLHAS:
        img(c, "tipos_fundo")
        folha(c, nome, t)
    elif nome == "banco":
        banco(c, t)
    if alpha < 1:
        c.pop_group_to_source()
        c.paint_with_alpha(alpha)


def transicao(c, t, kind, a, b, u):
    e = io3(u)
    if kind == "push":
        c.save()
        c.translate(-e * FW, 0)
        estado(c, a, t)
        c.restore()
        c.save()
        c.translate((1 - e) * FW, 0)
        estado(c, b, t)
        c.restore()
    elif kind == "back":
        c.save()
        c.translate(e * FW * 0.35, 0)
        estado(c, a, t)
        c.restore()
        c.save()
        c.translate(-(1 - e) * FW, 0)
        estado(c, b, t)
        c.restore()
    elif kind == "revela":   # a página abre num círculo a partir do aviso tocado
        estado(c, a, t)
        bx, by = (BANNER[0] + BANNER[2]) / 2, (BANNER[1] + BANNER[3]) / 2
        c.save()
        c.arc(bx, by, 1900 * e, 0, TAU)
        c.clip()
        estado(c, b, t)
        c.restore()
    elif kind == "sobe":     # o fundo escurece e a folha sobe
        estado(c, a, t)
        img(c, "tipos_fundo", alpha=min(1.0, e * 1.6))
        folha(c, b, t, dy=(1 - e) * (FH - 760))
    elif kind == "troca":    # uma folha dá lugar à outra
        img(c, "tipos_fundo")
        folha(c, a, t, dy=e * 40, alpha=1 - e)
        folha(c, b, t, dy=(1 - e) * 60, alpha=e)
    elif kind == "sobe2":    # a folha do cadastro sobe por cima da anterior
        estado(c, a, t)
        folha(c, b, t, dy=(1 - e) * (FH - 80))
    elif kind == "modal":
        estado(c, a, t)
        img(c, "oferta_fundo", alpha=e)
        x0, y0, x1, y1 = 31, 564, 771, 1218
        k = lerp(0.9, 1.0, oback(u, 1.6))
        c.save()
        c.translate((x0 + x1) / 2, (y0 + y1) / 2)
        c.scale(k, k)
        c.translate(-(x0 + x1) / 2, -(y0 + y1) / 2)
        img(c, "confirmar", alpha=min(1.0, u * 2.5))
        c.restore()
    elif kind == "pix":      # o modal some e depois a página do Pix sobe
        e1, e2 = io3(prog(u, 0, 0.45)), io3(prog(u, 0.3, 1.0))
        img(c, "oferta_fundo")
        x0, y0, x1, y1 = 31, 564, 771, 1218
        k = lerp(1.0, 0.94, e1)
        c.save()
        c.translate((x0 + x1) / 2, (y0 + y1) / 2)
        c.scale(k, k)
        c.translate(-(x0 + x1) / 2, -(y0 + y1) / 2)
        img(c, "confirmar", alpha=1 - e1)
        c.restore()
        c.save()
        c.translate(0, (1 - e2) * 160)
        estado(c, b, t, alpha=e2)
        c.restore()
    else:                    # fade
        estado(c, a, t)
        estado(c, b, t, alpha=e)


def tela(c, t):
    atual = SEV[0][3]
    for t0, d, kind, a, b in SEV:
        if t < t0:
            break
        if t < t0 + d:
            transicao(c, t, kind, a, b, (t - t0) / d)
            return
        atual = b
    estado(c, atual, t)


# ── câmera do celular apontada para a placa
def camera(c, t):
    pose = phone_pose16(t)
    x, y, s, r = pose
    c.save()
    c.translate(FCX, FCY)
    k = M_LENTE / s
    c.scale(k, k)
    c.rotate(-r)
    c.translate(-x, -y)
    igreja16(c, t)
    c.restore()
    vg = cairo.RadialGradient(FCX, FCY, 380, FCX, FCY, 1150)
    vg.add_color_stop_rgba(0, 0, 0, 0, 0)
    vg.add_color_stop_rgba(1, 0, 0, 0, 0.35)
    c.set_source(vg)
    c.paint()
    # moldura de leitura: cantos brancos que viram amarelos e se ajustam ao QR quando ele é detectado
    f = lente(pose)
    qx0, qy0 = f(QR_V[0], QR_V[1])
    qx1, qy1 = f(QR_V[2], QR_V[3])
    pad = 26
    det = io3(prog(t, K["detecta"], K["detecta"] + 0.3))
    bx0, by0, bx1, by1 = (lerp(a, b, det) for a, b in zip((150, 600, 650, 1100), (qx0 - pad, qy0 - pad, qx1 + pad,
                                                                                    qy1 + pad)))
    cor = tuple(lerp(a, b, det) for a, b in zip((1, 1, 1), P["o_yellow"]))
    L = 70
    c.set_line_width(10)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.set_source_rgba(*cor, 0.95)
    for (cx_, cy_, sx, sy) in ((bx0, by0, 1, 1), (bx1, by0, -1, 1), (bx0, by1, 1, -1), (bx1, by1, -1, -1)):
        c.move_to(cx_, cy_ + sy * L)
        c.line_to(cx_, cy_ + sy * 14)
        c.curve_to(cx_, cy_, cx_, cy_, cx_ + sx * 14, cy_)
        c.line_to(cx_ + sx * L, cy_)
        c.stroke()
    # linha de leitura passando pelo QR
    p = prog(t, K["scan"], K["detecta"] + 0.05)
    if 0 < p < 1:
        yy = lerp(qy0, qy1, io3(p))
        g = cairo.LinearGradient(0, yy - 60, 0, yy + 6)
        g.add_color_stop_rgba(0, *P["o_yellow"], 0)
        g.add_color_stop_rgba(1, *P["o_yellow"], 0.35)
        c.rectangle(qx0 - 10, yy - 60, qx1 - qx0 + 20, 66)
        c.set_source(g)
        c.fill()
        c.rectangle(qx0 - 10, yy - 2, qx1 - qx0 + 20, 5)
        c.set_source_rgba(*P["o_yellow"], 0.95)
        c.fill()
    # aviso para abrir a página
    q = prog(t, K["banner"], K["banner"] + 0.4)
    if q > MIN_P:
        x0, y0, x1, y1 = BANNER
        c.save()
        c.translate(0, -(1 - oback(q, 1.4)) * 230)
        shadow(c, x0, y0, x1 - x0, y1 - y0, 40, 20, 0.35, 10)
        rrect(c, x0, y0, x1 - x0, y1 - y0, 40)
        c.set_source_rgba(1, 1, 1, 0.97)
        c.fill()
        rrect(c, x0 + 30, y0 + 30, 112, 112, 26)
        col(c, "o_navy")
        c.fill()
        c.save()
        sc = 70 / LH
        c.translate(x0 + 86 - (CRUZ[0] * sc), y0 + 86 - (CRUZ[1] * sc))
        c.scale(sc / LK, sc / LK)
        c.set_source_surface(LOGO_O, 0, 0)
        c.paint()
        c.restore()
        ui(c, 42, True)
        utext(c, "Fiel Online", x0 + 170, y0 + 82, P["o_slate"])
        ui(c, 32)
        utext(c, "Toque para abrir a página", x0 + 170, y0 + 132, P["o_gray"])
        c.restore()


# ── app do banco (genérico)
def banco(c, t):
    c.set_source_rgb(*_hex("#F3F5F9"))
    c.paint()
    g = cairo.LinearGradient(0, 0, 0, BK_TOPO)
    g.add_color_stop_rgb(0, *P["o_bank"])
    g.add_color_stop_rgb(1, *P["o_bank2"])
    c.rectangle(0, 0, FW, BK_TOPO)
    c.set_source(g)
    c.fill()
    stroke_poly(c, [(84, 76), (56, 104), (84, 132)], "white", 5)
    stroke_poly(c, [(58, 104), (108, 104)], "white", 5)
    ui(c, 46, True)
    utext(c, "Pix", FCX, 120, (1, 1, 1), align="c")
    ok = prog(t, K["sucesso"], K["sucesso"] + 0.35)
    colado = prog(t, K["tap_colar"] + 0.1, K["tap_colar"] + 0.35)
    if ok < 1:
        a = 1 - ok
        ui(c, 52, True)
        utext(c, "Pix Copia e Cola", 56, 282, P["o_slate"], a)
        ui(c, 32)
        utext(c, "Cole o código para pagar", 56, 336, P["o_gray"], a)
        x0, y0, x1, y1 = BK_CAMPO
        rrect(c, x0, y0, x1 - x0, y1 - y0, 24)
        c.set_source_rgba(1, 1, 1, a)
        c.fill_preserve()
        borda = tuple(lerp(p_, q_, colado) for p_, q_ in zip(P["o_border"], P["o_teal"]))
        c.set_source_rgba(*borda, a)
        c.set_line_width(2.5 + 1.5 * colado)
        c.stroke()
        if colado < 1:
            ui(c, 32)
            utext(c, "Cole o código aqui", 92, 560, P["o_gray2"], a * (1 - colado))
            bx0, by0, bx1, by1 = BK_COLAR
            rrect(c, bx0, by0, bx1 - bx0, by1 - by0, (by1 - by0) / 2)
            c.set_source_rgba(*P["o_teal"], a * (1 - colado))
            c.set_line_width(3)
            c.stroke()
            ui(c, 30, True)
            utext(c, "Colar", (bx0 + bx1) / 2 + 18, by0 + 44, P["o_teal"], a * (1 - colado), align="c")
            c.save()
            c.translate(bx0 + 38, (by0 + by1) / 2)
            c.scale(1.3, 1.3)
            c.push_group()
            licon(c, "clipboard", 0, 0, "o_teal", 2.2)
            c.pop_group_to_source()
            c.paint_with_alpha(a * (1 - colado))
            c.restore()
        if colado > MIN_P:
            c.select_font_face("Consolas")
            c.set_font_size(28)
            linhas = [PIX_COD[i:i + 40] for i in range(0, len(PIX_COD), 40)]
            for i, ln in enumerate(linhas[:4]):
                utext(c, ln, 88, 448 + i * 46, P["o_slate"], a * colado)
            fl = 1 - prog(t, K["tap_colar"] + 0.1, K["tap_colar"] + 0.6)
            if fl < 1:
                rrect(c, x0 + 4, y0 + 4, x1 - x0 - 8, y1 - y0 - 8, 20)
                c.set_source_rgba(*P["o_teal"], 0.12 * fl * a)
                c.fill()
        # resumo: entra depois de colar
        rs = prog(t, K["tap_colar"] + 0.25, K["tap_colar"] + 0.65)
        if rs > MIN_P:
            x0, y0, x1, y1 = BK_RESUMO
            c.save()
            c.translate(0, (1 - out3(rs)) * 40)
            al = a * rs
            rrect(c, x0, y0, x1 - x0, y1 - y0, 24)
            c.set_source_rgba(1, 1, 1, al)
            c.fill_preserve()
            c.set_source_rgba(*_hex("#E2E8F0"), al)
            c.set_line_width(2)
            c.stroke()
            ui(c, 30)
            utext(c, "Para", 92, 770, P["o_gray"], al)
            ui(c, 36, True)
            utext(c, "Paróquia Santo Expedito", 92, 822, P["o_slate"], al)
            for yy in (860, 950):
                c.rectangle(92, yy, 616, 2)
                c.set_source_rgba(*_hex("#E2E8F0"), al)
                c.fill()
            ui(c, 30)
            utext(c, "Valor", 92, 918, P["o_gray"], al)
            ui(c, 42, True)
            utext(c, "R$ 5,00", 708, 920, P["o_slate"], al, align="r")
            ui(c, 30)
            utext(c, "Forma", 92, 1004, P["o_gray"], al)
            ui(c, 34, True)
            utext(c, "Pix", 708, 1006, P["o_teal"], al, align="r")
            c.restore()
        x0, y0, x1, y1 = BK_PAGAR
        rrect(c, x0, y0, x1 - x0, y1 - y0, (y1 - y0) / 2)
        g = cairo.LinearGradient(x0, 0, x1, 0)
        cor0 = tuple(lerp(p_, q_, colado) for p_, q_ in zip(P["o_border"], P["o_teal"]))
        cor1 = tuple(lerp(p_, q_, colado) for p_, q_ in zip(P["o_border"], P["o_teal2"]))
        g.add_color_stop_rgba(0, *cor0, a)
        g.add_color_stop_rgba(1, *cor1, a)
        c.set_source(g)
        c.fill()
        ui(c, 40, True)
        utext(c, "Pagar R$ 5,00", FCX, (y0 + y1) / 2 + 14, (1, 1, 1), a, align="c")
    if ok > MIN_P:
        c.save()
        c.rectangle(0, BK_TOPO, FW, FH - BK_TOPO)
        c.set_source_rgba(*_hex("#F3F5F9"), ok)
        c.fill()
        e = oback(prog(t, K["sucesso"], K["sucesso"] + 0.45), 1.7)
        cx_, cy_ = FCX, 700
        for i in range(18):  # pontinhos saindo do círculo
            ang = i / 18 * TAU + 0.3
            q = prog(t, K["sucesso"] + 0.15, K["sucesso"] + 0.9)
            if 0 < q < 1:
                rr = lerp(150, 290, out3(q))
                c.arc(cx_ + rr * math.cos(ang), cy_ + rr * math.sin(ang), 9 * (1 - q) + 2, 0, TAU)
                col(c, ("o_gold", "o_teal", "o_pink")[i % 3], 1 - q)
                c.fill()
        c.save()
        c.translate(cx_, cy_)
        c.scale(e, e)
        c.arc(0, 0, 140, 0, TAU)
        col(c, "o_ok", ok)
        c.fill()
        check_path(c, 0, 4, 150, prog(t, K["sucesso"] + 0.15, K["sucesso"] + 0.5), 20, (1, 1, 1), ok)
        c.restore()
        ui(c, 60, True)
        utext(c, "Pix enviado!", FCX, 960, P["o_slate"], ok, align="c")
        ui(c, 34)
        utext(c, "R$ 5,00 para", FCX, 1022, P["o_gray"], ok, align="c")
        ui(c, 38, True)
        utext(c, "Paróquia Santo Expedito", FCX, 1076, P["o_slate"], ok, align="c")
        x0, y0, x1, y1 = BK_PAGAR
        rrect(c, x0, y0, x1 - x0, y1 - y0, (y1 - y0) / 2)
        c.set_source_rgba(*P["o_teal"], ok)
        c.set_line_width(3)
        c.stroke()
        ui(c, 38, True)
        utext(c, "Ver comprovante", FCX, (y0 + y1) / 2 + 13, P["o_teal"], ok, align="c")
        c.restore()


# ── destaques, toques e o aviso de código copiado (por cima da tela)
def foco(c, r, a, rad, pad=8):
    x0, y0, x1, y1 = r[0] - pad, r[1] - pad, r[2] + pad, r[3] + pad
    for lw, aa in ((44, 0.08), (28, 0.14), (16, 0.24)):
        rrect(c, x0, y0, x1 - x0, y1 - y0, rad)
        col(c, "o_gold", a * aa)
        c.set_line_width(lw)
        c.stroke()
    rrect(c, x0, y0, x1 - x0, y1 - y0, rad)
    col(c, "o_gold", a)
    c.set_line_width(9)
    c.stroke()


def efeitos(c, t):
    for tr in TRACKS:
        a = out3(prog(t, tr["t_in"], tr["t_in"] + 0.2)) * (1 - prog(t, tr["t_out"] - 0.16, tr["t_out"]))
        if a <= MIN_P:
            continue
        keys = [k[:3] for k in tr["keys"]]
        r = keyed(t, keys)
        pad, rad = 8, tr["rad"]
        c.save()
        c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        c.rectangle(-50, -50, FW + 100, FH + 100)
        rrect(c, r[0] - pad, r[1] - pad, r[2] - r[0] + 2 * pad, r[3] - r[1] + 2 * pad, rad)
        c.set_source_rgba(0.02, 0.05, 0.16, 0.2 * a)
        c.fill()
        c.restore()
        foco(c, r, a, rad, pad)
        toques = [(tk, (lerp(q[0], q[2], 0.82 if q[2] - q[0] > 500 else 0.7), lerp(q[1], q[3], 0.58)), max(mv, 0.2))
                  for tk, q, mv, tap in tr["keys"]]
        fx_, fy_ = keyed(t, toques)
        vis = max((1 - abs(prog(t, tk - mv - 0.25, tk + 0.45) * 2 - 1)) ** 0.35 if tap else 0.0
                  for (tk, _, mv, tap) in tr["keys"])
        press = max(bump(prog(t, tk - 0.05, tk + 0.17)) for tk, _, _, tap in tr["keys"] if tap) \
            if any(k[3] for k in tr["keys"]) else 0.0
        for (tk, (qx, qy), _), (_, _, _, tap) in zip(toques, tr["keys"]):
            p = prog(t, tk - 0.02, tk + 0.55)
            if tap and 0 < p < 1:
                c.arc(qx, qy, lerp(30, 150, out3(p)), 0, TAU)
                col(c, "o_gold", 0.85 * (1 - p) * a)
                c.set_line_width(10 * (1 - p) + 2)
                c.stroke()
        va = a * min(1.0, vis * 1.2)
        if va > MIN_P:
            rd = 42 * (1 - 0.25 * press)
            c.arc(fx_, fy_, rd, 0, TAU)
            c.set_source_rgba(1, 1, 1, 0.6 * va)
            c.fill_preserve()
            c.set_source_rgba(*P["o_ink"], 0.55 * va)
            c.set_line_width(5)
            c.stroke()
    # QR do Pix: uma linha de leitura passa duas vezes quando ele é destacado
    p = prog(t, K["qr_hl"] + 0.1, K["qr_hl"] + 1.3)
    if 0 < p < 1:
        x0, y0, x1, y1 = PX_QR
        yy = lerp(y0 + 25, y1 - 25, 0.5 - 0.5 * math.cos(p * TAU * 2 * 0.5 * 2))
        c.rectangle(x0 + 10, yy - 3, x1 - x0 - 20, 6)
        col(c, "o_gold", 0.9 * math.sin(PI * p))
        c.fill()
    # aviso de código copiado: aparece embaixo e voa para o campo do app do banco ao colar
    q = prog(t, K["tap_copiar"] + 0.12, K["tap_copiar"] + 0.45)
    if q > MIN_P:
        v = io3(prog(t, K["tap_colar"] - 0.05, K["tap_colar"] + 0.25))
        if v < 1:
            cx_ = FCX
            cy_ = lerp(1590, 510, v)
            k = oback(q, 1.6) * lerp(1.0, 0.35, v)
            c.save()
            c.translate(cx_, cy_)
            c.scale(k, k)
            w, h = 560, 96
            c.push_group()
            shadow(c, -w / 2, -h / 2, w, h, h / 2, 16, 0.35, 8)
            rrect(c, -w / 2, -h / 2, w, h, h / 2)
            col(c, "o_slate")
            c.fill()
            c.save()
            c.translate(-w / 2 + 52, 0)
            c.scale(1.5, 1.5)
            icon(c, "copy", 0, 0, "white")
            c.restore()
            ui(c, 32, True)
            utext(c, "Código Pix copiado", -w / 2 + 96, 11, (1, 1, 1))
            c.pop_group_to_source()
            c.paint_with_alpha(min(1.0, q * 2) * (1 - v))
            c.restore()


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
            g.add_color_stop_rgba(0.5, 1, 1, 1, 0.24)
            g.add_color_stop_rgba(1, 1, 1, 1, 0)
            c.set_source(g)
            c.paint()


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
        col(c, "o_metal2")
        c.fill()
    rrect(c, x0, y0, w0, h0, R)
    g = cairo.LinearGradient(x0, y0, x0 + w0, y0 + h0)
    g.add_color_stop_rgb(0, *P["o_metal"])
    g.add_color_stop_rgb(0.5, *P["o_metal2"])
    g.add_color_stop_rgb(1, *P["o_metal"])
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


# ───────────────────────────── igreja ─────────────────────────────
def arco_ogival(c, cx, by, hw, hh):
    c.move_to(cx - hw, by)
    c.line_to(cx - hw, by - hh * 0.5)
    c.curve_to(cx - hw, by - hh * 0.82, cx - hw * 0.42, by - hh * 0.96, cx, by - hh)
    c.curve_to(cx + hw * 0.42, by - hh * 0.96, cx + hw, by - hh * 0.82, cx + hw, by - hh * 0.5)
    c.line_to(cx + hw, by)
    c.close_path()


def janela(c, cx, top, w, h):
    """Vitral em arco ogival, com caixilhos e uma rosácea."""
    by = top + h
    arco_ogival(c, cx, by, w / 2, h)
    g = cairo.LinearGradient(0, top, 0, by)
    g.add_color_stop_rgba(0, *_hex("#F6D48E"), 0.85)
    g.add_color_stop_rgba(0.5, *_hex("#E9A9A6"), 0.7)
    g.add_color_stop_rgba(1, *_hex("#A6BCE6"), 0.75)
    c.set_source(g)
    c.fill_preserve()
    c.set_source_rgba(*P["o_stone2"], 0.9)
    c.set_line_width(5)
    c.stroke()
    c.set_source_rgba(1, 1, 1, 0.65)
    c.set_line_width(2.4)
    c.move_to(cx, top + h * 0.32)
    c.line_to(cx, by)
    c.stroke()
    c.move_to(cx - w / 2, top + h * 0.62)
    c.line_to(cx + w / 2, top + h * 0.62)
    c.stroke()
    c.arc(cx, top + h * 0.22, w * 0.16, 0, TAU)
    c.stroke()


def igreja16(c, t):
    """A igreja nas coordenadas do 16:9 (no vertical, W e H do módulo voltam a 1920x1080 enquanto ela é desenhada)."""
    global W, H
    w0, h0 = W, H
    W, H = 1920, 1080
    try:
        igreja(c, t)
    finally:
        W, H = w0, h0


def igreja(c, t):
    """A nave (coordenadas do vídeo): arcos, vitrais, altar, corredor e bancos; na frente, o encosto do banco com a
    placa do QR Code."""
    g = cairo.LinearGradient(0, -100, 0, HZ)
    g.add_color_stop_rgb(0, *P["o_wall"])
    g.add_color_stop_rgb(1, *P["o_wall2"])
    c.rectangle(-500, -400, W + 1000, HZ + 400)
    c.set_source(g)
    c.fill()
    g = cairo.LinearGradient(0, HZ, 0, TRILHO + 200)
    g.add_color_stop_rgb(0, *P["o_chao"])
    g.add_color_stop_rgb(1, *P["o_chao2"])
    c.rectangle(-500, HZ, W + 1000, TRILHO - HZ + 700)
    c.set_source(g)
    c.fill()
    # abside e vitrais
    glow(c, VPX, 330, 560, "white", 0.55 + 0.05 * math.sin(t * 1.3))
    arco_ogival(c, VPX, HZ, 270, 450)
    c.set_source_rgba(*_hex("#F4E5C9"), 0.9)
    c.fill_preserve()
    c.set_source_rgba(*P["o_stone2"], 0.7)
    c.set_line_width(8)
    c.stroke()
    janela(c, VPX, 120, 140, 250)
    for sx in (-1, 1):
        janela(c, VPX + sx * 420, 170, 100, 230)
        arco_ogival(c, VPX + sx * 420, HZ + 10, 150, 420)
        c.set_source_rgba(*P["o_stone2"], 0.45)
        c.set_line_width(6)
        c.stroke()
    # altar: degraus, mesa, cruz e velas
    for w_, y_ in ((330, HZ - 8), (270, HZ - 22), (220, HZ - 36)):
        c.rectangle(VPX - w_ / 2, y_, w_, 14)
        col(c, "o_stone")
        c.fill()
        c.rectangle(VPX - w_ / 2, y_ + 12, w_, 2)
        col(c, "o_stone2", 0.6)
        c.fill()
    c.rectangle(VPX - 82, HZ - 84, 164, 48)
    c.set_source_rgb(*_hex("#FBF8F1"))
    c.fill()
    c.rectangle(VPX - 82, HZ - 76, 164, 6)
    col(c, "o_gold", 0.9)
    c.fill()
    col(c, "o_gold")
    c.rectangle(VPX - 5, HZ - 214, 10, 122)
    c.rectangle(VPX - 32, HZ - 188, 64, 10)
    c.fill()
    for sx in (-1, 1):
        c.rectangle(VPX + sx * 62 - 3, HZ - 120, 6, 36)
        c.set_source_rgb(*_hex("#FFFDF7"))
        c.fill()
        fl = 1 + 0.12 * math.sin(t * 9 + sx)
        c.save()
        c.translate(VPX + sx * 62, HZ - 128)
        c.scale(1, 1.5 * fl)
        c.arc(0, 0, 5, 0, TAU)
        c.restore()
        col(c, "o_gold")
        c.fill()
    # corredor
    c.move_to(VPX - 22, HZ + 4)
    c.line_to(VPX + 22, HZ + 4)
    c.line_to(VPX + 270, TRILHO + 60)
    c.line_to(VPX - 270, TRILHO + 60)
    c.close_path()
    g = cairo.LinearGradient(0, HZ, 0, TRILHO)
    g.add_color_stop_rgb(0, *P["o_carpet"])
    g.add_color_stop_rgb(1, *P["o_carpet2"])
    c.set_source(g)
    c.fill()
    # bancos, do fundo para a frente
    for z in (0.05, 0.14, 0.25, 0.38, 0.53, 0.7, 0.88):
        yb = HZ + 6 + (TRILHO + 40 - HZ) * z
        h = 9 + 64 * z
        a = 26 + 244 * z
        L = 260 + 1500 * z
        cor = tuple(lerp(p_, q_, z) for p_, q_ in zip(P["o_pewfar"], P["o_pew"]))
        for sgn in (-1, 1):
            x_in, x_out = VPX + sgn * a, VPX + sgn * (a + L)
            x0, x1 = min(x_in, x_out), max(x_in, x_out)
            c.rectangle(x0, yb, x1 - x0, h * 0.4)
            c.set_source_rgba(0.3, 0.18, 0.08, 0.22 * (0.4 + 0.6 * z))
            c.fill()
            rrect(c, x0, yb - h, x1 - x0, h, 3 + 5 * z)
            c.set_source_rgb(*cor)
            c.fill()
            c.rectangle(x0, yb - h, x1 - x0, max(2, h * 0.16))
            c.set_source_rgba(0.25, 0.14, 0.06, 0.35)
            c.fill()
    # raios de luz dos vitrais
    for k, (x0, dx, al) in enumerate(((VPX - 420, -380, 0.14), (VPX + 420, 380, 0.14), (VPX, 0, 0.1))):
        sw = 16 * math.sin(t * 0.5 + k * 1.7)
        c.move_to(x0 - 40, 300)
        c.line_to(x0 + 40, 300)
        c.line_to(x0 + dx + 170 + sw, TRILHO)
        c.line_to(x0 + dx - 170 + sw, TRILHO)
        c.close_path()
        g = cairo.LinearGradient(0, 300, 0, TRILHO)
        g.add_color_stop_rgba(0, 1, 1, 1, al)
        g.add_color_stop_rgba(1, 1, 1, 1, 0)
        c.set_source(g)
        c.fill()
    # poeira na luz
    rng = random.Random(3)
    for i in range(46):
        px0, py0 = rng.uniform(80, W - 80), rng.uniform(120, TRILHO - 40)
        sp, ph = rng.uniform(4, 11), rng.uniform(0, TAU)
        px = px0 + 18 * math.sin(t * 0.3 + ph)
        py = py0 - (t * sp) % 160 + 80
        c.arc(px, py, rng.uniform(1.4, 3.0), 0, TAU)
        c.set_source_rgba(1, 1, 1, 0.35 * (0.5 + 0.5 * math.sin(t * 1.7 + ph)))
        c.fill()
    # arco da frente (moldura da cena)
    c.save()
    arco_ogival(c, VPX, TRILHO + 300, 830, 1240)
    arco_ogival(c, VPX, TRILHO + 300, 760, 1150)
    c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
    g = cairo.LinearGradient(0, 0, W, 0)
    g.add_color_stop_rgb(0, *P["o_stone"])
    g.add_color_stop_rgb(0.5, *_hex("#F3E8D3"))
    g.add_color_stop_rgb(1, *P["o_stone"])
    c.set_source(g)
    c.fill()
    c.restore()
    for sx in (-1, 1):
        c.rectangle(VPX + sx * 795 - 36, -50, 72, TRILHO + 100)
        col(c, "o_stone")
        c.fill()
        c.rectangle(VPX + sx * 795 - 36 + (52 if sx < 0 else 0), -50, 20, TRILHO + 100)
        col(c, "o_stone2", 0.35)
        c.fill()
    # encosto do banco da frente
    g = cairo.LinearGradient(0, TRILHO, 0, H + 40)
    g.add_color_stop_rgb(0, *P["o_wood"])
    g.add_color_stop_rgb(1, *P["o_wood2"])
    c.rectangle(-500, TRILHO + 8, W + 1000, H + 400)
    c.set_source(g)
    c.fill()
    rng = random.Random(9)
    for i in range(14):    # veios da madeira
        y0 = TRILHO + 40 + i * 22 + rng.uniform(-6, 6)
        c.move_to(-60, y0)
        for xx in range(0, W + 200, 160):
            c.line_to(xx, y0 + 5 * math.sin(xx * 0.004 + i))
        c.set_source_rgba(0.2, 0.1, 0.04, 0.10)
        c.set_line_width(rng.uniform(1.5, 3))
        c.stroke()
    c.rectangle(-500, TRILHO + 150, W + 1000, 4)
    c.set_source_rgba(0.15, 0.08, 0.03, 0.3)
    c.fill()
    c.rectangle(-500, TRILHO + 154, W + 1000, 3)
    c.set_source_rgba(1, 0.85, 0.65, 0.12)
    c.fill()
    g = cairo.LinearGradient(0, TRILHO + 20, 0, TRILHO + 60)
    g.add_color_stop_rgba(0, 0, 0, 0, 0.35)
    g.add_color_stop_rgba(1, 0, 0, 0, 0)
    c.rectangle(-500, TRILHO + 20, W + 1000, 40)
    c.set_source(g)
    c.fill()
    rrect(c, -500, TRILHO - 18, W + 1000, 42, 18)
    g = cairo.LinearGradient(0, TRILHO - 18, 0, TRILHO + 24)
    g.add_color_stop_rgb(0, *P["o_rail"])
    g.add_color_stop_rgb(1, *P["o_rail2"])
    c.set_source(g)
    c.fill()
    c.rectangle(-500, TRILHO - 13, W + 1000, 3)
    c.set_source_rgba(1, 0.86, 0.66, 0.45)
    c.fill()
    placa(c, t)


def placa(c, t):
    """Placa de acrílico com o QR Code da paróquia, em pé sobre o encosto do banco."""
    x0, y0, x1, y1 = PLACA
    cx_ = (x0 + x1) / 2
    p = prog(t, K["placa"], K["placa"] + 1.0)
    if 0 < p < 1:   # o QR Code é mencionado: um anel dourado pulsa em volta da placa
        for j in range(2):
            q = prog(p, j * 0.25, j * 0.25 + 0.75)
            if 0 < q < 1:
                g_ = 30 * out3(q)
                rrect(c, x0 - 10 - g_, y0 - 10 - g_, x1 - x0 + 20 + 2 * g_, y1 - y0 + 20 + 2 * g_, 26 + g_)
                col(c, "o_gold", 0.8 * (1 - q))
                c.set_line_width(6)
                c.stroke()
    shadow(c, x0, y0, x1 - x0, y1 - y0, 18, 18, 0.35, 12)
    # base de acrílico
    c.move_to(cx_ - 70, y1 - 4)
    c.line_to(cx_ + 70, y1 - 4)
    c.line_to(cx_ + 86, TRILHO - 14)
    c.line_to(cx_ - 86, TRILHO - 14)
    c.close_path()
    c.set_source_rgba(0.92, 0.95, 1.0, 0.75)
    c.fill()
    rrect(c, x0, y0, x1 - x0, y1 - y0, 18)
    c.set_source_rgb(1, 1, 1)
    c.fill_preserve()
    col(c, "o_lline")
    c.set_line_width(2)
    c.stroke()
    rrect(c, x0 + 26, y0, x1 - x0 - 52, 7, 3.5)
    col(c, "o_gold")
    c.fill()
    sc = 196 / LW
    c.save()
    c.translate(cx_ - LW * sc / 2, y0 + 22)
    c.scale(sc / LK, sc / LK)
    c.set_source_surface(LOGO_ALL, 0, 0)
    c.get_source().set_filter(cairo.FILTER_GOOD)
    c.paint()
    c.restore()
    font(c, 19, bold=True)
    text(c, "Contribua pelo celular", cx_, y0 + 104, "o_ink", align="c")
    n = len(QR)
    qx0, qy0, qx1, _ = QR_V
    u = (qx1 - qx0) / n
    c.set_source_rgb(*_hex("#0A1238"))
    for j in range(n):
        for i in range(n):
            if QR[j][i]:
                c.rectangle(qx0 + i * u, qy0 + j * u, u + 0.3, u + 0.3)
    c.fill()
    font(c, 14)
    text(c, "Aponte a câmera do celular", cx_, y1 - 18, "o_sub", align="c")


# ───────────────────────────── grafismos ─────────────────────────────
def fundo_claro(c, t):
    c.set_source(GRAD_L)
    c.paint()
    gx, gy = (W * 0.78, 300) if VERT else (1500, 300)
    glow(c, gx + 70 * math.sin(t * 0.21), gy + 50 * math.cos(t * 0.17), 860, "o_gold", 0.16)
    gx, gy = (160, H * 0.8) if VERT else (240, 960)
    glow(c, gx + 60 * math.cos(t * 0.19), gy + 40 * math.sin(t * 0.23), 700, "o_navy2", 0.10)
    off = (t * 14) % cv.DOT_SP
    c.set_source_surface(DOTS_L, -cv.DOT_SP + off, -cv.DOT_SP + off * 0.5)
    c.mask(DOT_MASK)


def fundo_navy(c, t, pose):
    c.set_source(GRAD_N)
    c.paint()
    glow(c, 300 + 60 * math.cos(t * 0.19), 950 + 40 * math.sin(t * 0.23), 700, "white" if LARANJA else "o_blue",
         0.08 if LARANJA else 0.14)
    rgb_ = keyed(t, GLOWS)
    g = cairo.RadialGradient(pose[0], pose[1] - 40, 0, pose[0], pose[1] - 40, 760)
    g.add_color_stop_rgba(0, *rgb_, 0.26)
    g.add_color_stop_rgba(1, *rgb_, 0)
    c.set_source(g)
    c.paint()
    off = (t * 14) % cv.DOT_SP
    c.set_source_surface(DOTS_N, -cv.DOT_SP + off, -cv.DOT_SP + off * 0.5)
    c.mask(DOT_MASK)


def aneis(c, t, pose, rgb_, al):
    """Arcos girando atrás do celular, na cor do assunto; somem na direção da coluna de texto."""
    x, y, s, _ = pose
    if al <= MIN_P:
        return
    base = 600 * s / 0.52
    d = -1 if x > W / 2 else 1
    for k, (rr, sp, seg, lw) in enumerate(((1.0, 0.16, 2.2, 3.0), (1.13, -0.11, 1.4, 2.0), (1.27, 0.08, 0.9, 1.4))):
        if VERT:   # somem para cima, na direção do texto
            g = cairo.LinearGradient(0, y - base * 0.62, 0, y - base * 0.98)
        else:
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
    if name in ("n1", "n2", "n3"):
        font(c, 16, bold=True)
        text(c, name[1], x, y + 6, color, align="c")
        return
    if name not in ("qr", "church", "hand", "user", "coin", "copy", "paste", "id", "form", "shield"):
        icon_base(c, name, x, y, color)
        return
    c.save()
    c.translate(x, y)
    c.set_line_width(2.4)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    col(c, color)
    if name == "qr":
        for xx, yy in ((-9, -9), (2, -9), (-9, 2)):
            rrect(c, xx, yy, 7, 7, 1)
            c.stroke()
        for xx, yy in ((3, 3), (7, 7), (3, 7), (7, 3)):
            c.rectangle(xx - 0.6, yy - 0.6, 2.6, 2.6)
            c.fill()
    elif name == "church":
        stroke_poly(c, [(-8, 9), (-8, -1), (0, -7), (8, -1), (8, 9), (-8, 9)], color, 2.2)
        stroke_poly(c, [(0, -7), (0, -11)], color, 2.0)
        stroke_poly(c, [(-2.2, -9.6), (2.2, -9.6)], color, 2.0)
        stroke_poly(c, [(-2.5, 9), (-2.5, 4), (2.5, 4), (2.5, 9)], color, 2.0)
    elif name == "hand":   # mão com um coração (contribuir)
        c.move_to(0, 1)
        c.curve_to(-6, -3, -5, -9, -1.5, -8)
        c.curve_to(-0.6, -7.8, 0, -7, 0, -6)
        c.curve_to(0, -7, 0.6, -7.8, 1.5, -8)
        c.curve_to(5, -9, 6, -3, 0, 1)
        c.close_path()
        c.fill()
        stroke_poly(c, [(-10, 4), (-5, 4), (0, 8), (6, 6), (10, 3)], color, 2.2)
        stroke_poly(c, [(-10, 9), (3, 10), (10, 6)], color, 2.2)
    elif name == "user":
        c.arc(0, -4.5, 4.2, 0, TAU)
        c.stroke()
        c.arc(0, 9.5, 8, PI * 1.08, PI * 1.92)
        c.stroke()
    elif name == "coin":
        c.arc(0, 0, 9, 0, TAU)
        c.stroke()
        font(c, 12, bold=True)
        text(c, "$", 0, 4.5, color, align="c")
    elif name == "copy":
        rrect(c, -8, -4, 12, 13, 2.5)
        c.stroke()
        stroke_poly(c, [(-4, -4), (-4, -9), (9, -9), (9, 4), (4, 4)], color, 2.2)
    elif name == "paste":
        rrect(c, -7, -7, 14, 17, 2.5)
        c.stroke()
        stroke_poly(c, [(-3, -9.5), (3, -9.5)], color, 2.8)
        stroke_poly(c, [(-3, 1), (3, 1)], color, 2.0)
        stroke_poly(c, [(-3, 5), (2, 5)], color, 2.0)
    elif name == "id":
        rrect(c, -10, -7, 20, 14, 2.5)
        c.stroke()
        c.arc(-4, -1, 2.5, 0, TAU)
        c.stroke()
        stroke_poly(c, [(-8, 5), (0, 5)], color, 2.0)
        stroke_poly(c, [(3, -2), (7, -2)], color, 2.0)
        stroke_poly(c, [(3, 2), (7, 2)], color, 2.0)
    elif name == "form":
        rrect(c, -7, -9, 14, 18, 2.5)
        c.stroke()
        for yy in (-3, 1, 5):
            stroke_poly(c, [(-3, yy), (3, yy)], color, 2.0)
    elif name == "shield":
        stroke_poly(c, [(0, -10), (8, -6), (7, 3), (0, 9), (-7, 3), (-8, -6), (0, -10)], color, 2.2)
        stroke_poly(c, [(-3.5, -0.5), (-1, 2.5), (4, -3)], color, 2.2)
    c.restore()


def chip(c, x, y, label, ic, icol, t, t0, size=29, src=None, light=False, h=72):
    """Etiqueta com ícone em círculo colorido; (x, y) é a ponta esquerda, no meio da altura. Com src (um ponto do
    vídeo: o elemento destacado), ela sai pequena de lá e voa num arco até o lugar dela."""
    dur = 0.55 if src else 0.42
    p = prog(t, t0, t0 + dur)
    if p <= MIN_P:
        return
    logo = label.endswith(CRESOL_TAG)          # "...{cresol}": a logo da Cresol depois do texto
    if logo:
        label = label[:-len(CRESOL_TAG)]
    font(c, size, bold=True)
    w = adv(c, label) + h + 34
    if logo:
        w += cresol_tag_w(h, light) + 20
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
    col(c, "white" if light else "o_card")
    c.fill_preserve()
    col(c, "o_lline" if light else "o_line")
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
    text(c, label, h + 2, size * 0.36, "o_ink" if light else "o_text")
    if logo:
        font(c, size, bold=True)
        cresol_tag(c, h + 2 + adv(c, label) + 20, h, t, light)
    c.pop_group_to_source()
    c.paint_with_alpha(alpha)
    c.restore()


CRESOL_TAG = "{cresol}"


def cresol_tag_w(h, light=False):
    lh = (h - 20) * (0.62 if light else 0.58)
    return crl.LARG_H * lh + (6 if light else 30)


def cresol_tag(c, x, h, t, light=False):
    """A logo da Cresol dentro da etiqueta, a partir de x (no meio da altura): num cartãozinho branco nas etiquetas
    escuras, direto na etiqueta branca. Pulsa de leve quando a voz diz "Cresol"."""
    th = h - 20
    lh = th * (0.62 if light else 0.58)
    tw = cresol_tag_w(h, light)
    pu = 1 + 0.08 * bump(prog(t, K["cresol"], K["cresol"] + 0.5)) if "cresol" in K else 1.0
    c.save()
    c.translate(x + tw / 2, 0)
    c.scale(pu, pu)
    if not light:
        rrect(c, -tw / 2, -th / 2, tw, th, th / 2)
        c.set_source_rgb(1, 1, 1)
        c.fill()
    crl.horizontal(c, -crl.LARG_H * lh / 2, -lh / 2, lh, "cor")
    c.restore()


def parceria(c, cx, y, t, t0, size=30, lh=54, x0=None, escuro=False):
    """"Em parceria com" + a logo da Cresol (em cores, no fundo claro), centrado em cx (ou a partir de x0); y = linha
    de base do texto."""
    p = prog(t, t0, t0 + 0.5)
    if p <= MIN_P or not CRESOL:
        return
    font(c, size)
    wt = adv(c, "Em parceria com")
    wl = crl.LARG_H * lh
    x = cx - (wt + 20 + wl) / 2 if x0 is None else x0
    c.save()
    c.translate(0, 16 * (1 - out3(p)))
    c.push_group()
    text(c, "Em parceria com", x, y, "m_clara" if escuro else "o_sub")      # escuro: sobre o laranja, logo branca
    crl.horizontal(c, x + wt + 20, y - size * 0.36 - lh / 2, lh, "branco" if escuro else "cor")
    c.pop_group_to_source()
    c.paint_with_alpha(min(1.0, p * 2))
    c.restore()


_SRC = {}   # de onde cada etiqueta sai (calculado uma vez por processo)


def chip_src(r, tc):
    if r is None:
        return None
    if r[0] == "v":
        return igreja_v(r[1], r[2])
    key = (tuple(r), round(tc, 3))
    if key not in _SRC:
        _SRC[key] = flat_to_video(phone_pose(tc), (r[0] + r[2]) / 2, (r[1] + r[3]) / 2)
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
        light = s.get("light", False)
        tx = TX_L if s["side"] == "L" else TX_R
        n = len(s["chips"])
        slot, size = 88, 76
        block = 49 + 34 + size * 2.2 + 46 + n * slot
        top = (H - block) / 2 + 10
        if VERT:   # em cima do celular, sempre à esquerda; os passos do cadastro numa linha própria
            tx, slot, size, top = 80, 72, 64, 150    # 5 linhas de etiquetas terminam em ~780; o celular em 808
        c.push_group()
        if light:  # véu claro atrás do texto, por cima da igreja
            if VERT:
                g = cairo.LinearGradient(0, 0, 0, 900)
                c.rectangle(0, 0, W, 900)
            else:
                g = cairo.LinearGradient(0, 0, 1000, 0)
                c.rectangle(0, 0, 1000, H)
            g.add_color_stop_rgba(0, 1, 0.99, 0.97, 0.9)
            g.add_color_stop_rgba(0.6, 1, 0.99, 0.97, 0.72)
            g.add_color_stop_rgba(1, 1, 0.99, 0.97, 0)
            c.set_source(g)
            c.paint_with_alpha(out3(prog(t, t0, t0 + 0.4)))
        c.translate((-60 if s["side"] == "L" else 60) * prog(t, t1 - 0.25, t1), 0)
        g_ = ("m_cresolg", "m_cresolg2") if LARANJA else s["g"]
        pill(c, tx, top, s["tag"], g_[0], g_[1], t, t0, size=24)
        head_lines(c, s["head"], tx, top + 49 + 34 + size * 0.8, size, size * 1.18, "o_ink" if light else "white", t,
                   t0 + 0.1)
        y = top + 49 + 34 + size * 2.2 + 46 + 36
        sub_k = s["sub"][0] if ("sub" in s and VERT) else 99
        for k, (tc, ic, label, icol, r) in enumerate(s["chips"]):
            chip(c, tx, y + (k + (k > sub_k)) * slot, label, ic, icol, t, tc, src=chip_src(r, tc), light=light or LARANJA)
        if "sub" in s:   # etiquetas menores na linha de uma das etiquetas (os três passos do cadastro)
            k, subs = s["sub"]
            font(c, 29, bold=True)
            xs = tx + adv(c, s["chips"][k][2]) + 106 + 22
            ys = y + k * slot
            if VERT:     # na linha de baixo, um pouco para dentro
                xs, ys = tx + 40, y + (k + 1) * slot - 6
            for tc, ic, label in subs:
                chip(c, xs, ys, label, ic, "o_navy2", t, tc, size=22, h=54, light=LARANJA)
                font(c, 22, bold=True)
                xs += adv(c, label) + 54 + 34 + 12
        c.pop_group_to_source()
        c.paint_with_alpha(a)


def fiel_logo(c, x, y, s, cross=1.0, word=1.0, a=1.0, branco=False):
    """Logo do Fiel Online (423x129) em (x, y): o nome aparece da esquerda e a cruz cai no lugar."""
    c.save()
    c.translate(x, y)
    c.scale(s, s)

    def pn(surf, alpha):
        c.save()
        c.scale(1 / LK, 1 / LK)
        if branco:   # sobre o laranja: o logo inteiro em branco, com ele mesmo de máscara
            c.set_source_rgba(1, 1, 1, clamp(alpha * a))
            c.mask_surface(surf, 0, 0)
        else:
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
        c.translate(CRUZ[0], CRUZ[1] - 80 * (1 - min(cross, 1.0)))
        c.scale(cross, cross)
        c.rotate(-0.4 * (1 - min(cross, 1.0)))
        c.translate(-CRUZ[0], -CRUZ[1])
        pn(LOGO_O, min(1.0, cross * 1.4))
        c.restore()
    c.restore()


def logo_brilho(c, x, y, s, p):
    if p <= 0 or p >= 1:
        return
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    sx = lerp(-80, LW + 80, p)
    g = cairo.LinearGradient(sx - 40, 0, sx + 40, 50)
    g.add_color_stop_rgba(0, 1, 1, 1, 0)
    g.add_color_stop_rgba(0.5, 1, 1, 1, 0.55)
    g.add_color_stop_rgba(1, 1, 1, 1, 0)
    c.set_source(g)
    c.scale(1 / LK, 1 / LK)
    c.mask_surface(LOGO_ALL, 0, 0)
    c.restore()


CL_S, CL_TOPO = 1.25, 128           # logo vertical da Cúria na abertura (escala e topo)
CL_FIM_S, CL_FIM_TOPO = 1.08, 150   # e no encerramento
INTRO_DY = 0                        # a abertura do Fiel Online desce no vertical (fica no meio da tela)
if VERT:
    CL_TOPO, CL_FIM_TOPO, INTRO_DY = 600, 620, 430


def apresenta(c, t, a=1.0, dy=0.0):
    """"apresenta", embaixo da logo da Cúria, com dois traços dourados."""
    p = prog(t, K["apresenta"], K["apresenta"] + 0.45)
    if p <= MIN_P or a <= MIN_P:
        return
    _, h = cm.GEO["tamanho"]
    y = CL_TOPO + h * CL_S + 80 + dy + 14 * (1 - out3(p))
    al = out3(p) * a
    font(c, 40)
    tr = 9
    w = cv.twidth(c, "apresenta", tr)
    text(c, "apresenta", W / 2, y, "o_sub", al, align="c", track=tr)
    L = 70 * out3(p)
    for sg in (-1, 1):
        x0 = W / 2 + sg * (w / 2 + 28)
        c.move_to(x0, y - 13)
        c.line_to(x0 + sg * L, y - 13)
        col(c, "o_gold", al)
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
        glow(c, x + CL_S * cxl, y + CL_S * cyl, 560, "o_gold", 0.16 * gl)
    if v <= 0:
        m = dict(redemoinho=K["c_redemoinho"], figuras=K["c_figuras"], toque=K["c_toque"], onda=K["c_onda"],
                 sub=K["c_sub"])
        cm.abertura(c, t, m, x, y, CL_S)
        cm.particulas(c, t, W / 2, y + CL_S * h * 0.45, 360, K["c_toque"] + 0.2)
        apresenta(c, t)
        return
    # voo até o selo: a logo vertical diminui e some enquanto o selo aparece no canto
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
        glow(c, x + s * cxl, y + s * cyl, 560, "o_gold", 0.16 * gl)
    cm.ondas(c, t, pousa, x + s * cxl, y + s * cyl, s)
    cm.particulas(c, t, W / 2, y1 + h * CL_FIM_S * 0.45, 380, pousa, seed=9)
    cm.logo_v(c, x, y, s, a=min(1.0, 0.45 + 3 * v))
    cm.clarao(c, t, pousa - 0.05, x + s * cxl, y + s * cyl, s * 0.55)
    cm.brilho_logo(c, x, y, s, prog(t, DUR - 1.45, DUR - 0.6))
    # bordão: "Missão de servir a Igreja", com "servir a Igreja" em dourado
    wf = FIM["fala"]["palavras"]
    yb = y1 + h * CL_FIM_S + 98
    it = [(s_, FIM["M"] + wf[2 + k]["ini"], cor, True) for k, (s_, cor) in enumerate(
        [("Missão", "o_ink"), ("de", "o_ink"), ("servir", "o_gold2"), ("a", "o_gold2"), ("Igreja", "o_gold2")])]
    synced_words(c, it, W / 2, yb, 62, t)
    q = prog(t, FIM["M"] + wf[-1]["ini"] + 0.15, FIM["M"] + wf[-1]["ini"] + 0.75)
    if q > MIN_P:  # traço dourado embaixo do bordão
        L = 300 * out3(q)
        c.move_to(W / 2 - L, yb + 34)
        c.line_to(W / 2 + L, yb + 34)
        col(c, "o_gold", 0.9)
        c.set_line_width(4)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.stroke()


def intro(c, t):
    """Abertura: "Cúria Online apresenta", o logo do Fiel Online se monta e a frase entra com a fala."""
    fundo_claro(c, t)
    t0 = K["fiel_in"] - 0.25
    if LARANJA and t >= t0:   # o laranja se abre em círculo a partir do meio do logo do Fiel Online
        c.save()
        c.arc(*lar_centro(), max(1.0, math.hypot(W, H) * 1.05 * io3(prog(t, t0, t0 + LAR_D))), 0, TAU)
        c.clip()
        fundo_navy(c, t, (W / 2, H * 0.6, 0.5, 0.0))
        c.restore()
    curia_abertura(c, t)
    f0 = K["fiel_in"]
    s = 2.0 if not VERT else 1.9
    c.save()
    c.translate(0, INTRO_DY)
    lx, ly = W / 2 - LW * s / 2, 250
    if t >= f0:
        fiel_logo(c, lx, ly, s, oback(prog(t, f0, f0 + 0.55), 2.0), out3(prog(t, f0 + 0.15, f0 + 0.8)),
                  branco=LARANJA)
        logo_brilho(c, lx, ly, s, prog(t, f0 + 0.75, f0 + 1.45))
    w_ = FALAS[0]["palavras"]
    it = [(s_, M[0] + w_[k]["ini"], TX_INK, True) for k, s_ in enumerate(
        ["Contribuir", "com", "a", "sua", "paróquia"])]
    synced_words(c, it, W / 2, 640, 58, t)
    it = [(s_, M[0] + w_[5 + k]["ini"], TX_SUB, False) for k, s_ in enumerate(
        ["ficou", "muito", "mais", "fácil"])]
    synced_words(c, it, W / 2, 716, 44, t)
    # o celular e o QR Code aparecem como dois ícones grandes
    for k, (ic, cc, x) in enumerate((("qr", "m_cresolg" if LARANJA else "o_gold", W / 2 - 70), ("phone", "o_navy2", W / 2 + 70))):
        q = prog(t, M[0] + w_[7 + k]["ini"], M[0] + w_[7 + k]["ini"] + 0.45)
        if q > MIN_P:
            e = oback(q, 1.8)
            c.save()
            c.translate(x, 850)
            c.scale(e, e)
            c.arc(0, 0, 50, 0, TAU)
            col(c, cc)
            c.fill()
            c.scale(2.2, 2.2)
            icon(c, ic, 0, 0)
            c.restore()
    parceria(c, W / 2, 1000, t, f0 + 0.9, escuro=LARANJA)       # "Em parceria com" + Cresol, embaixo, enquanto a frase entra
    c.restore()


def fundo(c, t, pose):
    if t < K["tilt"]:
        intro(c, t)
        return
    if t < K["sw1"]:
        e = io3(prog(t, K["tilt"], K["tilt"] + 0.8))
        if e < 1:
            c.save()
            c.translate(0, -H * e)
            intro(c, t)
            c.restore()
        c.save()
        c.translate(0, H * (1 - e))
        if VERT:
            c.scale(CH_S, CH_S)
            c.translate(-CH_X0, 0)
        igreja16(c, t)
        c.restore()
        return
    if t < K["sw2"]:
        fundo_navy(c, t, pose)
        aneis(c, t, pose, keyed(t, GLOWS), 0.42)
        return
    if LARANJA:   # o encerramento do Fiel Online também no laranja; o claro volta em círculo da logo da Cúria
        t1 = K["fim"]
        fundo_navy(c, t, pose)
        aneis(c, t, pose, CREME, 0.42 * (1 - prog(t, t1, t1 + 0.45)))
        if t >= t1:
            c.save()
            c.arc(*fim_centro(), max(1.0, math.hypot(W, H) * 1.05 * io3(prog(t, t1, t1 + LAR_D))), 0, TAU)
            c.clip()
            fundo_claro(c, t)
            c.restore()
        return
    fundo_claro(c, t)
    aneis(c, t, pose, P["o_gold"], 0.5 * (1 - prog(t, K["fim"], K["fim"] + 0.45)))


RECAP = [("escaneie", "qr", "Escaneie", "o_gold"), ("escolha", "heart", "Escolha", "o_pink"),
         ("contribua", "hand", "Contribua", "o_green")]
COL_X = W / 2 if VERT else 600


def outro(c, t):
    if t < K["sw2"]:
        return
    sai = prog(t, K["fim"], K["fim"] + 0.35)   # sai para o encerramento da marca
    if sai >= 1:
        return
    c.push_group()
    # vertical: o bloco sobe 50 px para a parceria caber em cima do celular (topo em ~808)
    c.translate(-90 * io3(sai), -50 if (VERT and CRESOL) else 0)
    t0 = K["sw2"]
    s = 1.25
    lx, ly = COL_X - LW * s / 2, 190
    fiel_logo(c, lx, ly, s, oback(prog(t, t0 + 0.05, t0 + 0.5), 1.8), out3(prog(t, t0 + 0.05, t0 + 0.55)),
              branco=LARANJA)
    logo_brilho(c, lx, ly, s, prog(t, WT(10, "fiel") - 0.1, WT(10, "fiel") + 0.7))
    w_ = FALAS[9]["palavras"]
    it = [(s_, M[9] + w_[k]["ini"], TX_INK, True) for k, s_ in enumerate(["Escaneie,", "escolha", "e", "contribua"])]
    synced_words(c, it, COL_X, 500, 60, t)
    it = [(s_, M[9] + w_[4 + k]["ini"], TX_SUB, False) for k, s_ in enumerate(["com", "o", "Fiel", "Online"])]
    synced_words(c, it, COL_X, 570, 42, t)
    font(c, 29, bold=True)
    ws = [adv(c, lab) + 106 for _, _, lab, _ in RECAP]
    gap = 22
    x = COL_X - (sum(ws) + gap * (len(ws) - 1)) / 2
    for (wd, ic, lab, cc), w in zip(RECAP, ws):
        chip(c, x, 690, lab, ic, cc, t, WT(10, wd) - 0.05, light=True)
        x += w + gap
    parceria(c, COL_X, 800, t, WT(10, "contribua") + 0.25, escuro=LARANJA)    # embaixo das etiquetas
    c.pop_group_to_source()
    c.paint_with_alpha(1 - sai)


def lar_centro():
    """Onde o laranja nasce: no meio do logo do Fiel Online da abertura."""
    s = 1.9 if VERT else 2.0
    return W / 2, INTRO_DY + 250 + LH * s / 2


def fim_centro():
    """Onde o claro volta: no meio da logo vertical da Cúria do encerramento."""
    _, h = cm.GEO["tamanho"]
    return W / 2, CL_FIM_TOPO + h * CL_FIM_S / 2


def capa(c):
    """Capa (no fundo claro do vídeo, sem o laranja da Cresol): logo do Fiel Online, pílula "DÍZIMO E OFERTA",
    "Contribuir ficou mais fácil", a frase de apoio, a etiqueta "Pix dinâmico gratuito", "Em parceria com" + Cresol e
    o celular com a página da paróquia direto no fundo, com o brilho dourado e os anéis. 16:9: texto à esquerda e o
    celular à direita; 9:16: empilhado, o celular embaixo."""
    T_ = 1000.0
    t_tela = K["fim"] - 0.05          # a página da paróquia limpa, sem destaque nem toque
    L = LARANJA                       # versão Cresol: laranja, logo branca, pílula verde, títulos brancos e creme
    pg = ("m_cresolg", "m_cresolg2") if L else ("o_gold", "o_gold2")
    if L:
        fundo_navy(c, 0.0, (W / 2, H / 2, 0.5, 0.0))
    else:
        fundo_claro(c, 0.0)
    if VERT:
        fiel_logo(c, W / 2 - LW * 1.2 / 2, 150, 1.2, branco=L)
        pill(c, W / 2, 372, "DÍZIMO E OFERTA", pg[0], pg[1], T_, 0, size=30, align="c")
        font(c, 96, bold=True)
        text(c, "Contribuir ficou", W / 2, 540, "white" if L else "o_ink", align="c")
        text(c, "mais fácil", W / 2, 650, "m_clara" if L else "o_gold2", align="c")
        font(c, 40)
        text(c, "QR Code no banco e Pix na hora", W / 2, 730, "m_clara" if L else "o_sub", align="c")
        font(c, 32, bold=True)
        wc = adv(c, "Pix dinâmico gratuito") + 84 + 34
        chip(c, W / 2 - wc / 2, 826, "Pix dinâmico gratuito", "coin", "o_gold", T_, 0, size=32, light=True, h=84)
        parceria(c, W / 2, 940, T_, 0, size=32, lh=58, escuro=L)
        pose = (W / 2, 1450, 0.5, 0.0)
    else:
        fiel_logo(c, 104, 92, 1.25, branco=L)
        pill(c, 110, 318, "DÍZIMO E OFERTA", pg[0], pg[1], T_, 0, size=28)
        font(c, 108, bold=True)
        text(c, "Contribuir ficou", 102, 500, "white" if L else "o_ink")
        text(c, "mais fácil", 102, 620, "m_clara" if L else "o_gold2")
        font(c, 42)
        text(c, "QR Code no banco da igreja e Pix na hora", 108, 704, "m_clara" if L else "o_sub")
        chip(c, 108, 806, "Pix dinâmico gratuito", "coin", "o_gold", T_, 0, size=32, light=True, h=84)
        parceria(c, 0, 935, T_, 0, size=32, lh=58, x0=112, escuro=L)
        pose = (1440, 548, 0.5, 0.0)
    if L:   # brilho m_hi atrás do celular e arcos creme que somem antes dos textos
        glow(c, pose[0], pose[1] - 40, 620, "m_hi", 0.5)
        aneis(c, 0.0, pose, CREME, 0.5)
    else:
        glow(c, pose[0], pose[1] - 40, 620, "o_gold", 0.22)
        aneis(c, 0.0, pose, P["o_gold"], 0.5)
    iphone(c, t_tela, pose)
    cm.selo(c, T_, 1.0, [])


def frame(c, t):
    if CAPA and t < 0.5 / FPS:
        capa(c)
        return
    c.new_path()
    pose = phone_pose(t)
    fundo(c, t, pose)
    if LARANJA:   # faixas verde e laranja (nunca terminam em branco no meio do vídeo)
        sweep(c, t, K["sw1"], 1, ("m_cresolg", "m_cresol", "m_hi"))
        sweep(c, t, K["sw2"], -1, ("m_cresolg", "m_cresol", "m_hi"))
    else:
        sweep(c, t, K["sw1"], 1, ("o_gold", "o_navy2", "o_hi"))
        sweep(c, t, K["sw2"], -1, ("o_navy2", "o_gold", "white"))
    iphone(c, t, pose)
    sections(c, t)
    outro(c, t)
    final(c, t)
    selo_curia(c, t)


# ───────────────────────────── trilha sonora ─────────────────────────────
TP_MAX = -1.5  # teto de true peak da trilha (o AAC acrescenta alguns décimos)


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

    def tick():
        k = np.arange(int(0.03 * SR)) / SR
        nz = np.diff(rng.standard_normal(len(k) + 1))
        return (0.6 * nz + 0.4 * np.sin(TAU * 3200 * k)) * np.exp(-k / 0.004)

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
    add(sfx, whoosh(0.75, 0.32, 160, 3200), K["c_onda"] - 0.02, 0.13, -0.5)   # a onda líquida
    add(sfx, whoosh(0.8, 0.36, 200, 3800), K["c_onda"] + 0.16, 0.11, 0.45)
    add(sfx, splash(), K["c_onda"] + 0.55, 0.05, 0.2)
    add(sfx, blip(86, 0.07), K["c_sub"] + 0.1, 0.04)
    add(sfx, whoosh(0.6, 0.3, 400, 6000), K["voa"], 0.12, 0.4)
    add(sfx, blip(88, 0.06), K["voa"] + 0.55, 0.05, 0.6)     # o selo chega ao canto
    add(sfx, bell(81), K["fiel_in"] + 0.15, 0.1, -0.2)        # logo do Fiel Online
    add(sfx, bell(88), K["fiel_in"] + 0.27, 0.05, 0.25)
    # encerramento da marca
    add(sfx, whoosh(0.9, 0.5, 200, 6000), K["fim"], 0.2, -0.3)
    add(sfx, boom(), K["fim"] + 0.62, 0.24)
    for i, mm in enumerate((74, 81, 86, 90)):
        add(sfx, bell(mm, 2.6), K["fim"] + 0.66 + i * 0.06, 0.08 - 0.012 * i, -0.3 + 0.2 * i)
    w_ = FALAS[0]["palavras"]
    for k in (0, 1):
        add(sfx, blip((81, 86)[k], 0.06), M[0] + w_[7 + k]["ini"] + 0.05, 0.05, -0.3 + 0.6 * k)
    add(sfx, whoosh(1.0, 0.5, 200, 5000), K["tilt"], 0.22)
    add(sfx, bell(76, 2.0), K["placa"] + 0.05, 0.06, 0.3)
    add(sfx, whoosh(0.9, 0.55, 200, 5000), K["sobe"], 0.18, 0.3)
    add(sfx, whoosh(0.6, 0.45, 600, 7000), K["scan"], 0.05, 0.3)       # leitura
    add(sfx, blip(88, 0.05), K["detecta"], 0.07, 0.3)                   # QR detectado
    add(sfx, blip(93, 0.07), K["detecta"] + 0.09, 0.07, 0.3)
    add(sfx, blip(84, 0.06), K["banner"] + 0.05, 0.05, 0.3)
    for tc in (K["sw1"], K["sw2"]):
        add(sfx, whoosh(0.9, 0.42, 200, 6500), tc - 0.42, 0.24)
        add(sfx, boom(), tc, 0.2)
    add(sfx, bell(74), K["sw2"] + 0.1, 0.13, -0.2)
    add(sfx, bell(81), K["sw2"] + 0.16, 0.07, 0.2)
    for tc in (K["dir"], K["esq"], K["dir2"]):   # o celular atravessa a tela
        add(sfx, whoosh(0.8, 0.42, 250, 6000), tc, 0.15)
    for t0, d, kind, _, _ in SEV[1:]:
        if kind in ("push", "back", "pix", "fade"):
            add(sfx, whoosh(0.5, 0.26, 300, 4000), t0 - 0.06, 0.09)
        elif kind in ("sobe", "sobe2", "troca", "modal", "revela"):
            add(sfx, whoosh(0.45, 0.24, 400, 5000), t0 - 0.04, 0.08)
            add(sfx, blip(84, 0.07), t0 + 0.08, 0.04)
    pr = random.Random(5)
    for tr in TRACKS:  # um toque e um "blip" por toque na tela
        for tk, _, _, tp in tr["keys"]:
            if tp:
                add(sfx, tap(), tk, 0.16, 0.1)
                add(sfx, blip(pr.choice([78, 81, 83, 86])), tk - 0.02, 0.04, pr.uniform(-0.3, 0.3))
    a0, a1 = K["digita"]
    for i in range(14):
        add(sfx, tick(), a0 + (a1 - a0) * (i + 0.5) / 14, 0.05, 0.15 * math.sin(i))
    for (t0, d), txt in zip(K["campos"], ("Ana", "Souza", "Maria Souza", "(00) 91234-5678")):
        for i in range(len(txt)):
            add(sfx, tick(), t0 + d * (i + 0.5) / len(txt), 0.04, 0.15 * math.sin(i))
    add(sfx, blip(86, 0.06), K["tap_check"] + 0.1, 0.05, -0.2)
    for k, tk in enumerate(K["passos"]):
        add(sfx, blip((79, 83, 86)[k], 0.07), tk + 0.05, 0.05, -0.3 + 0.3 * k)
    add(sfx, blip(83, 0.06), K["tap_copiar"] + 0.15, 0.05, -0.3)          # código copiado
    add(sfx, blip(88, 0.05), K["tap_colar"] + 0.12, 0.05, -0.3)           # código colado
    for i, m in enumerate((72, 79, 84, 88)):                               # Pix enviado
        add(sfx, bell(m, 2.2), K["sucesso"] + 0.1 + i * 0.06, 0.07, -0.3 + 0.2 * i)
    if CRESOL:                                                             # a logo da Cresol pulsa
        add(sfx, bell(86, 1.6), K["cresol"] + 0.08, 0.05, 0.25)
        add(sfx, bell(93, 1.2), K["cresol"] + 0.14, 0.025, 0.35)
    for s in SECTIONS:
        for tc, *_ in s["chips"]:
            add(sfx, blip(pr.choice([81, 83, 86]), 0.05), tc + 0.05, 0.025, 0.2)
    for wd, *_ in RECAP:
        add(sfx, blip(pr.choice([81, 84, 88]), 0.06), WT(10, wd), 0.04, 0.1)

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
def _init(img_dir, base_dir, vo_dir, direto=False, capa_=False):
    global CAPA
    CAPA = capa_
    load_assets(img_dir, base_dir, vo_dir, direto)


def _chunk(args):
    try:
        return _render_chunk(*args)
    except Exception:
        import traceback
        return traceback.format_exc()


def _render_chunk(k, f0, f1, path):
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    c = cairo.Context(surf)
    rng = np.random.default_rng(1300 + k)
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
    ap.add_argument("--out", default="")
    ap.add_argument("--direto", action="store_true", help="o QR Code abre direto a página de contribuição")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--stills", default="")
    ap.add_argument("--dir", default=".")
    ap.add_argument("--audio", default="", help="só gera a trilha neste .wav")
    ap.add_argument("--vertical", action="store_true", help="1080x1920 (lido antes dos imports)")
    ap.add_argument("--trilha", default="", help="usa esta trilha (.wav) em vez de gerar de novo")
    ap.add_argument("--capa", action="store_true", help="o 1º quadro do vídeo é a capa")
    ap.add_argument("--cresol", action="store_true", help="Estilo Cresol: fundo laranja (lido antes dos imports)")
    ap.add_argument("--thumb", default="", help="só grava a capa neste PNG")
    args = ap.parse_args()
    global CAPA
    CAPA = args.capa
    args.out = args.out or os.path.join(os.path.expanduser("~"), "Downloads", "fiel-online-tutorial%s%s%s.mp4"
                                        % ("-direto" if args.direto else "", "-cresol" if LARANJA else "",
                                           "-vertical" if VERT else ""))
    load_assets(args.imagens, None, args.vo, args.direto)
    if args.thumb:
        surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
        capa(cairo.Context(surf))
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
        print(f"duração {DUR:.2f}s | marcos:", ", ".join(f"{k}={v:.2f}" for k, v in K.items()
                                                         if isinstance(v, float)))
        print("falas:", ", ".join(f"{a:.2f}-{b:.2f}" for a, b in zip(T, E)))
        return
    tmp = tempfile.mkdtemp(prefix="fiel_video_")
    wav = os.path.join(tmp, "trilha.wav")
    if args.trilha:
        wav = args.trilha
    else:
        l0, l1, pk = synth_audio(args.vo, wav)
        print(f"áudio: {l0:.1f} → {l1:.1f} LUFS, pico {pk:.3f}", flush=True)
    nw = max(1, args.workers)
    bounds = [round(NF * i / nw) for i in range(nw + 1)]
    jobs = [(i, bounds[i], bounds[i + 1], os.path.join(tmp, f"parte_{i}.mp4")) for i in range(nw)]
    with Pool(nw, initializer=_init, initargs=(args.imagens, None, args.vo, args.direto, args.capa)) as pool:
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
