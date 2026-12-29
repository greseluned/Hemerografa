"""Importar una tabla, exportar en TEI, procedencia de las lecturas y metadatos de la versión."""
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from hemeroteca import __version__, tables
from hemeroteca.db import Store
from hemeroteca.provenance import describe, reading
from hemeroteca.tei import NS, corpus_tei
from hemeroteca.transfer import corpus_tables, csv_bytes
from hemeroteca.works import editions

ROOT = Path(__file__).parents[1]
SAMPLE = (ROOT / 'ejemplos' / 'corpus-de-ejemplo.csv').read_bytes()
T = '{' + NS + '}'


@pytest.fixture
def db(tmp_path):
    db = Store(tmp_path)
    assert tables.load(db, tables.read(SAMPLE)) == (4, 0)
    return db


def test_sample_corpus_loads_once(db):
    texts = {t['id']: t for t in db.texts()}
    assert len(texts) == 4 and len(db.rows('SELECT * FROM newspapers')) == 2 and len(editions(db.texts())) == 3
    assert texts['ejemplo-02']['reprint_of'] == 'ejemplo-01' and texts['ejemplo-03']['date'] == '1932-02' and texts['ejemplo-01']['status'] == 'revisado' and texts['ejemplo-02']['status'] == 'sin transcribir'
    assert texts['ejemplo-04']['composer'] == 'Lucía Campos' and '\n\n' in texts['ejemplo-01']['body'] and db.entities({'ejemplo-03'})
    assert tables.load(db, tables.read(SAMPLE)) == (0, 4)


def test_exported_table_can_be_imported_again(db, tmp_path):
    other = Store(tmp_path / 'otro')
    tables.load(other, tables.read(csv_bytes(corpus_tables(db, db.texts())['Textos'])))
    keep = ('id', 'title', 'body', 'author', 'signature', 'date', 'newspaper', 'city', 'genre', 'composer', 'score', 'reprint_of', 'status', 'notes')
    assert [{k: t[k] for k in keep} for t in other.texts()] == [{k: t[k] for k in keep} for t in db.texts()]


def test_table_problems_stop_the_import(tmp_path):
    db = Store(tmp_path)
    rows = tables.read('Id,Título,Tipo,Fecha,Enlace al ejemplar\na,Uno,poema,1931-13-40,\na,,soneto,,javascript:x\n'.encode())
    assert len(tables.check(rows)) == 5
    with pytest.raises(ValueError):
        tables.load(db, rows)
    assert not db.texts() and tables.check(tables.read(b'Otra;Cosa\n1;2\n')) and tables.check([])
    assert tables.read('Título;Notas\nCanción;"a;b"\n'.encode('cp1252')) == [{'Título': 'Canción', 'Notas': 'a;b'}]


def test_tei(db):
    db.link_author('Elena Marín', {'qid': 'Q1'})
    t = next(t for t in db.texts() if t['id'] == 'ejemplo-04')
    db.update('texts', t['id'], title='A & <b>\x0b')
    db.insert('versions', text_id=t['id'], body='x', origin='lectura automática', detail=json.dumps({'motor': 'Motor 1', 'programa': '9'}), created='2026-01-02T00:00:00')
    root = ET.fromstring(corpus_tei(db, db.texts(), 'Prueba'))
    docs = root.findall(T + 'TEI')
    assert root.tag == T + 'teiCorpus' and len(docs) == 3
    poem, prose, song = docs
    assert len(poem.findall(f'.//{T}lg')) == 2 and len(poem.findall(f'.//{T}l')) == 8 and len(prose.findall(f'.//{T}body/{T}p')) == 2
    assert poem.find(f'.//{T}author').get('ref').endswith('/Q1') and poem.find(f'.//{T}monogr/{T}imprint/{T}date').get('when') == '1931-05-02'
    assert song.find(f'.//{T}title').text == 'A & <b>' and song.find(f'.//{T}respStmt/{T}persName').text == 'Lucía Campos'
    assert song.find(f'.//{T}change').text == 'lectura automática (Motor 1, Hemerógrafa 9)'


def test_provenance():
    row = {'id': 'a', 'edit': '{"giro": 90}', 'zones': '[]'}
    d = json.loads(reading('RapidOCR 1', True, [row]))
    assert d['imagenes'] == ['a'] and d['programa'] == __version__ and d['ajustes']['a']['edicion'] == {'giro': 90} and d['tildes']
    assert describe('{"motor": "RapidOCR 1", "imagenes": []}') == 'RapidOCR 1' and describe('{}') == describe('roto') == describe(None) == ''


def test_release_metadata_agrees():
    cff = (ROOT / 'CITATION.cff').read_text(encoding='utf-8')
    meta = json.loads((ROOT / 'codemeta.json').read_text(encoding='utf-8'))
    assert re.search(r'^version: (.+)$', cff, re.M)[1] == meta['version'] == __version__
    assert re.search(r'^## (\S+)', (ROOT / 'CHANGELOG.md').read_text(encoding='utf-8'), re.M)[1] == __version__
    assert re.search(r'^doi: (.+)$', cff, re.M)[1] in meta['identifier'] and re.search(r'^date-released: (.+)$', cff, re.M)[1] == meta['dateModified']
