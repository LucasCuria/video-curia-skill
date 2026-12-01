#!/usr/bin/env python3
"""Fim da escala 6x1 na paróquia: informativo do Cúria Online (1920x1080 @ 60 fps), sem produto.

Roteiro (Word "PERGUNTAS E RESPOSTAS.docx" do usuário: 18 perguntas agrupadas em 10 cenas), tudo em vetor: abertura
"Cúria Online apresenta" com a onda; título "O fim da escala 6x1" (o 6x1 riscado vira 5x2); dez cenas em marinho, cada
uma com a pergunta na coluna da esquerda, as respostas em etiquetas que saem voando da ilustração e a ilustração à
direita; encerramento com a logo vertical e o bordão. Narração:
  python narracao.py --video escala3 --rate +7% --dir narracao_escala

Uso:
  python escala_video.py --imagens IMG --vo NARRACAO [--out arquivo.mp4] [--workers 6]
  python escala_video.py --imagens IMG --vo NARRACAO --stills 3,12.5 --dir PASTA
  python escala_video.py ... --vertical   1080x1920 (Reels/Status): texto em cima, ilustração embaixo, selo no canto
                                          de cima (mesma narração e mesma trilha)
  (IMG: as máscaras de base/marca/)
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
                         text, head_lines, synced_words, pill, rrect, stroke_poly, shadow, glow, make_dots, smooth,
                         decode, write_wav, loudness, mf, norm, SR, ripple)
from festa_video import MIN_P, keyed, sweep
from pay_video import lowpass, true_peak
import curia_marca as cm
import zap_video as zv

cv.FAM = "Montserrat"

P.update({k: _hex(v) for k, v in dict(
    e_ok="#2EBD85", e_ok2="#1E9468", e_no="#E5493A", e_no2="#B8322A", e_cell="#18234A", e_cell2="#223061",
    e_dim="#6F7DA3",
).items()})

LEAD_A = 1.85
GAP_A = 5.0                   # da abertura à 1ª fala: o título fica ~3,5 s parado e inteiro (pedido: "não dá pra ler")
GAPS = [0.9] * 9                # 4ª versão: meio-termo entre 0,75 (rápido demais) e 1,3 (pausado demais)
GAP_F = 1.2                   # a última cena fica 0,6 s parada antes do encerramento
TAIL = 1.7
DUR = 120.0
NF = int(round(FPS * DUR))

FALAS, T, M, E = [], [], [], []
ABRE, FIM = {}, {}
K = {}
GRAD_N = GRAD_L = DOT_MASK = DOTS_N = DOTS_L = None
SCENES = []
DIAS = ["SEG", "TER", "QUA", "QUI", "SEX", "SÁB", "DOM"]
CX, CY = 1300, 540            # centro da área da ilustração


def WT(i, word, n=1):
    k = 0
    for w in FALAS[i - 1]["palavras"]:
        if norm(w["palavra"]) == norm(word):
            k += 1
            if k == n:
                return M[i - 1] + w["ini"]
    raise KeyError(f"palavra '{word}' não encontrada na fala {i}")


def WX(fala, word, n=1):
    k = 0
    for w in fala["fala"]["palavras"]:
        if norm(w["palavra"]) == norm(word):
            k += 1
            if k == n:
                return fala["M"] + w["ini"]
    raise KeyError(f"palavra '{word}' não encontrada")


def load_assets(img_dir, vo_dir):
    global GRAD_N, GRAD_L, DOT_MASK, DOTS_N, DOTS_L, DUR, NF
    cm.carrega(img_dir)
    GRAD_N = cairo.RadialGradient(W * 0.62, H * 0.42, 60, W * 0.62, H * 0.42, 1500)
    GRAD_N.add_color_stop_rgb(0, *P["z_hi"])
    GRAD_N.add_color_stop_rgb(1, *P["z_lo"])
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
    assert len(todas) == 12, "a narração tem de ter as 12 falas de narracao.py --video escala"
    FALAS[:] = todas[1:11]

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
    marca(FIM, todas[11], E[-1] + GAP_F)
    DUR = math.ceil((FIM["E"] + TAIL) * FPS) / FPS
    NF = int(round(DUR * FPS))
    assert [norm(w["palavra"]) for w in FIM["fala"]["palavras"]] == [
        "cúria", "online", "missão", "de", "servir", "a", "igreja"]
    build_timeline()


# ───────────────────────────── roteiro ─────────────────────────────
def build_timeline():
    K.clear()
    K["c_onda"] = WX(ABRE, "cúria") - 0.3
    K["c_toque"] = K["c_onda"] - 0.45
    K["c_figuras"] = K["c_toque"] - 0.7
    K["c_redemoinho"] = max(0.0, K["c_figuras"] - 0.4)
    K["c_sub"] = WX(ABRE, "online") + 0.05
    K["apresenta"] = WX(ABRE, "apresenta") - 0.05
    K["voa"] = WX(ABRE, "apresenta") + 0.5
    assert K["c_figuras"] >= 0.3
    assert K["c_sub"] + 0.18 + 0.45 <= K["voa"]
    assert K["c_onda"] + cm.ONDA_DUR <= K["voa"]
    # título
    K["tit"] = WX(ABRE, "fim") - 0.15
    K["tit_6x1"] = WX(ABRE, "seis") - 0.12
    K["risco"] = WX(ABRE, "um") + 0.05
    K["tit_5x2"] = K["risco"] + 0.55
    K["tit_sub"] = K["tit_5x2"] + 0.35
    K["tit_base"] = K["tit_sub"] + 0.4
    K["sw1"] = T[0] - 0.42
    assert K["tit_base"] + 0.6 <= K["sw1"], f"o título não terminou antes de a faixa passar {K}"
    K["sw2"] = E[-1] + 0.8
    K["fim"] = K["sw2"] + 0.12
    K["end_all"] = K["fim"] + 0.25

    # janelas das cenas: da entrada (pouco antes da fala) até a entrada da próxima
    jan = []
    for i in range(10):
        t0 = T[i] - 0.28 if i else K["sw1"] + 0.22
        t1 = T[i + 1] - 0.3 if i < 9 else K["sw2"] + 0.05
        jan.append((t0, t1))

    S = []
    # 1: vale para a igreja?
    S.append(dict(tag="QUEM CUMPRE", g=("z_blue", "z_blue2"), head=["Vale para", "a igreja?"], ilu=ilu_quem, cor="z_blue",
                  chips=[(WT(1, "emenda") - 0.05, "doc", "EC nº 141/2026", "z_violet", (1060, 500)),
                         (WT(1, "sim") - 0.02, "check", "Sim, vale para as igrejas", "e_ok", (1560, 335)),
                         (WT(1, "clt") - 0.05, "people", "Com empregados pelo regime CLT", "z_orange", (1400, 822))]))
    # 2: o que muda
    S.append(dict(tag="O QUE MUDA", g=("z_orange", "z_orange2"), head=["Duas mudanças"], ilu=ilu_muda, cor="z_orange",
                  chips=[(WT(2, "dois") - 0.05, "cal", "2 dias de descanso por semana", "z_orange", (1560, 330)),
                         (WT(2, "menos") - 0.05, "clock", "Menos horas de trabalho", "z_blue", (1300, 560)),
                         (WT(2, "salário") - 0.1, "coin", "Sem reduzir o salário", "e_ok", (1280, 785))]))
    # 3: quando
    S.append(dict(tag="QUANDO", g=("z_teal", "z_teal2"), head=["Em duas etapas"], ilu=ilu_quando, cor="z_teal",
                  chips=[(WT(3, "dezembro") - 0.05, "cal", "16/12/2026: até 42 horas", "z_teal", (1300, 400)),
                         (WT(3, "ano") - 0.05, "cal", "16/12/2027: até 40 horas", "z_blue", (1550, 440)),
                         (WT(3, "optar") - 0.05, "check", "40 horas já agora: opcional", "e_ok", (1300, 650))],
                  nota=["Em nenhuma etapa pode haver redução salarial."], t_nota=WT(3, "depois") + 0.2))
    # 4: dica
    S.append(dict(tag="DICA", g=("z_orange", "z_orange2"), head=["Quando começar", "a nova escala?"], ilu=ilu_dica,
                  cor="z_orange",
                  chips=[(WT(4, "quarta-feira") - 0.05, "cal", "Dia 16 cai numa quarta-feira", "z_blue", None),
                         (WT(4, "segunda") - 0.05, "star", "Comece na segunda, dia 14", "z_orange", None)]))
    # 5: folgas
    S.append(dict(tag="FOLGAS", g=("z_orange", "z_orange2"), head=["Como ficam", "as folgas?"], ilu=ilu_folgas,
                  cor="z_orange",
                  chips=[(WT(5, "separadas") - 0.05, "cal", "Seguidas ou separadas", "z_blue", None),
                         (WT(5, "preferência") - 0.05, "star", "Uma, de preferência, no domingo", "z_orange", None),
                         (WT(5, "vinte") - 0.05, "clock", "Cada folga: 24 horas seguidas", "z_teal", None)]))
    # 6: quem tem direito
    S.append(dict(tag="PARA TODOS", g=("z_violet", "z_violet2"), head=["Quem tem", "direito?"], ilu=ilu_todos,
                  cor="z_violet",
                  chips=[(WT(6, "reduzir") - 0.05, "clock", "Jornada reduzida: mesmas horas", "z_violet", None),
                         (WT(6, "folgas", 2) - 0.05, "cal", "Mas tem as 2 folgas", "e_ok", None),
                         (WT(6, "funcionário") - 0.05, "user", "Um só funcionário: 2 folgas", "z_blue", None),
                         (WT(6, "reduzir", 2) - 0.05, "down", "Seg. a sex. com 44h: reduzir", "z_orange", None)]))
    # 7: atenção
    S.append(dict(tag="ATENÇÃO", g=("e_no", "e_no2"), head=["Atenção a", "estes casos"], ilu=ilu_atencao, cor="e_no",
                  chips=[]))
    # 8: horários
    S.append(dict(tag="HORÁRIOS", g=("z_teal", "z_teal2"), head=["A igreja pode", "abrir todo dia"], ilu=ilu_horarios,
                  cor="z_teal",
                  chips=[(WT(8, "escala") - 0.05, "people", "Escala de cada funcionário", "z_blue", None),
                         (WT(8, "oito") - 0.05, "clock", "5 dias de até 8h24", "z_teal", None)],
                  nota=["Os 24 minutos não contam como hora extra: decisão",
                        "liminar do ministro Flávio Dino, na transição e",
                        "sem acordo coletivo."], t_nota=WT(8, "minutos") + 0.2))
    # 9: sábado
    S.append(dict(tag="SÁBADO", g=("z_orange", "z_orange2"), head=["Meio expediente", "no sábado?"], ilu=ilu_sabado,
                  cor="z_orange",
                  chips=[(WT(9, "passam") - 0.05, "clock", "Outros dias acima de 8h24", "z_orange", None),
                         (WT(9, "compensação") - 0.05, "doc", "Exige acordo de compensação", "z_blue", None),
                         (WT(9, "coletivo") - 0.05, "shield", "Mais seguro: acordo coletivo", "e_ok", None)],
                  nota=["Há divergência sobre o acordo individual de", "compensação previsto na CLT."],
                  t_nota=WT(9, "sindicato") + 0.3))
    # 10: departamento pessoal
    S.append(dict(tag="PRÓXIMO PASSO", g=("z_blue", "z_blue2"), head=["Novos horários", "definidos?"], ilu=ilu_dp,
                  cor="z_blue",
                  chips=[(WT(10, "envie") - 0.05, "send", "Envie ao Departamento Pessoal", "z_blue", None),
                         (WT(10, "contratos") - 0.05, "doc", "Contratos atualizados", "z_orange", None),
                         (WT(10, "esocial") - 0.05, "refresh", "eSocial em dia", "e_ok", None)]))
    for i, s in enumerate(S):
        s["t0"], s["t1"] = jan[i]
        s["n"] = i + 1
    SCENES[:] = S
    confere_coluna()
    # momentos das ilustrações
    K.update(
        q_doc=WT(1, "emenda") - 0.2, q_ig=WT(1, "igreja") - 0.25, q_sim=WT(1, "sim") - 0.05, q_clt=WT(1, "clt") - 0.1,
        m_folga=WT(2, "dois") - 0.05, m_horas=WT(2, "menos") - 0.05, m_sal=WT(2, "salário") - 0.15,
        w_b2=WT(3, "dezesseis") - 0.05, w_42=WT(3, "duas") - 0.1, w_b3=WT(3, "ano") - 0.05,
        w_40=WT(3, "quarenta", 3) - 0.1, w_ja=WT(3, "agora") - 0.25,
        d_16=WT(4, "dezesseis") - 0.05, d_qua=WT(4, "quarta-feira") - 0.05, d_14=WT(4, "segunda") - 0.05,
        f_sep=WT(5, "separadas") - 0.1, f_sab=WT(5, "sábado") - 0.1, f_dom=WT(5, "domingo", 2) - 0.15,
        f_div=WT(5, "dividir") - 0.1, f_24=WT(5, "vinte") - 0.1,
        p1=WT(6, "jornada") - 0.1, p1f=WT(6, "folgas", 2) - 0.05, p2=WT(6, "paróquia") - 0.1, p3=WT(6, "trabalha") - 0.1,
        p_todos=WT(6, "todos") - 0.1, p_red=WT(6, "reduzir", 2) - 0.1,
        a1=WT(7, "hora") - 0.15, a1x=WT(7, "não") - 0.05, a2=WT(7, "secretaria") - 0.15,
        a2x=WT(7, "não", 2) - 0.05, a3=WT(7, "falta") - 0.2, a3x=WT(7, "só") - 0.1,
        h_ig=WT(8, "abrindo") - 0.1, h_esc=WT(8, "escala") - 0.1, h_form=WT(8, "cinco") - 0.15,
        h_824=WT(8, "oito") - 0.05,
        s_sab=WT(9, "sábado") - 0.1, s_out=WT(9, "passam") - 0.1, s_ind=WT(9, "compensação") - 0.1,
        s_col=WT(9, "coletivo") - 0.1,
        dp_doc=WT(10, "horários") - 0.25, dp_voa=WT(10, "envie") - 0.05, dp_ct=WT(10, "contratos") - 0.1,
        dp_es=WT(10, "esocial") - 0.1,
    )


# ───────────────────────────── desenho: peças comuns ─────────────────────────────
def tx(c, s, x, y, size, color, a=1.0, bold=True, align="c", track=0.0):
    font(c, size, bold=bold)
    return text(c, s, x, y, color, a, align=align, track=track)


def card(c, x, y, w, h, r=22, fill="z_card", line="z_line", a=1.0, sh=True):
    if sh:
        shadow(c, x, y, w, h, r, 22, 0.35 * a, 10)
    rrect(c, x, y, w, h, r)
    col(c, fill, a)
    c.fill_preserve()
    col(c, line, a)
    c.set_line_width(1.5)
    c.stroke()


def pop(t, t0, dur=0.45, s=1.8):
    p = prog(t, t0, t0 + dur)
    return (oback(p, s) if p < 1 else 1.0), p


def em(c, x, y, k):
    c.translate(x, y)
    c.scale(max(k, 0.001), max(k, 0.001))
    c.translate(-x, -y)


def marca_resp(c, x, y, r, ok, t, t0, a=1.0):
    """Selo redondo de resposta: verde com check (sim) ou vermelho com X (não)."""
    e, p = pop(t, t0, 0.5, 2.2)
    if p <= MIN_P:
        return
    ripple(c, x, y, t, t0 + 0.05, "e_ok" if ok else "e_no", r * 1.9)
    c.save()
    em(c, x, y, e)
    glow(c, x, y, r * 2.2, "e_ok" if ok else "e_no", 0.25 * a)
    c.arc(x, y, r, 0, TAU)
    g = cairo.LinearGradient(x, y - r, x, y + r)
    g.add_color_stop_rgba(0, *P["e_ok" if ok else "e_no"], a)
    g.add_color_stop_rgba(1, *P["e_ok2" if ok else "e_no2"], a)
    c.set_source(g)
    c.fill()
    c.arc(x, y, r, 0, TAU)
    col(c, "white", 0.85 * a)
    c.set_line_width(max(2.0, r * 0.07))
    c.stroke()
    q = prog(t, t0 + 0.12, t0 + 0.45)
    lw = r * 0.2
    if ok:
        cv.check(c, x, y, r * 1.15, q, "white", lw, a)
    else:
        d = r * 0.38
        for k, (sx, sy) in enumerate(((-1, -1), (1, -1))):
            qq = clamp(q * 2 - k)
            if qq > 0:
                c.move_to(x + sx * d, y + sy * d)
                c.line_to(x + sx * d - 2 * sx * d * qq, y + sy * d + 2 * d * qq)
                col(c, "white", a)
                c.set_line_width(lw)
                c.set_line_cap(cairo.LINE_CAP_ROUND)
                c.stroke()
    c.restore()


def igreja(c, cx, base, s, p, a=1.0):
    """Igreja em traço (torre com cruz, telhado, porta em arco e rosácea), revelada de baixo para cima."""
    if p <= MIN_P:
        return
    c.save()
    c.rectangle(cx - 400 * s, base - 520 * s * out3(p) - 4, 800 * s, 520 * s + 8)
    c.clip()
    c.translate(cx, base)
    c.scale(s, s)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.set_line_cap(cairo.LINE_CAP_ROUND)

    def forma(pts):
        c.move_to(*pts[0])
        for q in pts[1:]:
            c.line_to(*q)
        c.close_path()

    # nave e torre (preenchidas) e o contorno
    forma([(-230, 0), (-230, -190), (-70, -300), (-70, 0)])
    forma([(70, 0), (70, -300), (230, -190), (230, 0)])
    forma([(-70, 0), (-70, -340), (0, -420), (70, -340), (70, 0)])
    g = cairo.LinearGradient(0, -420, 0, 0)
    g.add_color_stop_rgba(0, *P["z_navy2"], a)
    g.add_color_stop_rgba(1, *P["z_card"], a)
    c.set_source(g)
    c.fill_preserve()
    col(c, "white", 0.92 * a)
    c.set_line_width(7)
    c.stroke()
    # cruz
    stroke_poly(c, [(0, -420), (0, -500)], "z_orange", 9, a)
    stroke_poly(c, [(-26, -472), (26, -472)], "z_orange", 9, a)
    # rosácea
    c.arc(0, -255, 30, 0, TAU)
    col(c, "z_orange", a)
    c.set_line_width(6)
    c.stroke()
    for k in range(6):
        an = k * PI / 3
        stroke_poly(c, [(0, -255), (24 * math.cos(an), -255 + 24 * math.sin(an))], "z_orange", 3, a * 0.8)
    # porta
    c.move_to(-40, 0)
    c.line_to(-40, -110)
    c.arc(0, -110, 40, PI, 0)
    c.line_to(40, 0)
    col(c, "z_orange", a)
    c.set_line_width(6)
    c.stroke()
    # janelas das naves
    for sx in (-1, 1):
        x0 = sx * 150
        c.move_to(x0 - 20, -60)
        c.line_to(x0 - 20, -130)
        c.arc(x0, -130, 20, PI, 0)
        c.line_to(x0 + 20, -60)
        c.close_path()
        col(c, "white", 0.5 * a)
        c.set_line_width(4)
        c.stroke()
    # chão
    stroke_poly(c, [(-300, 0), (300, 0)], "white", 7, 0.6 * a)
    c.restore()


def pessoa(c, x, y, r, cor, a=1.0):
    """Avatar: círculo colorido com a silhueta branca."""
    c.arc(x, y, r, 0, TAU)
    g = cairo.LinearGradient(x, y - r, x, y + r)
    g.add_color_stop_rgba(0, *P[cor], a)
    g.add_color_stop_rgba(1, *[v * 0.72 for v in P[cor]], a)
    c.set_source(g)
    c.fill()
    c.save()
    c.arc(x, y, r, 0, TAU)
    c.clip()
    c.arc(x, y - r * 0.18, r * 0.3, 0, TAU)
    col(c, "white", 0.95 * a)
    c.fill()
    c.save()
    c.translate(x, y + r * 0.78)
    c.scale(1, 0.8)
    c.arc(0, 0, r * 0.62, 0, TAU)
    c.restore()
    c.fill()
    c.restore()


def doc_icon(c, x, y, w, h, a=1.0, titulo=None, cor="z_orange", linhas=4):
    """Folha de papel branca (canto dobrado) com linhas e um título opcional."""
    f = min(w, h) * 0.2
    shadow(c, x, y, w, h, 10, 16, 0.3 * a, 8)
    c.move_to(x, y + 8)
    c.arc(x + 8, y + 8, 8, PI, 1.5 * PI)
    c.line_to(x + w - f, y)
    c.line_to(x + w, y + f)
    c.line_to(x + w, y + h - 8)
    c.arc(x + w - 8, y + h - 8, 8, 0, PI / 2)
    c.line_to(x + 8, y + h)
    c.arc(x + 8, y + h - 8, 8, PI / 2, PI)
    c.close_path()
    col(c, "white", a)
    c.fill()
    c.move_to(x + w - f, y)
    c.line_to(x + w - f, y + f)
    c.line_to(x + w, y + f)
    c.close_path()
    col(c, "z_llo", a)
    c.fill()
    yy = y + h * 0.2
    if titulo:
        c.rectangle(x + w * 0.12, yy - h * 0.035, w * 0.5, h * 0.07)
        col(c, cor, a)
        c.fill()
        yy += h * 0.15
    for k in range(linhas):
        ww = w * (0.76 if k % 3 != 2 else 0.5)
        rrect(c, x + w * 0.12, yy, ww, max(3, h * 0.035), 2)
        col(c, "z_lline", a)
        c.fill()
        yy += h * 0.12


def dia_cell(c, x, y, w, h, label, estado, a=1.0, sub=None, k_flip=1.0, fs=24):
    """Célula de um dia da semana: estado 'trab' (marinho) ou 'folga' (laranja)."""
    c.save()
    c.translate(x + w / 2, y + h / 2)
    c.scale(1, max(abs(k_flip), 0.02))
    c.translate(-(x + w / 2), -(y + h / 2))
    rrect(c, x, y, w, h, 16)
    if estado == "folga":
        g = cairo.LinearGradient(x, y, x, y + h)
        g.add_color_stop_rgba(0, *P["z_orange"], a)
        g.add_color_stop_rgba(1, *P["z_orange2"], a)
        c.set_source(g)
        c.fill()
        tc = "white"
    else:
        col(c, "e_cell", a)
        c.fill_preserve()
        col(c, "z_line", a)
        c.set_line_width(1.5)
        c.stroke()
        tc = "z_muted"
    tx(c, label, x + w / 2, y + h / 2 + (-fs * 0.1 if sub else fs * 0.35), fs, tc, a)
    if sub:
        tx(c, sub, x + w / 2, y + h / 2 + fs * 1.05, fs * 0.5, tc, a * 0.9, track=1.2)
    c.restore()


# ───────────────────────────── ícones novos para as etiquetas ─────────────────────────────
_ICON_ZAP = zv.icon


def icone(c, name, x, y, color="white"):
    if name not in ("check", "x", "doc", "star", "shield", "down"):
        _ICON_ZAP(c, name, x, y, color)
        return
    c.save()
    c.translate(x, y)
    c.set_line_width(2.4)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    col(c, color)
    if name == "check":
        stroke_poly(c, [(-8, 0), (-2.5, 6), (9, -7)], color, 3.0)
    elif name == "x":
        stroke_poly(c, [(-7, -7), (7, 7)], color, 3.0)
        stroke_poly(c, [(7, -7), (-7, 7)], color, 3.0)
    elif name == "doc":
        c.move_to(-7, -10)
        c.line_to(3, -10)
        c.line_to(8, -5)
        c.line_to(8, 10)
        c.line_to(-7, 10)
        c.close_path()
        c.stroke()
        for yy in (-2, 2.5, 7):
            stroke_poly(c, [(-3.5, yy), (4.5, yy)], color, 1.8)
    elif name == "star":
        pts = []
        for k in range(10):
            r = 10.5 if k % 2 == 0 else 4.6
            an = -PI / 2 + k * PI / 5
            pts.append((r * math.cos(an), r * math.sin(an) + 0.8))
        c.move_to(*pts[0])
        for q in pts[1:]:
            c.line_to(*q)
        c.close_path()
        c.fill()
    elif name == "shield":
        c.move_to(0, -10.5)
        c.curve_to(4, -8, 7, -7.5, 9, -7.5)
        c.curve_to(9, 2, 6, 7, 0, 10.5)
        c.curve_to(-6, 7, -9, 2, -9, -7.5)
        c.curve_to(-7, -7.5, -4, -8, 0, -10.5)
        c.close_path()
        c.stroke()
        stroke_poly(c, [(-3.8, 0), (-1, 3), (4, -3)], color, 2.2)
    elif name == "down":
        stroke_poly(c, [(0, -10), (0, 9)], color, 2.8)
        stroke_poly(c, [(-7, 2), (0, 9.5), (7, 2)], color, 2.8)
    c.restore()


zv.icon = icone          # zv.chip desenha com estes ícones


# ───────────────────────────── ilustrações das cenas ─────────────────────────────
def ilu_quem(c, t, s):
    # Emenda Constitucional (folha) à esquerda; a igreja à direita; selo "sim" e "CLT"
    e, p = pop(t, K["q_doc"], 0.55, 1.4)
    if p > MIN_P:
        c.save()
        em(c, 1060, 500, e)
        c.translate(1060, 500)
        c.rotate(-0.07 * (1 - out3(p)) - 0.05)
        c.translate(-1060, -500)
        doc_icon(c, 930, 330, 260, 340, min(1, p * 2), titulo=False, linhas=0)
        tx(c, "EMENDA", 1060, 425, 22, "z_ink", min(1, p * 2), track=3)
        tx(c, "CONSTITUCIONAL", 1060, 455, 22, "z_ink", min(1, p * 2), track=1)
        tx(c, "Nº 141", 1060, 530, 50, "z_violet", min(1, p * 2))
        tx(c, "2026", 1060, 575, 28, "z_sub", min(1, p * 2), track=4)
        for k in range(3):
            rrect(c, 970, 605 + k * 18, 180 if k < 2 else 110, 7, 3)
            col(c, "z_lline", min(1, p * 2))
            c.fill()
        c.restore()
    pi = prog(t, K["q_ig"], K["q_ig"] + 0.8)
    glow(c, 1440, 590, 420, "z_orange", 0.12 * pi)
    igreja(c, 1440, 755, 0.78, pi)
    marca_resp(c, 1560, 335, 62, True, t, K["q_sim"])
    if t >= K["q_sim"]:
        e2, p2 = pop(t, K["q_sim"] + 0.1, 0.4, 1.5)
        tx(c, "SIM", 1560, 435, 40, "e_ok", min(1, p2 * 2), track=4)
    e3, p3 = pop(t, K["q_clt"], 0.45, 1.8)
    if p3 > MIN_P:
        c.save()
        em(c, 1400, 822, e3)
        w = 300
        card(c, 1400 - w / 2, 790, w, 64, 32, fill="z_orange", line="z_orange", a=min(1, p3 * 2))
        c.save()
        c.translate(1285, 822)
        c.scale(1.4, 1.4)
        icone(c, "people", 0, 0)
        c.restore()
        tx(c, "CLT", 1420, 837, 42, "white", min(1, p3 * 2), track=5)
        c.restore()


def ilu_muda(c, t, s):
    # semana com duas folgas; horas por semana caindo; salário mantido
    x0, y0, w, gap, hc = 930, 225, 100, 8, 130
    for k, d in enumerate(DIAS):
        e, p = pop(t, s["t0"] + 0.15 + k * 0.04, 0.4, 1.6)
        if p <= MIN_P:
            continue
        fl = k >= 5
        q = prog(t, K["m_folga"] + (k - 5) * 0.15, K["m_folga"] + (k - 5) * 0.15 + 0.4) if fl else 0
        k_flip = math.cos(PI * q) if q < 1 else 1.0
        est = "folga" if fl and q >= 0.5 else "trab"
        c.save()
        em(c, x0 + k * (w + gap) + w / 2, y0 + hc / 2, e)
        dia_cell(c, x0 + k * (w + gap), y0, w, hc, d, est, min(1, p * 2), sub="FOLGA" if est == "folga" else None,
                 k_flip=k_flip, fs=32)
        c.restore()
    # horas
    ph = prog(t, K["m_horas"], K["m_horas"] + 0.9)
    e, p = pop(t, s["t0"] + 0.4, 0.45, 1.5)
    if p > MIN_P:
        a = min(1, p * 2)
        card(c, 1040, 410, 520, 250, 28, a=a)
        n = round(lerp(44, 40, io3(ph)))
        tx(c, f"{n}h", 1250, 575, 130, "white", a)
        tx(c, "POR SEMANA", 1250, 630, 22, "z_muted", a, track=4)
        if ph > MIN_P:   # seta para baixo
            yy = 525 + 40 * io3(ph)
            stroke_poly(c, [(1440, 485), (1440, yy)], "z_orange", 9, a * min(1, ph * 3))
            stroke_poly(c, [(1415, yy - 22), (1440, yy + 4), (1465, yy - 22)], "z_orange", 9, a * min(1, ph * 3))
    # salário
    e, p = pop(t, K["m_sal"], 0.5, 1.7)
    if p > MIN_P:
        c.save()
        em(c, 1280, 785, e)
        a = min(1, p * 2)
        card(c, 1030, 720, 500, 130, 65, fill="e_ok2", line="e_ok", a=a)
        c.arc(1098, 785, 44, 0, TAU)
        col(c, "white", a)
        c.fill()
        tx(c, "R$", 1098, 800, 34, "e_ok2", a)
        tx(c, "SALÁRIO", 1320, 776, 32, "white", a, track=3)
        tx(c, "MANTIDO", 1320, 816, 32, "white", a, track=3)
        c.restore()


def ilu_quando(c, t, s):
    # três barras: hoje 44h, 16/12/2026 42h, 16/12/2027 40h (a diferença ampliada para se ver)
    base = 775
    bars = [(1050, 44, "HOJE", None, s["t0"] + 0.2, "e_dim"), (1300, 42, "16/12/2026", "1ª ETAPA", K["w_b2"], "z_teal"),
            (1550, 40, "16/12/2027", "2ª ETAPA", K["w_b3"], "z_blue")]
    hh = lambda v: (v - 34) * 42
    stroke_poly(c, [(930, base), (1670, base)], "z_line", 3, min(1, prog(t, s["t0"], s["t0"] + 0.4) * 2))
    for x, v, lab, etapa, tb, cor in bars:
        p = prog(t, tb, tb + 0.7)
        if p <= MIN_P:
            continue
        h = hh(v) * out3(p)
        a = min(1, p * 3)
        rrect(c, x - 80, base - h, 160, h, 18)
        g = cairo.LinearGradient(0, base - h, 0, base)
        g.add_color_stop_rgba(0, *P[cor], a)
        g.add_color_stop_rgba(1, *[q * 0.55 for q in P[cor]], a)
        c.set_source(g)
        c.fill()
        tx(c, f"{v}h", x, base - h - 24, 52, "white", a)
        tx(c, lab, x, base + 46, 24, "white" if etapa else "z_muted", a)
        if etapa:
            tx(c, etapa, x, base + 78, 17, cor, a, track=3)
    # "40h já em 2026": barra tracejada sobre a 2ª etapa
    p = prog(t, K["w_ja"], K["w_ja"] + 0.6)
    if p > MIN_P:
        h40 = hh(40)
        c.save()
        rrect(c, 1300 - 80, base - h40, 160, h40, 18)
        c.set_dash([14, 10])
        col(c, "e_ok", out3(p))
        c.set_line_width(5)
        c.stroke()
        c.restore()
        e, q = pop(t, K["w_ja"] + 0.2, 0.45, 2.0)
        c.save()
        em(c, 1300, 650, e)
        card(c, 1195, 622, 210, 56, 28, fill="e_ok", line="e_ok", a=min(1, q * 2))
        tx(c, "OPCIONAL", 1300, 658, 22, "white", min(1, q * 2), track=2.5)
        c.restore()


def ilu_dica(c, t, s):
    # calendário de dezembro de 2026 (começa na terça; 16 é quarta)
    e, p = pop(t, s["t0"] + 0.1, 0.55, 1.3)
    if p <= MIN_P:
        return
    a = min(1, p * 2)
    c.save()
    em(c, CX, CY, e)
    x0, y0, cw, ch = 975, 215, 92, 78
    DY = 40          # espaço para as etiquetas embaixo da semana do dia 14
    card(c, x0 - 22, y0 - 20, 7 * cw + 44, 120 + 5 * ch + DY + 40, 28, a=a)
    rrect(c, x0 - 22, y0 - 20, 7 * cw + 44, 84, 28)
    c.save()
    c.rectangle(x0 - 22, y0 - 20, 7 * cw + 44, 70)
    c.clip()
    g = cairo.LinearGradient(x0, 0, x0 + 7 * cw, 0)
    g.add_color_stop_rgba(0, *P["z_orange"], a)
    g.add_color_stop_rgba(1, *P["z_orange2"], a)
    c.set_source(g)
    c.fill()
    c.restore()
    tx(c, "DEZEMBRO  2026", x0 + 3.5 * cw, y0 + 30, 30, "white", a, track=4)
    hq = prog(t, K["d_qua"], K["d_qua"] + 0.3)
    for k, d in enumerate(DIAS):
        cor = "z_orange" if (k == 2 and hq > 0.5) else "z_muted"
        tx(c, d, x0 + k * cw + cw / 2, y0 + 100, 20, cor, a, track=1.5)
    dias = [30] + list(range(1, 32)) + [1, 2, 3]
    for i, d in enumerate(dias):
        r, k = divmod(i, 7)
        x, y = x0 + k * cw + cw / 2, y0 + 120 + r * ch + ch / 2 + (DY if r > 2 else 0)
        fora = i == 0 or i >= 32
        semana = r == 2
        a2 = a * (0.3 if fora else (1.0 if semana else 0.55))
        if d == 16 and not fora:
            q = prog(t, K["d_16"], K["d_16"] + 0.4)
            if q > MIN_P:
                c.arc(x, y - 8, 34 * oback(q, 2), 0, TAU)
                col(c, "z_blue", a * min(1, q * 2))
                c.fill()
        if d == 14 and not fora:
            q = prog(t, K["d_14"], K["d_14"] + 0.45)
            if q > MIN_P:
                c.arc(x, y - 8, 36 * oback(q, 2), 0, TAU)
                col(c, "z_orange", a * min(1, q * 2))
                c.fill()
                ripple(c, x, y - 8, t, K["d_14"] + 0.1, "z_orange", 70)
        tx(c, str(d), x, y + 2, 28, "white", a2, bold=semana)
    # etiquetas sobre o 16 e o 14
    for d, k, lab, tk, cor in ((16, 2, "LEI", K["d_16"] + 0.15, "z_blue"), (14, 0, "INÍCIO", K["d_14"] + 0.2, "z_orange")):
        e2, q = pop(t, tk, 0.4, 2.0)
        if q > MIN_P:
            x, y = x0 + k * cw + cw / 2, y0 + 120 + 2 * ch + ch / 2
            c.save()
            em(c, x, y + 56, e2)
            font(c, 17, bold=True)
            ww = cv.twidth(c, lab, 2) + 28
            rrect(c, x - ww / 2, y + 30, ww, 34, 17)
            col(c, cor, min(1, q * 2) * a)
            c.fill()
            tx(c, lab, x, y + 53, 17, "white", min(1, q * 2) * a, track=2)
            c.restore()
    c.restore()


def ilu_folgas(c, t, s):
    x0, y0, w, gap, hc = 895, 230, 104, 8, 140
    for k, d in enumerate(DIAS):
        e, p = pop(t, s["t0"] + 0.1 + k * 0.04, 0.4, 1.6)
        if p > MIN_P:
            c.save()
            em(c, x0 + k * (w + gap) + w / 2, y0 + hc / 2, e)
            dia_cell(c, x0 + k * (w + gap), y0, w, hc, d, "trab", min(1, p * 2), fs=34)
            c.restore()
    # as duas folgas: seguidas (sáb e dom) -> separadas (qua e dom) -> fora do fim de semana (ter e qui) -> uma no domingo
    xs = lambda k: x0 + k * (w + gap)
    A = [(0, (xs(5),), 0), (K["f_sep"] + 0.35, (xs(2),), 0.5), (K["f_sab"] + 0.35, (xs(1),), 0.45),
         (K["f_dom"] + 0.4, (xs(3),), 0.45)]
    B = [(0, (xs(6),), 0), (K["f_sab"] + 0.45, (xs(3),), 0.5), (K["f_dom"] + 0.4, (xs(6),), 0.5)]
    ap = prog(t, s["t0"] + 0.5, s["t0"] + 0.9)
    for keys, lab in ((A, "FOLGA"), (B, "FOLGA")):
        x = keyed(t, keys)[0]
        if ap > MIN_P:
            c.save()
            em(c, x + w / 2, y0 + hc / 2, oback(ap, 1.8))
            shadow(c, x, y0, w, hc, 16, 16, 0.35, 8)
            kd = min(6, max(0, round((x - x0) / (w + gap))))
            dia_cell(c, x, y0, w, hc, DIAS[kd], "folga", min(1, ap * 2), sub="FOLGA", fs=34)
            c.restore()
    # estrela "de preferência" no domingo
    e, q = pop(t, K["f_dom"] + 0.5, 0.45, 2.2)
    if q > MIN_P:
        c.save()
        em(c, xs(6) + w - 6, y0 + 4, 1.35 * e)
        c.arc(xs(6) + w - 6, y0 + 4, 22, 0, TAU)
        col(c, "z_gold" if "z_gold" in P else "z_orange", 1)
        c.fill()
        c.arc(xs(6) + w - 6, y0 + 4, 22, 0, TAU)
        col(c, "white")
        c.set_line_width(3)
        c.stroke()
        icone(c, "star", xs(6) + w - 6, y0 + 4, "white")
        c.restore()
    # dividir em 12h + 12h: não; cada folga com 24 horas seguidas
    cy = 700
    e, p = pop(t, K["f_div"], 0.45, 1.6)
    if p > MIN_P:
        a = min(1, p * 2)
        c.save()
        em(c, 1110, cy, e)
        for sg, lab in ((-1, "12h"), (1, "12h")):
            c.move_to(1110 + sg * 12, cy)
            c.arc(1110 + sg * 12, cy, 105, -PI / 2 if sg > 0 else PI / 2, PI / 2 if sg > 0 else 1.5 * PI)
            c.close_path()
            col(c, "e_cell2", a)
            c.fill_preserve()
            col(c, "z_line", a)
            c.set_line_width(2)
            c.stroke()
            tx(c, lab, 1110 + sg * 62, cy + 12, 30, "z_muted", a)
        c.restore()
        marca_resp(c, 1200, cy - 85, 34, False, t, K["f_div"] + 0.2)
    e, p = pop(t, K["f_24"], 0.5, 1.5)
    if p > MIN_P:
        a = min(1, p * 2)
        cx2 = 1460
        c.save()
        em(c, cx2, cy, e)
        c.arc(cx2, cy, 105, 0, TAU)
        col(c, "e_cell", a)
        c.fill()
        q = prog(t, K["f_24"] + 0.1, K["f_24"] + 1.0)
        c.arc(cx2, cy, 105, -PI / 2, -PI / 2 + TAU * io3(q))
        col(c, "z_teal", a)
        c.set_line_width(16)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.stroke()
        tx(c, "24h", cx2, cy + 14, 52, "white", a)
        tx(c, "SEGUIDAS", cx2, cy + 46, 16, "z_muted", a, track=3)
        c.restore()
        marca_resp(c, cx2 + 85, cy - 85, 34, True, t, K["f_24"] + 0.9)


def ilu_todos(c, t, s):
    cards = [(1040, K["p1"], "z_violet", "4h ou 6h", "POR DIA", K["p1f"]),
             (1300, K["p2"], "z_blue", "1 só", "FUNCIONÁRIO", K["p2"] + 0.35),
             (1560, K["p3"], "z_orange", "44h", "SEG. A SEX.", K["p3"] + 0.35)]
    for x, tc, cor, big, sub, tf in cards:
        e, p = pop(t, tc, 0.5, 1.6)
        if p <= MIN_P:
            continue
        a = min(1, p * 2)
        c.save()
        em(c, x, 470, e)
        card(c, x - 115, 300, 230, 340, 26, a=a)
        pessoa(c, x, 400, 62, cor, a)
        tx(c, big, x, 530, 38, "white", a)
        tx(c, sub, x, 565, 16, "z_muted", a, track=2.5)
        c.restore()
        # 2 folgas
        e2, q = pop(t, tf, 0.4, 2.0)
        if q > MIN_P:
            c.save()
            em(c, x, 600, e2)
            rrect(c, x - 82, 582, 164, 40, 20)
            col(c, "e_ok", min(1, q * 2))
            c.fill()
            tx(c, "2 FOLGAS", x, 609, 18, "white", min(1, q * 2), track=2)
            c.restore()
    # todos: um traço unindo os três
    p = prog(t, K["p_todos"], K["p_todos"] + 0.6)
    if p > MIN_P:
        pass
    # a 3ª pessoa precisa reduzir a jornada: 44h -> 42h
    e, q = pop(t, K["p_red"], 0.5, 1.8)
    if q > MIN_P:
        a = min(1, q * 2)
        c.save()
        em(c, 1560, 720, e)
        card(c, 1420, 680, 280, 80, 40, fill="z_orange", line="z_orange", a=a)
        icone(c, "down", 1468, 720, "white")
        tx(c, "REDUZIR", 1580, 731, 26, "white", a, track=2)
        c.restore()
        stroke_poly(c, [(1560, 640), (1560, 680)], "z_orange", 4, a)


def ilu_atencao(c, t, s):
    rows = [(K["a1"], K["a1x"], "clock", "Hora extra no lugar", "da folga", "NÃO PODE", False, "z_orange"),
            (K["a2"], K["a2x"], "church", "Secretaria fechada, mas", "com trabalho interno", "NÃO É FOLGA", False, "z_blue"),
            (K["a3"], K["a3x"], "cal", "Falta sem justificativa", "desconta o dia e", "SÓ 1 DESCANSO", None, "z_violet")]
    for k, (t0, tx_, ic, l1, l2, res, ok, cor) in enumerate(rows):
        y = 230 + k * 215
        e, p = pop(t, t0, 0.5, 1.4)
        if p <= MIN_P:
            continue
        a = min(1, p * 2)
        c.save()
        c.translate(80 * (1 - out3(p)), 0)
        card(c, 940, y, 720, 175, 28, a=a)
        c.arc(1030, y + 87, 48, 0, TAU)
        col(c, cor, a)
        c.fill()
        c.save()
        c.translate(1030, y + 87)
        c.scale(2.1, 2.1)
        icone(c, ic, 0, 0)
        c.restore()
        tx(c, l1, 1105, y + 78, 30, "white", a, align="l")
        tx(c, l2, 1105, y + 116, 30, "white", a, align="l")
        q = prog(t, tx_, tx_ + 0.4)
        if q > MIN_P:
            tx(c, res, 1105, y + 152, 19, "e_no" if ok is False else "z_orange", min(1, q * 2), align="l", track=2.5)
        c.restore()
        if ok is False:
            marca_resp(c, 1600, y + 87, 40, False, t, tx_)
        else:
            e2, q2 = pop(t, tx_, 0.45, 2.0)
            if q2 > MIN_P:
                c.save()
                em(c, 1600, y + 87, e2)
                c.arc(1600, y + 87, 40, 0, TAU)
                col(c, "z_orange", min(1, q2 * 2))
                c.fill()
                tx(c, "−1", 1600, y + 100, 34, "white", min(1, q2 * 2))
                c.restore()


def ilu_horarios(c, t, s):
    x0, y0, cw, ch = 1110, 215, 76, 64
    rows = [("IGREJA", None, K["h_ig"], "z_teal"), ("ANA", (5, 6), K["h_esc"], "z_violet"),
            ("JOÃO", (0, 1), K["h_esc"] + 0.25, "z_blue")]
    p = prog(t, s["t0"] + 0.1, s["t0"] + 0.5)
    if p > MIN_P:
        card(c, x0 - 190, y0 - 30, 7 * cw + 220, 3 * ch + 110, 26, a=min(1, p * 2))
        for k, d in enumerate(DIAS):
            tx(c, d, x0 + k * cw + cw / 2, y0 + 30, 22, "z_muted", min(1, p * 2), track=1)
    for r, (nome, folgas, tr, cor) in enumerate(rows):
        y = y0 + 50 + r * ch
        q = prog(t, tr, tr + 0.35)
        if q <= MIN_P:
            continue
        if nome == "IGREJA":
            tx(c, "IGREJA", x0 - 168, y + ch / 2 + 8, 22, "z_teal", min(1, q * 2), align="l", track=1)
        else:
            pessoa(c, x0 - 145, y + ch / 2 - 2, 20, cor, min(1, q * 2))
            tx(c, nome, x0 - 115, y + ch / 2 + 7, 21, "white", min(1, q * 2), align="l")
        for k in range(7):
            qk = prog(t, tr + k * 0.05, tr + k * 0.05 + 0.3)
            if qk <= MIN_P:
                continue
            fl = folgas and k in folgas
            xx, yy = x0 + k * cw + 6, y + 8
            c.save()
            em(c, xx + (cw - 12) / 2, yy + (ch - 16) / 2, oback(qk, 2))
            rrect(c, xx, yy, cw - 12, ch - 16, 10)
            if nome == "IGREJA":
                col(c, "z_teal", 0.85)
            elif fl:
                col(c, "z_orange")
            else:
                col(c, cor, 0.55)
            c.fill()
            if nome == "IGREJA":
                cv.check(c, xx + (cw - 12) / 2, yy + (ch - 16) / 2, 30, 1.0, "white", 4)
            elif fl:
                tx(c, "FOLGA", xx + (cw - 12) / 2, yy + (ch - 16) / 2 + 6, 14, "white", track=0.5)
            c.restore()
    # 5 dias x 8h24 = 42h
    e, p = pop(t, K["h_form"], 0.5, 1.4)
    if p > MIN_P:
        a = min(1, p * 2)
        c.save()
        em(c, 1300, 690, e)
        card(c, 960, 590, 680, 200, 30, a=a)
        n5 = prog(t, K["h_form"] + 0.1, K["h_form"] + 0.4)
        tx(c, "5 dias", 1080, 698, 54, "white", a * min(1, n5 * 2))
        q = prog(t, K["h_824"], K["h_824"] + 0.4)
        tx(c, "×", 1200, 695, 50, "z_muted", a * min(1, q * 2))
        tx(c, "8h24", 1320, 698, 54, "z_teal", a * min(1, q * 2))
        q2 = prog(t, K["h_824"] + 0.6, K["h_824"] + 1.0)
        tx(c, "=", 1440, 695, 50, "z_muted", a * min(1, q2 * 2))
        tx(c, "42h", 1550, 698, 54, "z_orange", a * min(1, q2 * 2))
        tx(c, "MÁXIMO POR DIA NA TRANSIÇÃO", 1300, 750, 17, "z_muted", a * min(1, q * 2), track=3)
        c.restore()


def ilu_sabado(c, t, s):
    # 7 dias; folgas na sexta e no domingo; o sábado com 4h e os outros 4 dias com 9h30 (acima de 8h24)
    x0, base, w, gap = 925, 640, 76, 22
    hh = lambda v: v * 40
    p0 = prog(t, s["t0"] + 0.1, s["t0"] + 0.6)
    if p0 <= MIN_P:
        return
    q_sab = io3(prog(t, K["s_sab"], K["s_sab"] + 0.6))
    q_out = io3(prog(t, K["s_out"], K["s_out"] + 0.8))
    lim = hh(8.4)
    for k, d in enumerate(DIAS):
        x = x0 + k * (w + gap)
        tx(c, d, x + w / 2, base + 42, 23, "z_muted", min(1, p0 * 2), track=1)
        if k in (4, 6):
            rrect(c, x, base - 50, w, 44, 12)
            col(c, "z_orange", 0.9 * min(1, p0 * 2))
            c.fill()
            tx(c, "FOLGA", x + w / 2, base - 21, 15, "white", min(1, p0 * 2), track=0.5)
            continue
        v = lerp(8.4, 4.0, q_sab) if k == 5 else lerp(8.4, 9.5, q_out)
        h = hh(v) * out3(prog(t, s["t0"] + 0.15 + k * 0.05, s["t0"] + 0.65 + k * 0.05))
        if h <= 1:
            continue
        rrect(c, x, base - h, w, h, 12)
        col(c, "z_blue", 0.85)
        c.fill()
        if h > lim:   # o que passa do limite
            c.save()
            c.rectangle(x, base - h, w, h - lim)
            c.clip()
            rrect(c, x, base - h, w, h, 12)
            col(c, "z_orange")
            c.fill()
            c.restore()
        if k == 5 and q_sab > 0.05:
            tx(c, "4h", x + w / 2, base - h - 14, 26, "white", min(1, q_sab * 2))
        elif k != 5 and q_out > 0.05:
            tx(c, "9h30", x + w / 2, base - h - 14, 22, "white", min(1, q_out * 2))
    # linha do limite (8h24)
    c.save()
    c.set_dash([12, 9])
    stroke_poly(c, [(x0 - 20, base - lim), (x0 + 7 * (w + gap) - 2, base - lim)], "white", 3, 0.7 * min(1, p0 * 2))
    c.restore()
    tx(c, "8h24", x0 + 7 * (w + gap) + 8, base - lim + 9, 22, "white", min(1, p0 * 2), align="l")
    stroke_poly(c, [(x0 - 20, base), (x0 + 7 * (w + gap) - 2, base)], "z_line", 3, min(1, p0 * 2))
    # acordos: individual (com divergência) e coletivo (mais seguro)
    for x, tk, l1, l2, ok in ((1050, K["s_ind"], "ACORDO DE", "COMPENSAÇÃO", None),
                              (1410, K["s_col"], "ACORDO", "COLETIVO", True)):
        e, p = pop(t, tk, 0.5, 1.6)
        if p <= MIN_P:
            continue
        a = min(1, p * 2)
        c.save()
        em(c, x + 60, 785, e)
        card(c, x - 100, 715, 330, 140, 26, fill="z_card" if not ok else "e_ok2", line="z_line" if not ok else "e_ok", a=a)
        doc_icon(c, x - 76, 745, 60, 80, a, linhas=4)
        tx(c, l1, x + 6, 777 if ok else 790, 19, "white", a, track=1.5, align="l")
        tx(c, l2, x + 6, 805 if ok else 818, 19, "white", a, track=1.5, align="l")
        if ok:
            tx(c, "MAIS SEGURO", x + 6, 833, 14, "white", a * 0.85, track=2, align="l")
        c.restore()
        if ok:
            marca_resp(c, x + 225, 720, 30, True, t, tk + 0.3)


def ilu_dp(c, t, s):
    # a escala nova (folha) voa para o Departamento Pessoal; contratos e eSocial
    p = prog(t, K["dp_doc"], K["dp_doc"] + 0.5)
    v = io3(prog(t, K["dp_voa"], K["dp_voa"] + 0.9))
    # pasta do DP
    e, q = pop(t, K["dp_voa"] - 0.25, 0.45, 1.5)
    fx, fy = 1420, 500
    if q > MIN_P:
        a = min(1, q * 2)
        c.save()
        em(c, fx, fy, e)
        glow(c, fx, fy, 300, "z_blue", 0.2 * a)
        c.move_to(fx - 150, fy - 90)
        c.line_to(fx - 60, fy - 90)
        c.line_to(fx - 35, fy - 115)
        c.line_to(fx + 150, fy - 115)
        c.line_to(fx + 150, fy + 110)
        c.line_to(fx - 150, fy + 110)
        c.close_path()
        col(c, "z_blue2", a)
        c.fill()
        rrect(c, fx - 150, fy - 70, 300, 180, 16)
        g = cairo.LinearGradient(0, fy - 70, 0, fy + 110)
        g.add_color_stop_rgba(0, *P["z_blue"], a)
        g.add_color_stop_rgba(1, *P["z_blue2"], a)
        c.set_source(g)
        c.fill()
        tx(c, "DEPARTAMENTO", fx, fy + 8, 22, "white", a, track=2.5)
        tx(c, "PESSOAL", fx, fy + 42, 30, "white", a, track=3)
        c.restore()
    if p > MIN_P and v < 1:
        a = min(1, p * 2) * (1 - prog(v, 0.75, 1.0))
        sx, sy = 1075, 470          # longe do título (com a ampliação de 1,25)
        x = lerp(sx, fx, v)
        y = lerp(sy, fy - 30, v) - 160 * math.sin(PI * v)
        k = lerp(1.0, 0.35, v)
        c.save()
        c.translate(x, y)
        c.rotate(0.25 * math.sin(PI * v))
        c.scale(k * (0.7 + 0.3 * out3(p)), k * (0.7 + 0.3 * out3(p)))
        doc_icon(c, -130, -170, 260, 340, a, titulo=False, linhas=0)
        tx(c, "NOVOS HORÁRIOS", 0, -95, 20, "z_ink", a, track=1.5)
        for r in range(4):
            for k2 in range(5):
                rrect(c, -98 + k2 * 40, -60 + r * 42, 34, 30, 6)
                col(c, "z_orange" if (r + k2) % 4 == 3 else "z_lline", a)
                c.fill()
        c.restore()
    # contratos e eSocial
    marca_resp(c, fx + 150, fy - 110, 38, True, t, K["dp_voa"] + 0.85)
    for x, tk, lab, ic, cor in ((1230, K["dp_ct"], "CONTRATOS", "doc", "z_orange"),
                                (1550, K["dp_es"], "eSocial", "refresh", "e_ok")):
        e, q = pop(t, tk, 0.45, 1.8)
        if q <= MIN_P:
            continue
        a = min(1, q * 2)
        c.save()
        em(c, x, 790, e)
        font(c, 26, bold=True)
        ww = adv(c, lab) + 110
        xx = x - ww / 2
        card(c, xx, 752, ww, 76, 38, a=a)
        c.arc(xx + 38, 790, 26, 0, TAU)
        col(c, cor, a)
        c.fill()
        c.save()
        c.translate(xx + 38, 790)
        c.scale(1.3, 1.3)
        icone(c, ic, 0, 0)
        c.restore()
        tx(c, lab, xx + 78, 800, 26, "white", a, align="l")
        c.restore()
        stroke_poly(c, [(fx + (60 if x > fx else -60), fy + 110), (x, 752)], cor, 3, 0.6 * a)


# ───────────────────────────── coluna de texto e cenas ─────────────────────────────
TX_L = 96
# 3ª versão ("está longe e desproporcional", "deixar mais próximo com zoom"): as ilustrações são desenhadas no
# espaço antigo (centro CX, CY) e ampliadas ILU_K vezes em volta de ILU_C; textos da coluna maiores
ILU_K, ILU_C = 1.25, (1395, 530)
HEAD_MAX, PILL_S, CHIP_S, CHIP_H, SLOT, NOTA_S, NOTA_LH = 100.0, 30, 37, 90, 106, 27, 39
COL_MAX = 905                  # a coluna de texto não passa daqui (a ilustração começa depois)
VERT = H > W
TOPO_TX, ILU_TOPO = 185, 1000    # vertical: o texto começa em TOPO_TX e não pode passar de ILU_TOPO
if VERT:   # texto em cima (abaixo do selo e da barra de progresso), ilustração embaixo, ocupando a largura
    TX_L, COL_MAX = 70, W - 60
    ILU_K, ILU_C = 1.15, (540, 1450)


def ilu_pt(p, s=None):
    """Ponto do espaço da ilustração -> vídeo (no vertical, com a escala e o centro da cena)."""
    k, c0 = (s.get("ilu_k", ILU_K), s.get("ilu_c", ILU_C)) if s else (ILU_K, ILU_C)
    return c0[0] + (p[0] - CX) * k, c0[1] + (p[1] - CY) * k


def cena(c, t, s):
    t0, t1 = s["t0"], s["t1"]
    a = 1 - prog(t, t1 - 0.3, t1)
    if a <= MIN_P:
        return
    # texto
    font(c, HEAD_MAX, bold=True)
    maxw = COL_MAX - TX_L - (0 if VERT else 40)
    size = min(HEAD_MAX, HEAD_MAX * maxw / max(adv(c, ln) for ln in s["head"]))
    n = len(s["chips"])
    ph = PILL_S * 2.05
    alt = size * (1.02 + 1.18 * (len(s["head"]) - 1))
    nota = s.get("nota", [])
    block = ph + 38 + alt + (50 + n * SLOT if n else 0) + (26 + NOTA_LH * len(nota) if nota else 0)
    top = TOPO_TX if VERT else (H - block) / 2
    if VERT:
        assert top + block <= ILU_TOPO, f"o texto da cena {s['n']} chega na ilustração: {top + block:.0f}"
        # a ilustração ocupa o espaço livre embaixo do texto: o topo dela (y 190 no espaço antigo) logo abaixo do texto,
        # o mais grande que couber até y 1880 (as ilustrações têm uns 680 de altura) e até 1,18 (largura)
        livre = 1880 - (top + block) - 40
        kv = min(1.18, livre / 680)
        sobra = (livre - 680 * kv) / 2        # quando a escala chega no limite, a ilustração fica no meio do espaço
        s["ilu_k"], s["ilu_c"] = kv, (540, top + block + 40 + sobra + (CY - 190) * kv)
    # ilustração
    ik, ic = s.get("ilu_k", ILU_K), s.get("ilu_c", ILU_C)
    pin = prog(t, t0, t0 + 0.5)
    pout = io3(prog(t, t1 - 0.32, t1))
    c.push_group()
    k = lerp(0.95, 1.0, out3(pin)) * lerp(1.0, 1.05, pout) * ik
    c.translate(ic[0], ic[1] + 26 * (1 - out3(pin)))
    c.scale(k, k)
    c.translate(-CX, -CY)
    s["ilu"](c, t, s)
    c.pop_group_to_source()
    c.paint_with_alpha(min(1.0, pin * 1.6) * a)
    c.push_group()
    c.translate(-60 * pout, 0)
    tag = f"{s['n']:02d}  ·  {s['tag']}"
    pill(c, TX_L, top, tag, s["g"][0], s["g"][1], t, t0 + 0.05, size=PILL_S)
    head_lines(c, s["head"], TX_L, top + ph + 38 + size * 0.8, size, size * 1.18, "white", t, t0 + 0.15)
    y = top + ph + 38 + alt + 50 + CHIP_H / 2
    for j, (tc, ic, label, icol, src) in enumerate(s["chips"]):
        zv.chip(c, TX_L, y + j * SLOT, label, ic, icol, t, tc, size=CHIP_S, h=CHIP_H,
                src=ilu_pt(src, s) if src else None)
    if nota:
        q = prog(t, s["t_nota"], s["t_nota"] + 0.5)
        if q > MIN_P:
            yn = top + ph + 38 + alt + (50 + n * SLOT if n else 0) + 26 + 4
            c.rectangle(TX_L, yn - 4, 5, NOTA_LH * len(nota) - 4)
            col(c, s["cor"], out3(q))
            c.fill()
            for j, ln in enumerate(nota):
                tx(c, ln, TX_L + 24 + 10 * (1 - out3(q)), yn + NOTA_S * 0.95 + NOTA_LH * j - 4, NOTA_S, "z_muted",
                   out3(q), bold=False, align="l")
    c.pop_group_to_source()
    c.paint_with_alpha(a)


def confere_coluna():
    """As etiquetas e as notas da coluna não podem entrar na ilustração."""
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 8, 8)
    c = cairo.Context(surf)
    for s in SCENES:
        for _, _, label, _, _ in s["chips"]:
            font(c, CHIP_S, bold=True)
            dir_ = TX_L + adv(c, label) + CHIP_H + 34
            assert dir_ <= COL_MAX, f"etiqueta '{label}' vai até x {dir_:.0f}"
        for ln in s.get("nota", []):
            font(c, NOTA_S)
            dir_ = TX_L + 24 + adv(c, ln)
            assert dir_ <= COL_MAX, f"nota '{ln}' vai até x {dir_:.0f}"


def progresso(c, t):
    """Dez traços no alto: a cena atual em laranja."""
    if t < K["sw1"] + 0.2 or t > K["sw2"]:
        return
    a = prog(t, K["sw1"] + 0.2, K["sw1"] + 0.7) * (1 - prog(t, K["sw2"] - 0.3, K["sw2"]))
    w, gap = 44, 10
    x0 = W / 2 - (10 * w + 9 * gap) / 2
    for i, s in enumerate(SCENES):
        q = clamp((t - s["t0"]) / max(0.1, s["t1"] - s["t0"]))
        rrect(c, x0 + i * (w + gap), 56, w, 6, 3)
        col(c, "z_line", a)
        c.fill()
        if q > 0:
            rrect(c, x0 + i * (w + gap), 56, w * q, 6, 3)
            col(c, "z_orange", a)
            c.fill()


# ───────────────────────────── fundo, título e marca ─────────────────────────────
def navy_now(t):
    return K["sw1"] <= t < K["sw2"]


def cor_cena(t):
    for s in SCENES:
        if s["t0"] - 0.3 <= t <= s["t1"]:
            return P[s["cor"]]
    return P["z_blue"]


def bg(c, t):
    off = (t * 14) % cv.DOT_SP
    if navy_now(t):
        c.set_source(GRAD_N)
        c.paint()
        glow(c, 260 + 60 * math.cos(t * 0.19), 960 + 40 * math.sin(t * 0.23), 700, "z_blue", 0.12)
        zv.glow_rgb(c, CX + 40 * math.sin(t * 0.3), CY - 40, 760, cor_cena(t), 0.16)
        c.set_source_surface(DOTS_N, -cv.DOT_SP + off, -cv.DOT_SP + off * 0.5)
        c.mask(DOT_MASK)
    else:
        c.set_source(GRAD_L)
        c.paint()
        glow(c, 1500 + 70 * math.sin(t * 0.21), 330 + 50 * math.cos(t * 0.17), 860, "z_orange", 0.16)
        glow(c, 240 + 60 * math.cos(t * 0.19), 960 + 40 * math.sin(t * 0.23), 680, "z_navy2", 0.10)
        c.set_source_surface(DOTS_L, -cv.DOT_SP + off, -cv.DOT_SP + off * 0.5)
        c.mask(DOT_MASK)


CL_S, CL_TOPO = 1.25, 120
CL_FIM_S, CL_FIM_TOPO = 1.08, 140
if H > W:
    CL_TOPO, CL_FIM_TOPO = 560, 590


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
        stroke_poly(c, [(x0, y - 13), (x0 + sg * L, y - 13)], "z_orange", 3, al)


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


def selo(c, t):
    """Selo da Cúria no canto (só a logo horizontal: este vídeo não é de um produto)."""
    t0, t1 = K["voa"] + 0.35, K["fim"]
    if t < t0 or t > t1 + 0.3:
        return
    p = prog(t, t0, t0 + 0.3)
    a = min(1.0, p * 1.6) * (1 - prog(t, t1, t1 + 0.15))
    if a <= MIN_P:
        return
    x, y, w, h = cm.SELO
    e = oback(p, 1.6) if p < 1 else 1.0
    c.save()
    em(c, x + w / 2, y + h / 2, e)
    c.push_group()
    shadow(c, x, y, w, h, 18, 18, 0.25, 8)
    rrect(c, x, y, w, h, 18)
    c.set_source_rgb(1, 1, 1)
    c.fill_preserve()
    c.set_source_rgba(*cm.NAVY, 0.08)
    c.set_line_width(1.5)
    c.stroke()
    lx, ly = x + (w - 376 * cm.SELO_S) / 2, y + (h - 110 * cm.SELO_S) / 2
    cv.logo(c, lx, ly, cm.SELO_S)
    for tb in [t0 + 1.2 + 9 * k for k in range(14)]:
        cv.logo_shine(c, lx, ly, cm.SELO_S, prog(t, tb, tb + 0.9))
    c.pop_group_to_source()
    c.paint_with_alpha(a)
    c.restore()


def titulo(c, t):
    """"O fim da escala 6x1 na paróquia": o 6x1 é riscado e vira 5x2."""
    if t < K["tit"] or t >= K["sw1"] + 0.1:
        return
    p = prog(t, K["tit"], K["tit"] + 0.5)
    vt = H > W
    pill(c, W / 2, 560 if vt else 165, "INFORMATIVO", "z_orange", "z_orange2", t, K["tit"], size=30, align="c")
    head_lines(c, ["O FIM DA ESCALA"], W / 2, 730 if vt else 330, 88 if vt else 96, 110, "z_ink", t,
               K["tit"] + 0.08, align="c")
    # 6x1 e 5x2
    q6 = prog(t, K["tit_6x1"], K["tit_6x1"] + 0.5)
    q5 = prog(t, K["tit_5x2"], K["tit_5x2"] + 0.55)
    mv = io3(q5)
    yb = 1010 if vt else 640
    c.save()
    em(c, W / 2, yb - 80, 0.95 if vt else 1.2)       # números maiores (3ª versão); no vertical cabem 0,95
    if q6 > MIN_P:
        x6 = lerp(W / 2, W / 2 - 290, mv)
        s6 = lerp(1.0, 0.72, mv)
        c.save()
        em(c, x6, yb - 80, oback(q6, 1.5) * s6)
        tx(c, "6×1", x6, yb, 230, "z_ink", min(1, q6 * 2) * lerp(1, 0.45, mv))
        r = prog(t, K["risco"], K["risco"] + 0.35)
        if r > MIN_P:
            xa, xb = x6 - 230, x6 + 230
            c.move_to(xa, yb - 40)
            c.line_to(lerp(xa, xb, out3(r)), yb - 40 - 110 * out3(r))
            col(c, "e_no")
            c.set_line_width(22)
            c.set_line_cap(cairo.LINE_CAP_ROUND)
            c.stroke()
        c.restore()
    if q5 > MIN_P:
        x5 = W / 2 + 250
        stroke_poly(c, [(W / 2 - 40, yb - 80), (W / 2 - 40 + 60 * out3(q5), yb - 80)], "z_orange", 10, out3(q5))
        stroke_poly(c, [(W / 2 - 4, yb - 104), (W / 2 + 24, yb - 80), (W / 2 - 4, yb - 56)], "z_orange", 10,
                    prog(q5, 0.5, 1))
        c.save()
        em(c, x5, yb - 80, oback(q5, 1.8))
        g = cairo.LinearGradient(x5 - 200, 0, x5 + 200, 0)
        g.add_color_stop_rgb(0, *P["z_orange"])
        g.add_color_stop_rgb(1, *P["z_orange2"])
        font(c, 230, bold=True)
        w5 = adv(c, "5×2")
        c.move_to(x5 - w5 / 2 + 40, yb)
        c.text_path("5×2")
        c.set_source(g)
        c.fill()
        c.restore()
    c.restore()
    sq = prog(t, K["tit_sub"], K["tit_sub"] + 0.5)
    if sq > MIN_P:
        tx(c, "O que muda no dia a dia da paróquia", W / 2, (1190 if vt else 815) + 14 * (1 - out3(sq)), 46 if vt else 54, "z_sub", out3(sq),
           bold=False)
    bq = prog(t, K["tit_base"], K["tit_base"] + 0.5)
    if bq > MIN_P:
        tx(c, "Com base na EC nº 141/2026, no decreto e na Portaria MTE nº 2.041/2026", W / 2, 1290 if vt else 925, 24 if vt else 27,
           "z_sub", 0.8 * out3(bq), bold=False)


def final(c, t):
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
    it = [(s_, FIM["M"] + wf[2 + k]["ini"], cor, True) for k, (s_, cor) in enumerate(
        [("Missão", "z_ink"), ("de", "z_ink"), ("servir", "z_orange2"), ("a", "z_orange2"), ("Igreja", "z_orange2")])]
    synced_words(c, it, W / 2, yb, 62, t)
    q = prog(t, FIM["M"] + wf[-1]["ini"] + 0.15, FIM["M"] + wf[-1]["ini"] + 0.75)
    if q > MIN_P:
        L = 300 * out3(q)
        stroke_poly(c, [(W / 2 - L, yb + 34), (W / 2 + L, yb + 34)], "z_orange", 4, 0.9)


CAPA = False      # --capa: o 1º quadro do vídeo é a capa (a miniatura que WhatsApp e redes mostram)


def capa(c):
    """Capa do vídeo (miniatura): fundo claro, a logo, "O FIM DA ESCALA", 6×1 riscado → 5×2 e um painel marinho com a
    igreja, o selo "sim" e a semana com as duas folgas. 16:9: texto à esquerda e o painel à direita; 9:16: empilhado."""
    vt = H > W
    T_ = 1000.0                       # instante "depois de tudo" para as peças animadas
    c.set_source(GRAD_L)
    c.paint()
    glow(c, W * (0.3 if vt else 0.25), H * 0.45, 900, "z_orange", 0.18)
    glow(c, W * 0.8, H * 0.8, 800, "z_navy2", 0.10)
    c.set_source_surface(DOTS_L, -cv.DOT_SP, -cv.DOT_SP)
    c.mask(DOT_MASK)
    gw, gh = cm.GEO["tamanho"]
    if vt:
        ls = 0.40
        cm.logo_v(c, W / 2 - gw * ls / 2, 80, ls)
        pill(c, W / 2, 330, "INFORMATIVO", "z_orange", "z_orange2", T_, 0, size=32, align="c")
        tx(c, "O FIM DA", W / 2, 520, 124, "z_ink")
        tx(c, "ESCALA", W / 2, 650, 124, "z_ink")
        xc, yb, sz = W / 2, 880, 190
        tx(c, "O que muda na paróquia", W / 2, 985, 52, "z_sub", bold=False)
        px, py, pw, ph = 60, 1060, W - 120, 800
    else:
        ls = 0.30
        cm.logo_v(c, 110, 70, ls)
        pill(c, 110, 290, "INFORMATIVO", "z_orange", "z_orange2", T_, 0, size=30)
        tx(c, "O FIM DA", 104, 470, 132, "z_ink", align="l")
        tx(c, "ESCALA", 104, 610, 132, "z_ink", align="l")
        xc, yb, sz = None, 830, 190
        tx(c, "O que muda na paróquia", 110, 945, 50, "z_sub", bold=False, align="l")
        px, py, pw, ph = 1070, 90, 760, 900
    # 6×1 riscado → 5×2
    font(c, sz, bold=True)
    w6, w5 = adv(c, "6×1"), adv(c, "5×2")
    seta = 170
    x0 = (xc - (w6 + seta + w5) / 2) if vt else 104
    tx(c, "6×1", x0, yb, sz, "z_ink", 0.45, align="l")
    c.move_to(x0 - 10, yb - sz * 0.2)
    c.line_to(x0 + w6 + 10, yb - sz * 0.62)
    col(c, "e_no")
    c.set_line_width(sz * 0.09)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.stroke()
    ax = x0 + w6 + 38
    ay = yb - sz * 0.36
    stroke_poly(c, [(ax, ay), (ax + seta - 76, ay)], "z_orange", 11)
    stroke_poly(c, [(ax + seta - 104, ay - 28), (ax + seta - 74, ay), (ax + seta - 104, ay + 28)], "z_orange", 11)
    g = cairo.LinearGradient(x0 + w6 + seta, 0, x0 + w6 + seta + w5, 0)
    g.add_color_stop_rgb(0, *P["z_orange"])
    g.add_color_stop_rgb(1, *P["z_orange2"])
    c.move_to(x0 + w6 + seta, yb)
    c.text_path("5×2")
    c.set_source(g)
    c.fill()
    # painel marinho
    shadow(c, px, py, pw, ph, 48, 40, 0.35, 18)
    rrect(c, px, py, pw, ph, 48)
    gp = cairo.LinearGradient(px, py, px + pw, py + ph)
    gp.add_color_stop_rgb(0, *P["z_hi"])
    gp.add_color_stop_rgb(1, *P["z_lo"])
    c.set_source(gp)
    c.fill()
    c.save()
    rrect(c, px, py, pw, ph, 48)
    c.clip()
    glow(c, px + pw / 2, py + ph * 0.42, pw * 0.75, "z_orange", 0.20)
    c.set_source_surface(DOTS_N, -cv.DOT_SP, -cv.DOT_SP)
    c.paint_with_alpha(0.6)
    cxp = px + pw / 2
    base = py + ph * 0.66
    igreja(c, cxp, base, 0.86 if vt else 0.82, 1.0)
    marca_resp(c, cxp + pw * 0.27, py + ph * (0.17 if vt else 0.16), 70, True, T_, 0)
    tx(c, "SIM", cxp + pw * 0.27, py + ph * (0.17 if vt else 0.16) + 118, 44, "e_ok", track=4)
    # semana com as duas folgas
    n, gap = 7, 10
    wcel = (pw - 70 - gap * 6) / n
    hcel = 128 if vt else 118
    y0 = py + ph - hcel - 44
    for k, d in enumerate(DIAS):
        fl = k >= 5
        dia_cell(c, px + 35 + k * (wcel + gap), y0, wcel, hcel, d, "folga" if fl else "trab",
                 sub="FOLGA" if fl else None, fs=32 if vt else 30)
    c.restore()


def frame(c, t):
    if CAPA and t < 0.5 / FPS:
        capa(c)
        return
    c.new_path()
    bg(c, t)
    if t < K["sw1"] + 0.1:
        curia_abertura(c, t)
        titulo(c, t)
    if navy_now(t):
        for s in SCENES:
            if s["t0"] <= t <= s["t1"]:
                cena(c, t, s)
        progresso(c, t)
    final(c, t)
    sweep(c, t, K["sw1"], 1, ("z_orange", "z_navy2", "z_hi"))
    sweep(c, t, K["sw2"], -1, ("z_navy2", "z_orange", "white"))
    selo(c, t)


# ───────────────────────────── trilha sonora ─────────────────────────────
TP_MAX = -1.8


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

    def popp():
        k = np.arange(int(0.12 * SR)) / SR
        f = 420 + 900 * np.exp(-k / 0.018)
        ph = TAU * np.cumsum(f) / SR
        return np.sin(ph) * np.exp(-k / 0.035) * np.minimum(1, k / 0.002)

    def thud():
        k = np.arange(int(0.35 * SR)) / SR
        ph = TAU * np.cumsum(90 + 60 * np.exp(-k / 0.03)) / SR
        return np.sin(ph) * np.exp(-k / 0.08) * np.minimum(1, k / 0.002)

    # ── música (96 bpm; D – A – Bm – G), mais leve sob a fala longa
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
    # título: o 6x1 entra, o risco, o 5x2
    add(sfx, thud(), K["tit_6x1"] + 0.1, 0.28)
    add(sfx, whoosh(0.4, 0.22, 600, 7000), K["risco"] - 0.1, 0.12, 0.3)
    add(sfx, thud(), K["risco"] + 0.3, 0.2, 0.2)
    add(sfx, whoosh(0.5, 0.3, 300, 5000), K["tit_5x2"] - 0.1, 0.1, 0.4)
    for i, mm in enumerate((79, 83, 86)):
        add(sfx, bell(mm, 2.0), K["tit_5x2"] + 0.2 + i * 0.06, 0.06, -0.2 + 0.2 * i)
    for tc in (K["sw1"], K["sw2"]):
        add(sfx, whoosh(0.9, 0.42, 200, 6500), tc - 0.42, 0.24)
        add(sfx, boom(), tc, 0.2)
    add(sfx, bell(74), K["sw2"] + 0.1, 0.13, -0.2)
    add(sfx, bell(81), K["sw2"] + 0.16, 0.07, 0.2)
    pr = random.Random(5)
    for i, s in enumerate(SCENES):
        if i:
            add(sfx, whoosh(0.7, 0.36, 250, 6000), s["t0"] - 0.3, 0.13, pr.uniform(-0.3, 0.3))
        for tc, *_ in s["chips"]:
            add(sfx, blip(pr.choice([81, 83, 86]), 0.05), tc + 0.05, 0.03, 0.2)
            add(sfx, whoosh(0.35, 0.18, 800, 7000), tc, 0.035, -0.2)
    # respostas: sim (sino) e não (pancada)
    for tk in (K["q_sim"], K["f_24"] + 0.9, K["s_col"] + 0.3):
        add(sfx, popp(), tk, 0.14, 0.2)
        add(sfx, bell(86, 1.6), tk + 0.06, 0.05, 0.2)
    for tk in (K["f_div"] + 0.2, K["a1x"], K["a2x"]):
        add(sfx, thud(), tk + 0.05, 0.25, 0.1)
    for tk in (K["q_doc"], K["q_clt"], K["m_sal"], K["w_b2"], K["w_b3"], K["w_ja"] + 0.2, K["d_16"], K["d_14"],
               K["p1"], K["p2"], K["p3"], K["p_red"], K["a1"], K["a2"], K["a3"], K["a3x"], K["h_form"], K["s_ind"],
               K["dp_ct"], K["dp_es"]):
        add(sfx, popp(), tk + 0.05, 0.1, pr.uniform(-0.3, 0.3))
    for k in range(2):
        add(sfx, blip(84 + 3 * k, 0.06), K["m_folga"] + k * 0.15 + 0.2, 0.04, 0.3)
    add(sfx, whoosh(0.9, 0.5, 300, 5000), K["dp_voa"], 0.12, 0.3)
    add(sfx, whoosh(0.6, 0.3, 300, 5000), K["f_sep"] + 0.2, 0.06, -0.2)
    add(sfx, whoosh(0.6, 0.3, 300, 5000), K["f_sab"] + 0.2, 0.06, 0.2)
    add(sfx, whoosh(0.6, 0.3, 300, 5000), K["f_dom"] + 0.25, 0.06, 0.2)
    # encerramento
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
    duck = 1 - 0.72 * np.interp(tt, np.arange(len(envc)) / cr, envc)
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
    ap = argparse.ArgumentParser()
    ap.add_argument("--imagens", required=True)
    ap.add_argument("--vo", required=True)
    ap.add_argument("--out", default="curia-online-escala-6x1.mp4")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--stills", default="")
    ap.add_argument("--dir", default=".")
    ap.add_argument("--audio", default="")
    ap.add_argument("--capa", action="store_true", help="o 1º quadro do vídeo é a capa")
    ap.add_argument("--thumb", default="", help="só grava a capa neste PNG")
    ap.add_argument("--vertical", action="store_true", help="1080x1920 (lido antes dos imports)")
    args = ap.parse_args()
    load_assets(args.imagens, args.vo)
    global CAPA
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
        print("cenas:", ", ".join(f"{s['n']}:{s['t0']:.2f}-{s['t1']:.2f}" for s in SCENES))
        return
    tmp = tempfile.mkdtemp(prefix="escala_video_")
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
