"""Reconstruye los datos de acentuación (hemeroteca/datos) a partir de fuentes públicas.

    python herramientas/entrenar_tildes.py carpeta_de_trabajo [--evaluar]

Descarga el diccionario es_ES de LibreOffice, AnCora y GSD (Universal Dependencies), Europarl (muestra de NLTK) y tres
novelas del Proyecto Gutenberg. Con --evaluar reserva «Los pazos de Ulloa» y parte de AnCora y mide los aciertos.
"""
import collections
import glob
import json
import random
import re
import sys
import urllib.request
import zipfile
import zlib
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import hemeroteca.accents as A  # noqa: E402

RAW = 'https://raw.githubusercontent.com/'
SOURCES = {
    'es_ES.dic': RAW + 'LibreOffice/dictionaries/master/es/es_ES.dic', 'es_ES.aff': RAW + 'LibreOffice/dictionaries/master/es/es_ES.aff',
    'es_ancora-ud-train.conllu': RAW + 'UniversalDependencies/UD_Spanish-AnCora/master/es_ancora-ud-train.conllu',
    'es_gsd-ud-train.conllu': RAW + 'UniversalDependencies/UD_Spanish-GSD/master/es_gsd-ud-train.conllu',
    'europarl_raw.zip': RAW + 'nltk/nltk_data/gh-pages/packages/corpora/europarl_raw.zip',
    'g_17073': RAW + 'GITenberg/La-Regenta_17073/master/17073-8.txt', 'g_18005': RAW + 'GITenberg/Los-pazos-de-Ulloa_18005/master/18005-8.txt',
    'g_17340': RAW + 'GITenberg/Marianela_17340/master/17340-8.txt',
}


def download(folder):
    for name, url in SOURCES.items():
        if not (folder / name).exists():
            print('descargando', name)
            (folder / name).write_bytes(urllib.request.urlopen(url, timeout=120).read())
    if not (folder / 'europarl_raw').exists():
        zipfile.ZipFile(folder / 'europarl_raw.zip').extractall(folder)


def expand(folder):
    """Despliega el diccionario Hunspell: cada raíz con todos sus sufijos y prefijos."""
    rules, cross = {'SFX': {}, 'PFX': {}}, {}
    for line in open(folder / 'es_ES.aff', encoding='utf-8'):
        p = line.split()
        if not p or p[0] not in rules:
            continue
        if len(p) == 4 and p[3].isdigit():
            cross[p[0], p[1]] = p[2] == 'Y'
            continue
        strip = '' if p[2] == '0' else p[2]
        add, _, more = p[3].partition('/')
        condition = p[4] if len(p) > 4 else '.'
        check = None if condition == '.' else re.compile(condition + '$' if p[0] == 'SFX' else '^' + condition)
        rules[p[0]].setdefault(p[1], []).append((strip, '' if add == '0' else add, more, check))

    def suffixes(word, flags, depth=0):
        yield word
        for flag in flags:
            for strip, add, more, check in rules['SFX'].get(flag, ()):
                if word.endswith(strip) and (check is None or check.search(word)):
                    new = word[:len(word) - len(strip)] + add
                    yield from suffixes(new, more, depth + 1) if more and depth < 2 else (new,)

    forms = set()
    for line in list(open(folder / 'es_ES.dic', encoding='utf-8'))[1:]:
        word, _, flags = line.strip().partition('/')
        if not word:
            continue
        base = set(suffixes(word, flags))
        forms |= base
        for flag in flags:
            for strip, add, _, check in rules['PFX'].get(flag, ()):
                forms |= {add + b[len(strip):] for b in (base if cross.get(('PFX', flag)) else [word]) if b.startswith(strip) and (check is None or check.search(b))}
    forms = {f.lower() for f in forms if re.fullmatch(r'[a-záéíóúüñ]+', f)}  # sin nombres propios
    forms |= set('qué quién quiénes cuál cuáles cómo cuándo dónde adónde cuánto cuánta cuántos cuántas aún tú él mí sí té sé dé más'.split())
    groups = collections.defaultdict(set)
    for f in forms:
        groups[A.plain_nfc(f)].add(f)
    data = b''.join(sorted(f"{k}\t{','.join(sorted(v))}\n".encode() for k, v in groups.items()))
    (A.DATA / 'formas.bin').write_bytes(zlib.compress(data, 9))
    print(len(forms), 'formas;', sum(len(v) > 1 for v in groups.values()), 'grupos con varias acentuaciones')


def book(folder, number):
    text = (folder / f'g_{number}').read_bytes().decode('latin-1')
    # La cabecera y el pie legales de Gutenberg van en inglés: fuera.
    a, b = text.find('*** START'), text.find('*** END')
    a = a if 0 <= a < len(text) * .1 else 0
    b = b if b > len(text) * .8 else next((i for i in (text.find('End of Project Gutenberg'), text.find('End of the Project Gutenberg')) if i > len(text) * .8), None)
    out = re.split(r'\r?\n\s*\r?\n', text[a:b])
    if len(text) < 50_000:
        raise ValueError(f'La novela {number} no se ha descargado bien.')
    return out


def treebank(path):
    return [line[9:].strip() for line in open(path, encoding='utf-8') if line.startswith('# text = ')]


def examples(paragraphs):
    for p in paragraphs:
        tokens = [m[0] for m in A.TOKEN.finditer(p)]
        if len(tokens) < 3:
            continue
        folded, context = A.contexts(tokens)
        for i, token in enumerate(tokens):
            low, key = A.OLD.get(token.lower(), token.lower()), folded[i]
            if not A.WORD.match(token) or key in A.FREE or len(key) < 2:
                continue
            forms = A.variants(key)
            if len(forms) > 1 and low in forms:
                yield forms.index(low), np.array([A.features(key, f, context(i)) for f in forms], dtype=np.int32), np.array([A._zipf(f) for f in forms], dtype=np.float32)


def fit(data, epochs=4, prior=.8):
    """Regresión logística sobre las formas posibles de cada palabra (AdaGrad, rasgos por hash)."""
    weights, squares = np.zeros(A.SIZE, np.float32), np.full(A.SIZE, 1e-2, np.float32)
    random.seed(1)
    for epoch in range(epochs):
        random.shuffle(data)
        wrong = 0
        for gold, rows, zipf in data:
            s = weights[rows].sum(1) + prior * zipf
            wrong += int(s.argmax()) != gold
            p = np.exp(s - s.max())
            p /= p.sum()
            if p[gold] > .98:
                continue
            for j in range(len(p)):
                g = p[j] - (j == gold)
                if abs(g) > .01:
                    squares[rows[j]] += g * g
                    weights[rows[j]] -= .18 * g / np.sqrt(squares[rows[j]])
        weights *= .995
        print(f'vuelta {epoch + 1}: {100 * wrong / len(data):.2f} % de error en entrenamiento', flush=True)
    scale = float(np.abs(weights).max() / 127)
    (A.DATA / 'acentos.bin').write_bytes(zlib.compress(np.round(weights / scale).astype(np.int8).tobytes(), 9))
    (A.DATA / 'acentos.json').write_text(json.dumps({'escala': scale, 'frecuencia': prior}))
    A._weights.cache_clear()


def evaluate(name, paragraphs):
    total = wrong = 0
    modern = lambda m: A._same_case(m[0], A.OLD[m[0].lower()]) if m[0].lower() in A.OLD else m[0]
    for p in paragraphs:
        gold = re.sub(r'[^\W\d_]+', modern, p.replace('_', ''))
        out, _ = A.correct(A.plain_nfc(gold))
        for a, b in zip(re.findall(r'[^\W\d_]+', gold), re.findall(r'[^\W\d_]+', out)):
            total += 1
            wrong += a != b
    print(f'{name}: {total} palabras, {100 * (1 - wrong / total):.2f} % bien')


def main():
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    A.DATA.mkdir(exist_ok=True)
    download(folder)
    expand(folder)
    A._forms.cache_clear()
    A.variants.cache_clear()
    news = treebank(folder / 'es_ancora-ud-train.conllu')
    books = {n: book(folder, n) for n in (17073, 18005, 17340)}
    euro = [line for f in sorted(glob.glob(str(folder / 'europarl_raw/spanish/*'))) for line in open(f, encoding='utf-8')]
    held = books.pop(18005) if '--evaluar' in sys.argv else None
    fit(list(examples(news[:-1200] + treebank(folder / 'es_gsd-ud-train.conllu') + euro + [p for b in books.values() for p in b] * 2)))
    evaluate('Prensa (AnCora, reservada)', news[-1200:])
    if held:
        evaluate('Los pazos de Ulloa (reservada)', held)
        print('Modelo de evaluación. Para el definitivo, repite sin --evaluar.')


if __name__ == '__main__':
    main()
