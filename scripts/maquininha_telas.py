#!/usr/bin/env python3
"""Curia Pay na maquininha: prepara as telas (prints_maq/) e a moldura para maquininha_video.py.

As telas vêm do vídeo antigo (curia-pay-antigo.mp4, 624x1296). A legenda dele é animada e a tela fica parada: a moda
temporal de cada pixel, em trechos escolhidos à mão, devolve a tela sem a legenda. O que sobra é consertado copiando
a mesma região de outra tela ou de uma parte limpa da própria linha.

Os dados pessoais viram fictícios. Os nomes e o telefone novos são montados com as letras da própria tela (a fonte do
app não está instalada), então a letra fica igual à original:
  Rodrigo Sanchez -> Regina Rocha; (44) 9 3423-2005 -> (00) 9 2345-2345; a paróquia vira "Sua Paróquia"; a diocese, o
  login e o serial do aparelho não aparecem. Os valores de teste (R$ 0,07 e R$ 2,00) viram R$ 10,00 e R$ 20,00.
A tela inicial vem da própria moldura, retificada: é a versão atual do app (com o Modo PDV), em resolução maior.
A página de sincronização do Curia Online vem de uma print (--online): o cabeçalho, com o brasão, a diocese, a paróquia
e os nomes dos usuários, fica de fora.

Saída: cada tela em 936x1944 (1,5x; 54 px de folga no topo para o entalhe da câmera), inicio.png e splash.png,
moldura.png (a maquininha com a tela vazada), logo.png (o logo em fundo branco), online.png (a página do Curia Online) e
tela.json (os cantos da tela na moldura).

Uso:
  python maquininha_telas.py --video curia-pay-antigo.mp4 --moldura moldura.webp --online online.png --dir prints_maq
    [--cache PASTA]
"""
import argparse
import json
import os
import subprocess

import cv2
import numpy as np
from PIL import Image
from scipy import ndimage as ni

W_S, H_S = 624, 1296      # vídeo antigo
K_S = 1.5                 # ampliação das telas
FW, FH = 936, 1944        # tela final
TOP = 54                  # folga no topo (o entalhe da câmera cobre até y≈52)

ESTADOS = {
    "sinc": [(300.3, 326.0), (289.0, 292.0)],
    "form_vazio": [(45.5, 47.4), (214.4, 216.0)],
    "tipo_modal": [(47.8, 48.9)],
    "form_tipo": [(49.05, 51.5), (52.95, 53.5)],
    "form_cheio": [(70.0, 77.5)],
    "hist": [(101.0, 107.0)],
    "pag_drop": [(114.5, 122.0)],
    "whats": [(135.3, 140.0)],
    "tel": [(65.85, 66.35)],
    "confirmar": [(143.6, 158.0)],
    "segunda": [(162.0, 184.0)],
    "offline": [(224.0, 238.0), (218.0, 224.0)],
}
SAIDA = ["sinc", "form_vazio", "tipo_modal", "form_tipo", "form_cheio", "hist", "pag_drop", "whats",
         "confirmar", "segunda", "offline"]


def moda(video, trechos, fps=5):
    """Tom mais frequente de cada pixel nos trechos (mais robusto que a mediana quando a legenda demora no lugar)."""
    sz = W_S * H_S * 3
    frames = []
    for a, b in trechos:
        cmd = ["ffmpeg", "-v", "error", "-ss", str(a), "-to", str(b), "-i", video, "-vf", f"fps={fps}",
               "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
        d = subprocess.run(cmd, stdout=subprocess.PIPE, stdin=subprocess.DEVNULL, check=True).stdout
        for i in range(len(d) // sz):
            frames.append(np.frombuffer(d, np.uint8, sz, i * sz).reshape(H_S, W_S, 3))
    if len(frames) > 120:
        frames = frames[:: len(frames) // 120]
    arr = np.stack(frames, 0).astype(np.float32)
    bins = (arr.mean(3) // 10).astype(np.int16)
    best = np.zeros(arr.shape[1:3], np.int32) - 1
    cnt = np.zeros(arr.shape[1:3], np.int32)
    for k in range(27):
        m = ((bins == k) | (bins == k + 1)).sum(0)
        up = m > cnt
        cnt[up] = m[up]
        best[up] = k
    w = ((bins == best[None]) | (bins == best[None] + 1))[..., None].astype(np.float32)
    return ((arr * w).sum(0) / np.maximum(w.sum(0), 1)).clip(0, 255).astype(np.uint8)


# ───────────────────────────── consertos ─────────────────────────────
def por_linha(a, x0, x1, y0, y1, xs):
    """Cada linha de [y0, y1) em [x0, x1) recebe o pixel da coluna limpa xs (a região é uniforme na horizontal)."""
    a[y0:y1, x0:x1] = a[y0:y1, xs:xs + 1]


def copia(a, b, x0, x1, y0, y1, dx=0, dy=0, gain=1.0):
    """Região de a recebe a região deslocada de (dx, dy) de b, com um ganho (telas escurecidas por um modal)."""
    a[y0:y1, x0:x1] = np.clip(b[y0 + dy:y1 + dy, x0 + dx:x1 + dx].astype(np.float32) * gain, 0, 255).astype(np.uint8)


def segmentos(a, box, thr=150):
    """Colunas com tinta dentro da caixa: [(x0, x1)] de cada letra."""
    x0, y0, x1, y1 = box
    crop = a[y0:y1, x0:x1].astype(np.float32)
    bg = np.median(crop.reshape(-1, 3), axis=0)
    ink = np.abs(crop - bg).sum(2).max(0) > thr
    lab, n = ni.label(ink)
    return [(int(x0 + np.nonzero(lab == i + 1)[0].min()), int(x0 + np.nonzero(lab == i + 1)[0].max() + 1))
            for i in range(n)]


def monta(a, src, y0, y1, segs, ids, x, gap, space, dy=0):
    """Escreve em a as letras ids (índices em segs; None = espaço) de src, a partir de x, com 1 px de folga de cada lado
    para a suavização das bordas. O fundo é claro: a letra entra com min(). Devolve o x final."""
    for k in ids:
        if k is None:
            x += space
            continue
        s0, s1 = segs[k]
        s0, s1 = s0 - 1, s1 + 1
        w = s1 - s0
        reg = a[y0 + dy:y1 + dy, x - 1:x - 1 + w]
        reg[:] = np.minimum(reg, src[y0:y1, s0:s1])
        x += w - 2 + gap
    return x


def largura(segs, ids, gap, space):
    x = 0
    for k in ids:
        x += space if k is None else segs[k][1] - segs[k][0] + gap
    return x - gap


REGINA = [0, 12, 5, 4, 9, 8, None, 0, 1, 10, 11, 8]  # Regina Rocha, com as letras de "Rodrigo Sanchez"


def troca_nome(a, box, thr=150):
    """Troca 'Rodrigo Sanchez' por 'Regina Rocha' na caixa, com as letras da própria caixa."""
    src = a.copy()
    segs = segmentos(a, box, thr)
    assert len(segs) == 14, f"esperava 14 letras em {box}, achei {len(segs)}: {segs}"
    gaps = [b[0] - s[1] for s, b in zip(segs, segs[1:])]
    g = int(round(np.median([v for i, v in enumerate(gaps) if i != 6])))
    x0, y0, x1, y1 = box
    a[y0:y1, x0:x1] = np.median(src[y0:y1, x0:x1].reshape(-1, 3), axis=0).astype(np.uint8)
    monta(a, src, y0, y1, segs, REGINA, segs[0][0], g, gaps[6])


def insere_zero(a, box, thr=150):
    """R$ 2,00 -> R$ 20,00: R $ 2 , 0 0 viram R $ 2 0 , 0 0, com os intervalos originais."""
    src = a.copy()
    segs = segmentos(a, box, thr)
    assert len(segs) == 6, f"esperava R $ 2 , 0 0 em {box}, achei {segs}"
    x0, y0, x1, y1 = box
    a[y0:y1, x0:x1] = np.median(src[y0:y1, x0:x1].reshape(-1, 3), axis=0).astype(np.uint8)
    gaps = [b_[0] - s_[1] for s_, b_ in zip(segs, segs[1:])]
    x = segs[0][0]
    for k, g in ((0, gaps[0]), (1, gaps[1]), (2, gaps[4]), (4, gaps[2]), (3, gaps[3]), (4, gaps[4]), (5, 0)):
        x = monta(a, src, y0, y1, segs, [k], x, g, 0)


DY_TEL = 35   # o campo do telefone na tela "tel" está 35 px abaixo do da tela "whats"


def repara(st):
    """Consertos e dados fictícios de cada tela (coordenadas do vídeo antigo)."""
    # tela do tipo: a faixa da legenda é a do formulário, no tom escurecido pelo modal
    tm = st["tipo_modal"]
    ganho = float(np.median(tm[1160:1230, 40:190].astype(np.float32) / np.maximum(st["form_vazio"][1160:1230, 40:190], 1)))
    copia(tm, st["form_vazio"], 0, W_S, 906, 1118, gain=ganho)

    # formulário: a faixa da legenda é igual à da tela com o tipo preenchido; nome fictício
    fc = st["form_cheio"]
    copia(fc, st["form_tipo"], 0, W_S, 960, 1075)
    troca_nome(fc, (56, 676, 366, 736))

    # histórico: a 4ª linha é igual à 2ª; resto de legenda acima da linha vermelha; nome e valores
    h = st["hist"]
    copia(h, h, 20, 390, 978, 1052, dy=-239)
    h[975:1058, 390:530] = h[960, 460]
    h[432:468, 72:306] = h[432, 72]
    troca_nome(h, (0, 490, 300, 540))
    box_um = (530, 820, 624, 856)   # R$ 1,00, a única linha com algarismo 1
    segs = segmentos(h, box_um)
    assert len(segs) == 6, segs
    src = h.copy()
    linhas = [581, 701, 820, 940, 1060, 1180]  # topo de cada valor
    ids = [0, 1, None, 2, 4, 3, 4, 5]          # R $ _ 1 0 , 0 0
    gap = 2
    w = largura(segs, ids, gap, 8)
    for y0 in linhas:
        h[y0:y0 + 36, 530:W_S] = h[y0, 530]
        monta(h, src, 820, 856, segs, ids, W_S - 2 - w, gap, 8, dy=y0 - 820)

    # dropdown de forma de pagamento: resto de legenda sobre o fim do campo e do cartão
    d = st["pag_drop"]
    por_linha(d, 95, 410, 962, 1034, 450)

    # WhatsApp: o campo do telefone vem da tela limpa (35 px abaixo) e o número é montado com os algarismos dele
    w_ = st["whats"]
    tel = st["tel"]
    copia(w_, tel, 0, W_S, 850, 1085, dy=DY_TEL)
    box = (70, 932, 420, 996)
    src = w_.copy()
    segs = segmentos(w_, box)
    assert len(segs) == 14, f"telefone: {segs}"  # ( 4 4 ) 9 3 4 2 3 - 2 0 0 5
    gaps = [b[0] - a_[1] for a_, b in zip(segs, segs[1:])]
    g = int(round(np.median([gaps[i] for i in (0, 1, 5, 6, 7, 11, 12)])))
    sp = gaps[3]
    por_linha(w_, 60, 560, 932, 1002, 565)      # o campo limpo, sem o número e sem o resto de legenda da tela "tel"
    por_linha(w_, 60, 560, 1014, 1044, 580)
    ids = [0, 11, 12, 3, None, 4, None, 7, 5, 6, 13, 9, 10, 8, 2, 13]  # ( 0 0 ) _ 9 _ 2 3 4 5 - 2 3 4 5
    monta(w_, src, 932, 996, segs, ids, segs[0][0], g, sp)
    insere_zero(w_, (130, 176, 330, 224))

    # confirmar: resto de legenda sobre o botão Confirmar e na faixa branca abaixo dos botões; nome e valor
    c = st["confirmar"]
    por_linha(c, 112, 316, 984, 1016, 96)        # parte de baixo do botão Confirmar
    por_linha(c, 340, 400, 984, 1016, 500)       # e do Cancelar
    c[1016:1040, 60:560] = c[1030, 575]
    troca_nome(c, (80, 598, 345, 648))
    insere_zero(c, (170, 850, 300, 890), thr=100)

    # segunda via: o aviso escurecido vem da tela do WhatsApp (o aviso está 338 px abaixo)
    s_ = st["segunda"]
    ganho = float(np.median(s_[1045:1080, 200:500].astype(np.float32) / np.maximum(w_[707:742, 200:500], 1)))
    copia(s_, w_, 44, 580, 985, 1040, dy=-338, gain=ganho)

    # sem internet: "(Campo Opcional)" vem da tela do WhatsApp (669 px acima)
    o = st["offline"]
    copia(o, w_, 50, 345, 1000, 1046, dy=-669)

    # sincronizar: a parte de baixo do botão Parâmetros é igual à do botão ao lado; o serial some
    s = st["sinc"]
    copia(s, s, 140, 304, 1009, 1036, dx=311)
    s[1046:1276, 0:W_S] = s[1220, 300]
    return st


# ───────────────────────────── moldura ─────────────────────────────
def le_moldura(path):
    """A maquininha (RGBA, 1330x2000): devolve a imagem, a máscara da tela e os 4 cantos da tela."""
    im = np.asarray(Image.open(path).convert("RGBA"))
    lum = im[..., :3].astype(np.float32).mean(2)
    m = (lum > 80) & (im[..., 3] > 128)
    lab, _ = ni.label(m)
    comp = lab == lab[1600, 700]
    tela = ni.binary_fill_holes(comp)
    ys = np.arange(330, 1560, 5)
    xl = [np.nonzero(tela[y])[0].min() for y in ys]
    xr = [np.nonzero(tela[y])[0].max() + 1 for y in ys]
    esq, dir_ = np.polyfit(ys, xl, 1), np.polyfit(ys, xr, 1)
    xs_t = np.array(list(range(360, 560, 5)) + list(range(700, 900, 5)))
    yt = [np.nonzero(tela[:, x])[0].min() for x in xs_t]
    xs_b = np.arange(560, 1080, 5)
    yb = [np.nonzero(tela[:, x])[0].max() + 1 for x in xs_b]
    top, bot = np.polyfit(xs_t, yt, 1), np.polyfit(xs_b, yb, 1)

    def inter(xline, yline):
        a, b = xline
        c, d = yline
        y = (c * b + d) / (1 - a * c)
        return [float(a * y + b), float(y)]

    return im, tela, [inter(esq, top), inter(dir_, top), inter(dir_, bot), inter(esq, bot)]


def corpo(im, tela):
    """A maquininha com a tela vazada: o corpo fica opaco (a imagem traz alfa 224-254 no miolo) e o buraco tem borda
    suave."""
    a = im[..., 3].astype(np.float32)
    a = np.where(a >= 224, 255.0, a)
    buraco = cv2.GaussianBlur(tela.astype(np.float32), (0, 0), 0.8)
    a = a * (1 - buraco)
    out = im.copy()
    out[..., 3] = np.clip(a + 0.5, 0, 255).astype(np.uint8)
    return out


# ───────────────────────────── tela inicial ─────────────────────────────
RW, RH = 900, 1869   # tela retificada


def tela_inicial(im, tela, cantos):
    """A tela da moldura, plana. Devolve o início (nome e paróquia trocados, sem a diocese), o splash e o logo."""
    M = cv2.getPerspectiveTransform(np.float32(cantos), np.float32([[0, 0], [RW, 0], [RW, RH], [0, RH]]))
    r = cv2.warpPerspective(im[..., :3], M, (RW, RH), flags=cv2.INTER_CUBIC)
    # o que está fora da tela (cantos arredondados, entalhe) vira fundo: a tela desliza nas trocas e não pode levar
    # pedaços pretos junto
    dentro = cv2.warpPerspective(tela.astype(np.uint8), M, (RW, RH), flags=cv2.INTER_NEAREST) > 0
    dentro = ni.binary_erosion(dentro, iterations=5)
    for y in range(RH):
        xs = np.nonzero(dentro[y])[0]
        if len(xs):
            r[y, :xs[0]] = r[y, xs[0]]
            r[y, xs[-1] + 1:] = r[y, xs[-1]]
    r[:64] = r[64]
    r[RH - 12:] = r[RH - 13]
    limpo = r.copy()     # só para os recortes

    # "Bom dia, Rodrigo Sanchez!" -> "Bom dia, Regina Rocha!", centrada no mesmo eixo
    y0, y1 = 414, 468
    L = {"bomdia": (224, 371), "R": (382, 400), "o": (491, 512), "g": (468, 489), "i": (460, 466), "S": (522, 540),
         "a": (541, 563), "n": (565, 585), "c": (586, 606), "h": (608, 627), "e": (628, 648), "!": (666, 672)}
    cx = (224 + 672) / 2
    seq = ["bomdia", 13, "R", "e", "g", "i", "n", "a", 12, "R", "o", "c", "h", "a", "!"]
    gap = 2
    total = sum(v if isinstance(v, int) else L[v][1] - L[v][0] + gap for v in seq) - gap
    for y in range(y0, y1):      # fundo da linha: degradê entre as colunas limpas de cada lado
        r[y, 150:760] = np.linspace(limpo[y, 150].astype(np.float32), limpo[y, 760].astype(np.float32), 610).astype(np.uint8)
    x = int(round(cx - total / 2))
    for v in seq:
        if isinstance(v, int):
            x += v
            continue
        s0, s1 = L[v]
        reg = r[y0:y1, x - 1:x + s1 - s0 + 1]
        reg[:] = np.minimum(reg, limpo[y0:y1, s0 - 1:s1 + 1])
        x += s1 - s0 + gap

    # "- Paróquia Maria, Mãe da Igreja." -> "- Sua Paróquia."; o "S" vem da 1ª linha, no tamanho e na cor da 2ª; a diocese
    # sai. A linha desce 8 px para ficar no meio do cartão
    por_linha(r, 150, 842, 594, 704, 846)
    y0, y1 = 596, 660
    dy = 8

    def cola(s0, s1, x_):
        reg_ = r[y0 + dy:y1 + dy, x_ - 1:x_ + s1 - s0 + 1]
        reg_[:] = np.minimum(reg_, limpo[y0:y1, s0 - 1:s1 + 1])

    cola(164, 181, 164)    # o traço
    fundo = limpo[430:450, 500:515].reshape(-1, 3).mean(0)
    ss = limpo[424:462, 521:541].astype(np.float32)
    al = np.clip((fundo.mean() - ss.mean(2)) / (fundo.mean() - ss.mean(2).min()), 0, 1)
    rows = np.nonzero(al.max(1) > 0.5)[0]
    alr = al[rows[0]:rows[-1] + 1]
    pp = limpo[596:660, 194:214].astype(np.float32).mean(2)
    prow = np.nonzero((pp < 120).any(1))[0]
    h_p = int(prow[-1] - prow[0] + 1)
    k = h_p / alr.shape[0]
    alz = cv2.resize(alr, (int(round(alr.shape[1] * k)), h_p), interpolation=cv2.INTER_CUBIC)
    alz = np.clip(alz, 0, 1)[..., None]
    azul = limpo[596:660, 194:214].reshape(-1, 3)
    azul = azul[azul.sum(1).argmin()].astype(np.float32)
    x = 194
    ytop = 596 + int(prow[0]) + dy
    reg = r[ytop:ytop + h_p, x:x + alz.shape[1]].astype(np.float32)
    r[ytop:ytop + h_p, x:x + alz.shape[1]] = (reg * (1 - alz) + azul * alz).astype(np.uint8)
    x += alz.shape[1] + 3
    for s0, s1 in ((300, 321), (332, 354)):      # u, a
        cola(s0, s1, x)
        x += s1 - s0 + 3
    x += 13
    cola(194, 354, x)      # Paróquia

    inicio = cv2.resize(r, (FW, FH), interpolation=cv2.INTER_LANCZOS4)

    # splash: o fundo com o logo e as duas linhas de baixo dele, no meio da tela (a coluna 6 fica fora dos botões)
    sp = np.repeat(limpo[:, 6:7], RW, axis=1)
    bloco = limpo[110:400, 150:760]
    dy_ = 640 - 110
    sp[110 + dy_:400 + dy_, 150:760] = np.minimum(sp[110 + dy_:400 + dy_, 150:760], bloco)
    splash = cv2.resize(sp, (FW, FH), interpolation=cv2.INTER_LANCZOS4)

    # logo para a abertura: o fundo vira branco (divide cada linha pelo tom do fundo)
    crop = limpo[120:319, 150:760].astype(np.float32)
    bgl = limpo[120:319, 6:7].astype(np.float32)
    logo = np.clip(crop / np.maximum(bgl, 1) * 255, 0, 255).astype(np.uint8)
    return inicio, splash, logo


def pagina_online(path):
    """A página do Curia Online sem o cabeçalho (brasão, diocese, paróquia e nomes), completada com branco até a
    proporção da tela do notebook."""
    a = np.asarray(Image.open(path).convert("RGB")).copy()
    a[660:, :120] = 255              # botão do WhatsApp
    a[690:, 1930:] = 255             # pedaço do logo cortado no canto
    a[95:135, 1988:] = a[115, 1980]  # pedaço de botão cortado na borda
    a = a[66:]
    h = int(round(a.shape[1] * 953.2 / 1527.4))
    return np.concatenate([a, np.full((h - a.shape[0], a.shape[1], 3), 255, np.uint8)], 0)


def amplia(a):
    """Vídeo antigo -> tela final: 1,5x, com um leve reforço de nitidez, descendo o conteúdo para livrar o entalhe."""
    up = cv2.resize(a, (FW, FH), interpolation=cv2.INTER_LANCZOS4)
    blur = cv2.GaussianBlur(up, (0, 0), 1.6)
    up = np.clip(up.astype(np.float32) * 1.45 - blur.astype(np.float32) * 0.45, 0, 255).astype(np.uint8)
    out = np.zeros_like(up)
    out[TOP:] = up[:FH - TOP]
    out[:TOP] = np.median(up[0], axis=0).astype(np.uint8)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--moldura", required=True)
    ap.add_argument("--online", required=True, help="print da página de sincronização do Curia Online")
    ap.add_argument("--dir", default="prints_maq")
    ap.add_argument("--cache", default="", help="pasta para guardar as modas (recalcular demora)")
    args = ap.parse_args()
    os.makedirs(args.dir, exist_ok=True)
    cache = args.cache or args.dir
    os.makedirs(cache, exist_ok=True)
    st = {}
    for nome, trechos in ESTADOS.items():
        arq = os.path.join(cache, f"moda_{nome}.png")
        if os.path.exists(arq):
            st[nome] = np.asarray(Image.open(arq).convert("RGB")).copy()
        else:
            st[nome] = moda(args.video, trechos)
            Image.fromarray(st[nome]).save(arq)
            print(nome, flush=True)
    st = repara(st)
    for nome in SAIDA:
        Image.fromarray(amplia(st[nome])).save(os.path.join(args.dir, f"{nome}.png"))
    Image.fromarray(pagina_online(args.online)).save(os.path.join(args.dir, "online.png"))

    im, tela, cantos = le_moldura(args.moldura)
    Image.fromarray(corpo(im, tela)).save(os.path.join(args.dir, "moldura.png"))
    inicio, splash, logo = tela_inicial(im, tela, cantos)
    Image.fromarray(inicio).save(os.path.join(args.dir, "inicio.png"))
    Image.fromarray(splash).save(os.path.join(args.dir, "splash.png"))
    Image.fromarray(logo).save(os.path.join(args.dir, "logo.png"))
    with open(os.path.join(args.dir, "tela.json"), "w", encoding="utf-8") as f:
        json.dump({"cantos": cantos}, f, indent=1)
    print("cantos da tela:", cantos)
    print("ok")


if __name__ == "__main__":
    main()
