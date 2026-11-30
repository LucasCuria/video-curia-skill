#!/usr/bin/env python3
"""Cúria Festa na maquininha: prepara a moldura, os quadros do vídeo do celular e a página da web para
festa_maq_video.py.

- Moldura (Moldura.jpg, 1064x1600, fundo cinza 247 sem alfa): a maquininha é recortada do fundo (a borda suave vem da
  mistura com o cinza) e a tela é vazada; os cantos da tela saem de retas ajustadas às bordas dela (tela.json).
- Vídeo do celular (480x1068, ~17 fps variável): os quadros dos trechos usados são extraídos com o instante de cada um
  (quadros.json). As barras do Android (status em cima e navegação embaixo) saem em festa_maq_comum.plana().
- Dados: o número de série do aparelho vira um fictício montado com os próprios algarismos e letras da linha (a fonte do
  app, Roboto, não está instalada), no Caixa, no Fechar Caixa e nos Relatórios. A paróquia não aparece nas telas usadas.
- Fechar Caixa sem o teclado: a parte de cima vem do quadro com o valor digitado (147,5 s) e a de baixo, onde estava o
  teclado, do quadro de antes de ele abrir (144 s).
- Splash: o logo da tela de login (mediana dos quadros parados do começo), no meio de uma tela limpa.
- Página da web (image.png): a paróquia e a cidade no seletor de evento viram "PARÓQUIA SÃO JOSÉ" e o botão do WhatsApp
  sai.

Uso:
  python festa_maq_telas.py --video "WhatsApp Video ....mp4" --moldura Moldura.jpg --web image.png --dir prints_festa_maq
"""
import argparse
import json
import os
import shutil
import subprocess

import cairo
import cv2
import numpy as np
from PIL import Image
from scipy import ndimage as ni

from festa_maq_comum import FW, FH, SRC_W, SRC_H, plana

FUNDO = 247
# trechos do vídeo do celular que entram no vídeo (s)
TRECHOS = [(0.0, 2.6), (44.0, 54.3), (65.8, 77.6), (105.9, 110.1), (117.9, 120.4), (129.0, 130.0),
           (143.7, 148.0)]
SERIAL = "2639731ce979bbb3"
NOVO = "9c71e2b63eb19c72"     # fictício, só com os caracteres que existem no serial original


# ───────────────────────────── moldura ─────────────────────────────
def le_moldura(path):
    im = np.asarray(Image.open(path).convert("RGB")).astype(np.float32)
    d = np.abs(im - FUNDO).max(2)
    sil = d > 10
    lab, n = ni.label(sil)
    tam = ni.sum(sil, lab, range(1, n + 1))
    sil = ni.binary_fill_holes(lab == int(np.argmax(tam)) + 1)
    # tela: a região clara cercada pela borda preta
    lum = im.mean(2)
    escuro = lum < 70
    lab, n = ni.label(escuro)
    tam = ni.sum(escuro, lab, range(1, n + 1))
    borda = lab == int(np.argmax(tam)) + 1
    dentro = ni.binary_fill_holes(borda) & ~borda
    lab, _ = ni.label(dentro)
    tela = ni.binary_fill_holes(lab == lab[800, 600])
    return im, sil, tela


def cantos(tela):
    ys = np.arange(270, 1250, 4)
    xl = [np.nonzero(tela[y])[0].min() for y in ys]
    xr = [np.nonzero(tela[y])[0].max() + 1 for y in ys]
    esq, dir_ = np.polyfit(ys, xl, 1), np.polyfit(ys, xr, 1)
    xs_t = np.array(list(range(280, 424, 4)) + list(range(572, 732, 4)))
    yt = [np.nonzero(tela[:, x])[0].min() for x in xs_t]
    xs_b = np.arange(440, 864, 4)
    yb = [np.nonzero(tela[:, x])[0].max() + 1 for x in xs_b]
    top, bot = np.polyfit(xs_t, yt, 1), np.polyfit(xs_b, yb, 1)
    res = dict(esq=float(np.abs(np.polyval(esq, ys) - xl).max()), dir=float(np.abs(np.polyval(dir_, ys) - xr).max()),
               top=float(np.abs(np.polyval(top, xs_t) - yt).max()), bot=float(np.abs(np.polyval(bot, xs_b) - yb).max()))
    print("resíduo máximo das retas (px):", {k: round(v, 2) for k, v in res.items()})

    def inter(xline, yline):
        a, b = xline
        c, d = yline
        y = (c * b + d) / (1 - a * c)
        return [float(a * y + b), float(y)]

    return [inter(esq, top), inter(dir_, top), inter(dir_, bot), inter(esq, bot)]


def corpo(im, sil, tela):
    """RGBA da maquininha: alfa da mistura com o fundo na borda (cor da borda = a do pixel de dentro mais próximo) e a
    tela vazada com borda suave."""
    B = np.full(3, FUNDO, np.float32)
    nucleo = ni.binary_erosion(sil, iterations=3)
    _, (iy, ix) = ni.distance_transform_edt(~nucleo, return_indices=True)
    F = im[iy, ix]
    num = ((im - B) * (F - B)).sum(2)
    den = ((F - B) ** 2).sum(2)
    a = np.where(den > 400, np.clip(num / np.maximum(den, 1e-6), 0, 1), (np.abs(im - B).max(2) > 10).astype(np.float32))
    faixa = ni.binary_dilation(sil, iterations=3)
    a = np.where(nucleo, 1.0, np.where(faixa, a, 0.0))
    cor = np.where((a < 1)[..., None], F, im)
    buraco = cv2.GaussianBlur(ni.binary_dilation(tela, iterations=1).astype(np.float32), (0, 0), 0.8)
    a = a * (1 - buraco)
    out = np.zeros(im.shape[:2] + (4,), np.uint8)
    out[..., :3] = np.clip(cor + 0.5, 0, 255).astype(np.uint8)
    out[..., 3] = np.clip(a * 255 + 0.5, 0, 255).astype(np.uint8)
    return out


# ───────────────────────────── quadros do vídeo do celular ─────────────────────────────
def tempos(video):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "frame=best_effort_timestamp_time", "-of", "csv=p=0", video],
                         capture_output=True, text=True, check=True, stdin=subprocess.DEVNULL).stdout
    return [float(x.strip().strip(",")) for x in out.split() if x.strip()]


def extrai(video, pasta):
    """Todos os quadros (na ordem, um por quadro do vídeo, lidos crus pelo pipe) e o instante de cada um; ficam os dos
    trechos usados e, de cada trecho, também o último quadro antes dele: a gravação de tela do Android só gera quadro
    quando a tela muda, então numa tela parada o quadro que está na tela pode ter começado bem antes."""
    ts = tempos(video)
    quero = set()
    for a, b in TRECHOS:
        quero |= {i for i, t in enumerate(ts) if a - 0.2 <= t <= b + 0.2}
        antes = [i for i, t in enumerate(ts) if t < a - 0.2]
        if antes:
            quero.add(antes[-1])
    sz = SRC_W * SRC_H * 3
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-i", video, "-fps_mode", "passthrough", "-f", "rawvideo",
                           "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE, stdin=subprocess.DEVNULL)
    usados = []
    i = 0
    while True:
        d = ff.stdout.read(sz)
        if len(d) < sz:
            break
        t = ts[i]
        if i in quero:
            fr = np.frombuffer(d, np.uint8).reshape(SRC_H, SRC_W, 3)
            Image.fromarray(fr).save(os.path.join(pasta, f"q{i:05d}.png"))
            usados.append({"i": i, "t": round(t, 4), "arq": f"q{i:05d}.png"})
        i += 1
    ff.wait()
    assert i == len(ts), f"{i} quadros lidos e {len(ts)} instantes"
    return ts, usados


def quadro(pasta, usados, t):
    """O quadro que está na tela no instante t (o último que começou até t)."""
    q = max((u for u in usados if u["t"] <= t + 1e-6), key=lambda u: u["t"])
    return np.asarray(Image.open(os.path.join(pasta, q["arq"])).convert("RGB")).copy(), q


# ───────────────────────────── número de série fictício ─────────────────────────────
def segmentos(a, box, thr=90):
    """Colunas com tinta na caixa: [(x0, x1)] de cada letra (fundo claro). Letras coladas (um segmento com quase o
    dobro da largura comum) são separadas na coluna com menos tinta."""
    x0, y0, x1, y1 = box
    crop = a[y0:y1, x0:x1].astype(np.float32)
    bg = np.median(crop.reshape(-1, 3), axis=0)
    perfil = np.abs(crop - bg).sum(2)
    ink = perfil.max(0) > thr
    soma = perfil.sum(0)
    lab, n = ni.label(ink)
    segs = [(int(np.nonzero(lab == i + 1)[0].min()), int(np.nonzero(lab == i + 1)[0].max() + 1)) for i in range(n)]
    if not segs:
        return []
    comum = float(np.median([s1 - s0 for s0, s1 in segs if s1 - s0 > 3] or [8]))
    out = []
    for s0, s1 in segs:
        if s1 - s0 >= 1.6 * comum:
            meio = s0 + int(np.argmin(soma[s0 + 3:s1 - 3])) + 3
            out += [(s0, meio), (meio + 1, s1)]
        else:
            out.append((s0, s1))
    return [(x0 + s0, x0 + s1) for s0, s1 in out]


def troca_serial(a, box, nome):
    """Troca SERIAL por NOVO na linha (caixa box), com as letras do próprio serial, no mesmo passo entre letras.
    Devolve False se a linha não está na tela (quadro de carregamento)."""
    src = a.copy()
    segs = segmentos(a, box)
    if len(segs) < len(SERIAL):
        print(f"  {nome}: linha do serial não está na tela ({len(segs)} letras)")
        return False
    ss = segs[-len(SERIAL):]
    larg = [s1 - s0 for s0, s1 in ss]
    # confere: letras iguais têm a mesma largura
    for ch in set(SERIAL):
        ws = {larg[k] for k, c in enumerate(SERIAL) if c == ch}
        assert max(ws) - min(ws) <= 2, f"{nome}: larguras diferentes para '{ch}': {ws} ({ss})"
    gaps = [b[0] - s[1] for s, b in zip(ss, ss[1:])]
    g = int(round(np.median(gaps)))
    glifo = {}
    for k, ch in enumerate(SERIAL):
        glifo.setdefault(ch, ss[k])
    x0, y0, x1, y1 = box
    xa = ss[0][0] - 1
    fundo = np.median(src[y0:y1, xa:x1].reshape(-1, 3), axis=0).astype(np.uint8)
    a[y0:y1, xa:x1] = fundo
    x = ss[0][0]
    for ch in NOVO:
        s0, s1 = glifo[ch]
        s0, s1 = s0 - 1, s1 + 1
        w = s1 - s0
        reg = a[y0:y1, x - 1:x - 1 + w]
        reg[:] = np.minimum(reg, src[y0:y1, s0:s1])
        x += w - 2 + g
    print(f"  {nome}: serial trocado ({len(segs)} letras na linha, passo {g} px)")
    return True


# ───────────────────────────── splash ─────────────────────────────
def splash(pasta, usados):
    fr = [np.asarray(Image.open(os.path.join(pasta, u["arq"])).convert("RGB")) for u in usados if u["t"] <= 2.0]
    med = np.median(np.stack(fr, 0), axis=0).astype(np.uint8)
    p = plana(med)
    fundo = np.median(p[300:330, 50:150].reshape(-1, 3), axis=0)
    dif = np.abs(p.astype(np.float32) - fundo).max(2) > 18
    linhas = np.nonzero(dif[60:700].any(1))[0] + 60
    # o bloco do logo (o logo e a linha "aplicativo para festas paroquiais"): o 1º grupo de linhas com tinta
    blocos = np.split(linhas, np.nonzero(np.diff(linhas) > 25)[0] + 1)
    b = blocos[0]
    y0, y1 = int(b[0]) - 14, int(b[-1]) + 14
    cols = np.nonzero(dif[y0:y1].any(0))[0]
    print(f"  splash: logo nas linhas {y0}-{y1}, colunas {cols.min()}-{cols.max()}")
    out = np.empty_like(p)
    out[:] = fundo.astype(np.uint8)
    h = y1 - y0
    yy = int(FH * 0.44 - h / 2)
    out[yy:yy + h] = p[y0:y1]
    return out, med


# ───────────────────────────── página da web ─────────────────────────────
def pagina_web(path):
    a = np.asarray(Image.open(path).convert("RGB")).copy()
    h, w, _ = a.shape
    # seletor de evento: o texto vai até "Centro)"; o fundo é o branco da caixa
    x0, y0, x1, y1 = 556, 282, 1300, 309
    crop = a[y0:y1, x0:x1].astype(np.float32)
    tinta = (crop.mean(2) < 160)
    cols = np.nonzero(tinta.any(0))[0]
    rows = np.nonzero(tinta.any(1))[0]
    tx0, tx1 = x0 + cols.min(), x0 + cols.max() + 1
    ty0, ty1 = y0 + rows.min(), y0 + rows.max() + 1
    cor = crop[tinta].min(0)
    print(f"  web: texto do seletor em x {tx0}-{tx1}, y {ty0}-{ty1}, cor {cor}")
    # altura do "E" (maiúscula) do começo do texto, para casar o tamanho da fonte
    e_cols = np.nonzero(tinta[:, cols.min():cols.min() + 9].any(1))[0]
    cap = e_cols.max() - e_cols.min() + 1
    branco = np.median(a[y0:y1, tx1 + 5:tx1 + 40].reshape(-1, 3), axis=0)
    a[ty0 - 3:ty1 + 4, tx0 - 2:tx1 + 3] = branco.astype(np.uint8)
    s = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h)
    v = np.ndarray((h, s.get_stride() // 4, 4), np.uint8, s.get_data())
    v[:, :w, 2], v[:, :w, 1], v[:, :w, 0] = a[..., 0], a[..., 1], a[..., 2]
    s.mark_dirty()
    c = cairo.Context(s)
    c.select_font_face("Segoe UI", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    c.set_font_size(10)
    k = cap / c.text_extents("E").height
    c.set_font_size(10 * k)
    c.set_source_rgb(*(cor / 255))
    c.move_to(tx0 - c.text_extents("E").x_bearing, ty0 + cap)
    c.show_text("Evento teste - 2026 - (PARÓQUIA SÃO JOSÉ)")
    s.flush()
    a = np.stack([v[:, :w, 2], v[:, :w, 1], v[:, :w, 0]], 2).copy()
    # botão do WhatsApp (círculo verde no canto de baixo): sai, refazendo a área com o que está em volta
    verde = (a[..., 1].astype(int) - a[..., 0] > 60) & (a[..., 1].astype(int) - a[..., 2] > 30)
    verde[:, : w - 200] = False
    verde[: h - 200] = False
    lab, n = ni.label(verde)
    if n:
        tam = ni.sum(verde, lab, range(1, n + 1))
        m = lab == int(np.argmax(tam)) + 1
        ys, xs = np.nonzero(m)
        cx, cy = xs.mean(), ys.mean()
        r = max(xs.max() - xs.min(), ys.max() - ys.min()) / 2 + 10
        # o botão cobre o canto de cima à direita do último cartão (Integração); o cartão de cima (Pix) tem o mesmo
        # canto 96 px acima (bordas de cima em y 733 e 829, medidas na coluna x 2400): a área vem de lá
        passo = 829 - 733
        x0, y0 = int(cx - r) - 12, max(int(cy - r) - 4, 818)   # 818: o vão entre os cartões
        assert x0 > 2380 and y0 - passo >= 721, (x0, y0)       # acima de 720 fica o texto "Composição do período"
        a[y0:h, x0:w] = a[y0 - passo:h - passo, x0:w]
        print(f"  web: botão do WhatsApp em ({cx:.0f}, {cy:.0f}), raio {r:.0f}: área x>{x0}, y>{y0} copiada de "
              f"{passo} px acima")
    return a


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--moldura", required=True)
    ap.add_argument("--web", required=True)
    ap.add_argument("--dir", default="prints_festa_maq")
    args = ap.parse_args()
    os.makedirs(args.dir, exist_ok=True)

    im, sil, tela = le_moldura(args.moldura)
    cs = cantos(tela)
    Image.fromarray(corpo(im, sil, tela), "RGBA").save(os.path.join(args.dir, "moldura.png"))
    ys, xs = np.nonzero(sil)
    info = dict(cantos=cs, caixa=[int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1],
                centro=[float((xs.min() + xs.max() + 1) / 2), float((ys.min() + ys.max() + 1) / 2)])
    with open(os.path.join(args.dir, "tela.json"), "w", encoding="utf-8") as f:
        json.dump(info, f, indent=1)
    print("cantos da tela:", [[round(v, 1) for v in p] for p in cs], "| maquininha:", info["caixa"])

    pasta = os.path.join(args.dir, "quadros")
    os.makedirs(pasta, exist_ok=True)
    ts, usados = extrai(args.video, pasta)
    print(f"quadros: {len(ts)} no vídeo, {len(usados)} usados")

    # número de série fictício. Relatórios, antes de rolar: a linha "android curia - ..." fica parada; a troca é feita
    # uma vez na mediana dos quadros (sem o ruído da compressão de cada um, que faria a linha nova tremer) e colada em
    # todos os quadros em que a linha aparece
    box = (80, 224, 345, 247)
    rel = []
    for u in usados:
        if 117.9 <= u["t"] <= 119.27:
            p = os.path.join(pasta, u["arq"])
            a = np.asarray(Image.open(p).convert("RGB")).copy()
            if len(segmentos(a, box)) >= len(SERIAL):
                rel.append((p, a))
    linha = np.median(np.stack([a for _, a in rel], 0), axis=0).astype(np.uint8)
    assert troca_serial(linha, box, f"relatórios (mediana de {len(rel)} quadros)")
    x0, y0, x1, y1 = box
    for p, a in rel:
        a[y0:y1, x0:x1] = linha[y0:y1, x0:x1]
        Image.fromarray(a).save(p)
    print(f"  relatórios: linha trocada em {len(rel)} quadros "
          f"({min(u['t'] for u in usados if os.path.join(pasta, u['arq']) in dict(rel)):.2f}s em diante)")
    caixa, q = quadro(pasta, usados, 129.5)
    troca_serial(caixa, (22, 121, 300, 142), "caixa")
    Image.fromarray(plana(caixa)).save(os.path.join(args.dir, "caixa.png"))
    cima, q1 = quadro(pasta, usados, 147.5)
    baixo, q0 = quadro(pasta, usados, 144.0)
    corte = 600                    # o teclado começa em ~660; acima disso as duas telas são iguais fora o valor digitado
    dif = np.abs(cima[corte:640].astype(int) - baixo[corte:640].astype(int)).max()
    print(f"  fechar caixa: quadros {q1['t']:.2f}s (valor) e {q0['t']:.2f}s (sem teclado); diferença na emenda {dif}")
    fechar = cima.copy()
    fechar[corte:] = baixo[corte:]
    troca_serial(fechar, (14, 506, 340, 530), "fechar caixa")
    Image.fromarray(plana(fechar)).save(os.path.join(args.dir, "fechar.png"))

    sp_, med = splash(pasta, usados)
    Image.fromarray(sp_).save(os.path.join(args.dir, "splash.png"))
    Image.fromarray(pagina_web(args.web)).save(os.path.join(args.dir, "web.png"))
    with open(os.path.join(args.dir, "quadros.json"), "w", encoding="utf-8") as f:
        json.dump({"quadros": usados, "total": len(ts)}, f, indent=0)
    print("ok")


if __name__ == "__main__":
    main()
