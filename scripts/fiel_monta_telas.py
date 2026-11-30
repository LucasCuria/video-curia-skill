#!/usr/bin/env python3
"""Monta a pasta de telas do fiel_video.py (como a do fiel_telas.py) com as telas tiradas do vídeo (fiel_extrai_telas.py):
fundos desfocados, o modal e as folhas como camadas RGBA, o CPF digitado, o botão ativo e o cadastro preenchido.

  python fiel_monta_telas.py --bruto PASTA_DO_EXTRAI --base PASTA_COM_MARCA_E_TELAS_JSON --dir prints_fiel_video
"""
import argparse
import json
import os
import shutil
import sys

import cairo
import cv2
import numpy as np

FW, FH = 800, 1740
VEU = (42, 23, 15)            # (15, 23, 42) em BGR: o véu azul-ardósia do site
CAMPOS = [(83, 643, 717, 729), (83, 811, 717, 897), (83, 981, 717, 1065), (83, 1149, 717, 1235)]
F_CPF = (86, 1250, 340, 1318)
F_CONT = (60, 1556, 742, 1670)
OF_REG = [(55, 838, 398, 924), (60, 1190, 740, 1290), (50, 1368, 750, 1482), (55, 1495, 745, 1620)]


def rrect(c, x, y, w, h, r):
    import math
    r = min(r, w / 2, h / 2)
    c.new_sub_path()
    c.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    c.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    c.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    c.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    c.close_path()


def camada(a, box, raio, so_topo=False):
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


def carrega(d, nome, alvo=None, nitidez=0.35):
    img = np.load(os.path.join(d, f"{nome}_img.npy"))
    p = np.load(os.path.join(d, f"{nome}_peso.npy"))
    u8 = np.clip(img + 0.5, 0, 255).astype(np.uint8)
    falta = (p < 0.02).astype(np.uint8)
    if alvo is not None:
        falta &= alvo
    if falta.any():
        u8 = cv2.inpaint(u8, falta, 5, cv2.INPAINT_TELEA)
    if nitidez:   # a média de quadros reamostrados amacia um pouco
        f = u8.astype(np.float32)
        u8 = np.clip(f + nitidez * (f - cv2.GaussianBlur(f, (0, 0), 1.2)) + 0.5, 0, 255).astype(np.uint8)
    return u8, falta


def cola(dst, src, boxes):
    out = dst.copy()
    for x0, y0, x1, y1 in boxes:
        out[y0:y1, x0:x1] = src[y0:y1, x0:x1]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bruto", required=True)
    ap.add_argument("--base", required=True)
    ap.add_argument("--dir", required=True)
    a = ap.parse_args()
    os.makedirs(a.dir, exist_ok=True)
    for f in os.listdir(a.base):
        if f.startswith("cl") or f in ("curia_h.png", "logo_fiel.png", "telas.json"):
            shutil.copy(os.path.join(a.base, f), a.dir)

    def salva(nome, arr):
        cv2.imwrite(os.path.join(a.dir, f"{nome}.png"), arr)

    tela = np.zeros((FH, FW), np.uint8)
    tela[8:-8, 8:-8] = 1
    rel = {}
    for nome in ("pagina", "tipos", "oferta", "pix", "aprovacao", "confirmar", "nao_encontrado"):
        alvo = tela.copy()
        if nome == "confirmar":       # só o cartão do modal importa (o fundo vem do oferta_ok desfocado)
            alvo[:] = 0
            alvo[564:1218, 31:771] = 1
        if nome == "nao_encontrado":
            alvo[:815] = 0
        rel[nome] = carrega(a.bruto, nome, alvo)
    pagina, tipos, oferta, pix, aprov = (rel[k][0] for k in ("pagina", "tipos", "oferta", "pix", "aprovacao"))
    salva("pagina", pagina)
    salva("tipos", tipos)
    salva("oferta", oferta)
    salva("pix", pix)
    salva("aprovacao", aprov)
    ok_reg = np.zeros((FH, FW), np.uint8)
    for x0, y0, x1, y1 in OF_REG:
        ok_reg[y0:y1, x0:x1] = 1
    of_ok, f_ok = carrega(a.bruto, "oferta_ok", ok_reg)
    oferta_ok = cola(oferta, of_ok, OF_REG)
    salva("oferta_ok", oferta_ok)
    salva("tipos_fundo", desfoca(tipos, 16, VEU, 0.5))
    salva("oferta_fundo", desfoca(oferta_ok, 16, VEU, 0.42))
    salva("confirmar", camada(rel["confirmar"][0], (31, 564, 771, 1218), 30))
    # identificação
    alvo = tela.copy()
    alvo[:860] = 0
    cpf, f_cpf = carrega(a.bruto, "cpf", alvo)
    salva("cpf", camada(cpf, (19, 860, 781, FH), 44, so_topo=True))
    m = np.zeros((FH, FW), np.uint8)
    x0, y0, x1, y1 = F_CPF
    m[y0:y1, x0:x1] = 1
    txt, f_txt = carrega(a.bruto, "cpf_texto", m)
    al = (m * 255).astype(np.uint8)
    salva("cpf_texto", np.dstack([txt, al]))
    m2 = np.zeros((FH, FW), np.uint8)
    x0, y0, x1, y1 = F_CONT
    m2[y0:y1, x0:x1] = 1
    at, f_at = carrega(a.bruto, "cpf_ativo", m2)
    salva("cpf_ativo", camada(cola(cpf, at, [F_CONT]), (19, 860, 781, FH), 44, so_topo=True))
    salva("nao_encontrado", camada(rel["nao_encontrado"][0], (19, 815, 781, FH), 44, so_topo=True))
    # cadastro: o campo Nome nunca aparece vazio no vídeo (a digitação começa antes de a folha parar): vem do
    # Sobrenome, que tem o mesmo desenho
    alvo = tela.copy()
    alvo[:106] = 0
    c0 = CAMPOS[0]
    alvo[c0[1] - 4:c0[3] + 4, c0[0] - 4:c0[2] + 4] = 0
    cad, f_cad = carrega(a.bruto, "cadastro", alvo)
    # Nome e Sobrenome vazios: o do Nome da Mãe (limpo; os dois de cima ficam com rastro dos destaques), com a metade
    # de cima alinhada pela borda de cima e a de baixo pela de baixo, e as emendas esfumadas
    sx0, sy0, sx1, sy1 = CAMPOS[2]
    for tx0, ty0, tx1, ty1 in CAMPOS[:2]:
        m = 10
        meio = (ty0 + ty1) // 2
        novo = cad.astype(np.float32).copy()
        for r in range(ty0 - m, ty1 + m):
            rs = sy0 + (r - ty0) if r < meio else sy1 - (ty1 - r)
            novo[r, tx0 - m:tx1 + m] = cad[rs, sx0 - m:sx1 + m]
        h, w = ty1 - ty0 + 2 * m, tx1 - tx0 + 2 * m
        yy, xx = np.mgrid[0:h, 0:w]
        d = np.minimum(np.minimum(yy, h - 1 - yy), np.minimum(xx, w - 1 - xx)).astype(np.float32)
        al = np.clip(d / 6, 0, 1)[..., None]
        reg = (slice(ty0 - m, ty1 + m), slice(tx0 - m, tx1 + m))
        cad[reg] = np.clip(novo[reg] * al + cad[reg].astype(np.float32) * (1 - al) + 0.5, 0, 255).astype(np.uint8)
    salva("cadastro", camada(cad, (0, 106, 800, FH), 42, so_topo=True))
    m3 = np.zeros((FH, FW), np.uint8)
    for x0_, y0_, x1_, y1_ in CAMPOS:
        m3[y0_ - 4:y1_ + 4, x0_ - 4:x1_ + 4] = 1
    ch, f_ch = carrega(a.bruto, "cadastro_cheio", m3)
    salva("cadastro_cheio", camada(cola(cad, ch, [(c[0] - 4, c[1] - 4, c[2] + 4, c[3] + 4) for c in CAMPOS]),
                                   (0, 106, 800, FH), 42, so_topo=True))
    print("pixels refeitos por inpainting:", {k: int(v[1].sum()) for k, v in rel.items()},
          dict(oferta_ok=int(f_ok.sum()), cpf=int(f_cpf.sum()), cpf_texto=int(f_txt.sum()), cpf_ativo=int(f_at.sum()),
               cadastro=int(f_cad.sum()), cadastro_cheio=int(f_ch.sum())))


if __name__ == "__main__":
    main()
