"""Tesauro de la UNESCO: consulta sin conexión y sugerencia de descriptores.

Los datos proceden de http://vocabularies.unesco.org/thesaurus (SKOS), con licencia CC BY-SA 3.0 IGO.
"""
import json
import re
import zlib
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

import numpy as np

from .language import STOPWORDS, fold, nlp

BASE = 'http://vocabularies.unesco.org/thesaurus/concept'
ATTRIBUTION = 'Contiene información del Tesauro de la UNESCO, que la UNESCO pone a disposición con licencia CC BY-SA 3.0 IGO.'
# En las sugerencias no entran países, lenguas ni agrupaciones: sí en el desplegable.
SKIP = ('7', '3.35')


@lru_cache(maxsize=1)
def _load():
    raw = json.loads(zlib.decompress((Path(__file__).with_name('datos') / 'unesco.json.z').read_bytes()))
    concepts = {BASE + str(i): {'uri': BASE + str(i), 'es': es, 'en': en, 'alt': alt, 'broader': [BASE + str(b) for b in broader], 'group': group}
                for i, es, en, alt, broader, group in raw['conceptos']}
    return concepts, raw['grupos'], raw['version']


def concepts():
    return _load()[0]


def edition():
    return _load()[2]


def get(uri):
    return concepts().get(uri)


def group_name(concept):
    return _load()[1].get(concept['group'], '')


def path(concept):
    """De lo general a lo particular, para situar el descriptor."""
    out, seen = [concept['es']], {concept['uri']}
    while concept['broader'] and concept['broader'][0] in concepts() and concept['broader'][0] not in seen:
        concept = concepts()[concept['broader'][0]]
        seen.add(concept['uri'])
        out.append(concept['es'])
    return ' › '.join(out[::-1])


def label(uri):
    c = get(uri)
    if not c:
        return uri
    return c['es'] + (f" ({', '.join(c['alt'][:2])})" if c['alt'] else '') + f' · {group_name(c)}'


@lru_cache(maxsize=1)
def ordered():
    return sorted(concepts(), key=lambda u: fold(concepts()[u]['es']))


@lru_cache(maxsize=100_000)
def stem(word):
    word = fold(word)
    for end in ('es', 's'):
        if word.endswith(end) and len(word) > len(end) + 3:
            word = word[:-len(end)]
            break
    return word[:-1] if len(word) > 4 and word[-1] in 'aoe' else word


def _tokens(text):
    return [w for w in re.findall(r'[^\W\d_]+', text.lower()) if w not in STOPWORDS]


def _vector(word):
    v = nlp().vocab[word].vector
    n = np.linalg.norm(v)
    return v / n if n else None


@lru_cache(maxsize=1)
def _index():
    """Raíces de cada etiqueta y un vector medio por concepto."""
    uris, vectors, labels = [], [], []
    for uri, c in concepts().items():
        if c['group'].startswith(SKIP):
            continue
        names = [c['es']] + c['alt']
        found = [v for v in (_vector(w) for w in _tokens(c['es'])) if v is not None]
        uris.append(uri)
        vectors.append(np.mean(found, axis=0) if found else np.zeros(nlp().vocab.vectors_length))
        labels.append([[stem(w) for w in _tokens(n)] for n in names])
    m = np.array(vectors, dtype=np.float32)
    m /= np.linalg.norm(m, axis=1, keepdims=True).clip(1e-6)
    return uris, m, labels


def suggest(words, count=8):
    """Descriptores para una lista de palabras con peso [(palabra, peso)].

    Suma dos indicios: que las palabras aparezcan en las etiquetas o sinónimos, y que tengan un significado cercano
    (vectores de palabras). Es una sugerencia: la elección es de quien cataloga.
    """
    words = [(w, max(float(p), 0)) for w, p in words]
    total = sum(p for _, p in words)
    if not total:
        return []
    uris, matrix, labels = _index()
    weight = defaultdict(float)
    for w, p in words:
        weight[stem(w)] = max(weight[stem(w)], p / max(x for _, x in words))
    lexical = np.zeros(len(uris), dtype=np.float32)
    for i, names in enumerate(labels):
        best = 0.
        for j, tokens in enumerate(names):
            if tokens:
                hits = [weight.get(t, 0.) for t in tokens]
                if any(hits):
                    # Un término de varias palabras solo cuenta entero si aparecen todas.
                    best = max(best, sum(hits) / len(tokens) ** 1.5 * (len([h for h in hits if h]) / len(tokens)) ** .5 * (1 if j == 0 else .85) * (1.35 if len(tokens) > 1 and all(hits) else 1))
        lexical[i] = best
    vectors = [(_vector(w), p) for w, p in words]
    close = np.zeros(len(uris), dtype=np.float32)
    for v, p in vectors:
        if v is not None:
            close += (p / total) * np.maximum(matrix @ v, 0)
    if close.max() > 0:
        close = close / close.max()
    score = .55 * lexical + .45 * close ** 2
    out = []
    for i in np.argsort(-score)[:count]:
        why = [w for w, _ in words if any(stem(w) in tokens for tokens in labels[i])]
        out.append({'uri': uris[i], 'score': round(float(score[i]), 3), 'why': list(dict.fromkeys(why)),
                    'full': any(tokens and all(t in weight for t in tokens) for tokens in labels[i])})
    return out


def wildcard(word):
    """viajero → viajer*: así cuentan también plurales, femeninos y formas del verbo."""
    if len(word) < 6:
        return word + '*'
    return (word[:-2] if word[-2:] in ('ar', 'er', 'ir') else word[:-1] if word[-1] in 'aeo' else word) + '*'


def default_keywords(uri):
    """Palabras clave de partida para un descriptor: su nombre y sus sinónimos."""
    c, out = get(uri), []
    for name in [c['es']] + c['alt']:
        name = re.sub(r'\s*\(.*?\)', '', name).lower().strip()
        out.append(name if ' ' in name else wildcard(name))
    return ', '.join(dict.fromkeys(out))
