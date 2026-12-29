"""Exportación en TEI P5: un documento por texto dentro de un teiCorpus, con su fuente y su procedencia."""
import re
import xml.etree.ElementTree as ET
from datetime import date

from . import __version__
from .db import VERSE, composers_of, genres_of
from .linkeddata import ENTITY, is_person, signers

NS, XML = 'http://www.tei-c.org/ns/1.0', '{http://www.w3.org/XML/1998/namespace}'
BAD = re.compile(r'[^\t\n\r\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]')
STATUS = {'sin transcribir': 'Sin transcribir.', 'por revisar': 'Transcripción automática o pegada, pendiente de revisar.', 'revisado': 'Transcripción revisada.'}


def _add(parent, tag, text='', **attrs):
    e = ET.SubElement(parent, f'{{{NS}}}{tag}', {(XML + k[4:] if k.startswith('xml_') else k): BAD.sub('', str(v)) for k, v in attrs.items() if v})
    if text:
        e.text = BAD.sub('', str(text))
    return e


def _person(parent, tag, name, authors):
    qid = (authors.get(name) or {}).get('qid')
    return _add(parent, tag, name, ref=ENTITY + qid if qid else '')


def _header(doc, t, context):
    authors, known, themes, readings = context
    head = _add(doc, 'teiHeader')
    file = _add(head, 'fileDesc')
    title = _add(file, 'titleStmt')
    _add(title, 'title', t['title'])
    names = [n for n in signers(t['author'] or '', known) if is_person(n)]
    for name in names:
        _person(title, 'author', name, authors)
    for name in composers_of(t):
        resp = _add(title, 'respStmt')
        _add(resp, 'resp', 'música')
        _person(resp, 'persName', name, authors)
    _add(_add(file, 'publicationStmt'), 'p', f'Exportado de Hemerógrafa el {date.today():%Y-%m-%d}. Identificador de la ficha: {t["id"]}.' + (f' Derechos de la copia consultada: {t["rights"]}.' if t.get('rights') else ''))
    source = _add(_add(file, 'sourceDesc'), 'biblStruct')
    part = _add(source, 'analytic')
    _add(part, 'title', t['title'], level='a')
    for name in names:
        _person(part, 'author', name, authors)
    paper = _add(source, 'monogr')
    _add(paper, 'title', t['newspaper'] or 'Sin periódico indicado', level='j', ref=t['newspaper_url'])
    imprint = _add(paper, 'imprint')
    if t['city']:
        _add(imprint, 'pubPlace', ', '.join(x for x in (t['city'], t['country']) if x))
    _add(imprint, 'date', t['date'] or 'sin fecha', when=t['date'])
    for unit, key in (('volume', 'volume'), ('issue', 'number'), ('page', 'page')):
        if t.get(key):
            _add(paper, 'biblScope', t[key], unit=unit)
    if t.get('url'):
        _add(source, 'ref', 'Ejemplar digitalizado', target=t['url'])
    if t.get('signature'):
        _add(source, 'note', t['signature'], type='firma')
    if t.get('library'):
        _add(source, 'note', t['library'], type='ejemplar')
    coding = _add(head, 'encodingDesc')
    _add(_add(coding, 'editorialDecl'), 'p', STATUS.get(t['status'], t['status']) + (' Se conservan los versos y las estrofas del original.' if t['kind'] in VERSE else ' No se conservan los saltos de línea del original.'))
    app = _add(_add(coding, 'appInfo'), 'application', ident='hemerografa', version=__version__)
    _add(app, 'label', 'Hemerógrafa')
    profile = _add(head, 'profileDesc')
    _add(_add(profile, 'langUsage'), 'language', 'Español', ident='es')
    words = _add(profile, 'textClass')
    _add(_add(words, 'keywords', scheme='#tipo'), 'term', t['kind'])
    if genres_of(t):
        box = _add(words, 'keywords', scheme='#genero-musical')
        for g in genres_of(t):
            _add(box, 'term', g)
    if themes.get(t['id']):
        box = _add(words, 'keywords', scheme='http://vocabularies.unesco.org/thesaurus')
        for label, uri in themes[t['id']]:
            _add(box, 'term', label, ref=uri)
    if readings.get(t['id']):
        log = _add(head, 'revisionDesc')
        for r in readings[t['id']]:
            _add(log, 'change', r['origin'] + (f" ({r['by']})" if r['by'] else ''), when=r['created'][:10])


def _body(doc, t):
    body = _add(_add(doc, 'text', xml_lang='es'), 'body')
    blocks = [b for b in re.split(r'\n\s*\n', t['body'].strip()) if b.strip()]
    for block in blocks:
        if t['kind'] in VERSE:
            stanza = _add(body, 'lg')
            for line in block.splitlines():
                if line.strip():
                    _add(stanza, 'l', line.strip())
        else:
            _add(body, 'p', ' '.join(block.split()))
    if not blocks:
        _add(body, 'p')


def corpus_tei(db, texts, title='Corpus'):
    """Los textos transcritos, en un solo archivo XML."""
    from .provenance import describe
    ET.register_namespace('', NS)
    everything = db.texts()
    known = {t['author'] for t in everything} | {c for t in everything for c in composers_of(t)}
    themes, readings = {}, {}
    for r in db.rows('SELECT x.text_id, t.label, t.uri FROM text_themes x JOIN themes t ON t.id=x.theme_id ORDER BY t.label'):
        themes.setdefault(r['text_id'], []).append((r['label'], r['uri']))
    for r in db.rows('SELECT text_id, origin, detail, created FROM versions ORDER BY created DESC, rowid DESC'):
        readings.setdefault(r['text_id'], []).append({'origin': r['origin'] or 'versión anterior', 'by': describe(r['detail']), 'created': r['created'] or ''})
    chosen = [t for t in texts if t['body']]
    root = ET.Element(f'{{{NS}}}teiCorpus')
    file = _add(_add(root, 'teiHeader'), 'fileDesc')
    _add(_add(file, 'titleStmt'), 'title', title or 'Corpus')
    _add(_add(file, 'publicationStmt'), 'p', f'Exportado de Hemerógrafa {__version__} el {date.today():%Y-%m-%d}. {len(chosen)} textos.')
    _add(_add(file, 'sourceDesc'), 'p', 'Textos publicados en prensa. La fuente de cada uno consta en su encabezado.')
    for t in chosen:
        doc = _add(root, 'TEI', xml_id='t' + re.sub(r'[^\w.-]', '-', t['id']))
        _header(doc, t, (db.authors(), known, themes, readings))
        _body(doc, t)
    ET.indent(root, ' ')
    return b'<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding='utf-8')
