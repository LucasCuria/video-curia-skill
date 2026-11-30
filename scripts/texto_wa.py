"""Texto do WhatsApp copiado da própria gravação: separa as linhas de um balão em componentes (cada linha só com as
suas letras, sem os acentos da linha de baixo nem as pernas da linha de cima), corta palavras e letras e monta texto
novo com elas. A fonte do WhatsApp (Roboto) não está instalada; assim o texto novo é idêntico ao da tela."""
import numpy as np
from scipy import ndimage as ni


class Linha:
    """Uma linha de texto claro sobre o fundo liso de um balão. B = linha de base (y), x0..x1 = faixa horizontal."""

    def __init__(self, img, B, x0, x1, texto, bg, ink, topo=22, baixo=7):
        self.texto, self.B, self.x0 = texto, B, x0
        y0, y1 = int(B - topo), int(B + baixo)
        crop = img[y0:y1, x0:x1].astype(np.float32)
        v = np.asarray(ink, np.float32) - np.asarray(bg, np.float32)
        A = np.clip(((crop - bg) @ v) / (v @ v), 0, 1)
        lab, n = ni.label(A > 0.12, structure=np.ones((3, 3)))
        nucleo = slice(topo - 12, topo - 1)          # faixa da altura-x (linhas de B-12 a B-2)
        keep = np.zeros(n + 1, bool)
        objs = ni.find_objects(lab)
        for i, sl in enumerate(objs, 1):
            ys, xs = sl
            no_nucleo = (lab[nucleo, xs] == i).any()
            toca_topo = ys.start == 0
            if no_nucleo and not toca_topo:
                keep[i] = True
            elif no_nucleo and toca_topo:
                # letra alta (com acento ou maiúscula) que encosta no topo da faixa: só fica se a maior parte está aqui
                keep[i] = (lab[topo - 16:, xs] == i).sum() > 0.6 * (lab[:, xs] == i).sum()
        # acentos: pequenos, inteiros acima do núcleo, logo acima de uma letra que ficou
        for i, sl in enumerate(objs, 1):
            if keep[i]:
                continue
            ys, xs = sl
            if ys.start > 0 and ys.stop <= topo - 10 and (ys.stop - ys.start) <= 7:
                baixo_ = lab[ys.stop:ys.stop + 6, max(0, xs.start - 1):xs.stop + 1]
                if any(keep[j] for j in np.unique(baixo_) if j):
                    keep[i] = True
        # vírgula, ponto e cedilha: pequenos, começando perto da linha de base (os acentos da linha de baixo começam
        # mais embaixo), logo depois de uma letra que ficou ou embaixo dela
        for i, sl in enumerate(objs, 1):
            if keep[i]:
                continue
            ys, xs = sl
            if topo - 5 <= ys.start <= topo + 1 and (ys.stop - ys.start) <= 9 and (xs.stop - xs.start) <= 6:
                viz = lab[max(0, ys.start - 8):ys.stop, max(0, xs.start - 6):xs.stop + 1]
                if any(keep[j] for j in np.unique(viz) if j and j != i):
                    keep[i] = True
        mask = keep[lab]
        # suaviza a máscara (as bordas da letra ficam com o alfa original)
        mask = ni.binary_dilation(mask, iterations=1) & (A > 0.02)
        self.A = A * mask
        self.y0 = y0
        self.topo = topo

    def colunas(self):
        cols = self.A.max(0) > 0.12
        d = np.diff(np.concatenate([[0], cols.astype(int), [0]]))
        return list(zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]))

    def palavras(self):
        """Palavras da linha: os maiores vãos entre trechos de tinta são os espaços."""
        rs = self.colunas()
        ws = self.texto.split(" ")
        gaps = [b[0] - a[1] for a, b in zip(rs, rs[1:])]
        idx = sorted(sorted(range(len(gaps)), key=lambda i: -gaps[i])[:len(ws) - 1])
        if len(ws) > 1:
            menor_espaco = min(gaps[i] for i in idx)
            outros = [g for k, g in enumerate(gaps) if k not in idx]
            assert not outros or menor_espaco > max(outros), \
                f"'{self.texto}': espaço {menor_espaco} não é maior que os vãos entre letras {max(outros)}"
        cortes = [0] + [i + 1 for i in idx] + [len(rs)]
        out = []
        for w, (a, b) in zip(ws, zip(cortes, cortes[1:])):
            xa, xb = rs[a][0], rs[b - 1][1]
            out.append((w, self.A[:, xa:xb].copy(), self.x0 + xa))
        self.espaco = float(np.median([rs[i + 1][0] - rs[i][1] for i in idx])) if idx else 6.0
        return out


_REF = None


def _larguras_ref(palavra):
    """Larguras de avanço de cada letra numa fonte de referência (Arial), só para prever onde caem os cortes."""
    global _REF
    if _REF is None:
        from PIL import ImageFont
        _REF = ImageFont.truetype("arial.ttf", 100)
    return [_REF.getlength(ch) for ch in palavra]


def letras(A, palavra):
    """Corta as letras de uma palavra (alfa). Os cortes são previstos pelas larguras de uma fonte de referência
    (escaladas para a largura da palavra) e ajustados para a coluna com menos tinta perto de cada previsão. Cada
    componente ligada vai inteira para a letra onde está a maior parte dela (assim "AT", que se encaixam sem se
    encostar, saem certos, e os acentos e a cedilha vão com a sua letra); só uma componente que atravessa um corte
    (letras que se encostam) é dividida nas colunas do corte. Cada pixel de tinta vai para a letra mais próxima.
    Devolve {letra: alfa recortado na caixa da letra} e as caixas de tinta (x0, x1) na palavra."""
    n = len(palavra)
    p = A.max(0)
    cols = np.nonzero(p > 0.12)[0]
    if len(cols) == 0:
        return {}, []
    x0, x1 = int(cols.min()), int(cols.max()) + 1
    ref = np.array(_larguras_ref(palavra))
    prev = x0 + np.cumsum(ref)[:-1] * (x1 - x0) / ref.sum()
    cortes = []
    for b in prev:
        a, z = int(round(b)) - 4, int(round(b)) + 5
        a, z = max(a, x0 + 1), min(z, x1 - 1)
        if cortes:
            a = max(a, cortes[-1] + 2)
        seg = p[a:z]
        vazio = np.nonzero(seg <= 0.12)[0]
        if len(vazio):                              # um vão: o meio do vão mais perto da previsão
            grupos_v = np.split(vazio, np.nonzero(np.diff(vazio) > 1)[0] + 1)
            g = min(grupos_v, key=lambda g: abs(a + g.mean() - b))
            cortes.append(int(round(a + g.mean())))
        else:
            cortes.append(a + int(np.argmin(seg)))
    lim = [x0] + cortes + [x1]
    xx = np.arange(A.shape[1])
    letra_col = np.clip(np.searchsorted(np.array(cortes), xx, side="right"), 0, n - 1)
    lab, nc = ni.label(A > 0.12, structure=np.ones((3, 3)))
    gid = np.zeros(A.shape, np.int32)
    for i, (ys, xs) in enumerate(ni.find_objects(lab), 1):
        m = lab == i
        donos = letra_col[np.nonzero(m)[1]]
        cont = np.bincount(donos, minlength=n)
        if cont.max() >= 0.8 * cont.sum():
            gid[m] = int(np.argmax(cont)) + 1
        else:                                       # atravessa um corte: divide pelas colunas
            gid[m] = (letra_col[None, :].repeat(A.shape[0], 0)[m]) + 1
    caixas = []
    for k in range(1, n + 1):
        cs = np.nonzero((gid == k).any(0))[0]
        if len(cs) == 0:
            return {}, []
        caixas.append((int(cs.min()), int(cs.max()) + 1))
    # cada pixel de tinta vai para a letra mais próxima (leva a borda suave junto)
    _, (iy, ix) = ni.distance_transform_edt(gid == 0, return_indices=True)
    perto = gid[iy, ix]
    out = {}
    for k, (ch, (x0, x1)) in enumerate(zip(palavra, caixas), 1):
        g = A * (perto == k)
        out[ch] = g[:, max(0, x0 - 1):min(A.shape[1], x1 + 1)].copy()
    return out, caixas


class Atlas:
    """Palavras e letras disponíveis, todas com a mesma altura de faixa (topo acima da base) e a base alinhada."""

    def __init__(self, topo=22, baixo=7):
        self.topo, self.baixo = topo, baixo
        self.pal, self.let = {}, {}
        self.gap_letra = 1.5
        self.espaco = 6.0
        self.kern = {}                  # ajuste do vão por par de letras (px)
        self._cache = {}

    def add_linha(self, ln):
        for w, A, x in ln.palavras():
            self.pal.setdefault(w, A)
        self.espaco = ln.espaco

    def add_letras(self, palavra, A):
        d, rs = letras(A, palavra)
        for ch, g in d.items():
            self.let.setdefault(ch, g)
        return bool(d)

    def bloco(self, token):
        """Alfa de uma palavra: a palavra inteira se existe; senão montada letra a letra."""
        if token in self.pal:
            return self.pal[token]
        if token in self._cache:
            return self._cache[token]
        partes = []
        for ch in token:
            assert ch in self.let, f"letra '{ch}' não disponível para '{token}'"
            partes.append(self.let[ch])
        h = partes[0].shape[0]
        # cada letra foi recortada com 1 px de folga de cada lado: o vão de tinta a tinta é gap_letra (+ ajuste do par)
        xs, x = [], 0
        for i, p in enumerate(partes):
            if i:
                par = token[i - 1] + token[i]
                x += int(round(self.gap_letra + self.kern.get(par, 0.0))) - 2
            xs.append(x)
            x += p.shape[1]
        out = np.zeros((h, max(x, 1)), np.float32)
        for p, x0 in zip(partes, xs):
            reg = out[:, x0:x0 + p.shape[1]]
            np.maximum(reg, p[:, :reg.shape[1]], out=reg)
        self._cache[token] = out
        return out

    def largura(self, token):
        return self.bloco(token).shape[1]

    # o espaço é medido de tinta a tinta; antes de letras que começam com uma ponta fina embaixo ou com um gancho
    # (o J, o v) o vão de tinta fica menor, como na fonte
    AJUSTE_ESPACO = {"J": -2.0, "v": -1.0}

    def espaco_antes(self, token):
        return self.espaco + self.AJUSTE_ESPACO.get(token[0], 0.0)

    def quebra(self, tokens, largura_max, x_ini=0.0):
        """Quebra uma lista de palavras em linhas que cabem em largura_max (a 1ª começa em x_ini)."""
        linhas, atual, x = [], [], x_ini
        for t in tokens:
            w = self.largura(t)
            if atual and x + self.espaco_antes(t) + w > largura_max:
                linhas.append(atual)
                atual, x = [t], w
            else:
                x += (self.espaco_antes(t) if atual else 0) + w
                atual.append(t)
        if atual:
            linhas.append(atual)
        return linhas

    def posicoes(self, tokens, x):
        """x de cada palavra numa linha que começa em x."""
        out = []
        for i, t in enumerate(tokens):
            if i:
                x += self.espaco_antes(t)
            out.append(x)
            x += self.largura(t)
        return out

    def escreve(self, img, tokens, x, B, ink):
        """Escreve as palavras na imagem (RGB float) a partir de x, com a base em B."""
        for t, xt in zip(tokens, self.posicoes(tokens, x)):
            A = self.bloco(t)
            y0 = int(B - self.topo)
            h, w = A.shape
            xi = int(round(xt))
            reg = img[y0:y0 + h, xi:xi + w]
            a = A[:reg.shape[0], :reg.shape[1], None]
            reg[:] = reg * (1 - a) + np.asarray(ink, np.float32) * a
        return x
