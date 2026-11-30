#!/usr/bin/env python3
"""Carrega o fiel_video em 16:9 (linha do tempo nova) e utilidades para tirar a tela plana dos quadros do MP4."""
import math, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, cv2
import curia_video as cv
cv.FAM = "Montserrat"
import fiel_video as fv

W, H, FPS = fv.W, fv.H, fv.FPS


def carrega(img, vo):
    fv.load_assets(img, None, vo)


def quadro(video, n):
    """O quadro n (busca exata pelo tempo)."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{n / FPS:.5f}", "-i", video, "-frames:v", "1",
                        "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.uint8).reshape(H, W, 3)


def todos(video):
    """Todos os quadros, em ordem: (n, img BGR)."""
    r = subprocess.Popen(["ffmpeg", "-v", "error", "-i", video, "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                         stdout=subprocess.PIPE)
    fsz = W * H * 3
    n = 0
    while True:
        b = r.stdout.read(fsz)
        if len(b) < fsz:
            break
        yield n, np.frombuffer(b, np.uint8).reshape(H, W, 3)
        n += 1
    r.stdout.close()
    r.wait()


def matriz(t):
    x, y, s, r = fv.phone_pose(t)
    A = s * np.array([[math.cos(r), -math.sin(r)], [math.sin(r), math.cos(r)]])
    b = np.array([x, y]) - A @ np.array([fv.FCX, fv.FCY])
    return np.hstack([A, b[:, None]]), s


def plana(img, t, interp=cv2.INTER_LANCZOS4):
    M, s = matriz(t)
    flat = cv2.warpAffine(img.astype(np.float32), M, (fv.FW, fv.FH), flags=interp | cv2.WARP_INVERSE_MAP,
                          borderMode=cv2.BORDER_CONSTANT, borderValue=(-1, -1, -1))
    return flat, s
