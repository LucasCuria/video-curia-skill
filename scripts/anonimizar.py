#!/usr/bin/env python3
"""Troca dados reais das prints por dados fictícios antes de usá-las nos vídeos.

- 39.png (Matrimônio): noivos, noivas, locais e assistentes da tabela viram nomes fictícios, na mesma fonte (Verdana
  ~12,85 px, medida contra a print), alinhados nas linhas de base da coluna de data (que não muda).
- 35.png (LGPD): "Paróquia Teste - Afogados da Ingazeira" vira "Paróquia Teste" (o nome da cidade indicava a diocese).
- 40.png (Catequese): o nome da mãe com cara de nome real ("Maria Cristian Soares Dias") vira um fictício.
- 41.png (Chancelaria): banco, agência e conta da procuração viram dados fictícios.
- 42.png (Patrimonial): não é dado pessoal: a print saiu com o menu Financeiro aberto, quase transparente por cima da
  tela, e com o item "Financeiro" do menu destacado; os dois são removidos (limpar_42).
- 46.png (menu Financeiro): o item "Lançamento Caixa / Conta Corrente" saiu com o realce do mouse; ele volta ao normal
  (limpar_46), para o vídeo realçar só os itens citados.
- 47.png (Cúria Festa, Exportação): a coluna Usuário traz o nome de uma pessoa real em todas as linhas; vira um nome
  fictício (anonymize_47). As outras prints da exportação só entram no vídeo pelo modal, que cobre essa coluna.
- 31.png (painel): o usuário e a paróquia do topo viram "Usuário / SUA PARÓQUIA" (feito em apresentacao_video.py).

Uso (gera prévias ampliadas para conferir):
  python anonimizar.py --imagens prints --dir PASTA
"""
import argparse
import os

import cairo
import numpy as np

VERDANA = 12.85

# linha de base da 2ª linha de cada linha da tabela (fim da tinta de "19:00", que só tem dígitos); a linha 6 aparece
# cortada no fim da print: a base dela vem da distância medida na linha 1 (topo da tinta + 26)
ROW_B2 = [566, 632, 690, 747, 804, 861]
COLS = {"noivo": (399, 590, True), "noiva": (593, 806, True), "local": (960, 1168, False),
        "assist": (1172, 1336, False)}
# (coluna, linha) -> (topo e fim da tinta original, textos novos linha a linha)
CELLS = {
    ("noivo", 0): ((540, 566), ["Rafael Augusto Pereira", "Lima"]),
    ("noivo", 1): ((606, 632), ["Lucas Henrique", "Moreira da Costa"]),
    ("noivo", 2): ((665, 690), ["GUSTAVO RIBEIRO", "MARTINS"]),
    ("noivo", 3): ((721, 747), ["Matheus Oliveira de", "Souza"]),
    ("noivo", 4): ((778, 804), ["Felipe Andrade", "Barbosa"]),
    ("noiva", 0): ((548, 561), ["Maria Eduarda Santos"]),
    ("noiva", 1): ((606, 632), ["Beatriz Almeida de", "Oliveira"]),
    ("noiva", 2): ((665, 692), ["JULIANA PEREIRA", "DIAS"]),
    ("noiva", 3): ((721, 747), ["Camila Rodrigues da", "Silva"]),
    ("noiva", 4): ((786, 796), ["Larissa Gomes Pinto"]),
    ("noiva", 5): ((835, 841), ["Fernanda Castro Lopes", "Ramos"]),
    ("local", 0): ((530, 574), ["PARÓQUIA SÃO JOSÉ", "OPERÁRIO"]),
    ("local", 1): ((606, 632), ["Matriz Nossa Senhora", "Aparecida"]),
    ("local", 2): ((662, 690), ["PARÓQUIA SANTA RITA", "DE CÁSSIA"]),
    ("local", 3): ((721, 747), ["Paróquia São", "Francisco de Assis"]),
    ("local", 4): ((786, 799), ["Capela Santa Luzia"]),
    ("assist", 0): ((532, 574), ["Pe. Antônio Carlos", "de Souza"]),
    ("assist", 1): ((606, 632), ["Pe. Marcos Vinícius", "Ferreira"]),
    ("assist", 3): ((721, 750), ["Pe. João Batista", "Rocha"]),
    ("assist", 4): ((778, 804), ["Padre Paulo", "Roberto Mendes"]),
    ("assist", 5): ((835, 841), ["Pe. Ricardo Nunes", "Alves"]),
}
# retângulo do "Paróquia Teste - Afogados da Ingazeira" (itálico): começa logo abaixo do "AMANDA TESTE", cuja tinta
# vai até y 496, e termina antes do "Teste" de baixo (y 521)
LGPD_LINE = (676, 497, 900, 519)
LGPD_CENTER, LGPD_BASE, LGPD_SIZE = 787.5, 0.0, 10.8  # base ajustada em fit_lgpd()

# células trocadas em 40 e 41 (Verdana preta, alinhada à esquerda; linhas de uma célula a cada 16 px): retângulo
# apagado (entre os separadores da linha da tabela), texto original (para achar tamanho, origem e linha de base),
# texto novo, e faixas de busca da origem x e da linha de base da 1ª linha (perto do fim da tinta)
CELL40 = dict(box=(878, 489, 1160, 511), old=["Maria Cristian Soares Dias"], new=["Maria Aparecida Souza Lima"],
              xs=(881.0, 886.0), bases=(503.0, 506.0))
CELL41 = dict(box=(902, 719, 1196, 757), old=["Banco Sicredi / Agência: 00754 / Conta:", "45126-69"],
              new=["Banco Exemplo / Agência: 0001 / Conta:", "12345-6"], xs=(905.0, 910.0), bases=(733.0, 736.0))

# 42: painel do menu aberto (escurece ~3 níveis, com o texto dos itens "vazado") em x 755-1014, abaixo do cabeçalho
MENU42 = (755, 105, 1015, 851)
MENU42_CONTENT = (238, 351)        # linhas com conteúdo de verdade sob o painel: ícone, número e rótulo de "Lotes"
HDR42 = (42, 105)                  # no cabeçalho azul o painel some, mas o texto de dois itens aparece de leve
TAB42 = (54, 93, 780, 1417)        # linhas da aba RELATÓRIO, fim das colunas dela e eixo do espelho (borda esquerda)
NAV42 = (755, 1, 890, 41)          # item "Financeiro" do menu com o fundo do destaque
NAV_BG, NAV_HL = (61, 88, 150), (37, 55, 97)  # RGB do menu e do destaque
# 47: topo da tinta do nome em cada linha da tabela, início do texto e o nome fictício (Segoe UI 12 é a fonte instalada
# mais parecida com a da tabela: medida contra a print)
NAME47_ROWS = (509, 555, 601, 647, 693, 738, 784, 830, 876, 922)
NAME47_X, NAME47_NEW, NAME47_COLOR = 551, "Marcos Antônio Ribeiro", (52, 52, 52)

# 46: item com realce do mouse (entre os separadores 318 e 357) e o marcador laranja à esquerda dele
HOVER46 = (24, 319, 284, 357)
HOVER46_BG, HOVER46_MARK = (54, 77, 132), (24, 27)


def _view(s):
    return np.ndarray((s.get_height(), s.get_stride() // 4, 4), np.uint8, s.get_data())[:, :s.get_width()]


def load_rgb(path):
    """Print como superfície RGB24 opaca (o PNG pode ter canal alfa)."""
    src = cairo.ImageSurface.create_from_png(path)
    out = cairo.ImageSurface(cairo.FORMAT_RGB24, src.get_width(), src.get_height())
    c = cairo.Context(out)
    c.set_source_rgb(1, 1, 1)
    c.paint()
    c.set_source_surface(src, 0, 0)
    c.paint()
    out.flush()
    return out


def verdana(c, size, bold=False, italic=False):
    c.select_font_face("Verdana", cairo.FONT_SLANT_ITALIC if italic else cairo.FONT_SLANT_NORMAL,
                       cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    c.set_font_size(size)


def check_widths():
    """Cada linha nova tem de caber na coluna (limite = linha mais larga que a própria print mostra nela)."""
    c = cairo.Context(cairo.ImageSurface(cairo.FORMAT_RGB24, 8, 8))
    limit = {"noivo": 186, "noiva": 192, "local": 192, "assist": 156}
    for (col, row), (_, lines) in CELLS.items():
        verdana(c, VERDANA, COLS[col][2])
        for s in lines:
            w = c.text_extents(s).x_advance
            assert w <= limit[col], f"{col} linha {row + 1}: '{s}' tem {w:.0f}px (limite {limit[col]})"


def anonymize_39(surf):
    check_widths()
    c = cairo.Context(surf)
    h = surf.get_height()
    for (col, row), ((y0, y1), lines) in CELLS.items():
        x0, x1, bold = COLS[col]
        c.rectangle(x0, y0 - 3, x1 - x0, min(y1 + 3, h) - (y0 - 3))
        c.set_source_rgb(1, 1, 1)
        c.fill()
        b2 = ROW_B2[row]
        n = len(lines)
        bases = [b2 - 16 * (n - 1 - k) - 8 * (n == 1) for k in range(n)] if n <= 2 else \
            [b2 - 24, b2 - 8, b2 + 8]
        if row == 5:  # linha cortada: só a primeira linha aparece, na mesma altura da data
            bases = [b2 - 16 + 16 * k for k in range(n)]
        verdana(c, VERDANA, bold)
        c.set_source_rgb(0, 0, 0)
        c.save()
        c.rectangle(x0, 0, x1 - x0, h)
        c.clip()
        for s, b in zip(lines, bases):
            c.move_to(x0 + 3, b)
            c.show_text(s)
        c.restore()
        c.new_path()
    surf.flush()


def fit_lgpd(surf):
    """Acha a linha de base e o tamanho do itálico original renderizando o texto e comparando com a print."""
    a = _view(surf)[..., :3].astype(float).mean(2)
    x0, y0, x1, y1 = LGPD_LINE
    cmp0 = 499  # compara abaixo do pé do "AMANDA TESTE" (y 497) e do acento
    ref = a[cmp0:y1, x0:x1]
    best = None
    for size in (10.6, 10.8, 11.0):
        for base in np.arange(510.0, 515.01, 0.25):
            for dx in np.arange(-1.5, 1.51, 0.5):
                t = cairo.ImageSurface(cairo.FORMAT_RGB24, x1 - x0, y1 - y0)
                cc = cairo.Context(t)
                cc.set_source_rgb(1, 1, 1)
                cc.paint()
                verdana(cc, size, italic=True)
                s = "Paróquia Teste - Afogados da Ingazeira"
                w = cc.text_extents(s).x_advance
                cc.set_source_rgb(0, 0, 0)
                cc.move_to(LGPD_CENTER - w / 2 - x0 + dx, base - y0)
                cc.show_text(s)
                t.flush()
                g = _view(t)[..., :3].astype(float).mean(2)[cmp0 - y0:]
                err = np.abs(g - ref).mean()
                if best is None or err < best[0]:
                    best = (err, size, base, dx)
    return best


def anonymize_35(surf):
    global LGPD_BASE, LGPD_SIZE
    err, LGPD_SIZE, LGPD_BASE, dx = fit_lgpd(surf)
    c = cairo.Context(surf)
    r = LGPD_LINE
    c.rectangle(r[0], r[1], r[2] - r[0], r[3] - r[1])
    c.set_source_rgb(1, 1, 1)
    c.fill()
    verdana(c, LGPD_SIZE, italic=True)
    s = "Paróquia Teste"
    w = c.text_extents(s).x_advance
    c.set_source_rgb(0, 0, 0)
    c.move_to(LGPD_CENTER - w / 2 + dx, LGPD_BASE)
    c.show_text(s)
    c.new_path()
    surf.flush()
    return err


def _render_cell(lines, size, ox, base, w, h):
    t = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h)
    cc = cairo.Context(t)
    cc.set_source_rgb(1, 1, 1)
    cc.paint()
    verdana(cc, size)
    cc.set_source_rgb(0, 0, 0)
    for k, s in enumerate(lines):
        cc.move_to(ox, base + 16 * k)
        cc.show_text(s)
    t.flush()
    return _view(t)[..., :3].astype(float).mean(2)


def fit_cell(surf, cell):
    """Tamanho, origem x e linha de base que reproduzem o texto original da célula (menor diferença média)."""
    a = _view(surf)[..., :3].astype(float).mean(2)
    x0, y0, x1, y1 = cell["box"]
    ref = a[y0:y1, x0:x1]
    best = None
    for size in (12.85, 12.95, 13.0, 13.05, 13.1):  # o ajuste fino dá 13,0 nas duas prints
        for base in np.arange(cell["bases"][0], cell["bases"][1] + 0.01, 0.25):
            for ox in np.arange(cell["xs"][0], cell["xs"][1] + 0.01, 0.25):
                err = np.abs(_render_cell(cell["old"], size, ox - x0, base - y0, x1 - x0, y1 - y0) - ref).mean()
                if best is None or err < best[0]:
                    best = (err, size, ox, base)
    return best


def replace_cell(surf, cell):
    err, size, ox, base = fit_cell(surf, cell)
    c = cairo.Context(surf)
    verdana(c, size)
    x0, y0, x1, y1 = cell["box"]
    for s in cell["new"]:
        w = c.text_extents(s).x_advance
        assert ox + w <= x1, f"'{s}' não cabe na célula ({ox + w:.0f} > {x1})"
    c.rectangle(x0, y0, x1 - x0, y1 - y0)
    c.set_source_rgb(1, 1, 1)
    c.fill()
    c.set_source_rgb(0, 0, 0)
    for k, s in enumerate(cell["new"]):
        c.move_to(ox, base + 16 * k)
        c.show_text(s)
    c.new_path()
    surf.flush()
    return err, size, ox, base


def anonymize_40(surf):
    return replace_cell(surf, CELL40)


def anonymize_41(surf):
    return replace_cell(surf, CELL41)


def limpar_42(surf):
    """Tira o painel do menu aberto e o destaque do item "Financeiro" da print do Patrimonial."""
    surf.flush()
    v = _view(surf)
    px = v[..., :3].astype(int)  # BGR
    x0, y0, x1, y1 = MENU42
    y1 = min(y1, surf.get_height())
    # quanto o painel escurece cada coluna: mediana em linhas brancas do cartão de baixo (só o texto dos itens escapa)
    d = np.median(255 - px[460:y1, x0:x1], axis=0)
    for y in range(y0, y1):
        # linha lisa (fundo, interior de cartão, borda ou sombra): fica igual a um dos lados de fora do painel, se ele
        # for uniforme (a direita, longe dos cantos arredondados do cartão de "Lotes", é conferida primeiro)
        sides = [px[y, x1 + 1:x1 + 20], px[y, x0 - 20:x0 - 1]]
        flat = [s for s in sides if np.ptp(s, axis=0).max() <= 2]
        if MENU42_CONTENT[0] <= y < MENU42_CONTENT[1] or not flat:
            # há conteúdo sob o painel: devolve o que ele escureceu (no branco, o texto vazado some no corte em 255)
            px[y, x0:x1] = np.minimum(px[y, x0:x1] + d, 255)
        else:
            px[y, x0:x1] = np.round(np.median(flat[0], axis=0))
    # no fundo azul-claro do ícone de "Lotes" o texto vazado ainda fica 3 níveis mais claro: troca o que destoa pouco
    # da mediana 5x5 pela mediana (o ícone, o número e o rótulo destoam muito e ficam como estão)
    cy0, cy1 = MENU42_CONTENT
    band = px[cy0 - 2:cy1 + 2, x0 - 2:x1 + 2]
    med = np.median(np.stack([band[i:i + cy1 - cy0, j:j + x1 - x0] for i in range(5) for j in range(5)]), axis=0)
    cur = px[cy0:cy1, x0:x1]
    near = np.abs(cur - med).max(2, keepdims=True) <= 4
    px[cy0:cy1, x0:x1] = np.where(near, np.round(med), cur)
    # cabeçalho: cor da própria linha à direita do painel; na aba RELATÓRIO, a borda direita vem do espelho da esquerda
    for y in range(*HDR42):
        px[y, x0:x1] = np.round(np.median(px[y, x1 + 1:x1 + 20], axis=0))
        if TAB42[0] <= y < TAB42[1]:
            xs = np.arange(x0, TAB42[2])
            px[y, xs] = px[y, TAB42[3] - xs]
    # item do menu: fundo do destaque -> fundo do menu, mantendo texto e ícone brancos
    nx0, ny0, nx1, ny1 = NAV42
    hl, bg = np.array(NAV_HL[::-1]), np.array(NAV_BG[::-1])
    seg = px[ny0:ny1, nx0:nx1]
    px[ny0:ny1, nx0:nx1] = np.round(bg + (seg - hl) * (255 - bg) / (255 - hl))
    v[..., :3] = np.clip(px, 0, 255).astype(np.uint8)
    surf.mark_dirty()


def _remap(seg, hl, bg):
    """Fundo hl -> fundo bg mantendo o branco (texto e ícones) no lugar; seg e as cores em BGR."""
    hl, bg = np.array(hl), np.array(bg)
    return np.round(bg + (seg - hl) * (255 - bg) / (255 - hl))


def ui_text(c, size=12.0):
    """Texto de interface: Segoe UI com suavização em tons de cinza, como o navegador desenha os campos."""
    fo = cairo.FontOptions()
    fo.set_antialias(cairo.ANTIALIAS_GRAY)
    c.set_font_options(fo)
    c.select_font_face("Segoe UI", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    c.set_font_size(size)


def anonymize_47(surf):
    """Troca o nome real da coluna Usuário (todas as linhas) por um nome fictício."""
    c = cairo.Context(surf)
    h = surf.get_height()
    ui_text(c)
    for y0 in NAME47_ROWS:
        c.rectangle(NAME47_X - 3, y0 - 3, 132, min(17, h - (y0 - 3)))
        c.set_source_rgb(1, 1, 1)
        c.fill()
        c.set_source_rgb(*(v / 255 for v in NAME47_COLOR))
        c.move_to(NAME47_X, y0 + 8)
        c.show_text(NAME47_NEW)
    c.new_path()
    surf.flush()


def limpar_46(surf):
    """Tira o realce do mouse do item "Lançamento Caixa / Conta Corrente" no menu Financeiro."""
    surf.flush()
    v = _view(surf)
    px = v[..., :3].astype(int)
    x0, y0, x1, y1 = HOVER46
    px[y0:y1, x0:x1] = _remap(px[y0:y1, x0:x1], HOVER46_BG[::-1], NAV_BG[::-1])
    px[y0:y1, HOVER46_MARK[0]:HOVER46_MARK[1]] = NAV_BG[::-1]
    v[..., :3] = np.clip(px, 0, 255).astype(np.uint8)
    surf.mark_dirty()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--imagens", required=True)
    ap.add_argument("--dir", required=True)
    args = ap.parse_args()
    os.makedirs(args.dir, exist_ok=True)
    s39 = load_rgb(os.path.join(args.imagens, "39.png"))
    orig39 = load_rgb(os.path.join(args.imagens, "39.png"))
    anonymize_39(s39)
    s35 = load_rgb(os.path.join(args.imagens, "35.png"))
    orig35 = load_rgb(os.path.join(args.imagens, "35.png"))
    err = anonymize_35(s35)
    print(f"LGPD: tamanho {LGPD_SIZE}, base {LGPD_BASE}, erro médio do ajuste {err:.2f}")
    novas = {}
    for n, fn in ((40, anonymize_40), (41, anonymize_41), (42, limpar_42)):
        orig, s = load_rgb(os.path.join(args.imagens, f"{n}.png")), load_rgb(os.path.join(args.imagens, f"{n}.png"))
        r = fn(s)
        if r:
            print(f"{n}: erro médio {r[0]:.2f}, tamanho {r[1]}, origem x {r[2]}, base {r[3]}")
        novas[n] = (orig, s)
        s.write_to_png(os.path.join(args.dir, f"{n}_anon.png"))
    # prévias: original em cima, anonimizado embaixo
    for name, (a, b, r, k) in {"39": (orig39, s39, (250, 470, 1660, 841), 1.3),
                              "35": (orig35, s35, (620, 470, 960, 540), 3.0),
                              "40": (*novas[40], (850, 470, 1200, 530), 3.0),
                              "41": (*novas[41], (880, 700, 1220, 770), 3.0),
                              "42": (*novas[42], (690, 0, 1100, 500), 1.6)}.items():
        x0, y0, x1, y1 = r
        w, h = int((x1 - x0) * k), int((y1 - y0) * k)
        o = cairo.ImageSurface(cairo.FORMAT_RGB24, w, 2 * h + 10)
        c = cairo.Context(o)
        c.set_source_rgb(0.8, 0, 0.4)
        c.paint()
        for i, s in enumerate((a, b)):
            c.save()
            c.translate(0, i * (h + 10))
            c.scale(k, k)
            c.set_source_surface(s, -x0, -y0)
            c.rectangle(0, 0, x1 - x0, y1 - y0)
            c.fill()
            c.restore()
        o.write_to_png(os.path.join(args.dir, f"anon_{name}.png"))
    s39.write_to_png(os.path.join(args.dir, "39_anon.png"))
    s35.write_to_png(os.path.join(args.dir, "35_anon.png"))


if __name__ == "__main__":
    main()
