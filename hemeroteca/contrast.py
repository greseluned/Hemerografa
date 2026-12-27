"""Palabras que distinguen a cada grupo de textos (un periódico, una autora) del resto de la selección."""
from collections import Counter
from math import log, sqrt

from .topics import tokens


def distinctive(groups, top=8):
    """Razón de probabilidades ponderada (Monroe, Colaresi y Quinn, 2008) sobre los lemas de cada grupo.

    `groups` es {nombre: [transcripciones]}. Con un solo grupo no hay con qué comparar y se devuelven sus lemas más frecuentes.
    """
    counts = {name: Counter(w for body in bodies for w in tokens(body)) for name, bodies in groups.items()}
    if len(counts) < 2:
        return {name: [w for w, n in c.most_common(top) if n > 1] for name, c in counts.items()}
    total = sum(counts.values(), Counter())
    size = sum(total.values())
    out = {}
    for name, own in counts.items():
        n, rest = sum(own.values()), size - sum(own.values())
        scores = []
        for w, a in own.items():
            if a < 2 or not rest:
                continue
            b, prior = total[w] - a, total[w]
            # La frecuencia en toda la selección suaviza los casos con pocos datos.
            delta = log((a + prior) / (n + size - a - prior)) - log((b + prior) / (rest + size - b - prior))
            scores.append((delta / sqrt(1 / (a + prior) + 1 / (b + prior)), w))
        out[name] = [w for z, w in sorted(scores, key=lambda s: (-s[0], s[1]))[:top] if z > 0]
    return out
