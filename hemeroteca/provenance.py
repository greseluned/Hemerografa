"""Con qué se hizo cada lectura automática, para poder repetirla o explicarla."""
import json

from . import __version__


def reading(engine, accents, rows):
    """Datos que se guardan con una lectura automática. `rows` son las imágenes leídas, con sus ajustes."""
    return json.dumps({'motor': engine, 'imagenes': [r['id'] for r in rows], 'programa': __version__, 'tildes': bool(accents),
                       'ajustes': {r['id']: {'edicion': json.loads(r['edit'] or '{}'), 'zonas': json.loads(r['zones'] or '[]')} for r in rows}}, ensure_ascii=False)


def describe(detail):
    """«RapidOCR 3.10.1, Hemerógrafa 1.11.0». Vacío si no se anotó nada."""
    try:
        d = json.loads(detail or '{}')
    except ValueError:
        return ''
    return ', '.join(x for x in (d.get('motor'), d.get('programa') and 'Hemerógrafa ' + d['programa']) if x)
