"""Envío de un corpus a Voyant Tools. Los textos solo salen del ordenador cuando se pide."""
import re
from collections import defaultdict
from urllib.parse import urlsplit

SERVER = 'https://voyant-tools.org'
GROUPS = {'text': 'Un documento por texto', 'author': 'Un documento por autora o autor', 'newspaper': 'Un documento por periódico', 'country': 'Un documento por país', 'kind': 'Un documento por tipo de texto', 'genre': 'Un documento por género musical', 'origin': 'Un documento con las letras originales y otro con las traducciones'}


def clean_server(address):
    address = (address or '').strip().rstrip('/') or SERVER
    parts = urlsplit(address if '://' in address else 'http://' + address)
    if parts.scheme not in ('http', 'https') or not parts.netloc:
        raise ValueError('Escribe la dirección completa, por ejemplo http://127.0.0.1:8888.')
    return f'{parts.scheme}://{parts.netloc}{parts.path}'.rstrip('/')


def file_name(text):
    return re.sub(r'\s+', ' ', re.sub(r'[\\/:*?"<>|\r\n\t]+', ' ', text)).strip(' .')[:120] or 'sin título'


def documents(texts, by='text'):
    """Pares (nombre, contenido). Por texto, el nombre empieza por la fecha: Voyant los ordena así cronológicamente."""
    texts = sorted((t for t in texts if t['body']), key=lambda t: (t['date'] or '9999', t['title']))
    if by == 'text':
        found = [(' - '.join(x for x in (t['date'] or 's. f.', t['author'] or 'Sin autoría', t['title']) if x), t['body']) for t in texts]
    else:
        groups = defaultdict(list)
        for t in texts:
            groups[t[by] or 'Sin dato'].append(t['body'])
        found = [(name, '\n\n'.join(bodies)) for name, bodies in sorted(groups.items())]
    out, used = [], set()
    for name, body in found:
        base = name = file_name(name)
        i = 2
        while name.casefold() in used:
            name, i = f'{base} ({i})', i + 1
        used.add(name.casefold())
        out.append((name + '.txt', body))
    return out


def send(docs, server=SERVER):
    """Crea el corpus y devuelve la dirección con la que se abre."""
    import requests
    if not docs:
        raise ValueError('No hay textos con transcripción que enviar.')
    answer = requests.post(server + '/trombone', data={'tool': 'corpus.CorpusMetadata', 'language': 'es'},
                           files=[('upload', (name, body.encode('utf-8'), 'text/plain')) for name, body in docs], timeout=(15, 180))
    answer.raise_for_status()
    try:
        id = answer.json()['corpus']['metadata']['id']
    except (ValueError, KeyError, TypeError):
        id = ''
    if not re.fullmatch(r'[\w.-]+', str(id)):
        raise RuntimeError('Voyant no ha devuelto un corpus.')
    return f'{server}/?corpus={id}&lang=es'
