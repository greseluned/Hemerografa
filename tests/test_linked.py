"""Tesauro de la UNESCO, Wikidata y búsqueda automática de temas."""
import sqlite3

import pytest

from hemeroteca import wikidata
from hemeroteca.db import KINDS, MIGRATIONS, OLD_THEMES, SCHEMA, SEED_THEMES, UNESCO, Store
from hemeroteca.network import build, gexf
from hemeroteca.publishing import build_site
from hemeroteca.thesaurus import concepts, default_keywords, get, ordered, path, suggest
from hemeroteca.topics import coherence, discover, keywords, propose
from hemeroteca.transfer import corpus_tables

BASE = dict(created='', updated='')


def claim(value):
    return [{'rank': 'normal', 'mainsnak': {'snaktype': 'value', 'datavalue': {'value': value}}}]


def when(text, precision):
    return claim({'time': text, 'precision': precision})


# Forma real de las respuestas de Wikidata, recortada a los campos que se usan.
PRADA = {'id': 'Q62995279', 'labels': {'es': {'value': 'Gloria de la Prada'}}, 'aliases': {'es': [{'value': 'Gloria de la Prada Navarro'}]}, 'descriptions': {'es': {'value': 'escritora española'}},
         'sitelinks': {'eswiki': {'title': 'Gloria de la Prada'}},
         'claims': {'P31': claim({'id': 'Q5'}), 'P569': when('+1886-06-17T00:00:00Z', 11), 'P570': when('+1951-00-00T00:00:00Z', 9), 'P214': claim('87146603'), 'P950': claim('XX1380506')}}
BOOK = {'id': 'Q9', 'labels': {'es': {'value': 'Gloria de la Prada'}}, 'claims': {'P31': claim({'id': 'Q571'})}}


@pytest.fixture
def online(monkeypatch):
    def answer(**p):
        if p['action'] == 'wbsearchentities':
            return {'search': [{'id': 'Q9'}, {'id': 'Q62995279'}] if 'prada' in p['search'].lower() else []}
        if p['action'] == 'query':
            return {'query': {'search': []}}
        return {'entities': {i: {'Q9': BOOK, 'Q62995279': PRADA}.get(i, {'id': i, 'missing': True}) for i in p['ids'].split('|')}}
    monkeypatch.setattr(wikidata, '_get', answer)


def test_wikidata_keeps_only_people(online):
    found = wikidata.search('gloria de la prada')
    assert [p['qid'] for p in found] == ['Q62995279'] and found[0]['exact']
    p = found[0]
    assert (p['birth'], p['death'], p['viaf'], p['bne']) == ('1886-06-17', '1951', '87146603', 'XX1380506') and wikidata.life(p) == '1886–1951'
    assert p['wikipedia'] == 'https://es.wikipedia.org/wiki/Gloria_de_la_Prada' and wikidata.search('Nadie') == []
    assert wikidata.by_id('https://www.wikidata.org/wiki/Q62995279#P31')['qid'] == 'Q62995279'
    for bad in ('Q9', 'Q77', 'Gloria', 'https://otro.org/Q62995279'):
        with pytest.raises(ValueError):
            wikidata.by_id(bad)


def test_protection_terms():
    assert wikidata.protected_until('1951') == 2031 and wikidata.protected_until('1987-11-28') == 2067
    assert wikidata.protected_until('1987-12-07') == 2057 and wikidata.protected_until('1999-10') == 2069 and wikidata.protected_until('') is None


def test_author_link_reaches_every_export(tmp_path, online):
    db = Store(tmp_path)
    paper = db.insert('newspapers', name='Lecturas')
    id = db.insert('texts', kind='canción', title='Copla', author='Gloria de la Prada', newspaper_id=paper, **BASE)
    db.save_body(id, 'Canta la copla de la huelga', 'revisado')
    db.link_author('Gloria de la Prada', wikidata.search('Gloria de la Prada')[0])
    theme = db.one("SELECT id FROM themes WHERE label='Trabajo'")['id']
    db.add_theme(id, theme); db.add_theme(id, theme)
    tables = corpus_tables(db, db.texts())
    assert tables['Autorías'][0]['Wikidata'].endswith('Q62995279') and tables['Textos'][0]['Descriptores UNESCO'] == UNESCO + '683'
    nodes, edges, _ = build(db, db.texts(), 'authors')
    assert 'Q62995279' in gexf(nodes, edges, 'authors')
    html = build_site(db, db.texts(), 'T')
    assert '"q":"Q62995279"' in html and UNESCO + '683' in html and 'CC BY-SA 3.0 IGO' in html
    db.link_author('Gloria de la Prada')
    assert db.authors()['Gloria de la Prada']['qid'] == '' and db.authors()['Gloria de la Prada']['checked']


def test_songs_are_read_as_verse(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr('hemeroteca.language.find_mentions', lambda body, verse, known: seen.append(verse) or [])
    db = Store(tmp_path)
    for kind in ('canción', 'artículo'):
        assert kind in KINDS
        db.save_body(db.insert('texts', kind=kind, title='x', **BASE), 'uno', 'revisado')
    assert seen == [True, False]


def test_thesaurus_suggests_sound_descriptors():
    assert len(concepts()) == len(ordered()) == 4500 and path(get(UNESCO + '2493')).endswith('Poesía')
    best = lambda *w: [get(s['uri'])['es'] for s in suggest([(x, 1 - i * .05) for i, x in enumerate(w)], 3)]
    assert best('poeta', 'verso', 'poesía')[1] == 'Poesía' and 'Huelga' in best('obrero', 'huelga', 'salario') and best('teatro', 'comedia', 'estreno')[0] == 'Teatro'
    assert not next(s for s in suggest([('rayo', 1.)], 30) if get(s['uri'])['es'] == 'Rayos X')['full'] and suggest([('huelga', 1.)])[0]['full']
    assert suggest([]) == [] and suggest([('xqzw', 1.)]) is not None
    assert 'divorcio' in default_keywords(UNESCO + '7816').lower() or 'divorci' in default_keywords(UNESCO + '7816')


def test_initial_themes_exist_in_thesaurus():
    for label, (id, _) in SEED_THEMES.items():
        c = get(UNESCO + str(id))
        assert label == c['es'] or label in c['alt'], label
    assert all(get(UNESCO + str(i)) for i in OLD_THEMES.values())


def test_catalogue_from_version_3_keeps_its_themes(tmp_path):
    c = sqlite3.connect(tmp_path / 'hemeroteca.sqlite3')
    c.executescript(SCHEMA + ';'.join(MIGRATIONS[2] + MIGRATIONS[3]) + ";INSERT INTO themes VALUES ('a','Amor','amor*'),('b','Mío','x');PRAGMA user_version=3;")
    c.close()
    themes = {t['label']: t for t in Store(tmp_path).rows('SELECT * FROM themes')}
    assert set(themes) == {'Amor', 'Mío'} and themes['Amor']['uri'] == UNESCO + '1597' and themes['Mío']['uri'] == '' and themes['Amor']['keywords'] == 'amor*'


def test_topic_number_is_proposed_and_repeatable():
    groups = [['escuela', 'maestra', 'niño', 'aula', 'lección'], ['barco', 'mar', 'puerto', 'marinero', 'vela'], ['huelga', 'obrero', 'salario', 'fábrica', 'sindicato'], ['teatro', 'actriz', 'comedia', 'estreno', 'público']]
    docs = [g[i % 5:] + g[:i % 5] + g[:2] for i in range(10) for g in groups]
    number, tests = propose(docs)
    assert number == 4 and len(tests) > 3 and propose(docs)[0] == 4
    assert coherence(['a', 'b'], [{'a', 'b'}, {'c'}]) == pytest.approx(1) and coherence(['a', 'c'], [{'a', 'b'}, {'c'}]) == -1


def test_keywords_of_one_text():
    assert keywords('El divorcio', 'El divorcio es necesario. Pide la ley del divorcio.')[0][0] == 'divorcio'
