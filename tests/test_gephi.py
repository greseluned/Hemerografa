from urllib.parse import parse_qs, urlsplit
from xml.etree import ElementTree

import requests

from hemeroteca import gephi
from hemeroteca.conllu import text_conllu
from hemeroteca.language import find_mentions
from hemeroteca.network import gexf

NODES = {i: {'nombre': n, 'tipo': 'persona', 'ciudad': '', 'pais': '', 'lat': None, 'lon': None, 'grado': 1} for i, n in (('a', 'Ana & Eva'), ('b', 'José'))}
EDGES = [{'origen': 'a', 'destino': 'b', 'peso': 1, 'textos': ['T'], 'fechas': []}]


def names(text, **k):
    return [(m['surface'], m['label']) for m in find_mentions(text, **k)]


def test_lite_reads_the_file_from_this_computer():
    data = gexf(NODES, EDGES, 'people')
    link = gephi.publish(data, 'red.gexf')
    url = parse_qs(urlsplit(link).query)['file'][0]
    answer = requests.get(url, timeout=5)
    assert link.startswith(gephi.LITE) and url.startswith('http://127.0.0.1:') and url.endswith('.gexf')
    assert answer.content.decode() == data and answer.headers['Access-Control-Allow-Origin'] == gephi.LITE
    assert gephi.publish(data, 'red.gexf') == link and requests.get(url.rsplit('/', 2)[0] + '/x/red.gexf', timeout=5).status_code == 404


def test_gexf_has_places_and_colours():
    root = ElementTree.fromstring(gexf(NODES, EDGES, 'people'))
    assert len(root.findall('.//{http://www.gexf.net/1.2draft/viz}position')) == 2 and len(root.findall('.//{http://www.gexf.net/1.2draft/viz}color')) == 2


def test_names_in_old_press():
    assert names('Fueron al rio. —¡Bah!—y Nita miro a Cuchifritin.\nCuchifritin dijo que no. Tambien Cuchifritin lloraba.') == [('Nita', 'PER')] + [('Cuchifritin', 'PER')] * 3
    assert names('Vinieron de Paris y de Méjico, con Valeriana y Rufa.') == [('Paris', 'LOC'), ('Méjico', 'LOC'), ('Valeriana', 'PER'), ('Rufa', 'PER')]
    assert names('¡Caramba! Oigamosles. La Bondad y el Cielo nos asistan.') == []
    assert ('Teresa de Jesús', 'PER') in names('El idioma de Teresa de Jesús.', known={'Jesús': 'PER', 'De': 'PER'})


def test_conllu_keeps_corrections_and_one_root():
    body = 'Habló Celia en Manila. Luego calló.\n\nFin del cuento.'
    text = {'id': 'abcdefghij', 'title': 'T', 'body': body}
    out = text_conllu(text, [{'start': 6, 'end': 11, 'label': 'PER', 'name': 'Celia Gálvez'}, {'start': 15, 'end': 21, 'label': 'LOC', 'name': 'Manila'}])
    rows = [r.split('\t') for r in out.splitlines() if r and r[0] != '#']
    assert all(len(r) == 10 for r in rows) and [r[1] for r in rows][:5] == ['Habló', 'Celia', 'en', 'Manila', '.']
    assert 'NER=B-PER|Nombre=Celia_Gálvez' in rows[1][9] and 'NER=B-LOC' in rows[3][9] and 'SpaceAfter=No' in rows[3][9]
    for block in out.strip().split('\n\n'):
        assert sum(r.split('\t')[6] == '0' for r in block.splitlines() if r[0] != '#') == 1


def test_signature_is_not_a_mention(tmp_path):
    from hemeroteca.db import Store
    from hemeroteca.network import build
    db = Store(tmp_path)
    id = db.insert('texts', kind='artículo', title='T', author='María Luz Morales')
    db.save_body(id, 'Conocí a Gabriela Mistral y a Alfonsina Storni en Barcelona.\n\nMaría Luz MORALES', 'revisado')
    nodes, edges, _ = build(db, db.texts(), 'people')
    assert {n['nombre'] for n in nodes.values()} == {'Gabriela Mistral', 'Alfonsina Storni'} and len(edges) == 1
