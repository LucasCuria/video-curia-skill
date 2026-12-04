#!/usr/bin/env python3
"""Fiel Online: troca o aviso "Dízimo indisponível" (triângulo de alerta) da tela de aprovação por "Aguardando
confirmação" com um relógio (pedido do usuário em 04/12/2026: "essa mensagem prejudica nossa marca"). O texto de baixo
("Seu pré-cadastro ainda está em aprovação...") e o botão ficam como estão.

O título é desenhado na Montserrat SemiBold (wght 600): a fonte do site (Manrope) não está instalada e, das que estão,
é a mais parecida na mesma largura. Um desfoque leve iguala a nitidez da tela tirada do vídeo.

  python fiel_aprovacao.py base/fiel/prints_fiel/aprovacao_original.png base/fiel/prints_fiel/aprovacao.png
"""
import math
import os
import sys

import cairo
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

TITULO = "Aguardando confirmação"
COR_TIT = (16, 19, 38)            # RGB: perto da tinta mais escura do título original (5, 7, 19), que é mais fina
COR_ICONE = (47, 72, 160)         # o azul do botão "Voltar para contribuições", mais claro
CX = 399                          # o card é centrado em x 399 (título original de 242 a 556)
APAGA = [(225, 512, 575, 572), (355, 428, 445, 503)]   # título e triângulo
ICONE = (399, 466, 25)            # centro e raio do relógio (o triângulo ocupava 371-427 x 440-491)


def fonte(tam):
    for d in ("C:/Windows/Fonts/", os.path.expandvars("%LOCALAPPDATA%/Microsoft/Windows/Fonts/")):
        p = d + "Montserrat-VariableFont_wght.ttf"
        if os.path.exists(p):
            f = ImageFont.truetype(p, tam)
            f.set_variation_by_axes([600])
            return f
    raise SystemExit("Montserrat não instalada")


def main(src, dst):
    a = cv2.imread(src).astype(np.float32)
    # linha de base e altura das maiúsculas do original: o "D" de "Dízimo" (x 242 a 266)
    g = cv2.cvtColor(a[505:575, 240:268].astype(np.uint8), cv2.COLOR_BGR2GRAY)
    ys = np.where((g < 150).any(1))[0]
    topo, base = 505 + ys.min(), 505 + ys.max() + 1
    # apaga: cada linha recebe a interpolação entre as faixas de fundo à esquerda e à direita
    for x0, y0, x1, y1 in APAGA:
        for y in range(y0, y1):
            esq = a[y, x0 - 20:x0].mean(0)
            dir_ = a[y, x1:x1 + 20].mean(0)
            k = np.linspace(0, 1, x1 - x0)[:, None]
            a[y, x0:x1] = esq * (1 - k) + dir_ * k
    # título: mesma altura de maiúscula, centrado, na mesma linha de base
    tam = 30.5
    f = fonte(tam)
    l, t, r, b = f.getbbox("D")
    esc = (base - topo) / (b - t) * 0.93    # a Montserrat é mais larga e pesada: 7% menor fica com o mesmo peso
    f = fonte(tam * esc)
    l, t, r, b = f.getbbox(TITULO)
    _, tD, _, bD = f.getbbox("D")
    S = 4                                       # desenha em 4x e reduz (antisserrilhado igual ao do vídeo)
    fS = fonte(tam * esc * S)
    lS, tS, rS, bS = fS.getbbox(TITULO)
    _, tDS, _, bDS = fS.getbbox("D")
    m = Image.new("L", (rS - lS + 8 * S, (bS - tS) + 8 * S), 0)
    ImageDraw.Draw(m).text((4 * S - lS, 4 * S - tS), TITULO, font=fS, fill=255)
    mw, mh = m.size[0] // S, m.size[1] // S
    m = np.asarray(m.resize((mw, mh), Image.LANCZOS), np.float32) / 255
    m = cv2.GaussianBlur(m, (0, 0), 0.45)
    x0 = int(round(CX - (rS - lS) / S / 2)) - 4
    y0 = int(round(base - (bDS - tS) / S)) - 4      # a base do "D" cai na linha de base do original
    cor = np.array(COR_TIT[::-1], np.float32)
    reg = a[y0:y0 + mh, x0:x0 + mw]
    reg[:] = reg * (1 - m[..., None]) + cor * m[..., None]
    # relógio
    cx, cy, rr = ICONE
    s = cairo.ImageSurface(cairo.FORMAT_A8, 120, 120)
    c = cairo.Context(s)
    c.translate(60, 60)
    c.set_line_width(4.2)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.arc(0, 0, rr - 2.1, 0, 2 * math.pi)
    c.stroke()
    c.move_to(0, -rr * 0.55)
    c.line_to(0, 0)
    c.line_to(rr * 0.42, rr * 0.3)
    c.stroke()
    s.flush()
    al = np.ndarray((120, s.get_stride()), np.uint8, s.get_data())[:, :120].astype(np.float32) / 255
    al = cv2.GaussianBlur(al, (0, 0), 0.45)
    cor = np.array(COR_ICONE[::-1], np.float32)
    reg = a[cy - 60:cy + 60, cx - 60:cx + 60]
    reg[:] = reg * (1 - al[..., None]) + cor * al[..., None]
    cv2.imwrite(dst, np.clip(a + 0.5, 0, 255).astype(np.uint8))
    print("título", TITULO, "x", x0 + 4, "a", x0 + 4 + (rS - lS) / S, "base", base, "maiúscula", base - topo, "px")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
