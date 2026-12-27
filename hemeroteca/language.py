"""Lengua: tildes evidentes, nombres propios (NER), temas y palabras."""
import re
import unicodedata
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from functools import lru_cache

LABELS = {'PER': 'Personas', 'LOC': 'Lugares', 'ORG': 'Instituciones y prensa', 'MISC': 'Otros'}
STOPWORDS = set('''a al algo alguna alguno algunos ante antes aquel aquella así aun aún aunque bajo bien cada casi como cómo con contra cual cuál cuales
cuando cuándo cuanto de del desde donde dónde dos durante e el él ella ellas ellos en entonces entre era eran eres es esa esas ese eso esos esta está están
estas este esto estos fue fué fueron ha haber había habían han has hasta hay he la las le les lo los luego más mas me mi mí mis mismo mucho muchos muy nada ni no nos
nosotros nuestra nuestras nuestro nuestros o otra otras otro otros para pero poco por porque pues que qué quien quién quienes se sea según ser si sí sido siempre sin
sino sobre son soy su sus también tan tanto te tenía tener ti tiene tienen toda todas todo todos tu tú tus un una unas uno unos usted va vez vos y ya yo'''.split())


@lru_cache(maxsize=65536)
def _fold_char(c):
    if c in 'ñÑ':
        return 'ñ'
    base = unicodedata.normalize('NFD', c)[0].lower()
    return base if len(base) == 1 else c


def fold(text):
    """Minúsculas sin tildes; conserva la ñ y la longitud, para poder volver al texto original."""
    return ''.join(map(_fold_char, unicodedata.normalize('NFC', text or '')))


# Lectura ---------------------------------------------------------------
ACUTE = dict(zip('aeiouAEIOU', 'áéíóúÁÉÍÓÚ'))
VALID = set('áéíóúüñÁÉÍÓÚÜÑçÇ¿¡«»“”‘’—–…ºª°·')


def tidy_line(text):
    """Sustituye letras ajenas al español (à, ł, ā…) por la que corresponde y corrige espacios."""
    out = []
    for c in unicodedata.normalize('NFC', text):
        if ord(c) < 128 or c in VALID:
            out.append(c)
            continue
        base = {'ł': 'l', 'ı': 'i', 'ø': 'o', 'œ': 'oe', 'æ': 'ae', '，': ',', '。': '.', '：': ':', '；': ';', '！': '!', '？': '?', '（': '(', '）': ')', '－': '-', '″': '"', '„': '"'}.get(c)
        if base is None:
            base = unicodedata.normalize('NFKD', c)[0]
            base = ACUTE.get(base, base) if base.isascii() else ('' if unicodedata.category(c) == 'Lo' else c)
        out.append(base)
    text = ''.join(out)
    text = re.sub(r'\s+([,;:.!?])(?=\s|$)', r'\1', text)
    text = re.sub(r'^(?:lOh|IOh|10h|1Oh)\b', '¡Oh', text.strip())
    text = re.sub(r'^[-–]\s?(?=[¿¡]?[A-ZÁÉÍÓÚÑ])', '—', text)  # raya de diálogo
    return re.sub(r'\s+', ' ', text)


@lru_cache(maxsize=200_000)
def _frequency(word):
    from wordfreq import zipf_frequency
    return zipf_frequency(word, 'es')


def unknown_words(text):
    """Palabras que no están en el diccionario: casi siempre, erratas de lectura."""
    from .accents import known
    seen = {}
    for m in re.finditer(r"[^\W\d_]+(?:['’][^\W\d_]+)?", text):
        word = m[0]
        initial = m.start() == 0 or text[:m.start()].rstrip(' ¡¿"«(—')[-1:] in '.!?\n'
        if len(word) > 2 and not known(word) and _frequency(word.lower()) < 2.6 and (word[0].islower() or initial or "'" in word):
            seen.setdefault(word)
    return list(seen)


# Nombres propios -------------------------------------------------------
@lru_cache(maxsize=1)
def nlp():
    import spacy
    from spacy.util import compile_infix_regex
    pipe = spacy.load('es_core_news_md')
    # «¡Cecilia!—le dijo»: en la prensa antigua la raya y los signos van pegados a las palabras.
    pipe.tokenizer.infix_finditer = compile_infix_regex(list(pipe.Defaults.infixes) + [r'[—–!?¡¿»«“”"]', r'\.{2,}', r'…', r'(?<=\w)\.-+']).finditer
    return pipe


PLAIN_STOPWORDS = {fold(w) for w in STOPWORDS}
HONORIFICS = {'señor', 'señora', 'señorita', 'señores', 'sr', 'sra', 'srta', 'don', 'doña', 'd', 'da', 'dr', 'dra', 'doctor', 'doctora', 'ilustre', 'escritora',
              'escritor', 'poetisa', 'poeta', 'distinguida', 'general', 'profesora', 'profesor', 'el', 'la', 'los', 'las'}


def _prepare(body, verse):
    """Mismo largo que el original: titulares en mayúsculas y mayúscula de verso no confunden al modelo."""
    body = re.sub(r'[^\W\d_]{2,}', lambda m: _title(m[0]) if m[0].isupper() else m[0], body)
    if verse:
        def lower(m):
            previous = body[:m.start()].rstrip()
            starts_sentence = not previous or previous[-1] in '.!?'
            return m[0] if starts_sentence or _frequency(m[0].lower()) < 3 else m[0].lower()
        body = re.sub(r'(?m)(?<=^)[A-ZÁÉÍÓÚÑ]\w*', lower, body)
    return re.sub(r'(?<!\n)\n(?!\n)', ' ', body)


def _title(word):
    return word.lower() if word.lower() in STOPWORDS else word[0] + word[1:].lower()


_NAME = r'[A-ZÁÉÍÓÚÑ][^\W\d_]+'
# «la señora Pinto», «don José Pérez»: el tratamiento anuncia una persona.
TREATMENT = re.compile(r'(?<!\w)(?:[Ss]eñor(?:a|ita)?|[Dd]on|[Dd]oña|[Dd]octora?|S(?:r|ra|rta)\.|Dra?\.|D\.ª?|D\.a)\s+'
                       rf'((?:(?:De|Del)\s+(?:la\s+|los\s+|las\s+)?)?{_NAME}(?:\s+[A-Z]\.)?(?:\s+(?:(?:de|del|y|e)\s+(?:la\s+|los\s+|las\s+)?)?{_NAME}){{0,4}})')
OFFICES = {'ministro', 'ministra', 'presidente', 'presidenta', 'director', 'directora', 'gobernador', 'alcalde', 'embajador', 'cónsul', 'rector', 'obispo', 'general',
           'secretario', 'don', 'doña', 'juan tenorio'}


def _title_all(surface):
    return ' '.join(_title(w) if i else w[0] + w[1:].lower() for i, w in enumerate(surface.split()))


def find_mentions(body, verse=False, known=None):
    if not body.strip():
        return []
    text = _prepare(body, verse)
    found = []
    # Primero, los nombres que ya conoce el catálogo.
    flat = fold(text)
    if len(flat) == len(body):
        for name, label in sorted((known or {}).items(), key=lambda x: -len(x[0])):
            if fold(name) in PLAIN_STOPWORDS:
                continue
            pattern = r'(?<!\w)' + r'\s+'.join(re.escape(p) for p in fold(name).split()) + r'(?!\w)'
            for m in re.finditer(pattern, flat):
                if ' ' not in name and re.search(rf'{_NAME} de $', text[:m.start()][-40:]):
                    continue  # «Teresa de Jesús» no es el «Jesús» del catálogo
                if body[m.start()].isupper() and not _overlaps(found, m.start(), m.end()):
                    found.append({'start': m.start(), 'end': m.end(), 'label': label})
    for m in TREATMENT.finditer(text):
        if m[1].split()[0].lower() not in OFFICES and not _overlaps(found, m.start(1), m.end(1)):
            cut = next((c.start() for c in re.finditer(r'\s+[ye]\s+(\S+)', m[1]) if _is_name(c[1])), len(m[1]))  # «doña Fuencisla y Juan Javier» son dos
            found.append({'start': m.start(1), 'end': m.start(1) + cut, 'label': 'PER'})
    for tokens in _pieces(nlp()(text)):
        while tokens and (tokens[0].is_punct or tokens[0].pos_ in ('VERB', 'AUX', 'ADV', 'ADP', 'PRON', 'CCONJ', 'SCONJ', 'INTJ') and not _is_name(tokens[0].text)
                          or tokens[0].text[0].islower()
                          or (len(tokens) > 1 and tokens[0].pos_ == 'DET' and tokens[1].lower_.strip('.') in HONORIFICS)
                          or (len(tokens) > 1 and tokens[0].lower_.strip('.') in HONORIFICS - {'el', 'la', 'los', 'las', 'general'})
                          or (len(tokens) > 1 and fold(tokens[0].text) in STARTERS)):
            tokens = tokens[1:]
        if verse and len(tokens) > 2 and tokens[1].text in ('el', 'la', 'los', 'las', 'un', 'una') and (not tokens[0].idx or body[tokens[0].idx - 1] == '\n'):
            tokens = tokens[2:]  # «Reza el Avemaría»: el verbo abre el verso
        while tokens and (tokens[-1].is_punct or tokens[-1].text[0].islower()):
            tokens = tokens[:-1]
        if not tokens or '\n\n' in body[tokens[0].idx:tokens[-1].idx]:
            continue
        start, end = tokens[0].idx, tokens[-1].idx + len(tokens[-1].text.rstrip('.,;:-'))
        surface = body[start:end]
        if re.search(r'[,!?¡¿]', surface):
            continue
        if len(surface) < 3 or len(tokens) > 9 or not surface[0].isupper() or surface.lower() in STOPWORDS or _overlaps(found, start, end):
            continue
        # Dentro de un nombre solo van en minúscula las partículas: «Los dorados rayos del Sol» no lo es.
        if any(t.text[0].islower() and t.lower_ not in PARTICLES for t in tokens) or tokens[-1].text.isdigit():
            continue
        # En un titular todo en mayúsculas el modelo no distingue nombres: solo valen los que se repiten en el texto.
        if surface.isupper() and len(surface) > 4 and not re.search(r'(?<!\w)' + re.escape(_title_all(surface)) + r'(?!\w)', body):
            continue
        found.append({'start': start, 'end': end, 'label': tokens[0].ent_type_ or 'MISC', 'guess': True})
    found = _review(body, text, found, known or {})
    surnames = {}
    for m in found:
        m['surface'] = re.sub(r'\s+', ' ', body[m['start']:m['end']])
        if m['surface'].isupper() and len(m['surface']) > 4:
            m['surface'] = _title_all(m['surface'])
        if m['label'] == 'PER':
            surnames.update({fold(p): 1 for p in m['surface'].split()[1:]})
    for m in found:
        if ' ' not in m['surface'] and fold(m['surface']) in surnames and not _place(m['surface']):
            m['label'] = 'PER'  # «Pinto» en un texto que nombra a Mercedes Pinto
    return sorted(({k: m[k] for k in ('start', 'end', 'label', 'surface')} for m in found), key=lambda m: m['start'])


PARTICLES = {'de', 'del', 'la', 'las', 'los', 'el', 'y', 'e', 'i', 'von', 'van', 'da', 'di', 'du', 'des', 'of', 'the'}
STARTERS = {'tambien', 'mi', 'su', 'este', 'esta', 'estos', 'estas', 'aquel', 'aquella', 'tras', 'pero', 'ay', 'oh', 'ah', 'bah', 'hola', 'adios', 'gracias', 'un', 'una', 'unos', 'unas',
            'mademoiselle', 'monsieur', 'tio', 'tia', 'miss', 'mister', 'marques', 'marquesa', 'conde', 'condesa', 'mama', 'papa', 'vaya', 'mira', 'oye'}


def _is_name(word):
    from .gazetteer import GIVEN, PLACES
    return fold(word) in GIVEN or fold(word) in PLACES


def _place(name):
    from .gazetteer import PLACES
    return ' '.join(fold(name).split()) in PLACES


def _common(word):
    """Está en el diccionario como palabra corriente, con tildes o sin ellas."""
    from .accents import plain_nfc, variants
    return bool(variants(plain_nfc(word.lower())))


def _pieces(doc):
    """Entidades del modelo, cortadas donde un signo o una conjunción une dos nombres: «Bah!—y Nita», «Valeriana y Rufa»."""
    for ent in doc.ents:
        piece = []
        tokens = [t for t in ent if not t.is_space]
        if re.fullmatch(r'[^\W\d_]+(?:-[^\W\d_]+)+', ent.text) and all(_place(p) for p in ent.text.split('-')):
            continue  # «París-Berlín»: los dos lugares se buscan por separado
        for i, t in enumerate(tokens):
            joins = t.lower_ in ('y', 'e', 'a') and piece and i + 1 < len(tokens) and _is_name(piece[-1].text) and (_is_name(tokens[i + 1].text) or len(piece) == 1)
            if joins or re.fullmatch(r'[—–!?¡¿»«“”…]+|\.{2,}|[,;:]', t.text):
                yield piece
                piece = []
            else:
                piece.append(t)
        yield piece


def _review(body, text, found, known):
    """Revisa lo que propone el modelo con el texto entero a la vista: descarta palabras corrientes, decide un solo tipo por nombre y busca las veces que se le escaparon."""
    from .gazetteer import GIVEN, NEVER, ORG_HEAD, OTHER, PERSON_BEFORE, PLACE_BEFORE, PLACE_HEAD, PLACES, PRESS, SPEECH, SPEECH_BEFORE, SURNAMES, heads
    flat = fold(text)
    if len(flat) != len(body):
        return found
    groups = defaultdict(list)
    for m in found:
        groups[' '.join(flat[m['start']:m['end']].split())].append(m)
    parts = {w for name, ms in groups.items() if ' ' in name and any(m['label'] == 'PER' for m in ms) for w in name.split()}
    out = [m for m in found if not m.get('guess')]
    settled = {' '.join(flat[m['start']:m['end']].split()): m['label'] for m in out}
    decided = {}
    for name, ms in groups.items():
        if all(not m.get('guess') for m in ms):
            continue
        places = [m.span() for m in re.finditer(r'(?<!\w)' + r'\s+'.join(map(re.escape, name.split())) + r'(?!\w)', flat) if body[m.start()].isupper()]
        votes, inside = Counter(m['label'] for m in ms if m.get('guess')), 0
        person = place = 0
        for start, end in places:
            before = re.search(r'([^\W\d_]+)[.]?\s*$', flat[max(0, start - 30):start])
            after = re.match(r'[\s,—–.!?…-]*([^\W\d_]+)', flat[end:end + 30])
            before, after = before[1] if before else '', after[1] if after else ''
            inside += bool(before) and bool(re.search(r'\w\s+$', body[:start][-3:]))
            person += (before in PERSON_BEFORE) * 2 + (before in SPEECH_BEFORE) + (after in SPEECH)
            place += before in PLACE_BEFORE
        single, first = ' ' not in name, name.split()[0]
        if name in settled:
            label = settled[name]
        elif name in NEVER:
            label = None
        elif name in PRESS and _quoted(body, places):
            label = 'ORG'
        elif name in PLACES:
            label = 'LOC'
        elif name in OTHER:
            label = 'MISC'
        elif heads(name, ORG_HEAD):
            label = 'ORG' if name == 'sorbona' or not single else None
        elif heads(name, PLACE_HEAD):
            label = None if single else 'LOC'
        elif first in GIVEN or name in SURNAMES or (single and name in parts):
            label = 'PER'
        elif single and _common(name):
            # Palabra corriente con mayúscula («Bondad», «Cielo»): solo es un nombre si actúa como una persona.
            label = 'PER' if person >= 2 and inside and person > place else None
        elif single and not inside and person < 2 and _enclitic(name):
            label = None
        elif single:
            top = votes.most_common(1)[0][0]
            label = 'LOC' if place > person or (place and place == person and top == 'LOC') else 'PER' if person or top in ('PER', 'LOC') else top if top == 'ORG' or _quoted(body, places) else None
        else:
            top = votes.most_common(1)[0][0]
            tail = [w for w in name.split() if w not in PARTICLES]
            if all(_common(w) for w in tail) and top in ('MISC', 'PER', 'LOC') and not _quoted(body, places):
                label = None if top == 'MISC' or not inside else top
            else:
                label = 'PER' if person > place and top == 'MISC' else top
        decided[name] = label
        if label:
            out += [{**m, 'label': label} for m in ms if m.get('guess')]
    for name, label in sorted(decided.items(), key=lambda x: -len(x[0])):
        if label in ('PER', 'LOC', 'ORG') and (' ' in name or not _common(name) or name in PLACES or name in GIVEN or name in SURNAMES):
            for m in re.finditer(r'(?<!\w)' + r'\s+'.join(map(re.escape, name.split())) + r'(?!\w)', flat):
                if body[m.start()].isupper() and not _overlaps(out, m.start(), m.end()):
                    out.append({'start': m.start(), 'end': m.end(), 'label': label})
    # Nombres de pila y lugares conocidos que el modelo no vio.
    for m in re.finditer(r'[^\W\d_]+(?:[ ][^\W\d_]+){0,3}', flat):
        words = list(re.finditer(r'\S+', m[0]))
        i = 0
        while i < len(words):
            for j in range(len(words), i, -1):
                start, end = m.start() + words[i].start(), m.start() + words[j - 1].end()
                name = flat[start:end]
                sure = name in PLACES or name in GIVEN or name in SURNAMES
                if sure and body[start].isupper() and body[m.start() + words[j - 1].start()].isupper() and (j - i > 1 or not _common(name) or name in SURNAMES or name in PLACES and re.search(r'(?<!\w)(?:en|de|desde|hacia|hasta|a|para|por) $', flat[max(0, start - 8):start])) and not _overlaps(out, start, end):
                    if name in GIVEN:
                        more = re.match(rf'(?:\s+(?:de\s+(?:la\s+|los\s+)?)?{_NAME})+', body[end:])
                        if more and not _overlaps(out, end, end + more.end()) and (body[start:end + more.end()].isupper() or not any(_common(w) for w in words_in(more[0]) if w[0].isupper())):
                            end += more.end()
                    out.append({'start': start, 'end': end, 'label': 'LOC' if name in PLACES else 'PER'})
                    i = j - 1
                    break
            i += 1
    return out


def words_in(text):
    return re.findall(r'[^\W\d_]+', text)


def _enclitic(name):
    """«Oigamosles», «Levantase»: forma verbal con pronombre al empezar la frase."""
    return bool(re.search(r'(?:me|te|se|le|les|lo|los|la|las|nos|os|re|ran|ron|bamos|mos)$', name))


def _quoted(body, places):
    return any(re.search(r'[«“"]\s*$', body[max(0, a - 3):a]) and re.match(r'\s*[»”"]', body[b:b + 3]) for a, b in places)


def _overlaps(found, start, end):
    return any(start < m['end'] and end > m['start'] for m in found)


def similar_names(entities):
    """Parejas que quizá sean el mismo nombre: apellido suelto, errata de lectura o forma abreviada."""
    counts, places = Counter(), defaultdict(set)
    for e in entities:
        if e['label'] != 'MISC':
            counts[(e['label'], e['name'])] += 1
            places[(e['label'], e['name'])].add(e['text_id'])
    names = list(counts)
    pairs = []
    # De cuántas personas distintas podría ser cada apellido suelto.
    owners = Counter(w for label, name in names if label == 'PER' for w in set(fold(name).split()[1:]))
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if a[0] != b[0]:
                continue
            fa, fb = fold(a[1]), fold(b[1])
            short, long = (a, b) if len(fa) < len(fb) else (b, a)
            words_short, words_long = fold(short[1]).split(), fold(long[1]).split()
            if a[0] == 'PER' and set(words_short) < set(words_long) and places[short] & places[long]:
                pairs.append((short[1], long[1], a[0], 'aparecen en el mismo texto'))
            elif a[0] == 'PER' and len(words_short) == 1 and words_short[0] in words_long[1:] and owners[words_short[0]] == 1:
                pairs.append((short[1], long[1], a[0], 'es el único nombre completo con ese apellido'))
            elif min(len(fa), len(fb)) > 5 and abs(len(fa) - len(fb)) < 3 and SequenceMatcher(None, fa, fb).ratio() > .86:
                keep, drop = (a, b) if counts[a] >= counts[b] else (b, a)
                pairs.append((drop[1], keep[1], a[0], 'grafía casi igual'))
    return pairs


# Temas -----------------------------------------------------------------
def words(text):
    return re.findall(r'[^\W\d_]+', text)


def theme_pattern(keywords):
    parts = []
    for key in re.split(r'[,;\n]', keywords or ''):
        key = fold(key.strip())
        if key.strip('* '):
            parts.append(r'\s+'.join(re.escape(p).replace(r'\*', r'\w*') for p in key.split()))
    return re.compile(r'(?<!\w)(?:' + '|'.join(sorted(parts, key=len, reverse=True)) + r')(?!\w)') if parts else None


def measure_themes(body, themes):
    """Cuenta las palabras clave de cada tema y las expresa por cada 1.000 palabras."""
    flat, total = fold(body), len(words(body))
    out = []
    for theme in themes:
        pattern = theme_pattern(theme['keywords'])
        hits = Counter(re.sub(r'\s+', ' ', m[0]) for m in pattern.finditer(flat)) if pattern and total else Counter()
        n = sum(hits.values())
        out.append({'theme_id': theme['id'], 'tema': theme['label'], 'veces': n, 'por_mil': round(1000 * n / total, 1) if total else 0,
                    'palabras': ', '.join(f'{w} ({c})' if c > 1 else w for w, c in hits.most_common(8)), 'distintas': len(hits)})
    return sorted(out, key=lambda r: -r['veces'])


@lru_cache(maxsize=4096)
def lemmas(body):
    keep = []
    for t in nlp()(body):
        if t.pos_ in ('NOUN', 'ADJ', 'VERB') and len(t.text) > 3 and t.text.isalpha() and fold(t.lower_) not in STOPWORDS and _frequency(t.lower_) > 1:
            keep.append(t.lemma_.lower())
    return ' '.join(keep)


# Palabras --------------------------------------------------------------
def frequencies(texts, n=1, stop=True):
    counts, total = Counter(), 0
    for t in texts:
        tokens = [w.lower() for w in words(t['body'])]
        total += len(tokens)
        for i in range(len(tokens) - n + 1):
            gram = tokens[i:i + n]
            if not stop or (gram[0] not in STOPWORDS and gram[-1] not in STOPWORDS):
                counts[' '.join(gram)] += 1
    return counts, total


def concordance(texts, query, window=60):
    pattern = theme_pattern(query)
    rows = []
    if pattern:
        for t in texts:
            body = unicodedata.normalize('NFC', t['body']).replace('\n', ' ')
            for m in pattern.finditer(fold(body)):
                rows.append({'id': t['id'], 'Antes': body[max(0, m.start() - window):m.start()], 'Coincidencia': body[m.start():m.end()],
                             'Después': body[m.end():m.end() + window], 'Texto': t['title'], 'Periódico': t['newspaper'], 'Fecha': t['date']})
    return rows
