#!/usr/bin/env python3
"""Cúria Eventos: peças desenhadas em vetor para eventos_video.py (tudo com dados fictícios).

- `arte`: ilustração original do acampamento (céu do entardecer, lua, montanhas, pinheiros, barraca acesa e fogueira),
  usada como foto do evento (o usuário pediu para manter o tema acampamento e anonimizar a arte real).
- Telas do celular (800 px de largura, como a tela plana do iPhone dos vídeos): página pública no modelo "Convite",
  formulário de inscrição (vazio e preenchido), pagamento (só PIX, "Aprovação instantânea"), QR do Pix e a confirmação
  ("Inscrição Confirmada!", ingresso com QR Code, produtos da festa, "Apresente na entrada"). Desenhadas a partir das
  prints 11, 12 e 13 do sistema, com os dados trocados.
- Ficha de inscrição em PDF, modal "QR Code da página pública", prévias do editor (modelos "Elegante" e "Convite",
  celular), resultado do Validador ("Check-in realizado") e os números do painel.
- QR Codes fictícios (`cv2.QRCodeEncoder`, domínio de exemplo), conferidos com `cv2.QRCodeDetector` ao gerar.

Dados de exemplo: Acampamento Jovem 2027, Paróquia São Judas Tadeu, Ana Beatriz Souza, ana.souza@exemplo.com,
(00) 98765-4321, CPF 123.456.789-00, inscrição EVJ7K2Q9, R$ 150,00 + camiseta R$ 35,00 = R$ 185,00, Sítio Bom Pastor.
"""
import math

import cairo
import cv2
import numpy as np

from curia_video import PI, TAU, rrect, lerp, clamp, shadow

UI, SERIF, MONO = "Segoe UI", "Georgia", "Consolas"
APP_Y = 72                      # barra de status do iPhone (desenhada no vídeo) por cima das telas
FW, FH = 800, 1740


def hx(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


C = {k: hx(v) for k, v in dict(
    ink="#111827", txt="#374151", gray="#6B7280", gray2="#9CA3AF", line="#E5E7EB", line2="#E3E6EB", bg="#F6F7F9",
    bg2="#F8FAFC", white="#FFFFFF", avbg="#EEF2FA", chipbg="#F3F4F6",
    green="#10B981", green2="#059669", green3="#047857", mint="#F0FDF9", mint2="#D1FAE5", mint3="#A7F3D0",
    olive="#3B4B27", olive2="#2C3D1C", olive3="#1E2B12", oliveg="#5E6B4E", cream="#FAF7EE", cream2="#D9CFB8",
    gold="#B08D57", gold2="#8C6B3C",
    purple="#7C3AED", purple2="#A855F7", purple3="#C084FC", lilac="#F3E8FF", elbg="#F3F5F7",
    amber="#D97706", amber_bg="#FFF7E6", amber_bd="#F8D9A6",
    org_tx="#C2410C", org_bg="#FFF7ED", org_hd="#FFEEDB", org_bd="#FDD7AA", org_dash="#F5B779",
    lbl="#5B74A6", navy="#405B96", navy2="#233C81", navy3="#1B2F66", blue="#2563EB", blue_bg="#EFF6FF",
    green_ui="#16A34A", green_bg="#ECFDF3",
).items()}

TAGLINE = "Quatro dias de fé, amizade e natureza."
EVENTO = "Acampamento Jovem 2027"
PAROQUIA = "Paróquia São Judas Tadeu"
NOME = "Ana Beatriz Souza"
EMAIL = "ana.souza@exemplo.com"
FONE = "(00) 98765-4321"
CPF = "123.456.789-00"
CODIGO = "EVJ7K2Q9"
QR_TEXTOS = dict(
    pag="https://exemplo.com.br/e/acampamento-jovem-2027",
    pix="https://exemplo.com.br/pix/EVJ7K2Q9",
    ing="https://exemplo.com.br/ingresso/EVJ7K2Q9-4F2A-9C1D",
    tkt="https://exemplo.com.br/ticket/EVJ7K2Q9-1",
)


def mix(a, b, k):
    return tuple(lerp(x, y, k) for x, y in zip(a, b))


# ───────────────────────────── texto e formas ─────────────────────────────
def fnt(c, size, bold=False, fam=UI):
    c.select_font_face(fam, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    c.set_font_size(size)


def larg(c, s, track=0.0):
    if not s:
        return 0.0
    if track:
        return sum(c.text_extents(ch).x_advance for ch in s) + track * (len(s) - 1)
    return c.text_extents(s).x_advance


def tx(c, s, x, y, cor_, size, bold=False, align="l", a=1.0, fam=UI, track=0.0, maxw=None):
    """Escreve s com a linha de base em y; devolve a largura. maxw: encolhe a fonte para caber."""
    if not s or a <= 0:
        return 0.0
    fnt(c, size, bold, fam)
    w = larg(c, s, track)
    if maxw and w > maxw:
        size *= maxw / w
        fnt(c, size, bold, fam)
        w = larg(c, s, track)
    if align == "c":
        x -= w / 2
    elif align == "r":
        x -= w
    c.set_source_rgba(*cor_, a)
    if track:
        for ch in s:
            c.move_to(x, y)
            c.show_text(ch)
            x += c.text_extents(ch).x_advance + track
    else:
        c.move_to(x, y)
        c.show_text(s)
    c.new_path()
    return w


def cor(c, k, a=1.0):
    c.set_source_rgba(*(C[k] if isinstance(k, str) else k), a)


def caixa(c, x, y, w, h, r, fill=None, borda=None, lw=2.0, a=1.0):
    rrect(c, x, y, w, h, r)
    if fill is not None:
        cor(c, fill, a)
        if borda is not None:
            c.fill_preserve()
        else:
            c.fill()
    if borda is not None:
        cor(c, borda, a)
        c.set_line_width(lw)
        c.stroke()


def topo_arred(c, x, y, w, h, r):
    """Retângulo com só os cantos de cima arredondados."""
    c.new_sub_path()
    c.move_to(x, y + h)
    c.line_to(x, y + r)
    c.arc(x + r, y + r, r, PI, 1.5 * PI)
    c.arc(x + w - r, y + r, r, 1.5 * PI, 0)
    c.line_to(x + w, y + h)
    c.close_path()


def tracejado(c, x0, x1, y, k="line", lw=2.5, dash=(10, 9), a=1.0):
    c.move_to(x0, y)
    c.line_to(x1, y)
    c.set_dash(list(dash))
    cor(c, k, a)
    c.set_line_width(lw)
    c.stroke()
    c.set_dash([])


def ic(c, nome, x, y, s, k, a=1.0, lw=2.0):
    """Ícones de traço num quadro de 24 unidades, centrados em (x, y), com s px de lado."""
    c.save()
    c.translate(x, y)
    c.scale(s / 24, s / 24)
    cor(c, k, a)
    c.set_line_width(lw)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)

    def L(*pts):
        c.move_to(*pts[0])
        for p in pts[1:]:
            c.line_to(*p)
        c.stroke()

    if nome == "cal":
        rrect(c, -9, -7, 18, 17, 3)
        c.stroke()
        L((-9, -2), (9, -2))
        L((-4.5, -10), (-4.5, -5))
        L((4.5, -10), (4.5, -5))
    elif nome == "clock":
        c.arc(0, 0, 9.5, 0, TAU)
        c.stroke()
        L((0, -5), (0, 0), (4, 3))
    elif nome == "pin":
        c.move_to(0, 10)
        c.curve_to(-3, 5, -8, 0, -8, -3)
        c.arc(0, -3, 8, PI, 0)
        c.curve_to(8, 0, 3, 5, 0, 10)
        c.close_path()
        c.stroke()
        c.arc(0, -3, 3, 0, TAU)
        c.stroke()
    elif nome == "user":
        c.arc(0, -4, 4.5, 0, TAU)
        c.stroke()
        c.arc(0, 11, 8.5, PI * 1.12, PI * 1.88)
        c.stroke()
    elif nome == "people":
        c.arc(-3.5, -4, 3.6, 0, TAU)
        c.stroke()
        c.arc(-3.5, 9, 7, PI * 1.12, PI * 1.88)
        c.stroke()
        c.arc(5, -3, 3, 0, TAU)
        c.stroke()
        c.arc(6, 8.5, 5.5, PI * 1.2, PI * 1.85)
        c.stroke()
    elif nome == "mail":
        rrect(c, -10, -7, 20, 14, 2.5)
        c.stroke()
        L((-9, -5.5), (0, 1.5), (9, -5.5))
    elif nome == "phone":
        rrect(c, -6, -10, 12, 20, 2.5)
        c.stroke()
        L((-1.5, 7), (1.5, 7))
    elif nome == "check":
        L((-6.5, 0.5), (-2, 5), (7, -5))
    elif nome == "chev_l":
        L((4, -8), (-4, 0), (4, 8))
    elif nome == "chev_r":
        L((-4, -8), (4, 0), (-4, 8))
    elif nome == "chev_d":
        L((-7, -3.5), (0, 3.5), (7, -3.5))
    elif nome == "pix":                      # dois losangos, como no botão do sistema
        for dx in (-5.2, 5.2):
            c.move_to(dx, -5)
            c.line_to(dx + 5, 0)
            c.line_to(dx, 5)
            c.line_to(dx - 5, 0)
            c.close_path()
            c.fill()
    elif nome == "card":
        rrect(c, -10, -7, 20, 14, 2.5)
        c.stroke()
        L((-10, -2.5), (10, -2.5))
        L((-6, 3), (-2, 3))
    elif nome == "shield":
        c.move_to(0, -10)
        c.line_to(8, -7)
        c.line_to(8, 0)
        c.curve_to(8, 5, 4, 8.5, 0, 10)
        c.curve_to(-4, 8.5, -8, 5, -8, 0)
        c.line_to(-8, -7)
        c.close_path()
        c.stroke()
        L((-3.5, 0), (-1, 2.5), (4, -2.5))
    elif nome == "lock":
        rrect(c, -7, -2, 14, 11, 2.5)
        c.stroke()
        c.arc(0, -2, 4.5, PI, TAU)
        c.stroke()
    elif nome == "bag":
        rrect(c, -8, -4, 16, 13, 2)
        c.stroke()
        c.arc(0, -4, 4, PI, TAU)
        c.stroke()
    elif nome == "qr":
        for qx, qy in ((-9, -9), (2, -9), (-9, 2)):
            rrect(c, qx, qy, 7, 7, 1.5)
            c.stroke()
        for qx, qy in ((3.5, 3.5), (7.5, 7.5), (7.5, 3.5), (3.5, 7.5)):
            c.rectangle(qx - 1.3, qy - 1.3, 2.6, 2.6)
            c.fill()
    elif nome == "copy":
        rrect(c, -4, -4, 12, 12, 2)
        c.stroke()
        L((-8, 4), (-8, -8), (4, -8))
    elif nome == "download":
        L((0, -9), (0, 4))
        L((-5, -1), (0, 4), (5, -1))
        L((-9, 6), (-9, 9), (9, 9), (9, 6))
    elif nome == "arrow_r":
        L((-8, 0), (8, 0))
        L((3, -5), (8, 0), (3, 5))
    elif nome == "arrow_l":
        L((8, 0), (-8, 0))
        L((-3, -5), (-8, 0), (-3, 5))
    elif nome == "camera":
        rrect(c, -10, -6, 20, 15, 3)
        c.stroke()
        L((-4, -6), (-2.5, -9), (2.5, -9), (4, -6))
        c.arc(0, 1.5, 4, 0, TAU)
        c.stroke()
    elif nome == "doc":
        L((3, -10), (-7, -10), (-7, 10), (7, 10), (7, -6), (3, -10), (3, -6), (7, -6))
        L((-3.5, 0), (3.5, 0))
        L((-3.5, 4.5), (3.5, 4.5))
    elif nome == "close":
        L((-6, -6), (6, 6))
        L((6, -6), (-6, 6))
    elif nome == "globe":
        c.arc(0, 0, 9.5, 0, TAU)
        c.stroke()
        c.save()
        c.scale(0.45, 1)
        c.arc(0, 0, 9.5, 0, TAU)
        c.restore()
        c.stroke()
        L((-9.5, 0), (9.5, 0))
    elif nome == "image":
        rrect(c, -10, -8, 20, 16, 3)
        c.stroke()
        c.arc(-4, -3, 2, 0, TAU)
        c.fill()
        L((-9, 6), (-3, 0), (2, 4), (5, 1), (9, 5))
    elif nome == "text":
        L((-8, -7), (8, -7))
        L((0, -7), (0, 8))
        L((-3, 8), (3, 8))
    elif nome == "layout":
        rrect(c, -10, -8, 20, 16, 2.5)
        c.stroke()
        L((-10, -3), (10, -3))
        L((-2, -3), (-2, 8))
    elif nome == "palette":
        c.move_to(0, -10)
        c.curve_to(6, -10, 10, -6, 10, -1)
        c.curve_to(10, 4, 6, 4, 4, 4)
        c.curve_to(1, 4, 1, 8, 2, 9)
        c.curve_to(1, 10, 0, 10, 0, 10)
        c.curve_to(-6, 10, -10, 6, -10, 0)
        c.curve_to(-10, -6, -6, -10, 0, -10)
        c.close_path()
        c.stroke()
        for px, py in ((-5, -2), (-2, -6), (3, -6)):
            c.arc(px, py, 1.6, 0, TAU)
            c.fill()
    elif nome == "ticket":
        c.move_to(-10, -7)
        c.line_to(10, -7)
        c.line_to(10, -2.5)
        c.arc_negative(10, 0, 2.5, -PI / 2, PI / 2)
        c.line_to(10, 7)
        c.line_to(-10, 7)
        c.line_to(-10, 2.5)
        c.arc_negative(-10, 0, 2.5, PI / 2, -PI / 2)
        c.close_path()
        c.stroke()
        c.set_dash([2, 2.4])
        L((-3, -5), (-3, 5))
        c.set_dash([])
    elif nome == "desktop":
        rrect(c, -10, -8, 20, 13, 2)
        c.stroke()
        L((-4, 9), (4, 9))
        L((0, 5), (0, 9))
    elif nome == "mobile":
        rrect(c, -6, -10, 12, 20, 2.5)
        c.stroke()
    elif nome == "church":
        L((-8, 9), (-8, -1), (0, -7), (8, -1), (8, 9), (-8, 9))
        L((0, -7), (0, -12))
        L((-2.4, -10), (2.4, -10))
        L((-2.5, 9), (-2.5, 4), (2.5, 4), (2.5, 9))
    elif nome == "sync":
        c.arc(0, 0, 8, PI * 1.1, PI * 1.9)
        c.stroke()
        L((5, -9), (7.6, -2.6), (1.4, -1.6))
        c.arc(0, 0, 8, PI * 0.1, PI * 0.9)
        c.stroke()
        L((-5, 9), (-7.6, 2.6), (-1.4, 1.6))
    c.restore()


# ───────────────────────────── superfícies ─────────────────────────────
def nova(w, h):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, int(w), int(h))
    return s, cairo.Context(s)


def para_np(s):
    s.flush()
    h, w = s.get_height(), s.get_width()
    v = np.ndarray((h, s.get_stride() // 4, 4), np.uint8, s.get_data())[:, :w]
    return v.copy()


def de_np(a):
    h, w = a.shape[:2]
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    v = np.ndarray((h, s.get_stride() // 4, 4), np.uint8, s.get_data())
    v[:, :w] = a
    s.mark_dirty()
    return s


def poe(c, surf, x, y, w, h, a=1.0, fx=0.5, fy=0.5, zoom=1.0):
    """Pinta surf cobrindo o retângulo (como object-fit: cover), cortado nele."""
    if a <= 0:
        return
    sw, sh = surf.get_width(), surf.get_height()
    k = max(w / sw, h / sh) * zoom
    c.save()
    c.rectangle(x, y, w, h)
    c.clip()
    c.translate(x + (w - sw * k) * fx, y + (h - sh * k) * fy)
    c.scale(k, k)
    c.set_source_surface(surf, 0, 0)
    c.get_source().set_filter(cairo.FILTER_GOOD)
    c.paint_with_alpha(a)
    c.restore()


# ───────────────────────────── QR Codes fictícios ─────────────────────────────
def qr(texto):
    """Matriz do QR (sem a margem) como máscara A8 (255 = módulo preto), conferida com o leitor do OpenCV."""
    m = cv2.QRCodeEncoder.create().encode(texto)
    ys, xs = np.where(m == 0)
    m = m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    n = m.shape[0]
    big = cv2.resize(m, (n * 8, n * 8), interpolation=cv2.INTER_NEAREST)
    big = cv2.copyMakeBorder(big, 40, 40, 40, 40, cv2.BORDER_CONSTANT, value=255)
    val, _, _ = cv2.QRCodeDetector().detectAndDecode(big)
    assert val == texto, f"o QR fictício não foi lido: {texto!r} -> {val!r}"
    s = cairo.ImageSurface(cairo.FORMAT_A8, n, n)
    v = np.ndarray((n, s.get_stride()), np.uint8, s.get_data())
    v[:, :n] = np.where(m == 0, 255, 0).astype(np.uint8)
    s.mark_dirty()
    return s, n


def desenha_qr(c, q, x, y, lado, k=(0.0, 0.0, 0.0), a=1.0):
    s, n = q
    c.save()
    c.translate(x, y)
    c.scale(lado / n, lado / n)
    c.set_source_rgba(*(C[k] if isinstance(k, str) else k), a)
    pat = cairo.SurfacePattern(s)
    pat.set_filter(cairo.FILTER_NEAREST)
    c.mask(pat)
    c.restore()


# ───────────────────────────── arte do acampamento ─────────────────────────────
def _poli(c, pts, k, a=1.0):
    c.move_to(*pts[0])
    for p in pts[1:]:
        c.line_to(*p)
    c.close_path()
    cor(c, k if not isinstance(k, str) or k in C else hx(k), a)
    c.fill()


def _pinheiro(c, x, base, alt, lg, k):
    c.rectangle(x - lg * 0.05, base - alt * 0.12, lg * 0.1, alt * 0.14)
    cor(c, k)
    c.fill()
    for i in range(4):
        yb = base - alt * 0.08 - alt * 0.22 * i
        hw = lg / 2 * (1 - 0.2 * i)
        top = yb - alt * 0.36
        c.move_to(x - hw, yb)
        c.curve_to(x - hw * 0.5, yb - alt * 0.04, x - hw * 0.2, top + alt * 0.12, x, top)
        c.curve_to(x + hw * 0.2, top + alt * 0.12, x + hw * 0.5, yb - alt * 0.04, x + hw, yb)
        c.close_path()
        cor(c, k)
        c.fill()


def _chama(c, x, y, w, h, k):
    c.move_to(x, y - h)
    c.curve_to(x + w * 0.95, y - h * 0.42, x + w * 0.75, y, x, y)
    c.curve_to(x - w * 0.75, y, x - w * 0.95, y - h * 0.42, x, y - h)
    c.close_path()
    cor(c, hx(k))
    c.fill()


def arte(c, seed=7):
    """Ilustração do acampamento em 1600x900 (original, em vetor)."""
    g = cairo.LinearGradient(0, 0, 0, 900)
    for k, h_ in ((0, "#15214A"), (0.36, "#3C2F6E"), (0.6, "#A64E7C"), (0.76, "#EE8549"), (0.9, "#FFC47C")):
        g.add_color_stop_rgb(k, *hx(h_))
    c.rectangle(0, 0, 1600, 900)
    c.set_source(g)
    c.fill()
    rng = np.random.default_rng(seed)
    for _ in range(80):
        x, y = rng.uniform(0, 1600), rng.uniform(0, 400)
        r = rng.uniform(1.0, 2.8)
        a = rng.uniform(0.35, 0.95) * (1 - y / 560)
        c.arc(x, y, r, 0, TAU)
        c.set_source_rgba(1, 1, 1, a)
        c.fill()
    gm = cairo.RadialGradient(1290, 165, 30, 1290, 165, 190)
    gm.add_color_stop_rgba(0, 1, 0.95, 0.82, 0.22)
    gm.add_color_stop_rgba(1, 1, 0.95, 0.82, 0)
    c.set_source(gm)
    c.paint()
    c.push_group()
    c.arc(1290, 165, 48, 0, TAU)
    c.set_source_rgb(*hx("#FFF4D6"))
    c.fill()
    c.set_operator(cairo.OPERATOR_DEST_OUT)
    c.arc(1313, 148, 43, 0, TAU)
    c.fill()
    c.pop_group_to_source()
    c.paint()
    gs = cairo.RadialGradient(800, 700, 40, 800, 700, 680)
    gs.add_color_stop_rgba(0, *hx("#FFD08A"), 0.6)
    gs.add_color_stop_rgba(1, *hx("#FFD08A"), 0)
    c.set_source(gs)
    c.paint()
    c.arc(800, 692, 112, 0, TAU)
    c.set_source_rgba(*hx("#FFE3AA"), 0.92)
    c.fill()
    _poli(c, [(0, 640), (140, 560), (260, 600), (400, 498), (520, 575), (640, 522), (760, 590), (900, 468),
              (1040, 560), (1160, 512), (1300, 585), (1420, 528), (1600, 598), (1600, 900), (0, 900)], "#7E4F7C", 0.6)
    _poli(c, [(0, 702), (180, 612), (330, 680), (470, 598), (620, 690), (760, 642), (930, 702), (1080, 618),
              (1230, 690), (1400, 628), (1600, 700), (1600, 900), (0, 900)], "#3A2E57")
    c.move_to(0, 782)
    c.curve_to(400, 722, 1100, 742, 1600, 770)
    c.line_to(1600, 900)
    c.line_to(0, 900)
    c.close_path()
    cor(c, hx("#1F3320"))
    c.fill()
    for x, alt, lg in ((40, 260, 120), (150, 330, 150), (330, 300, 130), (1290, 330, 150), (1470, 300, 130),
                       (1585, 280, 120)):
        _pinheiro(c, x, 808, alt, lg, hx("#1A2C1E"))
    for x, alt, lg in ((90, 410, 180), (240, 360, 160), (1380, 420, 180), (1530, 360, 160)):
        _pinheiro(c, x, 836, alt, lg, hx("#112018"))
    # barraca
    c.save()
    c.scale(1, 0.25)
    c.arc(800, 820 / 0.25, 260, 0, TAU)
    c.restore()
    c.set_source_rgba(0, 0, 0, 0.28)
    c.fill()
    _poli(c, [(720, 560), (966, 592), (1012, 806), (880, 822)], hx("#B24F22"))
    _poli(c, [(560, 822), (720, 560), (880, 822)], hx("#E46C2F"))
    gl = cairo.RadialGradient(720, 790, 10, 720, 790, 150)
    gl.add_color_stop_rgba(0, *hx("#FFC266"), 0.55)
    gl.add_color_stop_rgba(1, *hx("#FFC266"), 0)
    c.set_source(gl)
    c.paint()
    _poli(c, [(664, 822), (720, 650), (776, 822)], hx("#FFD27A"))
    for x2 in (648, 792):
        c.move_to(720, 650)
        c.line_to(x2, 822)
        cor(c, hx("#9C3F18"))
        c.set_line_width(6)
        c.stroke()
    c.move_to(720, 560)
    c.line_to(966, 592)
    cor(c, hx("#8E3B17"))
    c.set_line_width(5)
    c.stroke()
    for (x1, y1), (x2, y2) in (((720, 560), (520, 830)), ((966, 592), (1060, 812))):
        c.move_to(x1, y1)
        c.line_to(x2, y2)
        c.set_source_rgba(1, 1, 1, 0.25)
        c.set_line_width(2)
        c.stroke()
    # fogueira
    gf = cairo.RadialGradient(1150, 790, 10, 1150, 790, 240)
    gf.add_color_stop_rgba(0, *hx("#FF9A3C"), 0.5)
    gf.add_color_stop_rgba(1, *hx("#FF9A3C"), 0)
    c.set_source(gf)
    c.paint()
    for ang in (-0.32, 0.32):
        c.save()
        c.translate(1150, 822)
        c.rotate(ang)
        rrect(c, -70, -11, 140, 22, 11)
        cor(c, hx("#5B3A22"))
        c.fill()
        c.restore()
    _chama(c, 1150, 818, 60, 170, "#FF7A1A")
    _chama(c, 1124, 818, 34, 110, "#FF9F1C")
    _chama(c, 1178, 818, 30, 96, "#FF9F1C")
    _chama(c, 1150, 818, 36, 112, "#FFC93C")
    _chama(c, 1150, 818, 18, 58, "#FFF1A8")
    for sx, sy, sr in ((1120, 600, 3), (1182, 570, 2.5), (1160, 520, 2), (1100, 540, 2.2), (1200, 625, 2.6)):
        c.arc(sx, sy, sr, 0, TAU)
        c.set_source_rgba(*hx("#FFD27A"), 0.85)
        c.fill()
    c.move_to(0, 862)
    c.curve_to(500, 836, 1100, 852, 1600, 842)
    c.line_to(1600, 900)
    c.line_to(0, 900)
    c.close_path()
    cor(c, hx("#142016"))
    c.fill()
    for _ in range(60):
        x = rng.uniform(0, 1600)
        y = 870 + rng.uniform(-6, 20)
        h_ = rng.uniform(10, 26)
        c.move_to(x, y)
        c.line_to(x + rng.uniform(-6, 6), y - h_)
        c.set_source_rgba(*hx("#1E3020"), 0.9)
        c.set_line_width(3)
        c.stroke()
    gv = cairo.RadialGradient(800, 450, 400, 800, 450, 1000)
    gv.add_color_stop_rgba(0, 0, 0, 0, 0)
    gv.add_color_stop_rgba(1, 0, 0, 0, 0.3)
    c.set_source(gv)
    c.paint()


def monta_arte():
    s, c = nova(1600, 900)
    arte(c)
    a = para_np(s)
    pequeno = cv2.resize(a, (400, 225), interpolation=cv2.INTER_AREA).astype(np.float32)
    pequeno = cv2.GaussianBlur(pequeno, (0, 0), 7)
    bl = cv2.resize(pequeno, (800, 450), interpolation=cv2.INTER_CUBIC)
    bl[..., :3] *= 0.78
    return s, de_np(np.clip(bl, 0, 255).astype(np.uint8))


# ───────────────────────────── telas do celular (800 px) ─────────────────────────────
def barra_topo(c, titulo, voltar="Evento"):
    y = APP_Y
    c.rectangle(0, 0, FW, y + 112)
    cor(c, "white")
    c.fill()
    c.rectangle(0, y + 111, FW, 1.5)
    cor(c, "line")
    c.fill()
    ic(c, "chev_l", 46, y + 58, 30, "gray", lw=2.4)
    tx(c, voltar, 72, y + 67, C["gray"], 27)
    tx(c, titulo, FW / 2, y + 67, C["ink"], 30, True, "c")


def cartao_evento(c, A, y, preco_k="green2"):
    caixa(c, 24, y, 752, 164, 24, fill="white", borda="line", lw=1.5)
    c.save()
    rrect(c, 44, y + 18, 128, 128, 18)
    c.clip()
    poe(c, A["art"], 44, y + 18, 128, 128, fx=0.42)
    c.restore()
    tx(c, EVENTO, 196, y + 70, C["ink"], 29, True)
    w = tx(c, "15 de janeiro de 2027", 196, y + 112, C["gray"], 23)
    tx(c, "R$ 150,00", 196 + w + 22, y + 112, C[preco_k], 23, True)


# R_* em coordenadas da tela plana (com a barra de status)
R_INSCREVER = (88, APP_Y + 1250, 712, APP_Y + 1354)
R_CONTINUAR = (40, APP_Y + 1520, 760, APP_Y + 1624)
FORM_CAMPOS = [(56, APP_Y + ly + 22, 744, APP_Y + ly + 118) for ly in (500, 700, 900, 1100)]
R_PIX_OPT = (56, APP_Y + 712, 744, APP_Y + 882)
R_PAGAR = (40, APP_Y + 1520, 760, APP_Y + 1624)
R_QR_PIX = (190, APP_Y + 440, 610, APP_Y + 860)
R_STATUS_PIX = (60, APP_Y + 1032, 740, APP_Y + 1112)


def tela_pub(c, A):
    """Página pública no celular, modelo "Convite": a foto desfocada no fundo e o cartão-ingresso creme."""
    poe(c, A["art_blur"], 0, 0, FW, FH)
    g = cairo.LinearGradient(0, 0, 0, FH)
    g.add_color_stop_rgba(0, *C["olive3"], 0.5)
    g.add_color_stop_rgba(1, *C["olive3"], 0.86)
    c.rectangle(0, 0, FW, FH)
    c.set_source(g)
    c.fill()
    y0 = APP_Y
    tx(c, PAROQUIA.upper(), FW / 2, y0 + 62, C["cream"], 21, True, "c", a=0.9, track=4)
    x0, cy0, cw, ch = 40, y0 + 104, 720, 1376
    shadow(c, x0, cy0, cw, ch, 34, 30, 0.45, 18)
    ys = cy0 + 750                                  # serrilha do ingresso
    c.push_group()
    rrect(c, x0, cy0, cw, ch, 34)
    cor(c, "cream")
    c.fill()
    c.set_operator(cairo.OPERATOR_CLEAR)
    for xx in (x0, x0 + cw):
        c.arc(xx, ys, 24, 0, TAU)
        c.fill()
    c.pop_group_to_source()
    c.paint()
    c.save()
    topo_arred(c, x0, cy0, cw, 420, 34)
    c.clip()
    poe(c, A["art"], x0, cy0, cw, 420, fx=0.45)
    g = cairo.LinearGradient(0, cy0 + 240, 0, cy0 + 420)
    g.add_color_stop_rgba(0, 0, 0, 0, 0)
    g.add_color_stop_rgba(1, 0, 0, 0, 0.35)
    c.rectangle(x0, cy0, cw, 420)
    c.set_source(g)
    c.fill()
    c.restore()
    fnt(c, 19, True)
    wp = larg(c, "INSCRIÇÕES ABERTAS", 2) + 44
    caixa(c, x0 + 32, cy0 + 344, wp, 48, 24, fill="gold")
    tx(c, "INSCRIÇÕES ABERTAS", x0 + 54, cy0 + 375, C["olive3"], 19, True, track=2)
    yb = cy0 + 420
    tx(c, "ACAMPAMENTO · JUVENTUDE", x0 + 48, yb + 72, C["gold2"], 21, True, track=3)
    tx(c, "Acampamento", x0 + 48, yb + 152, C["olive3"], 66, True, fam=SERIF)
    tx(c, "Jovem 2027", x0 + 48, yb + 226, C["olive3"], 66, True, fam=SERIF)
    tx(c, TAGLINE, x0 + 48, yb + 282, C["oliveg"], 27)
    tracejado(c, x0 + 44, x0 + cw - 44, ys, "cream2", 3, (12, 10))
    ic(c, "cal", x0 + 66, ys + 70, 30, "olive2", lw=2.2)
    tx(c, "15 a 18 de janeiro de 2027", x0 + 104, ys + 80, C["olive3"], 29, True)
    ic(c, "pin", x0 + 66, ys + 142, 30, "olive2", lw=2.2)
    tx(c, "Sítio Bom Pastor", x0 + 104, ys + 152, C["olive3"], 29, True)
    tx(c, "Estrada do Bosque, km 5", x0 + 104, ys + 192, C["oliveg"], 24)
    tx(c, "Inscrição", x0 + 48, ys + 268, C["oliveg"], 24)
    tx(c, "R$ 150,00", x0 + 48, ys + 334, C["gold2"], 54, True, fam=SERIF)
    bx0, by0, bx1, by1 = R_INSCREVER
    shadow(c, bx0, by0, bx1 - bx0, by1 - by0, 52, 14, 0.3, 8)
    caixa(c, bx0, by0, bx1 - bx0, by1 - by0, 52, fill="olive3")
    w = tx(c, "Inscrever-se", 0, -100, C["white"], 36, True)
    tx(c, "Inscrever-se", FW / 2 - 22, by0 + 65, C["white"], 36, True, "c")
    ic(c, "arrow_r", FW / 2 + w / 2 + 6, by0 + 53, 34, "white", lw=2.4)
    tx(c, "Vagas limitadas", FW / 2, by1 + 66, C["oliveg"], 23, align="c")
    tx(c, "Cúria Eventos", FW / 2, FH - 60, C["cream"], 20, True, "c", a=0.55, track=1)


def tela_form(c, A, cheio):
    cor(c, "bg")
    c.paint()
    barra_topo(c, "Inscrição")
    cartao_evento(c, A, APP_Y + 140)
    y0 = APP_Y + 340
    caixa(c, 24, y0, 752, 940, 24, fill="white", borda="line", lw=1.5)
    caixa(c, 56, y0 + 40, 64, 64, 18, fill="avbg")
    ic(c, "user", 88, y0 + 72, 34, "lbl", lw=2.2)
    tx(c, "Dados do participante", 140, y0 + 84, C["ink"], 31, True)
    campos = (("Nome completo", NOME, "Seu nome completo"), ("E-mail", EMAIL, "seu@email.com"),
              ("Telefone (WhatsApp)", FONE, "(00) 00000-0000"), ("CPF", CPF, "000.000.000-00"))
    for (rx0, ry0, rx1, ry1), (rot, val, ph) in zip(FORM_CAMPOS, campos):
        tx(c, rot, 58, ry0 - 18, C["txt"], 24, True)
        caixa(c, rx0, ry0, rx1 - rx0, ry1 - ry0, 18, fill="white", borda="line2", lw=2.2)
        if cheio:
            tx(c, val, rx0 + 28, ry0 + 60, C["ink"], 29)
        else:
            tx(c, ph, rx0 + 28, ry0 + 60, C["gray2"], 29)
    c.rectangle(0, APP_Y + 1430, FW, FH - APP_Y - 1430)
    cor(c, "white")
    c.fill()
    c.rectangle(0, APP_Y + 1430, FW, 1.5)
    cor(c, "line")
    c.fill()
    tx(c, "Seus dados vão para a ficha de inscrição.", FW / 2, APP_Y + 1484, C["gray"], 22, align="c")
    bx0, by0, bx1, by1 = R_CONTINUAR
    caixa(c, bx0, by0, bx1 - bx0, by1 - by0, 22, fill="green")
    w = tx(c, "Continuar", 0, -100, C["white"], 32, True)
    tx(c, "Continuar", FW / 2 - 18, by0 + 64, C["white"], 32, True, "c")
    ic(c, "arrow_r", FW / 2 + w / 2 + 8, by0 + 52, 30, "white", lw=2.4)


def tela_pag(c, A):
    cor(c, "bg")
    c.paint()
    barra_topo(c, "Inscrição")
    y = APP_Y + 190
    c.arc(250, y, 27, 0, TAU)
    cor(c, "green")
    c.fill()
    c.arc(250, y, 36, 0, TAU)
    cor(c, "green", 0.18)
    c.set_line_width(8)
    c.stroke()
    tx(c, "1", 250, y + 10, C["white"], 27, True, "c")
    tx(c, "Pagamento", 292, y + 9, C["ink"], 25, True)
    c.rectangle(440, y - 1.5, 100, 3)
    cor(c, "line")
    c.fill()
    c.arc(590, y, 27, 0, TAU)
    cor(c, "line")
    c.fill()
    tx(c, "2", 590, y + 10, C["gray"], 27, True, "c")
    tx(c, "Confirmar", 632, y + 9, C["gray"], 25)
    cartao_evento(c, A, APP_Y + 252)
    y = APP_Y + 440
    caixa(c, 24, y, 752, 110, 24, fill="white", borda="line", lw=1.5)
    tx(c, "Resumo do pedido", 56, y + 66, C["ink"], 29, True)
    tx(c, "R$ 185,00", 700, y + 66, C["ink"], 29, True, "r")
    ic(c, "chev_d", 736, y + 56, 26, "gray", lw=2.4)
    y = APP_Y + 574
    caixa(c, 24, y, 752, 500, 24, fill="white", borda="line", lw=1.5)
    caixa(c, 56, y + 36, 64, 64, 18, fill="mint2")
    ic(c, "card", 88, y + 68, 32, "green2", lw=2.2)
    tx(c, "Forma de pagamento", 140, y + 80, C["ink"], 31, True)
    px0, py0, px1, py1 = R_PIX_OPT
    caixa(c, px0, py0, px1 - px0, py1 - py0, 22, fill="mint", borda="green", lw=3.5)
    caixa(c, px0 + 28, py0 + 37, 96, 96, 20, fill="mint2")
    ic(c, "pix", px0 + 76, py0 + 85, 44, "green2")
    tx(c, "PIX", px0 + 150, py0 + 76, C["green3"], 31, True)
    tx(c, "Aprovação instantânea", px0 + 150, py0 + 118, C["gray"], 24)
    c.arc(px1 - 48, py0 + 85, 25, 0, TAU)
    cor(c, "green")
    c.fill()
    ic(c, "check", px1 - 48, py0 + 85, 30, "white", lw=3)
    c.rectangle(56, py1 + 36, 688, 1.5)
    cor(c, "line")
    c.fill()
    caixa(c, 56, py1 + 76, 34, 34, 7, fill="white", borda="gray2", lw=2.2)
    tx(c, "Pagador diferente do inscrito", 108, py1 + 103, C["txt"], 27)
    tx(c, "Marque se o pagamento será feito por outra pessoa ou empresa", 108, py1 + 140, C["gray"], 20)
    c.rectangle(0, APP_Y + 1430, FW, FH - APP_Y - 1430)
    cor(c, "white")
    c.fill()
    c.rectangle(0, APP_Y + 1430, FW, 1.5)
    cor(c, "line")
    c.fill()
    tx(c, "Total · inscrição + 1 produto", 40, APP_Y + 1488, C["gray"], 23)
    tx(c, "R$ 185,00", 760, APP_Y + 1492, C["ink"], 34, True, "r")
    bx0, by0, bx1, by1 = R_PAGAR
    caixa(c, bx0, by0, bx1 - bx0, by1 - by0, 22, fill="green")
    w = tx(c, "Pagar com PIX", 0, -100, C["white"], 32, True)
    ic(c, "pix", FW / 2 - w / 2 - 6, by0 + 52, 32, "white")
    tx(c, "Pagar com PIX", FW / 2 + 22, by0 + 64, C["white"], 32, True, "c")


def tela_pix(c, A):
    cor(c, "bg")
    c.paint()
    barra_topo(c, "Pagamento", "Voltar")
    y0 = APP_Y + 140
    caixa(c, 24, y0, 752, 1100, 28, fill="white", borda="line", lw=1.5)
    caixa(c, FW / 2 - 36, y0 + 34, 72, 72, 20, fill="mint2")
    ic(c, "pix", FW / 2, y0 + 70, 40, "green2")
    tx(c, "Pague com Pix", FW / 2, y0 + 168, C["ink"], 40, True, "c")
    tx(c, "Escaneie o QR Code ou copie o código", FW / 2, y0 + 214, C["gray"], 25, align="c")
    tx(c, "R$ 185,00", FW / 2, y0 + 282, C["ink"], 54, True, "c")
    qx0, qy0, qx1, qy1 = R_QR_PIX
    caixa(c, qx0, qy0, qx1 - qx0, qy1 - qy0, 24, fill="white", borda="line2", lw=2.5)
    desenha_qr(c, A["qr_pix"], qx0 + 26, qy0 + 26, qx1 - qx0 - 52)
    by0 = qy1 + 46
    caixa(c, 110, by0, 580, 96, 48, fill="white", borda="green", lw=3)
    w = tx(c, "Copiar código Pix", 0, -100, C["green2"], 29, True)
    ic(c, "copy", FW / 2 - w / 2 - 8, by0 + 48, 30, "green2", lw=2.2)
    tx(c, "Copiar código Pix", FW / 2 + 20, by0 + 58, C["green2"], 29, True, "c")
    tx(c, "Válido por 30 minutos", FW / 2, y0 + 1050, C["gray2"], 22, align="c")
    tx(c, EVENTO + " · inscrição + 1 produto", FW / 2, APP_Y + 1480, C["gray"], 22, align="c")


CONF_H = 3600
CONF = {}


def tela_conf(c, A):
    """Confirmação (página alta, rola no vídeo). Coordenadas a partir do alto da página (abaixo da barra de status)."""
    cor(c, "bg")
    c.paint()
    cx, cy = FW / 2, 132
    c.arc(cx, cy, 98, 0, TAU)
    cor(c, "green", 0.1)
    c.fill()
    c.arc(cx, cy, 70, 0, TAU)
    g = cairo.LinearGradient(cx - 70, cy - 70, cx + 70, cy + 70)
    g.add_color_stop_rgb(0, *hx("#12B886"))
    g.add_color_stop_rgb(1, *hx("#078A62"))
    c.set_source(g)
    c.fill()
    ic(c, "check", cx, cy, 64, "white", lw=3.2)
    CONF["check"] = (cx - 70, cy - 70, cx + 70, cy + 70)
    tx(c, "Inscrição Confirmada!", FW / 2, 282, C["ink"], 44, True, "c")
    tx(c, "Tudo certo, Ana. Seu ingresso está logo abaixo.", FW / 2, 330, C["gray"], 25, align="c")
    x0, y0, cw = 40, 380, 720
    ys1 = y0 + 650                 # serrilhados e fim do cartão (a partir das alturas de cada bloco)
    ys2 = ys1 + 1396
    y1 = ys2 + 616
    shadow(c, x0, y0, cw, y1 - y0, 28, 24, 0.1, 10)
    c.push_group()
    rrect(c, x0, y0, cw, y1 - y0, 28)
    cor(c, "white")
    c.fill()
    c.set_operator(cairo.OPERATOR_CLEAR)
    for yy in (ys1, ys2):
        for xx in (x0, x0 + cw):
            c.arc(xx, yy, 22, 0, TAU)
            c.fill()
    c.pop_group_to_source()
    c.paint()
    c.save()
    topo_arred(c, x0, y0, cw, 330, 28)
    c.clip()
    poe(c, A["art"], x0, y0, cw, 330, fx=0.45)
    g = cairo.LinearGradient(0, y0 + 140, 0, y0 + 330)
    g.add_color_stop_rgba(0, 0, 0, 0, 0)
    g.add_color_stop_rgba(1, 0, 0, 0, 0.6)
    c.rectangle(x0, y0, cw, 330)
    c.set_source(g)
    c.fill()
    c.restore()
    tx(c, EVENTO, x0 + 32, y0 + 298, C["white"], 40, True)
    caixa(c, x0 + cw - 152, y0 + 24, 128, 128, 16, fill="white")
    desenha_qr(c, A["qr_ing"], x0 + cw - 141, y0 + 35, 106)
    yi = y0 + 330
    c.rectangle(x0, yi, cw, 136)
    cor(c, "bg2")
    c.fill()
    ic(c, "cal", x0 + 46, yi + 46, 26, "lbl")
    tx(c, "15 JAN 2027", x0 + 72, yi + 55, C["ink"], 23, True)
    tx(c, "|", x0 + 262, yi + 55, C["line"], 23)
    ic(c, "clock", x0 + 300, yi + 46, 26, "lbl")
    tx(c, "08:00 - 18:00", x0 + 326, yi + 55, C["ink"], 23, True)
    ic(c, "pin", x0 + 46, yi + 98, 26, "lbl")
    tx(c, "Sítio Bom Pastor · Estrada do Bosque, km 5", x0 + 72, yi + 107, C["gray"], 22)
    # CONFIRMADO
    pw, ph = 336, 74
    pyc = yi + 136 + 72
    px = FW / 2 - pw / 2
    shadow(c, px, pyc - ph / 2, pw, ph, ph / 2, 14, 0.25, 8)
    rrect(c, px, pyc - ph / 2, pw, ph, ph / 2)
    g = cairo.LinearGradient(px, 0, px + pw, 0)
    g.add_color_stop_rgb(0, *hx("#12B886"))
    g.add_color_stop_rgb(1, *hx("#069A6C"))
    c.set_source(g)
    c.fill()
    ic(c, "shield", px + 62, pyc, 30, "white", lw=2.2)
    tx(c, "CONFIRMADO", px + 92, pyc + 10, C["white"], 27, True, track=1.5)
    CONF["confirmado"] = (px, pyc - ph / 2, px + pw, pyc + ph / 2)
    tracejado(c, x0 + 36, x0 + cw - 36, ys1, "line", 2.5)
    # participante
    yp = ys1 + 72
    ic(c, "user", x0 + 46, yp - 8, 24, "lbl")
    tx(c, "PARTICIPANTE", x0 + 70, yp, C["lbl"], 20, True, track=3)
    caixa(c, x0 + cw - 136, yp - 34, 104, 46, 23, fill="amber_bg", borda="amber_bd", lw=2)
    tx(c, "PAGO", x0 + cw - 84, yp - 3, C["amber"], 19, True, "c", track=2)
    CONF["pago"] = (x0 + cw - 136, yp - 34, x0 + cw - 32, yp + 12)
    linhas = (("user", NOME, True, "avbg", "lbl"), ("mail", EMAIL, False, "chipbg", "gray"),
              ("phone", FONE, False, "chipbg", "gray"))
    for k, (icn, s, b, bgk, ick) in enumerate(linhas):
        ry = yp + 82 + 84 * k
        caixa(c, x0 + 36, ry - 36, 64, 64, 18, fill=bgk)
        ic(c, icn, x0 + 68, ry - 4, 30, ick, lw=2.0)
        tx(c, s, x0 + 122, ry + 6, C["ink"] if b else C["txt"], 28 if b else 26, b)
    yl = yp + 82 + 84 * 2 + 64
    c.rectangle(x0 + 36, yl, cw - 72, 1.5)
    cor(c, "line")
    c.fill()
    yd = yl + 70
    ic(c, "doc", x0 + 46, yd - 8, 24, "lbl")
    tx(c, "DADOS DA INSCRIÇÃO", x0 + 70, yd, C["lbl"], 20, True, track=3)
    for k, (rot, val) in enumerate((("Nº da Inscrição", CODIGO), ("Forma de Pagamento", "PIX"),
                                    ("Valor Total", "R$ 185,00"))):
        ry = yd + 76 + 68 * k
        tx(c, rot, x0 + 36, ry, C["gray"], 24)
        if k == 0:
            fnt(c, 22, True, MONO)
            wv = larg(c, val) + 28
            caixa(c, x0 + cw - 36 - wv, ry - 30, wv, 42, 10, fill="chipbg", borda="line", lw=1.5)
            tx(c, val, x0 + cw - 36 - wv / 2, ry - 1, C["ink"], 22, True, "c", fam=MONO)
        else:
            tx(c, val, x0 + cw - 36, ry, C["ink"], 25, True, "r")
        if k < 2:
            c.rectangle(x0 + 36, ry + 26, cw - 72, 1.2)
            cor(c, "line", 0.8)
            c.fill()
    # produtos da festa
    yb0 = yd + 290
    bw = cw - 60
    caixa(c, x0 + 30, yb0, bw, 610, 20, fill="org_bg", borda="org_bd", lw=2)
    c.save()
    topo_arred(c, x0 + 31, yb0 + 1, bw - 2, 66, 19)
    cor(c, "org_hd")
    c.fill()
    c.restore()
    ic(c, "lock", x0 + 64, yb0 + 34, 24, "org_tx")
    tx(c, "PRODUTOS DA FESTA · RETIRE NO EVENTO", x0 + 88, yb0 + 42, C["org_tx"], 19, True, track=1.2)
    caixa(c, x0 + 52, yb0 + 90, bw - 44, 80, 14, fill="white", borda="org_bd", lw=1.5)
    tx(c, "Camiseta do acampamento", x0 + 76, yb0 + 140, C["ink"], 24)
    tx(c, "R$ 35,00", x0 + 30 + bw - 46, yb0 + 140, C["ink"], 24, True, "r")
    tx(c, "TICKETS PARA RETIRADA", x0 + 56, yb0 + 218, C["gray"], 19, True, track=1)
    tx(c, "Mostre o QR Code de cada item no ponto de retirada do evento.", x0 + 56, yb0 + 250, C["gray"], 19)
    rrect(c, x0 + 52, yb0 + 276, 420, 262, 14)
    c.set_dash([8, 7])
    cor(c, "org_dash")
    c.set_line_width(2.2)
    c.stroke()
    c.set_dash([])
    caixa(c, x0 + 72, yb0 + 296, 222, 222, 14, fill="white", borda="line", lw=1.5)
    desenha_qr(c, A["qr_tkt"], x0 + 89, yb0 + 313, 188)
    CONF["ticket_qr"] = (x0 + 72, yb0 + 296, x0 + 294, yb0 + 518)
    tx(c, "TICKET 1", x0 + 312, yb0 + 330, C["gray2"], 17, True, track=2)
    tx(c, "Camiseta do", x0 + 312, yb0 + 368, C["ink"], 23, True)
    tx(c, "acampamento", x0 + 312, yb0 + 398, C["ink"], 23, True)
    tx(c, "R$ 35,00", x0 + 312, yb0 + 432, C["gray"], 21)
    caixa(c, x0 + 312, yb0 + 456, 144, 42, 21, fill="mint2")
    tx(c, "Disponível", x0 + 384, yb0 + 484, C["green3"], 18, True, "c")
    tx(c, "Os QR Codes também vão na ficha em PDF e no seu e-mail.", x0 + 56, yb0 + 580, C["org_tx"], 19)
    CONF["produtos"] = (x0 + 30, yb0, x0 + 30 + bw, yb0 + 610)
    assert ys2 > yb0 + 630, "o 2º serrilhado encosta nos produtos da festa"
    tracejado(c, x0 + 36, x0 + cw - 36, ys2, "line", 2.5)
    ya = ys2 + 78
    fnt(c, 20, True)
    wl = larg(c, "APRESENTE NA ENTRADA", 3)
    ic(c, "qr", FW / 2 - wl / 2 - 20, ya - 7, 22, "lbl", lw=1.8)
    tx(c, "APRESENTE NA ENTRADA", FW / 2 + 12, ya, C["lbl"], 20, True, "c", track=3)
    qx0, qy0 = FW / 2 - 180, ya + 38
    caixa(c, qx0, qy0, 360, 360, 22, fill="white", borda="line2", lw=2.5)
    desenha_qr(c, A["qr_ing"], qx0 + 21, qy0 + 21, 318)
    CONF["qr"] = (qx0, qy0, qx0 + 360, qy0 + 360)
    fnt(c, 20, False, MONO)
    wc = larg(c, CODIGO + "-4F2A-9C1D")
    ic(c, "copy", FW / 2 - wc / 2 - 14, qy0 + 404, 20, "gray2", lw=2)
    tx(c, CODIGO + "-4F2A-9C1D", FW / 2 + 12, qy0 + 411, C["gray"], 20, align="c", fam=MONO)
    tx(c, "Apresente este QR Code na entrada do evento", FW / 2, qy0 + 458, C["gray2"], 21, align="c")
    assert qy0 + 480 < y1, "o fim do ingresso corta o texto do QR Code"
    for k, (icn, s) in enumerate((("download", "Baixar ficha de inscrição"), ("arrow_l", "Voltar ao evento"))):
        by = y1 + 40 + 116 * k
        caixa(c, x0, by, cw, 96, 20, fill="white", borda="line", lw=1.5)
        fnt(c, 27, True)
        w = larg(c, s)
        ic(c, icn, FW / 2 - w / 2 - 10, by + 48, 26, "txt", lw=2.2)
        tx(c, s, FW / 2 + 16, by + 57, C["txt"], 27, True, "c")
    CONF["fim"] = y1 + 40 + 116 + 96
    assert CONF["fim"] + 40 < CONF_H


# ───────────────────────────── logo do Cúria Eventos (máscaras) ─────────────────────────────
EV_PARTES = ("cruz", "curia", "ev0", "ev1", "ev2", "ev3", "ev4", "ev5", "ev6", "sub")


def logo_ev(c, A, x, y, s, navy=None, laranja=None, a=1.0, partes=None):
    """Logo do Cúria Eventos com o canto de cima à esquerda em (x, y); s = px do vídeo por px da logo (800x247)."""
    g = A["ev_geo"]
    k = g["k"]
    nv = navy or tuple(v / 255 for v in g["navy"])
    lj = laranja or tuple(v / 255 for v in g["laranja"])
    c.save()
    c.translate(x, y)
    c.scale(s / k, s / k)
    for p in (partes or EV_PARTES):
        c.set_source_rgba(*(lj if p == "cruz" else nv), a)
        c.mask_surface(A["ev"][p], 0, 0)
    c.restore()


# ───────────────────────────── ficha de inscrição (PDF) ─────────────────────────────
FICHA_W, FICHA_H = 1190, 1684


def ficha(c, A):
    cor(c, "white")
    c.paint()
    g = cairo.LinearGradient(0, 0, FICHA_W, 260)
    g.add_color_stop_rgb(0, *C["navy3"])
    g.add_color_stop_rgb(1, *C["navy2"])
    c.rectangle(0, 0, FICHA_W, 260)
    c.set_source(g)
    c.fill()
    logo_ev(c, A, 64, 70, 0.62, navy=(1, 1, 1))
    tx(c, "FICHA DE INSCRIÇÃO", FICHA_W - 64, 120, C["white"], 34, True, "r", track=3)
    tx(c, "Nº " + CODIGO, FICHA_W - 64, 172, C["white"], 28, align="r", a=0.75)
    tx(c, EVENTO, 64, 350, C["ink"], 52, True)
    tx(c, "15 a 18 de janeiro de 2027 · Sítio Bom Pastor", 64, 404, C["gray"], 29)
    tx(c, PAROQUIA, 64, 448, C["gray"], 29)
    c.rectangle(64, 492, FICHA_W - 128, 2)
    cor(c, "line")
    c.fill()
    tx(c, "PARTICIPANTE", 64, 556, C["lbl"], 24, True, track=3)
    tx(c, NOME, 64, 618, C["ink"], 42, True)
    tx(c, "CPF " + CPF, 64, 664, C["gray"], 28)
    tx(c, EMAIL + " · " + FONE, 64, 706, C["gray"], 28)
    x = 64
    for s, bg, fg, bd in (("Confirmado", "mint2", "green3", None), ("Pago", "amber_bg", "amber", "amber_bd"),
                          ("PIX", "mint", "green2", "mint3")):
        fnt(c, 25, True)
        w = larg(c, s) + 48
        caixa(c, x, 740, w, 56, 28, fill=bg, borda=bd, lw=2)
        tx(c, s, x + w / 2, 777, C[fg], 25, True, "c")
        x += w + 16
    caixa(c, 64, 850, 520, 640, 24, fill="white", borda="line", lw=2)
    tx(c, "QR CODE DE ENTRADA", 96, 904, C["lbl"], 22, True, track=2.5)
    desenha_qr(c, A["qr_ing"], 124, 936, 400)
    tx(c, "Apresente na entrada do evento", 324, 1400, C["gray"], 23, align="c")
    tx(c, CODIGO + "-4F2A-9C1D", 324, 1444, C["gray2"], 21, align="c", fam=MONO)
    caixa(c, 606, 850, 520, 640, 24, fill="org_bg", borda="org_bd", lw=2)
    tx(c, "TICKETS DA FESTA", 638, 904, C["org_tx"], 22, True, track=2.5)
    caixa(c, 638, 936, 250, 250, 16, fill="white", borda="line", lw=1.5)
    desenha_qr(c, A["qr_tkt"], 656, 954, 214)
    tx(c, "Camiseta do acampamento", 638, 1236, C["ink"], 27, True)
    tx(c, "R$ 35,00 · retire no evento", 638, 1276, C["gray"], 24)
    c.rectangle(64, 1560, FICHA_W - 128, 2)
    cor(c, "line")
    c.fill()
    tx(c, "Gerado pelo Cúria Eventos", 64, 1614, C["gray2"], 23)
    tx(c, "Valor total R$ 185,00 · pago via PIX", FICHA_W - 64, 1614, C["ink"], 25, True, "r")


# ───────────────────────────── editor da página pública (coordenadas da print 08) ─────────────────────────────
PREV = (332, 167, 1950, 716)


def paleta(k):
    """Cores da página no modelo Convite: k = 0 (roxo, vindo do Elegante) a 1 (verde-oliva com dourado)."""
    par = dict(fundo=("#24124F", "#1E2B12"), capa1=("#4C1D95", "#2C3D1C"), capa2=("#7C3AED", "#3B4B27"),
               rotulo=("#8B5CF6", "#B08D57"), titulo=("#2E1065", "#1E2B12"), preco=("#6D28D9", "#8C6B3C"),
               botao=("#4C1D95", "#1E2B12"))
    return {n: mix(hx(a), hx(b), k) for n, (a, b) in par.items()}


def prev_elegante(c, A):
    x0, y0, x1, y1 = PREV
    c.rectangle(x0, y0, x1 - x0, y1 - y0)
    cor(c, "elbg")
    c.fill()
    g = cairo.LinearGradient(x0, y0, x0 + 900, y0 + 300)
    g.add_color_stop_rgb(0, *C["purple"])
    g.add_color_stop_rgb(0.6, *C["purple2"])
    g.add_color_stop_rgb(1, *C["purple3"])
    c.rectangle(x0, y0, x1 - x0, 300)
    c.set_source(g)
    c.fill()
    for (cx, cy, r, a) in ((1080, 210, 170, 0.08), (880, 430, 120, 0.06), (1180, 400, 70, 0.07)):
        c.arc(cx, cy, r, 0, TAU)
        c.set_source_rgba(1, 1, 1, a)
        c.fill()
    tx(c, PAROQUIA, 372, 208, C["white"], 13, True, a=0.85)
    tx(c, EVENTO, 372, 302, C["white"], 40, True)
    tx(c, "15 a 18 de janeiro de 2027 · Sítio Bom Pastor", 372, 338, C["white"], 16, a=0.88)
    caixa(c, 372, 360, 168, 44, 22, fill="white")
    tx(c, "Inscrever-se", 456, 388, C["purple"], 15, True, "c")
    for i, (icn, rot, val) in enumerate((("cal", "Data", "15 a 18 jan 2027"), ("pin", "Local", "Sítio Bom Pastor"),
                                         ("ticket", "Inscrição", "R$ 150,00"))):
        cx = 372 + i * 280
        caixa(c, cx, 494, 262, 104, 16, fill="white", borda="line", lw=1.2)
        caixa(c, cx + 18, 520, 44, 44, 12, fill="lilac")
        ic(c, icn, cx + 40, 542, 24, "purple", lw=2.2)
        tx(c, rot, cx + 76, 536, C["gray"], 12)
        tx(c, val, cx + 76, 562, C["ink"], 16, True)
    tx(c, "Programação", 372, 650, C["ink"], 18, True)
    for i, wl in enumerate((520, 420)):
        caixa(c, 372, 670 + 22 * i, wl, 10, 5, fill="line")


def prev_convite(c, A, k, foto, n_tag, caret=False):
    pal = paleta(k)
    x0, y0, x1, y1 = PREV
    c.rectangle(x0, y0, x1 - x0, y1 - y0)
    cor(c, pal["fundo"])
    c.fill()
    if foto > 0:
        poe(c, A["art_blur"], x0, y0, x1 - x0, y1 - y0, a=foto * 0.9)
        c.rectangle(x0, y0, x1 - x0, y1 - y0)
        cor(c, pal["fundo"], 0.45)
        c.fill()
    cx0, cy0, cw, ch = 384, 196, 520, 500
    ys = cy0 + 304
    shadow(c, cx0, cy0, cw, ch, 18, 18, 0.35, 10)
    c.push_group()
    rrect(c, cx0, cy0, cw, ch, 18)
    cor(c, "cream")
    c.fill()
    c.set_operator(cairo.OPERATOR_CLEAR)
    for xx in (cx0, cx0 + cw):
        c.arc(xx, ys, 14, 0, TAU)
        c.fill()
    c.pop_group_to_source()
    c.paint()
    c.save()
    topo_arred(c, cx0, cy0, cw, 178, 18)
    c.clip()
    g = cairo.LinearGradient(cx0, cy0, cx0 + cw, cy0 + 178)
    g.add_color_stop_rgb(0, *pal["capa1"])
    g.add_color_stop_rgb(1, *pal["capa2"])
    c.rectangle(cx0, cy0, cw, 178)
    c.set_source(g)
    c.fill()
    if foto > 0:
        poe(c, A["art"], cx0, cy0, cw, 178, a=foto, fx=0.45, zoom=1 + 0.08 * (1 - foto))
    c.restore()
    tx(c, PAROQUIA.upper(), cx0 + 30, cy0 + 212, pal["rotulo"], 12, True, track=3)
    tx(c, EVENTO, cx0 + 30, cy0 + 252, pal["titulo"], 30, True, fam=SERIF)
    s = TAGLINE[:max(0, int(n_tag))]
    w = tx(c, s, cx0 + 30, cy0 + 280, C["oliveg"], 15)
    if caret:
        c.rectangle(cx0 + 32 + w, cy0 + 266, 2, 18)
        cor(c, "blue")
        c.fill()
    tracejado(c, cx0 + 24, cx0 + cw - 24, ys, "cream2", 2, (8, 7))
    ic(c, "cal", cx0 + 40, ys + 34, 18, pal["titulo"], lw=2.2)
    tx(c, "15 a 18 de janeiro de 2027", cx0 + 58, ys + 40, pal["titulo"], 15, True)
    ic(c, "pin", cx0 + 40, ys + 64, 18, pal["titulo"], lw=2.2)
    tx(c, "Sítio Bom Pastor", cx0 + 58, ys + 70, pal["titulo"], 15, True)
    tx(c, "R$ 150,00", cx0 + 30, cy0 + ch - 42, pal["preco"], 28, True, fam=SERIF)
    caixa(c, cx0 + cw - 190, cy0 + ch - 76, 160, 44, 22, fill=pal["botao"])
    tx(c, "Inscrever-se", cx0 + cw - 110, cy0 + ch - 48, C["white"], 15, True, "c")
    sx0, sy0, sw, sh = 936, 256, 244, 272
    shadow(c, sx0, sy0, sw, sh, 16, 16, 0.3, 8)
    caixa(c, sx0, sy0, sw, sh, 16, fill="cream")
    caixa(c, sx0 + 22, sy0 + 26, 52, 52, 12, fill=mix(C["cream"], pal["capa2"], 0.12))
    ic(c, "cal", sx0 + 48, sy0 + 52, 26, pal["titulo"], lw=2.2)
    tx(c, "15–18 JAN", sx0 + 88, sy0 + 50, pal["titulo"], 19, True)
    tx(c, "2027 · 4 dias", sx0 + 88, sy0 + 74, C["gray"], 13)
    tracejado(c, sx0 + 18, sx0 + sw - 18, sy0 + 112, "cream2", 2, (8, 7))
    tx(c, "Vagas limitadas", sx0 + 22, sy0 + 156, pal["rotulo"], 15, True)
    tx(c, "Inscrições abertas", sx0 + 22, sy0 + 180, C["gray"], 13)
    caixa(c, sx0 + 22, sy0 + 206, sw - 44, 46, 23, fill=pal["botao"])
    tx(c, "Garantir vaga", sx0 + sw / 2, sy0 + 235, C["white"], 14, True, "c")


def prev_celular(c, A, cx, ytop, wm, y_corte, a=1.0):
    """Prévia da página no celular, dentro do editor (a tela de cima, cortada na borda da página)."""
    if a <= 0:
        return
    k = wm / FW
    x = cx - wm / 2
    c.push_group()
    shadow(c, x - 10, ytop - 10, wm + 20, 900, 40, 18, 0.25, 8)
    rrect(c, x - 10, ytop - 10, wm + 20, 1000, 40)
    c.set_source_rgb(0.06, 0.06, 0.07)
    c.fill()
    c.save()
    rrect(c, x, ytop, wm, 1000, 32)
    c.clip()
    c.translate(x, ytop)
    c.scale(k, k)
    c.set_source_surface(A["pub"], 0, 0)
    c.get_source().set_filter(cairo.FILTER_GOOD)
    c.paint()
    c.restore()
    pat = c.pop_group()
    c.save()
    c.rectangle(PREV[0], PREV[1], PREV[2] - PREV[0], y_corte - PREV[1])
    c.clip()
    c.set_source(pat)
    c.paint_with_alpha(a)
    c.restore()


def modal_qr(c, A, x0, y0, foco_copiar=0.0):
    """Modal "QR Code da página pública" (360x470, coordenadas da página)."""
    w, h = 360, 470
    shadow(c, x0, y0, w, h, 16, 26, 0.35, 14)
    caixa(c, x0, y0, w, h, 16, fill="white")
    tx(c, "QR Code da página pública", x0 + 22, y0 + 40, C["ink"], 17, True)
    ic(c, "close", x0 + w - 28, y0 + 34, 18, "gray2", lw=2.2)
    c.rectangle(x0, y0 + 60, w, 1)
    cor(c, "line")
    c.fill()
    tx(c, EVENTO, x0 + w / 2, y0 + 94, C["ink"], 13.5, True, "c")
    caixa(c, x0 + 70, y0 + 108, 220, 220, 14, fill="white", borda="line2", lw=1.5)
    desenha_qr(c, A["qr_pag"], x0 + 82, y0 + 120, 196)
    tx(c, "Quem escanear abre a página de inscrição do evento.", x0 + w / 2, y0 + 352, C["gray"], 11, align="c")
    caixa(c, x0 + 20, y0 + 364, w - 40, 32, 8, fill="chipbg", borda="line", lw=1)
    tx(c, "https://exemplo.com.br/e/acampamento-jo…", x0 + 30, y0 + 385, C["txt"], 10.5, fam=MONO)
    ic(c, "copy", x0 + w - 74, y0 + 380, 13, "navy", lw=2.2)
    tx(c, "Copiar", x0 + w - 64, y0 + 385, C["navy"], 11, True)
    c.save()
    rrect(c, x0, y0, w, h, 16)
    c.clip()
    c.rectangle(x0, y0 + 410, w, 60)
    cor(c, "bg2")
    c.fill()
    c.restore()
    c.rectangle(x0, y0 + 410, w, 1)
    cor(c, "line")
    c.fill()
    caixa(c, x0 + 96, y0 + 424, 112, 32, 8, fill="white", borda="line", lw=1.2)
    ic(c, "download", x0 + 116, y0 + 440, 13, "txt", lw=2.2)
    tx(c, "Baixar SVG", x0 + 128, y0 + 445, C["txt"], 11.5, True)
    caixa(c, x0 + 218, y0 + 424, 122, 32, 8, fill="navy")
    ic(c, "download", x0 + 238, y0 + 440, 13, "white", lw=2.2)
    tx(c, "Baixar PNG", x0 + 250, y0 + 445, C["white"], 11.5, True)


MODAL_QR_R = (82, 120, 278, 316)          # QR dentro do modal (relativo ao canto do modal)
MODAL_LINK_R = (20, 364, 340, 396)


# ───────────────────────────── validador: resultado da leitura ─────────────────────────────
VAL_PAINEL = (958, 278, 1477, 528)
VAL_CAM = (604, 292, 908, 472)


def val_camera(c, A, p, qr_a):
    """Câmera ativa no cartão "Escanear QR Code": visor escuro com o QR do ingresso quando ele chega."""
    if p <= 0:
        return
    x0, y0, x1, y1 = VAL_CAM
    caixa(c, x0, y0, x1 - x0, y1 - y0, 14, fill=(0.07, 0.09, 0.13), a=p)
    if qr_a > 0:
        lado = 130
        qx, qy = (x0 + x1) / 2 - lado / 2, (y0 + y1) / 2 - lado / 2
        caixa(c, qx - 8, qy - 8, lado + 16, lado + 16, 8, fill="white", a=qr_a)
        desenha_qr(c, A["qr_ing"], qx, qy, lado, a=qr_a)
    m = 18
    for sx, sy in ((x0 + m, y0 + m), (x1 - m, y0 + m), (x0 + m, y1 - m), (x1 - m, y1 - m)):
        dx = 22 if sx < (x0 + x1) / 2 else -22
        dy = 22 if sy < (y0 + y1) / 2 else -22
        c.move_to(sx + dx, sy)
        c.line_to(sx, sy)
        c.line_to(sx, sy + dy)
        cor(c, "green", p)
        c.set_line_width(4)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.stroke()


def val_resultado(c, p, q):
    """Painel da direita: "Check-in realizado" com o participante (p: entrada do cartão; q: o check se desenhando)."""
    if p <= 0:
        return
    x0, y0, x1, y1 = VAL_PAINEL
    w, h = x1 - x0, y1 - y0
    c.save()
    c.translate((x0 + x1) / 2, (y0 + y1) / 2)
    k = lerp(0.94, 1.0, p)
    c.scale(k, k)
    c.translate(-(x0 + x1) / 2, -(y0 + y1) / 2)
    c.push_group()
    caixa(c, x0, y0, w, h, 12, fill="white", borda="green", lw=2)
    c.save()
    topo_arred(c, x0 + 1, y0 + 1, w - 2, 52, 11)
    g = cairo.LinearGradient(x0, 0, x1, 0)
    g.add_color_stop_rgb(0, *hx("#12B886"))
    g.add_color_stop_rgb(1, *hx("#069A6C"))
    c.set_source(g)
    c.fill()
    c.restore()
    c.arc(x0 + 34, y0 + 27, 13, 0, TAU)
    c.set_source_rgba(1, 1, 1, 1)
    c.fill()
    if q > 0:
        c.save()
        c.translate(x0 + 34, y0 + 27)
        pts = [(-5.5, 0.5), (-1.5, 4.5), (6, -4)]
        l1, l2 = math.dist(pts[0], pts[1]), math.dist(pts[1], pts[2])
        L = (l1 + l2) * clamp(q)
        c.move_to(*pts[0])
        if L <= l1:
            c.line_to(lerp(pts[0][0], pts[1][0], L / l1), lerp(pts[0][1], pts[1][1], L / l1))
        else:
            c.line_to(*pts[1])
            kk = (L - l1) / l2
            c.line_to(lerp(pts[1][0], pts[2][0], kk), lerp(pts[1][1], pts[2][1], kk))
        cor(c, "green2")
        c.set_line_width(3)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.stroke()
        c.restore()
    tx(c, "Check-in realizado", x0 + 58, y0 + 33, C["white"], 16, True)
    tx(c, "08:12", x1 - 18, y0 + 33, C["white"], 13, True, "r", a=0.85)
    c.arc(x0 + 44, y0 + 98, 26, 0, TAU)
    cor(c, "avbg")
    c.fill()
    tx(c, "AB", x0 + 44, y0 + 104, C["navy"], 16, True, "c")
    tx(c, NOME, x0 + 84, y0 + 94, C["ink"], 17, True)
    tx(c, EVENTO, x0 + 84, y0 + 116, C["gray"], 12.5)
    c.rectangle(x0 + 18, y0 + 140, w - 36, 1)
    cor(c, "line")
    c.fill()
    tx(c, "Inscrição", x0 + 20, y0 + 170, C["gray"], 12.5)
    tx(c, CODIGO, x0 + 98, y0 + 170, C["ink"], 13, True, fam=MONO)
    xx = x0 + 20
    for s, bg, fg in (("Confirmado", "mint2", "green3"), ("Pago · PIX", "amber_bg", "amber")):
        fnt(c, 12, True)
        ww = larg(c, s) + 24
        caixa(c, xx, y0 + 188, ww, 28, 14, fill=bg)
        tx(c, s, xx + ww / 2, y0 + 207, C[fg], 12, True, "c")
        xx += ww + 10
    tx(c, "Entrada registrada às 08:12", x0 + 20, y0 + 238, C["gray"], 12)
    c.pop_group_to_source()
    c.paint_with_alpha(p)
    c.restore()


# ───────────────────────────── painel: números ─────────────────────────────
def fmt_milhar(n):
    return f"{int(round(n)):,}".replace(",", ".")


def painel_numeros(c, nums, ks):
    """Os quatro números grandes do painel (contando) e os selos de variação. ks: progresso de cada cartão."""
    vals = [("inscritas", lambda k: fmt_milhar(1248 * k), "12%"),
            ("recebido", lambda k: "R$ " + fmt_milhar(87350 * k), "15%"),
            ("confirmacao", lambda k: f"{round(98 * k)}%", None),
            ("presenca", lambda k: f"{round(72 * k)}%", None)]
    for (nome, f, sel), k in zip(vals, ks):
        if k <= 0:
            continue
        x, y = nums[nome]
        a = min(1.0, k * 4)
        w = tx(c, f(k), x, y, C["ink"], 25, True, a=a)
        if sel and k >= 1:
            fnt(c, 11, True)
            ws = larg(c, sel) + 30
            sx = x + w + 14
            caixa(c, sx, y - 20, ws, 22, 6, fill="green_bg")
            c.move_to(sx + 8, y - 4)
            c.line_to(sx + 15, y - 11)
            c.move_to(sx + 11, y - 11)
            c.line_to(sx + 15, y - 11)
            c.line_to(sx + 15, y - 7)
            cor(c, "green_ui")
            c.set_line_width(1.6)
            c.set_line_cap(cairo.LINE_CAP_ROUND)
            c.stroke()
            tx(c, sel, sx + 20, y - 4, C["green_ui"], 11, True)


# ───────────────────────────── montagem ─────────────────────────────
def prepara(A):
    """A: dicionário com "ev" (máscaras A8 da logo) e "ev_geo". Acrescenta a arte, os QR, as telas e a ficha."""
    A["art"], A["art_blur"] = monta_arte()
    for k, t in QR_TEXTOS.items():
        A["qr_" + k] = qr(t)
    for nome, fn in (("pub", tela_pub), ("form0", lambda c, A: tela_form(c, A, False)),
                     ("form", lambda c, A: tela_form(c, A, True)), ("pag", tela_pag), ("pix", tela_pix)):
        s, c = nova(FW, FH)
        fn(c, A)
        A[nome] = s
    s, c = nova(FW, CONF_H)
    tela_conf(c, A)
    A["conf"] = s
    s, c = nova(FICHA_W, FICHA_H)
    ficha(c, A)
    A["ficha"] = s
    return A
