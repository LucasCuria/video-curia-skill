# Mede a fricativa de uma palavra da narração (ex.: "Cressol"): python fricativa.py a.mp3 ini fim b.mp3 ini fim
# "alto" = energia acima de 3,5 kHz; "grave" = 80-400 Hz (vibração da voz). "s" surdo: grave ~0; "z": grave alto.
import subprocess, sys
import numpy as np
def carrega(f):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", f, "-ac", "1", "-ar", "24000", "-f", "f32le", "-"],
                         capture_output=True, check=True, stdin=subprocess.DEVNULL).stdout
    return np.frombuffer(raw, np.float32)
for f, a, b in [(sys.argv[1], float(sys.argv[2]), float(sys.argv[3])), (sys.argv[4], float(sys.argv[5]), float(sys.argv[6]))]:
    x = carrega(f); sr = 24000
    seg = x[int(a * sr):int(b * sr)]
    n = int(0.01 * sr)
    print("==", f.split("/")[-1])
    linhas = []
    for i in range(0, len(seg) - n, n):
        fr = seg[i:i + n] * np.hanning(n)
        sp = np.abs(np.fft.rfft(fr, 2048)) ** 2
        fq = np.fft.rfftfreq(2048, 1 / sr)
        hi = sp[fq > 3500].sum(); lo = sp[(fq > 80) & (fq < 400)].sum(); tot = sp.sum() + 1e-12
        zcr = np.mean(np.abs(np.diff(np.sign(seg[i:i + n])))) / 2
        linhas.append((a + i / sr, hi / tot, lo / tot, zcr, 10 * np.log10(tot)))
    fric = [l for l in linhas if l[1] > 0.5]
    for l in linhas:
        print(f"  {l[0]:.2f} alto={l[1]:.2f} grave={l[2]:.3f} zcr={l[3]:.2f} {l[4]:5.1f}dB {'*' if l in fric else ''}")
    if fric:
        print(f"  fricativa: {len(fric)*10} ms, voz(grave) média={np.mean([l[2] for l in fric]):.3f}")
