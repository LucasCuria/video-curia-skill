#!/usr/bin/env python3
"""Cúria Eventos: prepara as telas da web (prints do usuário) e o logo em partes para eventos_video.py.

Tudo anonimizado (pedido do usuário: "trocar valores, nomes e etc"):
- barra de cima e avatar da barra lateral padrão: "U", "Usuário" / "Organizador" (o bloco da print 07, sem o nome real);
- diocese fora: a faixa azul "Você está navegando na diocese…" é cortada (o conteúdo sobe), o seletor da diocese
  e o "Modo administrador" somem, a pílula da saudação vira a paróquia de exemplo;
- números do painel trocados por valores de exemplo (os números grandes ficam em branco aqui: o vídeo os desenha
  contando);
- nome do evento de exemplo; a prévia da página pública (foto com pessoas reais, endereço) é apagada aqui e
  desenhada em vetor no vídeo.
As fontes da web (Ubuntu) não estão instaladas: os textos trocados usam a Segoe UI.

Uso: python eventos_telas.py --prints PASTA_PRINTS --logo LOGO.png --out PASTA
"""
import argparse
import json
import os

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONTES = {"r": "C:/Windows/Fonts/segoeui.ttf", "sb": "C:/Windows/Fonts/seguisb.ttf", "b": "C:/Windows/Fonts/segoeuib.ttf"}

# dados de exemplo (os mesmos do vídeo)
EVENTO = "Acampamento Jovem 2027"
PAROQUIA = "Paróquia São Judas Tadeu"
BG = (249, 251, 252)          # fundo das páginas


def abre(path):
    return np.asarray(Image.open(path).convert("RGB")).copy()


def fonte(peso, tam):
    return ImageFont.truetype(FONTES[peso], tam)


def escreve(a, x, y, s, tam, cor, peso="r", ancora="ls"):
    """Escreve s com a Segoe UI; (x, y) na linha de base (ancora "ls") ou outra âncora do PIL."""
    im = Image.fromarray(a)
    d = ImageDraw.Draw(im)
    d.text((x, y), s, font=fonte(peso, tam), fill=tuple(cor), anchor=ancora)
    a[:] = np.asarray(im)
    return d.textlength(s, font=fonte(peso, tam))


def seta(a, x, y, cor, t=6):
    """Setinha de alta (↗), que a Segoe UI não tem: (x, y) é a ponta de baixo à esquerda."""
    im = Image.fromarray(a)
    d = ImageDraw.Draw(im)
    d.line((x, y, x + t, y - t), fill=tuple(cor), width=1)
    d.line((x + 2, y - t, x + t, y - t), fill=tuple(cor), width=1)
    d.line((x + t, y - t, x + t, y - t + 4), fill=tuple(cor), width=1)
    a[:] = np.asarray(im)


def pinta(a, r, cor):
    x0, y0, x1, y1 = r
    a[y0:y1, x0:x1] = cor


def interp_h(a, r):
    """Apaga o retângulo interpolando, linha a linha, entre a coluna à esquerda e a à direita (fundo em degradê)."""
    x0, y0, x1, y1 = r
    esq = a[y0:y1, x0 - 1].astype(float)
    dir_ = a[y0:y1, x1].astype(float)
    k = np.linspace(0, 1, x1 - x0)[None, :, None]
    a[y0:y1, x0:x1] = np.clip(esq[:, None] * (1 - k) + dir_[:, None] * k + 0.5, 0, 255).astype(np.uint8)


def limpa_bordas(a):
    """Tira a linha escura da janela no alto e embaixo (algumas prints vieram com ela)."""
    for y in range(0, 3):
        if a[y, 1000].mean() < 200:
            a[y] = a[3]
    for y in range(a.shape[0] - 6, a.shape[0]):
        if a[y, 1000].mean() < 200:
            a[y:] = a[y - 1]
            break


def corta_faixa(a, y0, y1, x0=53):
    """Corta as linhas y0..y1 (a faixa azul da diocese) da coluna x0 em diante; o conteúdo sobe e embaixo repete a
    última linha."""
    n = y1 - y0 + 1
    a[y0:-n, x0:] = a[y1 + 1:, x0:]
    a[-n:, x0:] = a[-n - 1, x0:]


def avatar_padrao(p07):
    """O avatar "U" da barra lateral (print 07), com o pontinho verde."""
    return p07[54:90, 6:44].copy()


def acha_avatar(a):
    """Centro do avatar da barra lateral (círculo azul escuro em x < 50, y 50..95)."""
    r = a[50:96, 0:50].astype(int)
    m = (r[..., 2] - r[..., 0] > 40) & (r[..., 0] < 120)
    ys, xs = np.where(m)
    return int(round(xs.mean())), 50 + int(round(ys.mean()))


def poe_avatar(a, av, centro07, centro):
    x, y = centro
    dx, dy = x - centro07[0], y - centro07[1]
    pinta(a, (4, 52, 48, 94), (255, 255, 255))
    a[54 + dy:90 + dy, 6 + dx:44 + dx] = av


def bloco_usuario(a, p07, dy=0):
    """Barra de cima, à direita: apaga tudo (seletor de diocese, "Modo administrador", nome real) e põe o bloco da print
    07 (sol, avatar "U", "Usuário") com "Organizador" no lugar de "Diocese", um pouco mais para a esquerda."""
    pinta(a, (1640, 3, 2000, 46), (255, 255, 255))
    bl = p07[5:44, 1872:2000].copy()
    pinta(bl, (1940 - 1872, 24 - 5, 128, 38 - 5), (255, 255, 255))       # tira "Diocese"
    x0 = 1872 - 16
    a[5 + dy:44 + dy, x0:x0 + 128] = bl
    escreve(a, 1946 - 16, 33 + dy, "Organizador", 11, (128, 136, 147))


def prepara_web(pr, out):
    p07 = abre(os.path.join(pr, "07-novo-evento.webp"))
    av = avatar_padrao(p07)
    c07 = acha_avatar(p07)
    info = {}

    # 07: Novo Evento (só o "Diocese" do bloco do usuário)
    a = p07.copy()
    limpa_bordas(a)
    bloco_usuario(a, p07)
    Image.fromarray(a).save(os.path.join(out, "web_novo.png"))

    # 08: editor da página pública: subtítulo com o evento de exemplo; a prévia (foto com pessoas reais, endereço) fica
    # vazia: o vídeo a desenha em vetor
    a = abre(os.path.join(pr, "08-editor-pagina-publica.webp"))
    limpa_bordas(a)
    bloco_usuario(a, p07)
    pinta(a, (114, 90, 420, 105), (255, 255, 255))
    escreve(a, 116, 102, EVENTO, 10, (100, 108, 120))
    PREV = (332, 167, 1950, a.shape[0])
    pinta(a, PREV, (255, 255, 255))
    info["editor"] = dict(prev=PREV)
    Image.fromarray(a).save(os.path.join(out, "web_editor.png"))

    # 05: Validador de QR Code com o evento selecionado
    a = abre(os.path.join(pr, "05-validador-qr-evento.webp"))
    limpa_bordas(a)
    poe_avatar(a, av, c07, acha_avatar(a))
    bloco_usuario(a, p07, dy=-2)
    pinta(a, (616, 166, 1000, 188), (255, 255, 255))
    escreve(a, 619, 182, EVENTO, 13, (31, 41, 55))
    Image.fromarray(a).save(os.path.join(out, "web_validador.png"))

    # 01: painel (dashboard)
    a = abre(os.path.join(pr, "01-dashboard.webp"))
    limpa_bordas(a)
    cav = acha_avatar(a)
    corta_faixa(a, 51, 84)
    D = 34                                   # o conteúdo subiu 34 px
    poe_avatar(a, av, c07, cav)
    bloco_usuario(a, p07)
    # saudação e pílula (degradê marinho): "Boa tarde, Usuário" e a paróquia de exemplo
    interp_h(a, (88, 142 - D, 300, 172 - D))
    escreve(a, 91, 165 - D, "Boa tarde, Usuário", 23, (255, 255, 255), "b")
    pil = a[178 - D:208 - D, 95:116].copy()                               # o ícone do prédio da pílula
    interp_h(a, (86, 176 - D, 372, 210 - D))
    im = Image.fromarray(a)
    d = ImageDraw.Draw(im, "RGBA")
    f1, f2 = fonte("b", 12), fonte("sb", 12)
    w1 = d.textlength(PAROQUIA, font=f1)
    w2 = d.textlength(" · Organizador", font=f2)
    d.rounded_rectangle((90, 179 - D, 90 + 36 + w1 + w2 + 14, 205 - D), 13, fill=(255, 255, 255, 26),
                        outline=(255, 255, 255, 46))
    a[:] = np.asarray(im.convert("RGB"))
    ic = pil[6:24, 3:20]                                                   # o ícone, sem a borda da pílula
    a[184 - D:202 - D, 98:115] = np.maximum(a[184 - D:202 - D, 98:115], ic)
    escreve(a, 119, 197 - D, PAROQUIA, 12, (255, 255, 255), "b")
    escreve(a, 119 + w1, 197 - D, " · Organizador", 12, (196, 205, 226), "sb")
    # números grandes: apagados (o vídeo desenha contando)
    nums = {}
    for nome, r, base in (("inscritas", (84, 356, 182, 386), 379), ("recebido", (562, 356, 716, 386), 379),
                          ("confirmacao", (1040, 356, 1100, 386), 379), ("presenca", (1519, 356, 1580, 386), 379)):
        pinta(a, (r[0], r[1] - D, r[2], r[3] - D), (255, 255, 255))
        nums[nome] = (r[0] + 2, base - D)
    # selos de variação (verde) e linhas de baixo dos cartões
    for r in ((145, 362, 182, 384), (680, 362, 716, 384)):
        pinta(a, (r[0], r[1] - D, r[2], r[3] - D), (255, 255, 255))
    pinta(a, (82, 442 - D, 530, 458 - D), (255, 255, 255))
    escreve(a, 85, 454 - D, "+186 nos últimos 30 dias vs. 166 nos 30 anteriores", 11, (120, 128, 140))
    pinta(a, (561, 429 - D, 1010, 459 - D), (255, 255, 255))
    escreve(a, 564, 441 - D, "R$ 12.480 nos últimos 30 dias", 11, (100, 108, 120))
    escreve(a, 564, 454 - D, "R$ 1.350,00 aguardando pagamento", 11, (234, 124, 20))
    pinta(a, (1040, 429 - D, 1490, 459 - D), (255, 255, 255))
    escreve(a, 1043, 441 - D, "1.223 de 1.248 pessoas confirmadas", 11, (100, 108, 120))
    escreve(a, 1043, 454 - D, "25 pendentes", 11, (150, 158, 170))
    pinta(a, (1519, 440 - D, 1965, 459 - D), (255, 255, 255))
    escreve(a, 1522, 454 - D, "880 de 1.223 confirmados nos eventos que já começaram", 11, (100, 108, 120))
    # gráfico de inscrições e "Precisa de atenção"
    pinta(a, (82, 548 - D, 345, 575 - D), (255, 255, 255))
    escreve(a, 86, 569 - D, "186", 19, (17, 24, 39), "b")
    w = escreve(a, 0, -50, "186", 19, (0, 0, 0), "b")
    im = Image.fromarray(a)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((86 + w + 12, 557 - D, 86 + w + 46, 571 - D), 4, fill=(236, 252, 241))
    a[:] = np.asarray(im)
    seta(a, 86 + w + 17, 566 - D, (22, 163, 74))
    escreve(a, 86 + w + 26, 568 - D, "12%", 9, (22, 163, 74), "b")
    escreve(a, 86 + w + 56, 568 - D, "nos últimos 30 dias · 30 dias antes: 166", 10, (120, 128, 140))
    cor_at = tuple(int(v) for v in a[570 - D, 1960])
    pinta(a, (1404, 559 - D, 1950, 590 - D), cor_at)
    escreve(a, 1406, 572 - D, "9 inscrições aguardam pagamento", 11, (17, 24, 39), "b")
    escreve(a, 1407, 587 - D, "R$ 1.350,00 a receber. Os carrinhos abandonados de cada evento ficam no painel dele.",
            9, (110, 118, 130))
    info["painel"] = dict(nums=nums, d=D)
    Image.fromarray(a).save(os.path.join(out, "web_painel.png"))

    # 02: relatórios
    a = abre(os.path.join(pr, "02-relatorios.webp"))
    limpa_bordas(a)
    cav = acha_avatar(a)
    corta_faixa(a, 50, 83)
    poe_avatar(a, av, c07, cav)
    bloco_usuario(a, p07)
    info["relatorios"] = dict(d=34)
    Image.fromarray(a).save(os.path.join(out, "web_relatorios.png"))
    return info


def prepara_logo(path, out, k=3):
    """Logo do Cúria Eventos em partes (máscaras A8, k vezes maior): a cruz (laranja), "curia", as letras de
    "EVENTOS" e "site para inscrições de eventos e retiros"."""
    im = np.asarray(Image.open(path).convert("RGBA")).astype(np.float32)
    h, w = im.shape[:2]
    big = cv2.resize(im, (w * k, h * k), interpolation=cv2.INTER_CUBIC)
    al = np.clip(big[..., 3], 0, 255)
    rgb = big[..., :3]
    lar = (rgb[..., 0] > 150) & (rgb[..., 2] < 150)
    lar = cv2.dilate(lar.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    lar &= (rgb[..., 0] - rgb[..., 2] > 40)
    nav = ~lar
    yy, xx = np.mgrid[0:h * k, 0:w * k]
    partes = {"cruz": lar, "curia": nav & (yy < 190 * k) & (xx < 300 * k), "sub": nav & (yy >= 193 * k)}
    cortes = [354, 406, 480, 540, 608, 673, 743, 800]          # colunas entre as letras de EVENTOS (logo original)
    for i in range(7):
        partes[f"ev{i}"] = nav & (yy < 190 * k) & (xx >= cortes[i] * k - 2) & (xx < cortes[i + 1] * k - 2)
    geo = {"tamanho": [w * k, h * k], "k": k}
    for nome, m in partes.items():
        a = np.where(m, al, 0).astype(np.uint8)
        Image.fromarray(a).save(os.path.join(out, f"ev_{nome}.png"))
        ys, xs = np.where(a > 60)
        geo[nome] = [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())]
    op = im[..., 3] > 220
    cor_l = np.median(im[op & (im[..., 0] > 150) & (im[..., 2] < 120)][:, :3], 0)
    cor_n = np.median(im[op & (im[..., 2] > im[..., 0] + 20)][:, :3], 0)
    geo["laranja"] = [round(float(v)) for v in cor_l]
    geo["navy"] = [round(float(v)) for v in cor_n]
    with open(os.path.join(out, "ev_logo.json"), "w", encoding="utf-8") as f:
        json.dump(geo, f, indent=1)
    return geo


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prints", required=True)
    ap.add_argument("--logo", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    info = prepara_web(args.prints, args.out)
    info["logo"] = prepara_logo(args.logo, args.out)
    with open(os.path.join(args.out, "telas.json"), "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=1)
    print(json.dumps(info, ensure_ascii=False)[:600])


if __name__ == "__main__":
    main()
