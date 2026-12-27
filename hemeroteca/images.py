"""Archivos e imágenes: fotos de móvil, escaneos, capturas y PDF."""
import hashlib
import io
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps

try:
    from pillow_heif import register_heif_opener
    register_heif_opener()  # fotos de iPhone
except ImportError:
    pass

TYPES = ['jpg', 'jpeg', 'png', 'heic', 'heif', 'webp', 'tif', 'tiff', 'bmp', 'pdf']
Image.MAX_IMAGE_PIXELS = 250_000_000


def add_file(store, text_id, data, name):
    """Guarda el archivo original sin alterarlo. Un PDF se convierte en una imagen por página."""
    pages = []
    if name.lower().endswith('.pdf'):
        import pypdfium2 as pdfium
        doc = pdfium.PdfDocument(data)
        try:
            for i in range(len(doc)):
                buffer = io.BytesIO()
                page = doc[i]
                scale = min(300 / 72, 6000 / max(page.get_size()))
                page.render(scale=scale).to_pil().convert('RGB').save(buffer, 'JPEG', quality=93)
                pages.append((buffer.getvalue(), f'{name} · pág. {i + 1}', '.jpg'))
        finally:
            doc.close()
    else:
        try:
            with Image.open(io.BytesIO(data)) as im:
                im.verify()
        except Exception:
            raise ValueError(f'«{name}» no es una imagen que se pueda abrir.') from None
        pages.append((data, name, Path(name).suffix.lower()))
    added = 0
    for blob, label, suffix in pages:
        digest = hashlib.sha256(blob).hexdigest()
        if store.one('SELECT id FROM images WHERE text_id=? AND sha256=?', text_id, digest):
            continue
        path = f'imagenes/{digest}{suffix}'
        target = store.root / path
        if not target.exists():
            target.write_bytes(blob)
        position = 1 + (store.one('SELECT max(position) AS p FROM images WHERE text_id=?', text_id)['p'] or 0)
        edit = {'clean': uneven_light(np.asarray(load(target)))}
        store.insert('images', text_id=text_id, path=path, sha256=digest, name=label, position=position, edit=json.dumps(edit))
        added += 1
    return added


def load(path):
    with Image.open(path) as im:
        im = ImageOps.exif_transpose(im)  # orientación con la que se hizo la foto
        if im.mode in ('RGBA', 'LA', 'P'):
            im = im.convert('RGBA')
            im = Image.alpha_composite(Image.new('RGBA', im.size, 'white'), im)
        elif im.mode.startswith('I'):
            im = Image.fromarray((np.asarray(im, dtype=np.float32) / 256).clip(0, 255).astype(np.uint8))
        return im.convert('RGB')


def background(gray):
    """Estima el papel (sin la tinta) en pequeño, que es más rápido y basta."""
    small = cv2.resize(gray, None, fx=min(1, 500 / max(gray.shape)), fy=min(1, 500 / max(gray.shape)), interpolation=cv2.INTER_AREA)
    paper = cv2.medianBlur(cv2.dilate(small, np.ones((7, 7), np.uint8)), 21)
    return cv2.resize(cv2.GaussianBlur(paper, (0, 0), 9), gray.shape[::-1], interpolation=cv2.INTER_LINEAR)


def uneven_light(rgb):
    paper = background(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY))
    low, high = np.percentile(paper, (5, 95))
    return bool(high - low > 45)


def clean_light(rgb):
    """Quita sombras y luz desigual dividiendo por el tono del papel."""
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    return cv2.cvtColor(cv2.divide(gray, background(gray), scale=235), cv2.COLOR_GRAY2RGB)


def find_page(rgb):
    """Propone las cuatro esquinas de la hoja (fracciones 0-1) si destaca sobre el fondo."""
    h, w = rgb.shape[:2]
    scale = 700 / max(h, w)
    small = cv2.GaussianBlur(cv2.resize(rgb, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA), (0, 0), 3)
    gray = cv2.cvtColor(small, cv2.COLOR_RGB2GRAY)
    _, mask = cv2.threshold(gray, 0, 255, cv2.THRESH_OTSU)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((25, 25), np.uint8))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if contours:
        page = cv2.convexHull(max(contours, key=cv2.contourArea))
        for tolerance in (.02, .04, .06):
            quad = cv2.approxPolyDP(page, tolerance * cv2.arcLength(page, True), True)
            if len(quad) == 4 and .3 < cv2.contourArea(quad) / gray.size < .97:
                p = quad.reshape(4, 2).astype(float) / [small.shape[1], small.shape[0]]
                total, diff = p.sum(1), p[:, 0] - p[:, 1]
                order = [total.argmin(), diff.argmax(), total.argmax(), diff.argmin()]
                if len(set(order)) == 4:
                    return p[order].clip(0, 1).tolist()
    return [[.02, .02], [.98, .02], [.98, .98], [.02, .98]]


def apply_edit(image, edit):
    """Giro, perspectiva y luz. El archivo original no cambia: solo se guardan los ajustes."""
    rgb = np.asarray(image)
    turns = int(edit.get('turns', 0)) % 4
    if turns:
        rgb = np.ascontiguousarray(np.rot90(rgb, -turns))
    if edit.get('corners'):
        h, w = rgb.shape[:2]
        src = (np.array(edit['corners'], dtype=np.float32) * [w, h]).astype(np.float32)
        side = lambda a, b: float(np.linalg.norm(src[a] - src[b]))
        W, H = round(max(side(0, 1), side(3, 2))), round(max(side(0, 3), side(1, 2)))
        if W > 20 and H > 20:
            dst = np.array([[0, 0], [W, 0], [W, H], [0, H]], dtype=np.float32)
            rgb = cv2.warpPerspective(rgb, cv2.getPerspectiveTransform(src, dst), (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    angle = float(edit.get('angle', 0))
    if angle:
        h, w = rgb.shape[:2]
        m = cv2.getRotationMatrix2D((w / 2, h / 2), -angle, 1)
        W, H = int(abs(h * m[0, 1]) + abs(w * m[0, 0])), int(abs(h * m[0, 0]) + abs(w * m[0, 1]))
        m[:, 2] += [(W - w) / 2, (H - h) / 2]
        rgb = cv2.warpAffine(rgb, m, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    if edit.get('clean'):
        rgb = clean_light(rgb)
    return rgb


def jpeg(rgb, longest=1700, quality=85):
    scale = min(1, longest / max(rgb.shape[:2]))
    if scale < 1:
        rgb = cv2.resize(rgb, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    return cv2.imencode('.jpg', cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, quality])[1].tobytes()
