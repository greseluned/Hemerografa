"""Créditos y logos institucionales."""
import io

AUTHOR = 'Rocío Ortuño Casanova'
LOGOS = {'linhd': 'LINHD', 'gresel': 'GRESEL', 'uned': 'UNED', 'inhdie': 'Grupo INHDIE', 'ministerio': 'Ministerio, Unión Europea y AEI'}
FUNDING = ('Proyecto PID2023-151280OB-C22 financiado por el Ministerio de Ciencia, Innovación y Universidades del Gobierno de España, '
           'la Unión Europea y la Agencia Estatal de Investigación')
CITATION = f'{AUTHOR}. *Hemerógrafa: catálogo y análisis de textos en prensa histórica* [aplicación]. LINHD, UNED.'
KINDS = ('.png', '.webp', '.jpg', '.jpeg')


def logo(root, name):
    """El logo guardado en los datos tiene prioridad sobre el que trae el programa."""
    from pathlib import Path
    for folder in (root / 'logos', Path(__file__).with_name('logos')):
        for kind in KINDS:
            if (folder / (name + kind)).is_file():
                return str(folder / (name + kind))
    return None


def logos_html(root, sizes):
    """Los logos en fila, enteros y con su texto alternativo."""
    import base64
    import mimetypes
    from pathlib import Path
    out = []
    for key, width in sizes:
        path = logo(root, key)
        if path:
            kind = mimetypes.guess_type(path)[0] or 'image/webp'
            out.append(f'<img alt="{LOGOS[key]}" width="{width}" style="height:auto;max-width:100%" src="data:{kind};base64,{base64.b64encode(Path(path).read_bytes()).decode()}">')
    return '<div style="display:flex;flex-wrap:wrap;gap:28px;align-items:center">' + ''.join(out) + '</div>'


def save_logo(root, name, data):
    from PIL import Image
    assert name in LOGOS
    with Image.open(io.BytesIO(data)) as im:
        im = im.convert('RGBA')
        im.thumbnail((900, 500))
        out = io.BytesIO()
        im.save(out, 'PNG')
    folder = root / 'logos'
    folder.mkdir(exist_ok=True)
    for kind in KINDS:
        (folder / (name + kind)).unlink(missing_ok=True)
    (folder / (name + '.png')).write_bytes(out.getvalue())
