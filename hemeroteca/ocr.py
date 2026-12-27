"""Transcripción local con RapidOCR y orden de lectura por columnas.

RapidOCR incluye sus modelos: no hay que descargar nada más ni enviar las imágenes a ningún sitio.
"""
import threading
from dataclasses import dataclass
from importlib.metadata import version
from statistics import median

import cv2
import numpy as np

from .columns import ink_and_rules, spread
from .language import tidy_line

_engine = None
_lock = threading.Lock()
BAND, OVERLAP = 1500, 180


@dataclass
class Line:
    x0: float
    y0: float
    x1: float
    y1: float
    text: str
    score: float

    @property
    def h(self): return self.y1 - self.y0
    @property
    def w(self): return self.x1 - self.x0
    @property
    def cy(self): return (self.y0 + self.y1) / 2


def engine():
    global _engine
    if _engine is None:
        import logging
        from rapidocr import RapidOCR
        _engine = RapidOCR(params={'Global.use_cls': False, 'Global.text_score': 0.3, 'Global.max_side_len': 6000, 'Global.log_level': 'error',
                                   # Líneas muy juntas: sin dilatar la máscara no se funden con la vecina.
                                   'Det.use_dilation': False, 'Det.thresh': 0.45, 'Det.unclip_ratio': 1.6})
        logging.getLogger('RapidOCR').setLevel(logging.ERROR)
    return _engine


def _detect(bgr, read=True):
    """Lee la imagen por franjas para no perder letra pequeña en páginas grandes. Con read=False solo localiza las líneas."""
    pad = 30
    bgr = cv2.copyMakeBorder(bgr, pad, pad, pad, pad, cv2.BORDER_REPLICATE)
    height = bgr.shape[0]
    found, top = [], 0
    while True:
        bottom = min(height, top + BAND)
        result = engine()(bgr[top:bottom], use_det=True, use_cls=False, use_rec=read)
        earlier = list(found)  # solo puede repetirse lo ya leído en la franja anterior
        if result.boxes is not None and len(result.boxes) and (not read or result.txts):
            texts, scores = (result.txts, result.scores) if read else ([''] * len(result.boxes), [1.] * len(result.boxes))
            for box, text, score in zip(result.boxes, texts, scores):
                box = np.asarray(box, dtype=float) + [0, top]
                y0, y1 = box[:, 1].min(), box[:, 1].max()
                # Una línea cortada por el borde de la franja se lee entera en la franja vecina.
                if (top and y0 < top + 4) or (bottom < height and y1 > bottom - 4):
                    continue
                if not any(_same(box, other[0]) for other in earlier):
                    found.append((box, text, float(score)))
        if bottom == height:
            break
        top = bottom - OVERLAP
    return [(box - pad, text, score) for box, text, score in found]


def _same(a, b):
    ax0, ay0 = a.min(0); ax1, ay1 = a.max(0); bx0, by0 = b.min(0); bx1, by1 = b.max(0)
    inter = max(0, min(ax1, bx1) - max(ax0, bx0)) * max(0, min(ay1, by1) - max(ay0, by0))
    return inter > .5 * min((ax1 - ax0) * (ay1 - ay0), (bx1 - bx0) * (by1 - by0))


def read_lines(rgb):
    """Devuelve las líneas detectadas y la función que las devuelve a su sitio en la imagen original."""
    same = lambda x, y: (x, y)
    with _lock:
        scale, undo = 1.0, None
        image = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
        found = _detect(image, read=False)
        if found:
            height = median(_height(b) for b, _, _ in found)
            wide, undo, columns = spread(rgb, height)
            if height < 20:  # letra muy pequeña: se amplía
                scale = min(3.0, 26 / height, 6000 / wide.shape[1])
                scale = scale if scale > 1.2 else 1.0
            if columns or scale > 1:
                bigger = cv2.resize(wide, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC) if scale > 1 else wide
                image = cv2.cvtColor(bigger, cv2.COLOR_RGB2BGR)
            found = _detect(image)
    if not found:
        return [], same, 0
    lines, turn = _straight(found, scale)
    extra = _missing(image, lines, turn, scale)
    if extra:
        lines, turn = _straight(found + extra, scale)

    def original(x, y):
        x, y = np.array([x, y]) @ turn
        return (undo(x, y) if undo else x), y
    return lines, original, height


def _straight(found, scale):
    """Pasa las cajas a líneas, compensando la inclinación general."""
    long = [b for b, t, _ in found if len(t) > 8] or [b for b, _, _ in found]
    angle = median(np.arctan2(b[1][1] - b[0][1], b[1][0] - b[0][0]) for b in long)
    turn = np.array([[np.cos(angle), np.sin(angle)], [-np.sin(angle), np.cos(angle)]])
    lines = []
    for box, text, score in found:
        text = tidy_line(text)
        if not text or (_height(box) > 1.8 * np.linalg.norm(box[1] - box[0]) and len(text) < 4):
            continue
        p = (box / scale) @ turn.T
        # Los lados medios evitan que una línea algo torcida ocupe el alto de su vecina.
        lines.append(Line(p[[0, 3], 0].mean(), p[[0, 1], 1].mean(), p[[1, 2], 0].mean(), p[[2, 3], 1].mean(), text, score))
    return lines, turn


def _missing(image, lines, turn, scale):
    """Vuelve a leer los huecos en los que cabe una línea que no se ha detectado (papel curvado, líneas muy juntas)."""
    extra = []
    for block in reading_blocks(lines):
        rows = _rows(block)
        if len(rows) < 4:
            continue
        pitch = median(b.cy - a.cy for a, b in zip(rows, rows[1:]))
        left, right = min(r.x0 for r in rows), max(r.x1 for r in rows)
        for a, b in zip(rows, rows[1:]):
            if not 1.6 * pitch < b.cy - a.cy < 6 * pitch:
                continue
            tilt = .35 * pitch  # margen para líneas inclinadas
            corners = np.array([[left, a.cy], [right, a.cy], [right, b.cy], [left, b.cy]]) @ turn * scale
            x0, y0 = np.maximum(0, corners.min(0) - [.5 * pitch * scale, tilt * scale]).astype(int)
            x1, y1 = (corners.max(0) + [.5 * pitch * scale, tilt * scale]).astype(int)
            crop = image[y0:y1, x0:x1]
            size = median(r.h for r in rows) * scale
            gap = slice(int((a.y1 - a.cy + tilt) * scale), int((b.y0 - a.cy + tilt) * scale))
            if min(crop.shape[:2]) < 10 or gap.stop - gap.start < .4 * size:
                continue
            ink, _ = ink_and_rules(cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY), size)
            if (ink[gap] > 0).mean() < .07:  # blanco entre estrofas o párrafos
                continue
            for zoom in (1.5, 1.0, 2.0):
                new = []
                for box, text, score in _detect(cv2.resize(crop, None, fx=zoom, fy=zoom, interpolation=cv2.INTER_CUBIC)):
                    box = box / zoom + [x0, y0]
                    middle = ((box / scale) @ turn.T).mean(0)[1]
                    if score > .6 and len(text) > 2 and a.cy + .55 * pitch < middle < b.cy - .55 * pitch:
                        new.append((box, text, score))
                if new:
                    extra += new
                    break
    return extra


def _height(box):
    return float(np.linalg.norm(box[3] - box[0]))


def _gutters(lines, min_gap):
    """Huecos verticales que ninguna línea cruza, con texto suficiente a la misma altura en ambos lados."""
    cuts, right = [], None
    ordered = sorted(lines, key=lambda l: l.x0)
    for i, line in enumerate(ordered):
        if right is not None and line.x0 - right >= min_gap:
            a, b = ordered[:i], ordered[i:]
            shared = min(max(l.y1 for l in a), max(l.y1 for l in b)) - max(min(l.y0 for l in a), min(l.y0 for l in b))
            if len(a) >= 3 and len(b) >= 3 and shared > 2.5 * median(l.h for l in lines):
                cuts.append((right + line.x0) / 2)
        right = line.x1 if right is None else max(right, line.x1)
    return cuts


def reading_blocks(lines):
    """Ordena las líneas: titulares que cruzan la página y, entre ellos, columnas de izquierda a derecha."""
    if len(lines) < 6:
        return [sorted(lines, key=lambda l: l.cy)] if lines else []
    gap = .35 * median(l.h for l in lines)
    # Se apartan las líneas más anchas hasta que aparecen los pasillos entre columnas.
    ordered = sorted(lines, key=lambda l: -l.w)
    for removed in range(0, max(1, int(len(lines) * .4)) + 1):
        body = ordered[removed:]
        cuts = _gutters(body, gap)
        if cuts:
            break
    else:
        return [sorted(lines, key=lambda l: l.cy)]
    crossing = [l for l in lines if any(l.x0 < c - gap and l.x1 > c + gap for c in cuts)]
    rest = [l for l in lines if l not in crossing]
    blocks, y = [], float('-inf')
    for group in _stack(crossing) + [None]:
        limit = min(l.cy for l in group) if group else float('inf')
        band = [l for l in rest if y < l.cy <= limit]
        if band:
            edges = [float('-inf')] + cuts + [float('inf')]
            for a, b in zip(edges, edges[1:]):
                column = [l for l in band if a < (l.x0 + l.x1) / 2 <= b]
                if column:
                    # Un sector puede tener a su vez subcolumnas.
                    blocks += reading_blocks(column) if len(column) < len(lines) else [sorted(column, key=lambda l: l.cy)]
        if group:
            blocks.append(group)
            y = max(l.cy for l in group)
    return blocks


def _stack(lines):
    groups = []
    for line in sorted(lines, key=lambda l: l.cy):
        if groups and line.y0 - groups[-1][-1].y1 < 1.2 * max(line.h, groups[-1][-1].h):
            groups[-1].append(line)
        else:
            groups.append([line])
    return groups


def _rows(block):
    """Une los trozos de una misma línea impresa."""
    rows = []
    for line in block:
        last = rows[-1] if rows else None
        if last and min(line.y1, last.y1) - max(line.y0, last.y0) > .55 * min(line.h, last.h) and (line.x0 >= last.x1 - last.h or line.x1 <= last.x0 + last.h):
            a, b = sorted([last, line], key=lambda l: l.x0)
            rows[-1] = Line(a.x0, min(a.y0, b.y0), b.x1, max(a.y1, b.y1), a.text + ' ' + b.text, min(a.score, b.score))
        else:
            rows.append(line)
    return rows


def compose(blocks, keep_lines):
    """Monta el texto. En verso respeta cada línea; en prosa rehace los párrafos y las palabras cortadas."""
    pieces = []  # (texto, separación previa: 'párrafo' | 'seguido')
    for block in blocks:
        rows = _rows(block)
        pitch = median([b.cy - a.cy for a, b in zip(rows, rows[1:])]) if len(rows) > 1 else 0
        height = median(r.h for r in rows)
        left = float(np.percentile([r.x0 for r in rows], 25))
        right = float(np.percentile([r.x1 for r in rows], 80))
        for i, row in enumerate(rows):
            prev = rows[i - 1] if i else None
            if prev is None:
                # Principio de columna: el párrafo continúa salvo sangría o final claro en la anterior.
                fresh = not pieces or row.x0 - left > .7 * height or not _continues(pieces[-1][0], row.text) or len(rows) < 3
            else:
                space = pitch and row.cy - prev.cy > 1.38 * pitch
                fresh = (space and (keep_lines or prev.text[-1:] in '.!?:»"')) or (not keep_lines and (row.x0 - left > .7 * height or (prev.x1 < right - 2.5 * height and prev.text[-1:] in '.!?:»"')
                                                     or (max(row.h, prev.h) > 1.5 * min(row.h, prev.h) and not row.text[:1].islower())))
            pieces.append((row.text, fresh))
    text = ''
    for line, fresh in pieces:
        if not text:
            text = line
        elif fresh:
            text += '\n\n' + line
        elif keep_lines:
            text += '\n' + line
        elif text[-1] in '-¬' and line[:1].islower():
            text = text[:-1] + line
        else:
            text += ' ' + line
    return text


def _continues(before, after):
    return before[-1:] in '-,;' or (before[-1:] not in '.!?»":' and after[:1].islower())


def transcribe(rgb, zones=(), keep_lines=False):
    """Lee las zonas marcadas, en su orden. Sin zonas, lee la imagen entera."""
    h, w = rgb.shape[:2]
    areas = [(max(0, int(z['x'] * w)), max(0, int(z['y'] * h)), min(w, round((z['x'] + z['w']) * w)), min(h, round((z['y'] + z['h']) * h))) for z in zones] or [(0, 0, w, h)]
    blocks, frames, heights = [], [], []
    for x0, y0, x1, y1 in areas:
        if x1 - x0 < 8 or y1 - y0 < 8:
            continue
        lines, original, height = read_lines(np.ascontiguousarray(rgb[y0:y1, x0:x1]))
        heights += [height] * len(lines)
        for block in reading_blocks(lines):
            blocks.append(block)
            corners = [original(*p) for l in block for p in ((l.x0, l.y0), (l.x1, l.y0), (l.x0, l.y1), (l.x1, l.y1))]
            xs, ys = zip(*corners)
            frames.append((min(xs) + x0, min(ys) + y0, max(xs) + x0, max(ys) + y0))
    doubtful = [l.text for b in blocks for l in b if l.score < .88]
    return {'text': compose(blocks, keep_lines), 'blocks': blocks, 'frames': frames, 'height': median(heights) if heights else 0, 'doubtful': doubtful,
            'engine': 'RapidOCR ' + version('rapidocr')}


def draw_order(rgb, frames):
    """Dibuja sobre la imagen el orden en que se han leído los bloques."""
    out = rgb.copy()
    unit = max(1, round(max(rgb.shape[:2]) / 700))
    colours = [(13, 136, 120), (196, 88, 32)]
    for i, (x0, y0, x1, y1) in enumerate(frames):
        a, b = (int(x0), int(y0)), (int(x1), int(y1))
        colour = colours[i % 2]
        cv2.rectangle(out, a, b, colour, 2 * unit)
        cv2.circle(out, a, 13 * unit, colour, -1)
        (tw, th), _ = cv2.getTextSize(str(i + 1), cv2.FONT_HERSHEY_SIMPLEX, .55 * unit, 2 * unit)
        cv2.putText(out, str(i + 1), (a[0] - tw // 2, a[1] + th // 2), cv2.FONT_HERSHEY_SIMPLEX, .55 * unit, (255, 255, 255), 2 * unit, cv2.LINE_AA)
    return out
