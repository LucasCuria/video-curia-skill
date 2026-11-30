#!/usr/bin/env python3
"""Logo do Cúria Zap (CURIAZAP.png, 1272x616) separada em partes, para a animação: o símbolo (anéis, estrela e as duas
figuras, o mesmo da logo do Cúria Online), "curia", "zap", os dois balões (o laranja, com as linhas vazadas, e o
marinho, com os três pontos) e "Chat de Autoatendimento". Cada parte vira uma máscara (zs_*.png) do tamanho da imagem;
zap.json guarda as caixas, o círculo, as cabeças, o cruzamento dos braços e os três pontos do balão marinho.

Uso:
  python zap_logo.py --zap CURIAZAP.png --dir prints_zap
"""
import argparse
import json
import os

import numpy as np
from PIL import Image
from scipy import ndimage as ni

import curia_marca as cm


def salva(m, path):
    Image.fromarray(np.clip(m * 255 + 0.5, 0, 255).astype(np.uint8), "L").save(path)


def caixa(m, thr=0.3):
    ys, xs = np.nonzero(m > thr)
    return [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]


def zap(path_z, out_dir):
    zn, zo, zw, _ = cm.tintas(path_z)
    partes, g = cm.simbolo(zn, zo, zw)
    H, W = zn.shape
    yy, xx = np.mgrid[0:H, 0:W]
    out = {f"zs_{k}": v for k, v in partes.items()}
    bal = (xx >= 930) * (yy >= 200) * (yy < 531)
    out.update(zs_curia=zn * (xx >= 400) * (yy < 200),
               zs_zap=zo * (xx >= 400) * (xx < 930) * (yy >= 200) * (yy < 531),
               zs_balao_o=zo * bal, zs_balao_n=zn * bal, zs_sub=zn * (yy >= 531))
    os.makedirs(out_dir, exist_ok=True)
    geo = dict(tamanho=[W, H], centro=list(g["centro"]), raio=g["raio"], cruza=list(g["cruza"]),
               cabeca_navy=list(g["cabeca_navy"]), cabeca_ouro=list(g["cabeca_ouro"]))
    for k, v in out.items():
        salva(v, os.path.join(out_dir, f"{k}.png"))
        geo[k] = caixa(v)
    # os três pontos do balão marinho (para "digitarem")
    lab, n = ni.label((zn * bal) > 0.5)
    pts = []
    for i in range(1, n + 1):
        ys, xs = np.nonzero(lab == i)
        if 150 < len(ys) < 3000 and np.ptp(ys) < 40 and np.ptp(xs) < 40:
            pts.append([float(xs.mean()), float(ys.mean()), float((np.ptp(ys) + np.ptp(xs)) / 4 + 0.5)])
    geo["pontos"] = sorted(pts)
    assert len(geo["pontos"]) == 3, geo["pontos"]
    with open(os.path.join(out_dir, "zap.json"), "w", encoding="utf-8") as fh:
        json.dump(geo, fh, indent=1, default=float)
    return geo


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--zap", required=True)
    ap.add_argument("--dir", default="prints_zap")
    args = ap.parse_args()
    print(json.dumps(zap(args.zap, args.dir), default=float))


if __name__ == "__main__":
    main()
