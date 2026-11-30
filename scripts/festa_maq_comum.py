"""Cúria Festa na maquininha: o que festa_maq_telas.py e festa_maq_video.py dividem (a tela plana e a conversão das
coordenadas do vídeo do celular para ela)."""
import cv2
import numpy as np

FW, FH = 936, 1944            # tela plana (a mesma proporção da tela da moldura)
SRC_W, SRC_H = 480, 1068      # vídeo do celular
SRC_Y0, SRC_Y1 = 32, 1012     # o app, sem a barra de status (0-31) e sem a de navegação do Android (1012-1067)
CW, CH = 926, 1891            # o app ampliado 1,93x
CX0, CY0 = (FW - CW) // 2, FH - CH   # 5 px de cada lado e 53 px no topo (o entalhe da câmera da moldura)


def plana(src):
    """Quadro do celular (RGB, 480x1068) -> tela plana: sem as barras do Android, ampliado com um leve reforço de
    nitidez; as laterais repetem a borda e o topo (atrás do entalhe) repete a primeira linha do app."""
    a = src[SRC_Y0:SRC_Y1]
    up = cv2.resize(a, (CW, CH), interpolation=cv2.INTER_LANCZOS4)
    blur = cv2.GaussianBlur(up, (0, 0), 1.5)
    up = np.clip(up.astype(np.float32) * 1.35 - blur.astype(np.float32) * 0.35, 0, 255).astype(np.uint8)
    out = np.empty((FH, FW, 3), np.uint8)
    out[CY0:, CX0:CX0 + CW] = up
    out[CY0:, :CX0] = up[:, :1]
    out[CY0:, CX0 + CW:] = up[:, -1:]
    topo = out[CY0:CY0 + 3].astype(np.float32).mean(0)
    topo = cv2.blur(topo[None], (21, 1), borderType=cv2.BORDER_REPLICATE)[0]
    out[:CY0] = np.clip(topo + 0.5, 0, 255).astype(np.uint8)[None]
    return out


def sp(x, y):
    """Ponto do vídeo do celular -> tela plana."""
    return CX0 + x * CW / SRC_W, CY0 + (y - SRC_Y0) * CH / (SRC_Y1 - SRC_Y0)


def sr(x0, y0, x1, y1):
    """Retângulo do vídeo do celular -> tela plana."""
    a, b = sp(x0, y0)
    c, d = sp(x1, y1)
    return (a, b, c, d)
