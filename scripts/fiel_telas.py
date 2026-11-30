#!/usr/bin/env python3
"""Fiel Online: prepara as telas (prints_fiel/) para fiel_video.py.

As prints (62.png a 72.png; 68.png é a moldura do iPhone, que o vídeo desenha em vetor) perdem a borda escura da
janela e viram telas planas de 800x1740 (2x, com reforço de nitidez). As de 69 a 72 vieram de uma janela mais larga
(440 px em vez de 400) e ficam na escala 1,82. Os dados da paróquia (página, QR Code do banco e Pix) ficam como estão;
os de pessoas viram fictícios: o CPF vira 203.596.035-62 (dígito verificador inválido de propósito), montado com os
algarismos das próprias prints (a fonte do site não está instalada), e o cadastro é preenchido com dados de exemplo.
As folhas que sobem de baixo (69, 70, 71) e o modal (66) viram camadas RGBA; o fundo desfocado atrás deles é gerado
aqui a partir da tela de trás (63 e 65), para as animações. Os textos digitados no vídeo (CPF e cadastro) também viram
camadas. O QR Code do banco da igreja (61.webp) vira uma matriz de módulos, para o vídeo desenhá-lo em vetor.

Saída: as telas e camadas em PNG, logo_fiel.png (o logo sobre branco) e telas.json (caixas e a matriz do QR).

Uso:
  python fiel_telas.py --imagens PASTA_DAS_PRINTS --dir prints_fiel
"""
import argparse
import json
import math
import os

import cairo
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FW, FH = 800, 1740
FONTS = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Fonts")
INTER = os.path.join(FONTS, "Inter_18pt-Regular.ttf")
CPF = "203.596.035-62"


# ───────────────────────────── telas planas ─────────────────────────────
def caixa_janela(a):
    """A janela tem uma borda cinza-escura (57,57,58): devolve a caixa do conteúdo."""
    g = np.abs(a[..., :3].astype(int) - np.array([57, 57, 58])).sum(2) < 24
    rows = np.nonzero(g.mean(1) < 0.9)[0]
    cols = np.nonzero(g.mean(0) < 0.9)[0]
    return int(cols[0]), int(rows[0]), int(cols[-1]) + 1, int(rows[-1]) + 1


def plana(path):
    a = np.asarray(Image.open(path).convert("RGB"))
    x0, y0, x1, y1 = caixa_janela(a)
    c = a[y0:y1, x0:x1]
    h = int(round(c.shape[0] * FW / c.shape[1]))
    up = cv2.resize(c, (FW, h), interpolation=cv2.INTER_LANCZOS4).astype(np.float32)
    blur = cv2.GaussianBlur(up, (0, 0), 1.2)
    up = np.clip(up * 1.35 - blur * 0.35, 0, 255)
    if h < FH:
        up = np.concatenate([up, np.repeat(up[-1:], FH - h, 0)], 0)
    return up[:FH].astype(np.uint8)


# ───────────────────────────── letras copiadas da própria print ─────────────────────────────
def runs(on):
    """Trechos [c0, c1) onde on é verdadeiro."""
    d = np.diff(np.concatenate([[0], on.astype(int), [0]]))
    return list(zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]))


class Linha:
    """Uma linha de texto da print: alfa de cada letra, cor da tinta, linha de base e espaçamentos."""

    def __init__(self, a, box, texto, thr=0.3):
        x0, y0, x1, y1 = box
        crop = a[y0:y1, x0:x1].astype(np.float32)
        self.bg = np.median(crop.reshape(-1, 3), axis=0)
        lum = crop.mean(2).ravel()
        self.ink = crop.reshape(-1, 3)[np.argsort(lum)[:max(6, lum.size // 150)]].mean(0)
        v = self.bg - self.ink
        A = np.clip(((self.bg - crop) @ v) / (v @ v), 0, 1)
        A[A < 0.06] = 0
        self.A, self.box = A, box
        rs = runs(A.max(0) > thr)
        chars = [ch for ch in texto if ch != " "]
        assert len(rs) == len(chars), f"'{texto}': {len(chars)} letras, {len(rs)} trechos: {rs}"
        self.rs = rs
        self.glifo = {}
        for ch, (c0, c1) in zip(chars, rs):
            self.glifo.setdefault(ch, (c0, c1))
        gaps = [b[0] - a_[1] for a_, b in zip(rs, rs[1:])]
        self.gap = float(np.median(gaps)) if gaps else 2.0
        fundos = [np.nonzero(A[:, c0:c1].max(1) > 0.3)[0][-1] for c0, c1 in rs]
        self.base = y0 + int(np.median(fundos))

    def fatia(self, ch):
        c0, c1 = self.glifo[ch]
        return self.A[:, max(c0 - 1, 0):c1 + 1], c1 - c0


def escreve(a, ln, texto, x, base):
    """Escreve texto com as letras da linha ln a partir de x, com a linha de base em base. Devolve a caixa."""
    out = a.astype(np.float32)
    x0, top_min, bot_max = x, 10 ** 6, 0
    for i, ch in enumerate(texto):
        if i:
            x += ln.gap
        A, cw = ln.fatia(ch)
        xi = int(round(x)) - 1
        top = base - (ln.base - ln.box[1])
        h, wa = A.shape
        reg = out[top:top + h, xi:xi + wa]
        al = A[..., None]
        reg[:] = reg * (1 - al) + ln.ink * al
        top_min, bot_max = min(top_min, top), max(bot_max, top + h)
        x += cw
    a[:] = np.clip(out + 0.5, 0, 255).astype(np.uint8)
    return int(x0), top_min, int(math.ceil(x)), bot_max


def apaga(a, box, pad=2, thr=40):
    """Apaga o texto da caixa: a tinta (diferença do fundo) é refeita por inpainting."""
    x0, y0, x1, y1 = box
    crop = a[y0:y1, x0:x1].astype(np.float32)
    bg = np.median(crop.reshape(-1, 3), axis=0)
    m = (np.abs(crop - bg).sum(2) > thr).astype(np.uint8)
    m = cv2.dilate(m, np.ones((2 * pad + 1, 2 * pad + 1), np.uint8))
    mask = np.zeros(a.shape[:2], np.uint8)
    mask[y0:y1, x0:x1] = m
    a[:] = cv2.inpaint(a, mask * 255, 5, cv2.INPAINT_TELEA)


# ───────────────────────────── camadas ─────────────────────────────
def rrect(c, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    c.new_sub_path()
    c.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    c.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    c.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    c.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    c.close_path()


def camada(a, box, raio, so_topo=False):
    """RGBA do tamanho da tela com só a caixa (cantos arredondados; só os de cima, nas folhas) opaca."""
    x0, y0, x1, y1 = box
    s = cairo.ImageSurface(cairo.FORMAT_A8, FW, FH)
    c = cairo.Context(s)
    rrect(c, x0, y0, x1 - x0, (y1 - y0) + (raio * 2 if so_topo else 0), raio)
    c.set_source_rgb(1, 1, 1)
    c.fill()
    s.flush()
    al = np.ndarray((FH, s.get_stride()), np.uint8, s.get_data())[:, :FW].copy()
    al[y1:] = 0
    return np.dstack([a, al])


def desfoca(a, sigma, cor, alfa):
    b = cv2.GaussianBlur(a.astype(np.float32), (0, 0), sigma)
    return np.clip(b * (1 - alfa) + np.array(cor, np.float32) * alfa + 0.5, 0, 255).astype(np.uint8)


# ───────────────────────────── identificação e cadastro ─────────────────────────────
def cpf_campo(a):
    """69: o CPF digitado vira camada à parte (para digitar no vídeo) e o campo fica vazio."""
    box = (90, 1262, 294, 1310)   # o cursor de texto encosta no último 0 (x 294 a 296): fica de fora
    ln = Linha(a, box, "123.456.789-10")
    vazio = a.copy()
    # o miolo do campo é liso: pinta com a cor dele (o inpainting deixava um rastro claro das letras)
    vazio[1256:1316, 86:340] = np.median(a[1256:1316, 340:700].reshape(-1, 3), axis=0).astype(np.uint8)
    texto = vazio.copy()
    caixa = escreve(texto, ln, CPF, ln.rs[0][0] + box[0], ln.base)
    al = (np.abs(texto.astype(int) - vazio.astype(int)).sum(2) > 0).astype(np.uint8) * 255
    return vazio, np.dstack([texto, al]), caixa


def cpf_negrito(a):
    """70: o CPF em negrito no meio do texto."""
    box = (88, 1086, 700, 1122)
    crop = a[box[1]:box[3], box[0]:box[2]].astype(np.float32)
    rs = runs((crop.mean(2) < 120).any(0))
    # os 14 primeiros trechos são o CPF (negrito, mais escuro que o resto da linha)
    c0, c1 = box[0] + rs[0][0], box[0] + rs[13][1]
    ln = Linha(a, (c0 - 2, box[1], c1 + 2, box[3]), "099.366.059-26")
    apaga(a, (c0 - 3, box[1], c1 + 3, box[3]), thr=60)
    caixa = escreve(a, ln, CPF, c0, ln.base)
    assert caixa[2] <= c1 + 4, f"o CPF novo passou do antigo: {caixa} x {c1}"
    return a


def cadastro_cheio(a, campos):
    """71: os campos preenchidos (Inter, no tamanho e na cor do texto dos campos)."""
    im = Image.fromarray(a.copy())
    dr = ImageDraw.Draw(im)
    f = ImageFont.truetype(INTER, 29)
    fins = []
    for (x0, y0, x1, y1), txt in campos:
        if txt.startswith("("):  # telefone: some o texto de exemplo
            cor = tuple(int(v) for v in a[(y0 + y1) // 2, x1 - 30])
            dr.rectangle((x0 + 8, y0 + 8, x1 - 8, y1 - 8), fill=cor)
        dr.text((x0 + 34, (y0 + y1) / 2 + 10), txt, font=f, fill=(30, 41, 59), anchor="ls")
        fins.append(x0 + 34 + f.getlength(txt))
    return np.asarray(im), fins


def continuar_ativo(a, box):
    """69: o botão Continuar habilitado (o fundo vira o azul dos botões ativos, o texto continua branco)."""
    x0, y0, x1, y1 = box
    reg = a[y0:y1, x0:x1].astype(np.float32)
    bg = np.median(reg.reshape(-1, 3), axis=0)
    branco = np.clip((reg.mean(2) - bg.mean()) / (255 - bg.mean()), 0, 1)[..., None]
    t = np.linspace(0, 1, x1 - x0)[None, :, None]
    azul = np.array([74, 99, 196], np.float32) * (1 - t) + np.array([28, 43, 110], np.float32) * t
    dentro = (np.abs(reg - bg).sum(2) < 60) | (branco[..., 0] > 0.15)
    novo = azul * (1 - branco) + 255 * branco
    b = a.copy()
    b[y0:y1, x0:x1] = np.clip(np.where(dentro[..., None], novo, reg) + 0.5, 0, 255).astype(np.uint8)
    return b


# ───────────────────────────── QR Code do banco e logo ─────────────────────────────
def qr_da_imagem(path):
    """Lê os módulos do QR Code (61.webp) para o vídeo desenhar em vetor; confere que a matriz lida abre o mesmo
    endereço que a imagem."""
    a = np.asarray(Image.open(path).convert("L"))
    url, pts, _ = cv2.QRCodeDetector().detectAndDecode(cv2.cvtColor(a, cv2.COLOR_GRAY2BGR))
    assert url, "o QR Code da imagem não foi lido"
    preto = a < 128
    ys, xs = np.nonzero(preto)
    x0, y0, x1, y1 = xs.min(), ys.min(), xs.max() + 1, ys.max() + 1
    # o padrão de posição tem 7 módulos: mede a largura da primeira faixa preta da 1ª linha
    lin = preto[y0 + 2, x0:x1]
    u = np.nonzero(~lin)[0][0] / 7
    n = int(round((x1 - x0) / u))
    u = (x1 - x0) / n
    m = [[bool(preto[int(y0 + (j + 0.5) * u), int(x0 + (i + 0.5) * u)]) for i in range(n)] for j in range(n)]
    px = 10
    img = np.full(((n + 8) * px, (n + 8) * px), 255, np.uint8)
    for j in range(n):
        for i in range(n):
            if m[j][i]:
                img[(j + 4) * px:(j + 5) * px, (i + 4) * px:(i + 5) * px] = 0
    val, _, _ = cv2.QRCodeDetector().detectAndDecode(cv2.cvtColor(img, cv2.COLOR_GRAY2BGR))
    assert val == url, f"a matriz lida abre {val!r}, a imagem abre {url!r}"
    return m


def logo_branco(path, out):
    """73: o logo (fundo transparente) sobre branco, para separar as duas tintas no vídeo."""
    im = Image.open(path).convert("RGBA")
    fundo = Image.new("RGBA", im.size, (255, 255, 255, 255))
    Image.alpha_composite(fundo, im).convert("RGB").save(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--imagens", required=True)
    ap.add_argument("--dir", default="prints_fiel")
    args = ap.parse_args()
    os.makedirs(args.dir, exist_ok=True)
    P = {n: plana(os.path.join(args.imagens, f"{n}.png")) for n in (62, 63, 64, 65, 66, 67, 69, 70, 71, 72)}

    def salva(nome, arr):
        Image.fromarray(arr).save(os.path.join(args.dir, f"{nome}.png"))

    salva("pagina", P[62])
    salva("tipos", P[63])
    salva("oferta", P[64])
    salva("oferta_ok", P[65])
    salva("pix", P[67])
    salva("aprovacao", P[72])
    # fundos desfocados (o site usa um véu azul-ardósia a 50% e desfoque)
    salva("tipos_fundo", desfoca(P[63], 16, (15, 23, 42), 0.5))
    salva("oferta_fundo", desfoca(P[65], 16, (15, 23, 42), 0.42))
    salva("confirmar", camada(P[66], (31, 564, 771, 1218), 30))
    # identificação: campo vazio, o CPF digitado e o botão ativo
    vazio, cpf_cam, cpf_box = cpf_campo(P[69])
    salva("cpf", camada(vazio, (19, 860, 781, FH), 44, so_topo=True))
    salva("cpf_texto", cpf_cam)
    salva("cpf_ativo", camada(continuar_ativo(vazio, (66, 1566, 736, 1664)), (19, 860, 781, FH), 44, so_topo=True))
    salva("nao_encontrado", camada(cpf_negrito(P[70]), (19, 815, 781, FH), 44, so_topo=True))
    salva("cadastro", camada(P[71], (0, 106, 800, FH), 42, so_topo=True))
    campos = [((83, 643, 717, 729), "Ana"), ((83, 811, 717, 897), "Souza"), ((83, 981, 717, 1065), "Maria Souza"),
              ((83, 1149, 717, 1235), "(00) 91234-5678")]
    cheio, fins = cadastro_cheio(P[71], campos)
    salva("cadastro_cheio", camada(cheio, (0, 106, 800, FH), 42, so_topo=True))
    logo_branco(os.path.join(args.imagens, "73.png"), os.path.join(args.dir, "logo_fiel.png"))
    qr = qr_da_imagem(os.path.join(args.imagens, "61.webp"))
    info = dict(cpf=cpf_box, campos=[c for c, _ in campos], campos_fim=fins, qr=qr)
    with open(os.path.join(args.dir, "telas.json"), "w", encoding="utf-8") as f:
        json.dump(info, f)
    print("ok, QR com", len(qr), "módulos")


if __name__ == "__main__":
    main()
