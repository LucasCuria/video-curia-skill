#!/usr/bin/env python3
"""Cúria Eventos: apresentação (1920x1080 @ 60 fps) do site de inscrições de eventos e retiros, como produto do Cúria
Online (roteiro v6, aprovado pelo usuário).

Foco (pedido do usuário): a inscrição pela página pública, paga só no Pix (o participante "paga no Pix"; a paróquia
recebe pelo Pix dinâmico, que é gratuito com a Cresol: sem taxa por Pix recebido; na tela "+ R$ 185,00 recebido", um
selo pequeno GRÁTIS e um rodapé discreto com a logo da Cresol, sem taxa riscada nem comparação) e o ingresso com QR Code lido na entrada
(Validador de QR Code). A página pública chega pelo link ou pelo QR Code. O Cúria Festa é opcional (nunca "já vem
integrado").

Cenas: marca Cúria Online e o logo do Cúria Eventos se montando; Novo Evento no notebook (os tipos acendem com a fala e
os 6 passos se completam); editor da página pública (Elegante → Convite, cores, foto, texto e a prévia no celular);
o modal "QR Code da página pública", um iPhone em vetor lê o QR e faz a inscrição (página Convite, formulário,
pagamento só PIX, QR do Pix, "Inscrição Confirmada!"); o valor voa até o cartão da paróquia; o celular rola até o
ingresso, a ficha em PDF sai dele e o QR voa até o Validador ("Check-in realizado"); o painel com os números e os
relatórios em leque (PDF e Excel); a integração (Cúria Online direto; Cúria Festa "Opcional", com os produtos da
festa); o encerramento e o bordão.

Tudo com dados fictícios (eventos_vetor.py): Acampamento Jovem 2027, Paróquia São Judas Tadeu, Ana Beatriz Souza,
QR Codes no domínio exemplo.com.br (conferidos com o leitor). As prints do notebook vêm anonimizadas de
eventos_telas.py (barra lateral e topo como "Usuário", sem diocese).

Narração:
  python narracao.py --video eventos --dir narracao_eventos
Uso:
  python eventos_video.py --imagens IMG --vo narracao_eventos [--out arquivo.mp4] [--workers 6] [--capa]
  python eventos_video.py --imagens IMG --vo narracao_eventos --stills 3,12.5 --dir PASTA
  python eventos_video.py --imagens IMG --vo narracao_eventos --thumb capa.png
IMG: web_novo/editor/validador/painel/relatorios.png e telas.json (eventos_telas.py), ev_*.png e ev_logo.json (logo do
Cúria Eventos em partes), cl_*.png, cl.json e curia_h.png (marca Cúria Online), 15.png (logo do Cúria Festa), cresol.svg (logo da Cresol, cresol_logo.py) e 32.png
(notebook).
"""
import argparse
import io
import json
import math
import os
import random
import subprocess
import sys
import tempfile
from multiprocessing import Pool

if "--vertical" in sys.argv:          # antes de importar curia_video (W e H trocam: 1080x1920)
    os.environ["CURIA_VERTICAL"] = "1"

import cairo
import cv2
import numpy as np
from PIL import Image

import curia_video as cv
from curia_video import (PI, TAU, W, H, FPS, clamp, prog, lerp, out3, in3, io3, bump, oback, _hex, P, col, font, adv,
                         text, head_lines, synced_words, pill, rrect, stroke_poly, shadow, glow, make_dots, smooth,
                         decode, write_wav, loudness, mf, norm, SR)
import festa_video as fv
from festa_video import MIN_P, keyed, sweep
from pay_video import lowpass, true_peak
import curia_marca as cm
import cresol_logo as crl        # logo da Cresol em vetor (SVG oficial do site deles)
import zap_video as zv          # etiquetas, moldura do iPhone e destaques (o mesmo padrão do Cúria Zap)
import eventos_vetor as ev

cv2.setNumThreads(1)
P.update({k: _hex(v) for k, v in dict(e_excel="#16A34A", e_pdf="#E5493A", e_yellow="#FFD60A").items()})

LEAD_A = 1.85                 # "Cúria Online apresenta": a onda revela "CURIA" quando ele é dito
GAP_A = 1.4                   # da abertura à 1ª fala (o logo do Cúria Eventos se monta nesse respiro)
GAPS = [0.55, 0.6, 0.75, 0.5, 0.65, 0.55, 0.6]
GAP_F = 0.5 + 2.0             # da última fala ao bordão (+2 s: o encerramento fica mais tempo na tela)
TAIL = 1.7
DUR = 53.0                    # recalculado em load_assets: fim do bordão + TAIL
NF = int(round(FPS * DUR))

# ───────────────────────────── iPhone (tela plana de 800 px, como no Cúria Zap) ─────────────────────────────
FW, FH = ev.FW, ev.FH
FCX, FCY = FW / 2, FH / 2
BZ, AR, RS = zv.BZ, zv.AR, zv.RS
APP_Y = ev.APP_Y
ESCURAS = {"cam", "pub"}          # telas escuras: barra de status e indicador de início em branco

# ───────────────────────────── notebook (32.png) e páginas (prints anonimizadas, 2000 px) ─────────────────────────────
SCR = (234.8, 99.9, 1762.2, 1053.1)
SCR_W, SCR_H = SCR[2] - SCR[0], SCR[3] - SCR[1]
PAGINAS = ("novo", "editor", "validador", "painel", "relatorios")
TITULO = ev.EVENTO

# Novo Evento (print 07): tipos, título e os 6 passos
R_EVENTO = (558, 389, 862, 436)
R_PEREG = (868, 389, 1172, 436)
R_RIFA = (1178, 389, 1482, 436)
R_TITULO = (558, 470, 1482, 510)
PASSOS = [(569, 164), (732, 164), (895, 157.5), (1057, 164), (1220, 157.5), (1427, 164)]
LINHAS = [(613, 688), (776, 851), (939, 1014), (1101, 1176), (1264, 1340)]       # traços entre os passos (y 172 a 175)
R_PASSOS = (519, 128, 1521, 217)
# editor da página pública (print 08)
R_ELEGANTE = (92, 172, 272, 318)
R_CONVITE = (92, 330, 272, 482)
R_ESTILO = (82, 536, 294, 572)
R_HERO = (82, 582, 294, 618)
R_TAGLINE = (408, 460, 706, 484)
R_MOBILE = (1076, 121, 1105, 146)
MODAL = (961, 123)                # canto do modal "QR Code da página pública" (360x470)
R_LINK = (MODAL[0] + ev.MODAL_LINK_R[0], MODAL[1] + ev.MODAL_LINK_R[1], MODAL[0] + ev.MODAL_LINK_R[2],
          MODAL[1] + ev.MODAL_LINK_R[3])
R_QRPAG = (MODAL[0] + ev.MODAL_QR_R[0], MODAL[1] + ev.MODAL_QR_R[1], MODAL[0] + ev.MODAL_QR_R[2],
           MODAL[1] + ev.MODAL_QR_R[3])
# painel (print 01): os 4 cartões
KPI = [(70, 277, 534, 437), (548, 277, 1013, 437), (1028, 277, 1492, 437), (1506, 277, 1970, 437)]
# relatórios (print 02): cartões que saem em leque, com os selos PDF e Excel
FAN_REL = [
    ((317, 198, 655, 393), (336, 340, 367, 359), (370, 340, 408, 359)),       # Relatório de Eventos
    ((674, 198, 1012, 393), (694, 340, 724, 359), (728, 340, 764, 359)),      # Lista de Inscritos
    ((1031, 413, 1369, 608), (1086, 570, 1116, 590), (1120, 570, 1157, 590)),  # Locais: país, estado e cidade
    ((1388, 198, 1726, 393), (1443, 340, 1473, 359), (1477, 340, 1514, 359)),  # Valores Pendentes
]
FAN_POS = [(872, 575, -7.0), (1137, 540, -2.3), (1402, 540, 2.3), (1667, 575, 7.0)]     # centro e giro no leque
FAN_S = 1.0

# poses (notebook: x, y, escala; celular: centro x, centro y, escala, giro)
L_FORA = (2060, 196, 0.58)
L_R = (690, 196, 0.58)            # à direita, com a coluna de texto à esquerda
L_FORA_V = (2060, 236, 0.46)
L_V = (965, 236, 0.46)            # menor, à direita do celular (check-in)
L_BAIXO = (690, 1240, 0.58)
P_BAIXO = (880, 1760, 0.44, 0.1)
P_MEIO = (900, 545, 0.47, 0.0)
P_FLUXO = (1240, 540, 0.5, 0.0)   # inscrição no celular, sozinho, mais ao centro
P_SAI = (900, 1790, 0.47, 0.1)
PAR = (1180, 300, 600, 360)       # cartão da paróquia: x, y, largura, altura
PAR_RODAPE = 112                  # o cartão cresce para baixo com o rodapé "Pix dinâmico" + logo da Cresol
CRESOL_H = 80                     # altura da logo da Cresol (vertical) no rodapé, discreta
CRESOL_ALVO = (PAR[0] + PAR[2] - 36 - 66, PAR[1] + PAR[3] + PAR_RODAPE // 2 - 4)
PIXP = (1505, 335, 385, 250)      # inscrição, na tela do Pix: cartão "Pix dinâmico gratuito, em parceria com a" + logo
SEGURA_FIM = 2.0                  # segundos a mais no encerramento do produto, para ler as etiquetas
FICHA_POS = (1450, 505, 0.30)     # ficha em PDF ao lado do celular: centro e escala
INT_C, INT_L, INT_R = (960, 560), (360, 560), (1560, 520)     # integração: Eventos, Cúria Online e Cúria Festa
URL_R = (180, 1180, 620, 1256)    # pílula do link na câmera do celular
TX_L, TX_MAXW = 110, 520          # coluna de texto (à esquerda do notebook e do celular)
VERT = H > W                      # versão vertical (--vertical, 1080x1920)
HW, HH = 1920, 1080               # o "palco" das cenas com notebook e celular é sempre desenhado em 16:9
# vertical: o palco (a faixa x 690-1890, y 90-1010 do 16:9, onde ficam notebook, celular e cartões) vai inteiro
# para baixo do texto, centrado em (W/2, PALCO_Y), na escala PALCO_S; o texto da seção fica em cima
PALCO_S, PALCO_CX, PALCO_CY, PALCO_Y = 0.88, 1288, 550, 1250
TX_V, TX_TOPO_V, TX_MAXW_V = 70, 210, 940
# versão Cresol (--cresol, estilo da seção "Estilo Cresol" do SKILL.md): fundo laranja da Cresol da logo do Cúria
# Eventos até o bordão, logo do Eventos em branco, pílulas verdes, etiquetas brancas e "Em parceria com" + Cresol branca
CRESOL = "--cresol" in sys.argv
P.update({k: _hex(v) for k, v in dict(m_hi="#F9A04A", m_lo="#D45F0C", m_clara="#FFF1E2", m_cresol="#F4831F",
                                       m_cresolg="#035D45", m_cresolg2="#03795A").items()})
LAR_D = 0.7                       # duração dos círculos que abrem o laranja e, no fim, o claro
if VERT:   # integração em coluna: Cúria Online em cima, Cúria Eventos no meio e o Cúria Festa embaixo
    INT_C, INT_L, INT_R = (540, 1100), (540, 690), (540, 1430)

FALAS, T, M, E = [], [], [], []
ABRE, FIM = {}, {}
K = {}
A = {}                            # peças de eventos_vetor (arte, QR, telas, ficha e a logo do Cúria Eventos)
WEB, WSZ, INFO = {}, {}, {}
FAN = []
LAP = None
GRAD_N = GRAD_L = DOT_MASK = DOTS_N = DOTS_L = None
POSE, LAP_KEYS, PAGES, FEV, FTRACKS, TAPS, WTRACKS, CURSOR, CLICKS = [], [], [], [], [], [], [], [], []
SECTIONS, GLOWS, SHEENS = [], [], []
CAMS = {}
ROLA = {}
CAPA = False      # --capa: o 1º quadro do vídeo é a capa (a miniatura que WhatsApp e redes mostram)


def WT(i, word, n=1):
    """Instante absoluto em que a n-ésima ocorrência de `word` é falada na fala i (1 a 8: as falas 2 a 9)."""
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


# ───────────────────────────── ícones das etiquetas ─────────────────────────────
_EV_IC = {"church", "pin", "ticket", "layout", "palette", "image", "text", "qr", "check", "people", "doc", "mail",
          "globe", "camera", "cal", "pix", "user", "card", "shield", "bag", "sync", "download", "mobile", "desktop"}
_ICON_ZAP = zv.icon


def icone(c, name, x, y, color="white"):
    """Ícones das etiquetas: os de eventos_vetor (traço) e, os demais, os do Cúria Zap."""
    if name == "cresol":                        # símbolo da Cresol (o anel) no círculo da etiqueta
        crl.simbolo(c, x, y, 46)
        return
    if name in _EV_IC:
        ev.ic(c, name, x, y, 23, P[color] if isinstance(color, str) else color, lw=2.4)
        return
    _ICON_ZAP(c, name, x, y, color)


zv.icon = icone                   # a etiqueta (zv.chip) passa a usar estes ícones


# ───────────────────────────── carga ─────────────────────────────
def load_assets(img_dir, vo_dir):
    global LAP, GRAD_N, GRAD_L, DOT_MASK, DOTS_N, DOTS_L, DUR, NF
    with open(os.path.join(img_dir, "telas.json"), encoding="utf-8") as f:
        INFO.update(json.load(f))
    for n in PAGINAS:
        a = np.asarray(Image.open(os.path.join(img_dir, f"web_{n}.png")).convert("RGB"))
        WEB[n] = zv.surf_rgba(a)
        WSZ[n] = (a.shape[1], a.shape[0])
        if n == "relatorios":
            FAN[:] = [zv.surf_rgba(np.ascontiguousarray(a[r[1]:r[3], r[0]:r[2]])) for r, _, _ in FAN_REL]
    LAP = cairo.ImageSurface.create_from_png(os.path.join(img_dir, "32.png"))
    fv.init_visuals(img_dir)          # logo do Cúria Festa (15.png)
    cm.carrega(img_dir)               # logo vertical da Cúria e a horizontal do selo
    with open(os.path.join(img_dir, "ev_logo.json"), encoding="utf-8") as f:
        A["ev_geo"] = json.load(f)
    A["ev"] = {p: zv.surf_a8(np.asarray(Image.open(os.path.join(img_dir, f"ev_{p}.png")).convert("L")).copy())
               for p in ev.EV_PARTES}
    ev.prepara(A)
    crl.carrega(os.path.join(img_dir, "cresol.svg"))      # logo da Cresol (parceria do Pix dinâmico gratuito)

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
    assert len(todas) == 10 and len(GAPS) == 7, "a narração tem de ter as 10 falas de narracao.py --video eventos"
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
    assert [norm(w["palavra"]) for w in ABRE["fala"]["palavras"]] == ["cúria", "online", "apresenta", "cúria",
                                                                      "eventos"]
    assert [norm(w["palavra"]) for w in FALAS[7]["palavras"]] == [
        "cúria", "eventos", "inscrição", "pagamento", "e", "presença", "num", "só", "lugar"]
    assert [norm(w["palavra"]) for w in FIM["fala"]["palavras"]] == [
        "cúria", "online", "missão", "de", "servir", "a", "igreja"]
    build_timeline()


# ───────────────────────────── geometria ─────────────────────────────
def flat_to_video(pose, fx, fy):
    x, y, s, r = pose
    dx, dy = (fx - FCX) * s, (fy - FCY) * s
    return x + dx * math.cos(r) - dy * math.sin(r), y + dx * math.sin(r) + dy * math.cos(r)


def phone_pose(t):
    x, y, s, r = keyed(t, POSE)
    k = s / 0.52
    return x, y + 6 * k * math.sin(t * 0.9), s, r + 0.004 * math.sin(t * 0.7 + 1.0)


def lap_pose(t):
    lx, ly, ls = keyed(t, LAP_KEYS)
    return lx, ly + 5 * math.sin(t * 0.8 + 2), ls


def cam(t, pag):
    """Câmera na página: (escala, deslocamento x, deslocamento y) da página na tela do notebook (coordenadas do 32.png)."""
    cx, cy, wv = keyed(t, CAMS[pag])
    pw, ph = WSZ[pag]
    a = SCR_W / wv
    hw, hh = SCR_W / 2 / a, SCR_H / 2 / a
    cx = clamp(cx, hw, pw - hw) if pw > 2 * hw else pw / 2
    cy = clamp(cy, hh, ph - hh) if ph > 2 * hh else ph / 2
    return a, (SCR[0] + SCR[2]) / 2 - a * cx, (SCR[1] + SCR[3]) / 2 - a * cy


def pagina_em(t):
    pg = PAGES[0][3]
    for t0, _, _, b in PAGES:
        if t >= t0:
            pg = b
    return pg


def web_to_video(t, x, y, pag=None):
    pag = pag or pagina_em(t)
    lx, ly, ls = lap_pose(t)
    a, bx, by = cam(t, pag)
    return lx + ls * (bx + a * x), ly + ls * (by + a * y)


def escala_web(t, pag):
    """px do vídeo por px da página."""
    return lap_pose(t)[2] * cam(t, pag)[0]


def rolagem(t):
    return ROLA["max"] * io3(prog(t, K["rola"], K["rola"] + ROLA["dur"]))


# ───────────────────────────── roteiro (amarrado às palavras da narração) ─────────────────────────────
def build_timeline():
    K.clear()
    # abertura da marca: a onda revela "CURIA" quando ele é dito; o logo do Cúria Eventos se monta em "Cúria Eventos"
    K["c_onda"] = WX(ABRE, "cúria") - 0.3
    K["c_toque"] = K["c_onda"] - 0.45
    K["c_figuras"] = K["c_toque"] - 0.7
    K["c_redemoinho"] = max(0.0, K["c_figuras"] - 0.4)
    K["c_sub"] = WX(ABRE, "online") + 0.05
    K["apresenta"] = WX(ABRE, "apresenta") - 0.05
    K["voa"] = WX(ABRE, "apresenta") + 0.5        # a logo vai para o selo do canto
    K["ev_in"] = WX(ABRE, "cúria", 2) + 0.02
    assert K["c_figuras"] >= 0.3, "a abertura precisa de tempo antes da fala"
    assert K["c_sub"] + 0.18 + 0.45 <= K["voa"], "a logo voa antes de terminar de se montar"
    assert K["c_onda"] + cm.ONDA_DUR <= K["voa"], "a onda ainda está na tela quando a logo voa"
    K["sw1"] = T[0] - 0.5
    # 1. criar o evento: os tipos acendem com a fala, o título é digitado e os 6 passos se completam
    K["lap_in"] = K["sw1"] - 0.1
    K["lap_ok"] = K["lap_in"] + 0.75
    K["t_evento"] = max(WT(1, "retiro") - 0.05, K["lap_ok"])
    K["t_pereg"] = WT(1, "peregrinação") - 0.05
    K["t_rifa"] = WT(1, "rifa") - 0.05
    K["titulo"] = WT(1, "cria") - 0.05
    K["passos"] = WT(1, "em") - 0.02
    K["pg_editor"] = E[0] + 0.22
    assert K["passos"] + 0.17 * 5 + 0.3 <= K["pg_editor"] + 0.1, "os passos não se completam antes do editor"
    # 2. página pública: Elegante → Convite, cores, foto, texto e a prévia no celular
    K["t_modelos"] = WT(2, "modelos") - 0.1
    K["troca_modelo"] = K["t_modelos"] + 0.08
    K["t_cores"] = WT(2, "cores") - 0.05
    K["t_fotos"] = WT(2, "fotos") - 0.05
    K["t_textos"] = WT(2, "textos") - 0.05
    K["t_mobile"] = E[1] + 0.02
    # 3. inscrição: o modal do QR, o celular lê, página → formulário → pagamento → Pix → confirmação
    K["modal"] = T[2] + 0.05
    assert K["t_mobile"] + 0.55 <= K["modal"], "a prévia no celular não terminou antes do modal"
    K["fone_in"] = T[2] + 0.3
    K["fone_ok"] = K["fone_in"] + 0.8
    K["foco_link"] = WT(3, "link") - 0.05
    K["foco_qr"] = WT(3, "qr") - 0.05
    K["lido"] = WT(3, "qr") + 0.2
    K["tap_url"] = K["lido"] + 0.25
    K["pub"] = K["tap_url"] + 0.07
    K["lap_out"] = K["pub"] + 0.1
    K["tap_insc"] = WT(3, "inscreve") - 0.05
    assert K["pub"] + 0.4 <= K["tap_insc"], "a página pública não abriu antes de 'se inscreve'"
    K["form"] = K["tap_insc"] + 0.08
    K["fill"] = K["form"] + 0.22
    K["tap_cont"] = K["fill"] + 0.36
    K["pag"] = K["tap_cont"] + 0.08
    K["foco_pix"] = max(WT(3, "pix") - 0.05, K["pag"] + 0.28)
    K["tap_pagar"] = K["foco_pix"] + 0.24
    K["pix"] = K["tap_pagar"] + 0.08
    K["aprovado"] = max(WT(3, "aprovação") + 0.1, K["pix"] + 0.3)
    K["conf"] = K["aprovado"] + 0.26
    assert K["conf"] + 0.6 <= E[2] + 0.4, "a confirmação chega depois do fim da fala"
    # 4. a paróquia recebe (Pix dinâmico, gratuito)
    K["card_in"] = T[3] - 0.15
    K["voa_pix"] = WT(4, "recebe") - 0.05
    K["chega"] = K["voa_pix"] + 0.55
    K["dinamico"] = WT(4, "pix") - 0.05
    K["gratis"] = WT(4, "gratuito") - 0.05
    K["cresol"] = WT(4, "cressol") - 0.05       # a voz diz "Cresol": a logo do rodapé pulsa de leve
    K["card_out"] = E[3] + 0.12
    # 5. ingresso com QR Code, ficha em PDF e o check-in no validador
    q = ev.CONF["qr"]
    ROLA["max"] = min((q[1] + q[3]) / 2 - (FH - APP_Y) / 2, ev.CONF_H - (FH - APP_Y))
    ROLA["dur"] = 1.6
    K["rola"] = T[4] + 0.1
    K["ficha"] = WT(5, "ingresso") - 0.15
    K["foco_ing"] = WT(5, "qr") - 0.05
    assert K["rola"] + ROLA["dur"] <= K["foco_ing"], "o celular ainda rola quando o QR é destacado"
    K["ficha_out"] = WT(5, "entrada") - 0.25
    K["lap_v"] = WT(5, "entrada") - 0.2
    K["cam_on"] = K["lap_v"] + 0.45
    K["voa_qr"] = K["lap_v"] + 0.62
    K["pousa_qr"] = K["voa_qr"] + 0.42
    K["le"] = K["pousa_qr"]
    K["checkin"] = max(WT(5, "check-in") - 0.03, K["le"] + 0.3)
    # 6. painel e relatórios
    K["fone_out"] = E[4] + 0.05
    K["lap_r"] = E[4] + 0.2
    K["pg_painel"] = K["lap_r"] + 0.15
    K["conta"] = K["pg_painel"] + 0.25
    K["k_insc"] = WT(6, "inscritos") - 0.05
    K["k_rec"] = WT(6, "recebimentos") - 0.05
    K["pan"] = WT(6, "presença") - 0.5
    K["k_pres"] = WT(6, "presença") - 0.05
    K["pg_rel"] = WT(6, "relatórios") - 0.32
    K["leque"] = max(WT(6, "relatórios") - 0.05, K["pg_rel"] + 0.35)
    K["pdf"] = WT(6, "pdf") - 0.05
    K["excel"] = WT(6, "excel") - 0.05
    # 7. integração
    K["int_out"] = E[5] + 0.1
    K["int"] = T[6] - 0.05
    K["online"] = WT(7, "cúria") - 0.12
    K["festa"] = WT(7, "quiser") - 0.1
    K["produtos"] = WT(7, "festa") - 0.2
    K["sw2"] = E[6] + 0.42
    # 8. encerramento do produto e da marca
    K["ev_fim"] = max(T[7] - 0.06, K["sw2"] + 0.1)
    K["fim"] = E[7] + 0.12 + SEGURA_FIM
    K["pix_sai"] = K["card_in"] - 0.1
    K["end_all"] = K["fim"] + 0.25

    # notebook, páginas e câmeras
    LAP_KEYS[:] = [
        (0.0, L_FORA, 0.0),
        (K["lap_ok"], L_R, 0.75),
        (K["lap_out"] + 0.6, L_FORA, 0.6),
        (K["lap_v"], L_FORA_V, 0.0),
        (K["lap_v"] + 0.6, L_V, 0.6),
        (K["lap_r"] + 0.7, L_R, 0.7),
        (K["int_out"] + 0.55, L_BAIXO, 0.55),
    ]
    PAGES[:] = [(0.0, 0.0, None, "novo"), (K["pg_editor"], 0.4, "novo", "editor"),
                (K["lap_v"] - 0.05, 0.0, "editor", "validador"), (K["pg_painel"], 0.4, "validador", "painel"),
                (K["pg_rel"], 0.35, "painel", "relatorios")]
    CAMS.clear()
    CAMS["novo"] = [(0.0, (1020, 372, 1100), 0.0), (E[0], (1020, 380, 1030), E[0] - K["lap_ok"])]
    CAMS["editor"] = [(0.0, (572, 358, 1144), 0.0), (K["t_mobile"] + 0.65, (900, 358, 1144), 0.55),
                      (K["modal"] + 0.6, (1141, 358, 1000), 0.55)]
    CAMS["validador"] = [(0.0, (1025, 405, 1000), 0.0)]
    CAMS["painel"] = [(0.0, (590, 360, 1144), 0.0), (K["pan"] + 0.5, (1410, 360, 1144), 0.5)]
    CAMS["relatorios"] = [(0.0, (1021, 359, 1144), 0.0)]
    for nome, keys in list(CAMS.items()) + [("notebook", LAP_KEYS)]:
        for (ta, _, _), (tb, _, mv) in zip(keys, keys[1:]):
            assert tb - mv >= ta - 1e-6, f"{nome}: movimento que chega em {tb:.2f}s começa antes de {ta:.2f}s"
    fundo =L_R[1] + LAP.get_height() * L_R[2] + 5
    assert VERT or fundo <= cm.SELO[1] - 8, f"o notebook encosta no selo do canto: base em {fundo:.0f}"

    # celular
    POSE[:] = [(0.0, P_BAIXO, 0.0), (K["fone_ok"], P_MEIO, 0.8), (K["lap_out"] + 0.55, P_FLUXO, 0.55),
               (K["card_in"] + 0.15, P_MEIO, 0.6), (K["fone_out"] + 0.6, P_SAI, 0.6)]
    for (ta, _, _), (tb, _, mv) in zip(POSE, POSE[1:]):
        assert tb - mv >= ta - 1e-6, f"celular: movimento que chega em {tb:.2f}s começa antes de {ta:.2f}s"
    FEV[:] = [(0.0, 0.0, "cut", "cam", "cam"), (K["pub"], 0.4, "sobe", "cam", "pub"),
              (K["form"], 0.28, "lado", "pub", "form"), (K["pag"], 0.28, "lado", "form", "pag"),
              (K["pix"], 0.28, "lado", "pag", "pix"), (K["conf"], 0.36, "funde", "pix", "conf")]
    for (a0, d0, ka, *_), (b0, _, kb, *_) in zip(FEV, FEV[1:]):
        assert a0 + d0 <= b0 + 1e-6, f"troca '{kb}' em {b0:.2f}s começa antes de '{ka}' terminar"
    SHEENS[:] = [K["fone_ok"] + 0.1, K["conf"] + 0.35]

    def ctr(r):
        return ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2)

    TAPS[:] = [(K["tap_url"], ctr(URL_R)), (K["tap_insc"], ctr(ev.R_INSCREVER)),
               (K["tap_cont"], ctr(ev.R_CONTINUAR)), (K["tap_pagar"], ctr(ev.R_PAGAR))]
    qf = (q[0], APP_Y + q[1] - ROLA["max"], q[2], APP_Y + q[3] - ROLA["max"])
    ROLA["qr_fone"] = qf
    FTRACKS[:] = [
        dict(keys=[(K["foco_pix"], ev.R_PIX_OPT, 0.0)], rad=26, t_in=K["foco_pix"] - 0.12, t_out=K["pix"] + 0.05),
        dict(keys=[(K["aprovado"] - 0.05, ev.R_STATUS_PIX, 0.0)], rad=44, t_in=K["aprovado"] - 0.2,
             t_out=K["conf"] + 0.1),
        dict(keys=[(K["foco_ing"], qf, 0.0)], rad=26, t_in=K["foco_ing"] - 0.2, t_out=K["voa_qr"] + 0.15),
    ]
    # destaques nas páginas (coordenadas da página)
    WTRACKS[:] = [
        dict(pag="novo", keys=[(K["t_evento"], R_EVENTO, 0.0), (K["t_pereg"], R_PEREG, 0.3),
                               (K["t_rifa"], R_RIFA, 0.3), (K["titulo"], R_TITULO, 0.35)], rad=9,
             t_in=K["t_evento"] - 0.15, t_out=K["passos"]),
        dict(pag="novo", keys=[(K["passos"], R_PASSOS, 0.0)], rad=12, t_in=K["passos"] - 0.1,
             t_out=K["pg_editor"] + 0.3),
        dict(pag="editor", keys=[(K["t_modelos"], R_CONVITE, 0.0), (K["t_cores"], R_ESTILO, 0.3),
                                 (K["t_fotos"], R_HERO, 0.3), (K["t_textos"], R_TAGLINE, 0.3),
                                 (K["t_mobile"], R_MOBILE, 0.35)], rad=9,
             t_in=K["t_modelos"] - 0.25, t_out=K["t_mobile"] + 0.5),
        dict(pag="editor", keys=[(K["foco_link"], R_LINK, 0.0), (K["foco_qr"], R_QRPAG, 0.3)], rad=9,
             t_in=K["foco_link"] - 0.2, t_out=K["lap_out"] + 0.3),
        dict(pag="painel", keys=[(K["k_insc"], KPI[0], 0.0), (K["k_rec"], KPI[1], 0.3), (K["k_pres"], KPI[3], 0.45)],
             rad=12, t_in=K["k_insc"] - 0.2, t_out=K["pg_rel"] + 0.2),
    ]
    for x in WTRACKS + FTRACKS:
        for (ta, *_), (tb, _, mv, *_) in zip(x["keys"], x["keys"][1:]):
            assert tb - mv >= ta - 1e-6, f"destaque: movimento que chega em {tb:.2f}s começa antes de {ta:.2f}s"
        assert x["keys"][-1][0] < x["t_out"], f"destaque em {x['keys'][-1][0]:.2f}s depois de a tela sair"
    # cursor no notebook (clique no título; no editor: Convite, Estilo, Hero, o texto e o celular)
    CURSOR[:] = [
        (K["titulo"] - 0.5, K["titulo"] + 0.95, "novo",
         [(K["titulo"] - 0.5, (1250, 640), 0.0), (K["titulo"] - 0.03, (760, 492), 0.42),
          (K["titulo"] + 0.9, (980, 610), 0.6)]),
        (K["t_modelos"] - 0.55, K["t_mobile"] + 0.5, "editor",
         [(K["t_modelos"] - 0.55, (560, 640), 0.0), (K["t_modelos"] - 0.02, (182, 440), 0.42),
          (K["t_cores"] - 0.02, (190, 556), 0.3), (K["t_fotos"] - 0.02, (190, 602), 0.3),
          (K["t_textos"] - 0.02, (600, 474), 0.35), (K["t_mobile"] - 0.02, (1091, 136), 0.45)]),
    ]
    for _, _, _, keys in CURSOR:
        for (ta, _, _), (tb, _, mv) in zip(keys, keys[1:]):
            assert tb - mv >= ta - 1e-6, f"cursor: movimento que chega em {tb:.2f}s começa antes de {ta:.2f}s"
    CLICKS[:] = [(K["titulo"] - 0.03, "novo", (760, 492))] + [
        (K[k] - 0.02, "editor", p) for k, p in (("t_modelos", (182, 440)), ("t_cores", (190, 556)),
                                                 ("t_fotos", (190, 602)), ("t_textos", (600, 474)),
                                                 ("t_mobile", (1091, 136)))]
    GLOWS[:] = [(0.0, P["z_blue"], 0.0), (T[1], P["z_violet"], 0.5), (T[2], P["z_green"], 0.5),
                (T[3], P["z_orange"], 0.5), (T[4], P["z_blue"], 0.5), (T[5], P["z_violet"], 0.5),
                (T[6], P["z_teal"], 0.5)]

    # coluna de texto, uma seção por assunto: cada etiqueta sai do elemento destacado na mesma palavra
    SECTIONS[:] = [
        dict(tag="CRIAR EVENTOS", g=("z_blue", "z_blue2"), head=["Tudo em", "poucos passos"],
             t0=T[0] + 0.05, t1=E[0] + 0.32, chips=[
                (K["t_evento"], "church", "Retiros e encontros", "z_violet", ("w", R_EVENTO)),
                (K["t_pereg"], "pin", "Peregrinações", "z_teal", ("w", R_PEREG)),
                (K["t_rifa"], "ticket", "Rifas", "z_orange", ("w", R_RIFA))]),
        dict(tag="PÁGINA PÚBLICA", g=("z_violet", "z_violet2"), head=["Do jeito", "que quiser"],
             t0=T[1] + 0.05, t1=E[1] + 0.5, chips=[
                (WT(2, "modelos") - 0.05, "layout", "Modelos", "z_violet", ("w", R_CONVITE)),
                (WT(2, "cores") - 0.05, "palette", "Cores", "z_orange", ("w", R_ESTILO)),
                (WT(2, "fotos") - 0.05, "image", "Fotos", "z_teal", ("w", R_HERO)),
                (WT(2, "textos") - 0.05, "text", "Textos", "z_blue", ("w", R_TAGLINE))]),
        dict(tag="INSCRIÇÃO", g=("z_green2", "z_teal2"), head=["Inscrição e", "pagamento na hora"],
             t0=T[2] + 0.05, t1=E[2] + 0.55, chips=[
                (K["foco_link"], "qr", "Link ou QR Code", "z_blue", ("w", R_LINK)),
                (WT(3, "pix") - 0.05, "pix", "Pagamento no Pix", "z_teal", ("f", ev.R_PIX_OPT)),
                (WT(3, "aprovação") - 0.05, "check", "Aprovação na hora", "z_green2", ("f", ev.R_STATUS_PIX))]),
        dict(tag="PARA A PARÓQUIA", g=("z_orange", "z_orange2"), head=["Direto para", "a paróquia"],
             t0=T[3] + 0.05, t1=E[3] + 0.45, chips=[
                (K["dinamico"], "pix", "Pix dinâmico gratuito", "z_teal", ("v", (PAR[0] + 210, PAR[1] + 240))),
                (K["cresol"], "cresol", "Em parceria com a Cresol", "white", ("v", CRESOL_ALVO))]),
        dict(tag="INGRESSO", g=("z_blue", "z_blue2"), head=["Ingresso com", "QR Code"],
             t0=T[4] + 0.05, t1=E[4] + 0.45, chips=[
                (K["foco_ing"], "qr", "QR Code de entrada", "z_blue", ("f", qf)),
                (K["checkin"], "check", "Check-in na hora", "z_green2", ("w", ev.VAL_PAINEL))]),
        dict(tag="PAINEL", g=("z_violet", "z_violet2"), head=["Tudo sob", "controle"], size=27,
             t0=T[5] + 0.05, t1=E[5] + 0.42, chips=[
                (K["k_insc"], "people", "Inscritos", "z_violet", ("w", KPI[0])),
                (K["k_rec"], "coin", "Recebimentos", "z_green2", ("w", KPI[1])),
                (K["k_pres"], "check", "Presença", "z_teal", ("w", KPI[3])),
                (K["leque"] + 0.35, "doc", "Relatórios em PDF e Excel", "z_orange", ("v", (1265, 560)))]),
    ]
    for a_, b_ in zip(SECTIONS, SECTIONS[1:]):
        assert a_["t1"] <= b_["t0"], f"as seções '{a_['tag']}' e '{b_['tag']}' se sobrepõem"


# ───────────────────────────── logo do Cúria Eventos (animado) ─────────────────────────────
EV_NAVY = (5 / 255, 20 / 255, 79 / 255)
EV_LARANJA = (245 / 255, 162 / 255, 61 / 255)
if CRESOL:                        # no laranja da Cresol, o logo do Cúria Eventos sai todo branco
    EV_NAVY = EV_LARANJA = (1.0, 1.0, 1.0)


def ev_mask(c, nome, rgb, a=1.0):
    if a <= MIN_P:
        return
    c.set_source_rgba(*rgb, a)
    c.mask_surface(A["ev"][nome], 0, 0)


def logo_ev_anim(c, x, y, s, t, t0, a=1.0):
    """Logo do Cúria Eventos (800x247; s = px do vídeo por px da logo) montado a partir de t0: a cruz cai e assenta,
    "curia" entra da esquerda, as letras de EVENTOS saltam uma a uma e o subtítulo sobe."""
    if t < t0 or a <= MIN_P:
        return
    G = A["ev_geo"]
    k = G["k"]
    c.save()
    c.translate(x, y)
    c.scale(s / k, s / k)
    c.push_group()
    p = prog(t, t0, t0 + 0.55)
    if p > MIN_P:
        x0, y0, x1, y1 = G["cruz"]
        e = oback(p, 1.6)
        c.save()
        c.translate((x0 + x1) / 2, y1 - 300 * (1 - e))
        sc = lerp(0.7, 1.0, min(e, 1.0))
        c.scale(sc, sc)
        c.rotate(-0.3 * (1 - min(e, 1.0)))
        c.translate(-(x0 + x1) / 2, -y1)
        ev_mask(c, "cruz", EV_LARANJA, min(1.0, p * 3))
        c.restore()
    p = out3(prog(t, t0 + 0.15, t0 + 0.6))
    if p > MIN_P:
        x0, y0, x1, y1 = G["curia"]
        c.save()
        c.rectangle(x0 - 30, y0 - 30, (x1 - x0 + 60) * p, y1 - y0 + 60)
        c.clip()
        c.translate(-120 * (1 - p), 0)
        ev_mask(c, "curia", EV_NAVY, min(1.0, p * 1.4))
        c.restore()
    for i in range(7):
        nome = f"ev{i}"
        ti = t0 + 0.38 + 0.065 * i
        p = prog(t, ti, ti + 0.4)
        if p > MIN_P:
            x0, y0, x1, y1 = G[nome]
            e = max(oback(p, 2.2), 0.01)
            c.save()
            c.translate((x0 + x1) / 2, y1)
            c.scale(e, e)
            c.translate(-(x0 + x1) / 2, -y1)
            ev_mask(c, nome, EV_NAVY, min(1.0, p * 3))
            c.restore()
    p = out3(prog(t, t0 + 0.9, t0 + 1.35))
    if p > MIN_P:
        c.save()
        c.translate(0, 70 * (1 - p))
        ev_mask(c, "sub", EV_NAVY, p)
        c.restore()
    c.pop_group_to_source()
    c.paint_with_alpha(a)
    c.restore()


def ev_brilho(c, x, y, s, p):
    if p <= 0 or p >= 1:
        return
    G = A["ev_geo"]
    k = G["k"]
    c.save()
    c.translate(x, y)
    c.scale(s / k, s / k)
    sx = lerp(-400, G["tamanho"][0] + 400, p)
    g = cairo.LinearGradient(sx - 220, 0, sx + 220, 500)
    g.add_color_stop_rgba(0, 1, 1, 1, 0)
    g.add_color_stop_rgba(0.5, 1, 1, 1, 0.55)
    g.add_color_stop_rgba(1, 1, 1, 1, 0)
    c.push_group()
    for n in ev.EV_PARTES:
        c.set_source_rgb(1, 1, 1)
        c.mask_surface(A["ev"][n], 0, 0)
    m = c.pop_group()
    c.set_source(g)
    c.mask(m)
    c.restore()


# ───────────────────────────── notebook ─────────────────────────────
def ov_novo(c, t, kw):
    """Novo Evento: o título é digitado e os 6 passos se completam (círculo verde com check e o traço enchendo)."""
    t0 = K["titulo"]
    if t >= t0:
        x0, y0, x1, y1 = R_TITULO
        c.rectangle(x0 + 5, y0 + 5, x1 - x0 - 10, y1 - y0 - 10)
        c.set_source_rgb(1, 1, 1)
        c.fill()
        rrect(c, x0 + 0.75, y0 + 0.75, x1 - x0 - 1.5, y1 - y0 - 1.5, 7)
        ev.cor(c, "navy", 0.9)
        c.set_line_width(1.6)
        c.stroke()
        n = int(round(len(TITULO) * prog(t, t0 + 0.1, t0 + 1.0)))
        w = ev.tx(c, TITULO[:n], x0 + 13, y0 + 25.5, ev.C["ink"], 13.5)
        if t < K["passos"] - 0.2 and (t * 2.2) % 1 < 0.6:
            c.rectangle(x0 + 14 + w, y0 + 11, 1.4, 18)
            ev.cor(c, "navy")
            c.fill()
    for i, (cx, cy) in enumerate(PASSOS):
        ti = K["passos"] + 0.17 * i
        p = prog(t, ti, ti + 0.3)
        if p <= MIN_P:
            continue
        if i < 5:
            q = prog(t, ti + 0.08, ti + 0.22)
            if q > 0:
                lx0, lx1 = LINHAS[i]
                c.rectangle(lx0, 172, (lx1 - lx0) * q, 3)
                ev.cor(c, "green")
                c.fill()
        e = max(oback(p, 2.2), 0.01)
        c.arc(cx, cy, 16.5 * e, 0, TAU)
        ev.cor(c, "green")
        c.fill()
        if p < 1:
            c.arc(cx, cy, 16 + 16 * p, 0, TAU)
            ev.cor(c, "green", 0.5 * (1 - p))
            c.set_line_width(2.5)
            c.stroke()
        cv.check(c, cx, cy + 0.5, 15, prog(t, ti + 0.08, ti + 0.3), "white", 2.6)


def desmarca_elegante(c):
    x0, y0, x1, y1 = R_ELEGANTE
    rrect(c, x0 + 0.5, y0 + 0.5, x1 - x0 - 1, y1 - y0 - 1, 8)
    c.set_source_rgb(1, 1, 1)
    c.set_line_width(4.5)
    c.stroke()
    rrect(c, x0 + 0.5, y0 + 0.5, x1 - x0 - 1, y1 - y0 - 1, 8)
    c.set_source_rgb(*_hex("#E5E7EB"))
    c.set_line_width(1.2)
    c.stroke()
    c.arc(256, 188, 10.5, 0, TAU)             # o selo azul sai; o canto da miniatura volta a ser roxo
    c.set_source_rgb(1, 1, 1)
    c.fill()
    c.save()
    rrect(c, 100, 183.5, 160.5, 33, 3)
    c.clip()
    g = cairo.LinearGradient(0, 183.5, 0, 216.5)
    g.add_color_stop_rgb(0, *_hex("#A46EF7"))
    g.add_color_stop_rgb(0.477, *_hex("#AF78FB"))
    g.add_color_stop_rgb(1, *_hex("#B87EFB"))
    c.arc(256, 188, 11.5, 0, TAU)
    c.set_source(g)
    c.fill()
    c.restore()


def marca_convite(c, p):
    x0, y0, x1, y1 = R_CONVITE
    rrect(c, x0 + 1, y0 + 1, x1 - x0 - 2, y1 - y0 - 2, 8)
    c.set_source_rgba(*_hex("#5B8DEF"), p)
    c.set_line_width(2.2)
    c.stroke()
    e = max(oback(p, 2.0), 0.01)
    c.arc(x1 - 15, y0 + 15, 8.5 * e, 0, TAU)
    c.set_source_rgb(*_hex("#3F82F8"))
    c.fill()
    cv.check(c, x1 - 15, y0 + 15.5, 8.5, p, "white", 1.8)


def preview(c, t):
    """Prévia do editor: Elegante, depois Convite (roxo → oliva e dourado, a foto entra e o texto é digitado) e,
    no fim, a prévia no celular."""
    tm = K["troca_modelo"]
    mob = out3(prog(t, K["t_mobile"] + 0.1, K["t_mobile"] + 0.55))
    if mob < 1:
        if t < tm:
            ev.prev_elegante(c, A)
        else:
            u = prog(t, tm, tm + 0.3)
            kk = io3(prog(t, K["t_cores"] + 0.05, K["t_cores"] + 0.5))
            foto = out3(prog(t, K["t_fotos"] + 0.05, K["t_fotos"] + 0.5))
            n = int(round(len(ev.TAGLINE) * prog(t, K["t_textos"] + 0.05, K["t_textos"] + 0.6)))
            caret = K["t_textos"] < t < K["t_textos"] + 0.85 and (t * 2.5) % 1 < 0.6
            if u < 1:
                ev.prev_elegante(c, A)
                c.push_group()
                ev.prev_convite(c, A, kk, foto, n, caret)
                c.pop_group_to_source()
                c.paint_with_alpha(out3(u))
            else:
                ev.prev_convite(c, A, kk, foto, n, caret)
    if mob > MIN_P:
        x0, y0, x1, y1 = ev.PREV
        c.save()
        c.rectangle(x0, y0, x1 - x0, y1 - y0)
        c.clip()
        c.rectangle(x0, y0, x1 - x0, y1 - y0)
        c.set_source_rgba(0.93, 0.94, 0.955, mob)
        c.fill()
        ev.prev_celular(c, A, (x0 + x1) / 2, lerp(740, 190, mob), 360, y1)
        c.restore()


def ov_editor(c, t, kw):
    preview(c, t)
    if t >= K["troca_modelo"]:
        desmarca_elegante(c)
        marca_convite(c, prog(t, K["troca_modelo"], K["troca_modelo"] + 0.25))
    p = prog(t, K["t_mobile"] + 0.03, K["t_mobile"] + 0.18)
    if p > 0:                                   # dispositivo: o celular fica selecionado e a largura vira 390px
        fundo, sel = _hex("#F9FBFC"), _hex("#DBEAFC")
        c.rectangle(1010, 118, 37, 31)
        c.set_source_rgb(*fundo)
        c.fill()
        ev.ic(c, "desktop", 1028.5, 133.5, 21, _hex("#ADAFB1"), lw=2.0)
        c.rectangle(1072, 118, 37, 31)
        c.set_source_rgb(*fundo)
        c.fill()
        rrect(c, R_MOBILE[0], R_MOBILE[1], R_MOBILE[2] - R_MOBILE[0], R_MOBILE[3] - R_MOBILE[1], 6)
        c.set_source_rgba(*sel, p)
        c.fill()
        ev.ic(c, "mobile", 1090.5, 133.5, 19, _hex("#4969BC"), lw=2.0)
        c.rectangle(1110, 124, 42, 20)
        c.set_source_rgb(*fundo)
        c.fill()
        ev.tx(c, "390px", 1114, 139, _hex("#A7ABAE"), 12)
    pm = prog(t, K["modal"], K["modal"] + 0.35)
    if pm > MIN_P:                              # modal "QR Code da página pública"
        pw, ph = WSZ["editor"]
        c.rectangle(0, 0, pw, ph)
        c.set_source_rgba(0.06, 0.08, 0.14, 0.5 * out3(pm))
        c.fill()
        mx, my = MODAL
        k = lerp(0.9, 1.0, out3(pm))
        c.save()
        c.translate(mx + 180, my + 235)
        c.scale(k, k)
        c.translate(-(mx + 180), -(my + 235))
        c.push_group()
        ev.modal_qr(c, A, mx, my)
        c.pop_group_to_source()
        c.paint_with_alpha(min(1.0, pm * 2.5))
        c.restore()


def ov_validador(c, t, kw):
    ev.val_camera(c, A, out3(prog(t, K["cam_on"], K["cam_on"] + 0.25)), 1.0 if t >= K["pousa_qr"] else 0.0)
    p = prog(t, K["le"], K["le"] + 0.34)        # a linha de leitura passa pelo QR
    if 0 < p < 1:
        x0, y0, x1, y1 = ev.VAL_CAM
        yy = lerp(y0 + 30, y1 - 30, p)
        c.rectangle(x0 + 40, yy - 1.5, x1 - x0 - 80, 3)
        ev.cor(c, "green", math.sin(PI * p))
        c.fill()
    ev.val_resultado(c, out3(prog(t, K["checkin"], K["checkin"] + 0.3)),
                     prog(t, K["checkin"] + 0.12, K["checkin"] + 0.45))


def ov_painel(c, t, kw):
    ks = [out3(prog(t, t0, t0 + 0.9)) for t0 in (K["conta"], K["conta"] + 0.15, K["pan"] + 0.05, K["pan"] + 0.2)]
    ev.painel_numeros(c, INFO["painel"]["nums"], ks)


def ov_relatorios(c, t, kw):
    for i, (r, _, _) in enumerate(FAN_REL):     # o lugar do cartão que saiu fica vazio
        p = prog(t, K["leque"] + 0.08 * i, K["leque"] + 0.08 * i + 0.2)
        if p > 0:
            rrect(c, r[0], r[1], r[2] - r[0], r[3] - r[1], 10)
            c.set_source_rgba(0.955, 0.965, 0.975, p)
            c.fill_preserve()
            c.set_dash([6, 5])
            c.set_source_rgba(0.8, 0.82, 0.86, p)
            c.set_line_width(1.4)
            c.stroke()
            c.set_dash([])
    d = prog(t, K["leque"] + 0.2, K["leque"] + 0.7)
    if d > 0:
        pw, ph = WSZ["relatorios"]
        c.rectangle(0, 0, pw, ph)
        c.set_source_rgba(0.02, 0.05, 0.16, 0.3 * d)
        c.fill()


OVERLAYS = {"novo": ov_novo, "editor": ov_editor, "validador": ov_validador, "painel": ov_painel,
            "relatorios": ov_relatorios}


def foco_web(c, t, pag, kw):
    """Destaques dourados na página (o resto escurece), como os do celular; kw = px da página por px do vídeo."""
    ativos = []
    for tr in WTRACKS:
        if tr["pag"] != pag:
            continue
        a = out3(prog(t, tr["t_in"], tr["t_in"] + 0.2)) * (1 - prog(t, tr["t_out"] - 0.16, tr["t_out"]))
        if a > MIN_P:
            ativos.append((tr, a, keyed(t, [(k[0], k[1], k[2]) for k in tr["keys"]])))
    if not ativos:
        return
    pw, ph = WSZ[pag]
    pad = 5 * kw
    amax = max(a for _, a, _ in ativos)
    c.save()
    c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
    c.rectangle(0, 0, pw, ph)
    for tr, a, r in ativos:
        rrect(c, r[0] - pad, r[1] - pad, r[2] - r[0] + 2 * pad, r[3] - r[1] + 2 * pad, tr["rad"])
    c.set_source_rgba(0.02, 0.05, 0.16, 0.2 * amax)
    c.fill()
    c.restore()
    for tr, a, r in ativos:
        x0, y0, w_, h_ = r[0] - pad, r[1] - pad, r[2] - r[0] + 2 * pad, r[3] - r[1] + 2 * pad
        for lw, aa in ((24, 0.1), (14, 0.18)):
            rrect(c, x0, y0, w_, h_, tr["rad"])
            col(c, "z_gold", a * aa)
            c.set_line_width(lw * kw)
            c.stroke()
        rrect(c, x0, y0, w_, h_, tr["rad"])
        col(c, "z_gold", a)
        c.set_line_width(5 * kw)
        c.stroke()


def pagina(c, t, pag, ls):
    a, bx, by = cam(t, pag)
    c.save()
    c.translate(bx, by)
    c.scale(a, a)
    c.set_source_surface(WEB[pag], 0, 0)
    c.get_source().set_filter(cairo.FILTER_GOOD)
    c.paint()
    kw = 1 / (ls * a)
    OVERLAYS[pag](c, t, kw)
    foco_web(c, t, pag, kw)
    c.restore()


def draw_laptop(c, t):
    lx, ly, ls = lap_pose(t)
    if lx > W + 10 or ly > H + 10:
        return
    c.save()
    c.translate(lx, ly)
    c.scale(ls, ls)
    c.set_source_surface(LAP, 0, 0)
    c.get_source().set_filter(cairo.FILTER_GOOD)
    c.paint()
    c.rectangle(SCR[0], SCR[1], SCR_W, SCR_H)
    c.clip()
    c.set_source_rgb(0.976, 0.984, 0.988)
    c.paint()
    atual = PAGES[0]
    for pg in PAGES:
        if t >= pg[0]:
            atual = pg
    t0, d, a_, b_ = atual
    if d > 0 and a_ and t < t0 + d:             # navegação: a página nova sobe um pouco e aparece
        u = (t - t0) / d
        pagina(c, t, a_, ls)
        c.push_group()
        c.translate(0, 36 * (1 - out3(u)))
        pagina(c, t, b_, ls)
        c.pop_group_to_source()
        c.paint_with_alpha(out3(u))
    else:
        pagina(c, t, b_, ls)
    g = cairo.LinearGradient(SCR[0], SCR[1], SCR[0] + SCR_W * 0.7, SCR[1] + SCR_H)     # reflexo do vidro
    g.add_color_stop_rgba(0, 1, 1, 1, 0.06)
    g.add_color_stop_rgba(0.5, 1, 1, 1, 0.0)
    c.set_source(g)
    c.paint()
    c.restore()


def cursor_web(c, t):
    for t0, t1, pag, keys in CURSOR:
        if not (t0 <= t <= t1) or pagina_em(t) != pag:
            continue
        a = min(prog(t, t0, t0 + 0.2), 1 - prog(t, t1 - 0.2, t1))
        if a <= MIN_P:
            continue
        x, y = keyed(t, keys)
        vx, vy = web_to_video(t, x, y, pag)
        press = 0.0
        for tk, pg, _ in CLICKS:
            if pg == pag:
                press = max(press, bump(prog(t, tk - 0.06, tk + 0.16)))
                p = prog(t, tk, tk + 0.45)
                if 0 < p < 1:
                    c.arc(vx, vy, lerp(6, 46, out3(p)), 0, TAU)
                    col(c, "z_gold", 0.9 * (1 - p) * a)
                    c.set_line_width(4 * (1 - p) + 1.5)
                    c.stroke()
        c.push_group()
        cv.cursor(c, vx, vy, 0.8 * (1 - 0.15 * press))
        c.pop_group_to_source()
        c.paint_with_alpha(a)


# ───────────────────────────── celular ─────────────────────────────
def tela_cam(c, t):
    """Câmera do celular apontada para o QR Code da página pública: o QR é reconhecido (moldura amarela) e aparece o
    link, que é tocado."""
    c.set_source_rgb(0, 0, 0)
    c.paint()
    vy0, vy1 = 190, 1330
    c.save()
    c.rectangle(0, vy0, FW, vy1 - vy0)
    c.clip()
    g = cairo.LinearGradient(0, vy0, 0, vy1)
    g.add_color_stop_rgb(0, *_hex("#1C2230"))
    g.add_color_stop_rgb(1, *_hex("#0D1017"))
    c.set_source(g)
    c.paint()
    jx, jy = 5 * math.sin(t * 3.1), 4 * math.sin(t * 2.3 + 1)     # a mão treme um pouco
    c.translate(jx, jy)
    rrect(c, -60, 380, 920, 860, 36)            # a tela do notebook (escurecida pelo modal)
    c.set_source_rgba(0.62, 0.66, 0.74, 0.35)
    c.fill()
    shadow(c, 170, 460, 460, 640, 34, 30, 0.45, 14)
    rrect(c, 170, 460, 460, 640, 34)
    c.set_source_rgb(1, 1, 1)
    c.fill()
    rrect(c, 222, 506, 300, 20, 10)
    ev.cor(c, "line")
    c.fill()
    ev.desenha_qr(c, A["qr_pag"], 235, 570, 330)
    for yy, ww in ((950, 340), (990, 220)):
        rrect(c, 400 - ww / 2, yy, ww, 16, 8)
        ev.cor(c, "line")
        c.fill()
    d = out3(prog(t, K["lido"] - 0.14, K["lido"] + 0.16))      # moldura de leitura: fecha em volta do QR
    if d > MIN_P:
        bx0, by0, bx1, by1 = (lerp(60, 215, d), lerp(300, 550, d), lerp(740, 585, d), lerp(1240, 920, d))
        L = 58
        for sx, sy, dx, dy in ((bx0, by0, 1, 1), (bx1, by0, -1, 1), (bx0, by1, 1, -1), (bx1, by1, -1, -1)):
            c.move_to(sx + dx * L, sy)
            c.line_to(sx, sy)
            c.line_to(sx, sy + dy * L)
        col(c, "e_yellow", min(1.0, d * 2))
        c.set_line_width(8)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.set_line_join(cairo.LINE_JOIN_ROUND)
        c.stroke()
    c.restore()
    q = prog(t, K["lido"] + 0.04, K["lido"] + 0.34)             # o link reconhecido (pílula amarela)
    if q > MIN_P:
        x0, y0, x1, y1 = URL_R
        e = max(oback(q, 1.8), 0.01)
        c.save()
        c.translate((x0 + x1) / 2, (y0 + y1) / 2)
        c.scale(e, e)
        c.translate(-(x0 + x1) / 2, -(y0 + y1) / 2)
        rrect(c, x0, y0, x1 - x0, y1 - y0, (y1 - y0) / 2)
        col(c, "e_yellow", min(1.0, q * 3))
        c.fill()
        ev.ic(c, "globe", x0 + 52, (y0 + y1) / 2, 34, (0.1, 0.1, 0.1), a=min(1.0, q * 3), lw=2.2)
        ev.tx(c, "exemplo.com.br", x0 + 86, (y0 + y1) / 2 + 11, (0.08, 0.08, 0.08), 31, True, a=min(1.0, q * 3))
        c.restore()
    ev.tx(c, "VÍDEO", 270, 1418, (0.75, 0.75, 0.75), 25, True, "c", track=2)
    ev.tx(c, "FOTO", 400, 1418, P["e_yellow"], 25, True, "c", track=2)
    ev.tx(c, "RETRATO", 545, 1418, (0.75, 0.75, 0.75), 25, True, "c", track=2)
    c.arc(400, 1560, 80, 0, TAU)
    c.set_source_rgb(1, 1, 1)
    c.set_line_width(7)
    c.stroke()
    c.arc(400, 1560, 66, 0, TAU)
    c.fill()
    for xx in (120, 680):
        c.arc(xx, 1560, 40, 0, TAU)
        c.set_source_rgba(1, 1, 1, 0.18)
        c.fill()
    c.arc(80, 130, 26, 0, TAU)
    c.set_source_rgba(1, 1, 1, 0.22)
    c.fill()


def status_pix(c, t):
    """Situação do Pix: "Aguardando pagamento…" e, na hora, "Pagamento aprovado!"."""
    x0, y0, x1, y1 = ev.R_STATUS_PIX
    w, h = x1 - x0, y1 - y0
    ok = prog(t, K["aprovado"], K["aprovado"] + 0.25)
    if ok < 1:
        ev.caixa(c, x0, y0, w, h, h / 2, fill="amber_bg", borda="amber_bd", lw=2, a=1 - ok)
        c.arc(x0 + 58, y0 + h / 2, 15, t * 7, t * 7 + 4.4)
        ev.cor(c, "amber", 1 - ok)
        c.set_line_width(4.5)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.stroke()
        ev.tx(c, "Aguardando pagamento…", x0 + 92, y0 + h / 2 + 10, ev.C["amber"], 27, True, a=1 - ok)
    if ok > 0:
        e = max(oback(ok, 1.8), 0.01)
        c.save()
        c.translate(x0 + w / 2, y0 + h / 2)
        c.scale(e, e)
        c.translate(-(x0 + w / 2), -(y0 + h / 2))
        ev.caixa(c, x0, y0, w, h, h / 2, fill="mint2", a=min(1.0, ok * 3))
        c.arc(x0 + 58, y0 + h / 2, 22, 0, TAU)
        ev.cor(c, "green", min(1.0, ok * 3))
        c.fill()
        cv.check(c, x0 + 58, y0 + h / 2 + 1, 24, prog(t, K["aprovado"] + 0.05, K["aprovado"] + 0.3), "white", 3.6)
        ev.tx(c, "Pagamento aprovado!", x0 + 96, y0 + h / 2 + 10, ev.C["green3"], 29, True, a=min(1.0, ok * 3))
        c.restore()


def conf(c, t):
    """Confirmação, rolando; quando chega, o check e o selo CONFIRMADO saltam."""
    s = rolagem(t)
    ev.cor(c, "bg")
    c.paint()
    c.set_source_surface(A["conf"], 0, APP_Y - s)
    c.paint()
    if s > 0:                                   # rolando: a barra de status ganha fundo
        c.rectangle(0, 0, FW, APP_Y)
        ev.cor(c, "bg", min(1.0, s / 30))
        c.fill()
    p = prog(t, K["conf"] + 0.1, K["conf"] + 0.55)
    if 0 < p < 1 and s < 1:
        x0, y0, x1, y1 = ev.CONF["check"]
        cx, cy = (x0 + x1) / 2, APP_Y + (y0 + y1) / 2
        c.arc(cx, cy, 101, 0, TAU)
        ev.cor(c, "bg")
        c.fill()
        e = max(oback(p, 2.0), 0.01)
        c.save()
        c.translate(cx, cy)
        c.scale(e, e)
        c.translate(-cx, -cy)
        c.arc(cx, cy, 100, 0, TAU)
        c.clip()
        c.set_source_surface(A["conf"], 0, APP_Y)
        c.paint()
        c.restore()
        c.arc(cx, cy, lerp(70, 170, p), 0, TAU)
        ev.cor(c, "green", 0.5 * (1 - p))
        c.set_line_width(6)
        c.stroke()
    p = prog(t, K["conf"] + 0.32, K["conf"] + 0.7)
    if 0 < p < 1 and s < 1:
        x0, y0, x1, y1 = ev.CONF["confirmado"]
        cx, cy = (x0 + x1) / 2, APP_Y + (y0 + y1) / 2
        c.rectangle(x0 - 14, APP_Y + y0 - 12, x1 - x0 + 28, y1 - y0 + 34)
        c.set_source_rgb(1, 1, 1)
        c.fill()
        k = lerp(1.5, 1.0, out3(p))
        c.save()
        c.translate(cx, cy)
        c.scale(k, k)
        c.translate(-cx, -cy)
        c.rectangle(x0 - 14, APP_Y + y0 - 12, x1 - x0 + 28, y1 - y0 + 34)
        c.clip()
        c.set_source_surface(A["conf"], 0, APP_Y)
        c.paint_with_alpha(min(1.0, p * 2.5))
        c.restore()


def pinta(c, nome, t):
    if nome == "cam":
        tela_cam(c, t)
    elif nome == "form":
        c.set_source_surface(A["form0"], 0, 0)
        c.paint()
        for i, (rx0, ry0, rx1, ry1) in enumerate(ev.FORM_CAMPOS):
            p = prog(t, K["fill"] + 0.07 * i, K["fill"] + 0.07 * i + 0.12)
            if p > MIN_P:
                c.save()
                c.rectangle(rx0 + 3, ry0 + 3, rx1 - rx0 - 6, ry1 - ry0 - 6)
                c.clip()
                c.set_source_surface(A["form"], 0, 0)
                c.paint_with_alpha(p)
                c.restore()
            if 0 < p < 1 or (0 < prog(t, K["fill"] + 0.07 * i - 0.05, K["fill"] + 0.07 * i + 0.17) < 1):
                rrect(c, rx0, ry0, rx1 - rx0, ry1 - ry0, 18)
                ev.cor(c, "navy", 0.9)
                c.set_line_width(3)
                c.stroke()
    elif nome == "pix":
        c.set_source_surface(A["pix"], 0, 0)
        c.paint()
        status_pix(c, t)
    elif nome == "conf":
        conf(c, t)
    else:
        c.set_source_surface(A[nome], 0, 0)
        c.paint()


def conteudo(c, t):
    state = FEV[0][4]
    for t0, d, kind, a, b in FEV:
        if t < t0:
            break
        if t < t0 + d:
            u = (t - t0) / d
            if kind == "sobe":                      # a página abre por cima da câmera
                pinta(c, a, t)
                c.set_source_rgba(0, 0, 0, 0.35 * u)
                c.paint()
                c.save()
                c.translate(0, FH * (1 - out3(u)))
                pinta(c, b, t)
                c.restore()
            elif kind == "lado":                    # navegação: a nova entra da direita e a antiga recua
                e = io3(u)
                c.save()
                c.translate(-FW * 0.25 * e, 0)
                pinta(c, a, t)
                c.set_source_rgba(0, 0, 0, 0.18 * e)
                c.paint()
                c.restore()
                c.save()
                c.translate(FW * (1 - e), 0)
                shadow(c, 0, 0, FW, FH, 0, 30, 0.3, 0)
                pinta(c, b, t)
                c.restore()
            else:                                   # funde: a confirmação aparece com um leve zoom
                pinta(c, a, t)
                k = lerp(1.05, 1.0, out3(u))
                c.save()
                c.translate(FCX, FCY)
                c.scale(k, k)
                c.translate(-FCX, -FCY)
                c.push_group()
                pinta(c, b, t)
                c.pop_group_to_source()
                c.paint_with_alpha(out3(u))
                c.restore()
            return
        state = b
    pinta(c, state, t)


def tela_escura(t):
    st = FEV[0][4]
    for t0, d, _, a, b in FEV:
        if t >= t0 + d * 0.5:
            st = b
    return st in ESCURAS


def barra_status(c, escuro):
    """Barra de status do iPhone (desenhada, sem fundo): hora, sinal, wi-fi e bateria."""
    k = (1, 1, 1) if escuro else (0.07, 0.07, 0.09)
    c.select_font_face("Segoe UI", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    c.set_font_size(29)
    e = c.text_extents("19:42")
    c.move_to(150 - e.x_advance / 2, 48)
    c.set_source_rgb(*k)
    c.show_text("19:42")
    c.new_path()
    x0, yb = 586, 48
    for i in range(4):
        h = 8 + 4.5 * i
        rrect(c, x0 + i * 9, yb - h, 6, h, 1.6)
        c.fill()
    cx, cy = 652, 49
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    for r in (8, 15, 22):
        c.arc(cx, cy, r, -PI * 0.75, -PI * 0.25)
        c.set_line_width(4.2)
        c.stroke()
    c.arc(cx, cy - 1, 2.4, 0, TAU)
    c.fill()
    bx, by = 688, 31
    rrect(c, bx, by, 44, 21, 6)
    c.set_source_rgba(*k, 0.45)
    c.set_line_width(2.2)
    c.stroke()
    rrect(c, bx + 3.5, by + 3.5, 32, 14, 3.5)
    c.set_source_rgb(*k)
    c.fill()
    rrect(c, bx + 46, by + 7, 3.5, 7, 1.5)
    c.set_source_rgba(*k, 0.45)
    c.fill()


def indicador(c, escuro):
    rrect(c, FW / 2 - 135, FH - 24, 270, 9, 4.5)
    c.set_source_rgba(*((1, 1, 1, 0.85) if escuro else (0.05, 0.05, 0.07, 0.8)))
    c.fill()


def tela(c, t):
    conteudo(c, t)
    esc = tela_escura(t)
    barra_status(c, esc)
    indicador(c, esc)


def efeitos_fone(c, t):
    ativos = []
    for tr in FTRACKS:
        a = out3(prog(t, tr["t_in"], tr["t_in"] + 0.2)) * (1 - prog(t, tr["t_out"] - 0.16, tr["t_out"]))
        if a > MIN_P:
            ativos.append((tr, a, keyed(t, [(k[0], k[1], k[2]) for k in tr["keys"]])))
    if ativos:
        amax = max(a for _, a, _ in ativos)
        c.save()
        c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        c.rectangle(-50, -50, FW + 100, FH + 100)
        for tr, a, r in ativos:
            rrect(c, r[0] - 8, r[1] - 8, r[2] - r[0] + 16, r[3] - r[1] + 16, tr["rad"])
        c.set_source_rgba(0.02, 0.05, 0.16, 0.24 * amax)
        c.fill()
        c.restore()
        for tr, a, r in ativos:
            zv.foco(c, r, a, tr["rad"])
    for tk, (fx_, fy_) in TAPS:                 # toques: o dedo chega, aperta e solta uma onda dourada
        p = prog(t, tk - 0.02, tk + 0.55)
        if 0 < p < 1:
            c.arc(fx_, fy_, lerp(30, 150, out3(p)), 0, TAU)
            col(c, "z_gold", 0.85 * (1 - p))
            c.set_line_width(10 * (1 - p) + 2)
            c.stroke()
        vis = out3(prog(t, tk - 0.3, tk - 0.1)) * (1 - prog(t, tk + 0.16, tk + 0.36))
        if vis <= MIN_P:
            continue
        press = bump(prog(t, tk - 0.05, tk + 0.17))
        ent = 1 - out3(prog(t, tk - 0.3, tk - 0.06))
        rd = 42 * (1 - 0.25 * press)
        c.arc(fx_ + 70 * ent, fy_ + 60 * ent, rd, 0, TAU)
        c.set_source_rgba(1, 1, 1, 0.62 * vis)
        c.fill_preserve()
        c.set_source_rgba(*P["z_ink"], 0.55 * vis)
        c.set_line_width(5)
        c.stroke()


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


def iphone(c, t, pose, conteudo_fn=None):
    """iPhone em vetor (a mesma moldura do Cúria Zap); conteudo_fn: tela fixa (capa)."""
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
    for lado, ya, yb in zv.BOTOES:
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
    if conteudo_fn:
        conteudo_fn(c)
    else:
        tela(c, t)
        efeitos_fone(c, t)
        reflexo(c, t)
    c.restore()
    c.restore()


# ───────────────────────────── peças soltas: paróquia, valor, ficha, QR e leque ─────────────────────────────
def paroquia(c, t):
    """Cartão da paróquia: o valor do Pix chega ("+ R$ 185,00 recebido"), o rodapé "Pix dinâmico" com a logo da
    Cresol (discreto, quando a fala diz "Pix dinâmico") e um selo pequeno GRÁTIS."""
    t0, t1 = K["card_in"], K["card_out"]
    if t < t0 or t > t1 + 0.35:
        return
    p = prog(t, t0, t0 + 0.5)
    sai = prog(t, t1, t1 + 0.32)
    a = min(1.0, p * 2.5) * (1 - sai)
    if a <= MIN_P:
        return
    x0, y0, w, h = PAR
    k = max(oback(p, 1.5) if p < 1 else 1.0, 0.01) * lerp(1.0, 0.85, in3(sai))
    c.save()
    c.translate(x0 + w / 2, y0 + h / 2)
    c.scale(k, k)
    c.translate(-w / 2, -h / 2)
    c.push_group()
    ext = io3(prog(t, K["dinamico"], K["dinamico"] + 0.45))
    hh = h + PAR_RODAPE * ext
    shadow(c, 0, 0, w, hh, 34, 30, 0.35, 16)
    rrect(c, 0, 0, w, hh, 34)
    c.set_source_rgb(1, 1, 1)
    c.fill()
    if ext > 0:                                 # rodapé: "Pix dinâmico" + logo da Cresol, sem exagero
        fa = prog(t, K["dinamico"] + 0.12, K["dinamico"] + 0.5)
        dy = 14 * (1 - out3(fa))
        c.save()
        rrect(c, 0, 0, w, hh, 34)
        c.clip()
        c.rectangle(36, h - 8, w - 72, 2)
        ev.cor(c, "line")
        c.fill()
        cy = h + PAR_RODAPE / 2 - 4 + dy
        font(c, 26)
        text(c, "em parceria com a", 44, cy + 9, "z_sub", fa)
        pu = 1 + 0.1 * bump(prog(t, K["cresol"], K["cresol"] + 0.5))
        c.translate(w - 36 - crl.LARG_V * CRESOL_H / 2, cy)
        c.scale(pu, pu)
        crl.vertical(c, 0, -CRESOL_H / 2, CRESOL_H, "cor", fa)
        c.restore()
    c.arc(86, 92, 50, 0, TAU)
    col(c, "z_ink")
    c.fill()
    ev.ic(c, "church", 86, 90, 56, (1, 1, 1), lw=2.0)
    font(c, 28, bold=True)
    fs = min(28.0, 28.0 * (w - 158 - 34) / adv(c, ev.PAROQUIA))
    font(c, fs, bold=True)
    text(c, ev.PAROQUIA, 158, 92 + fs * 0.36, "z_ink")
    c.rectangle(36, 170, w - 72, 2)
    ev.cor(c, "line")
    c.fill()
    q = prog(t, K["chega"] - 0.05, K["chega"] + 0.35)
    if q > 0:
        sc = max(oback(q, 2.0), 0.01)
        c.save()
        c.translate(44, 266)
        c.scale(sc, sc)
        font(c, 66, bold=True)
        text(c, "+ R$ 185,00", 0, 0, "e_excel", min(1.0, q * 3))
        c.restore()
        font(c, 28)
        text(c, "recebido", 47, 314, "z_sub", min(1.0, q * 2))
        r = prog(t, K["chega"], K["chega"] + 0.6)
        if 0 < r < 1:
            c.arc(210, 240, lerp(40, 240, out3(r)), 0, TAU)
            col(c, "e_excel", 0.4 * (1 - r))
            c.set_line_width(6)
            c.stroke()
    g = prog(t, K["gratis"], K["gratis"] + 0.4)
    if g > 0:                                   # selo GRÁTIS, pequeno, no canto de cima do cartão
        e = max(oback(g, 2.2), 0.01)
        c.save()
        c.translate(w - 78, 4)
        c.rotate(-0.12)
        c.scale(e, e)
        font(c, 22, bold=True)
        bw = adv(c, "GRÁTIS") + 70
        shadow(c, -bw / 2, -24, bw, 48, 24, 12, 0.25, 6)
        rrect(c, -bw / 2, -24, bw, 48, 24)
        col(c, "e_excel")
        c.fill()
        cv.check(c, -bw / 2 + 26, 1, 20, 1.0, "white", 3.4)
        text(c, "GRÁTIS", -bw / 2 + 46, 8, "white")
        c.restore()
    c.pop_group_to_source()
    c.paint_with_alpha(a)
    c.restore()


def pix_parceria(c, t):
    """Inscrição, na tela do Pix: cartão "Pix dinâmico gratuito, em parceria com a" + logo da Cresol, ao lado do celular."""
    t0, t1 = K["foco_pix"], K["pix_sai"]
    if t < t0 or t > t1 + 0.35:
        return
    p = prog(t, t0, t0 + 0.5)
    sai = prog(t, t1, t1 + 0.3)
    a = min(1.0, p * 2.5) * (1 - sai)
    if a <= MIN_P:
        return
    x0, y0, w, h = PIXP
    k = max(oback(p, 1.5) if p < 1 else 1.0, 0.01) * lerp(1.0, 0.9, in3(sai))
    c.save()
    c.translate(x0 + w / 2, y0 + h / 2)
    c.scale(k, k)
    c.translate(-w / 2, -h / 2)
    c.push_group()
    shadow(c, 0, 0, w, h, 30, 30, 0.35, 16)
    rrect(c, 0, 0, w, h, 30)
    c.set_source_rgb(1, 1, 1)
    c.fill()
    font(c, 30, bold=True)
    text(c, "Pix dinâmico gratuito", w / 2, 60, "z_ink", 1.0, "c")
    font(c, 24)
    text(c, "em parceria com a", w / 2, 100, "z_sub", 1.0, "c")
    crl.vertical(c, w / 2, 124, 98)
    c.pop_group_to_source()
    c.paint_with_alpha(a)
    c.restore()


def voo_pix(c, t):
    """O valor sai do celular e voa até o cartão da paróquia."""
    t0, t1 = K["voa_pix"], K["chega"]
    if t < t0 or t > t1 + 0.12:
        return
    e = io3(prog(t, t0, t1))
    x0, y0 = flat_to_video(phone_pose(t0), FW / 2, 760)
    x1, y1 = PAR[0] + 210, PAR[1] + 240
    x = lerp(x0, x1, e)
    y = lerp(y0, y1, e) - 130 * math.sin(PI * e)
    k = lerp(0.75, 1.0, e)
    a = min(1.0, (t - t0) * 6) * (1 - prog(t, t1 - 0.02, t1 + 0.12))
    for j in range(1, 6):                       # rastro
        ej = io3(prog(t - 0.035 * j, t0, t1))
        if ej <= 0:
            continue
        xj, yj = lerp(x0, x1, ej), lerp(y0, y1, ej) - 130 * math.sin(PI * ej)
        c.arc(xj, yj, 9 - j, 0, TAU)
        col(c, "e_excel", 0.5 * a * (1 - j / 6))
        c.fill()
    c.save()
    c.translate(x, y)
    c.scale(k, k)
    c.push_group()
    shadow(c, -128, -36, 256, 72, 36, 18, 0.35, 10)
    rrect(c, -128, -36, 256, 72, 36)
    col(c, "e_excel")
    c.fill()
    ev.ic(c, "pix", -84, 0, 34, (1, 1, 1), lw=2.2)
    font(c, 31, bold=True)
    text(c, "R$ 185,00", -56, 11, "white")
    c.pop_group_to_source()
    c.paint_with_alpha(a)
    c.restore()


def ficha_pdf(c, t):
    """A ficha de inscrição em PDF sai de trás do celular e fica ao lado, com a etiqueta do e-mail e do PDF."""
    t0, t1 = K["ficha"], K["ficha_out"]
    if t < t0 or t > t1 + 0.45:
        return
    p = io3(prog(t, t0, t0 + 0.6))
    q = io3(prog(t, t1, t1 + 0.42))
    ox, oy = flat_to_video(phone_pose(t), FW / 2, FH * 0.45)
    fx, fy, fs = FICHA_POS
    x = lerp(ox, fx, p) + 760 * q
    y = lerp(oy, fy, p) - 40 * q
    s = lerp(0.2, fs, p)
    rot = lerp(-0.12, 0.035, p) + 0.12 * q
    a = min(1.0, p * 3) * (1 - q)
    if a <= MIN_P:
        return
    fw, fh = ev.FICHA_W, ev.FICHA_H
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.scale(s, s)
    c.push_group()
    shadow(c, -fw / 2, -fh / 2, fw, fh, 24, 50, 0.4, 30)
    c.set_source_surface(A["ficha"], -fw / 2, -fh / 2)
    c.get_source().set_filter(cairo.FILTER_GOOD)
    c.paint()
    rrect(c, fw / 2 - 250, -fh / 2 - 40, 210, 100, 22)      # etiqueta "PDF" no canto
    col(c, "e_pdf")
    c.fill()
    ev.tx(c, "PDF", fw / 2 - 145, -fh / 2 + 36, (1, 1, 1), 64, True, "c")
    c.pop_group_to_source()
    c.paint_with_alpha(a)
    c.restore()
    lab = "Também no e-mail e na ficha em PDF"
    font(c, 25, bold=True)
    wl = adv(c, lab) + 64 + 34
    c.push_group()
    zv.chip(c, fx - wl / 2, fy + ev.FICHA_H * fs / 2 + 64, lab, "mail", "z_blue", t, t0 + 0.45, size=25, h=64)
    c.pop_group_to_source()
    c.paint_with_alpha(1 - q)


def voo_qr(c, t):
    """O QR do ingresso sai do celular e voa até a câmera do Validador."""
    t0, t1 = K["voa_qr"], K["pousa_qr"]
    if t < t0 or t > t1:
        return
    e = io3(prog(t, t0, t1))
    q = ROLA["qr_fone"]
    pose = phone_pose(t)
    x0, y0 = flat_to_video(pose, (q[0] + q[2]) / 2, (q[1] + q[3]) / 2)
    s0 = pose[2] * (q[2] - q[0])
    vx0, vy0, vx1, vy1 = ev.VAL_CAM
    x1, y1 = web_to_video(t, (vx0 + vx1) / 2, (vy0 + vy1) / 2, "validador")
    s1 = 146 * escala_web(t, "validador")
    x = lerp(x0, x1, e)
    y = lerp(y0, y1, e) - 150 * math.sin(PI * e)
    lado = lerp(s0, s1, e)
    c.save()
    c.translate(x, y)
    c.rotate(0.3 * math.sin(PI * e))
    rrect(c, -lado / 2, -lado / 2, lado, lado, lado * 0.06)
    c.set_source_rgb(1, 1, 1)
    c.fill_preserve()
    col(c, "z_gold", 0.9)
    c.set_line_width(3)
    c.stroke()
    m = lado * 0.06
    ev.desenha_qr(c, A["qr_ing"], -lado / 2 + m, -lado / 2 + m, lado - 2 * m)
    c.restore()


def leque(c, t):
    """Os cartões dos relatórios saem da página e se abrem em leque; os selos PDF e Excel pulsam na fala."""
    t0 = K["leque"]
    if t < t0 or t > K["int_out"] + 0.45:
        return
    sai = io3(prog(t, K["int_out"], K["int_out"] + 0.4))
    for i, ((r, pdf, xls), surf) in enumerate(zip(FAN_REL, FAN)):
        ti = t0 + 0.08 * i
        p = prog(t, ti, ti + 0.62)
        if p <= 0:
            continue
        e = io3(p)
        cxw, cyw = (r[0] + r[2]) / 2, (r[1] + r[3]) / 2
        sx, sy = web_to_video(ti, cxw, cyw, "relatorios")
        s0 = escala_web(ti, "relatorios")
        fx, fy, ang = FAN_POS[i]
        x = lerp(sx, fx, e)
        y = lerp(sy, fy, e) - 70 * math.sin(PI * e) - 900 * in3(sai)
        s = lerp(s0, FAN_S, e) * (1 + 0.04 * bump(prog(t, ti + 0.5, ti + 0.8)))
        a = min(1.0, p * 4) * (1 - sai)
        if a <= MIN_P:
            continue
        w, h = r[2] - r[0], r[3] - r[1]
        c.save()
        c.translate(x, y)
        c.rotate(math.radians(ang) * e)
        c.scale(s, s)
        c.push_group()
        shadow(c, -w / 2, -h / 2, w, h, 12, 26, 0.35, 14)
        c.save()
        rrect(c, -w / 2, -h / 2, w, h, 12)
        c.clip()
        c.set_source_surface(surf, -w / 2, -h / 2)
        c.get_source().set_filter(cairo.FILTER_GOOD)
        c.paint()
        c.restore()
        for b, tk, cor_, lab in ((pdf, K["pdf"], "e_pdf", "PDF"), (xls, K["excel"], "e_excel", "Excel")):
            qq = prog(t, tk + 0.05 * i, tk + 0.05 * i + 0.35)       # o selo acende na cor e salta
            if qq <= 0:
                continue
            bx, by = (b[0] + b[2]) / 2 - cxw, (b[1] + b[3]) / 2 - cyw
            bw, bh = b[2] - b[0], b[3] - b[1]
            wv = prog(t, tk + 0.05 * i, tk + 0.05 * i + 0.6)
            if 0 < wv < 1:
                g_ = lerp(2, 18, out3(wv))
                rrect(c, bx - bw / 2 - g_, by - bh / 2 - g_, bw + 2 * g_, bh + 2 * g_, 6 + g_ / 2)
                col(c, cor_, 0.7 * (1 - wv))
                c.set_line_width(2.5)
                c.stroke()
            e = lerp(1.0, 1.12, out3(qq)) + 0.22 * bump(qq)
            c.save()
            c.translate(bx, by)
            c.scale(e, e)
            rrect(c, -bw / 2, -bh / 2, bw, bh, 5)
            col(c, cor_, min(1.0, qq * 3))
            c.fill()
            ev.tx(c, lab, 0, 3.8, (1, 1, 1), 10.5, True, "c", a=min(1.0, qq * 3))
            c.restore()
        c.pop_group_to_source()
        c.paint_with_alpha(a)
        c.restore()


# ───────────────────────────── integração ─────────────────────────────
def ligacao(c, t, p0, p1, t_in, forte, a):
    la = out3(prog(t, t_in, t_in + 0.45)) * a
    if la <= MIN_P:
        return None
    (x0, y0), (x1, y1) = p0, p1
    xm, ym = (x0 + x1) / 2, (y0 + y1) / 2 - 46

    def pt(u):
        mu = 1 - u
        return (mu * mu * x0 + 2 * mu * u * xm + u * u * x1, mu * mu * y0 + 2 * mu * u * ym + u * u * y1)

    um = out3(prog(t, t_in, t_in + 0.5))
    pts = [pt(um * i / 40) for i in range(41)]
    c.move_to(*pts[0])
    for q in pts[1:]:
        c.line_to(*q)
    c.set_dash([10, 10] if forte else [5, 11], -t * 60)
    col(c, "white", (0.6 if forte else 0.42) * la)
    c.set_line_width(4 if forte else 3)
    c.stroke()
    c.set_dash([])
    for j in range(3 if forte else 2):
        u = (t * 0.75 + j / 3) % 1
        x, y = pt(u * um)
        c.arc(x, y, 9 if forte else 7, 0, TAU)
        col(c, "z_green", la * math.sin(PI * u))
        c.fill()
        if forte:
            u = 1 - (t * 0.75 + j / 3 + 0.17) % 1
            x, y = pt(u * um)
            c.arc(x, y, 7, 0, TAU)
            col(c, "z_orange", la * math.sin(PI * u))
            c.fill()
    return pt(0.5), la


def cartao_int(c, t, cxy, w, h, t0, a, desenha):
    p = prog(t, t0, t0 + 0.5)
    if p <= MIN_P or a <= MIN_P:
        return
    e = max(oback(p, 1.5), 0.01)
    c.save()
    c.translate(*cxy)
    c.scale(e, e)
    c.push_group()
    shadow(c, -w / 2, -h / 2, w, h, 30, 30, 0.35, 16)
    rrect(c, -w / 2, -h / 2, w, h, 30)
    c.set_source_rgb(1, 1, 1)
    c.fill()
    desenha(c)
    c.pop_group_to_source()
    c.paint_with_alpha(min(1.0, p * 2.5) * a)
    c.restore()


def produtos_festa(c, t, a):
    """Os produtos da festa comprados na inscrição, com o ticket em QR para retirar no evento."""
    p = prog(t, K["produtos"], K["produtos"] + 0.5)
    if p <= MIN_P or a <= MIN_P:
        return
    e = out3(p)
    x0, y0, w, h = INT_R[0] - 170, INT_R[1] + 122, 340, 226
    c.save()
    c.translate(0, -110 * (1 - e))
    c.push_group()
    shadow(c, x0, y0, w, h, 20, 22, 0.3, 12)
    ev.caixa(c, x0, y0, w, h, 20, fill="org_bg", borda="org_bd", lw=2)
    c.save()
    ev.topo_arred(c, x0 + 1, y0 + 1, w - 2, 52, 19)
    ev.cor(c, "org_hd")
    c.fill()
    c.restore()
    ev.ic(c, "bag", x0 + 30, y0 + 27, 22, "org_tx", lw=2.2)
    ev.tx(c, "PRODUTOS DA FESTA", x0 + 52, y0 + 34, ev.C["org_tx"], 18, True, track=1.5)
    ev.caixa(c, x0 + 20, y0 + 72, 132, 132, 12, fill="white", borda="line", lw=1.5)
    ev.desenha_qr(c, A["qr_tkt"], x0 + 31, y0 + 83, 110)
    ev.tx(c, "Camiseta do", x0 + 170, y0 + 104, ev.C["ink"], 21, True)
    ev.tx(c, "acampamento", x0 + 170, y0 + 130, ev.C["ink"], 21, True)
    ev.tx(c, "Retire no evento", x0 + 170, y0 + 160, ev.C["org_tx"], 18, True)
    ev.caixa(c, x0 + 170, y0 + 174, 116, 32, 16, fill="mint2")
    ev.tx(c, "Disponível", x0 + 228, y0 + 196, ev.C["green3"], 15, True, "c")
    c.pop_group_to_source()
    c.paint_with_alpha(min(1.0, p * 2.5) * a)
    c.restore()


def integracao(c, t):
    """Cúria Eventos no meio, ligado direto ao Cúria Online; o Cúria Festa entra com a pílula "Opcional" e, dele, os
    produtos da festa (só logos e esse bloco, sem telas do Festa)."""
    if t < K["int"] or t >= K["sw2"]:
        return
    a = 1 - prog(t, K["sw2"] - 0.3, K["sw2"] - 0.05)
    c.push_group()
    ty = 230 if VERT else 110
    pg_ = ("m_cresolg", "m_cresolg2") if CRESOL else ("z_blue", "z_blue2")
    pill(c, W / 2, ty, "INTEGRAÇÃO", pg_[0], pg_[1], t, K["int"], size=26 if VERT else 24, align="c")
    head_lines(c, ["Tudo integrado"], W / 2, ty + 140, 74 if VERT else 64, 76, "white", t, K["int"] + 0.1,
               align="c")
    c.pop_group_to_source()
    c.paint_with_alpha(a)
    ex, ey = INT_C
    if VERT:
        lk = ligacao(c, t, (ex, ey - 110), (INT_L[0], INT_L[1] + 162), K["online"], True, a)
    else:
        lk = ligacao(c, t, (ex - 238, ey), (INT_L[0] + 165, INT_L[1]), K["online"], True, a)
    if lk:                                      # selo de sincronização no meio da ligação com o Cúria Online
        (bx, by), la = lk
        es = max(oback(prog(t, K["online"] + 0.3, K["online"] + 0.75), 1.8), 0.01)
        c.save()
        c.translate(bx, by)
        c.scale(es, es)
        c.arc(0, 0, 40, 0, TAU)
        col(c, "white", la)
        c.fill()
        c.arc(0, 0, 40, 0, TAU)
        col(c, "z_orange", la)
        c.set_line_width(5)
        c.stroke()
        ok = prog(t, K["online"] + 0.75, K["online"] + 1.1)
        c.save()
        c.rotate(t * 2.6)
        c.scale(1.6, 1.6)
        c.push_group()
        _ICON_ZAP(c, "refresh", 0, 0, "z_orange2")
        c.pop_group_to_source()
        c.paint_with_alpha(la * (1 - ok))
        c.restore()
        if ok > MIN_P:
            cv.check(c, 0, 1, 46, out3(ok), "z_green2", 6.5, la)
        c.restore()
    if VERT:
        lk = ligacao(c, t, (ex, ey + 110), (INT_R[0], INT_R[1] - 102), K["festa"], False, a)
    else:
        lk = ligacao(c, t, (ex + 238, ey), (INT_R[0] - 180, INT_R[1]), K["festa"], False, a)
    produtos_festa(c, t, a)
    cartao_int(c, t, INT_C, 470, 216, K["int"], a,
               lambda cc: (ev.logo_ev(cc, A, -200, -62, 0.5),
                           ev_brilho(cc, -200, -62, 0.5, prog(t, K["int"] + 0.5, K["int"] + 1.2))))
    gw, gh = cm.GEO["tamanho"]
    cartao_int(c, t, INT_L, 300, 320, K["online"], a,
               lambda cc: (cm.logo_v(cc, -gw * 0.46 / 2, -gh * 0.46 / 2, 0.46),
                           cm.brilho_logo(cc, -gw * 0.46 / 2, -gh * 0.46 / 2, 0.46,
                                          prog(t, K["online"] + 0.5, K["online"] + 1.2))))
    cartao_int(c, t, INT_R, 360, 200, K["festa"], a,
               lambda cc: fv.festa_logo(cc, -471 * 0.62 / 2, -178 * 0.62 / 2, 0.62))
    if lk:                                      # pílula "Opcional" na ligação com o Cúria Festa
        (bx, by), la = lk
        q = prog(t, K["festa"] + 0.2, K["festa"] + 0.55)
        if q > MIN_P:
            e = max(oback(q, 2.0), 0.01)
            font(c, 22, bold=True)
            pw_ = adv(c, "Opcional") + 40
            c.save()
            c.translate(*((bx + pw_ / 2 + 34, by) if VERT else (bx, by - 46)))
            c.scale(e, e)
            rrect(c, -pw_ / 2, -22, pw_, 44, 22)
            c.set_source_rgba(1, 1, 1, la * min(1.0, q * 3))
            c.fill_preserve()
            col(c, "z_orange", la * min(1.0, q * 3))
            c.set_line_width(3)
            c.stroke()
            text(c, "Opcional", 0, 8, "z_orange2", la * min(1.0, q * 3), align="c")
            c.restore()


# ───────────────────────────── coluna de texto ─────────────────────────────
_SRC = {}


def palco_xy(x, y):
    """Ponto do palco 16:9 na tela (no vertical, o palco fica embaixo do texto)."""
    if not VERT:
        return x, y
    return W / 2 + PALCO_S * (x - PALCO_CX), PALCO_Y + PALCO_S * (y - PALCO_CY)


def chip_src(src, tc):
    if src is None:
        return None
    if VERT:
        p = _chip_src(src, tc)
        return palco_xy(*p)
    return _chip_src(src, tc)


def _chip_src(src, tc):
    if src is None:
        return None
    key = (repr(src), round(tc, 3))
    if key not in _SRC:
        kind, v = src
        if kind == "w":
            _SRC[key] = web_to_video(tc, (v[0] + v[2]) / 2, (v[1] + v[3]) / 2)
        elif kind == "f":
            _SRC[key] = flat_to_video(phone_pose(tc), (v[0] + v[2]) / 2, (v[1] + v[3]) / 2)
        else:
            _SRC[key] = v
    return _SRC[key]


def sections(c, t):
    for s in SECTIONS:
        t0, t1 = s["t0"], s["t1"]
        if t < t0 or t > t1:
            continue
        a = 1 - prog(t, t1 - 0.25, t1)
        if a <= MIN_P:
            continue
        base = 74 if VERT else 64
        tx = TX_V if VERT else TX_L
        font(c, base, bold=True)
        size = min(base, base * (TX_MAXW_V if VERT else TX_MAXW) / max(adv(c, ln) for ln in s["head"]))
        n = len(s["chips"])
        slot = 82 if VERT else 88
        alt = size * (1.02 + 1.18 * (len(s["head"]) - 1))
        block = 49 + 34 + alt + 46 + n * slot
        top = TX_TOPO_V if VERT else (H - block) / 2 + 10
        c.push_group()
        c.translate(-60 * prog(t, t1 - 0.25, t1), 0)
        g_ = ("m_cresolg", "m_cresolg2") if CRESOL else s["g"]
        pill(c, tx, top, s["tag"], g_[0], g_[1], t, t0, size=26 if VERT else 24)
        head_lines(c, s["head"], tx, top + 49 + 34 + size * 0.8, size, size * 1.18, "white", t, t0 + 0.1)
        y = top + 49 + 34 + alt + 46 + 36
        for k, (tc, ic_, label, icol, src) in enumerate(s["chips"]):
            if CRESOL and ic_ == "cresol":       # a logo já está no cartão da paróquia: não repetir no quadro
                ic_, icol = "check", "m_cresolg"
            zv.chip(c, tx, y + k * slot, label, ic_, icol, t, tc, size=s.get("size", 29), src=chip_src(src, tc),
                    light=CRESOL)
        c.pop_group_to_source()
        c.paint_with_alpha(a)


# ───────────────────────────── marca Cúria Online, abertura e encerramento ─────────────────────────────
CL_S, CL_TOPO = zv.CL_S, zv.CL_TOPO
CL_FIM_S, CL_FIM_TOPO = zv.CL_FIM_S, zv.CL_FIM_TOPO


def apresenta(c, t, a=1.0, dy=0.0):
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
    if t >= K["voa"] + 0.62:
        return
    w, h = cm.GEO["tamanho"]
    x, y = W / 2 - w * CL_S / 2, CL_TOPO
    cxl, cyl = cm.GEO["centro"]
    v = io3(prog(t, K["voa"], K["voa"] + 0.6))
    gl = prog(t, K["c_toque"], K["c_toque"] + 0.6) * (1 - v)
    if gl > MIN_P:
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
    wf = FIM["fala"]["palavras"]
    yb = y1 + h * CL_FIM_S + 92
    it = [(s_, FIM["M"] + wf[2 + k]["ini"], cor_, True) for k, (s_, cor_) in enumerate(
        [("Missão", "z_ink"), ("de", "z_ink"), ("servir", "z_orange2"), ("a", "z_orange2"), ("Igreja", "z_orange2")])]
    synced_words(c, it, W / 2, yb, 62, t)
    q = prog(t, FIM["M"] + wf[-1]["ini"] + 0.15, FIM["M"] + wf[-1]["ini"] + 0.75)
    if q > MIN_P:
        L = 300 * out3(q)
        c.move_to(W / 2 - L, yb + 34)
        c.line_to(W / 2 + L, yb + 34)
        col(c, "z_orange", 0.9)
        c.set_line_width(4)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.stroke()


EV_S, EV_Y = 1.15, 392            # logo do Cúria Eventos na abertura (escala e topo)
if VERT:
    EV_S, EV_Y = 1.15, H / 2 - 142


def intro(c, t):
    """Abertura: "Cúria Online apresenta" e o logo do Cúria Eventos se monta no centro."""
    if t >= K["sw1"] + 0.1:
        return
    curia_abertura(c, t)
    f0 = K["ev_in"]
    if t < f0:
        return
    x = W / 2 - 400 * EV_S
    gl = prog(t, f0, f0 + 0.5)
    glow(c, W / 2, EV_Y + 247 * EV_S * 0.45, 520, "white" if CRESOL else "z_orange", (0.1 if CRESOL else 0.16) * gl)
    logo_ev_anim(c, x, EV_Y, EV_S, t, f0)
    ev_brilho(c, x, EV_Y, EV_S, prog(t, f0 + 1.3, f0 + 1.95))


def outro(c, t):
    """Encerramento do produto: o logo, "Inscrição, pagamento e presença num só lugar" e as etiquetas resumo."""
    if t < K["sw2"]:
        return
    sai = prog(t, K["fim"], K["fim"] + 0.35)
    if sai >= 1:
        return
    c.push_group()
    c.translate(-90 * io3(sai), 330 if VERT else 0)
    s = 1.05
    lx, ly = W / 2 - 400 * s, 130
    glow(c, W / 2, ly + 247 * s * 0.5, 520, "white" if CRESOL else "z_orange",
         (0.08 if CRESOL else 0.12) * prog(t, K["ev_fim"], K["ev_fim"] + 0.6))
    logo_ev_anim(c, lx, ly, s, t, K["ev_fim"])
    w_ = FALAS[7]["palavras"]
    ev_brilho(c, lx, ly, s, prog(t, M[7] + w_[1]["ini"] + 0.5, M[7] + w_[1]["ini"] + 1.15))
    it = [(s_, M[7] + w_[2 + j]["ini"], "white" if CRESOL else "z_ink", True) for j, s_ in enumerate(
        ["Inscrição,", "pagamento", "e", "presença"])]
    it2 = [(s_, M[7] + w_[6 + j]["ini"], "m_clara" if CRESOL else "z_orange2", True)
           for j, s_ in enumerate(["num", "só", "lugar"])]
    synced_words(c, it, W / 2, 545, 54, t)
    synced_words(c, it2, W / 2, 620, 54, t)
    q = prog(t, M[7] + w_[-1]["fim"] - 0.1, M[7] + w_[-1]["fim"] + 0.5)
    if q > MIN_P:
        L = 200 * out3(q)
        c.move_to(W / 2 - L, 656)
        c.line_to(W / 2 + L, 656)
        col(c, "m_clara" if CRESOL else "z_orange", 0.9)
        c.set_line_width(4)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.stroke()
    chips = [(M[7] + w_[2]["ini"] + 0.1, "layout", "Página pública", "z_violet"),
             (M[7] + w_[3]["ini"] + 0.1, "pix", "Pix dinâmico gratuito", "z_teal"),
             (M[7] + w_[5]["ini"] + 0.1, "qr", "Check-in por QR Code", "z_blue")]
    font(c, 27, bold=True)
    hh = 66
    ws = [adv(c, lab) + hh + 34 for _, _, lab, _ in chips]
    gap = 28
    x = W / 2 - (sum(ws) + gap * (len(ws) - 1)) / 2
    for k, ((tc, ic_, lab, cc), wc) in enumerate(zip(chips, ws)):
        if VERT:   # uma etiqueta por linha, centradas
            zv.chip(c, W / 2 - wc / 2, 790 + k * 84, lab, ic_, cc, t, tc, size=27, light=True, h=hh)
        else:
            zv.chip(c, x, 780, lab, ic_, cc, t, tc, size=27, light=True, h=hh)
        x += wc + gap
    ypar = 790 + 2 * 84 + 128 if VERT else 922
    q = prog(t, chips[1][0] + 0.35, chips[1][0] + 0.8)      # embaixo: "Em parceria com a" + logo da Cresol
    if q > MIN_P:
        font(c, 30)
        wt = adv(c, "Em parceria com a")
        hl = 92
        wl = crl.LARG_V * hl
        x = W / 2 - (wt + 22 + wl) / 2
        c.save()
        c.translate(0, 14 * (1 - out3(q)))
        text(c, "Em parceria com a", x, ypar, "m_clara" if CRESOL else "z_sub", min(1.0, q * 2))
        crl.vertical(c, x + wt + 22 + wl / 2, ypar - 10 - hl / 2 - 4, hl, "branco" if CRESOL else "cor",
                     min(1.0, q * 2))
        c.restore()
    c.pop_group_to_source()
    c.paint_with_alpha(1 - sai)


# ───────────────────────────── fundo ─────────────────────────────
def navy_now(t):
    return K["sw1"] <= t < K["sw2"]


def glow_v(c, x, y, r, *a):
    """glow com x e y do 16:9, levados para a mesma proporção da tela (no vertical)."""
    if VERT:
        x, y = x * W / HW, y * H / HH
    glow(c, x, y, r, *a)


def lar_ini():
    return K["ev_in"] - 0.25


def lar_centro():
    """Onde o laranja nasce: no meio do logo do Cúria Eventos, que se monta ali."""
    return W / 2, EV_Y + 247 * EV_S * 0.5


def fim_centro():
    _, h = cm.GEO["tamanho"]
    return W / 2, CL_FIM_TOPO + h * CL_FIM_S / 2


def bg(c, t):
    if not CRESOL:
        bg_cor(c, t, navy_now(t))
        return
    t0, t1 = lar_ini(), K["fim"]   # versão Cresol: laranja da logo do Eventos até o encerramento da marca
    R = math.hypot(W, H) * 1.05
    if t0 <= t < t0 + LAR_D:       # o laranja se abre em círculo a partir do logo
        bg_cor(c, t, False)
        c.save()
        c.arc(*lar_centro(), max(1.0, R * io3(prog(t, t0, t0 + LAR_D))), 0, TAU)
        c.clip()
        bg_cor(c, t, True)
        c.restore()
    elif t1 <= t < t1 + LAR_D:     # e o claro volta em círculo para o encerramento da marca
        bg_cor(c, t, True)
        c.save()
        c.arc(*fim_centro(), max(1.0, R * io3(prog(t, t1, t1 + LAR_D))), 0, TAU)
        c.clip()
        bg_cor(c, t, False)
        c.restore()
    else:
        bg_cor(c, t, t0 <= t < t1)


def bg_cor(c, t, escuro):
    off = (t * 14) % cv.DOT_SP
    if escuro:
        c.set_source(GRAD_N)
        c.paint()
        glow_v(c, 300 + 60 * math.cos(t * 0.19), 950 + 40 * math.sin(t * 0.23), 700, "white" if CRESOL else "z_blue",
               0.08 if CRESOL else 0.12)
        gx_, gy_ = palco_xy(1230 + 50 * math.sin(t * 0.3), 520)
        if CRESOL:
            zv.glow_rgb(c, gx_, gy_, 820, P["m_hi"], 0.45)
        else:
            zv.glow_rgb(c, gx_, gy_, 820, keyed(t, GLOWS), 0.24)
        c.set_source_surface(DOTS_N, -cv.DOT_SP + off, -cv.DOT_SP + off * 0.5)
        c.mask(DOT_MASK)
    else:
        c.set_source(GRAD_L)
        c.paint()
        glow_v(c, 1500 + 70 * math.sin(t * 0.21), 330 + 50 * math.cos(t * 0.17), 860, "z_orange", 0.16)
        glow_v(c, 240 + 60 * math.cos(t * 0.19), 960 + 40 * math.sin(t * 0.23), 680, "z_navy2", 0.10)
        c.set_source_surface(DOTS_L, -cv.DOT_SP + off, -cv.DOT_SP + off * 0.5)
        c.mask(DOT_MASK)


# ───────────────────────────── capa ─────────────────────────────
def tela_fixa(c, nome):
    c.set_source_surface(A[nome], 0, 0)
    c.paint()
    barra_status(c, nome in ESCURAS)
    indicador(c, nome in ESCURAS)
    g = cairo.LinearGradient(0, 0, FW, FH * 0.6)
    g.add_color_stop_rgba(0, 1, 1, 1, 0.07)
    g.add_color_stop_rgba(0.45, 1, 1, 1, 0.0)
    c.set_source(g)
    c.paint()


def capa(c):
    """Capa do vídeo (miniatura): fundo claro, o logo, "Inscrição, Pix e check-in num só lugar" e o celular com a
    página do acampamento e o cartão da inscrição confirmada."""
    if CRESOL:
        capa_cresol(c)
        return
    c.set_source(GRAD_L)
    c.paint()
    if VERT:
        capa_v(c)
        return
    glow(c, 500, 430, 900, "z_orange", 0.16)
    glow(c, 1560, 820, 800, "z_navy2", 0.10)
    c.set_source_surface(DOTS_L, -cv.DOT_SP, -cv.DOT_SP)
    c.mask(DOT_MASK)
    ev.logo_ev(c, A, 104, 92, 0.68)
    pill(c, 112, 318, "INSCRIÇÕES ONLINE", "z_orange", "z_orange2", 1000.0, 0.0, size=28)
    font(c, 94, bold=True)
    text(c, "Inscrição,", 104, 500, "z_ink")
    text(c, "Pix e check-in", 104, 612, "z_ink")
    text(c, "num só lugar", 104, 724, "z_orange2")
    font(c, 36)
    text(c, "Página pública · Pix gratuito · QR Code", 110, 812, "z_sub")
    iphone(c, 0.0, (1405, 548, 0.5, 0.05), conteudo_fn=lambda cc: tela_fixa(cc, "pub"))
    x0, y0, w, h = 1115, 790, 440, 128
    shadow(c, x0, y0, w, h, 26, 30, 0.35, 16)
    rrect(c, x0, y0, w, h, 26)
    c.set_source_rgb(1, 1, 1)
    c.fill()
    c.arc(x0 + 66, y0 + h / 2, 36, 0, TAU)
    col(c, "e_excel")
    c.fill()
    cv.check(c, x0 + 66, y0 + h / 2 + 1, 40, 1.0, "white", 6)
    font(c, 29, bold=True)
    text(c, "Inscrição confirmada", x0 + 122, y0 + 58, "z_ink")
    font(c, 23)
    text(c, "Pago no Pix · R$ 185,00", x0 + 123, y0 + 96, "z_sub")


def capa_cresol(c):
    """Capa da versão Cresol: fundo laranja, logo do Cúria Eventos em branco, pílula verde, título branco, a etiqueta
    "Pix dinâmico gratuito", "Em parceria com a" + Cresol em branco e o celular direto no fundo, com brilho e arcos
    creme que somem antes dos textos. 16:9: texto à esquerda e celular à direita; 9:16: empilhado."""
    c.set_source(GRAD_N)
    c.paint()
    glow(c, W * (0.3 if VERT else 0.28), H * 0.3, 900, "white", 0.08)
    c.set_source_surface(DOTS_N, -cv.DOT_SP, -cv.DOT_SP)
    c.mask(DOT_MASK)
    if VERT:
        lg, pl, tl, fs, chip_y, par_y = (90, 120, 1.1), (96, 470), (88, (660, 778, 896)), 100, 985, 1105
        pose, card = (790, 1510, 0.42, 0.05), (90, 1700, 470, 136)
        arco = cairo.LinearGradient(0, 1130, 0, 1300)
    else:
        lg, pl, tl, fs, chip_y, par_y = (104, 92, 0.68), (112, 318), (104, (500, 612, 724)), 94, 810, 930
        pose, card = (1405, 548, 0.5, 0.05), (1115, 790, 440, 128)
        arco = cairo.LinearGradient(1000, 0, 1240, 0)
    logo_ev_anim(c, lg[0], lg[1], lg[2], 1000.0, 0.0)
    pill(c, pl[0], pl[1], "INSCRIÇÕES ONLINE", "m_cresolg", "m_cresolg2", 1000.0, 0.0, size=30 if VERT else 28)
    font(c, fs, bold=True)
    for txt_, y_, cor_ in zip(("Inscrição,", "Pix e check-in", "num só lugar"), tl[1], ("white", "white", "m_clara")):
        text(c, txt_, tl[0], y_, cor_)
    zv.chip(c, tl[0] + 4, chip_y, "Pix dinâmico gratuito", "pix", "z_teal", 1000.0, 0.0, size=31, light=True, h=72)
    font(c, 32)
    wt = adv(c, "Em parceria com a")
    text(c, "Em parceria com a", tl[0] + 6, par_y, "m_clara")
    hl = 96
    crl.vertical(c, tl[0] + 6 + wt + 24 + crl.LARG_V * hl / 2, par_y - 10 - hl / 2 - 4, hl, "branco")
    # o celular direto no laranja, com um brilho e arcos creme que somem antes dos textos
    zv.glow_rgb(c, pose[0], pose[1] - 40, 620, P["m_hi"], 0.5)
    base = 600 * pose[2] / 0.5
    for k, (rr, a0, seg, lw) in enumerate(((1.0, 3.6, 2.2, 3.0), (1.13, 0.4, 1.4, 2.0), (1.27, 2.2, 0.9, 1.4))):
        g = cairo.LinearGradient(*arco.get_linear_points())
        g.add_color_stop_rgba(0, *P["m_clara"], 0)
        g.add_color_stop_rgba(1, *P["m_clara"], 0.5 * (1 - 0.22 * k))
        for j in range(2):
            c.arc(pose[0], pose[1], base * rr, a0 + j * PI, a0 + j * PI + seg)
            c.set_source(g)
            c.set_line_width(lw)
            c.set_line_cap(cairo.LINE_CAP_ROUND)
            c.stroke()
    iphone(c, 0.0, pose, conteudo_fn=lambda cc: tela_fixa(cc, "pub"))
    x0, y0, w, h = card
    shadow(c, x0, y0, w, h, 26, 30, 0.35, 16)
    rrect(c, x0, y0, w, h, 26)
    c.set_source_rgb(1, 1, 1)
    c.fill()
    c.arc(x0 + 66, y0 + h / 2, 36, 0, TAU)
    col(c, "e_excel")
    c.fill()
    cv.check(c, x0 + 66, y0 + h / 2 + 1, 40, 1.0, "white", 6)
    font(c, 30 if VERT else 29, bold=True)
    text(c, "Inscrição confirmada", x0 + 122, y0 + h / 2 - 6, "z_ink")
    font(c, 24 if VERT else 23)
    text(c, "Pago no Pix · R$ 185,00", x0 + 123, y0 + h / 2 + 32, "z_sub")


def capa_v(c):
    """Capa vertical (9:16), empilhada: o logo, o título em letras grandes e o celular com o cartão embaixo."""
    glow(c, 300, 520, 900, "z_orange", 0.16)
    glow(c, 860, 1500, 900, "z_navy2", 0.10)
    c.set_source_surface(DOTS_L, -cv.DOT_SP, -cv.DOT_SP)
    c.mask(DOT_MASK)
    ev.logo_ev(c, A, 90, 120, 1.1)
    pill(c, 96, 470, "INSCRIÇÕES ONLINE", "z_orange", "z_orange2", 1000.0, 0.0, size=30)
    font(c, 100, bold=True)
    text(c, "Inscrição,", 88, 660, "z_ink")
    text(c, "Pix e check-in", 88, 778, "z_ink")
    text(c, "num só lugar", 88, 896, "z_orange2")
    font(c, 38)
    text(c, "Página pública · Pix gratuito · QR Code", 92, 986, "z_sub")
    iphone(c, 0.0, (640, 1490, 0.44, 0.05), conteudo_fn=lambda cc: tela_fixa(cc, "pub"))
    x0, y0, w, h = 120, 1640, 470, 136
    shadow(c, x0, y0, w, h, 26, 30, 0.35, 16)
    rrect(c, x0, y0, w, h, 26)
    c.set_source_rgb(1, 1, 1)
    c.fill()
    c.arc(x0 + 68, y0 + h / 2, 38, 0, TAU)
    col(c, "e_excel")
    c.fill()
    cv.check(c, x0 + 68, y0 + h / 2 + 1, 42, 1.0, "white", 6)
    font(c, 31, bold=True)
    text(c, "Inscrição confirmada", x0 + 128, y0 + 62, "z_ink")
    font(c, 25)
    text(c, "Pago no Pix · R$ 185,00", x0 + 129, y0 + 102, "z_sub")


# ───────────────────────────── quadro ─────────────────────────────
def palco(c, t):
    """Notebook, celular, cartões e relatórios. No vertical, desenhados no 16:9 (W e H do palco) e encaixados embaixo
    do texto da seção."""
    global W, H
    c.save()
    if VERT:
        c.translate(W / 2, PALCO_Y)
        c.scale(PALCO_S, PALCO_S)
        c.translate(-PALCO_CX, -PALCO_CY)
        W, H = HW, HH
    try:
        draw_laptop(c, t)
        cursor_web(c, t)
        ficha_pdf(c, t)
        iphone(c, t, phone_pose(t))
        voo_qr(c, t)
        pix_parceria(c, t)
        paroquia(c, t)
        voo_pix(c, t)
        leque(c, t)
    finally:
        W, H = cv.W, cv.H
        c.restore()


def frame(c, t):
    if CAPA and t < 0.5 / FPS:
        capa(c)
        return
    c.new_path()
    bg(c, t)
    intro(c, t)
    if navy_now(t):
        palco(c, t)
        sections(c, t)
        integracao(c, t)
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
TP_MAX = -1.8  # teto de true peak da trilha (o AAC acrescenta alguns décimos)


def synth_audio(vo_dir, out_wav):
    n = int(SR * DUR)
    tt = np.arange(n) / SR
    rng = np.random.default_rng(43)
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

    def tecla():
        """Tecla do notebook: clique curto e seco."""
        k = np.arange(int(0.03 * SR)) / SR
        nz = np.diff(rng.standard_normal(len(k) + 1))
        return (0.6 * nz + 0.4 * np.sin(TAU * 2600 * k)) * np.exp(-k / 0.004)

    def pop():
        k = np.arange(int(0.12 * SR)) / SR
        f = 420 + 900 * np.exp(-k / 0.018)
        ph = TAU * np.cumsum(f) / SR
        return np.sin(ph) * np.exp(-k / 0.035) * np.minimum(1, k / 0.002)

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
    pr = random.Random(5)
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
    add(sfx, blip(88, 0.06), K["voa"] + 0.55, 0.05, 0.6)
    # logo do Cúria Eventos: a cruz cai (sino), as letras saltam (notas subindo) e o subtítulo
    for f0 in (K["ev_in"], K["ev_fim"]):
        add(sfx, whoosh(0.5, 0.32, 300, 4000), f0 - 0.08, 0.07)
        add(sfx, bell(79), f0 + 0.32, 0.1, -0.1)
        add(sfx, bell(86), f0 + 0.38, 0.05, 0.2)
        for i, dm in enumerate((0, 2, 4, 5, 7, 9, 11)):
            add(sfx, blip(81 + dm, 0.05), f0 + 0.42 + 0.065 * i, 0.022, -0.3 + 0.1 * i)
        add(sfx, splash(), f0 + 0.95, 0.03, 0.2)
    # transições do fundo
    for tc in (K["sw1"], K["sw2"]):
        add(sfx, whoosh(0.9, 0.42, 200, 6500), tc - 0.42, 0.24)
        add(sfx, boom(), tc, 0.2)
    add(sfx, bell(74), K["sw2"] + 0.1, 0.13, -0.2)
    add(sfx, bell(81), K["sw2"] + 0.16, 0.07, 0.2)
    # notebook e celular entrando e saindo
    add(sfx, whoosh(0.95, 0.7, 200, 5000), K["lap_in"], 0.18, 0.4)
    for tk, pan in ((K["lap_out"], 0.5), (K["lap_v"], 0.5), (K["lap_r"], 0.2), (K["int_out"], 0.0)):
        add(sfx, whoosh(0.8, 0.42, 250, 6000), tk, 0.12, pan)
    add(sfx, whoosh(0.95, 0.7, 200, 5000), K["fone_in"], 0.18, -0.1)
    add(sfx, whoosh(0.7, 0.4, 250, 5000), K["fone_out"], 0.1, -0.1)
    # páginas do notebook e telas do celular
    for t0, d, a_, _ in PAGES[1:]:
        if d > 0:
            add(sfx, whoosh(0.45, 0.24, 400, 5000), t0 - 0.04, 0.07, 0.3)
            add(sfx, blip(84, 0.07), t0 + 0.1, 0.03, 0.3)
    for t0, d, kind, *_ in FEV[1:]:
        add(sfx, whoosh(0.4, 0.2, 500, 6000), t0 - 0.03, 0.06)
    # título digitado e os passos se completando
    for i in range(len(TITULO)):
        add(sfx, tecla(), K["titulo"] + 0.1 + 0.9 * i / len(TITULO), 0.05, pr.uniform(-0.2, 0.4))
    for i, dm in enumerate((0, 2, 4, 5, 7, 9)):
        add(sfx, blip(76 + dm, 0.06), K["passos"] + 0.17 * i + 0.05, 0.04, -0.3 + 0.12 * i)
    add(sfx, bell(88, 2.0), K["passos"] + 0.17 * 5 + 0.25, 0.05, 0.3)
    # cliques do cursor e toques no celular
    for tk, _, _ in CLICKS:
        add(sfx, tap(), tk, 0.12, 0.3)
        add(sfx, blip(pr.choice([78, 81, 83, 86])), tk - 0.02, 0.03, 0.3)
    for tk, _ in TAPS:
        add(sfx, tap(), tk, 0.16, 0.0)
        add(sfx, blip(pr.choice([78, 81, 83, 86])), tk - 0.02, 0.04, pr.uniform(-0.3, 0.3))
    for i in range(4):                          # campos do formulário preenchidos
        add(sfx, blip(88 + 2 * i, 0.03), K["fill"] + 0.07 * i + 0.04, 0.02, -0.1)
    # modal, QR lido, Pix aprovado e inscrição confirmada
    add(sfx, pop(), K["modal"] + 0.05, 0.14, 0.4)
    add(sfx, bell(84, 1.2), K["lido"], 0.07, 0.1)
    add(sfx, bell(91, 1.0), K["lido"] + 0.08, 0.05, 0.2)
    add(sfx, bell(83), K["aprovado"], 0.09)
    add(sfx, bell(90), K["aprovado"] + 0.07, 0.06, 0.2)
    for i, m in enumerate((74, 79, 83, 86)):
        add(sfx, bell(m, 2.0), K["conf"] + 0.15 + 0.05 * i, 0.05, -0.3 + 0.2 * i)
    # a paróquia recebe
    add(sfx, pop(), K["card_in"] + 0.05, 0.14, 0.4)
    add(sfx, whoosh(0.6, 0.4, 400, 6000), K["voa_pix"], 0.1, 0.3)
    add(sfx, bell(93, 1.4), K["chega"], 0.09, 0.4)
    add(sfx, bell(88, 1.4), K["chega"] + 0.05, 0.06, 0.4)
    add(sfx, pop(), K["gratis"] + 0.05, 0.12, 0.5)
    # ingresso: rolagem, ficha, QR voando, leitura e check-in
    add(sfx, whoosh(0.9, 0.6, 300, 4000), K["rola"], 0.06)
    add(sfx, whoosh(0.6, 0.35, 500, 7000), K["ficha"], 0.1, 0.4)
    add(sfx, whoosh(0.5, 0.3, 500, 7000), K["ficha_out"], 0.07, 0.5)
    add(sfx, whoosh(0.6, 0.4, 400, 6000), K["voa_qr"], 0.1, 0.3)
    add(sfx, blip(84, 0.05), K["cam_on"], 0.03, 0.4)
    add(sfx, whoosh(0.5, 0.35, 800, 7000), K["le"], 0.05, 0.4)
    add(sfx, bell(86, 1.4), K["checkin"] + 0.05, 0.09, 0.4)
    add(sfx, bell(93, 1.2), K["checkin"] + 0.12, 0.06, 0.4)
    # painel: os números contando, a panorâmica, o leque e PDF/Excel
    for i in range(12):
        add(sfx, blip(95, 0.02), K["conta"] + 0.08 * i, 0.012, 0.2)
    add(sfx, whoosh(0.7, 0.4, 300, 5000), K["pan"], 0.07, 0.3)
    for i in range(4):
        add(sfx, whoosh(0.5, 0.28, 500, 6500), K["leque"] + 0.08 * i, 0.05, -0.2 + 0.15 * i)
    add(sfx, bell(86, 1.2), K["pdf"] + 0.05, 0.05, -0.1)
    add(sfx, bell(90, 1.2), K["excel"] + 0.05, 0.05, 0.2)
    # integração: os cartões, a sincronização e o Cúria Festa
    add(sfx, pop(), K["int"] + 0.05, 0.13)
    add(sfx, pop(), K["online"] + 0.05, 0.13, -0.4)
    for i, m in enumerate((79, 83, 86, 91)):
        add(sfx, blip(m, 0.07), K["online"] + 0.4 + i * 0.07, 0.04, -0.3 + 0.1 * i)
    for i, m in enumerate((72, 79, 84, 88)):
        add(sfx, bell(m, 2.0), K["online"] + 0.8 + i * 0.05, 0.05, -0.3 + 0.2 * i)
    add(sfx, pop(), K["festa"] + 0.05, 0.13, 0.4)
    add(sfx, whoosh(0.5, 0.3, 500, 6000), K["produtos"], 0.07, 0.5)
    # etiquetas
    for s in SECTIONS:
        for tc, *_ in s["chips"]:
            add(sfx, blip(pr.choice([81, 83, 86]), 0.05), tc + 0.05, 0.025, -0.4)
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
def _init(img_dir, vo_dir, capa_=False):
    global CAPA
    CAPA = capa_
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
    global CAPA
    ap = argparse.ArgumentParser()
    ap.add_argument("--imagens", required=True)
    ap.add_argument("--vo", required=True)
    ap.add_argument("--out", default=os.path.join(os.path.expanduser("~"), "Downloads",
                                                  "curia-eventos-apresentacao.mp4"))
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--stills", default="")
    ap.add_argument("--dir", default=".")
    ap.add_argument("--audio", default="", help="só gera a trilha neste .wav")
    ap.add_argument("--capa", action="store_true", help="o 1º quadro do vídeo é a capa")
    ap.add_argument("--thumb", default="", help="só grava a capa neste PNG")
    ap.add_argument("--vertical", action="store_true", help="versão 1080x1920 (lido antes dos imports)")
    ap.add_argument("--cresol", action="store_true", help="versão Cresol (fundo laranja; lido antes dos imports)")
    args = ap.parse_args()
    load_assets(args.imagens, args.vo)
    CAPA = args.capa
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
    tmp = tempfile.mkdtemp(prefix="eventos_video_")
    wav = os.path.join(tmp, "trilha.wav")
    l0, l1, pk = synth_audio(args.vo, wav)
    print(f"áudio: {l0:.1f} → {l1:.1f} LUFS, pico {pk:.3f}", flush=True)
    nw = max(1, args.workers)
    bounds = [round(NF * i / nw) for i in range(nw + 1)]
    jobs = [(i, bounds[i], bounds[i + 1], os.path.join(tmp, f"parte_{i}.mp4")) for i in range(nw)]
    with Pool(nw, initializer=_init, initargs=(args.imagens, args.vo, args.capa)) as pool:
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
    print("ok:", args.out, "| partes em", tmp, "| quadros", NF)


if __name__ == "__main__":
    main()
