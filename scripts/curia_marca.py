#!/usr/bin/env python3
"""Marca Cúria Online: a logo vertical e as animações da marca (abertura "Cúria Online apresenta", selo no canto
durante o vídeo e encerramento com o bordão), para os vídeos dos produtos do Cúria Online.

Logo vertical (desde o vídeo do Cúria Zap, nov/2026): a logo nova enviada pelo usuário (CURIA ONLINE - VERTICAL.png,
244x310): o círculo com os anéis laranja e marinho e a estrela vazada, as duas figuras com os braços cruzados embaixo
dele, "CURIA", "ONLINE DO BRASIL" e "gestão pastoral e financeira" (em laranja). Ela substituiu a logo antiga, tirada da
abertura de referência (mãos se tocando, barra e ®). O símbolo (anéis, estrela e figuras) é o mesmo da logo do Cúria Zap
(CURIAZAP.png, 1272x616), que tem 2,5 vezes mais resolução: ele vem de lá, na escala e na posição medidas por
correlação (0,403 e (43, 0) px da vertical; diferença média de 0,8%). "CURIA" e as duas linhas de baixo têm desenho
próprio na vertical e vêm dela, ampliadas, com as bordas refeitas. Cada parte vira uma máscara 4x maior (K); as
unidades da logo são os pixels da vertical x 1,6 (391 x 496). As cores são as oficiais, as mesmas dos PNGs: marinho
#05144F e laranja #F5A23D.

Montar as máscaras (uma vez; já estão prontas em base/marca/):
  python curia_marca.py --vertical "CURIA ONLINE - VERTICAL.png" --simbolo CURIAZAP.png --horizontal 5.png --dir PASTA

Abertura "Cúria Online apresenta" (abertura()): traços girando, as duas figuras chegam girando e cruzam os braços num
clarão, nascem os anéis e a estrela, e a onda líquida (onda()) atravessa a tela e revela "CURIA"; sobem "ONLINE DO
BRASIL" e "gestão pastoral e financeira". No 2º vídeo do Cúria Festa na maquininha foi testada a própria referência em
tela cheia no lugar disso, e o usuário recusou: "qualidade horrível e lento". Fica esta, desenhada em vetor.
"""
import argparse
import json
import math
import os

import cairo
import cv2
import numpy as np
from PIL import Image
from scipy import ndimage as ni

import curia_video as cv
from curia_video import PI, TAU, prog, lerp, out3, io3, bump, oback, clamp, smooth, rrect, shadow, glow, font, adv, text

K = 4                                   # ampliação das máscaras
U = 1.6                                 # unidades da logo por pixel da vertical
SIMB_ESC, SIMB_POS = 0.403, (43.0, 0.0)  # símbolo da logo do Zap -> pixels da vertical
NAVY = tuple(v / 255 for v in (5, 20, 79))        # cores oficiais
LARANJA = tuple(v / 255 for v in (245, 162, 61))
_TINTAS = np.array([[5, 20, 79.0], [245, 162, 61.0], [255, 255, 255.0]])
# faixas da vertical (px): "CURIA", "ONLINE DO BRASIL" e "gestão pastoral e financeira"
V_CURIA = (0, 188, 244, 262)
V_SUB = (0, 262, 244, 291)
V_SUB2 = (0, 291, 244, 310)
PARTES = ("anel_ouro", "anel_navy", "estrela", "navy", "ouro", "curia", "sub", "sub2")


# ───────────────────────────── montagem das máscaras ─────────────────────────────
def tintas(path):
    """Alfa de cada tinta (marinho, laranja, branco) de um PNG com fundo transparente, por desmistura das cores
    pré-multiplicadas."""
    a = np.asarray(Image.open(path).convert("RGBA")).astype(np.float64)
    al = a[..., 3] / 255
    pm = a[..., :3] * al[..., None]
    w = np.einsum("ij,hwj->hwi", np.linalg.inv(_TINTAS.T), pm)
    w = np.clip(w, 0, None)
    s = w.sum(2)
    w *= (al / np.maximum(s, 1e-6))[..., None] * (s > 1e-6)[..., None]
    return w[..., 0], w[..., 1], w[..., 2], al


def simbolo(zn, zo, zw):
    """Separa o símbolo (x < 400 da logo do Zap) em anéis, estrela e figuras. O círculo é a borda de fora do anel
    laranja, achada em raios a partir de um centro aproximado (sem os ângulos de baixo, onde os braços continuam) e
    ajustada por mínimos quadrados. A estrela é o vazado dentro do círculo, ligado ao centro. Devolve as máscaras e a
    geometria (px da imagem)."""
    H, W = zn.shape
    reg = np.zeros((H, W), bool)
    reg[:460, :400] = True
    n, o, w = zn * reg, zo * reg, zw * reg
    ys, xs = np.nonzero((o + n)[:240] > 0.5)
    cx0, cy0 = xs.mean(), ys.mean()
    pts = []
    for ang in np.radians(np.arange(0, 360, 1.5)):
        if 0.30 * np.pi < ang < 0.70 * np.pi:
            continue
        ult, vazio, viu = None, 0, False
        for d in np.arange(5, 220, 0.5):
            x_, y_ = cx0 + d * np.cos(ang), cy0 + d * np.sin(ang)
            xi, yi = int(round(x_)), int(round(y_))
            if not (0 <= xi < W and 0 <= yi < H):
                break
            if o[yi, xi] + n[yi, xi] > 0.5:          # anéis encostados (laranja, marinho, laranja): segue
                viu, vazio = True, 0
                if o[yi, xi] > 0.5:
                    ult = (x_, y_)
            elif viu:
                vazio += 0.5
                if vazio > 6:
                    break
        if ult is not None:
            pts.append(ult)
    P = np.array(pts)
    A = np.c_[2 * P[:, 0], 2 * P[:, 1], np.ones(len(P))]
    b = (P ** 2).sum(1)
    sol = np.linalg.lstsq(A, b, rcond=None)[0]
    cx, cy = sol[0], sol[1]
    R = float(np.sqrt(sol[2] + cx * cx + cy * cy))
    ok = np.abs(np.hypot(P[:, 0] - cx, P[:, 1] - cy) - R) < 2.5     # tira as pontas da estrela
    sol = np.linalg.lstsq(A[ok], b[ok], rcond=None)[0]
    cx, cy = sol[0], sol[1]
    R = float(np.sqrt(sol[2] + cx * cx + cy * cy))
    yy, xx = np.mgrid[0:H, 0:W]
    r = np.hypot(xx - cx, yy - cy)
    vaz = ((n + o + w) < 0.5) & (r < R - 0.5)
    lab, _ = ni.label(vaz)
    cid = lab[int(round(cy)), int(round(cx))]
    assert cid, "a estrela não está no centro do círculo"
    estrela = np.clip(1 - (n + o), 0, 1) * ni.binary_dilation(lab == cid, iterations=2) * (r < R + 1)
    dentro = np.clip((R + 1.0 - r) / 2.0 + 0.5, 0, 1)
    anel_o, anel_n = o * dentro, n * dentro
    fig_o, fig_n = o * (1 - dentro), n * (1 - dentro)
    cab = {}
    for nome, m in (("navy", fig_n), ("ouro", fig_o)):
        lab2, k = ni.label(m > 0.5)
        best = None
        for i in range(1, k + 1):
            sel = lab2 == i
            ys2, xs2 = np.nonzero(sel)
            hh, ww = np.ptp(ys2) + 1, np.ptp(xs2) + 1
            circ = sel.sum() / (np.pi * (max(hh, ww) / 2) ** 2)
            if sel.sum() > 500 and circ > 0.85 and (best is None or circ > best[0]):
                best = (circ, xs2.mean(), ys2.mean(), (hh + ww) / 4)
        assert best, f"cabeça {nome} não encontrada"
        cab[nome] = best[1:]
    jn = ni.binary_dilation(fig_n > 0.5, iterations=3)
    jo = ni.binary_dilation(fig_o > 0.5, iterations=3)
    jj = jn & jo & (yy > cy + R) & (np.abs(xx - cx) < R * 0.5)
    ys3, xs3 = np.nonzero(jj)
    return dict(anel_ouro=anel_o, anel_navy=anel_n, estrela=estrela, navy=fig_n, ouro=fig_o), dict(
        centro=(float(cx), float(cy)), raio=R, cabeca_navy=cab["navy"], cabeca_ouro=cab["ouro"],
        cruza=(float(xs3.mean()), float(ys3.mean())))


def _caixa(m, thr=0.5):
    ys, xs = np.nonzero(m > thr)
    return [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]


def _salva(m, path):
    Image.fromarray(np.clip(m * 255 + 0.5, 0, 255).astype(np.uint8), "L").save(path)


def monta(vertical, simb, horizontal, out_dir):
    """Máscaras da logo vertical (cl_*.png), a geometria (cl.json) e a logo horizontal do selo (curia_h.png)."""
    vn, vo, _, _ = tintas(vertical)
    zn, zo, zw, _ = tintas(simb)
    partes, g = simbolo(zn, zo, zw)
    hv, wv = vn.shape
    Wm, Hm = int(round(wv * U * K)), int(round(hv * U * K))
    f = SIMB_ESC * U * K
    Mz = np.float32([[f, 0, SIMB_POS[0] * U * K], [0, f, SIMB_POS[1] * U * K]])
    os.makedirs(out_dir, exist_ok=True)
    geo = dict(tamanho=[round(wv * U, 2), round(hv * U, 2)])
    for nome, m in partes.items():
        mk = np.clip(cv2.warpAffine(m.astype(np.float32), Mz, (Wm, Hm), flags=cv2.INTER_CUBIC, borderValue=0), 0, 1)
        _salva(mk, os.path.join(out_dir, f"cl_{nome}.png"))
        geo[nome] = [round(v / K, 2) for v in _caixa(mk)]

    def zu(p):
        return [round((p[0] * SIMB_ESC + SIMB_POS[0]) * U, 2), round((p[1] * SIMB_ESC + SIMB_POS[1]) * U, 2)]

    geo["centro"] = zu(g["centro"])
    geo["raio"] = round(g["raio"] * SIMB_ESC * U, 2)
    geo["cruza"] = zu(g["cruza"])
    geo["cabeca_navy"] = zu(g["cabeca_navy"][:2]) + [round(g["cabeca_navy"][2] * SIMB_ESC * U, 2)]
    geo["cabeca_ouro"] = zu(g["cabeca_ouro"][:2]) + [round(g["cabeca_ouro"][2] * SIMB_ESC * U, 2)]
    # textos: ampliados 6,4x com as bordas refeitas (os finos com transição mais larga, para não quebrar)
    for nome, faixa, tinta, afia in (("curia", V_CURIA, vn, 0.16), ("sub", V_SUB, vn, 0.24), ("sub2", V_SUB2, vo, 0.26)):
        x0, y0, x1, y1 = faixa
        m = np.zeros_like(tinta)
        m[y0:y1, x0:x1] = tinta[y0:y1, x0:x1]
        up = np.clip(cv2.resize(ni.gaussian_filter(m, 0.35).astype(np.float32), None, fx=U * K, fy=U * K,
                                interpolation=cv2.INTER_CUBIC), 0, 1)
        x = np.clip((up - (0.5 - afia)) / (2 * afia), 0, 1)
        mk = (x * x * (3 - 2 * x))[:Hm, :Wm]
        _salva(mk, os.path.join(out_dir, f"cl_{nome}.png"))
        geo[nome] = [round(v / K, 2) for v in _caixa(mk)]
    with open(os.path.join(out_dir, "cl.json"), "w", encoding="utf-8") as fh:
        json.dump(geo, fh, indent=1)
    Image.open(horizontal).convert("RGB").save(os.path.join(out_dir, "curia_h.png"))
    return geo


# ───────────────────────────── desenho ─────────────────────────────
MASK = {}
GEO = {}


def carrega(img_dir):
    """Máscaras e geometria da logo vertical; a logo horizontal (curia_h.png) vai para curia_video.LOGO."""
    for nome in PARTES:
        a = np.asarray(Image.open(os.path.join(img_dir, f"cl_{nome}.png")).convert("L"))
        h, w = a.shape
        s = cairo.ImageSurface(cairo.FORMAT_A8, w, h)
        v = np.ndarray((h, s.get_stride()), np.uint8, s.get_data())
        v[:, :w] = a
        s.mark_dirty()
        MASK[nome] = s
    with open(os.path.join(img_dir, "cl.json"), encoding="utf-8") as f:
        GEO.update(json.load(f))
    cv.LOGO = cv.build_logo(os.path.join(img_dir, "curia_h.png"))


def mascara(c, nome, rgb, a=1.0):
    if a <= 0.004:
        return
    c.save()
    c.scale(1 / K, 1 / K)
    c.set_source_rgba(*rgb, a)
    c.mask_surface(MASK[nome], 0, 0)
    c.restore()


def aneis(c, a=1.0):
    """Anéis do círculo (laranja e marinho, com a estrela vazada), em coordenadas da logo."""
    mascara(c, "anel_ouro", LARANJA, a)
    mascara(c, "anel_navy", NAVY, a)


def em_volta(c, px, py, k=1.0, ang=0.0):
    """Escala e giro em volta de (px, py)."""
    c.translate(px, py)
    if ang:
        c.rotate(ang)
    c.scale(k, k)
    c.translate(-px, -py)


def logo_v(c, x, y, s, a=1.0, disc=1.0, estrela=1.0, figuras=1.0, curia=1.0, sub=1.0, **_):
    """Logo vertical inteira (ou em partes, com a opacidade de cada uma) com o canto de cima à esquerda em (x, y).
    disc = os anéis do círculo; sub = as duas linhas de baixo."""
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    aneis(c, disc * a)
    mascara(c, "estrela", (1, 1, 1), estrela * a)
    mascara(c, "navy", NAVY, figuras * a)
    mascara(c, "ouro", LARANJA, figuras * a)
    mascara(c, "curia", NAVY, curia * a)
    mascara(c, "sub", NAVY, sub * a)
    mascara(c, "sub2", LARANJA, sub * a)
    c.restore()


def brilho_logo(c, x, y, s, p):
    """Faixa de luz passando pelas partes marinho e laranja da logo vertical."""
    if p <= 0 or p >= 1:
        return
    w, h = GEO["tamanho"]
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    sx = lerp(-120, w + 120, p)
    g = cairo.LinearGradient(sx - 50, 0, sx + 50, 90)
    g.add_color_stop_rgba(0, 1, 1, 1, 0)
    g.add_color_stop_rgba(0.5, 1, 1, 1, 0.55)
    g.add_color_stop_rgba(1, 1, 1, 1, 0)
    c.push_group()
    for nome in ("anel_ouro", "anel_navy", "navy", "ouro", "curia", "sub", "sub2"):
        mascara(c, nome, (1, 1, 1))
    mask = c.pop_group()
    c.set_source(g)
    c.mask(mask)
    c.restore()


def particulas(c, t, cx, cy, raio, t0, n=34, seed=4, a=1.0):
    """Pontinhos dourados subindo em volta da logo (como no fim da referência)."""
    if a <= 0.004 or t < t0:
        return
    r_ = np.random.default_rng(seed)
    for i in range(n):
        ang = r_.uniform(0, TAU)
        d = raio * r_.uniform(0.35, 1.0)
        vel = r_.uniform(18, 46)
        nasc = t0 + r_.uniform(0, 1.2)
        vida = r_.uniform(1.4, 2.6)
        u = (t - nasc) / vida
        if not 0 < u < 1:
            continue
        x = cx + d * math.cos(ang) + 14 * math.sin(t * 1.3 + i)
        y = cy + d * math.sin(ang) * 0.75 - vel * (t - nasc)
        rr = r_.uniform(1.6, 4.2) * (1 - 0.4 * u)
        al = math.sin(PI * u) * a * (0.9 if i % 3 else 0.6)
        c.arc(x, y, rr, 0, TAU)
        c.set_source_rgba(*(LARANJA if i % 4 else NAVY), al)
        c.fill()


# ── abertura "Cúria Online apresenta"
def redemoinho(c, t, t0, t1, cx, cy, escala):
    """Traços marinho e dourados girando e se abrindo a partir do centro."""
    p = prog(t, t0, t1)
    if p <= 0.004 or p >= 1:
        return
    r_ = np.random.default_rng(12)
    for i in range(14):
        cor = NAVY if i % 2 else LARANJA
        atraso = i * 0.035
        q = clamp((p - atraso) / (1 - atraso))
        if q <= 0:
            continue
        e = out3(q)
        raio = escala * lerp(10 + 6 * i, 120 + 26 * i, e)
        giro = r_.uniform(0, TAU) + (1 - e) * 5.5 + t * 0.6
        arco = lerp(0.6, r_.uniform(1.6, 3.4), e)
        lw = escala * r_.uniform(2.5, 9.0) * (1 - 0.5 * e)
        al = math.sin(PI * min(1.0, q * 1.15)) * (0.9 if i % 2 else 0.8)
        c.arc(cx, cy, raio, giro, giro + arco)
        c.set_source_rgba(*cor, al)
        c.set_line_width(lw)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.stroke()


def clarao(c, t, t0, x, y, escala):
    """Clarão no toque: brilho branco com halo laranja e um risco horizontal de luz."""
    p = prog(t, t0, t0 + 0.55)
    if p <= 0.004 or p >= 1:
        return
    a = math.sin(PI * min(1.0, p * 1.4)) if p < 0.7 else (1 - p) / 0.3 * math.sin(PI * 0.98)
    a = clamp(a)
    g = cairo.RadialGradient(x, y, 0, x, y, 260 * escala)
    g.add_color_stop_rgba(0, 1, 1, 1, a)
    g.add_color_stop_rgba(0.18, 1, 0.93, 0.78, 0.75 * a)
    g.add_color_stop_rgba(0.5, *LARANJA, 0.22 * a)
    g.add_color_stop_rgba(1, *LARANJA, 0)
    c.set_source(g)
    c.paint()
    c.save()
    c.translate(x, y)
    c.scale(1, 0.05)
    g = cairo.RadialGradient(0, 0, 0, 0, 0, 620 * escala)
    g.add_color_stop_rgba(0, 1, 1, 1, 0.9 * a)
    g.add_color_stop_rgba(0.4, *LARANJA, 0.35 * a)
    g.add_color_stop_rgba(1, *LARANJA, 0)
    c.set_source(g)
    c.arc(0, 0, 620 * escala, 0, TAU)
    c.fill()
    c.restore()


def ondas(c, t, t0, cx, cy, escala, n=3):
    """Anéis finos saindo do círculo."""
    for j in range(n):
        p = prog(t, t0 + j * 0.12, t0 + j * 0.12 + 0.8)
        if 0 < p < 1:
            c.arc(cx, cy, escala * lerp(80, 300, out3(p)), 0, TAU)
            c.set_source_rgba(*LARANJA, 0.55 * (1 - p))
            c.set_line_width(escala * (3.5 * (1 - p) + 1))
            c.stroke()


# ── onda líquida: a fita azul que atravessa a tela e revela "CURIA", como a da abertura de referência do usuário
# (ezgif-45934fee14dc3de6.mp4, de 6,4 s a 7,6 s). Uma fita grossa, brilhante e torcida (mostra a frente clara e o verso
# escuro) entra pela esquerda, atravessa a tela por cima do nome e sai pela direita; o rabo dela se abre em fios mais
# finos, que ficam para trás e se desfazem em respingos. O nome aparece atrás dela, da esquerda para a direita. As cores
# foram medidas na referência. A 1ª versão (uma faixa marinho chapada, com respingos sorteados de novo a cada 3 quadros)
# ficou "seca e dura" para o usuário.
ONDA_DUR = 1.15          # da entrada da onda até sumirem os últimos respingos (s)
ONDA_REVELA = (0.24, 0.64)   # o nome aparece nesse trecho (s depois da entrada): ponha a palavra "Cúria" no meio


def _hexa(h):
    return tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))


_AZ = {k: np.array(_hexa(v)) for k, v in dict(
    brilho="#A9BFD6", gota="#24477A", medio="#3E6390").items()}
_NIV = np.array([-1.0, -0.4, 0.15, 0.55, 1.0])     # níveis através da fita, de baixo (-1) para cima (1)
# perfis de cor de baixo para cima: a face larga virada para a luz, a face larga virada para baixo e a fita de perfil
# (vira um tubo fino). A torção passa de um para o outro sem saltos.
_CLARA = np.array([_hexa(h) for h in ("#0B2550", "#24476F", "#3E6390", "#5584B2", "#4A6E9D")])
_ESCURA = np.array([_hexa(h) for h in ("#071D3D", "#112D55", "#1C3C66", "#2B4E7D", "#3A5E8C")])
_TUBO = np.array([_hexa(h) for h in ("#0A2349", "#183660", "#2A4C7B", "#4268A0", "#2C4E7C")])
# fios que se soltam do rabo: (deslocamento e amplitude extra (× amplitude), comprimento de onda (× o da fita), fase,
# meia-largura (× a da fita), quanto duram (s), deriva vertical (px/s))
_FIOS = [(-0.26, 0.38, 0.56, 0.4, 0.62, 0.24, -60), (0.36, 0.30, 0.78, 2.3, 0.48, 0.30, 50),
         (0.06, 0.50, 0.46, 4.1, 0.36, 0.36, -30)]
_GOTAS = {}


def _perfil(m, niveis):
    return np.array([np.interp(niveis, _NIV, m[:, i]) for i in range(3)]).T


def _cores(tw, niveis):
    """Cor de cada amostra em cada nível, pela torção tw (cosseno do giro): +1 = face larga clara (com brilho),
    -1 = face larga escura, 0 = de perfil (tubo fino). Contínuo nos dois sentidos."""
    clara, escura, tubo = (_perfil(m, niveis)[None] for m in (_CLARA, _ESCURA, _TUBO))
    a = (np.abs(tw) ** 0.8)[:, None, None]
    col = np.where((tw >= 0)[:, None, None], tubo + (clara - tubo) * a, tubo + (escura - tubo) * a)
    b = np.clip((tw - 0.6) / 0.4, 0, 1) ** 1.5 * 0.75   # brilho na face clara bem virada para a luz
    k = int(np.argmin(np.abs(niveis - 0.55)))
    col[:, k] += (_AZ["brilho"] - col[:, k]) * b[:, None]
    return col


def _fita(c, xs, ys, meia, tw, alfa, niveis=_NIV, e=0.3):
    """Fita líquida com sombreado suave (malha de Coons, sem emendas): centro (xs, ys), meia-largura da face larga,
    torção tw (cosseno do giro) e opacidade, por amostra. O corte é uma elipse achatada (e = espessura / largura): ao
    girar, a fita estreita até um tubo, sem sumir. O contorno é preenchido com a malha, o que deixa a borda suavizada."""
    n = len(xs)
    if n < 3 or float(np.max(alfa)) < 0.004:
        return
    tx, ty = np.gradient(xs), np.gradient(ys)
    nr = np.hypot(tx, ty) + 1e-9
    nx, ny = ty / nr, -tx / nr                       # normal para cima
    h = meia * np.sqrt(tw ** 2 + e * e * (1 - tw ** 2))
    off = h[:, None] * niveis[None, :] + (np.abs(niveis) == 1)[None, :] * niveis[None, :] * 1.3
    px_ = xs[:, None] + nx[:, None] * off
    py_ = ys[:, None] + ny[:, None] * off
    cols = _cores(tw, niveis)
    malha = cairo.MeshPattern()
    for i in range(n - 1):
        a0, a1 = float(alfa[i]), float(alfa[i + 1])
        if a0 < 0.004 and a1 < 0.004:
            continue
        for l in range(len(niveis) - 1):
            malha.begin_patch()
            malha.move_to(px_[i, l], py_[i, l])
            malha.line_to(px_[i + 1, l], py_[i + 1, l])
            malha.line_to(px_[i + 1, l + 1], py_[i + 1, l + 1])
            malha.line_to(px_[i, l + 1], py_[i, l + 1])
            malha.set_corner_color_rgba(0, *cols[i, l], a0)
            malha.set_corner_color_rgba(1, *cols[i + 1, l], a1)
            malha.set_corner_color_rgba(2, *cols[i + 1, l + 1], a1)
            malha.set_corner_color_rgba(3, *cols[i, l + 1], a0)
            malha.end_patch()
    c.save()
    c.new_path()
    c.move_to(xs[0] + nx[0] * h[0], ys[0] + ny[0] * h[0])
    for i in range(1, n):
        c.line_to(xs[i] + nx[i] * h[i], ys[i] + ny[i] * h[i])
    for i in range(n - 1, -1, -1):
        c.line_to(xs[i] - nx[i] * h[i], ys[i] - ny[i] * h[i])
    c.close_path()
    c.set_source(malha)
    c.fill()
    c.restore()


class _Onda:
    """Geometria da onda no instante tau (s depois da entrada), em coordenadas do vídeo. k = escala da logo / 1,25."""

    def __init__(self, ymid, k, largura):
        self.ymid, self.k, self.Wt = ymid, k, largura
        self.A0, self.lam, self.W0, self.vp = 80 * k, 780 * k, 44 * k, 640 * k
        self.ts = np.linspace(0.30, 1.0, 141)
        self.xts = np.array([self.cauda(t) for t in self.ts])

    def cabeca(self, tau):
        e = 1 - (1 - clamp(tau / 0.66)) ** 1.5
        return lerp(-260 * self.k, self.Wt + 260 * self.k, e)

    def cauda(self, tau):
        return lerp(-700 * self.k, self.Wt + 300 * self.k, float(smooth(prog(tau, 0.30, 1.0))))

    def centro(self, x, tau):
        env = 0.45 + 0.55 * smooth((self.cabeca(tau) - x) / (520 * self.k))
        fase = TAU * (x - self.vp * tau) / self.lam + 0.6
        return self.ymid + self.A0 * env * (np.sin(fase) + 0.22 * np.sin(TAU * (x + 0.6 * self.vp * tau) /
                                                                          (0.47 * self.lam) + 1.3))

    def some(self, tau):
        return 1 - float(smooth(prog(tau, 0.78, 1.08)))


def _gotas(o):
    """Respingos (sorteados uma vez): os da ponta, que saltam quando ela passa, e os do rabo, quando ele se abre em
    fios. Cada um tem trajetória, tamanho e vida próprios."""
    r_ = np.random.default_rng(7)
    k = o.k
    g = []
    for grupo in range(2):
        for _ in range(22 if grupo == 0 else 40):
            if grupo == 0:
                td = r_.uniform(0.06, 0.5)
                x0 = o.cabeca(td) - r_.uniform(10, 140) * k
                y0 = float(o.centro(x0, td)) + r_.uniform(-1, 1) * (o.W0 + 0.2 * o.A0)
                v = (r_.uniform(150, 700) * k, r_.uniform(-650, 650) * k)
                rr = r_.uniform(3.2, 7.0) * k * (1.55 if r_.random() < 0.25 else 1.0)
                vida = r_.uniform(0.35, 0.7)
            else:
                td = r_.uniform(0.42, 0.95)
                x0 = o.cauda(td) - r_.uniform(0, 380) * k
                y0 = float(o.centro(x0, td)) + r_.uniform(-1.2, 1.2) * 0.6 * o.A0
                v = (r_.uniform(-120, 380) * k, r_.uniform(-260, 260) * k)
                rr = r_.uniform(2.4, 6.4) * k
                vida = r_.uniform(0.3, 0.6)
            vida = min(vida, ONDA_DUR - 0.02 - td)
            if vida > 0.08:
                g.append((td, x0, y0, v[0], v[1], rr, vida, r_.uniform(0, 1)))
    return g


def onda(c, t, t0, ymid, s):
    """Desenha a onda (os fios, a fita e os respingos) no instante t; t0 = entrada. s = escala da logo."""
    tau = t - t0
    if tau <= 0 or tau >= ONDA_DUR:
        return
    W_ = cv.W
    k = s / 1.25
    o = _Onda(ymid, k, W_)
    xh, xt, gf = o.cabeca(tau), o.cauda(tau), o.some(tau)
    # fios: ficam para trás quando o rabo passa e vão afinando; nascem de dentro do rabo da fita
    for j in (2, 1, 0):
        dy, ae, lj, ph, wj, dur, der = _FIOS[j]
        xa = max(-60.0, o.cauda(tau - 3.0 * dur) if tau - 3.0 * dur > 0.30 else -60.0)
        xb = min(xh, xt + 240 * k, W_ + 60.0)
        if xb - xa < 10 or gf <= 0.004:
            continue
        n = int(clamp((xb - xa) / 12, 8, 150))
        xs = np.linspace(xa, xb, n)
        idade = tau - np.interp(xs, o.xts, o.ts)
        frente = smooth((xt + 240 * k - xs) / (240 * k))
        meia = o.W0 * wj * frente * np.exp(-np.maximum(idade, 0) / dur)
        abre = smooth(idade / 0.38)
        ys = (o.centro(xs, tau) + abre * (dy * o.A0 + ae * o.A0 * np.sin(TAU * xs / (o.lam * lj) + ph + 2.2 * tau))
              + np.maximum(idade, 0) * der * k)
        tw = np.cos(TAU * xs / (0.5 * o.lam) + ph * 1.3 + 2.6 * tau)
        alfa = gf * np.clip((meia - 2.5 * k) / (9 * k), 0, 1) ** 0.8
        _fita(c, xs, ys, meia, tw, alfa, niveis=np.array([-1.0, -0.2, 0.45, 1.0]), e=0.55)
    # a fita: nariz arredondado e com a ponta esfumada, rabo afinando
    xa, xb = max(xt, -60.0), min(xh, W_ + 60.0)
    if xb - xa > 4:
        n = int(clamp((xb - xa) / 10, 12, 190))
        q = np.linspace(0, 1, n) ** 1.35            # mais amostras perto do nariz
        xs = (xh - (xh - xa) * q)[::-1]
        xs = np.minimum(xs, xb)
        nariz = np.clip((xh - xs) / (80 * k), 0, 1) ** 0.38
        rabo = smooth((xs - xt) / (380 * k))
        incha = 1 + 0.18 * np.sin(TAU * xs / (0.63 * o.lam) - 2.1 * tau)
        meia = o.W0 * nariz * rabo * incha
        tw = np.cos(TAU * (xs - 0.35 * o.vp * tau) / (1.25 * o.lam) + 0.7)
        alfa = gf * np.clip((xh - xs) / (70 * k), 0, 1) ** 0.6
        _fita(c, xs, o.centro(xs, tau), meia, tw, alfa)
    # respingos: saem rápido (com rastro), freiam, afundam um pouco e somem
    chave = (round(ymid, 1), round(s, 4), W_)
    if chave not in _GOTAS:
        _GOTAS[chave] = _gotas(o)
    for td, x0, y0, vx, vy, rr, vida, tom in _GOTAS[chave]:
        d = tau - td
        if not 0 < d < vida:
            continue
        fr = math.exp(-d / 0.22)
        x = x0 + vx * 0.22 * (1 - fr)
        y = y0 + vy * 0.22 * (1 - fr) + 25 * k * d
        al = float(smooth(d / 0.05)) * (1 - float(smooth((d - 0.5 * vida) / (0.5 * vida))))
        r = rr * (1 - 0.35 * d / vida)
        cor = _AZ["gota"] + (_AZ["medio"] - _AZ["gota"]) * tom
        c.set_source_rgba(*cor, al)
        vel = math.hypot(vx, vy) * fr
        if vel > 260 * k:                             # rastro: gota alongada na direção do movimento
            L = min(vel * 0.03, 40 * k)
            ux, uy = vx / (math.hypot(vx, vy) + 1e-9), vy / (math.hypot(vx, vy) + 1e-9)
            c.move_to(x + uy * r, y - ux * r)
            c.line_to(x - ux * L, y - uy * L)
            c.line_to(x - uy * r, y + ux * r)
            c.close_path()
            c.fill()
        c.arc(x, y, r, 0, TAU)
        c.fill()


def revela(t, t0, x0, x1):
    """Até onde (x) o nome já apareceu: da esquerda para a direita, atrás da fita."""
    p = float(smooth(prog(t - t0, *ONDA_REVELA)))
    return lerp(x0 - 90, x1 + 60, p)


def abertura(c, t, m, x, y, s):
    """Animação da logo, com o canto de cima à esquerda da logo em (x, y) e escala s. m: marcos (redemoinho, figuras,
    toque, onda, sub). As figuras chegam girando, cada uma de um lado, e cruzam os braços no toque; nascem os anéis
    (crescendo e girando) e a estrela; a onda revela "CURIA" e sobem as duas linhas de baixo."""
    cx, cy = GEO["centro"]
    X = lambda u: x + s * u
    Y = lambda v: y + s * v
    redemoinho(c, t, m["redemoinho"], m["toque"] + 0.1, X(cx), Y(cy + 90), s)
    mx, my = GEO["cruza"]
    pf = prog(t, m["figuras"], m["toque"])
    if pf > 0.004 and t < m["toque"]:
        e = oback(pf, 1.25)
        al = min(1.0, pf * 3)
        for nome, cor, lado, cab in (("navy", NAVY, -1, GEO["cabeca_navy"]), ("ouro", LARANJA, 1, GEO["cabeca_ouro"])):
            c.save()
            c.translate(x, y)
            c.scale(s, s)
            c.translate(lado * 260 * (1 - e), 120 * (1 - e))
            em_volta(c, (mx + cab[0]) / 2, cab[1] + 30, lerp(0.55, 1.0, e), lado * 0.9 * (1 - e))
            mascara(c, nome, cor, al)
            c.restore()
    toque = m["toque"]
    # anéis e estrela nascem no toque: os anéis crescem girando do centro, a estrela salta girando
    pd = prog(t, toque + 0.05, toque + 0.6)
    if pd > 0.004:
        c.save()
        c.translate(x, y)
        c.scale(s, s)
        k = oback(pd, 1.6)
        c.save()
        em_volta(c, cx, cy, max(k, 0.01), -0.9 * (1 - min(k, 1.0)))
        aneis(c, min(1.0, pd * 2))
        c.restore()
        ke = oback(prog(t, toque, toque + 0.45), 2.2)
        c.save()
        em_volta(c, cx, cy, max(ke, 0.01), 0.6 * (1 - min(ke, 1.0)))
        mascara(c, "estrela", (1, 1, 1), min(1.0, pd * 3))
        c.restore()
        c.restore()
    ondas(c, t, toque + 0.1, X(cx), Y(cy), s)
    if t >= toque:                                   # as figuras paradas no lugar, por cima
        c.save()
        c.translate(x, y)
        c.scale(s, s)
        mascara(c, "navy", NAVY)
        mascara(c, "ouro", LARANJA)
        c.restore()
    clarao(c, t, toque - 0.05, X(mx), Y(my - 10), s)
    # "CURIA": a onda líquida passa por cima e, atrás dela, o nome aparece da esquerda para a direita
    ux0, uy0, ux1, uy1 = GEO["curia"]
    xr = revela(t, m["onda"], X(ux0), X(ux1))
    if xr > X(ux0) - 80:
        c.push_group()
        c.save()
        c.translate(x, y)
        c.scale(s, s)
        mascara(c, "curia", NAVY)
        c.restore()
        nome = c.pop_group()
        g = cairo.LinearGradient(xr - 70 * s, 0, xr + 30 * s, 0)   # borda suave
        g.add_color_stop_rgba(0, 0, 0, 0, 1)
        g.add_color_stop_rgba(1, 0, 0, 0, 0)
        c.set_source(nome)
        c.mask(g)
    for parte, cor, atraso in (("sub", NAVY, 0.0), ("sub2", LARANJA, 0.18)):
        ps = prog(t, m["sub"] + atraso, m["sub"] + atraso + 0.45)
        if ps > 0.004:
            c.save()
            c.translate(0, 16 * s * (1 - out3(ps)))
            c.translate(x, y)
            c.scale(s, s)
            mascara(c, parte, cor, out3(ps))
            c.restore()
    onda(c, t, m["onda"], Y((uy0 + uy1) / 2), s)


# ── selo no canto: "um produto" + logo horizontal
SELO = (cv.W - 232, cv.H - 138, 196, 100)     # x, y, largura, altura: (1688, 942) no 16:9
if cv.H > cv.W:                                # vertical: em cima à direita (embaixo fica o aparelho)
    SELO = (cv.W - 232, 40, 196, 100)
SELO_S = 0.43                    # escala da logo horizontal (376x110)


def selo(c, t, a=1.0, brilhos=()):
    if a <= 0.004:
        return
    x, y, w, h = SELO
    c.push_group()
    shadow(c, x, y, w, h, 18, 18, 0.25, 8)
    rrect(c, x, y, w, h, 18)
    c.set_source_rgb(1, 1, 1)
    c.fill_preserve()
    c.set_source_rgba(*NAVY, 0.08)
    c.set_line_width(1.5)
    c.stroke()
    font(c, 12, bold=True)
    text(c, "UM PRODUTO", x + 18, y + 26, cv._hex("#7A86A8"), track=2.6)
    lx, ly = x + 18, y + 38
    cv.logo(c, lx, ly, SELO_S)
    for t0 in brilhos:
        cv.logo_shine(c, lx, ly, SELO_S, prog(t, t0, t0 + 0.9))
    c.pop_group_to_source()
    c.paint_with_alpha(a)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vertical", required=True, help="logo vertical nova (CURIA ONLINE - VERTICAL.png)")
    ap.add_argument("--simbolo", required=True, help="logo do Cúria Zap (CURIAZAP.png), de onde vem o símbolo")
    ap.add_argument("--horizontal", required=True, help="logo horizontal do selo (5.png ou base/marca/curia_h.png)")
    ap.add_argument("--dir", default="prints_marca")
    args = ap.parse_args()
    print(json.dumps(monta(args.vertical, args.simbolo, args.horizontal, args.dir)))


if __name__ == "__main__":
    main()
