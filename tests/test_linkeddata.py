"""Compositores enlazados, propuestas para Wikidata y JSON-LD del buscador."""
import json
import re
from datetime import date

import pytest

from hemeroteca import linkeddata as ld
from hemeroteca.db import Store
from hemeroteca.publishing import build_site
from hemeroteca.transfer import corpus_tables

BASE = dict(created='', updated='')
LINK = {'qid': 'Q1', 'label': 'Nicanor S. Abelardo', 'viaf': '5', 'birth': '1893'}


@pytest.fixture
def db(tmp_path):
    db = Store(tmp_path)
    paper = db.insert('newspapers', name='La Vanguardia', city='Manila')
    add = lambda title, author, composer='', url='https://e.org/1', kind='canción', **k: db.insert('texts', kind=kind, title=title, author=author, composer=composer, url=url, newspaper_id=paper, date='1933-04-08', page='19', **BASE, **k)
    add('Mutya', 'Ana Pérez', 'Nicanor Abelardo; Luis Gil')
    add('Dos', 'Ana Pérez y Eva Sol'); add('Tres', 'Sin firma'); add('Cuatro', 'Santiago Ramón y Cajal', kind='artículo'); add('Cinco', 'R. Joven')
    add('Seis </script>/*DATOS*/', 'Ana Pérez', 'Sam Fain', notes='Compositor de la canción de partida según catálogo, no según el impreso. Fuente: X')
    add('Siete', 'Pío Ros', url='', notes='La autoría es probable.')
    db.link_author('Nicanor Abelardo', LINK)
    return db


def test_people_split_joint_signatures_only_when_safe(db):
    people = ld.people(db.texts())
    assert list(people)[0] == 'Ana Pérez' and ld.count(people['Ana Pérez']) == 3 and len(people['Eva Sol'][ld.WORDS]) == 1
    assert 'Santiago Ramón y Cajal' in people and 'Sin firma' not in people and people['Luis Gil'][ld.MUSIC]
    assert [n for n in ('R. Joven', 'Pérez', 'E. E. de C.', 'C. R. Llamas', 'Ramón G. Macaso', 'Ana Pérez') if ld.incomplete(n)] == ['R. Joven', 'Pérez', 'E. E. de C.', 'C. R. Llamas']


def test_candidates_are_people_searched_and_missing(db):
    assert ld.candidates(db.texts(), db.authors()) == []
    for n in ('Ana Pérez', 'R. Joven', 'Sam Fain', 'Pío Ros', 'Luis Gil'):
        db.link_author(n)
    found = {c['name']: c for c in ld.candidates(db.texts(), db.authors())}
    assert 'Nicanor Abelardo' not in found and 'Eva Sol' not in found
    assert {n: c['problem'] for n, c in found.items()} == {'Ana Pérez': '', 'Luis Gil': '', 'R. Joven': 'nombre incompleto', 'Sam Fain': 'solo atribuciones dudosas o de catálogos externos', 'Pío Ros': 'solo atribuciones dudosas o de catálogos externos'}
    assert found['Ana Pérez']['description'] == 'letrista; canciones en La Vanguardia (Manila), 1933' and 'p. 19' in ld.table([found['Ana Pérez']])[0]['Referencias']
    code = ld.quickstatements(list(found.values()), date(2026, 12, 28))
    assert code.count('CREATE\n') == 2 and 'Joven' not in code and 'Fain' not in code
    assert 'LAST\tP106\tQ822146\tS854\t"https://e.org/1"\tS813\t+2026-12-28T00:00:00Z/11' in code and 'LAST\tP106\tQ36834\t' in code and 'P1317' not in code


def test_site_has_linked_data_without_transcriptions(db):
    t = next(t for t in db.texts() if t['title'] == 'Mutya')
    db.save_body(t['id'], 'palabra secreta', 'revisado')
    page = build_site(db, db.texts(), 'Mis <canciones>', 'Uno "dos"')
    assert '<title>Mis &lt;canciones&gt;</title>' in page and 'content="Uno &quot;dos&quot;"' in page and page.count('</script>') == 3
    data = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)[1])
    nodes = {n['@id']: n for n in data['@graph']}
    song = next(n for n in nodes.values() if n.get('name') == 'Mutya')
    assert song['@type'] == 'MusicComposition' and song['composer'][0]['@id'] == ld.ENTITY + 'Q1' and nodes[song['lyricist'][0]['@id']]['name'] == 'Ana Pérez'
    assert nodes[ld.ENTITY + 'Q1']['sameAs'] == [ld.ENTITY + 'Q1', 'https://viaf.org/viaf/5'] and nodes[ld.ENTITY + 'Q1']['alternateName'] == ['Nicanor Abelardo']
    assert 'secreta' not in json.dumps(data) and any(n.get('name') == 'Seis </script>/*DATOS*/' for n in nodes.values())
    assert '"ids":[["Nicanor Abelardo","Q1"]]' in page
    tables = corpus_tables(db, db.texts())
    assert next(r for r in tables['Textos'] if r['Título'] == 'Mutya')['Compositor en Wikidata'].endswith('Q1')
    assert next(r for r in tables['Autorías'] if r['Autoría'] == 'Nicanor Abelardo')['Función'] == 'música'
