"""Acentuación: diccionario de formas del español (con toda la conjugación) y contexto de la frase.

1. Cada palabra se busca sin tildes en el diccionario. Si solo existe una forma, se usa esa (tambien → también).
2. Si existen varias (hablo/habló, esta/está, mas/más), decide un modelo que mira las palabras vecinas.
3. Los verbos con pronombres (sonriendoles) y los superlativos (pobrisimas) siguen las reglas generales de acentuación.
"""
import json
import math
import mmap
import re
import unicodedata
import zlib
from collections import Counter
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).with_name('datos')
ACUTE = dict(zip('aeiou', 'áéíóú'))
TOKEN = re.compile(r'[^\W\d_]+|[^\w\s]|\d+')
WORD = re.compile(r'[^\W\d_]+$')
SIZE = 1 << 19
# Tildes que hoy son optativas o de otra época: se respeta siempre lo impreso.
FREE = {'solo', 'este', 'esta_', 'estos', 'estas', 'ese', 'esa', 'esos', 'esas', 'aquel', 'aquella', 'aquellos', 'aquellas'}
OLD = {'á': 'a', 'é': 'e', 'ó': 'o', 'ú': 'u', 'fué': 'fue', 'fuí': 'fui', 'dió': 'dio', 'dí': 'di', 'vió': 'vio', 'ví': 'vi', 'fé': 'fe', 'pié': 'pie', 'rió': 'rio'}
_PROPER = '''Adrián Agustín Álvaro Andrés Ángel Ángela Ángeles Bárbara Benjamín Cándida César Damián Efraín Elías Fabián Félix Fermín Germán Hernán Héctor Inés Isaías Iván Jesús
Joaquín Jonás José Julián Lucía María Martín Matías Moisés Mónica Nicolás Óscar Ramón Raúl René Román Rubén Sebastián Simón Sofía Tomás Úrsula Valentín Verónica Víctor Zacarías
Álvarez Benítez Bermúdez Cortés Díaz Díez Domínguez Fernández García Gómez González Gutiérrez Guzmán Hernández Ibáñez Jiménez Juárez López Machín Márquez Marqués Martínez Méndez
Meléndez Núñez Ordóñez Páez Peláez Pérez Ramírez Rodríguez Sáez Sánchez Suárez Valdés Vázquez Velázquez Vélez Yáñez Alarcón Calderón Chacón Colón Garzón Gastón León Rincón
África América Bogotá Cádiz Canadá Córdoba Haití Japón Jaén Málaga Mérida México Moscú París Panamá Perú Túnez Bélgica Hungría Turquía'''.split()


def plain(word):
    """Quita solo las tildes agudas; conserva ñ y ü."""
    return ''.join(c for c in unicodedata.normalize('NFD', word) if c != '\u0301') if not word.isascii() else word


def plain_nfc(word):
    return unicodedata.normalize('NFC', plain(word))


class _Forms:
    """Lista ordenada «sin tildes TAB formas», consultada por búsqueda binaria sin cargarla entera."""
    def __init__(self, path):
        raw = path.read_bytes()
        self.data = zlib.decompress(raw)

    def get(self, key):
        target, data = key.encode() + b'\t', self.data
        low, high = 0, len(data)
        while low < high:
            middle = data.rfind(b'\n', 0, (low + high) // 2) + 1
            if middle < low:
                middle = low
            end = data.find(b'\n', middle)
            end = len(data) if end < 0 else end
            line = data[middle:end + 1]
            if line.startswith(target):
                return line[len(target):].strip().decode().split(',')
            if line < target:
                low = end + 1
            else:
                high = middle
        return []


PROPER = {plain_nfc(n.lower()): n.lower() for n in _PROPER}


@lru_cache(maxsize=1)
def _forms():
    return _Forms(DATA / 'formas.bin')


@lru_cache(maxsize=1)
def _weights():
    import numpy as np
    meta = json.loads((DATA / 'acentos.json').read_text(encoding='utf-8'))
    values = np.frombuffer(zlib.decompress((DATA / 'acentos.bin').read_bytes()), dtype=np.int8).astype(np.float32) * meta['escala']
    return values, meta['frecuencia']


@lru_cache(maxsize=200_000)
def variants(key):
    """Formas correctas de una palabra escrita sin tildes."""
    found = _forms().get(key)
    if found:
        return tuple(found)
    made = _superlative(key) or _with_pronouns(key)
    return (made,) if made else ()


def known(word):
    word = word.lower()
    if word in variants(plain_nfc(word)) or word in OLD:
        return True
    m = re.fullmatch(r'(.{3,}?)(?:ec|c)?it[oa]s?', word)  # diminutivos: teatritos
    return bool(m and any(variants(plain_nfc(m[1]) + end) for end in ('o', 'a', 'e', '')))


def _superlative(key):
    m = re.fullmatch(r'(.{2,})isim([oa]s?)', key)
    return f'{m[1]}ísim{m[2]}' if m else None


def _nuclei(word):
    """Posición de la vocal principal de cada sílaba."""
    out = []
    for m in re.finditer(r'(?<![qg])u?[aeiouáéíóúü]+|(?<=[qg])u(?=[ei])[eiéí][aeiouáéíóú]*|[aeiouáéíóúü]+', word):
        group, start = m[0], m.start()
        if start and word[start - 1] in 'qg' and group[0] == 'u' and len(group) > 1 and group[1] in 'eiéí':
            group, start = group[1:], start + 1
        strong = [i for i, c in enumerate(group) if c in 'aeoáéóíú']
        out += [start + i for i in strong] or [start + len(group) - 1]
    return out


def _stress(word):
    for i, c in enumerate(word):
        if c in 'áéíóú':
            return i
    nuclei = _nuclei(word)
    if not nuclei:
        return None
    return nuclei[-2] if word[-1] in 'aeiouns' and len(nuclei) > 1 else nuclei[-1]


def _with_pronouns(key):
    for cut in range(len(key) - 2, 2, -1):
        base, tail = key[:cut], key[cut:]
        if not re.fullmatch(r'(?:me|te|se|nos|os|lo|la|le|los|las|les){1,2}', tail):
            continue
        for candidate in (base, base + 's' if base.endswith('mo') else base):
            forms = _forms().get(candidate)
            verb = [f for f in forms if re.search(r'(?:[aei]ndo|[aeií]r|mos|[aeo]|[aeo]n|[aeéíáó]|d)$', f)]
            if not verb or (len(base) < 4 and base not in ('dar', 'ver', 'ir', 'da', 'di', 'haz', 'pon', 'ten', 'ven', 'dad', 'dan', 'den')):
                continue
            unaccented = [f for f in verb if f == candidate]
            stress = _stress((unaccented or verb)[0])
            whole = base + tail
            if stress is None or stress >= len(base):
                continue
            after = sum(n > stress for n in _nuclei(whole))
            mark = after >= 2 or (after == 1 and whole[-1] not in 'aeiouns') or (after == 0 and whole[-1] in 'aeiouns')
            hiatus = base[stress] in 'iu' and stress and base[stress - 1] in 'aeo'
            return whole[:stress] + ACUTE[whole[stress]] + whole[stress + 1:] if (mark or hiatus) and whole[stress] in ACUTE else whole
    return None


def _kind(form):
    """Clase de una forma: dónde lleva la tilde, contando desde el final."""
    for i in range(len(form) - 1, -1, -1):
        if form[i] in 'áéíóú':
            return str(min(len(form) - i, 6))
    return '0'


def features(key, form, context):
    p2, p1, n1, n2, asks = context
    a, s2, s3 = _kind(form), key[-2:], key[-3:]
    short = a + '|' + (key if len(key) < 4 else s2)
    items = (f'a{a}{s2}', f'b{a}{s3}', f'w{form}', f'p{short}|{p1}', f'n{short}|{n1}', f'P{short}|{p2}|{p1}', f'N{short}|{n1}|{n2}', f'x{short}|{p1[-2:]}|{n1[-2:]}',
             f's{a}{s3}|{p1[-3:]}', f't{a}{s3}|{n1[-3:]}', f'u{form}|{p1}', f'v{form}|{n1}', f'q{form}|{asks}', f'r{form}|{p1}|{n1}', f'y{form}|{p2}', f'z{form}|{n2}', f'k{short}|{p2}', f'l{short}|{n2}')
    return [zlib.crc32(i.encode()) % SIZE for i in items]


def contexts(tokens):
    """Vecinas (sin tildes) y si la frase pregunta o exclama, para cada palabra."""
    folded = [plain_nfc(t.lower()) for t in tokens]
    asks, state = [], '-'
    for t in tokens:
        if t in '¿¡':
            state = t
        elif t in '?!.':
            state = '-'
        asks.append(state)
    # «cómo?» sin signo de apertura
    mark = '-'
    for i in range(len(tokens) - 1, -1, -1):
        if tokens[i] in ('?', '!'):
            mark = tokens[i]
        elif tokens[i] in ('.', '¿', '¡', ';', ':'):
            mark = '-'
        if asks[i] == '-' and mark != '-':
            asks[i] = 'f'
    at = lambda i: folded[i] if 0 <= i < len(folded) else '#'
    return folded, lambda i: (at(i - 2), at(i - 1), at(i + 1), at(i + 2), asks[i])


def _score(key, forms, context):
    weights, scale = _weights()
    return [sum(float(weights[f]) for f in features(key, form, context)) + scale * _zipf(form) for form in forms]


@lru_cache(maxsize=200_000)
def _zipf(word):
    from wordfreq import zipf_frequency
    return zipf_frequency(word, 'es')


def _same_case(model, word):
    return ''.join(b.upper() if a.isupper() else b for a, b in zip(model, word))


def correct(text, add=0.5, change=5.0, modern=False):
    """Corrige las tildes. `add` y `change` son la ventaja que necesita el modelo para ponerlas o para cambiar una impresa.

    Devuelve el texto y los cambios, cada uno con su posición en el resultado.
    """
    text = unicodedata.normalize('NFC', text)
    spans = [(m.start(), m.end(), m[0]) for m in TOKEN.finditer(text)]
    tokens = [s[2] for s in spans]
    folded, context = contexts(tokens)
    out, last, changes, length = [], 0, [], 0
    for i, (start, end, word) in enumerate(spans):
        if not WORD.match(word):
            continue
        low, key = word.lower(), folded[i]
        best = _decide(low, key, word, context(i), add, change, modern, i == 0 or tokens[i - 1] in '.?!¿¡—"«:')
        if best and best != low:
            new = _same_case(word, best)
            out += [text[last:start], new]
            length += start - last + len(new)
            changes.append({'antes': word, 'después': new, 'inicio': length - len(new), 'fin': length})
            last = end
    out.append(text[last:])
    return ''.join(out), changes


def _decide(low, key, word, context, add, change, modern, opens):
    if low in OLD:
        return OLD[low] if modern else low
    if key in FREE or len(key) < 2 or (len(word) < 5 and word.isupper() and len(word) > 1):
        return low
    if word[0].isupper() and low == key and key in PROPER and (not opens or not variants(key)):
        return PROPER[key]
    if key == 'cuanto' and context[2] in ('mas', 'menos', 'mayor', 'mejor', 'antes') and context[4] == '-':
        return 'cuanto'
    forms = variants(key)
    if not forms:
        # Nombres propios y voces que no están en el diccionario: solo si la forma con tilde es claramente la usual.
        if low == key and len(key) > 3:
            best = max((key[:j] + ACUTE[c] + key[j + 1:] for j, c in enumerate(key) if c in ACUTE), key=_zipf, default=None)
            if best and _zipf(best) > 2.8 and _zipf(best) - _zipf(key) > .6:
                return best
        return low
    if word[0].isupper() and not opens and low == key and _zipf(key) > 0 and key not in forms:
        # Un nombre propio sin tilde puede ser otro (Garcia, sí; Peron, no siempre): manda la frecuencia.
        return forms[0] if len(forms) == 1 and _zipf(forms[0]) >= _zipf(key) else low
    if len(forms) == 1:
        return forms[0]
    forms = _after_si(forms, key, context)
    scores = dict(zip(forms, _score(key, forms, context)))
    best = max(scores, key=scores.get)
    if best == low:
        return low
    if low not in scores:
        return best
    margin = scores[best] - scores[low]
    return best if margin > (add if low == key else change) else low


def _after_si(forms, key, context):
    """Tras el «si» condicional no va futuro: «si usara», no «si usará». Sí en «no sé si usará»."""
    p2, p1 = context[0], context[1]
    if key in forms and (p1 == 'si' and p2 not in ('se', 'sabe', 'saber', 'sabemos', 'pregunto', 'ver') or p2 == 'si' and p1 in ('no', 'se', 'me', 'le', 'lo', 'la', 'nos', 'te', 'les')):
        return tuple(f for f in forms if not re.search(r'r(?:á|án|ás|é)$', f)) or forms
    return forms


def doubtful(text, margin=2.5):
    """Palabras cuya tilde depende del sentido y en las que el modelo no está seguro: [(contexto, palabra, alternativa)]."""
    text = unicodedata.normalize('NFC', text)
    spans = [(m.start(), m.end(), m[0]) for m in TOKEN.finditer(text)]
    folded, context = contexts([s[2] for s in spans])
    out = []
    for i, (start, end, word) in enumerate(spans):
        key, low = folded[i], word.lower()
        if not WORD.match(word) or key in FREE or low in OLD or len(key) < 2 or word.isupper():
            continue
        forms = _after_si(variants(key), key, context(i))
        if len(forms) < 2 or low not in forms:
            continue
        scores = dict(zip(forms, _score(key, forms, context(i))))
        other = max((f for f in forms if f != low), key=scores.get)
        if scores[low] - scores[other] < margin:
            around = text[max(0, start - 35):start], text[end:end + 35]
            out.append({'inicio': start, 'antes': around[0].replace('\n', ' '), 'palabra': word, 'después': around[1].replace('\n', ' '), 'otra': _same_case(word, other)})
    return out


# Espacios y signos que la lectura se come --------------------------------
GLUED = {'yel': 'y el', 'yla': 'y la', 'ylos': 'y los', 'ylas': 'y las', 'yen': 'y en', 'yque': 'y que', 'yde': 'y de', 'dela': 'de la', 'delas': 'de las', 'delos': 'de los', 'enel': 'en el',
         'enla': 'en la', 'conel': 'con el', 'conla': 'con la', 'porel': 'por el', 'porla': 'por la', 'alos': 'a los', 'alas_': 'a las', 'quela': 'que la', 'queel': 'que el', 'dequel': 'de que el'}


def split_glued(text):
    """Separa palabras pegadas (Tenianuna → Tenian una) y repone el espacio tras un signo. Devuelve el texto y los cambios."""
    changes = []
    seen = Counter(m[0].lower() for m in re.finditer(r'[^\W\d_]+', text))
    text = re.sub(r'(?<=[a-záéíóúñü]{2})([.!?;:])(?=[¿¡«"]?[A-ZÁÉÍÓÚÑ])', r'\1 ', text)
    text = re.sub(r'(?<=[^\W\d_]{2}),(?=[^\W\d_])', ', ', text)

    def real(part):
        return (known(part) or bool(variants(plain_nfc(part)))) and _zipf(part) > 2.2 or seen[part] > 1 and len(part) > 4

    def fix(m):
        word = m[0]
        low = word.lower()
        if low in GLUED:
            new = _same_case(word[0], GLUED[low][0]) + GLUED[low][1:]
        elif len(word) < 7 or variants(plain_nfc(low)) or _zipf(low) > 1.5 or (word[0].isupper() and seen[low] > 1):
            return word
        else:
            best = None
            for i in range(1, len(low)):
                a, b = low[:i], low[i:]
                if (len(a) < 3 and a not in ('a', 'y', 'o', 'de', 'el', 'la', 'en', 'un', 'se', 'no', 'lo', 'le', 'al', 'su', 'mi', 'me', 'te', 'si', 'ya')) or \
                        (len(b) < 3 and b not in ('a', 'y', 'o', 'de', 'el', 'la', 'en', 'un', 'se', 'no', 'lo', 'le', 'al', 'su', 'mi')) or not real(a) or not real(b):
                    continue
                value = min(_zipf(a) if not seen[a] > 1 else 5, _zipf(b) if not seen[b] > 1 else 5)
                if best is None or value > best[0]:
                    best = (value, i)
            if not best or best[0] < (2.2 if min(best[1], len(low) - best[1]) >= 5 else 3.2):
                return word
            new = word[:best[1]] + ' ' + word[best[1]:]
        changes.append({'antes': word, 'después': new})
        return new

    # «lashermanasChin»: una mayúscula en medio marca la separación.
    text = re.sub(r'(?<=[a-záéíóúñ]{3})(?=[A-ZÁÉÍÓÚÑ][a-záéíóúñ]{2})', ' ', text)
    text = re.sub(r'[^\W\d_]+', fix, text)

    def opening(m):
        rest = m[2]
        if known(m[1] + rest) or not known(rest) or '!' not in re.split(r'[.?\n¡]', text[m.end():], maxsplit=1)[0]:
            return m[0]
        changes.append({'antes': m[0], 'después': '¡' + rest})
        return '¡' + rest
    return re.sub(r'(?<![\w¡])([iIl])([^\W\d_]{2,})', opening, text), changes


def summary(changes):
    counts = Counter(f"{c['antes']} → {c['después']}" for c in changes)
    return [f'{k} ({n})' if n > 1 else k for k, n in sorted(counts.items(), key=lambda x: (-x[1], x[0].lower()))]
