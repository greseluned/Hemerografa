"""Personas del catálogo y datos enlazados: propuestas para Wikidata y JSON-LD con schema.org. Nada de esto se envía: solo se preparan archivos."""
import json
import re
from datetime import date

from .db import composers_of, genres_of
from .language import fold

ENTITY = 'http://www.wikidata.org/entity/'
WORDS, MUSIC = 'autoría', 'música'
# Oficio según lo que consta en el catálogo: letrista, poeta, escritor o compositor.
LYRICIST, POET, WRITER, COMPOSER = ('Q822146', 'letrista'), ('Q49757', 'poeta'), ('Q36180', 'autoría de textos en prensa'), ('Q36834', 'compositor')
DOUBT = re.compile(r'autor[íi]a[^\n.]*(?:probable|disputa|dud|por confirmar|por comprobar)', re.I)
EXTERNAL = re.compile(r'^Compositor[^\n]*no según el impreso', re.M)


def is_person(name):
    return bool(name.strip()) and fold(name.strip()) != 'sin firma'


def signers(name, known):
    """Las personas de una firma conjunta («Ana Pérez y Luis Gil»). Solo se separan si una de ellas ya firma sola: hay apellidos con «y»."""
    parts = [p.strip() for p in name.split(' y ')]
    if len(parts) > 1 and all(len(p.split()) > 1 for p in parts) and any(p in known for p in parts):
        return parts
    return [name.strip()]


def people(texts):
    """{nombre: {'autoría': fichas, 'música': fichas}}, de la persona con más fichas a la que tiene menos."""
    known, out = {t['author'] for t in texts} | {c for t in texts for c in composers_of(t)}, {}
    for t in texts:
        for role, names in ((WORDS, signers(t['author'] or '', known)), (MUSIC, composers_of(t))):
            for name in dict.fromkeys(names):
                if is_person(name):
                    out.setdefault(name, {WORDS: [], MUSIC: []})[role].append(t)
    return dict(sorted(out.items(), key=lambda p: (-count(p[1]), p[0].casefold())))


def count(roles):
    return len({t['id'] for role in roles.values() for t in role})


def role_names(roles):
    return ' y '.join(n for n, r in (('letra o texto', WORDS), ('música', MUSIC)) if roles[r])


def incomplete(name):
    """Una sola palabra, o iniciales en lugar del nombre: no basta para identificar a nadie."""
    parts = name.split()
    initial = lambda p: bool(re.fullmatch(r'(?:[^\W\d_]\.?){1}(?:[^\W\d_]\.)*', p))
    return len(parts) < 2 or initial(parts[0]) or initial(parts[-1])


def reference(t):
    where = t['newspaper'] + (f" ({t['city']})" if t['city'] else '')
    return ', '.join(x for x in (f"«{t['title']}»", where, t['date'], t['number'] and 'n.º ' + t['number'], t['page'] and 'p. ' + t['page']) if x)


def proof(roles):
    """Fichas que sirven de referencia: sin las atribuciones dudosas ni los compositores tomados de un catálogo externo."""
    out = {WORDS: [t for t in roles[WORDS] if not DOUBT.search(t['notes'] or '')], MUSIC: [t for t in roles[MUSIC] if not EXTERNAL.search(t['notes'] or '') and not DOUBT.search(t['notes'] or '')]}
    return {r: sorted(v, key=lambda t: (not t['date'], t['date'] or '', t['title'])) for r, v in out.items()}


def jobs(roles):
    out = [LYRICIST if t['kind'] == 'canción' else POET if t['kind'] == 'poema' else WRITER for t in roles[WORDS]] + [COMPOSER for _ in roles[MUSIC]]
    return list(dict.fromkeys(out))


def describe(roles):
    found = [t for r in roles.values() for t in r]
    years = sorted({t['date'][:4] for t in found if t['date']})
    papers = list(dict.fromkeys(t['newspaper'] + (f" ({t['city']})" if t['city'] else '') for t in found if t['newspaper']))
    span = '' if not years else ', ' + years[0] + ('' if len(years) == 1 else '-' + years[-1])
    what = 'canciones' if all(t['kind'] == 'canción' for t in found) else 'textos'
    return ' y '.join(label for _, label in jobs(roles)) + (f'; {what} en {papers[0]}{span}' if papers else '')


def candidates(texts, authors):
    """Personas que se buscaron en Wikidata y no estaban, con sus referencias. Las que no se han buscado no se proponen."""
    out = []
    for name, roles in people(texts).items():
        if name not in authors or authors[name]['qid']:
            continue
        good = proof(roles)
        refs = [t for r in good.values() for t in r]
        online = [t for t in refs if re.match(r'https?://', t['url'] or '')]
        problem = 'nombre incompleto' if incomplete(name) else 'solo atribuciones dudosas o de catálogos externos' if not refs else 'sin referencia en línea' if not online else ''
        out.append({'name': name, 'roles': good, 'refs': refs, 'online': online, 'problem': problem, 'count': count(roles), 'description': describe(good) if refs else '', 'checked': authors[name]['checked'][:10]})
    return out


def table(found):
    return [{'Nombre': c['name'], 'Fichas': c['count'], 'Función': role_names(c['roles']) if c['refs'] else '', 'Descripción propuesta': c['description'], 'Antes de crearla': c['problem'] or 'lista para revisar',
             'Buscada en Wikidata el': c['checked'], 'Referencias': ' | '.join(dict.fromkeys(reference(t) for t in c['refs'])), 'Enlaces': ' | '.join(dict.fromkeys(t['url'] for t in c['online']))} for c in found]


def quickstatements(found, today=None):
    """Órdenes para QuickStatements (formato V1). Cada dato lleva su referencia; quien no tiene referencia en línea o nombre completo queda fuera."""
    today, lines = today or date.today(), []
    text = lambda s: '"' + re.sub(r'\s+', ' ', s.replace('"', '')).strip() + '"'
    source = lambda t: ['S854', text(t['url']), 'S813', f'+{today:%Y-%m-%d}T00:00:00Z/11']
    for c in found:
        if c['problem']:
            continue
        rows = [['Les', text(c['name'])], ['Des', text(c['description'][:240])], ['P31', 'Q5', *source(c['online'][0])]]
        for job, _ in jobs({r: [t for t in v if t in c['online']] for r, v in c['roles'].items()}):
            role = MUSIC if job == COMPOSER[0] else WORDS
            rows.append(['P106', job, *source(next(t for t in c['online'] if t in c['roles'][role]))])
        lines += ['CREATE'] + ['\t'.join(['LAST', *r]) for r in rows]
    return '\n'.join(lines) + ('\n' if lines else '')


def identified(t, known, authors):
    """[(nombre, Q…)] de quienes firman la letra y la música de una ficha y están enlazados."""
    names = [n for n in signers(t['author'] or '', known) if is_person(n)] + composers_of(t)
    return [[n, authors[n]['qid']] for n in dict.fromkeys(names) if authors.get(n, {}).get('qid')]


def jsonld(db, texts, title, intro='', author='', funding=''):
    """El catálogo descrito con schema.org. No incluye ninguna transcripción."""
    authors = db.authors()
    known = {t['author'] for t in db.texts()} | {c for t in db.texts() for c in composers_of(t)}
    concepts, persons, works = {}, {}, []
    for r in db.rows('SELECT x.text_id, t.label, t.uri FROM text_themes x JOIN themes t ON t.id=x.theme_id ORDER BY t.label'):
        concepts.setdefault(r['text_id'], []).append({'@type': 'DefinedTerm', 'name': r['label'], **({'@id': r['uri']} if r['uri'] else {})})

    def person(name):
        a = authors.get(name) or {}
        id = ENTITY + a['qid'] if a.get('qid') else '#persona-' + re.sub(r'[^\w]+', '-', fold(name)).strip('-')
        if id not in persons:
            same = [head + a[k] for k, head in (('viaf', 'https://viaf.org/viaf/'), ('bne', 'https://datos.bne.es/resource/'), ('wikipedia', '')) if a.get(k)]
            persons[id] = {'@type': 'Person', '@id': id, 'name': a.get('label') or name, 'birthDate': a.get('birth'), 'deathDate': a.get('death'), 'sameAs': [id, *same] if a.get('qid') else None}
        p = persons[id]
        if name != p['name'] and name not in p.setdefault('alternateName', []):
            p['alternateName'].append(name)
        return {'@id': id}
    for t in texts:
        song = t['kind'] == 'canción'
        words_by = [person(n) for n in signers(t['author'] or '', known) if is_person(n)]
        paper = {'@type': 'Periodical', 'name': t['newspaper'], 'url': t['newspaper_url']} if t['newspaper'] else None
        works.append({'@type': 'MusicComposition' if song else 'CreativeWork', '@id': '#' + t['id'], 'name': t['title'], 'additionalType': None if song else t['kind'], 'lyricist' if song else 'author': words_by,
                      'composer': [person(n) for n in composers_of(t)], 'genre': genres_of(t), 'datePublished': t['date'], 'isPartOf': paper and clean(paper), 'pagination': t['page'], 'url': t['url'], 'about': concepts.get(t['id'])})
    data = {'@type': 'Dataset', '@id': '#catalogo', 'name': title, 'description': intro or title, 'dateModified': f'{date.today():%Y-%m-%d}', 'creator': {'@type': 'Person', 'name': author} if author else None,
            'funding': {'@type': 'Grant', 'name': funding} if funding else None, 'hasPart': [{'@id': w['@id']} for w in works]}
    return {'@context': 'https://schema.org', '@graph': [clean(x) for x in (data, *persons.values(), *works)]}


def clean(row):
    return {k: v for k, v in row.items() if v not in (None, '', [])}


def script(data):
    """JSON que se puede escribir dentro de una etiqueta <script> sin que ningún dato la cierre."""
    return json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c').replace('\u2028', '\\u2028').replace('\u2029', '\\u2029')
