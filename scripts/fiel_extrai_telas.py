#!/usr/bin/env python3
"""Fiel Online: refaz as telas do celular (prints_fiel/) a partir do MP4 16:9 pronto, já que as prints se perderam.

A linha do tempo do vídeo é conhecida (fiel_video.py, LEAD_A 1,85): para cada quadro sabemos a pose do celular, o que
o vídeo desenhou por cima da tela (véu e anéis dos destaques, toques, reflexo: efeitos() e reflexo()) e o que passou
por cima do celular (etiquetas, selo). Cada quadro útil é desentortado para a tela plana (800x1740); o véu e os anéis
são tirados (pix = tela * (1 - a) + C, com C e a renderizados), e cada tela é a média ponderada dos quadros em que ela
aparece parada (peso (1 - a)^2 * escala^2; zero onde algo opaco passou por cima ou a tela estava fora do quadro).

  python fiel_extrai_telas.py --video fiel-online-tutorial.mp4 --imgT PASTA_STUBS --vo NARRACAO --dir BRUTO [--so nome]
(PASTA_STUBS: as telas transparentes, a marca e o telas.json com a matriz do QR; depois, fiel_monta_telas.py)
"""
import argparse
import json
import math
import os
import sys

import cairo
import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fiel_base16 as b  # noqa: E402

fv = b.fv
FW, FH = fv.FW, fv.FH
PASSO = 2                      # usa um quadro a cada PASSO
SO = []

F_CPF = (86, 1250, 340, 1318)          # o campo do CPF (com folga)
F_CONT = (60, 1556, 742, 1670)         # o botão Continuar da identificação
F_CHECK = (70, 1357, 132, 1420)
CAMPOS = [(83, 643, 717, 729), (83, 811, 717, 897), (83, 981, 717, 1065), (83, 1149, 717, 1235)]


def alvos(K):
    k = K
    c0 = [t for t, _ in k["campos"]]
    return [
        dict(nome="pagina", jan=[(k["abre"] + 0.47, k["to_tipos"]), (k["fim_tela"] + 0.42, k["fim"])]),
        dict(nome="tipos", jan=[(k["to_tipos"] + 0.37, k["to_oferta"]), (k["back_tipos"] + 0.37, k["folha_cpf"]),
                                (k["back2"] + 0.37, k["fim_tela"])]),
        dict(nome="oferta", jan=[(k["to_oferta"] + 0.37, k["modal"])],
             exclui=[((55, 838, 398, 924), k["tap_r5"] + 0.04, 99), ((60, 1190, 740, 1290), k["tap_r5"] + 0.04, 99),
                     ((50, 1368, 750, 1482), k["tap_select"] + 0.04, 99),
                     ((55, 1495, 745, 1620), k["tap_select"] + 0.04, 99)]),
        dict(nome="oferta_ok", jan=[(k["tap_select"] + 0.27, k["modal"])],
             so=[(55, 838, 398, 924), (60, 1190, 740, 1290), (50, 1368, 750, 1482), (55, 1495, 745, 1620)]),
        dict(nome="confirmar", jan=[(k["modal"] + 0.37, k["to_pix"])]),
        dict(nome="pix", jan=[(k["to_pix"] + 0.42, k["to_banco"])]),
        dict(nome="aprovacao", jan=[(k["to_aprov"] + 0.37, k["back2"])]),
        dict(nome="cpf", jan=[(k["folha_cpf"] + 0.42, k["folha_nao"])],
             exclui=[(F_CPF, k["digita"][0] - 0.42, 99), (F_CONT, k["ativo"] - 0.02, 99),
                     (F_CHECK, k["tap_check"] + 0.02, 99)]),
        dict(nome="cpf_texto", jan=[(k["digita"][1] + 0.05, k["folha_nao"])], so=[F_CPF]),
        dict(nome="cpf_ativo", jan=[(k["ativo"] + 0.26, k["folha_nao"])], so=[F_CONT]),
        dict(nome="nao_encontrado", jan=[(k["folha_nao"] + 0.32, k["folha_cad"])]),
        dict(nome="cadastro", jan=[(k["folha_cad"] + 0.42, k["to_aprov"])],
             exclui=[((c[0] - 4, c[1] - 4, c[2] + 4, c[3] + 4), c0[i] - 0.02, 99) for i, c in enumerate(CAMPOS)]),
        # o telefone fica num retângulo branco desenhado (vetor): aqui ele conta como tela; o cursor some em
        # tap_cont2 - 0,1
        dict(nome="cadastro_cheio", jan=[(k["tap_cont2"] - 0.08, k["to_aprov"])], sem_av=True, passo=1,
             so=[(c[0] - 4, c[1] - 4, c[2] + 4, c[3] + 4) for c in CAMPOS]),
    ]


def caixa_mask(boxes):
    m = np.zeros((FH, FW), np.float32)
    for x0, y0, x1, y1 in boxes:
        m[max(0, y0):y1, max(0, x0):x1] = 1
    return m


def render_flat(fn, t):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, FW, FH)
    c = cairo.Context(s)
    fn(c, t)
    s.flush()
    a = np.ndarray((FH, s.get_stride() // 4, 4), np.uint8, s.get_data())[:, :FW].astype(np.float32) / 255
    return a[..., :3], a[..., 3]          # BGR pré-multiplicado, alfa


def render_top(t):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, b.W, b.H)
    c = cairo.Context(s)
    for f in (fv.sections, fv.outro, fv.final, fv.selo_curia):
        c.save()
        f(c, t)
        c.restore()
    s.flush()
    return np.ndarray((b.H, s.get_stride() // 4, 4), np.uint8, s.get_data())[:, :b.W, 3].copy()


def tela_mask():
    s = cairo.ImageSurface(cairo.FORMAT_A8, FW, FH)
    c = cairo.Context(s)
    fv.rrect(c, 0, 0, FW, FH, fv.RS)
    c.set_source_rgb(1, 1, 1)
    c.fill()
    s.flush()
    m = np.ndarray((FH, s.get_stride()), np.uint8, s.get_data())[:, :FW].astype(np.float32) / 255
    return cv2.erode((m > 0.99).astype(np.uint8), np.ones((7, 7), np.uint8)).astype(np.float32)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--imgT", required=True)
    ap.add_argument("--vo", required=True)
    ap.add_argument("--dir", required=True)
    ap.add_argument("--so", default="")
    a = ap.parse_args()
    SO[:] = [x for x in a.so.split(",") if x]
    os.makedirs(a.dir, exist_ok=True)
    b.carrega(a.imgT, a.vo)
    K = fv.K
    TS = alvos(K)
    for x in TS:
        x["soma"] = np.zeros((FH, FW, 3), np.float64)
        x["peso"] = np.zeros((FH, FW), np.float64)
        x["n"] = 0
        x["so_m"] = caixa_mask(x["so"]) if "so" in x else None
    TM = tela_mask()
    k5 = np.ones((11, 11), np.uint8)
    usados = 0
    for n, img in b.todos(a.video):
        t = n / b.FPS
        ativos = [x for x in TS if any(t0 <= t < t1 for t0, t1 in x["jan"]) and n % x.get("passo", PASSO) == 0
                  and (not SO or x["nome"] in SO)]
        if not ativos:
            continue
        M, s = b.matriz(t)
        flat = cv2.warpAffine(img.astype(np.float32), M, (FW, FH), flags=cv2.INTER_LANCZOS4 | cv2.WARP_INVERSE_MAP,
                              borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0))
        dentro = cv2.warpAffine(np.ones((b.H, b.W), np.float32), M, (FW, FH),
                                flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderValue=0)
        dentro = cv2.erode((dentro > 0.999).astype(np.uint8), np.ones((7, 7), np.uint8)).astype(np.float32)

        def fx(c, t_):
            fv.efeitos(c, t_)
            fv.reflexo(c, t_)
        cfx, afx = render_flat(fx, t)
        _, av = render_flat(fv.tela, t)
        top = render_top(t)
        atop = cv2.warpAffine(top.astype(np.float32) / 255, M, (FW, FH),
                              flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderValue=0)
        livre_top = (cv2.dilate(atop, k5) < 0.004).astype(np.float32)
        livre = livre_top * (cv2.dilate(av, k5) < 0.004)
        afx_d = cv2.dilate(afx, np.ones((7, 7), np.uint8))
        lim = np.clip(1 - afx, 0.05, 1)[..., None]
        limpa = (flat - cfx * 255) / lim
        w0 = TM * dentro * (1 - afx_d) ** 2 * s ** 2
        w0[afx_d > 0.7] = 0
        for x in ativos:
            wx = w0 * (livre_top if x.get("sem_av") else livre)
            if x["so_m"] is not None:
                wx *= x["so_m"]
            for box, ta, tb in x.get("exclui", []):
                if ta <= t < tb:
                    x0, y0, x1, y1 = box
                    wx[max(0, y0):y1, max(0, x0):x1] = 0
            x["soma"] += limpa * wx[..., None]
            x["peso"] += wx
            x["n"] += 1
        usados += 1
        if usados % 50 == 0:
            print("quadros usados:", usados, "t", round(t, 2), flush=True)
    for x in TS:
        if SO and x["nome"] not in SO:
            continue
        p = x["peso"]
        img = x["soma"] / np.maximum(p, 1e-9)[..., None]
        np.save(os.path.join(a.dir, f"{x['nome']}_img.npy"), img.astype(np.float32))
        np.save(os.path.join(a.dir, f"{x['nome']}_peso.npy"), p.astype(np.float32))
        alvo = x["so_m"] if x["so_m"] is not None else TM
        falta = (alvo > 0) & (p < 0.02)
        print(f"{x['nome']}: {x['n']} quadros, sem dado {int(falta.sum())} px")
        cv2.imwrite(os.path.join(a.dir, f"{x['nome']}_bruta.png"), np.clip(img + 0.5, 0, 255).astype(np.uint8))


if __name__ == "__main__":
    main()
