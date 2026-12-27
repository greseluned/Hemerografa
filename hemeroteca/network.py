"""Redes para Gephi y programas similares: circulación de textos, autorías y personas mencionadas juntas."""
from collections import Counter, defaultdict
from itertools import combinations
from math import sqrt
from xml.sax.saxutils import quoteattr

from .language import fold

NETWORKS = {'circulation': 'Circulación de textos entre periódicos', 'authors': 'Autorías y periódicos', 'people': 'Personas mencionadas en los mismos textos'}


def _place(n):
    return n['name'] + (f" ({n['city']})" if n['city'] else '')


def build(db, texts, kind):
    """Devuelve nodos {id: datos} y enlaces [datos]. Un enlace reúne todos los textos que lo sostienen."""
    papers = {n['id']: n for n in db.rows('SELECT * FROM newspapers')}
    ids = {t['id'] for t in texts}
    nodes, support, skipped = {}, defaultdict(list), 0

    def paper(id):
        n = papers[id]
        nodes.setdefault('p:' + id, {'nombre': _place(n), 'tipo': 'periódico', 'ciudad': n['city'], 'pais': n['country'], 'lat': n['lat'], 'lon': n['lon']})
        return 'p:' + id

    if kind == 'circulation':
        everything = {t['id']: t for t in db.texts()}
        steps = [(p['newspaper_id'], p['date'], everything[p['text_id']]) for p in db.previous_of() if p['text_id'] in ids]
        steps += [(everything[t['reprint_of']]['newspaper_id'], everything[t['reprint_of']]['date'], t) for t in texts if t['reprint_of'] in everything]
        for source, when, t in steps:
            if source and t['newspaper_id']:
                support[paper(source), paper(t['newspaper_id'])].append((t, when))
            else:
                skipped += 1
    elif kind == 'authors':
        known = db.authors()
        for t in texts:
            if t['author'] and t['newspaper_id']:
                nodes.setdefault('a:' + t['author'], {'nombre': t['author'], 'tipo': 'autoría', 'wikidata': known.get(t['author'], {}).get('qid', ''), 'ciudad': '', 'pais': '', 'lat': None, 'lon': None})
                support['a:' + t['author'], paper(t['newspaper_id'])].append((t, ''))
    else:
        by_id, people = {t['id']: t for t in texts}, defaultdict(set)
        signed = {t['id']: {fold(t[k] or '') for k in ('author', 'signature')} for t in texts}
        for e in db.entities(ids):
            # La firma al pie no es una mención: uniría a la autora con todas las personas que nombra.
            if e['label'] == 'PER' and fold(e['name']) not in signed[e['text_id']]:
                people[e['text_id']].add(e['name'])
        for id, names in people.items():
            for a, b in combinations(sorted(names), 2):
                for n in (a, b):
                    nodes.setdefault('n:' + n, {'nombre': n, 'tipo': 'persona', 'ciudad': '', 'pais': '', 'lat': None, 'lon': None})
                support['n:' + a, 'n:' + b].append((by_id[id], ''))
    edges = [{'origen': a, 'destino': b, 'peso': len({t['id'] for t, _ in s}), 'textos': [t['title'] for t, _ in s], 'fechas': [(w, t['date']) for t, w in s]} for (a, b), s in support.items()]
    degree = Counter()
    for e in edges:
        degree[e['origen']] += e['peso']
        if e['destino'] != e['origen']:
            degree[e['destino']] += e['peso']
    for id, n in nodes.items():
        n['grado'] = degree[id]
    return nodes, sorted(edges, key=lambda e: (-e['peso'], e['origen'], e['destino'])), skipped


def directed(kind):
    return kind != 'people'


def node_rows(nodes):
    return [{'Id': id, 'Label': n['nombre'], 'Tipo': n['tipo'], 'Ciudad': n['ciudad'], 'País': n['pais'], 'Latitud': n['lat'], 'Longitud': n['lon'], 'Wikidata': n.get('wikidata', ''), 'Conexiones': n['grado']} for id, n in nodes.items()]


def edge_rows(nodes, edges, kind):
    return [{'Source': e['origen'], 'Target': e['destino'], 'Type': 'Directed' if directed(kind) else 'Undirected', 'Weight': e['peso'], 'De': nodes[e['origen']]['nombre'],
             'A': nodes[e['destino']]['nombre'], 'Textos': ' | '.join(dict.fromkeys(e['textos']))} for e in edges]


COLORS = {'periódico': (13, 136, 120), 'autoría': (214, 120, 40), 'persona': (92, 108, 160)}


def layout(nodes, edges, rounds=250):
    """Posición inicial por fuerzas (Fruchterman-Reingold), siempre la misma para la misma red."""
    import numpy as np
    ids = {id: i for i, id in enumerate(nodes)}
    n = len(ids)
    if not n:
        return {}
    place = np.random.default_rng(27).random((n, 2)) - .5
    a, b = (np.array([ids[e[k]] for e in edges], int) for k in ('origen', 'destino'))
    ideal = 1 / sqrt(n)
    for step in range(rounds):
        gap = place[:, None] - place[None]
        distance = np.maximum(np.sqrt((gap ** 2).sum(-1)), 1e-4)
        move = (gap * (ideal ** 2 / distance ** 2)[..., None]).sum(1) - place * ideal * 9
        pull = place[a] - place[b]
        pull = pull * np.sqrt((pull ** 2).sum(-1, keepdims=True)) / ideal
        np.add.at(move, a, -pull)
        np.add.at(move, b, pull)
        size = np.maximum(np.sqrt((move ** 2).sum(-1, keepdims=True)), 1e-9)
        place = place + move / size * np.minimum(size, .1 * (1 - step / rounds) + .002)
    spread = 90 * sqrt(n) / max(float(np.abs(place).max()), 1e-9)
    return {id: (round(float(x) * spread, 2), round(float(y) * spread, 2)) for id, (x, y) in zip(ids, place)}


def gexf(nodes, edges, kind):
    attributes = [('tipo', 'string'), ('ciudad', 'string'), ('pais', 'string'), ('lat', 'double'), ('lon', 'double'), ('wikidata', 'string')]
    out = ['<?xml version="1.0" encoding="UTF-8"?>', '<gexf xmlns="http://www.gexf.net/1.2draft" xmlns:viz="http://www.gexf.net/1.2draft/viz" version="1.2">', f'<graph defaultedgetype="{"directed" if directed(kind) else "undirected"}">', '<attributes class="node">']
    out += [f'<attribute id="{k}" title="{k}" type="{t}"/>' for k, t in attributes] + ['</attributes>', '<attributes class="edge"><attribute id="textos" title="textos" type="string"/></attributes>', '<nodes>']
    clean = lambda v: quoteattr(''.join(c for c in str(v) if c >= ' '))
    places = layout(nodes, edges)
    for id, n in nodes.items():
        r, g, b = COLORS[n['tipo']]
        look = f'<viz:size value="{5 + 3 * sqrt(n["grado"]):.1f}"/><viz:position x="{places[id][0]}" y="{places[id][1]}" z="0"/><viz:color r="{r}" g="{g}" b="{b}"/>'
        values = ''.join(f'<attvalue for="{k}" value={clean(n[k])}/>' for k, _ in attributes if n.get(k) not in (None, ''))
        out.append(f'<node id={clean(id)} label={clean(n["nombre"])}><attvalues>{values}</attvalues>{look}</node>')
    out.append('</nodes><edges>')
    for i, e in enumerate(edges):
        out.append(f'<edge id="{i}" source={clean(e["origen"])} target={clean(e["destino"])} weight="{e["peso"]}"><attvalues><attvalue for="textos" value={clean(" | ".join(dict.fromkeys(e["textos"])))}/></attvalues></edge>')
    return '\n'.join(out + ['</edges></graph></gexf>'])
