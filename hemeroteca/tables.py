"""Importar fichas desde una tabla CSV con las mismas columnas que exporta la aplicación."""
import csv
import io

from .db import KINDS, STATUS, now, parse_date, uid
from .places import COUNTRIES, locate
from .transfer import COLUMNS

PAPER = {'newspaper', 'city', 'country', 'newspaper_url'}
FIELDS = {label: key for key, label in COLUMNS}
BODY, ID, PARENT = 'Transcripción', 'Id', 'Id del texto que reproduce'
KNOWN = [ID, *FIELDS, PARENT, BODY]


def read(data):
    """Filas de un CSV separado por punto y coma, comas o tabuladores, en UTF-8 o en la codificación de Excel."""
    try:
        text = data.decode('utf-8-sig')
    except UnicodeDecodeError:
        text = data.decode('cp1252', 'replace')
    first = text.split('\n', 1)[0]
    mark = max(';,\t', key=first.count)
    return [{(k or '').strip(): (v or '').strip() if isinstance(v, str) else '' for k, v in r.items()} for r in csv.DictReader(io.StringIO(text, newline=''), delimiter=mark)]


def check(rows):
    """Lista de problemas, con el número de fila de la hoja de cálculo. Vacía si todo se puede importar."""
    if not rows:
        return ['La tabla no tiene filas.']
    if 'Título' not in rows[0]:
        return ['Falta la columna «Título». Los nombres de las columnas van en la primera fila.']
    problems, seen = [], set()
    for n, r in enumerate(rows, 2):
        if not r.get('Título'):
            problems.append(f'Fila {n}: falta el título.')
        if r.get('Tipo') and r['Tipo'] not in KINDS:
            problems.append(f"Fila {n}: el tipo «{r['Tipo']}» no existe. Valen: {', '.join(KINDS)}.")
        if r.get('Estado') and r['Estado'] not in STATUS:
            problems.append(f"Fila {n}: el estado «{r['Estado']}» no existe. Valen: {', '.join(STATUS)}.")
        if r.get('País') and r['País'] not in COUNTRIES:
            problems.append(f"Fila {n}: el país «{r['País']}» no está en la lista de la aplicación.")
        for column in ('Enlace al ejemplar', 'Enlace al periódico'):
            if r.get(column) and not r[column].startswith(('http://', 'https://')):
                problems.append(f'Fila {n}: «{column}» debe empezar por https:// o http://.')
        try:
            parse_date(r.get('Fecha', ''))
        except ValueError as exc:
            problems.append(f'Fila {n}: {exc}')
        if r.get(ID):
            if r[ID] in seen:
                problems.append(f'Fila {n}: el identificador «{r[ID]}» está repetido.')
            seen.add(r[ID])
    return problems


def load(db, rows, progress=None):
    """Añade las fichas y devuelve (añadidas, omitidas). Una ficha cuyo identificador ya existe no se toca."""
    problems = check(rows)
    if problems:
        raise ValueError(' '.join(problems[:5]))
    there = {t['id'] for t in db.texts()}
    added, skipped, parents = 0, 0, []
    for i, r in enumerate(rows):
        id = r.get(ID) or uid()
        if id in there:
            skipped += 1
            continue
        values = {key: r[label] for label, key in FIELDS.items() if r.get(label) and key not in PAPER | {'status'}}
        values.update(kind=r.get('Tipo') or 'otro', title=r['Título'], date=parse_date(r.get('Fecha', '')))
        paper = r.get('Periódico')
        if paper:
            found = db.find_newspaper(paper, r.get('Ciudad', ''))
            if not found:
                lat, lon = locate(r.get('Ciudad', ''), r.get('País', ''))
                found = {'id': db.insert('newspapers', name=paper, city=r.get('Ciudad', ''), country=r.get('País', ''), lat=lat, lon=lon, url=r.get('Enlace al periódico', ''))}
            values['newspaper_id'] = found['id']
        db.insert('texts', id=id, created=now(), updated=now(), **values)
        if r.get(BODY):
            db.save_body(id, r[BODY], r['Estado'] if r.get('Estado') in STATUS[1:] else 'por revisar')
        if r.get(PARENT):
            parents.append((id, r[PARENT]))
        there.add(id)
        added += 1
        if progress:
            progress((i + 1) / len(rows))
    for id, parent in parents:
        if parent in there and parent != id:
            db.update('texts', id, reprint_of=parent)
    return added, skipped
