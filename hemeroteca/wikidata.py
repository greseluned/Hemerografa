"""Consulta de autorías en Wikidata. Solo se conecta cuando se pide, y solo envía el nombre buscado."""
import re

from . import __version__
from .language import fold

API = 'https://www.wikidata.org/w/api.php'
ITEM = 'https://www.wikidata.org/wiki/'
AGENT = f'Hemerografa/{__version__} (catalogo local de prensa historica; LINHD-UNED) python-requests'
FIELDS = ('qid', 'label', 'description', 'birth', 'death', 'viaf', 'bne', 'wikipedia')


def _get(**params):
    import requests
    answer = requests.get(API, params={**params, 'format': 'json', 'formatversion': 2}, headers={'User-Agent': AGENT}, timeout=15)
    answer.raise_for_status()
    data = answer.json()
    if 'error' in data:
        raise RuntimeError(data['error'].get('info', 'error de Wikidata'))
    return data


def find_qid(text):
    """Admite Q123 o la dirección de la ficha."""
    m = re.fullmatch(r'\s*(?:https?://(?:www\.|m\.)?wikidata\.org/(?:wiki|entity)/)?(Q[1-9]\d*)(?:[#?].*)?\s*', text or '', re.I)
    return m[1].upper() if m else ''


def _values(entity, prop):
    claims = [c for c in entity.get('claims', {}).get(prop, []) if c.get('rank') != 'deprecated' and c.get('mainsnak', {}).get('snaktype') == 'value']
    claims.sort(key=lambda c: c.get('rank') != 'preferred')
    return [c['mainsnak']['datavalue']['value'] for c in claims]


def _date(entity, prop):
    """AAAA, AAAA-MM o AAAA-MM-DD según la precisión; si solo se sabe la década o el siglo, nada."""
    for v in _values(entity, prop):
        m = re.match(r'\+(\d{4})-(\d\d)-(\d\d)', v['time'])
        if m and v['precision'] >= 9:
            return '-'.join(m.groups()[:v['precision'] - 8])
    return ''


def read_entity(entity):
    text = lambda group: next((group[k]['value'] for k in ('es', 'mul', 'en') if k in group), next((v['value'] for v in group.values()), ''))
    text_id = lambda prop: next(iter(_values(entity, prop)), '')
    title = entity.get('sitelinks', {}).get('eswiki', {}).get('title', '')
    names = [v['value'] for v in entity.get('labels', {}).values()] + [a['value'] for group in entity.get('aliases', {}).values() for a in group]
    return {'qid': entity['id'], 'label': text(entity.get('labels', {})), 'description': text(entity.get('descriptions', {})), 'birth': _date(entity, 'P569'), 'death': _date(entity, 'P570'),
            'viaf': text_id('P214'), 'bne': text_id('P950'), 'wikipedia': 'https://es.wikipedia.org/wiki/' + title.replace(' ', '_') if title else '', 'names': names,
            'human': any(v.get('id') == 'Q5' for v in _values(entity, 'P31'))}


def entities(ids):
    if not ids:
        return []
    data = _get(action='wbgetentities', ids='|'.join(ids[:50]), props='labels|aliases|descriptions|claims|sitelinks', languages='es|en|mul', sitefilter='eswiki')['entities']
    return [read_entity(data[i]) for i in ids if i in data and 'missing' not in data[i]]


def search(name):
    """Personas que pueden ser la buscada, primero las que se llaman exactamente así."""
    found = [r['id'] for r in _get(action='wbsearchentities', search=name, language='es', uselang='es', type='item', limit=15)['search']]
    people = [e for e in entities(found) if e['human']]
    if not people:
        # Segunda búsqueda, más amplia: encuentra el nombre aunque lleve otro apellido.
        found = [r['title'] for r in _get(action='query', list='search', srsearch=name + ' haswbstatement:P31=Q5', srlimit=8)['query']['search']]
        people = [e for e in entities(found) if e['human']]
    for p in people:
        p['exact'] = any(fold(n) == fold(name) for n in p['names'])
    return sorted(people, key=lambda p: not p['exact'])[:8]


def by_id(text):
    qid = find_qid(text)
    if not qid:
        raise ValueError('Escribe un identificador como Q8774916 o la dirección de la ficha de Wikidata.')
    found = entities([qid])
    if not found:
        raise ValueError('Esa ficha no existe en Wikidata.')
    if not found[0]['human']:
        raise ValueError('Esa ficha de Wikidata no es de una persona.')
    return found[0]


def life(person):
    a, b = person['birth'][:4], person['death'][:4]
    return f'{a or "?"}–{b}' if b else f'n. {a}' if a else ''


def protected_until(death):
    """Último año de protección en España: 80 años si falleció antes del 7/12/1987 y 70 en los demás casos."""
    if not death:
        return None
    before = death < '1987-12-07' if len(death) == 10 else death[:4] <= '1987'
    return int(death[:4]) + (80 if before else 70)
