"""Exportaciones, copias de seguridad e importación desde GRESEL."""
import csv
import hashlib
import io
import json
import re
import shutil
import sqlite3
import tempfile
import zipfile
from contextlib import closing
from pathlib import Path, PurePosixPath

from .db import VERSION, composers_of, now
from .references import BVPH, parse_reference
from .thesaurus import get
from .wikidata import ITEM
from .linkeddata import people as people_of, role_names, count
from .works import rows as works_of
from .language import LABELS, measure_themes, words

LA_VANGUARDIA = 'https://prensahistorica.mcu.es/es/consulta/registro.do?control=BVPH20160000757'
COLUMNS = [('kind', 'Tipo'), ('title', 'Título'), ('author', 'Autoría'), ('signature', 'Firma impresa'), ('relation', 'Relación'), ('newspaper', 'Periódico'),
           ('city', 'Ciudad'), ('country', 'País'), ('date', 'Fecha'), ('volume', 'Año del periódico'), ('number', 'Número'), ('page', 'Página'), ('section', 'Sección'),
           ('url', 'Enlace al ejemplar'), ('newspaper_url', 'Enlace al periódico'), ('archive', 'Biblioteca digital'),
           ('library', 'Archivo que conserva el ejemplar'), ('rights', 'Derechos'), ('reference', 'Referencia original'), ('notes', 'Notas'), ('status', 'Estado'), ('genre', 'Género musical'), ('origin', 'Original o traducción'), ('composer', 'Compositor'), ('score', 'Partitura')]


def csv_bytes(rows):
    out = io.StringIO(newline='')
    if rows:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]), delimiter=';')
        writer.writeheader()
        writer.writerows({k: str(v).replace('.', ',') if isinstance(v, float) else v for k, v in r.items()} for r in rows)
    return out.getvalue().encode('utf-8-sig')


def corpus_tables(store, texts):
    ids = {t['id'] for t in texts}
    titles = {t['id']: t['title'] for t in store.texts()}
    themes = store.rows('SELECT * FROM themes ORDER BY label')
    confirmed = {}
    for r in store.rows('SELECT x.text_id, t.label FROM text_themes x JOIN themes t ON t.id=x.theme_id ORDER BY t.label'):
        confirmed.setdefault(r['text_id'], []).append(r['label'])
    main, names, measures = [], {}, []
    authors = store.authors()
    concept = {t['label']: (get(t['uri']) or {'es': ''})['es'] for t in themes}
    link = {t['label']: t['uri'] or '' for t in themes}
    wikidata = lambda name: ITEM + authors[name]['qid'] if authors.get(name, {}).get('qid') else ''
    for t in texts:
        main.append({'Id': t['id'], **{label: t[key] or '' for key, label in COLUMNS}, 'Autoría en Wikidata': wikidata(t['author']), 'Compositor en Wikidata': ' | '.join(filter(None, map(wikidata, composers_of(t)))), 'Reproduce otro texto': titles.get(t['reprint_of'], ''), 'Id del texto que reproduce': t['reprint_of'] or '',
                     'Temas asignados': ', '.join(confirmed.get(t['id'], [])), 'Descriptores UNESCO': ' | '.join(link[x] for x in confirmed.get(t['id'], []) if link[x]), 'Palabras': len(words(t['body'])), 'Transcripción': t['body']})
        for m in measure_themes(t['body'], themes):
            if m['veces']:
                measures.append({'Id': t['id'], 'Título': t['title'], 'Fecha': t['date'], 'País': t['country'], 'Tema': m['tema'], 'Descriptor UNESCO': concept[m['tema']], 'URI UNESCO': link[m['tema']], 'Apariciones': m['veces'],
                                 'Por 1.000 palabras': m['por_mil'], 'Palabras encontradas': m['palabras'], 'Asignado': 'sí' if m['tema'] in confirmed.get(t['id'], []) else ''})
    by_id = {t['id']: t for t in texts}
    for e in store.entities(ids):
        names.setdefault((e['text_id'], e['label'], e['name']), []).append(e['surface'])
    name_rows = [{'Id': i, 'Título': by_id[i]['title'], 'Fecha': by_id[i]['date'], 'Nombre': name, 'Tipo': LABELS[label], 'Menciones': len(s),
                  'Formas en el texto': ' | '.join(sorted(set(s)))} for (i, label, name), s in names.items()]
    papers = [{'Periódico': n['name'], 'Ciudad': n['city'], 'País': n['country'], 'Latitud': n['lat'], 'Longitud': n['lon'], 'Subtítulo': n['subtitle'], 'Enlace': n['url'], 'Notas': n['notes']}
              for n in store.rows('SELECT * FROM newspapers ORDER BY name')]
    earlier = [{'Id': r['text_id'], 'Título': by_id[r['text_id']]['title'], 'Autoría': by_id[r['text_id']]['author'], 'Publicado antes en': r['newspaper'], 'Ciudad': r['city'], 'País': r['country'],
                'Fecha anterior': r['date'], 'Título anterior': r['title'], 'Enlace': r['url'], 'Notas': r['notes'], 'Periódico de esta ficha': by_id[r['text_id']]['newspaper'],
                'Fecha de esta ficha': by_id[r['text_id']]['date']} for r in store.previous_of() if r['text_id'] in ids]
    people = [{'Autoría': n, 'Función': role_names(roles), 'Textos': count(roles), 'Wikidata': wikidata(n), 'Descripción': a['description'], 'Nacimiento': a['birth'], 'Fallecimiento': a['death'], 'VIAF': a['viaf'],
               'BNE': a['bne'], 'Wikipedia': a['wikipedia']} for n, roles in sorted(people_of(texts).items(), key=lambda p: p[0].casefold())
              for a in [authors.get(n) or dict.fromkeys(('description', 'birth', 'death', 'viaf', 'bne', 'wikipedia'), '')]]
    works = [{**{k: v for k, v in w.items() if k not in ('root', 'editions')}, 'Ids de sus ediciones': ' | '.join(t['id'] for t in w['editions'])} for w in works_of(texts, store.texts())]
    return {'Textos': main, 'Autorías': people, 'Publicaciones anteriores': earlier, 'Nombres': name_rows, 'Temas': measures, 'Periódicos': papers, 'Obras': works}


def excel(store, texts):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    book = Workbook()
    book.remove(book.active)
    for title, rows in corpus_tables(store, texts).items():
        sheet = book.create_sheet(title)
        headers = list(rows[0]) if rows else ['Sin datos']
        for r, values in enumerate([headers] + [list(x.values()) for x in rows], 1):
            for c, value in enumerate(values, 1):
                if isinstance(value, str):
                    value = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', value)
                    if len(value) > 32000:  # límite de Excel por celda
                        value = value[:31900] + ' […texto completo en la exportación TXT]'
                cell = sheet.cell(r, c, value)
                if isinstance(value, str):
                    cell.data_type = 's'  # nunca se interpreta como fórmula
                cell.alignment = Alignment(vertical='top', wrap_text=headers[c - 1] in ('Título', 'Notas', 'Palabras encontradas', 'Formas en el texto'))
                if r == 1:
                    cell.font = Font(bold=True, color='FFFFFF')
                    cell.fill = PatternFill('solid', fgColor='0D8878')
        for c, name in enumerate(headers, 1):
            sheet.column_dimensions[get_column_letter(c)].width = {'Título': 40, 'Transcripción': 60, 'Notas': 30, 'Id': 12, 'Palabras encontradas': 40, 'Formas en el texto': 40}.get(name, 18)
        sheet.freeze_panes = 'A2'
        if rows:
            sheet.auto_filter.ref = sheet.dimensions
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def corpus_zip(store, texts):
    """Un TXT por texto (para AntConc, Voyant, etc.) y las tablas en CSV."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for t in texts:
            if t['body']:
                name = re.sub(r'[^\w-]+', '_', f"{t['date'] or 'sin-fecha'}_{t['newspaper']}_{t['title']}").strip('_')[:90]
                z.writestr(f"textos/{name}_{t['id'][:6]}.txt", t['body'])
        for name, rows in corpus_tables(store, texts).items():
            z.writestr(f'tablas/{name}.csv', csv_bytes(rows))
    return out.getvalue()


def backup(store):
    out = io.BytesIO()
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / 'hemeroteca.sqlite3'
        with closing(sqlite3.connect(store.path)) as src, closing(sqlite3.connect(copy)) as dst:
            src.backup(dst)
        with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
            z.write(copy, 'hemeroteca.sqlite3')
            for r in store.rows('SELECT DISTINCT path, sha256 FROM images'):
                file = store.root / r['path']
                if not file.is_file() or hashlib.sha256(file.read_bytes()).hexdigest() != r['sha256']:
                    raise ValueError('Falta una imagen o ha cambiado: ' + r['path'])
                z.write(file, r['path'], zipfile.ZIP_STORED)
            for file in sorted((store.root / 'logos').glob('*')):
                z.write(file, 'logos/' + file.name)
            z.writestr('copia.json', json.dumps({'formato': 'hemeroteca', 'version': VERSION, 'creada': now()}))
    return out.getvalue()


def restore(store, data):
    """Solo sobre un catálogo sin textos, para no pisar trabajo."""
    if store.one('SELECT id FROM texts LIMIT 1'):
        raise ValueError('Este catálogo ya tiene textos. Restaura la copia en una carpeta de datos nueva.')
    with zipfile.ZipFile(io.BytesIO(data)) as z, tempfile.TemporaryDirectory() as tmp:
        names = z.namelist()
        if 'copia.json' not in names or json.loads(z.read('copia.json')).get('formato') != 'hemeroteca':
            raise ValueError('El archivo no es una copia de seguridad de esta aplicación.')
        for name in names:
            p = PurePosixPath(name)
            if '\\' in name or ':' in name or '..' in p.parts or p.is_absolute() or not (name in ('copia.json', 'hemeroteca.sqlite3') or (len(p.parts) == 2 and p.parts[0] in ('imagenes', 'logos'))):
                raise ValueError('La copia contiene una ruta no admitida.')
        copy = Path(tmp) / 'copia.sqlite3'
        copy.write_bytes(z.read('hemeroteca.sqlite3'))
        with closing(sqlite3.connect(copy)) as c:
            if c.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
                raise ValueError('La base de datos de la copia está dañada.')
            if not 1 <= c.execute('PRAGMA user_version').fetchone()[0] <= VERSION:
                raise ValueError('La copia es de una versión más reciente de la aplicación.')
            for path, digest in c.execute('SELECT path, sha256 FROM images'):
                if path not in names or hashlib.sha256(z.read(path)).hexdigest() != digest:
                    raise ValueError('Falta una imagen en la copia o está alterada: ' + path)
            for name in names:
                if name.startswith(('imagenes/', 'logos/')) and not name.endswith('/'):
                    (store.root / name).parent.mkdir(exist_ok=True)
                    (store.root / name).write_bytes(z.read(name))
            with closing(sqlite3.connect(store.path)) as target:
                c.backup(target)
        store.migrate()


def import_gresel(store, folder):
    """Copia los poemas de un catálogo GRESEL. El original solo se lee."""
    from .images import add_file
    folder = Path(folder).expanduser()
    if not (folder / 'gresel.sqlite3').is_file():
        raise ValueError('En esa carpeta no está el archivo gresel.sqlite3.')
    added = 0
    with tempfile.TemporaryDirectory() as tmp:
        for name in ('gresel.sqlite3', 'gresel.sqlite3-wal'):
            if (folder / name).is_file():
                shutil.copyfile(folder / name, Path(tmp) / name)
        with closing(sqlite3.connect(Path(tmp) / 'gresel.sqlite3')) as c:
            c.row_factory = sqlite3.Row
            rows = c.execute('''SELECT p.id, p.title, p.signature, p.page, p.section, p.url, p.notes, w.title AS work, w.nature, i.date, i.number, i.header_roman, i.original, i.url AS issue_url, r.body, r.status AS state
              FROM publications p JOIN works w ON w.id=p.work_id JOIN issues i ON i.id=p.issue_id LEFT JOIN revisions r ON r.id=p.current_revision_id''').fetchall()
            for r in rows:
                if store.one('SELECT id FROM texts WHERE id=?', r['id']):
                    continue
                paper = store.one("SELECT id FROM newspapers WHERE name='La Vanguardia' AND city='Manila'")
                paper = paper['id'] if paper else store.insert('newspapers', name='La Vanguardia', city='Manila', country='Filipinas', lat=14.60, lon=120.98,
                                                                        subtitle='diario filipino independiente', url=LA_VANGUARDIA)
                authors = [a[0] for a in c.execute('''SELECT DISTINCT q.name FROM attributions a JOIN persons q ON q.id=a.person_id
                  JOIN publications p ON p.work_id=a.work_id WHERE p.id=? AND a.role IN ('autoría','letra')''', (r['id'],))]
                store.insert('texts', id=r['id'], kind='poema', title=r['title'] or r['work'], author=', '.join(authors), signature=r['signature'] or '', newspaper_id=paper,
                             date=r['date'] or '', number=r['number'] or '', page=r['page'] or '', section=r['section'] or '', volume=r['header_roman'] or '', reference=r['original'] or '',
                             url=r['url'] or r['issue_url'] or '', archive=parse_reference(r['url'] or r['issue_url'] or '').get('archive', BVPH), notes=r['notes'] or '',
                             created=now(), updated=now())
                for a in c.execute("SELECT path, notes FROM attachments WHERE publication_id=? AND kind='original' AND path!='' ORDER BY position", (r['id'],)):
                    file = (folder / a['path']).resolve()
                    if file.is_relative_to(folder.resolve()) and file.is_file():
                        name = a['notes'] or file.name
                        add_file(store, r['id'], file.read_bytes(), name if Path(name).suffix.lower() == file.suffix.lower() else name + file.suffix)
                if r['body']:
                    store.save_body(r['id'], r['body'], 'revisado' if r['state'] == 'validado' else 'por revisar')
                added += 1
    return added
