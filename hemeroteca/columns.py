"""Separación de columnas en la propia imagen, antes de leer.

En la prensa el pasillo entre columnas suele ser más estrecho que un espacio grande entre palabras, y a menudo
solo lo marca un filete. Aquí se localizan esos pasillos, aunque estén inclinados o curvados, y se ensanchan
para que el lector no junte líneas de columnas distintas.
"""
import cv2
import numpy as np


def ink_and_rules(gray, h):
    """Tinta de las letras, por un lado, y filetes verticales, por otro."""
    block = max(15, int(2.5 * h) | 1)
    smooth = cv2.GaussianBlur(gray, (0, 0), max(.5, h / 28))
    ink = cv2.adaptiveThreshold(smooth, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, block, 14)
    thick = cv2.dilate(ink, np.ones((1, 3), np.uint8))
    rules = cv2.morphologyEx(thick, cv2.MORPH_OPEN, np.ones((max(9, int(2.2 * h)), 1), np.uint8))
    # Un filete es estrecho: las manchas anchas no cuentan.
    wide = cv2.morphologyEx(rules, cv2.MORPH_OPEN, np.ones((1, max(5, int(.8 * h))), np.uint8))
    rules = cv2.subtract(rules, cv2.dilate(wide, np.ones((3, 3), np.uint8)))
    rules = cv2.dilate(rules, np.ones((3, 3), np.uint8))
    return cv2.subtract(ink, rules), rules


def _lines(piece, h):
    """Cuántas líneas de texto hay en un trozo."""
    if not piece.size:
        return 0
    rows = piece.mean(1) > .03
    edges = np.flatnonzero(np.diff(np.concatenate([[0], rows.astype(np.int8), [0]])))
    return int(((edges[1::2] - edges[::2]) >= .2 * h).sum())


def find_gutters(gray, h):
    """Pasillos como listas de puntos (y, x), con y creciente."""
    H, W = gray.shape
    ink, rules = ink_and_rules(gray, h)
    ink, rules = (ink > 0).astype(np.float32), (rules > 0).astype(np.float32)
    band = min(H, int(round(5 * h)))
    step = max(1, int(round(1.25 * h)))
    if band < 3 * h or W < 12 * h:
        return []
    tops = list(range(0, H - band + 1, step))
    if tops[-1] != H - band:
        tops.append(H - band)
    need = max(2, int(round(.2 * h)))
    ys = np.arange(band)
    bands = []
    for top in tops:
        piece, lines = ink[top:top + band], rules[top:top + band]
        found = []
        for slope in np.linspace(-.09, .09, 13):
            shift = np.rint((ys - band / 2) * slope).astype(int)
            cols = np.arange(W)[None, :] + shift[:, None]
            valid = (cols >= 0) & (cols < W)
            cols = cols.clip(0, W - 1)
            profile = (np.take_along_axis(piece, cols, 1) * valid).mean(0)
            rule = (np.take_along_axis(lines, cols, 1) * valid).mean(0)
            clear = profile <= .035
            edges = np.flatnonzero(np.diff(np.concatenate([[0], clear.astype(np.int8), [0]])))
            for a, b in zip(edges[::2], edges[1::2]):
                if b - a < need or b - a > 6 * h:
                    continue
                # Texto a los dos lados, no un margen ni el final irregular de un verso.
                side = int(5 * h)
                left, right = profile[max(0, a - side):a], profile[b:b + side]
                if len(left) < 2 * h or len(right) < 2 * h or left.mean() < .06 or right.mean() < .06:
                    continue
                # Varias líneas a cada lado: un titular grande no tiene columnas.
                if min(_lines(piece[:, max(0, a - side):a], h), _lines(piece[:, b:b + side], h)) < 3:
                    continue
                strength = float(rule[max(0, a - 2):b + 2].max())
                found.append(((a + b) / 2, b - a, strength, slope))
        best = []
        for g in sorted(found, key=lambda g: -(g[1] + 3 * h * (g[2] > .35))):
            if all(abs(g[0] - o[0]) > 2.5 * h for o in best):
                best.append(g)
        bands.append((top + band / 2, best))
    tracks = []
    for y, found in bands:
        for x, width, strength, slope in found:
            near = [t for t in tracks if 0 < y - t[-1][0] <= 3.2 * step and abs(t[-1][1] + t[-1][4] * (y - t[-1][0]) - x) < 1.1 * h]
            point = (y, x, width, strength, slope)
            if near:
                min(near, key=lambda t: abs(t[-1][1] - x)).append(point)
            else:
                tracks.append([point])
    out = []
    for t in tracks:
        y0, y1 = t[0][0] - band / 2, t[-1][0] + band / 2
        ruled = np.median([p[3] for p in t]) > .35
        width = np.median([p[2] for p in t])
        # Sin filete hace falta más recorrido y más anchura, para no confundirlo con espacios alineados.
        enough = y1 - y0 >= (5 * h if ruled else 9 * h) and (ruled or width >= .75 * h)
        if enough:
            ys_, xs_ = [p[0] for p in t], [p[1] for p in t]
            first, last = t[0], t[-1]
            ys_ = [y0] + ys_ + [y1]
            xs_ = [first[1] - first[4] * band / 2] + xs_ + [last[1] + last[4] * band / 2]
            out.append((np.array(ys_), np.array(xs_), float(width)))
    # Dos trazos casi iguales a la misma altura son el mismo pasillo: queda el más largo.
    kept = []
    for t in sorted(out, key=lambda t: t[0][0] - t[0][-1]):
        if not any(abs(t[1].mean() - k[1].mean()) < 2.5 * h and t[0][0] < k[0][-1] and t[0][-1] > k[0][0] for k in kept):
            kept.append(t)
    return sorted(kept, key=lambda t: t[1].mean())


def _trim(ink, line, a, b, h, width):
    """Ajusta los extremos del pasillo: hasta la primera línea de texto que lo cruza, por arriba y por abajo."""
    H = ink.shape[0]
    core = min((b - a) / 2, 5 * h)  # la parte central ya se ha comprobado
    ends, half = [], max(1, int(.32 * width))
    for y, direction, limit in ((int(a + core), -1, a - 4 * h), (int(b - core), 1, b + 4 * h)):
        crossed, last = 0, y
        while 0 <= y < H and (y >= limit if direction < 0 else y <= limit):
            x = int(round(line[y]))
            crossed = crossed + 1 if ink[y, max(0, x - half):x + half + 1].any() else 0
            if crossed > max(2, .22 * h):
                break
            if not crossed:
                last = y
            y += direction
        ends.append(last)
    return ends[0], ends[1] + 1


def spread(rgb, h):
    """Devuelve la imagen con los pasillos ensanchados y una función que deshace el cambio en las coordenadas."""
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    gutters = find_gutters(gray, h)
    if not gutters:
        return rgb, lambda x, y: x, 0
    H, W = gray.shape
    ink, rules = ink_and_rules(gray, h)
    paper = np.median(rgb.reshape(-1, 3)[gray.reshape(-1) >= np.percentile(gray, 40)], axis=0).astype(np.uint8)
    base = rgb.copy()
    base[cv2.dilate(rules, np.ones((3, 3), np.uint8)) > 0] = paper
    extra = int(round(3 * h))
    cuts = []
    for ys, xs, width in gutters:
        path = np.interp(np.arange(H), ys, xs).clip(0, W - 1)
        a, b = _trim(ink, path, max(0, ys[0]), min(H, ys[-1]), h, width)
        line = np.full(H, np.nan)
        line[a:b] = path[a:b]
        cuts.append(line)
    out = np.full((H, W + extra * len(cuts), 3), paper, np.uint8)
    for y in range(H):
        places = sorted(int(round(c[y])) for c in cuts if not np.isnan(c[y]))
        start, offset = 0, 0
        for x in places + [W]:
            x = min(W, max(start, x))
            out[y, start + offset:x + offset] = base[y, start:x]
            start, offset = x, offset + extra
    def undo(x, y):
        row = min(H - 1, max(0, int(y)))
        places = sorted(c[row] for c in cuts if not np.isnan(c[row]))
        moved = 0
        for p in places:
            if x > p + moved + extra / 2:
                moved += extra
        return x - moved
    return out, undo, len(cuts)
