"""Logo da Cresol (parceira do Cúria Online) em vetor, a partir do SVG oficial do site da Cresol
(Logo-horizontal-branco.svg, viewBox 1920x380,49): o anel, o símbolo de dentro e as letras de "CRESOL".

Cores medidas no logo que o usuário mandou: laranja #F48321 (anel) e verde #025C45 (símbolo e nome).

  carrega(caminho_svg)                       uma vez por processo
  horizontal(c, x, y, h, modo="cor", a=1)    (x, y) = canto de cima à esquerda; h = altura; modo "cor" ou "branco"
  simbolo(c, cx, cy, d, modo="cor", a=1)     só o anel com o símbolo, centrado em (cx, cy), diâmetro d
  vertical(c, cx, y, h, modo="cor", a=1)     símbolo em cima e o nome embaixo, centrado em cx; h = altura total
Larguras: LARG_H (horizontal, por unidade de altura) e LARG_V (vertical).
"""
import re

LARANJA = (0xF4 / 255, 0x83 / 255, 0x21 / 255)
VERDE = (0x02 / 255, 0x5C / 255, 0x45 / 255)
VB_W, VB_H = 1920.0, 380.49
LARG_H = VB_W / VB_H
NOME_X0, NOME_X1 = 514.0, 1920.0          # as letras ocupam x 514 a 1920 e y 61,7 a 317,9 no SVG
NOME_Y0, NOME_Y1 = 61.7, 317.9
V_SIMB, V_GAP = 0.62, 0.08                # vertical: o símbolo é 62% da altura; depois um respiro e o nome
LARG_V = (NOME_X1 - NOME_X0) / (NOME_Y1 - NOME_Y0) * (1 - V_SIMB - V_GAP)

PATHS = []      # [(comandos, papel)]: papel "anel", "simbolo" ou "nome"

_NUM = re.compile(r"-?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")


def _tokens(d):
    i = 0
    out = []
    while i < len(d):
        ch = d[i]
        if ch.isalpha():
            out.append(ch)
            i += 1
        elif ch in " ,\n\t":
            i += 1
        else:
            m = _NUM.match(d, i)
            if not m:
                raise ValueError(f"caminho inválido perto de {d[i:i + 20]!r}")
            out.append(float(m.group()))
            i = m.end()
    return out


def _parse(d):
    """Comandos do SVG -> lista de ('M', x, y) / ('C', x1, y1, x2, y2, x, y) / ('Z',), em coordenadas absolutas."""
    tk = _tokens(d)
    cmds, i, cmd = [], 0, None
    x = y = sx = sy = 0.0
    lcx = lcy = None          # último ponto de controle de curva (para S/s)
    n = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Z": 0}
    while i < len(tk):
        if isinstance(tk[i], str):
            cmd = tk[i]
            i += 1
            if cmd in "Zz":
                cmds.append(("Z",))
                x, y = sx, sy
                lcx = lcy = None
                continue
        k = n[cmd.upper()]
        a = tk[i:i + k]
        i += k
        rel = cmd.islower()
        C = cmd.upper()
        if C == "M":
            x, y = (x + a[0], y + a[1]) if rel else (a[0], a[1])
            sx, sy = x, y
            cmds.append(("M", x, y))
            cmd = "l" if rel else "L"        # pares seguintes são linhas
            lcx = lcy = None
        elif C == "L":
            x, y = (x + a[0], y + a[1]) if rel else (a[0], a[1])
            cmds.append(("L", x, y))
            lcx = lcy = None
        elif C == "H":
            x = x + a[0] if rel else a[0]
            cmds.append(("L", x, y))
            lcx = lcy = None
        elif C == "V":
            y = y + a[0] if rel else a[0]
            cmds.append(("L", x, y))
            lcx = lcy = None
        elif C == "C":
            if rel:
                a = [a[0] + x, a[1] + y, a[2] + x, a[3] + y, a[4] + x, a[5] + y]
            cmds.append(("C", *a))
            lcx, lcy = a[2], a[3]
            x, y = a[4], a[5]
        elif C == "S":
            if rel:
                a = [a[0] + x, a[1] + y, a[2] + x, a[3] + y]
            x1, y1 = (2 * x - lcx, 2 * y - lcy) if lcx is not None else (x, y)
            cmds.append(("C", x1, y1, *a))
            lcx, lcy = a[0], a[1]
            x, y = a[2], a[3]
    return cmds


def carrega(caminho):
    if PATHS:
        return
    t = open(caminho, encoding="utf-8").read()
    ds = re.findall(r' d="([^"]+)"', t)
    assert len(ds) == 8, f"o SVG da Cresol devia ter 8 caminhos, tem {len(ds)}"
    for j, d in enumerate(ds):
        PATHS.append((_parse(d), "anel" if j == 0 else "simbolo" if j == 1 else "nome"))


def _path(c, cmds):
    for cm in cmds:
        if cm[0] == "M":
            c.move_to(cm[1], cm[2])
        elif cm[0] == "L":
            c.line_to(cm[1], cm[2])
        elif cm[0] == "C":
            c.curve_to(*cm[1:])
        else:
            c.close_path()


def _cor(papel, modo):
    if modo == "branco":
        return (1, 1, 1)
    return LARANJA if papel == "anel" else VERDE


def _desenha(c, papeis, modo, a):
    import cairo
    for cmds, papel in PATHS:
        if papel not in papeis:
            continue
        c.new_path()
        _path(c, cmds)
        c.set_fill_rule(cairo.FILL_RULE_WINDING)
        c.set_source_rgba(*_cor(papel, modo), a)
        c.fill()


def horizontal(c, x, y, h, modo="cor", a=1.0):
    c.save()
    c.translate(x, y)
    c.scale(h / VB_H, h / VB_H)
    _desenha(c, ("anel", "simbolo", "nome"), modo, a)
    c.restore()


def simbolo(c, cx, cy, d, modo="cor", a=1.0):
    c.save()
    c.translate(cx - d / 2, cy - d / 2)
    c.scale(d / VB_H, d / VB_H)
    _desenha(c, ("anel", "simbolo"), modo, a)
    c.restore()


def vertical(c, cx, y, h, modo="cor", a=1.0):
    ds = h * V_SIMB
    simbolo(c, cx, y + ds / 2, ds, modo, a)
    hn = h * (1 - V_SIMB - V_GAP)
    k = hn / (NOME_Y1 - NOME_Y0)
    c.save()
    c.translate(cx - k * (NOME_X0 + NOME_X1) / 2, y + ds + h * V_GAP - k * NOME_Y0)
    c.scale(k, k)
    _desenha(c, ("nome",), modo, a)
    c.restore()
