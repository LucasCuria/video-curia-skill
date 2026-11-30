#!/usr/bin/env python3
"""Cúria Zap: prepara as telas do WhatsApp (prints_zap/) para zap_video.py, a partir da gravação do celular.

Só entram os estados mais importantes do bot: o "Oi" do fiel, a saudação do assistente, o menu (Escolher), a escolha do
tipo de contribuição (Dízimo ou Doações) e o Pix gerado com o QR Code. Cada estado é um quadro parado da gravação
(576x1280), sem a barra de status e a de navegação do Android (fica a área do app, y 40 a 1213). As animações (balão
chegando, folha subindo, toques) são feitas no vídeo com camadas daqui.

Paróquia do exemplo (3ª versão, pedido do usuário, sem anonimizar): Concatedral Nossa Senhora da Glória. A gravação é
da Paróquia Catedral Maria Mãe da Igreja, com o contato "Curia Online do Brasil"; o contato vira "Paróquia Concatedral
Nossa Senhora da Glória" com a foto do print do usuário (contato.png, ampliada para o círculo do avatar; o nome em
Arial, a mais parecida com a Roboto entre as fontes instaladas, num tamanho que cabe na barra) e a saudação diz
"assistente digital da CONCATEDRAL NOSSA SENHORA DA GLÓRIA." (o texto que o usuário mandou). O balão de saudação é
refeito com as palavras e letras copiadas da própria gravação (a fonte do WhatsApp não está instalada): as palavras vêm
inteiras das linhas do balão e o nome novo é montado letra a letra (o S e o O de "DOAÇÕES" vêm do balão do Pix; o N, de
"Nessa" no balão da liturgia, aos 126 s; o H não aparece em lugar nenhum e é montado com duas hastes do I, na distância
das hastes do N, e a barra do meio do E). O QR Code do Pix vira um QR fictício (código Pix de exemplo, com o
nome novo, em domínio de exemplo) do mesmo tamanho (versão 8, 49 módulos de 8 px), e a linha miúda que aparece embaixo
dele (o começo da mensagem seguinte, com o código real) é apagada com a parede de outro quadro (o fundo é fixo).

Uso:
  python zap_telas.py --video "WhatsApp Video ....mp4" --foto contato.png --dir prints_zap
"""
import argparse
import json
import os
import subprocess

import cv2
import numpy as np
from PIL import Image
from scipy import ndimage as ni

from texto_wa import Linha, Atlas, letras

APP = (40, 1213)                     # área do app no quadro (sem as barras do Android)
QUADROS = {"oi": 15.05, "saudacao": 16.50, "menu": 18.60, "menu_sel": 28.90, "contrib": 37.50, "contrib_doa": 39.70,
           "pix": 74.96}
BG_BALAO = np.array([32, 37, 43.0])
NOME = ["CONCATEDRAL", "NOSSA", "SENHORA", "DA", "GLÓRIA."]
TIRA = ["PARÓQUIA", "CATEDRAL", "MARIA", "MÃE", "DA", "IGREJA."]      # o nome na gravação (sai inteiro)
LIT = (126.0, 768, 368, 480)         # quadro da liturgia com "Nessa hora," (instante, base, faixa x)
# cabeçalho do contato (no quadro de 576x1280): avatar (centro e raio) e faixa do nome
CONTATO = "Paróquia Concatedral Nossa Senhora da Glória"
AV_C, AV_R = (98.0, 76.0), 25.5
NOME_X0, NOME_X1, NOME_MEIO, NOME_PX = 141, 522, 74.5, 20
COR_TOPO = np.array([10, 15, 21.0])
TINTA_TOPO = np.array([242.5, 245.3, 252.1])
LIMPA_TOPO = (64, 46, 532, 108)      # x0, y0, x1, y1: avatar e nome antigos (o resto da barra fica)
# saudação: linhas do 1º parágrafo e bases (y) medidas no quadro de 16,50 s
LINHAS = ["Olá! Eu sou o CuriaZap, assistente", "digital da PARÓQUIA CATEDRAL MARIA",
          "MÃE DA IGREJA. Estou aqui para ajudar", "você a encontrar informações, realizar",
          "contribuições e se aproximar da sua", "comunidade com praticidade e", "segurança."]
BASES = [480, 503, 526, 549, 573, 596, 619]
TX0, TX1 = 30, 386                   # faixa do texto dentro do balão
X_TEXTO = 35                         # margem esquerda do texto
X_MAX = 380                          # fim máximo de linha: as quebras originais dão entre 377 e 382
# Pix: "DOAÇÕES" (base e faixa), QR Code (módulos) e a linha miúda a apagar
DOACOES = (228, 30, 200)
QR_X, QR_Y, QR_MOD, QR_N = 35, 598, 8, 49
QR_BRANCO = (29, 592, 432, 997)
LINHA_MIUDA = (18, 1112, 290, 1136)
ENTRADA = (0, 1132, 576, 1213)       # barra de digitação (o cursor pisca em alguns quadros)
ESCURECE = 0.68                      # o fundo atrás das folhas (medido: 0,68 x)


def quadro(video, t):
    d = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", video, "-frames:v", "1", "-f", "rawvideo",
                        "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE, stdin=subprocess.DEVNULL, check=True).stdout
    return np.frombuffer(d, np.uint8).reshape(1280, 576, 3).astype(np.float32)


def tinta(img, box):
    x0, y0, x1, y1 = box
    c = img[y0:y1, x0:x1].reshape(-1, 3)
    lum = c.mean(1)
    return c[lum >= np.percentile(lum, 99.6)].mean(0)


# ───────────────────────────── saudação com o nome fictício ─────────────────────────────
def base_linha(img, aprox, x0, x1):
    """Linha de base perto de aprox: a linha mais comum como fundo das letras (texto claro sobre fundo escuro)."""
    lum = img.mean(2)
    b = int(round(aprox))
    on = (lum[b - 14:b + 4, x0:x1] - 37) / (225 - 37) > 0.5
    fundos = [int(np.nonzero(on[:, c])[0].max()) + b - 14 for c in range(on.shape[1]) if on[:, c].any()]
    v, n = np.unique(fundos, return_counts=True)
    return int(v[np.argmax(n)])


def com_til(a, o_til, ref):
    """A com o til do Õ: o til são as linhas do Õ acima do topo das maiúsculas (o topo do D), centrado no A."""
    topo = int(np.nonzero(ref.max(1) > 0.3)[0].min())
    til = o_til[:topo].copy()
    cs = np.nonzero(til.max(0) > 0.12)[0]
    til = til[:, cs.min():cs.max() + 1]
    out = a.copy()
    out[:topo] = 0
    ca = np.nonzero(a.max(0) > 0.12)[0]
    cx = (ca.min() + ca.max() + 1) / 2
    x0 = int(round(cx - til.shape[1] / 2))
    if x0 < 0 or x0 + til.shape[1] > out.shape[1]:
        pad = max(-x0, x0 + til.shape[1] - out.shape[1], 0)
        out = np.pad(out, ((0, 0), (pad, pad)))
        x0 += pad
    reg = out[:topo, x0:x0 + til.shape[1]]
    np.maximum(reg, til, out=reg)
    return out


# ───────────────────────────── contato ─────────────────────────────
def cabecalho(img, foto):
    """Troca o avatar e o nome do contato na barra de cima. foto: o print do usuário com o avatar à esquerda."""
    from PIL import ImageDraw, ImageFont
    out = img.copy()
    x0, y0, x1, y1 = LIMPA_TOPO
    out[y0:y1, x0:x1] = COR_TOPO
    # avatar: o círculo do print (o que difere do fundo no canto de cima), ampliado para o círculo do WhatsApp
    bg = foto[3, 3]
    d = np.abs(foto[:60, :62] - bg).max(2) > 25
    d[:2] = False                         # a borda de cima e a da esquerda do print
    d[:, :2] = False
    ys, xs = np.nonzero(d)
    cx, cy = (xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2
    r = (xs.max() - xs.min()) / 2 + 0.5
    k = (AV_R + 0.8) / r                  # um pouco maior que a máscara: a borda escura do print fica de fora
    M = np.float32([[k, 0, AV_C[0] - k * cx], [0, k, AV_C[1] - k * cy]])
    av = cv2.warpAffine(foto.astype(np.float32), M, (576, 1280), flags=cv2.INTER_LANCZOS4)
    S = 8
    yy, xx = np.mgrid[0:140 * S, 0:200 * S]
    m = (np.hypot((xx + 0.5) / S - 0.5 - AV_C[0], (yy + 0.5) / S - 0.5 - AV_C[1]) <= AV_R).astype(np.float32)
    m = m.reshape(140, S, 200, S).mean((1, 3))
    a = np.zeros((1280, 576), np.float32)
    a[:140, :200] = m
    out = out * (1 - a[..., None]) + np.clip(av, 0, 255) * a[..., None]
    # nome: desenhado 4x maior e reduzido (borda suave); estreitado se passar da faixa
    S = 4
    F = ImageFont.truetype("arial.ttf", NOME_PX * S)
    w = F.getlength(CONTATO)
    hs = min(1.0, (NOME_X1 - NOME_X0) * S / w)
    cap = F.getbbox("H", anchor="ls")
    cap_h = (cap[3] - cap[1]) / S
    base = 30 * S
    im = Image.new("L", (int(w) + 4 * S, 40 * S), 0)
    ImageDraw.Draw(im).text((0, base), CONTATO, font=F, fill=255, anchor="ls")
    im = im.resize((int(round(im.width * hs / S)), 40), Image.LANCZOS)
    al = np.asarray(im).astype(np.float32) / 255
    yb = int(round(NOME_MEIO + cap_h / 2))           # base: a altura das maiúsculas centrada como no original
    ty = yb - 30
    reg = out[ty:ty + 40, NOME_X0:NOME_X0 + al.shape[1]]
    reg[:] = reg * (1 - al[..., None]) + TINTA_TOPO * al[..., None]
    tx = np.nonzero(al.max(0) > 0.1)[0].max() + 1
    return out, dict(contato=CONTATO, contato_px=NOME_PX, contato_estreita=round(hs, 3),
                     contato_caixa=[x0 + 8, AV_C[1] - AV_R - APP[0], NOME_X0 + int(tx), AV_C[1] + AV_R - APP[0]])


def hastes(g):
    """Centro (x) das hastes verticais de uma letra: as colunas com mais tinta de cada metade."""
    p = g.sum(0)
    out = []
    for a, b in ((0, len(p) // 2), (len(p) // 2, len(p))):
        seg = p[a:b]
        idx = np.nonzero(seg >= 0.6 * seg.max())[0]
        out.append(a + float((idx * seg[idx]).sum() / seg[idx].sum()))
    return out


def faz_H(I, N, E):
    """H montado: duas hastes do I nos lugares das hastes do N e a barra do meio do E entre elas."""
    H = np.zeros_like(N)
    pI = I.sum(0)
    idx = np.nonzero(pI >= 0.6 * pI.max())[0]
    cI = float((idx * pI[idx]).sum() / pI[idx].sum())
    cl, cr = hastes(N)
    h = min(I.shape[0], H.shape[0])
    for c in (cl, cr):
        dx = int(round(c - cI))
        for j in range(I.shape[1]):
            if 0 <= j + dx < H.shape[1]:
                np.maximum(H[:h, j + dx], I[:h, j], out=H[:h, j + dx])
    rows = np.nonzero(E.max(1) > 0.3)[0]
    t0, t1 = rows.min(), rows.max()
    v = E[:, int(E.shape[1] * 0.6)].copy()
    v[:t0 + 3] = 0
    v[t1 - 2:] = 0
    a, b = int(round(cl)) + 1, int(round(cr))
    hv = min(len(v), H.shape[0])
    np.maximum(H[:hv, a:b], v[:hv, None], out=H[:hv, a:b])
    return H


def saudacao(s1, pix, lit):
    ink = tinta(s1, (TX0, 465, TX1, 625))
    at = Atlas(topo=22, baixo=7)
    linhas = []
    for txt, B in zip(LINHAS, BASES):
        ln = Linha(s1, B, TX0, TX1, txt, BG_BALAO, ink)
        at.add_linha(ln)
        linhas.append(ln)
    esp = [ln.espaco for ln in linhas if len(ln.texto.split()) > 1]
    at.espaco = float(np.median(esp))
    # letras: das palavras em maiúsculas do balão e de "DOAÇÕES" (balão do Pix); os vãos de tinta a tinta entre as
    # letras de cada par ficam medidos (o vão de um par que não existe é a mediana; T e A se encaixam como em "AT")
    bd = base_linha(pix, DOACOES[0], DOACOES[1], DOACOES[2])
    dl = Linha(pix, bd, DOACOES[1], DOACOES[2], "DOAÇÕES", BG_BALAO, tinta(pix, (30, bd - 18, 200, bd + 2)))
    fontes = [(w, at.pal[w]) for w in ("PARÓQUIA", "CATEDRAL", "MARIA", "MÃE", "DA", "IGREJA.", "Olá!")]
    fontes.append(("DOAÇÕES", dl.palavras()[0][1]))
    bl = base_linha(lit, LIT[1], LIT[2], LIT[3])
    nl = Linha(lit, bl, LIT[2], LIT[3], "Nessa hora,", BG_BALAO, tinta(lit, (LIT[2], bl - 18, LIT[3], bl + 2)))
    fontes.append(("Nessa", nl.palavras()[0][1]))
    ok, pares = {}, {}
    for w, A in fontes:
        d, cx = letras(A, w)
        ok[w] = bool(d)
        if not d:
            continue
        for ch, g in d.items():
            at.let.setdefault(ch, g)
        for k in range(1, len(w)):
            pares.setdefault(w[k - 1] + w[k], cx[k][0] - cx[k - 1][1])
    vaos = [v for p, v in pares.items() if p[0].isupper() and p[1].isupper()]
    at.gap_letra = float(np.median(vaos))
    at.kern = {p: v - at.gap_letra for p, v in pares.items()}
    if "AT" in pares:
        at.kern["TA"] = at.kern["AT"]
    # Ã: no balão, o til de "MÃE" encosta na perna do "g" de "digital" (linha de cima) e se perde; o Ã é montado com o
    # A e o til do Õ de "DOAÇÕES" (o mesmo til das maiúsculas)
    at.let["Ã"] = com_til(at.let["A"], at.let["Õ"], at.let["D"])
    at.let["H"] = faz_H(at.let["I"], at.let["N"], at.let["E"])
    tokens = " ".join(LINHAS).split(" ")
    i = tokens.index(TIRA[0])
    assert tokens[i:i + len(TIRA)] == TIRA, tokens[i:i + len(TIRA)]
    tokens = tokens[:i] + NOME + tokens[i + len(TIRA):]
    assert tokens[i + len(NOME)] == "Estou", tokens
    quebras = at.quebra(tokens, X_MAX - X_TEXTO)
    out = s1.copy()
    y0, y1 = BASES[0] - 22, BASES[-1] + 7
    out[y0:y1, TX0:TX1] = BG_BALAO
    passo = (BASES[-1] - BASES[0]) / (len(BASES) - 1)
    assert len(quebras) == len(BASES), f"o parágrafo novo tem {len(quebras)} linhas (o original tem {len(BASES)}): {quebras}"
    for k, toks in enumerate(quebras):
        at.escreve(out, toks, X_TEXTO, BASES[k], ink)
    info = dict(letras_ok=ok, linhas=[" ".join(t) for t in quebras], espaco=at.espaco, gap_letra=at.gap_letra,
                pares={p: int(v) for p, v in pares.items()})
    # caixas do nome (para o destaque), uma por linha: de "PARÓQUIA" ao fim do nome (sem o ponto), em y da tela
    # (sem a barra de status do Android)
    caixas = []
    for k, toks in enumerate(quebras):
        xs = at.posicoes(toks, X_TEXTO)
        sel = [j for j, t in enumerate(toks) if t in NOME]
        if sel:
            a_, b_ = sel[0], sel[-1]
            x1 = xs[b_] + at.largura(toks[b_]) - (4 if toks[b_].endswith(".") else 0)
            caixas.append([round(xs[a_], 1), BASES[k] - 17 - APP[0], round(x1, 1), BASES[k] + 1 - APP[0]])
    info["nome_caixas"] = caixas
    return out, info


# ───────────────────────────── QR Code fictício ─────────────────────────────
def crc16(s):
    crc = 0xFFFF
    for ch in s.encode("utf-8"):
        crc ^= ch << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else (crc << 1)
            crc &= 0xFFFF
    return f"{crc:04X}"


def campo(i, v):
    return f"{i}{len(v):02d}{v}"


def pix_ficticio():
    rng = np.random.default_rng(20261126)
    tok = "".join(rng.choice(list("ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789"), 32))
    mai = campo("00", "br.gov.bcb.pix") + campo("25", "qrpix.exemplo.com.br/v2/" + tok)
    s = (campo("00", "01") + campo("01", "12") + campo("26", mai) + campo("52", "0000") + campo("53", "986")
         + campo("54", "5.00") + campo("58", "BR") + campo("59", "CONCATEDRAL NS DA GLORIA") + campo("60", "CIDADE")
         + campo("62", campo("05", "***")) + "6304")
    return s + crc16(s)


def qr_matriz(texto, versao=8):
    p = cv2.QRCodeEncoder_Params()
    p.version = versao
    p.correction_level = getattr(cv2, "QRCodeEncoder_CORRECT_LEVEL_L", getattr(cv2, "QRCODE_ENCODER_CORRECT_LEVEL_L", 0))
    enc = cv2.QRCodeEncoder.create(p)
    img = enc.encode(texto)                      # módulos com 1 px cada e uma borda clara
    m = img < 128
    ys, xs = np.nonzero(m)
    m = m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    assert m.shape == (QR_N, QR_N), f"QR com {m.shape} módulos (esperado {QR_N})"
    return m


def troca_qr(pix):
    out = pix.copy()
    x0, y0, x1, y1 = QR_BRANCO
    branco = np.array([255, 255, 255.0])
    m = qr_matriz(pix_ficticio())
    big = np.kron(m.astype(np.float32), np.ones((QR_MOD, QR_MOD), np.float32))
    # suaviza só a borda dos módulos (a gravação tem bordas levemente suaves)
    big = cv2.GaussianBlur(big, (0, 0), 0.45)
    reg = out[QR_Y:QR_Y + QR_N * QR_MOD, QR_X:QR_X + QR_N * QR_MOD]
    preto = np.array([0, 0, 0.0])
    reg[:] = branco * (1 - big[..., None]) + preto * big[..., None]
    return out


# ───────────────────────────── telas ─────────────────────────────
def folha_topo(f, aprox):
    """Topo da folha: a primeira linha lisa (sem a textura da parede) com a cor da folha, perto de aprox. A parede
    escurecida tem quase a mesma cor da folha; o que separa é a textura."""
    cor = np.median(f[1100:1110, 100:476].reshape(-1, 3), 0)
    for y in range(aprox - 40, aprox + 40):
        ok = True
        for yy in range(y, y + 6):
            row = f[yy, 100:476]
            if row.std(0).max() > 1.6 or np.abs(np.median(row, 0) - cor).max() > 2.5:
                ok = False
                break
        if ok:
            return y, cor
    raise RuntimeError(f"topo da folha não encontrado perto de {aprox}")


def cantos(f, topo, cor, r_max=60):
    """Alfa dos cantos de cima arredondados da folha: em cada linha perto do topo, a folha começa onde a cor dela
    aparece sem a textura da parede (medido no canto esquerdo e espelhado)."""
    al = np.ones((r_max, 576), np.float32)
    for k in range(r_max):
        row = f[topo + k]
        d = np.abs(row - cor).max(1)
        xs = np.nonzero(d > 4)[0]
        xs = xs[xs < 120]
        x_ini = int(xs.max()) + 1 if len(xs) else 0
        if x_ini == 0:
            break
        al[k, :x_ini] = 0
        al[k, 576 - x_ini:] = 0
    return al


def salva(a, path):
    Image.fromarray(np.clip(a + 0.5, 0, 255).astype(np.uint8)).save(path)


def salva_rgba(rgb, al, path):
    a = np.concatenate([np.clip(rgb + 0.5, 0, 255), np.clip(al[..., None] * 255 + 0.5, 0, 255)], 2)
    Image.fromarray(a.astype(np.uint8), "RGBA").save(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--dir", default="prints_zap")
    ap.add_argument("--foto", required=True, help="print do contato (avatar à esquerda)")
    args = ap.parse_args()
    os.makedirs(args.dir, exist_ok=True)
    q = {k: quadro(args.video, t) for k, t in QUADROS.items()}
    foto = np.asarray(Image.open(args.foto).convert("RGB")).astype(np.float32)
    for k in q:
        q[k], info_cab = cabecalho(q[k], foto)
    lit = quadro(args.video, LIT[0])
    ent = q["oi"][ENTRADA[1]:ENTRADA[3]].copy()          # barra de digitação sem o cursor
    for k in ("saudacao",):
        q[k][ENTRADA[1]:ENTRADA[3]] = ent
    s1, info = saudacao(q["saudacao"], q["pix"], lit)
    info.update(info_cab)
    # o balão novo (para chegar animado): o que difere do quadro do "Oi"
    dif = np.abs(s1 - q["oi"]).max(2)
    mb = ni.binary_fill_holes(ni.binary_closing(dif > 10, iterations=3))
    lab, n = ni.label(mb)
    tam = ni.sum(mb, lab, range(1, n + 1))
    mb = lab == (1 + int(np.argmax(tam)))
    ys, xs = np.nonzero(mb)
    bal = (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)
    al = cv2.GaussianBlur(ni.binary_dilation(mb, iterations=1).astype(np.float32), (0, 0), 0.6)
    bx0, by0, bx1, by1 = bal
    salva_rgba(s1[by0:by1, bx0:bx1], al[by0:by1, bx0:bx1], os.path.join(args.dir, "balao.png"))
    # fundo escurecido atrás das folhas
    escuro = s1 * ESCURECE
    telas = {"oi": q["oi"], "saudacao": s1}
    topos = {}
    al_menu = None
    for k, aprox in (("menu", 355), ("menu_sel", 355), ("contrib", 812), ("contrib_doa", 812)):
        f = q[k]
        topo, cor = folha_topo(f, aprox)
        topos[k] = topo
        # cantos: medidos na folha do menu (atrás dela só há parede e avisos) e usados em todas
        if al_menu is None:
            al_menu = cantos(f, topo, cor)
        alf = np.ones((APP[1] - topo, 576), np.float32)
        alf[:al_menu.shape[0]] = al_menu
        alf = cv2.GaussianBlur(alf, (0, 0), 0.5)
        t_ = escuro.copy()
        a3 = alf[..., None]
        t_[topo:APP[1]] = f[topo:APP[1]] * a3 + escuro[topo:APP[1]] * (1 - a3)
        t_[APP[1]:] = f[APP[1]:]
        telas[k] = t_
        # camada da folha (para subir animada): do topo até o fim da área do app, com os cantos vazados
        salva_rgba(f[topo:APP[1]], alf, os.path.join(args.dir, f"folha_{k}.png"))
    pix = troca_qr(q["pix"])
    x0, y0, x1, y1 = LINHA_MIUDA
    pix[y0:y1, x0:x1] = q["oi"][y0:y1, x0:x1]
    telas["pix"] = pix
    for k, a in telas.items():
        salva(a[APP[0]:APP[1]], os.path.join(args.dir, f"tela_{k}.png"))
    info.update(balao=[bal[0], bal[1] - APP[0], bal[2], bal[3] - APP[0]], topos={k: v - APP[0] for k, v in topos.items()},
                app=APP, escurece=ESCURECE, pix=pix_ficticio())
    with open(os.path.join(args.dir, "telas.json"), "w", encoding="utf-8") as fh:
        json.dump(info, fh, ensure_ascii=False, indent=1)
    print(json.dumps(info, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
