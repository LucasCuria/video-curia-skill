#!/usr/bin/env python3
"""Troca os dados pessoais das prints do Curia Pay (prints_pay/) por dados fictícios antes de usá-las no vídeo.

- 02-fieis-01 (Fiéis): os 6 nomes da tabela viram nomes fictícios e o email de um fiel vira "Sem email" (recortado da
  própria print, da linha de cima).
- 03-contribuicoes-01 (Contribuições): os 8 nomes da coluna Pagador viram nomes fictícios.
- 07-disparo-01 (Disparo de WhatsApp): os 2 nomes da base de destinatários viram os mesmos nomes fictícios da tela de
  fiéis, e o topo cortado do 3º nome (na borda de baixo da print) é apagado.
As outras prints usadas no vídeo (painel, automações e tipos de contribuição) não têm dados pessoais. As que mostram o
nome da paróquia e da diocese (configurações do local, landing page) não entram no vídeo.

A fonte da interface não está instalada; a mais parecida é a Montserrat (variável), medida contra os nomes das próprias
prints: 15,6 px com espaçamento de -1,25 px entre letras, peso 650 (entre o 600 do melhor ajuste e o traço mais cheio
que o JPEG dá ao original). O texto é desenhado com supersampling 4x. A área apagada tem uma margem folgada porque o JPEG
deixa um halo fraco em volta das letras originais.

Uso (gera prévias "antes / depois" ampliadas para conferir):
  python anonimizar_pay.py --imagens prints_pay --dir PASTA
"""
import argparse
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONT_FILE = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Fonts",
                         "Montserrat-VariableFont_wght.ttf")
WEIGHT, SIZE, TRACK = 650, 15.6, -1.25
PAD_X0, PAD_X1, PAD_TOP, PAD_BOT = 6, 9, 8, 5  # margens da área apagada (embaixo vem a 2ª linha da célula)
INK = (250, 254, 255)       # branco dos nomes nas tabelas
ROW_BG = (17, 24, 40)       # fundo das linhas das tabelas
SS = 4

# print -> [(caixa da tinta original, linha de base, nome novo)]; a caixa vem da medição da tinta clara (> 120)
NAMES = {
    "02-fieis-01": [
        ((281, 462, 429, 475), 474.6, "ANA CLARA MENDES"),
        ((282, 566, 515, 582), 581.6, "ANA LÚCIA FERREIRA"),
        ((282, 677, 454, 689), 688.6, "ANDERSON LIMA ROCHA"),
        ((281, 784, 447, 796), 795.6, "André Luiz Cardoso"),
        ((282, 891, 507, 903), 902.6, "ANTÔNIO CARLOS PEREIRA"),
        ((281, 998, 479, 1010), 1009.6, "AUGUSTO RIBEIRO NETO"),
    ],
    "03-contribuicoes-01": [
        ((78, 503, 247, 515), 514.6, "JOSÉ CARLOS MOREIRA"),
        ((77, 577, 305, 590), 589.6, "MARIA APARECIDA LIMA"),
        ((78, 652, 259, 665), 664.6, "PAULO ROBERTO SOUZA"),
        ((78, 727, 211, 739), 738.6, "TEREZA ALVES"),
        ((78, 802, 324, 814), 813.6, "FRANCISCO DAS CHAGAS"),
        ((78, 873, 280, 889), 888.6, "LUCIANA PEREIRA COSTA"),
        ((78, 952, 247, 964), 963.6, "RAIMUNDO NONATO"),
        ((78, 1026, 291, 1038), 1037.6, "CLÁUDIA REGINA MATOS"),
    ],
    "07-disparo-01": [
        ((78, 930, 226, 943), 942.6, "ANA CLARA MENDES"),
        ((78, 1000, 312, 1016), 1015.6, "ANA LÚCIA FERREIRA"),
    ],
}
# limites à direita de cada coluna de nome (o nome novo tem de terminar antes da coluna seguinte)
LIMIT = {"02-fieis-01": 820, "03-contribuicoes-01": 395, "07-disparo-01": 330}
# outras trocas: (print, retângulo apagado) e cópias de pixels da própria print: (print, origem, destino)
ERASE = [("02-fieis-01", (856, 889, 1045, 909)),   # email de um fiel
         ("07-disparo-01", (76, 1073, 332, 1080))]  # topo cortado do 3º nome
COPY = [("02-fieis-01", (857, 461, 925, 478), (857, 889))]  # "Sem email" da 1ª linha para o lugar do email

_FONT = {}


def _font(size):
    key = round(size * SS)
    if key not in _FONT:
        f = ImageFont.truetype(FONT_FILE, key)
        f.set_variation_by_axes([WEIGHT])
        _FONT[key] = f
    return _FONT[key]


def text_width(txt, size=SIZE, track=TRACK):
    f = _font(size)
    return (f.getlength(txt) / SS) + track * (len(txt) - 1)


def draw_text(arr, txt, x_ink, base, size=SIZE, track=TRACK, color=INK):
    """Desenha txt em arr (H x W x 3, float) com a tinta começando em x_ink e a linha de base em base."""
    f = _font(size)
    lsb = f.getbbox(txt[0], anchor="ls")[0] / SS
    w = int(text_width(txt, size, track) + 24)
    h = int(size * 2.2)
    cx0, cy0 = int(np.floor(x_ink)) - 8, int(np.floor(base - size * 1.5))
    im = Image.new("L", (w * SS, h * SS), 0)
    dr = ImageDraw.Draw(im)
    x = (x_ink - lsb - cx0) * SS
    for i, ch in enumerate(txt):
        dr.text((x, (base - cy0) * SS), ch, font=f, fill=255, anchor="ls")
        nxt = txt[i + 1] if i + 1 < len(txt) else ""
        adv = f.getlength(ch + nxt) - f.getlength(nxt) if nxt else f.getlength(ch)  # com o kerning do par
        x += adv + track * SS
    a = np.asarray(im, dtype=float) / 255
    a = a.reshape(h, SS, w, SS).mean((1, 3))[..., None]
    H, W_ = arr.shape[:2]
    y0, y1, x0, x1 = max(cy0, 0), min(cy0 + h, H), max(cx0, 0), min(cx0 + w, W_)
    sub = a[y0 - cy0:y1 - cy0, x0 - cx0:x1 - cx0]
    arr[y0:y1, x0:x1] = arr[y0:y1, x0:x1] * (1 - sub) + np.array(color, float) * sub


def anonimizar(n, img):
    """Devolve a print n (PIL, RGB) com os dados pessoais trocados por dados fictícios."""
    arr = np.asarray(img.convert("RGB"), dtype=float).copy()
    H = arr.shape[0]
    for (x0, y0, x1, y1), base, new in NAMES.get(n, ()):
        assert x0 + text_width(new) <= LIMIT[n], f"{n}: '{new}' passa do limite da coluna"
        arr[y0 - PAD_TOP:min(y1 + PAD_BOT, H), x0 - PAD_X0:x1 + PAD_X1] = ROW_BG
        draw_text(arr, new, x0, base)
    src = np.asarray(img.convert("RGB"), dtype=float)
    for pn, (x0, y0, x1, y1) in ERASE:
        if pn == n:
            arr[y0:y1, x0:x1] = ROW_BG
    for pn, (x0, y0, x1, y1), (dx, dy) in COPY:
        if pn == n:
            arr[dy:dy + y1 - y0, dx:dx + x1 - x0] = src[y0:y1, x0:x1]
    return Image.fromarray(np.clip(arr + 0.5, 0, 255).astype(np.uint8), "RGB")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--imagens", required=True)
    ap.add_argument("--dir", required=True)
    args = ap.parse_args()
    os.makedirs(args.dir, exist_ok=True)
    crops = {"02-fieis-01": (260, 440, 1100, 1030), "03-contribuicoes-01": (60, 490, 520, 1060),
             "07-disparo-01": (60, 915, 400, 1080)}
    for n, (x0, y0, x1, y1) in crops.items():
        orig = Image.open(os.path.join(args.imagens, f"{n}.png")).convert("RGB")
        new = anonimizar(n, orig)
        new.save(os.path.join(args.dir, f"{n}_anon.png"))
        a, b = orig.crop((x0, y0, x1, y1)), new.crop((x0, y0, x1, y1))
        k = 2
        out = Image.new("RGB", ((x1 - x0) * k * 2 + 10, (y1 - y0) * k), (200, 0, 100))
        out.paste(a.resize(((x1 - x0) * k, (y1 - y0) * k), Image.NEAREST), (0, 0))
        out.paste(b.resize(((x1 - x0) * k, (y1 - y0) * k), Image.NEAREST), ((x1 - x0) * k + 10, 0))
        out.save(os.path.join(args.dir, f"anon_{n}.png"))
    # teste da fonte: o nome original redesenhado sobre o original apagado (tem de parecer igual)
    orig = Image.open(os.path.join(args.imagens, "02-fieis-01.png")).convert("RGB")
    arr = np.asarray(orig, dtype=float).copy()
    for (x0, y0, x1, y1), base, txt in [((281, 462, 429, 475), 474.6, "ADALGISA HIPOLITO"),
                                       ((282, 677, 454, 689), 688.6, "ADELINA ANTUNES DIAS")]:
        arr[y0 - 3:y1 + 3, x0 - 4:x1 + 4] = ROW_BG
        draw_text(arr, txt, x0, base)
    test = Image.fromarray(np.clip(arr + 0.5, 0, 255).astype(np.uint8), "RGB")
    k = 4
    rows = []
    for y0, y1 in ((455, 482), (670, 696)):
        rows += [orig.crop((270, y0, 520, y1)), test.crop((270, y0, 520, y1))]
    out = Image.new("RGB", (250 * k, sum((r.height * k + 6) for r in rows)), (200, 0, 100))
    y = 0
    for r in rows:
        out.paste(r.resize((r.width * k, r.height * k), Image.NEAREST), (0, y))
        y += r.height * k + 6
    out.save(os.path.join(args.dir, "teste_fonte.png"))
    print("ok")


if __name__ == "__main__":
    main()
