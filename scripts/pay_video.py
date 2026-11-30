#!/usr/bin/env python3
"""Curia Pay: apresentação curta (1920x1080 @ 60 fps) com as telas reais da plataforma.

Segue o padrão da apresentação do Cúria Online (apresentacao_video.py): abertura com o nome e o slogan, o notebook com
as telas reais, uma coluna de texto com o assunto, o título e etiquetas que saem voando do elemento destacado, cursor
clicando, trocas de tela como num app e encerramento com os benefícios. As cores são as do Curia Pay (azul-marinho
escuro e ciano, tiradas das prints). As prints não trazem o logo do Curia Pay: o nome aparece escrito.

Telas (prints_pay/, convertidas de G:/Meu Drive/curia-pay-final; os dados pessoais viram fictícios em
anonimizar_pay.py): painel (01-dashboard-01), contribuições (03-contribuicoes-01), fiéis (02-fieis-01), disparo de
WhatsApp (07-disparo-01), automações (08-automacoes-01) e tipos de contribuição (10-tipos-01). O notebook (32.png) e o
logo do Cúria Online (5.png) vêm de prints/. Narração:
  python narracao.py --video pay --rate +8% --dir narracao_pay

Uso:
  python pay_video.py --imagens prints_pay --base prints --vo narracao_pay [--out arquivo.mp4] [--workers 6]
  python pay_video.py --imagens prints_pay --base prints --vo narracao_pay --stills 3,12.5 --dir PASTA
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
from PIL import Image

import anonimizar_pay
import curia_video as cv
from curia_video import (PI, TAU, W, H, FPS, clamp, prog, lerp, out3, in3, io3, bump, oback, _hex, P, col, hgrad, font,
                         adv, text, head_lines, synced_words, pill, rrect, stroke_poly, shadow, glow, make_dots, licon,
                         focus_box, ripple, smooth, decode, write_wav, loudness, mf, norm, SR, build_logo)
from curia_video import cursor as mouse
from festa_video import MIN_P, keyed

P.update({k: _hex(v) for k, v in dict(
    p_hi="#13284D", p_lo="#050913", p_card="#111A2D", p_line="#283752", p_cyan="#3EB9F8", p_blue="#2563EB",
    p_deep="#0B1730", p_text="#E6EDF7", p_muted="#93A3BC", p_green="#22C55E", p_orange="#F59E0B",
    p_violet="#8B5CF6", p_rose="#F43F5E",
).items()})

LEAD = 0.6
GAPS = [0.55, 0.45, 0.45, 0.45, 0.6]
TAIL = 1.6
DUR = 30.0  # recalculado em load_assets: fim da última fala + TAIL
NF = int(round(FPS * DUR))

# ───────────────────────────── notebook e telas ─────────────────────────────
LAP = None
SCR = (234.8, 99.9, 1762.2, 1053.1)  # tela dentro do notebook (coordenadas da 32)
SCR_W, SCR_H = SCR[2] - SCR[0], SCR[3] - SCR[1]
SCX, SCY = (SCR[0] + SCR[2]) / 2, (SCR[1] + SCR[3]) / 2
HERO = (460, 448, 0.50)     # centralizado, abaixo do título
RIGHT = (600, 105, 0.70)    # à direita, com o texto do lado esquerdo
HIDDEN = (HERO[0], HERO[1] + 760, HERO[2])
PUSH_D = 0.4                # duração da troca de tela

SRC = {"dash": "01-dashboard-01", "contrib": "03-contribuicoes-01", "fieis": "02-fieis-01",
       "disparo": "07-disparo-01", "autom": "08-automacoes-01", "tipos": "10-tipos-01"}
PAGE_BG = (11, 16, 31)      # fundo das páginas do Curia Pay
# o painel é estendido para baixo com o fundo da página: a tela do notebook (16:10) mostra a print (16:9) inteira na
# largura. A partir de y 1058 começa a 4ª fileira de cartões, cortada na print: ela vira fundo liso
EXTEND = {"dash": (1058, 140)}
PAGES = {}

# vistas: (centro x, centro y, zoom) na página; zoom 1 = largura da print na largura da tela. Sem a extensão, a print
# só cobre a altura da tela a partir de zoom 1,11
V_DASH = (960, 605, 1.0)          # painel inteiro
V_DASH_TOP = (620, 520, 1.55)     # filtros e a contribuição total
V_CONTRIB = (1214, 470, 1.36)     # botões de relatório, filtros e a tabela a partir do valor
V_FIEIS = (797.5, 485.2, 1.235)   # título, busca e a tabela até o status
V_FIEIS2 = (860, 640, 1.45)       # ... e mais perto das colunas
V_DISP = (865, 540, 1.11)         # disparo: consumo, contadores, destinatários e campanha
V_DISP2 = (930, 600, 1.3)
V_AUTOM = (1280, 560, 1.5)        # automações: contadores e a tabela com o botão Nova automação
V_TIPOS = (690, 680, 1.5)         # tipos de contribuição: a tabela até a conta contábil e o histórico
V_TIPOS2 = (720, 700, 1.58)

# elementos destacados (coordenadas das prints, medidos pelas bordas dos cartões e botões)
DASH_TOTAL = (34, 389, 484, 599)          # cartão Contribuição total
DASH_ROW2 = (34, 616, 1888, 826)          # Cartão, Cartão de crédito, Cartão de débito e PIX
CONTRIB_BTNS = (1584, 136, 1888, 182)     # Gerar PDF e Exportar CSV
FIEIS_SEARCH = (62, 308, 1369, 354)       # Buscar por nome, CPF, comunidade ou telefone
FIEIS_COMUN = (1226, 381, 1466, 1040)     # coluna Comunidade
FIEIS_CONTATO = (846, 381, 1062, 1040)    # coluna Contato (telefone e email)
DISP_ENVIADAS = (35, 381, 484, 518)       # Mensagens disparadas
DISP_CAMP = (800, 729, 1476, 773)         # Ver catálogo e pedidos, Novo pedido de template e modelos disponíveis
AUTOM_NOVA = (1671, 611, 1851, 657)       # Nova automação
TIPOS_CONTA = (866, 597, 1124, 1076)      # coluna Conta contábil


FALAS, T, M, E = [], [], [], []
K = {}
POSE, SEG, TRACKS, BUMPS, CUR_WIN, SECTIONS = [], [], [], [], [], []
VIEWS = {}


def WT(i, word, n=1):
    """Instante absoluto em que a n-ésima ocorrência de `word` é falada na fala i (1 a 6)."""
    k = 0
    for w in FALAS[i - 1]["palavras"]:
        if norm(w["palavra"]) == norm(word):
            k += 1
            if k == n:
                return M[i - 1] + w["ini"]
    raise KeyError(f"palavra '{word}' não encontrada na fala {i}")


def to_surface(img):
    a = np.asarray(img.convert("RGB"), dtype=np.uint8)
    h, w = a.shape[:2]
    s = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h)
    v = np.ndarray((h, s.get_stride() // 4, 4), np.uint8, s.get_data())
    v[:, :w, 0], v[:, :w, 1], v[:, :w, 2], v[:, :w, 3] = a[..., 2], a[..., 1], a[..., 0], 255
    s.mark_dirty()
    return s


def load_page(img_dir, key):
    n = SRC[key]
    img = anonimizar_pay.anonimizar(n, Image.open(os.path.join(img_dir, f"{n}.png")))
    if key in EXTEND:
        y_cut, extra = EXTEND[key]
        a = np.asarray(img, dtype=np.uint8).copy()
        a[y_cut:] = PAGE_BG
        a = np.concatenate([a, np.tile(np.array(PAGE_BG, np.uint8), (extra, a.shape[1], 1))], 0)
        img = Image.fromarray(a, "RGB")
    s = to_surface(img)
    return dict(surf=s, w=s.get_width(), h=s.get_height(), bs=SCR_W / s.get_width())


GRAD = DOT_MASK = DOTS = None


def load_assets(img_dir, base_dir, vo_dir):
    global LAP, DUR, NF, GRAD, DOT_MASK, DOTS
    LAP = cairo.ImageSurface.create_from_png(os.path.join(base_dir, "32.png"))
    for key in SRC:
        PAGES[key] = load_page(img_dir, key)
    cv.LOGO = build_logo(os.path.join(base_dir, "5.png"))
    GRAD = cairo.RadialGradient(W * 0.5, H * 0.34, 60, W * 0.5, H * 0.34, 1400)
    GRAD.add_color_stop_rgb(0, *P["p_hi"])
    GRAD.add_color_stop_rgb(1, *P["p_lo"])
    DOT_MASK = cairo.RadialGradient(W / 2, H / 2, 150, W / 2, H / 2, 1150)
    DOT_MASK.add_color_stop_rgba(0, 0, 0, 0, 0.15)
    DOT_MASK.add_color_stop_rgba(1, 0, 0, 0, 1)
    DOTS = make_dots("white", 0.06)

    with open(os.path.join(vo_dir, "narracao.json"), encoding="utf-8") as f:
        FALAS[:] = json.load(f)["falas"]
    assert len(FALAS) == len(GAPS) + 1 == 6, "a narração tem de ter as 6 falas de narracao.py --video pay"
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
    assert [norm(w["palavra"]) for w in FALAS[0]["palavras"][4:]] == [
        "as", "contribuições", "da", "sua", "paróquia", "organizadas", "em", "um", "só", "lugar"]
    build_timeline()


# ───────────────────────────── roteiro (amarrado às palavras da narração) ─────────────────────────────
def build_timeline():
    K.clear()
    K["rise"] = WT(1, "organizadas") - 0.25
    K["logo_up"] = K["rise"] - 0.1
    K["to_right"] = E[0] + 0.05
    K["to_hero"] = E[4] + 0.05
    K["push_c"] = WT(2, "gere") - 0.42
    K["push_f"] = E[1] + 0.05
    K["push_d"] = E[2] + 0.05
    K["push_a"] = WT(4, "automática") - 0.45  # a tela das automações termina de entrar na palavra
    K["push_t"] = E[3] + 0.05
    K["push_dash"] = K["to_hero"]
    POSE[:] = [(0.0, HIDDEN, 0.0), (K["rise"] + 0.8, HERO, 0.8), (K["to_right"] + 0.8, RIGHT, 0.8),
               (K["to_hero"] + 0.9, HERO, 0.9)]
    pushes = [("push_c", "dash", "contrib"), ("push_f", "contrib", "fieis"), ("push_d", "fieis", "disparo"),
              ("push_a", "disparo", "autom"), ("push_t", "autom", "tipos"), ("push_dash", "tipos", "dash")]
    SEG[:] = [(K[k], K[k] + PUSH_D, a, b) for k, a, b in pushes]
    for (a0, a1, _, ka), (b0, _, _, kb) in zip(SEG, SEG[1:]):
        assert a1 <= b0, f"troca para '{kb}' em {b0:.2f}s começa antes da troca para '{ka}' terminar ({a1:.2f}s)"
    ready = {b: K[k] + PUSH_D for k, _, b in pushes}  # quando cada tela termina de entrar

    VIEWS.clear()
    VIEWS.update({
        # o painel: inteiro na abertura, perto da contribuição total em "dízimos" e inteiro de novo em "forma"
        "dash": [(0.0, V_DASH, 0.0), (WT(2, "dízimos") + 0.12, V_DASH_TOP, 0.55),
                 (WT(2, "forma") + 0.12, V_DASH, 0.5)],
        "contrib": [(0.0, V_CONTRIB, 0.0)],
        "fieis": [(0.0, V_FIEIS, 0.0), (WT(3, "comunidade") + 0.12, V_FIEIS2, 0.6)],
        "disparo": [(0.0, V_DISP, 0.0), (WT(4, "campanhas") + 0.12, V_DISP2, 0.6)],
        "autom": [(0.0, V_AUTOM, 0.0)],
        # aproximação lenta durante toda a fala da integração
        "tipos": [(0.0, V_TIPOS, 0.0), (E[4], V_TIPOS2, E[4] - ready["tipos"])],
    })
    for pid, keys in VIEWS.items():
        pg = PAGES[pid]
        zmin = (SCR_H / pg["h"]) / pg["bs"]
        for _, v, _ in keys:
            assert v[2] >= zmin - 1e-9, f"vista {v} da página {pid}: zoom mínimo {zmin:.3f}"

    # funções principais: um destaque por tela que desliza de um elemento ao outro, sincronizado com a palavra,
    # com o resto da tela escurecido e uma onda no elemento
    TRACKS[:] = [
        dict(pid="dash", rad=14, grow=0.0, keys=[
            (WT(2, "dízimos") - 0.05, DASH_TOTAL, 0.0), (WT(2, "forma") - 0.05, DASH_ROW2, 0.35)]),
        dict(pid="contrib", rad=10, grow=0.08, keys=[(WT(2, "relatórios") - 0.05, CONTRIB_BTNS, 0.0)]),
        dict(pid="fieis", rad=10, grow=0.0, keys=[
            (WT(3, "nome") - 0.05, FIEIS_SEARCH, 0.0), (WT(3, "comunidade") - 0.05, FIEIS_COMUN, 0.35),
            (WT(3, "telefone") - 0.05, FIEIS_CONTATO, 0.3)]),
        dict(pid="disparo", rad=12, grow=0.0, keys=[
            (WT(4, "mensagens") - 0.05, DISP_ENVIADAS, 0.0), (WT(4, "campanhas") - 0.05, DISP_CAMP, 0.35)]),
        dict(pid="autom", rad=12, grow=0.1, keys=[(WT(4, "automática") - 0.05, AUTOM_NOVA, 0.0)]),
        dict(pid="tipos", rad=10, grow=0.0, keys=[(WT(5, "contábil") - 0.05, TIPOS_CONTA, 0.0)]),
    ]
    t_out = {a: K[k] - 0.05 for k, a, _ in pushes}  # cada destaque some antes de a tela sair
    for tr in TRACKS:  # e só começa depois que a tela terminou de entrar
        k0 = tr["keys"][0][0]
        tr["t_in"] = max([k0 - 0.2] + [t1 for t0, t1, _, b in SEG if b == tr["pid"] and t0 <= k0])
        tr["t_out"] = t_out[tr["pid"]]
        assert tr["keys"][-1][0] < tr["t_out"], f"destaque da tela {tr['pid']} depois de a tela sair"
    for name, keys in [("notebook", POSE)] + [(f"vista {p}", k) for p, k in VIEWS.items()] + \
            [(f"destaque {tr['pid']}", tr["keys"]) for tr in TRACKS]:
        for (ta, _, _), (tb, _, mv) in zip(keys, keys[1:]):
            assert tb - mv >= ta - 1e-6, f"{name}: movimento que chega em {tb:.2f}s começa antes de {ta:.2f}s"
    BUMPS[:] = [(tk, tr["pid"], r, tr["rad"], tr["grow"]) for tr in TRACKS if tr["grow"] > 0 for tk, r, _ in tr["keys"]]

    # cursor: passa pelos mesmos alvos dos destaques e clica em cada um; some entre as telas
    def aim(pid, r):
        wide = r[2] - r[0] > 600
        return ("page", pid, r) + ((0.16, 0.55) if wide else (0.62, 0.62))

    CUR_WIN[:] = [dict(pid=tr["pid"], t_in=tr["t_in"], t_out=tr["t_out"],
                       keys=[(tk, max(mv, 0.28), aim(tr["pid"], r)) for tk, r, mv in tr["keys"]]) for tr in TRACKS]
    target_at = {round(tk, 3): tg for w in CUR_WIN for tk, _, tg in w["keys"]}

    # coluna de texto: uma seção por fala (2 a 5); cada etiqueta sai voando do elemento destacado na mesma palavra
    spec = [
        ("RECEBIMENTOS", ["Contribuições", "sob controle"], 2,
         [("dízimos", "heart", "Dízimos e ofertas", "p_rose"), ("forma", "card", "Por forma de pagamento", "p_cyan"),
          ("relatórios", "doc", "Relatórios em PDF e CSV", "p_violet")]),
        ("CADASTROS", ["Fiéis sempre", "à mão"], 3,
         [("nome", "people", "Nome e CPF", "p_cyan"), ("comunidade", "home", "Comunidade", "p_green"),
          ("telefone", "phone", "Telefone", "p_orange")]),
        ("WHATSAPP", ["Perto da", "comunidade"], 4,
         [("mensagens", "chat", "Mensagens no WhatsApp", "p_green"), ("campanhas", "send", "Campanhas", "p_cyan"),
          ("automática", "refresh", "Envios automáticos", "p_violet")]),
        ("INTEGRAÇÃO", ["Integrado ao", "Curia Online"], 5,
         [("integra", "flow", "", ""), ("contábil", "bank", "Conta contábil", "p_cyan")]),
    ]
    bounds = [K["to_right"] + 0.3] + [T[i] - 0.3 for i in range(2, 5)] + [K["to_hero"] + 0.1]
    SECTIONS[:] = []
    for (tag, head, i, chips), t0, t1 in zip(spec, bounds, bounds[1:]):
        items = []
        for w, ic, lab, cc in chips:
            tc = WT(i, w) - (0.1 if ic == "flow" else 0.05)
            items.append((tc, ic, lab, cc, target_at.get(round(tc, 3))))
        SECTIONS.append(dict(t0=t0, t1=t1, tag=tag, head=head, chips=items))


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
    return dict(pid=pid, tf=(a, bx + dx, by), clip=(SCR[0] + dx, SCR[1], SCR[2] + dx, SCR[3]))


def screen_ops(t):
    """O que a tela do notebook mostra no instante t: uma página, ou duas durante a troca (a nova entra pela direita)."""
    cur = "dash"
    for t0, t1, a, b in SEG:
        if t < t0:
            break
        if t < t1:
            f = io3((t - t0) / (t1 - t0))
            return [page_op(a, t, -f * SCR_W), page_op(b, t, (1 - f) * SCR_W)]
        cur = b
    return [page_op(cur, t)]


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
        shadow(c, x0, y0, x1 - x0, y1 - y0, rad, 10, 0.4 * b, 4)
        c.save()
        rrect(c, x0, y0, x1 - x0, y1 - y0, rad)
        c.clip()
        c.set_source_surface(pg["surf"], 0, 0)
        c.get_source().set_filter(cairo.FILTER_GOOD)
        c.paint()
        c.restore()
        c.restore()


def draw_op(c, op, t):
    x0, y0, x1, y1 = op["clip"]
    c.save()
    c.rectangle(x0, y0, x1 - x0, y1 - y0)
    c.clip()
    a, bx, by = op["tf"]
    c.translate(bx, by)
    c.scale(a, a)
    draw_page(c, op["pid"], t)
    c.restore()


def to_frame(pose, x, y):
    lx, ly, ls = pose
    return lx + ls * x, ly + ls * y


def spot(c, area, r, a, pad, rad):
    """Escurece a tela em volta do elemento destacado (a interface já é escura: o véu é quase preto)."""
    if a <= 0:
        return
    c.save()
    c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
    c.rectangle(area[0], area[1], area[2] - area[0], area[3] - area[1])
    rrect(c, r[0] - pad, r[1] - pad, r[2] - r[0] + 2 * pad, r[3] - r[1] + 2 * pad, rad)
    col(c, "p_lo", a)
    c.fill()
    c.restore()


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
    # destaques: o resto da tela escurece, uma onda sai do elemento e o contorno ciano desliza de um ao outro
    sx0, sy0 = lx + ls * SCR[0], ly + ls * SCR[1]
    area = (sx0, sy0, sx0 + ls * SCR_W, sy0 + ls * SCR_H)
    c.save()
    c.rectangle(sx0, sy0, ls * SCR_W, ls * SCR_H)
    c.clip()
    for tr in TRACKS:
        keys = tr["keys"]
        a = out3(prog(t, tr["t_in"], tr["t_in"] + 0.3)) * (1 - prog(t, tr["t_out"] - 0.3, tr["t_out"]))
        op = next((o for o in reversed(ops) if o["pid"] == tr["pid"]), None)
        if a <= MIN_P or op is None:
            continue
        sa, bx, by = op["tf"]

        def fr(r):
            return to_frame(pose, bx + sa * r[0], by + sa * r[1]) + to_frame(pose, bx + sa * r[2], by + sa * r[3])

        r = keyed(t, keys)
        k = 1 + tr["grow"] * max(bump(prog(t, tk, tk + 0.5)) for tk, _, _ in keys)  # acompanha o "pulo"
        cx_, cy_ = (r[0] + r[2]) / 2, (r[1] + r[3]) / 2
        r = (cx_ + (r[0] - cx_) * k, cy_ + (r[1] - cy_) * k, cx_ + (r[2] - cx_) * k, cy_ + (r[3] - cy_) * k)
        rad = tr["rad"] * ls * sa + 4
        spot(c, area, fr(r), 0.5 * a, 4, rad)
        for tk, rr, _ in keys:
            q = fr(rr)
            ripple(c, (q[0] + q[2]) / 2, (q[1] + q[3]) / 2, t, tk - 0.02, "p_cyan", 44)
        focus_box(c, fr(r), a, "p_cyan", 4, rad)
    c.restore()


def page_rect_frame(pid, r, t, pose):
    """Retângulo da página -> vídeo no instante t, ou None se a página não aparece."""
    op = next((o for o in reversed(screen_ops(t)) if o["pid"] == pid), None)
    if op is None:
        return None
    sa, bx, by = op["tf"]
    return to_frame(pose, bx + sa * r[0], by + sa * r[1]) + to_frame(pose, bx + sa * r[2], by + sa * r[3])


def target_point(tg, t, pose):
    """Ponto do vídeo para onde o cursor aponta (e de onde a etiqueta sai voando)."""
    _, pid, r, fx, fy = tg
    q = page_rect_frame(pid, r, t, pose)
    return None if q is None else (lerp(q[0], q[2], fx), lerp(q[1], q[3], fy))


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


# ───────────────────────────── grafismos ─────────────────────────────
def bg(c, t):
    c.set_source(GRAD)
    c.paint()
    glow(c, 1580 + 70 * math.sin(t * 0.21), 170 + 50 * math.cos(t * 0.17), 760, "p_cyan", 0.12)
    glow(c, 300 + 60 * math.cos(t * 0.19), 950 + 40 * math.sin(t * 0.23), 700, "p_blue", 0.16)
    off = (t * 14) % cv.DOT_SP
    c.set_source_surface(DOTS, -cv.DOT_SP + off, -cv.DOT_SP + off * 0.5)
    c.mask(DOT_MASK)


def icon(c, name, x, y, color="white"):
    """Ícones de traço de 20 px; os que não existem em curia_video são desenhados aqui."""
    if name not in ("heart", "card", "people", "home", "phone", "chat", "send", "refresh", "bank", "clock", "spark"):
        licon(c, name, x, y, color)
        return
    c.save()
    c.translate(x, y)
    c.set_line_width(2.4)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    col(c, color)
    if name == "heart":
        c.move_to(0, 9)
        c.curve_to(-12, 1, -10, -10, -3, -9)
        c.curve_to(-1, -9, 0, -7, 0, -5)
        c.curve_to(0, -7, 1, -9, 3, -9)
        c.curve_to(10, -10, 12, 1, 0, 9)
        c.close_path()
        c.fill()
    elif name == "card":  # cartão de pagamento
        rrect(c, -10, -7, 20, 14, 2.5)
        c.stroke()
        stroke_poly(c, [(-10, -2.5), (10, -2.5)], color, 2.6)
        stroke_poly(c, [(-6, 3.5), (-1, 3.5)], color, 2.0)
    elif name == "people":  # duas pessoas
        for cx_, cy_, r in ((-4, -4.5, 3.2), (5, -3, 2.6)):
            c.arc(cx_, cy_, r, 0, TAU)
            c.stroke()
        c.arc(-4, 8.5, 6.5, PI * 1.05, PI * 1.95)
        c.stroke()
        c.arc(5.5, 8.5, 5, PI * 1.2, PI * 1.95)
        c.stroke()
    elif name == "home":  # casa
        stroke_poly(c, [(-10, -1), (0, -9), (10, -1)], color, 2.4)
        stroke_poly(c, [(-7, -3), (-7, 9), (7, 9), (7, -3)], color, 2.4)
        stroke_poly(c, [(-2.5, 9), (-2.5, 3), (2.5, 3), (2.5, 9)], color, 2.0)
    elif name == "phone":  # celular
        rrect(c, -6, -10, 12, 20, 3)
        c.stroke()
        stroke_poly(c, [(-2, 6.5), (2, 6.5)], color, 2.2)
    elif name == "chat":  # balão de conversa
        c.move_to(-7, -8)
        c.line_to(7, -8)
        c.curve_to(10, -8, 10, -8, 10, -5)
        c.line_to(10, 2)
        c.curve_to(10, 5, 10, 5, 7, 5)
        c.line_to(-1, 5)
        c.line_to(-6, 9)
        c.line_to(-6, 5)
        c.curve_to(-10, 5, -10, 5, -10, 2)
        c.line_to(-10, -5)
        c.curve_to(-10, -8, -10, -8, -7, -8)
        c.close_path()
        c.stroke()
    elif name == "send":  # avião de papel
        stroke_poly(c, [(-9, -1), (9, -8), (3, 9), (0, 2), (-9, -1)], color, 2.2)
        stroke_poly(c, [(0, 2), (9, -8)], color, 2.0)
    elif name == "refresh":  # seta em círculo
        c.arc(0, 0, 7.5, -0.35 * PI, 1.35 * PI)
        c.stroke()
        stroke_poly(c, [(1.5, -10.5), (5.2, -6.6), (0.4, -4.6)], color, 2.2)
    elif name == "bank":
        stroke_poly(c, [(-10, -3), (0, -9), (10, -3), (-10, -3)], color, 2.0)
        for xx in (-6, 0, 6):
            stroke_poly(c, [(xx, -1), (xx, 6)], color, 2.4)
        stroke_poly(c, [(-10, 9), (10, 9)], color, 2.4)
    elif name == "clock":
        c.arc(0, 0, 9, 0, TAU)
        c.stroke()
        stroke_poly(c, [(0, -5), (0, 0), (4, 3)], color, 2.2)
    elif name == "spark":  # brilho (clareza)
        stroke_poly(c, [(0, -10), (0, 10)], color, 2.4)
        stroke_poly(c, [(-10, 0), (10, 0)], color, 2.4)
        stroke_poly(c, [(-5.5, -5.5), (5.5, 5.5)], color, 1.8)
        stroke_poly(c, [(-5.5, 5.5), (5.5, -5.5)], color, 1.8)
    c.restore()


def chip(c, x, y, label, ic, icol, t, t0, size=25, src=None):
    """Etiqueta escura com ícone em círculo colorido; (x, y) é a ponta esquerda, no meio da altura. Com src (um ponto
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
    shadow(c, 0, -h / 2, w, h, h / 2, 16, 0.4, 8)
    rrect(c, 0, -h / 2, w, h, h / 2)
    col(c, "p_card")
    c.fill_preserve()
    col(c, "p_line")
    c.set_line_width(1.5)
    c.stroke()
    c.arc(32, 0, 21, 0, TAU)
    col(c, icol)
    c.fill()
    icon(c, ic, 32, 0)
    text(c, label, 64, size * 0.36, "p_text")
    c.pop_group_to_source()
    c.paint_with_alpha(alpha)
    c.restore()


def wordmark_parts(c, size):
    font(c, size, bold=True)
    return adv(c, "Curia"), size * 0.24, adv(c, "Pay")


def wordmark(c, cx, base, size, t, t0, a=1.0):
    """'Curia Pay', com 'Pay' em degradê ciano; as letras sobem uma a uma a partir de t0."""
    if a <= MIN_P:
        return
    w1, gap, w2 = wordmark_parts(c, size)
    x = cx - (w1 + gap + w2) / 2
    xp = x + w1 + gap
    grad = hgrad(xp, xp + w2, "p_cyan", "p_blue")
    c.push_group()
    k = 0
    for word, x0 in (("Curia", x), ("Pay", xp)):
        xx = x0
        for ch in word:
            p = out3(prog(t, t0 + 0.045 * k, t0 + 0.045 * k + 0.5))
            if p > MIN_P:
                c.save()
                c.rectangle(xx - 20, base - size * 1.05, adv(c, ch) + 40, size * 1.35)
                c.clip()
                c.move_to(xx, base + size * 0.6 * (1 - p))
                if word == "Pay":
                    c.set_source(grad)
                else:
                    col(c, "white")
                c.text_path(ch)
                c.fill()
                c.restore()
            xx += adv(c, ch)
            k += 1
    c.pop_group_to_source()
    c.paint_with_alpha(a)


def flow_card(c, x, y, t, t0):
    """Integração: 'Curia Pay' -> pontos andando pela seta -> etiqueta branca com o logo do Cúria Online."""
    p = prog(t, t0, t0 + 0.5)
    if p <= MIN_P:
        return
    font(c, 30, bold=True)
    w1, w2 = adv(c, "Curia"), adv(c, "Pay")
    ls = 0.34
    lw = 376 * ls
    aw = 74
    w = 30 + w1 + 8 + w2 + 22 + aw + 18 + lw + 28 + 16
    h = 86
    e = oback(p, 1.5)
    c.save()
    c.translate(x + w / 2 + 30 * (1 - out3(p)), y)
    c.scale(e, e)
    c.translate(-w / 2, 0)
    c.push_group()
    shadow(c, 0, -h / 2, w, h, h / 2, 16, 0.4, 8)
    rrect(c, 0, -h / 2, w, h, h / 2)
    col(c, "p_card")
    c.fill_preserve()
    col(c, "p_line")
    c.set_line_width(1.5)
    c.stroke()
    xx = 30
    font(c, 30, bold=True)
    text(c, "Curia", xx, 11, "white")
    xx += w1 + 8
    c.move_to(xx, 11)
    c.set_source(hgrad(xx, xx + w2, "p_cyan", "p_blue"))
    c.text_path("Pay")
    c.fill()
    xx += w2 + 22
    pa = prog(t, t0 + 0.2, t0 + 0.6)
    c.move_to(xx, 0)
    c.line_to(xx + aw * out3(pa), 0)
    col(c, "p_line")
    c.set_line_width(4)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.stroke()
    if pa > 0.9:
        stroke_poly(c, [(xx + aw - 11, -9), (xx + aw, 0), (xx + aw - 11, 9)], "p_cyan", 4)
        for j in range(3):  # "dados" indo de um sistema para o outro
            u = (t * 0.9 + j / 3) % 1
            c.arc(xx + 6 + (aw - 22) * u, 0, 4.5, 0, TAU)
            col(c, "p_cyan", math.sin(PI * u))
            c.fill()
    xx += aw + 18
    po = prog(t, t0 + 0.35, t0 + 0.75)
    if po > MIN_P:
        c.push_group()
        rrect(c, xx, -h / 2 + 13, lw + 28, h - 26, (h - 26) / 2)
        col(c, "white")
        c.fill()
        cv.logo(c, xx + 14, -110 * ls / 2, ls)
        c.pop_group_to_source()
        c.paint_with_alpha(min(1.0, po * 2))
    c.pop_group_to_source()
    c.paint_with_alpha(min(1.0, p * 2.5))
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
        slot = 76
        block = 49 + 34 + 140 + 46 + n * slot
        top = (H - block) / 2 + 20
        font(c, 64, bold=True)
        size = min(64, 64 * HEAD_MAX / max(adv(c, ln) for ln in s["head"]))
        c.push_group()
        c.translate(-60 * prog(t, t1 - 0.3, t1), 0)
        pill(c, TX, top, s["tag"], "p_cyan", "p_blue", t, t0, size=24)
        head_lines(c, s["head"], TX, top + 49 + 34 + size * 0.8, size, size * 1.18, "white", t, t0 + 0.1)
        for k, (tc, ic, label, icol, tg) in enumerate(s["chips"]):
            y = top + 49 + 34 + 140 + 46 + 31 + k * slot
            if ic == "flow":
                flow_card(c, TX, y + 6, t, tc)
            else:
                chip(c, TX, y + (12 if k and s["chips"][0][1] == "flow" else 0), label, ic, icol, t, tc,
                     src=chip_src(tg, tc))
        c.pop_group_to_source()
        c.paint_with_alpha(a)


# ───────────────────────────── abertura e encerramento ─────────────────────────────
# recortes reais das telas (já anonimizadas) flutuando dos lados do título: (página, recorte, escala, legenda, x, y,
# giro)
DOCS = [("dash", (34, 389, 484, 599), 0.62, "Recebimentos", 330, 285, -0.06),
        ("fieis", (270, 440, 1000, 620), 0.5, "Fiéis", 300, 805, 0.05),
        ("disparo", (26, 110, 730, 192), 0.52, "WhatsApp", 1600, 285, 0.06),
        ("fieis", (26, 118, 596, 190), 0.64, "Curia Online", 1625, 805, -0.05)]  # "...vinculados ao Curia Online"


def doc_card(c, key, r, k, label):
    w, h = (r[2] - r[0]) * k, (r[3] - r[1]) * k
    cw, ch = w + 28, h + 70
    shadow(c, -cw / 2, -ch / 2, cw, ch, 16, 22, 0.45, 12)
    rrect(c, -cw / 2, -ch / 2, cw, ch, 16)
    col(c, "p_card")
    c.fill_preserve()
    col(c, "p_line")
    c.set_line_width(1.5)
    c.stroke()
    c.save()
    c.translate(-w / 2, -ch / 2 + 14)
    rrect(c, 0, 0, w, h, 8)
    c.clip()
    c.scale(k, k)
    c.set_source_surface(PAGES[key]["surf"], -r[0], -r[1])
    c.get_source().set_filter(cairo.FILTER_GOOD)
    c.paint()
    c.restore()
    c.arc(-w / 2 + 9, ch / 2 - 27, 6, 0, TAU)
    col(c, "p_cyan")
    c.fill()
    font(c, 20, bold=True)
    text(c, label, -w / 2 + 24, ch / 2 - 20, "p_text")


TITLE0 = (W / 2, 520, 170)   # título na abertura: centro x, linha de base, tamanho
TITLE1 = (W / 2, 190, 112)   # título acima do notebook
BENEFITS = [("menos", "clock", "Menos trabalho manual", "p_cyan"), ("clareza", "spark", "Mais clareza", "p_green"),
            ("comunicação", "chat", "Comunicação próxima", "p_violet")]


def intro_outro(c, t):
    # abertura: título grande no centro; sobe para dar lugar ao notebook e some quando ele vai para a direita
    m = io3(prog(t, K["logo_up"], K["logo_up"] + 0.6))
    out_ = io3(prog(t, K["to_right"], K["to_right"] + 0.5))
    if out_ < 1:
        cx = TITLE0[0]
        base = lerp(TITLE0[1], TITLE1[1], m) - 90 * out_
        size = lerp(TITLE0[2], TITLE1[2], m)
        a = 1 - out_
        pill(c, W / 2, lerp(300, 30, m) - 90 * out_, "PLATAFORMA PARA PARÓQUIAS", "p_cyan", "p_blue", t, 0.55,
             size=22, align="c", a=a * (1 - m))
        wordmark(c, cx, base, size, t, 0.15, a)
        shown = ["As", "contribuições", "da", "sua", "paróquia,", "organizadas", "em", "um", "só", "lugar."]
        items = [(s, M[0] + w["ini"], "p_muted" if k < 5 else "white", k >= 5)
                 for k, (s, w) in enumerate(zip(shown, FALAS[0]["palavras"][4:]))]
        c.push_group()
        synced_words(c, items, W / 2, lerp(640, 300, m) - 90 * out_, 44, t)
        c.pop_group_to_source()
        c.paint_with_alpha(a)
        # recortes das telas: entram depois do título e saem para os lados quando o notebook sobe
        for k, (key, r, kk, label, x, y, rot) in enumerate(DOCS):
            p = prog(t, 1.0 + k * 0.12, 1.55 + k * 0.12)
            f = in3(prog(t, K["logo_up"] - 0.1 + k * 0.03, K["logo_up"] + 0.35 + k * 0.03))
            if p <= MIN_P or f >= 1:
                continue
            c.save()
            c.translate(x + (x - W / 2) * 0.35 * f, y + 8 * math.sin(t * 1.3 + k * 1.3) - 40 * f)
            e = oback(p, 1.5) * (1 - 0.4 * f)
            c.scale(e, e)
            c.rotate(rot * (0.4 + 0.6 * out3(p)))
            c.push_group()
            doc_card(c, key, r, kk, label)
            c.pop_group_to_source()
            c.paint_with_alpha(min(1.0, p * 2) * (1 - f))
            c.restore()
    # encerramento: o título acima do notebook e os benefícios entrando com a fala
    g = io3(prog(t, K["to_hero"] + 0.1, K["to_hero"] + 0.7))
    if g > 0:
        wordmark(c, TITLE1[0], TITLE1[1] - 50 * (1 - g), TITLE1[2], t, K["to_hero"] + 0.1, g)
        font(c, 25, bold=True)
        ws = [adv(c, lab) + 96 for _, _, lab, _ in BENEFITS]
        gap = 26
        x = W / 2 - (sum(ws) + gap * (len(ws) - 1)) / 2
        for (w_, ic, lab, cc), wd in zip(BENEFITS, ws):
            chip(c, x, 330, lab, ic, cc, t, WT(6, w_) - 0.08)
            x += wd + gap
        cx_, base, size = TITLE1
        lx = cx_ - sum(wordmark_parts(c, size)) / 2
        p = prog(t, DUR - 1.5, DUR - 0.6)
        if 0 < p < 1:  # brilho passando pelo título no fim
            c.save()
            sx = lerp(lx - 120, lx + sum(wordmark_parts(c, size)) + 120, p)
            gr = cairo.LinearGradient(sx - 60, 0, sx + 60, 40)
            gr.add_color_stop_rgba(0, 1, 1, 1, 0)
            gr.add_color_stop_rgba(0.5, 1, 1, 1, 0.35)
            gr.add_color_stop_rgba(1, 1, 1, 1, 0)
            font(c, size, bold=True)
            c.move_to(lx, base)
            c.text_path("Curia")
            c.move_to(lx + wordmark_parts(c, size)[0] + wordmark_parts(c, size)[1], base)
            c.text_path("Pay")
            c.clip()
            c.set_source(gr)
            c.paint()
            c.restore()


def frame(c, t):
    c.new_path()
    bg(c, t)
    pose = keyed(t, POSE)
    draw_laptop(c, t, pose)
    draw_cursor(c, t, pose)
    intro_outro(c, t)
    sections(c, t)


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

    def mouse_click():
        k = np.arange(int(0.05 * SR)) / SR
        nz = np.diff(rng.standard_normal(len(k) + 1))
        body = np.sin(TAU * 2400 * k) * np.exp(-k / 0.004)
        return 0.7 * nz * np.exp(-k / 0.003) + 0.5 * body

    # ── música: a mesma das apresentações (96 bpm; D – A – Bm – G)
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
    add(sfx, boom(), 0.2, 0.22)
    add(sfx, bell(81), 0.3, 0.12, -0.2)
    add(sfx, bell(88), 0.42, 0.06, 0.25)
    for k in range(4):  # recortes das telas entrando
        add(sfx, blip((78, 81, 83, 86)[k], 0.05), 1.05 + k * 0.12, 0.04, -0.4 + 0.27 * k)
    add(sfx, whoosh(0.9, 0.5, 200, 5000), K["rise"] - 0.1, 0.2)
    add(sfx, whoosh(0.8, 0.45), K["to_right"] - 0.05, 0.22)
    for t0, _, _, _ in SEG:
        if t0 < K["push_dash"]:  # trocas de tela (a última fica com o efeito do encerramento)
            add(sfx, whoosh(0.6, 0.3, 300, 4000), t0 - 0.1, 0.14)
    pr = random.Random(5)
    for tr in TRACKS:  # um "clique" do mouse e um "blip" por função destacada
        for tk, _, _ in tr["keys"]:
            add(sfx, mouse_click(), tk, 0.2, 0.1)
            add(sfx, blip(pr.choice([78, 81, 83, 86])), tk - 0.02, 0.045, pr.uniform(-0.3, 0.3))
    s4 = SECTIONS[3]["chips"][0][0]
    add(sfx, whoosh(0.5, 0.25, 400, 5000), s4 - 0.05, 0.08, -0.3)  # integração com o Cúria Online
    add(sfx, blip(88, 0.07), s4 + 0.4, 0.05, -0.3)
    add(sfx, whoosh(1.1, 0.7, 150, 7000), K["to_hero"] - 0.2, 0.2)
    add(sfx, boom(), K["to_hero"] + 0.5, 0.28)
    add(sfx, bell(74), K["to_hero"] + 0.55, 0.13, -0.2)
    add(sfx, bell(81), K["to_hero"] + 0.6, 0.07, 0.2)
    for k, (w_, _, _, _) in enumerate(BENEFITS):
        add(sfx, blip((81, 84, 88)[k], 0.07), WT(6, w_) - 0.02, 0.05, -0.3 + 0.3 * k)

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
    rng = np.random.default_rng(1100 + k)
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
    ap.add_argument("--out", default=os.path.join(os.path.expanduser("~"), "Downloads", "curia-pay-apresentacao.mp4"))
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--stills", default="")
    ap.add_argument("--dir", default=".")
    ap.add_argument("--audio", default="", help="só gera a trilha neste .wav")
    args = ap.parse_args()
    load_assets(args.imagens, args.base, args.vo)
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
    tmp = tempfile.mkdtemp(prefix="pay_video_")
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
