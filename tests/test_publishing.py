import json
import re
import sqlite3
import xml.etree.ElementTree as ET

import pytest

from hemeroteca.db import SCHEMA, Store
from hemeroteca.network import build, edge_rows, gexf, node_rows
from hemeroteca.publishing import build_site
from hemeroteca.transfer import backup, corpus_tables, restore


@pytest.fixture
def db(tmp_path):
    db = Store(tmp_path)
    for id, name, city in (('g', 'La Gaceta Literaria', 'Madrid'), ('v', 'La Vanguardia', 'Manila'), ('s', 'El Sol', 'Madrid')):
        db.insert('newspapers', id=id, name=name, city=city, country='')
    base = dict(kind='poema', created='', updated='')
    db.insert('texts', id='a', title='Uno & <dos>', author='Rafael Alberti', newspaper_id='v', date='1932-06', notes='nota privada', **base)
    db.insert('texts', id='b', title='Otro', author='', newspaper_id='s', date='1930', reprint_of=None, **base)
    db.insert('texts', id='c', title='Reproducido', author='', newspaper_id='v', date='1931', reprint_of='b', **base)
    db.save_body('a', 'El marinero sueña con barcos </script><script>alert(1)</script> lejanos. Lo leyó don Pedro Salinas con doña Rosa Chacel.', 'revisado')
    db.insert('previous', text_id='a', newspaper_id='g', date='1928', notes='al pie')
    return db


def payload(html):
    return json.loads(re.search(r'<script id="data" type="application/json">(.*?)</script>', html, re.S)[1])


def test_circulation_network(db):
    nodes, edges, skipped = build(db, db.texts(), 'circulation')
    names = {(nodes[e['origen']]['nombre'], nodes[e['destino']]['nombre']) for e in edges}
    assert names == {('La Gaceta Literaria (Madrid)', 'La Vanguardia (Manila)'), ('El Sol (Madrid)', 'La Vanguardia (Manila)')} and skipped == 0
    root = ET.fromstring(gexf(nodes, edges, 'circulation'))
    assert len(root.findall('.//{*}node')) == 3 and len(root.findall('.//{*}edge')) == 2
    assert {r['Source'] for r in edge_rows(nodes, edges, 'circulation')} <= {r['Id'] for r in node_rows(nodes)}
    assert build(db, db.texts(), 'authors')[1] and build(db, db.texts(), 'people')[1][0]['peso'] == 1


def test_site_does_not_expose_text_unless_allowed(db):
    html = build_site(db, db.texts(), 'Título', '', 'palabras')
    record = next(r for r in payload(html)['textos'] if r['t'].startswith('Uno'))
    assert 'x' not in record and 'marinero' in record['w'] and record['w'].split() == sorted(record['w'].split())
    assert 'nota privada' not in html and 'sueña con barcos' not in html
    assert 'x' not in str([list(r) for r in payload(build_site(db, db.texts(), 'T', '', 'completo'))['textos']])
    db.update('texts', 'a', open_text=1)
    html = build_site(db, db.texts(), 'T', '', 'completo')
    assert any('sueña con barcos' in r.get('x', '') for r in payload(html)['textos']) and '<script>alert' not in html
    assert not any('w' in r or 'x' in r for r in payload(build_site(db, db.texts(), 'T', '', 'fichas'))['textos'])


def test_previous_survives_backup_and_goes_to_excel(db, tmp_path):
    new = Store(tmp_path / 'n')
    restore(new, backup(db))
    assert new.previous_of('a')[0]['newspaper'] == 'La Gaceta Literaria'
    assert corpus_tables(db, db.texts())['Publicaciones anteriores'][0]['Publicado antes en'] == 'La Gaceta Literaria'
    db.delete_text('a')
    assert not db.previous_of()


def test_old_catalogue_gets_new_table(tmp_path):
    c = sqlite3.connect(tmp_path / 'hemeroteca.sqlite3')
    c.executescript(SCHEMA + 'PRAGMA user_version=1;')
    c.close()
    assert Store(tmp_path).previous_of() == []
