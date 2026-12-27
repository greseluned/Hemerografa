"""Búsqueda de temas sin lista previa (topic modeling).

Dos métodos: NMF sobre TF-IDF y LDA. El número de temas se puede fijar o dejar que se proponga, probando varios y
quedándose con el que da temas más coherentes (NPMI) y que menos cambian al quitar textos.
"""
import importlib.util
import math
import random
from itertools import combinations

import numpy as np

from .language import lemmas

METHODS = {'nmf': 'NMF (recomendado)', 'lda': 'LDA (el más usado en humanidades digitales)'}
# Verbos que aparecen en cualquier texto y no dicen de qué trata.
EMPTY = set('''creer dar deber decir dejar encontrar estar haber hablar hacer ir llegar llevar parecer pasar poder poner quedar querer saber salir seguir
ser tener tomar venir ver volver'''.split())
TOP = 10


def lda_available():
    return importlib.util.find_spec('tomotopy') is not None


def tokens(body):
    return [w for w in lemmas(body).split() if w not in EMPTY]


def fit_nmf(docs, count, seed=0, quick=False):
    from sklearn.decomposition import NMF
    from sklearn.feature_extraction.text import TfidfVectorizer
    vectorizer = TfidfVectorizer(max_df=.7, min_df=2, sublinear_tf=True, token_pattern=r'\S+')
    matrix = vectorizer.fit_transform([' '.join(d) for d in docs])
    count = min(count, matrix.shape[1], len(docs) - 1)
    model = NMF(n_components=count, init='nndsvda', random_state=seed, max_iter=200 if quick else 600, tol=1e-3 if quick else 1e-4)
    weights = model.fit_transform(matrix)
    vocabulary = vectorizer.get_feature_names_out()
    tops = [[(str(vocabulary[i]), float(c[i])) for i in c.argsort()[::-1][:TOP] if c[i] > 0] for c in model.components_]
    return weights / weights.sum(axis=1, keepdims=True).clip(1e-9), tops


def fit_lda(docs, count, seed=0, quick=False):
    import tomotopy as tp
    frequency = {}
    for d in docs:
        for w in set(d):
            frequency[w] = frequency.get(w, 0) + 1
    kept = [[w for w in d if 1 < frequency[w] <= .7 * len(docs)] for d in docs]
    if not any(kept):
        raise ValueError('sin vocabulario común')
    model = tp.LDAModel(k=count, alpha=.1, eta=.01, seed=seed + 1)
    for d in kept:
        if d:
            model.add_doc(d)
    model.burn_in = 100
    model.optim_interval = 10
    model.train(300 if quick else 1500, workers=1)  # con un solo hilo, el resultado se puede repetir
    found = (d.get_topic_dist() for d in model.docs)  # en el mismo orden en que entraron
    weights = np.array([next(found) if d else np.zeros(count) for d in kept])
    return weights, [[(w, float(p)) for w, p in model.get_topic_words(k, top_n=TOP)] for k in range(count)]


FIT = {'nmf': fit_nmf, 'lda': fit_lda}


def coherence(words, sets):
    """NPMI medio entre las palabras del tema: 1 si aparecen siempre juntas, 0 si coinciden por azar."""
    n, found = len(sets), []
    where = {w: {i for i, s in enumerate(sets) if w in s} for w in words}
    for a, b in combinations(words, 2):
        both = len(where[a] & where[b]) / n
        if not both:
            found.append(-1.)
        elif both == 1:
            found.append(0.)
        else:
            found.append(math.log(both * n * n / (len(where[a]) * len(where[b]))) / -math.log(both))
    return sum(found) / len(found) if found else 0.


def stability(docs, reference, fit, runs):
    """Cuánto se parecen los temas al repetir la búsqueda con el 80 % de los textos."""
    from scipy.optimize import linear_sum_assignment
    first, out = [{w for w, _ in t} for t in reference], []
    for r in range(runs):
        part = [docs[i] for i in sorted(random.Random(r).sample(range(len(docs)), max(3, round(.8 * len(docs)))))]
        try:
            other = [{w for w, _ in t} for t in fit(part, len(reference), 0, True)[1]]
        except ValueError:
            return 0.
        match = np.array([[len(a & b) / max(1, len(a | b)) for b in other] for a in first])
        i, j = linear_sum_assignment(-match)
        out.append(match[i, j].sum() / len(first))
    return float(np.mean(out))


def candidates(size):
    top = max(3, min(20, size // 4))
    return [k for k in (2, 3, 4, 5, 6, 7, 8, 10, 12, 15, 20) if k <= top]


def propose(docs, method='nmf', progress=None):
    """Prueba varios números de temas. Devuelve el mejor y los resultados de todos."""
    sets, tests, options = [set(d) for d in docs], [], candidates(len(docs))
    for n, k in enumerate(options):
        tops = FIT[method](docs, k, 0, True)[1]
        c = float(np.mean([coherence([w for w, _ in t], sets) for t in tops]))
        s = stability(docs, tops, FIT[method], 5 if method == 'nmf' else 3)
        tests.append({'temas': k, 'coherencia': c, 'estabilidad': s, 'nota': max(c, 0) * s})
        if progress:
            progress((n + 1) / len(options))
    # Con dos temas casi todo es estable pero dice poco: solo se proponen dos si no cabe otra cosa.
    eligible = [t for t in tests if t['temas'] > 2] or tests
    return max(eligible, key=lambda t: (t['nota'], -t['temas']))['temas'], tests


def discover(texts, count=None, method='nmf', progress=None):
    """Devuelve los temas, con sus palabras, textos y coherencia, y las pruebas hechas para elegir cuántos."""
    docs = [tokens(t['body']) for t in texts]
    tests = []
    if not count:
        count, tests = propose(docs, method, progress)
    share, tops = FIT[method](docs, count)
    sets, groups = [set(d) for d in docs], []
    for k, top in enumerate(tops):
        members = sorted([(float(share[i, k]), texts[i]) for i in range(len(texts)) if share[i, k] >= .3], key=lambda x: -x[0])
        groups.append({'palabras': [w for w, _ in top], 'pesos': top, 'textos': members, 'peso': float(share[:, k].mean()), 'coherencia': coherence([w for w, _ in top], sets)})
    return {'temas': sorted(groups, key=lambda g: -g['peso']), 'pruebas': tests, 'metodo': method, 'numero': len(tops)}


def keywords(title, body, count=25):
    """Palabras características de un solo texto: frecuentes en él y poco comunes en general."""
    from collections import Counter
    from .language import _frequency
    found = Counter(tokens(body))
    for w in tokens(title):
        found[w] += 2
    # Las muy raras suelen ser erratas de lectura; las muy comunes no distinguen.
    scored = [(w, (1 + math.log(n)) * max(0., 6.5 - _frequency(w))) for w, n in found.items() if n > 1 and _frequency(w) > 2]
    return sorted(scored, key=lambda x: -x[1])[:count]
