#!/usr/bin/env python3
"""Maquininha Clover (Flex) da Cresol em vetor, em 3D, como moldura para festa_maq_video.py, desenhada pelas fotos que
o usuário mandou (base/festa_cresol/ref/).

Frente (fotos): corpo branco; por cima dele, o vidro em relevo (tela + queixo), com sombra e brilho na borda; a tela
ocupa ~89% da largura e ~76% da altura; no queixo, o logo "clover" (trevo de quatro folhas, uma vazada, e o nome em
cinza); embaixo do vidro, a base com a leitora rebaixada entre os dois pés, com duas setas verdes e um traço verde.
Lateral: grossa em cima (a impressora) e fina na pega, ligadas por uma curva em S; a faixa branca da carcaça junto
da frente (câmera, um pontinho, o botão verde de ligar entre duas emendas); o painel laranja embutido em cima, com
"CRESOL" de cima para baixo e o símbolo embaixo; a pega cinza-chumbo atrás; o pé branco embaixo.

Projeção com perspectiva de verdade (câmera a ~3 alturas da máquina, olho perto da base): a borda da frente mais perto
fica maior, o fundo da lateral fica menor, e as bordas de cima convergem, como nas fotos. Cada face é desenhada plana
no cairo e projetada com cv2.warpPerspective (supersampling 2x). A tela é um furo transparente: o vídeo projeta a tela
plana (936x1944) nos cantos dela (tela.json) e pinta a moldura por cima.

Saída: moldura.png (RGBA) e tela.json (cantos da tela TL, TR, BR, BL; centro; de onde sai o papel; tamanho).
  python clover_moldura.py --svg cresol.svg --dir prints_cresol
"""
import argparse
import json
import math
import os

import cairo
import cv2
import numpy as np

import cresol_logo as cl

# frente plana (unidades); a tela tem a proporção da tela plana do vídeo (936x1944)
WF, HF = 996, 2430
TX0, TY0, TW = 53, 118, 890
TH = TW * 1944 / 936                      # 1848,5
VIDRO = (24, 26, WF - 48, 2246)           # vidro em relevo (tela + queixo): x, y, largura, altura
BASE_Y = VIDRO[1] + VIDRO[3]              # 2272: daqui para baixo, a base com a leitora
# lateral (unidades de profundidade, z = 0 na frente)
D_TOP, D_LOW = 680, 270                   # em cima (impressora) e na pega
Y_S0, Y_S1 = 820, 1250                    # a curva em S
FAIXA = 205                               # faixa branca da carcaça, junto da frente
LAR_FIM = 1010                            # onde o painel laranja termina na faixa branca
PE_Y = HF - 190                           # o pé branco de trás
# câmera
YAW = math.radians(30)
DIST = 7400.0                             # distância da câmera ao meio da frente
OLHO = 0.74 * HF                          # altura do olho (perto da base: as bordas de cima convergem)
ALVO_TELA = 1231.0                        # altura média da tela na moldura (a mesma da moldura da Stone)
SS = 2


def hexc(h, a=1.0):
    h = h.lstrip("#")
    return (int(h[0:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:6], 16) / 255, a)


def rrect(c, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    c.new_sub_path()
    c.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    c.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    c.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    c.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    c.close_path()


def corpo(c, e=0.0):
    """Contorno da frente do corpo: arredondado à esquerda; à direita, cantos quase retos, que emendam na lateral."""
    x, y, w, h = e, e, WF - 2 * e, HF - 2 * e
    rl, rr = 70 - e, 8
    c.new_sub_path()
    c.arc(x + w - rr, y + rr, rr, -math.pi / 2, 0)
    c.arc(x + w - rr, y + h - rr, rr, 0, math.pi / 2)
    c.arc(x + rl, y + h - rl, rl, math.pi / 2, math.pi)
    c.arc(x + rl, y + rl, rl, math.pi, 1.5 * math.pi)
    c.close_path()


def folha(c, x, y, q, canto):
    """Folha do trevo: quadrado arredondado, com o canto voltado para o meio quase reto."""
    r, ri = q * 0.45, q * 0.10
    a, b, cc, d = {"tl": [r, r, ri, r], "tr": [r, r, r, ri], "bl": [r, ri, r, r], "br": [ri, r, r, r]}[canto]
    c.new_sub_path()
    c.arc(x + q - b, y + b, b, -math.pi / 2, 0)
    c.arc(x + q - cc, y + q - cc, cc, 0, math.pi / 2)
    c.arc(x + d, y + q - d, d, math.pi / 2, math.pi)
    c.arc(x + a, y + a, a, math.pi, 1.5 * math.pi)
    c.close_path()


def sombra_rr(c, x, y, w, h, r, dx, dy, passos, a):
    """Sombra suave de um retângulo arredondado (várias camadas)."""
    for i in range(passos, 0, -1):
        e = i * 2.2
        rrect(c, x + dx - e, y + dy - e, w + 2 * e, h + 2 * e, r + e)
        c.set_source_rgba(0, 0, 0, a / passos)
        c.fill()


def frente():
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, WF, HF)
    c = cairo.Context(s)
    # corpo
    corpo(c)
    g = cairo.LinearGradient(0, 0, WF * 0.5, HF)
    g.add_color_stop_rgba(0, *hexc("#F8F7F4"))
    g.add_color_stop_rgba(1, *hexc("#E3E1DC"))
    c.set_source(g)
    c.fill()
    c.save()
    corpo(c)
    c.clip()
    # brilho da borda arredondada (esquerda e em cima) e sombra na direita e embaixo
    for (x0, y0, x1, y1, cor) in ((0, 0, 26, 0, (1, 1, 1, 0.9)), (WF, 0, WF - 30, 0, (0, 0, 0, 0.12)),
                                  (0, HF, 0, HF - 30, (0, 0, 0, 0.10)), (0, 0, 0, 24, (1, 1, 1, 0.8))):
        g = cairo.LinearGradient(x0, y0, x1, y1)
        g.add_color_stop_rgba(0, *cor)
        g.add_color_stop_rgba(1, *cor[:3], 0)
        c.set_source(g)
        c.paint()
    c.restore()
    corpo(c, 1.5)
    c.set_source_rgba(*hexc("#BEBAB3"))
    c.set_line_width(3)
    c.stroke()

    # base: a leitora rebaixada entre os pés, com as setas e o traço verdes
    fx0, fx1, fy0, fy1 = 150, WF - 150, BASE_Y + 14, HF
    c.save()
    corpo(c)
    c.clip()
    c.rectangle(fx0, fy0, fx1 - fx0, fy1 - fy0)
    g = cairo.LinearGradient(0, fy0, 0, fy1)
    g.add_color_stop_rgba(0, *hexc("#CFCCC6"))
    g.add_color_stop_rgba(0.25, *hexc("#E4E2DD"))
    g.add_color_stop_rgba(1, *hexc("#EDEBE7"))
    c.set_source(g)
    c.fill()
    for xx, sgn in ((fx0, 1), (fx1, -1)):           # paredes dos pés (sombra para dentro da leitora)
        g = cairo.LinearGradient(xx, 0, xx + sgn * 26, 0)
        g.add_color_stop_rgba(0, 0, 0, 0, 0.20)
        g.add_color_stop_rgba(1, 0, 0, 0, 0)
        c.rectangle(min(xx, xx + sgn * 26), fy0, 26, fy1 - fy0)
        c.set_source(g)
        c.fill()
    c.restore()
    verde = hexc("#2FAE4E")
    ym = (fy0 + HF) / 2 + 4
    for xm in (WF * 0.31, WF * 0.69):
        c.move_to(xm - 30, ym + 24)
        c.line_to(xm + 30, ym + 24)
        c.line_to(xm, ym - 26)
        c.close_path()
        c.set_source_rgba(*verde)
        c.fill()
    c.rectangle(WF / 2 - 11, ym - 40, 22, 72)
    c.set_source_rgba(*verde)
    c.fill()

    # vidro em relevo: sombra embaixo/à direita, face, borda com brilho em cima à esquerda
    x, y, w, h = VIDRO
    sombra_rr(c, x, y, w, h, 52, 5, 9, 6, 0.22)
    rrect(c, x, y, w, h, 52)
    g = cairo.LinearGradient(x, y, x + w * 0.6, y + h)
    g.add_color_stop_rgba(0, *hexc("#FBFAF8"))
    g.add_color_stop_rgba(1, *hexc("#ECEAE6"))
    c.set_source(g)
    c.fill()
    rrect(c, x + 1.5, y + 1.5, w - 3, h - 3, 51)
    c.set_source_rgba(*hexc("#C9C5BE"))
    c.set_line_width(3)
    c.stroke()
    rrect(c, x + 6, y + 6, w - 12, h - 12, 47)
    g = cairo.LinearGradient(x, y, x + w, y + h)
    g.add_color_stop_rgba(0, 1, 1, 1, 1)
    g.add_color_stop_rgba(0.5, 1, 1, 1, 0.3)
    g.add_color_stop_rgba(1, 1, 1, 1, 0)
    c.set_source(g)
    c.set_line_width(5)
    c.stroke()

    # "clover" no queixo
    cy = 2150
    q, gp = 34, 7
    x0 = 66
    cinza = hexc("#3F4044")
    for (i, j, canto) in ((0, 0, "tl"), (1, 0, "tr"), (1, 1, "br")):
        folha(c, x0 + i * (q + gp), cy - q - gp / 2 + j * (q + gp), q, canto)
    c.set_source_rgba(*cinza)
    c.fill()
    folha(c, x0 + 2.5, cy + gp / 2 + 2.5, q - 5, "bl")
    c.set_source_rgba(*cinza)
    c.set_line_width(5)
    c.stroke()
    c.select_font_face("Montserrat", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    c.set_font_size(100)
    _, _, tw, _, _, _ = c.text_extents("clover")
    c.set_font_size(100 * 250 / tw)
    c.move_to(x0 + 2 * q + gp + 16, cy + 30)
    c.show_text("clover")

    # a tela: só uma linha fina em volta (o vidro é branco até a tela) e o furo
    rrect(c, TX0 - 2, TY0 - 2, TW + 4, TH + 4, 18)
    c.set_source_rgba(0, 0, 0, 0.16)
    c.set_line_width(3)
    c.stroke()
    c.set_operator(cairo.OPERATOR_CLEAR)
    rrect(c, TX0, TY0, TW, TH, 16)
    c.fill()
    return s


def prof(y):
    """Espessura da lateral na altura y (grossa em cima, curva em S, fina na pega)."""
    if y <= Y_S0:
        return D_TOP
    if y >= Y_S1:
        return D_LOW
    u = (y - Y_S0) / (Y_S1 - Y_S0)
    return D_TOP + (D_LOW - D_TOP) * (u * u * (3 - 2 * u))


def perfil(c):
    r = 120
    c.new_path()
    c.move_to(0, 0)
    c.line_to(D_TOP - r, 0)
    c.arc(D_TOP - r, r, r, -math.pi / 2, 0)
    for yy in np.linspace(Y_S0, Y_S1, 48):
        c.line_to(prof(yy), yy)
    rb = 70
    c.line_to(D_LOW, HF - rb)
    c.arc(D_LOW - rb, HF - rb, rb, 0, math.pi / 2)
    c.line_to(0, HF)
    c.close_path()


def borda_laranja(c):
    """Contorno do painel laranja: cantos arredondados em cima e a borda de baixo em curva (das costas à faixa)."""
    x0, y0, r = FAIXA, 40, 46
    c.new_path()
    c.move_to(x0, y0 + r)
    c.arc(x0 + r, y0 + r, r, math.pi, 1.5 * math.pi)
    c.line_to(D_TOP - 130, y0)
    c.arc(D_TOP - 130, y0 + 90, 90, -math.pi / 2, -0.2)
    c.line_to(D_TOP, Y_S0 - 60)
    c.curve_to(D_TOP - 70, Y_S0 + 70, x0 + 120, LAR_FIM - 150, x0, LAR_FIM)
    c.close_path()


def lateral():
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, D_TOP, HF)
    c = cairo.Context(s)
    perfil(c)
    g = cairo.LinearGradient(0, 0, D_TOP, 0)
    g.add_color_stop_rgba(0, *hexc("#4A4D53"))
    g.add_color_stop_rgba(1, *hexc("#2B2D31"))
    c.set_source(g)
    c.fill()
    perfil(c)
    c.clip()
    # carcaça branca: borda de cima e o pé de trás
    c.rectangle(0, 0, D_TOP, 40)
    c.set_source_rgba(*hexc("#E9E7E2"))
    c.fill()
    c.rectangle(0, PE_Y, D_TOP, HF - PE_Y)
    g = cairo.LinearGradient(0, PE_Y, 0, HF)
    g.add_color_stop_rgba(0, *hexc("#DEDBD5"))
    g.add_color_stop_rgba(1, *hexc("#EEECE8"))
    c.set_source(g)
    c.fill()
    c.rectangle(0, PE_Y, D_TOP, 4)
    c.set_source_rgba(0, 0, 0, 0.25)
    c.fill()
    # painel laranja embutido (sombra interna em cima e na frente)
    borda_laranja(c)
    g = cairo.LinearGradient(FAIXA, 0, D_TOP, 0)
    g.add_color_stop_rgba(0, *hexc("#F7902F"))
    g.add_color_stop_rgba(1, *hexc("#E2650F"))
    c.set_source(g)
    c.fill()
    c.save()
    borda_laranja(c)
    c.clip()
    for (x0, y0, x1, y1) in ((0, 40, 0, 80), (FAIXA, 0, FAIXA + 40, 0)):
        g = cairo.LinearGradient(x0, y0, x1, y1)
        g.add_color_stop_rgba(0, 0, 0, 0, 0.28)
        g.add_color_stop_rgba(1, 0, 0, 0, 0)
        c.set_source(g)
        c.paint()
    c.restore()
    borda_laranja(c)
    c.set_source_rgba(0, 0, 0, 0.25)
    c.set_line_width(3)
    c.stroke()
    # "CRESOL" de cima para baixo e o símbolo embaixo, em branco, no meio do painel
    cxp = (FAIXA + D_TOP) / 2 + 6
    hn = 92
    k = hn / (cl.NOME_Y1 - cl.NOME_Y0)
    comp = (cl.NOME_X1 - cl.NOME_X0) * k
    y0 = 240
    c.save()
    c.translate(cxp + hn / 2, y0)
    c.rotate(math.pi / 2)
    c.scale(k, k)
    c.translate(-cl.NOME_X0, -cl.NOME_Y0)
    cl._desenha(c, ("nome",), "branco", 1.0)
    c.restore()
    c.save()
    c.translate(cxp, y0 + comp + 40 + 56)
    c.rotate(math.pi / 2)
    cl.simbolo(c, 0, 0, 112, "branco")
    c.restore()

    # faixa branca da carcaça, junto da frente (arredondada: clara na quina, mais escura para dentro)
    g = cairo.LinearGradient(0, 0, FAIXA, 0)
    g.add_color_stop_rgba(0, *hexc("#FFFFFF"))
    g.add_color_stop_rgba(0.12, *hexc("#F1F0ED"))
    g.add_color_stop_rgba(1, *hexc("#D8D5CF"))
    c.rectangle(0, 0, FAIXA, HF)
    c.set_source(g)
    c.fill()
    c.rectangle(0, 0, 5, HF)                          # a junta com a frente
    c.set_source_rgba(*hexc("#A9A59E"))
    c.fill()
    g = cairo.LinearGradient(FAIXA - 18, 0, FAIXA + 4, 0)  # a faixa fica um pouco acima do painel e da pega
    g.add_color_stop_rgba(0, 0, 0, 0, 0)
    g.add_color_stop_rgba(1, 0, 0, 0, 0.22)
    c.rectangle(FAIXA - 18, 0, 22, HF)
    c.set_source(g)
    c.fill()
    for ys_ in (960, 1300, PE_Y + 40):                # emendas
        c.rectangle(6, ys_, FAIXA - 6, 4)
        c.set_source_rgba(*hexc("#B3AFA8"))
        c.fill()
        c.rectangle(6, ys_ + 4, FAIXA - 6, 2)
        c.set_source_rgba(1, 1, 1, 0.8)
        c.fill()
    # câmera e o pontinho
    cx = FAIXA * 0.5
    c.arc(cx, 220, 36, 0, 2 * math.pi)
    c.set_source_rgba(*hexc("#C9C6C0"))
    c.fill()
    c.arc(cx, 220, 28, 0, 2 * math.pi)
    c.set_source_rgba(*hexc("#1F2124"))
    c.fill()
    c.arc(cx, 220, 12, 0, 2 * math.pi)
    c.set_source_rgba(*hexc("#3D4450"))
    c.fill()
    c.arc(cx - 6, 213, 5, 0, 2 * math.pi)
    c.set_source_rgba(1, 1, 1, 0.5)
    c.fill()
    c.arc(cx, 390, 7, 0, 2 * math.pi)
    c.set_source_rgba(*hexc("#4E5157"))
    c.fill()
    # botão de ligar, verde
    by = 1080
    rrect(c, cx - 40, by - 88, 80, 176, 38)
    c.set_source_rgba(*hexc("#D2CFC9"))
    c.fill()
    rrect(c, cx - 36, by - 84, 72, 168, 34)
    g = cairo.LinearGradient(cx - 36, 0, cx + 36, 0)
    g.add_color_stop_rgba(0, *hexc("#FAF9F7"))
    g.add_color_stop_rgba(1, *hexc("#E0DDD7"))
    c.set_source(g)
    c.fill()
    c.set_line_width(6)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_source_rgba(*hexc("#2FAE4E"))
    c.arc(cx, by + 6, 22, -math.pi / 2 + 0.75, -math.pi / 2 - 0.75 + 2 * math.pi)
    c.stroke()
    c.move_to(cx, by - 22)
    c.line_to(cx, by + 4)
    c.stroke()
    return s


def proj(x, y, z):
    """Ponto da maquininha (frente em z = 0, lateral em x = WF, z para trás) -> plano da imagem, com perspectiva."""
    X0 = x - WF / 2
    Xr = X0 * math.cos(YAW) + z * math.sin(YAW)
    Zr = -X0 * math.sin(YAW) + z * math.cos(YAW)
    k = DIST / (DIST + Zr)
    return Xr * k, (y - OLHO) * k


def surf_np(s):
    s.flush()
    a = np.ndarray((s.get_height(), s.get_stride() // 4, 4), np.uint8, s.get_data())[:, :s.get_width()]
    return a.astype(np.float32) / 255      # BGRA premultiplicado


def warp(img, src, dst, size):
    Hm = cv2.getPerspectiveTransform(np.float32(src), np.float32(dst))
    return cv2.warpPerspective(img, Hm, size, flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--svg", required=True)
    ap.add_argument("--dir", required=True)
    a = ap.parse_args()
    cl.carrega(a.svg)
    os.makedirs(a.dir, exist_ok=True)

    tela = [proj(TX0, TY0, 0), proj(TX0 + TW, TY0, 0), proj(TX0 + TW, TY0 + TH, 0), proj(TX0, TY0 + TH, 0)]
    alt = ((tela[3][1] - tela[0][1]) + (tela[2][1] - tela[1][1])) / 2
    esc = ALVO_TELA / alt
    fr = [proj(0, 0, 0), proj(WF, 0, 0), proj(WF, HF, 0), proj(0, HF, 0)]
    la = [proj(WF, 0, 0), proj(WF, 0, D_TOP), proj(WF, HF, D_TOP), proj(WF, HF, 0)]
    xs = [p[0] for p in fr + la]
    ys = [p[1] for p in fr + la]
    m = 24
    ox, oy = -min(xs) * esc + m, -min(ys) * esc + m
    Wm = int(math.ceil((max(xs) - min(xs)) * esc + 2 * m))
    Hm = int(math.ceil((max(ys) - min(ys)) * esc + 2 * m))

    def P(p, k=1):
        return ((p[0] * esc + ox) * k, (p[1] * esc + oy) * k)

    size = (Wm * SS, Hm * SS)
    F = surf_np(frente())
    L = surf_np(lateral())
    fw = warp(F, [(0, 0), (WF, 0), (WF, HF), (0, HF)], [P(p, SS) for p in fr], size)
    lw = warp(L, [(0, 0), (D_TOP, 0), (D_TOP, HF), (0, HF)], [P(p, SS) for p in la], size)
    # luz da esquerda: a lateral fica na sombra, mais escura para trás; a frente escurece um pouco para a direita
    x_ini, x_fim = P(la[0], SS)[0], P(la[1], SS)[0]
    u = np.clip((np.arange(size[0], dtype=np.float32) - x_ini) / max(1.0, x_fim - x_ini), 0, 1)
    lw[..., :3] *= (0.90 - 0.16 * u)[None, :, None]
    xf0, xf1 = P(fr[0], SS)[0], P(fr[1], SS)[0]
    v = np.clip((np.arange(size[0], dtype=np.float32) - xf0) / max(1.0, xf1 - xf0), 0, 1)
    fw[..., :3] *= (1.0 - 0.035 * v)[None, :, None]
    out = lw * (1 - fw[..., 3:4]) + fw      # a frente por cima da lateral (premultiplicado)
    out = cv2.resize(out, (Wm, Hm), interpolation=cv2.INTER_AREA)
    al = np.clip(out[..., 3:4], 1e-6, 1)
    rgb = np.where(out[..., 3:4] > 1e-4, out[..., :3] / al, 0)
    png = np.dstack([rgb[..., 2], rgb[..., 1], rgb[..., 0], out[..., 3]])
    from PIL import Image
    Image.fromarray(np.clip(png * 255 + 0.5, 0, 255).astype(np.uint8), "RGBA").save(os.path.join(a.dir, "moldura.png"))
    cantos = [list(P(p)) for p in tela]
    cx = sum(P(q)[0] for q in fr) / 4
    cy = sum(P(q)[1] for q in fr) / 4
    papel = P(proj(WF * 0.62, 0, D_TOP * 0.45))
    info = dict(cantos=cantos, centro=[cx, cy], papel=[papel[0], papel[1]], tamanho=[Wm, Hm])
    with open(os.path.join(a.dir, "tela.json"), "w", encoding="utf-8") as f:
        json.dump(info, f, indent=1)
    print(f"moldura {Wm}x{Hm}, centro ({cx:.1f}, {cy:.1f}), papel ({papel[0]:.0f}, {papel[1]:.0f})")


if __name__ == "__main__":
    main()
