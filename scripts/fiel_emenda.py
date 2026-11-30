#!/usr/bin/env python3
"""Fiel Online: troca a vinheta (abertura "Cúria Online apresenta" e o bordão final) de um MP4 já pronto, sem as
prints originais. A linha do tempo nova é a antiga + D (LEAD_A 1,65 -> 1,85): os quadros do meio vêm do MP4 antigo
(atrasados D) e os da abertura e do encerramento são renderizados de novo pelo fiel_video.py, no tempo antigo
(t_antigo = t_novo - D), para o fundo e o balanço do celular baterem com o vídeo antigo nas emendas.

Rode com python -O (o fiel_video.py novo confere c_figuras >= 0,3 no tempo novo; aqui o tempo antigo começa em -D).

  python -O fiel_emenda.py extrai  --old OLD.mp4 --img IMG --vo VO
  python -O fiel_emenda.py compara --old OLD.mp4 --img IMG --vo VO --t 3.5,3.6 --dir PASTA
  python -O fiel_emenda.py render  --old OLD.mp4 --img IMG --vo VO --out NOVO.mp4 --wav TRILHA.wav
"""
import argparse
import math
import os
import subprocess
import sys
from multiprocessing import Pool

import cairo
import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import curia_video as cv  # noqa: E402
cv.FAM = "Montserrat"          # o render antigo do Fiel usou a Montserrat
import fiel_video as fv  # noqa: E402

W, H, FPS = fv.W, fv.H, fv.FPS
D = 0.2                       # o vídeo novo começa D antes (LEAD_A 1,85 em vez de 1,65)
DF = int(round(D * FPS))      # 12 quadros
C1_OLD = 3.60                 # até aqui (tempo antigo) a abertura é renderizada; depois, quadros antigos
EXTRAI_OLD = 53.70            # quadro antigo de onde sai a tela do celular (antes de o selo sair do canto)
TEX = None


def carrega(img, vo):
    fv.LEAD_A = 1.65
    fv.load_assets(img, None, vo)
    k = fv.K
    # marcos da abertura nova (como no fiel_video.py novo), no tempo antigo
    k["c_onda"] = fv.WX(fv.ABRE, "cúria") - 0.3
    k["c_toque"] = k["c_onda"] - 0.45
    k["c_figuras"] = k["c_toque"] - 0.7
    k["c_redemoinho"] = k["c_figuras"] - 0.4
    assert abs(k["c_figuras"] + D - 0.4) < 1e-6 and k["c_redemoinho"] + D >= -1e-9
    assert k["c_onda"] + fv.cm.ONDA_DUR <= k["voa"] and k["c_sub"] + 0.18 + 0.45 <= k["voa"]
    assert C1_OLD >= k["voa"] + 0.62
    global TEX
    p = os.path.join(img, "tela_final.png")
    if os.path.exists(p):
        TEX = cairo.ImageSurface.create_from_png(p)

        def tela(c, t):
            c.set_source_surface(TEX, 0, 0)
            c.get_source().set_filter(cairo.FILTER_BEST)
            c.paint()
        fv.tela = tela
        fv.efeitos = lambda c, t: None
        fv.reflexo = lambda c, t: None


def quadro_antigo(old, n):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", old, "-vf", f"select=eq(n\\,{n})", "-vframes", "1",
                        "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.uint8).reshape(H, W, 3)


def pose_matriz(t):
    x, y, s, r = fv.phone_pose(t)
    A = s * np.array([[math.cos(r), -math.sin(r)], [math.sin(r), math.cos(r)]])
    b = np.array([x, y]) - A @ np.array([fv.FCX, fv.FCY])
    return np.hstack([A, b[:, None]])


def extrai(a):
    n = int(round(EXTRAI_OLD * FPS))
    t = n / FPS
    assert t < fv.K["fim"] - 0.02
    img = quadro_antigo(a.old, n)
    M = pose_matriz(t)
    flat = cv2.warpAffine(img, M, (fv.FW, fv.FH), flags=cv2.INTER_LANCZOS4 | cv2.WARP_INVERSE_MAP,
                          borderMode=cv2.BORDER_REPLICATE)
    amt, sg = float(os.environ.get("AMT", "0.25")), float(os.environ.get("SIG", "1.6"))
    bl = cv2.GaussianBlur(flat.astype(np.float32), (0, 0), sg)
    flat = np.clip(flat + amt * (flat - bl), 0, 255).astype(np.uint8)   # a ida e a volta da escala suavizam
    out = np.dstack([flat, np.full(flat.shape[:2], 255, np.uint8)])
    cv2.imwrite(os.path.join(a.img, "tela_final.png"), out[..., :3])
    print("tela extraída do quadro", n, "t", round(t, 3), "pose", [round(v, 3) for v in fv.phone_pose(t)])


def render_old(t):
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    c = cairo.Context(surf)
    fv.frame(c, t)
    surf.flush()
    return np.ndarray((H, W, 4), np.uint8, surf.get_data())[..., :3].copy()


def compara(a):
    os.makedirs(a.dir, exist_ok=True)
    for s in a.t.split(","):
        t_old = float(s)
        n = int(round(t_old * FPS))
        ren = render_old(n / FPS)
        old = quadro_antigo(a.old, n)
        d = np.abs(ren.astype(int) - old.astype(int))
        mse = np.mean(d.astype(float) ** 2)
        psnr = 10 * math.log10(255 ** 2 / max(mse, 1e-9))
        ys, xs = np.nonzero(d.max(2) > 40)
        caixa = (xs.min(), ys.min(), xs.max(), ys.max()) if len(xs) else None
        dr = d[:, 1120:].astype(float)
        pr = 10 * math.log10(255 ** 2 / max(np.mean(dr ** 2), 1e-9))
        print(f"t_antigo={n / FPS:.3f} quadro={n} PSNR={psnr:.1f} dB (direita {pr:.1f})  média|d|={d.mean():.2f}  "
              f"px>40: {len(xs)}  caixa {caixa}")
        cv2.imwrite(os.path.join(a.dir, f"ren_{n}.png"), ren)
        cv2.imwrite(os.path.join(a.dir, f"old_{n}.png"), old)
        cv2.imwrite(os.path.join(a.dir, f"dif_{n}.png"), np.clip(d * 4, 0, 255).astype(np.uint8))


# ── render: quadros novos (tempo novo f/FPS) da abertura e do encerramento
def _init(img, vo):
    carrega(img, vo)


def _faixa(args):
    k, frames, path = args
    try:
        surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
        c = cairo.Context(surf)
        rng = np.random.default_rng(2300 + k)
        noise = [rng.integers(-1, 2, size=(H, W, 3), dtype=np.int16) for _ in range(3)]
        view = np.ndarray((H, W, 4), np.uint8, surf.get_data())
        with open(path, "wb") as fo:
            for f in frames:
                c.save()
                fv.frame(c, f / FPS - D)
                c.restore()
                surf.flush()
                px = view[..., :3].astype(np.int16)
                px += noise[f % 3]
                np.clip(px, 0, 255, out=px)
                fo.write(px.astype(np.uint8).tobytes())
        return 0
    except Exception:
        import traceback
        return traceback.format_exc()


X0, X1 = 3.50, 3.75           # abertura: do renderizado para o antigo (fusão da tela inteira), tempo antigo
E_FUSAO = 0.30                # encerramento: o lado direito passa do antigo para o renderizado antes do "fim"
E_COLUNA = 0.35               # e a coluna de texto (lado esquerdo, Gotham no antigo) vem do antigo até sumir
SEAM = (1080, 1120)           # costura entre a coluna (esquerda) e o celular/selo (direita)


def plano(f, kf):
    """(modo, peso) do quadro novo f: 'R' renderizado, 'O' antigo, 'A' fusão inteira, 'D' lado direito."""
    t = f / FPS - D
    if t < X0:
        return "R", 1.0
    if t < X1:
        return "A", 1.0 - float(cv.smooth((t - X0) / (X1 - X0)))   # peso do renderizado: de 1 a 0
    if t < kf - E_FUSAO:
        return "O", 0.0
    if t < kf:
        return "D", float(cv.smooth((t - (kf - E_FUSAO)) / E_FUSAO))
    if t < kf + E_COLUNA:
        return "D", 1.0
    return "R", 1.0


def render(a):
    nf_novo = int(round((fv.DUR + D) * FPS))
    kf = fv.K["fim"]
    old_nf = int(round(fv.DUR * FPS))
    planos = [plano(f, kf) for f in range(nf_novo)]
    assert max(f for f in range(nf_novo) if planos[f][0] != "R") - DF < old_nf
    from collections import Counter
    print(f"quadros novos: {nf_novo} | kf={kf:.3f} |", dict(Counter(p for p, _ in planos)), flush=True)
    todos = [f for f in range(nf_novo) if planos[f][0] != "O"]
    xs = np.arange(W, dtype=np.float32)
    mr = np.clip((xs - SEAM[0]) / (SEAM[1] - SEAM[0]), 0, 1)
    mr = (mr * mr * (3 - 2 * mr))[None, :, None]
    nw = a.workers
    lotes = [todos[i::nw] for i in range(nw)]
    paths = [os.path.join(a.tmp, f"lote_{i}.raw") for i in range(nw)]
    fsz = W * H * 3
    prontos = all(os.path.exists(p) and os.path.getsize(p) == len(l) * fsz for p, l in zip(paths, lotes))
    if a.reusa and prontos:
        print("reaproveitando os quadros já renderizados", flush=True)
    else:
        with Pool(nw, initializer=_init, initargs=(a.img, a.vo)) as pool:
            codes = pool.map(_faixa, [(i, lotes[i], paths[i]) for i in range(nw)])
        if any(codes):
            sys.exit("falha:\n" + "\n".join(str(x) for x in codes if x))
    onde = {}
    for i, lote in enumerate(lotes):
        for j, f in enumerate(lote):
            onde[f] = (i, j)
    arqs = [open(p, "rb") for p in paths]

    def ren(f):
        i, j = onde[f]
        arqs[i].seek(j * fsz)
        return arqs[i].read(fsz)

    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", a.old, "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                           stdout=subprocess.PIPE)
    enc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
                            "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", a.wav, "-map", "0:v", "-map", "1:a",
                            "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p",
                            "-profile:v", "high", "-x264-params", "aq-mode=3", "-c:a", "aac", "-b:a", "192k",
                            "-movflags", "+faststart", a.out], stdin=subprocess.PIPE)
    n_old = 0
    buf = None
    for f in range(nf_novo):
        modo, w_ = planos[f]
        if modo == "R":
            enc.stdin.write(ren(f))
            continue
        alvo = f - DF
        while n_old <= alvo:
            buf = dec.stdout.read(fsz)
            assert len(buf) == fsz, f"faltou o quadro antigo {n_old}"
            n_old += 1
        if modo == "O":
            enc.stdin.write(buf)
            continue
        o = np.frombuffer(buf, np.uint8).reshape(H, W, 3).astype(np.float32)
        r = np.frombuffer(ren(f), np.uint8).reshape(H, W, 3).astype(np.float32)
        k = w_ if modo == "A" else w_ * mr
        enc.stdin.write(np.clip(o + k * (r - o) + 0.5, 0, 255).astype(np.uint8).tobytes())
    enc.stdin.close()
    dec.stdout.close()
    dec.wait()
    assert enc.wait() == 0
    for f_ in arqs:
        f_.close()
    print("ok:", a.out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("modo", choices=("extrai", "compara", "render"))
    ap.add_argument("--old", required=True)
    ap.add_argument("--img", required=True)
    ap.add_argument("--vo", required=True)
    ap.add_argument("--t", default="")
    ap.add_argument("--dir", default=".")
    ap.add_argument("--out", default="")
    ap.add_argument("--wav", default="")
    ap.add_argument("--tmp", default=".")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--reusa", action="store_true", help="reaproveita os quadros renderizados em --tmp")
    a = ap.parse_args()
    carrega(a.img, a.vo)
    {"extrai": extrai, "compara": compara, "render": render}[a.modo](a)


if __name__ == "__main__":
    main()
