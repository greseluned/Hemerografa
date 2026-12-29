"""Página de búsqueda publicable: un único HTML que funciona sin servidor y se puede incrustar en otra web."""
import base64
import html
import mimetypes
import re
from datetime import date
from pathlib import Path

from .db import composers_of, genres_of
from .credits import AUTHOR, FUNDING, LOGOS, logo
from .linkeddata import identified, jsonld, script
from .thesaurus import ATTRIBUTION
from .language import STOPWORDS, fold, words

MODES = {'fichas': 'Solo las fichas', 'palabras': 'Fichas y búsqueda por palabras, sin mostrar el texto', 'completo': 'Además, el texto completo de las fichas marcadas como publicables'}


def records(db, texts, mode):
    themes, names, earlier, authors = {}, {}, {}, db.authors()
    for r in db.rows('SELECT x.text_id, t.label FROM text_themes x JOIN themes t ON t.id=x.theme_id ORDER BY t.label'):
        themes.setdefault(r['text_id'], []).append(r['label'])
    for e in db.entities({t['id'] for t in texts}):
        if e['label'] != 'MISC':
            names.setdefault(e['text_id'], {})[(e['name'], e['label'])] = None
    for p in db.previous_of():
        earlier.setdefault(p['text_id'], []).append({'n': p['newspaper'], 'd': p['date']})
    known, out = {t['author'] for t in db.texts()} | {c for t in db.texts() for c in composers_of(t)}, []
    for t in texts:
        r = {'t': t['title'], 'a': t['author'], 'q': authors.get(t['author'], {}).get('qid', ''), 'ids': identified(t, known, authors), 'f': t['signature'], 'k': t['kind'], 'g': genres_of(t), 'or': t['origin'], 'mu': composers_of(t), 'pa': 'Con partitura' if t['score'] else '', 'n': t['newspaper'], 'c': t['city'], 'co': t['country'], 'd': t['date'], 'v': t['volume'], 'num': t['number'],
             'pg': t['page'], 'sec': t['section'], 'rel': t['relation'], 'u': t['url'], 'nu': t['newspaper_url'], 'ar': t['archive'], 'li': t['library'], 'ri': t['rights'],
             'th': themes.get(t['id'], []), 'names': [list(x) for x in names.get(t['id'], {})], 'prev': earlier.get(t['id'], [])}
        r = {k: v for k, v in r.items() if v or k in ('t', 'th')}
        if mode == 'completo' and t['open_text']:
            r['x'] = t['body']
        elif mode != 'fichas':
            # Palabras sueltas, sin repetir y en orden alfabético: se pueden buscar, pero no reconstruir el texto.
            r['w'] = ' '.join(sorted({fold(w) for w in words(t['body']) if len(w) > 2 and w.lower() not in STOPWORDS}))
        out.append(r)
    return out


def build_site(db, texts, title, intro='', mode='palabras'):
    assert mode in MODES
    images = []
    for key, width in (('ministerio', 300), ('linhd', 150), ('gresel', 130), ('inhdie', 80)):
        path = logo(db.root, key)
        if path:
            images.append({'alt': LOGOS[key], 'w': width, 'src': f'data:{mimetypes.guess_type(path)[0] or "image/webp"};base64,' + base64.b64encode(Path(path).read_bytes()).decode()})
    rows = records(db, texts, mode)
    used = {x for r in rows for x in r['th']}
    concepts = {t['label']: t['uri'] for t in db.rows('SELECT * FROM themes') if t['uri'] and t['label'] in used}
    data = {'titulo': title, 'intro': intro, 'palabras': mode != 'fichas', 'completos': any('x' in r for r in rows), 'textos': rows, 'logos': images, 'unesco': concepts,
            'pie': f'{FUNDING}. Creado con Hemerógrafa, de {AUTHOR} (LINHD-UNED). Actualizado el {date.today():%d/%m/%Y}.' + (' ' + ATTRIBUTION if concepts else '')}
    page = (Path(__file__).with_name('web') / 'plantilla.html').read_text(encoding='utf-8')
    fill = {'TITULO': html.escape(title), 'RESUMEN': html.escape(' '.join((intro or title).split())[:300]), 'ENLAZADOS': script(jsonld(db, texts, title, intro, AUTHOR, FUNDING)), 'DATOS': script(data)}
    # De una vez, para que un dato que contenga una de estas marcas no se tome por una marca.
    return re.sub(r'/\*(TITULO|RESUMEN|ENLAZADOS|DATOS)\*/', lambda m: fill[m[1]], page)
