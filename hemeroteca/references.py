"""Metadatos automáticos: referencia o enlace de la biblioteca digital, y título y firma del propio texto."""
import re
from datetime import date
from html.parser import HTMLParser
from urllib.parse import parse_qs, urljoin, urlsplit

from .language import STOPWORDS, fold

BVPH = 'Biblioteca Virtual de Prensa Histórica'
LIBRARIES = {'prensahistorica.mcu.es': BVPH, 'hemerotecadigital.bne.es': 'Hemeroteca Digital, Biblioteca Nacional de España', 'bdh.bne.es': 'Biblioteca Digital Hispánica',
             'jable.ulpgc.es': 'Jable. Archivo de prensa digital de Canarias', 'anaforas.fic.edu.uy': 'Anáforas (Universidad de la República, Uruguay)',
             'hndm.iib.unam.mx': 'Hemeroteca Nacional Digital de México', 'memoriachilena.gob.cl': 'Memoria Chilena', 'archive.org': 'Internet Archive'}
MONTHS = {m: i for i, names in enumerate(['enero ene', 'febrero feb', 'marzo mar', 'abril abr', 'mayo may', 'junio jun', 'julio jul', 'agosto ago',
                                          'septiembre setiembre sep sept set', 'octubre oct', 'noviembre nov', 'diciembre dic'], 1) for m in names.split()}


def find_date(text):
    flat = fold(text)
    for m in re.finditer(r'\b(\d{1,2})\s+(?:de\s+)?([a-z]+)\.?\s*,?\s+(?:de\s+|del\s+)?(1[6-9]\d\d|20\d\d)\b', flat):
        if m[2] in MONTHS:
            try:
                return date(int(m[3]), MONTHS[m[2]], int(m[1])).isoformat()
            except ValueError:
                pass
    m = re.search(r'\b(\d{1,2})[/.-](\d{1,2})[/.-](1[6-9]\d\d|20\d\d)\b', flat)
    if m:
        try:
            return date(int(m[3]), int(m[2]), int(m[1])).isoformat()
        except ValueError:
            pass
    m = re.search(r'\b(1[6-9]\d\d)-(\d\d)-(\d\d)\b', flat)
    if m:
        try:
            return date(int(m[1]), int(m[2]), int(m[3])).isoformat()
        except ValueError:
            pass
    m = re.search(r'\b([a-z]+)\.?\s*,?\s+(?:de\s+|del\s+)?(1[6-9]\d\d)\b', flat)
    if m and m[1] in MONTHS:
        return f'{m[2]}-{MONTHS[m[1]]:02d}'
    return ''


def find_url(text):
    m = re.search(r'https?://[^\s<>"\]]+', text or '')
    if not m:
        return ''
    url = m[0].rstrip('.,;')
    return url[:-1] if url.endswith(')') and '(' not in url else url


def parse_reference(raw):
    """Lee una referencia pegada: «La Vanguardia : diario…: Año XXIII Número 113 - 11 Junio 1932», con o sin enlace, o la ficha entera copiada."""
    out = {}
    url = find_url(raw)
    if url:
        out['url'] = url
        host = (urlsplit(url).hostname or '').removeprefix('www.')
        library = next((name for domain, name in LIBRARIES.items() if host == domain or host.endswith('.' + domain)), '')
        if library:
            out['archive'] = library
    text = re.sub(r'\]\(https?://[^)]*\)|https?://\S+', ' ', raw or '').replace('[', ' ', 1) if '](' in (raw or '') else re.sub(r'https?://\S+', ' ', raw or '')
    text = text.replace('\u200c', '')
    lines = [re.sub(r'\s+', ' ', line).strip(' ]') for line in text.splitlines()]
    labels = record_labels(lines)
    title = labels.get('titulo') or next((line for line in lines if re.search(r'\b(?:Año|N[úu]mero|N[úu]m\.?|N\.?[ºo°])\s*[:.]?\s*[\dIVXLC]', line, re.I)), '') \
        or next((line for line in lines if find_date(line)), '')
    if title:
        out['reference'] = title
        m = re.search(r'\bA[ñÑ]o\s*[:.]?\s*([IVXLCDM]+|\d{1,3})\b', title, re.I)
        if m:
            out['volume'] = m[1].upper()
        m = re.search(r'\b(?:N[úu]mero|N[úu]m\.?|N\.?\s?[ºo°])\s*[:.]?\s*(\d[\d.]*)', title, re.I)
        if m:
            out['number'] = m[1].rstrip('.').replace('.', '')
        head = re.split(r'\s*[:,.;-]?\s*\b(?:A[ñÑ]o\s*[:.]?\s*(?:[IVXLCDM]+|\d+)\b|N[úu]mero\b|N[úu]m\b|N\.?\s?[º°])', title, maxsplit=1, flags=re.I)[0]
        head = re.split(r'\s+-\s+\d|\s+\d{1,2}[/ ]', head)[0].strip(' :-.,;')
        name, _, subtitle = head.partition(' : ')
        if name and len(name) < 90 and not name[0].isdigit():
            out['newspaper'] = name.strip()
            if subtitle.strip():
                out['subtitle'] = subtitle.strip()
    when = find_date(title) or find_date(labels.get('publicacion', ''))
    if when:
        out['date'] = when
    place = labels.get('nombre jerarquico lugar', '')
    if ' - ' in place:
        parts = [p.strip() for p in place.split(' - ')]
        out['country'], out['city'] = parts[0], parts[-1]
    elif labels.get('publicacion'):
        city = labels['publicacion'].split(' : ')[0].strip(' []')
        if city and len(city) < 50 and not any(c.isdigit() for c in city):
            out['city'] = city
    if 'country' not in out and 'filipin' in fold(out.get('subtitle', '')):
        out['country'] = 'Filipinas'
    holdings = [i for i, line in enumerate(lines) if fold(line).startswith('signatura')]
    if holdings:
        found = []
        for i in holdings:
            before = next((x for x in reversed(lines[:i]) if x), '')
            if before and not before.endswith(':'):
                found.append(f"{before} (sign. {lines[i].split(':', 1)[-1].strip()})")
        if found:
            out['library'] = '; '.join(dict.fromkeys(found))
    if labels.get('derechos'):
        out['rights'] = labels['derechos']
    return out


FIELDS = ('titulo', 'publicacion', 'nombre jerarquico lugar', 'derechos')


def record_labels(lines):
    """Pares «Etiqueta: valor» de una ficha, con el valor en la misma línea o en la siguiente."""
    out = {}
    for i, line in enumerate(lines):
        for field in FIELDS:
            if fold(line).startswith(field + ':') and field not in out:
                value = line[len(field) + 1:].strip() or next((x for x in lines[i + 1:i + 5] if x), '')
                if value and not value.endswith(':'):
                    out[field] = value
    return out


class _Record(HTMLParser):
    """Pasa la ficha a texto y recoge los enlaces."""
    BLOCKS = {'div', 'p', 'section', 'li', 'summary', 'details', 'br', 'h1', 'h2', 'tr', 'title'}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.links, self.skip, self.link = [], [], 0, None

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style'):
            self.skip += 1
        if tag in self.BLOCKS:
            self.parts.append('\n')
        if tag == 'a':
            self.link = [dict(attrs).get('href') or '', '']

    def handle_endtag(self, tag):
        if tag in ('script', 'style'):
            self.skip = max(0, self.skip - 1)
        if tag in self.BLOCKS:
            self.parts.append('\n')
        if tag == 'a' and self.link:
            self.links.append(tuple(self.link))
            self.link = None

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(re.sub(r'\s+', ' ', data))
            if self.link:
                self.link[1] += data


def parse_record(page, url):
    """Ficha HTML de la Biblioteca Virtual de Prensa Histórica."""
    parser = _Record()
    parser.feed(page)
    out = parse_reference(''.join(parser.parts))
    if 'newspaper' not in out:
        raise ValueError('la página no tiene el formato de ficha esperado')
    out['url'], out['archive'] = url, BVPH
    head = fold(out['newspaper'])
    for href, text in parser.links:
        # «En: La Vanguardia : diario filipino…» lleva a la cabecera del periódico.
        if 'registro.do?control=BVPH' in href and 'consulta_aut' not in href and fold(text).strip().startswith(head):
            out['newspaper_url'] = urljoin(url, href)
            break
    return out


def is_bvph(url):
    parts = urlsplit(url or '')
    return parts.scheme in ('http', 'https') and parts.hostname in ('prensahistorica.mcu.es', 'www.prensahistorica.mcu.es') and 'registro.do' in parts.path \
        and bool({'id', 'control'} & set(parse_qs(parts.query)))


def fetch_record(url):
    """Consulta la ficha pública en la BVPH. Solo a ese dominio y solo cuando la persona lo pide."""
    import requests
    if not is_bvph(url):
        raise ValueError('el enlace no es de una ficha de la Biblioteca Virtual de Prensa Histórica')
    url = url.replace('http://', 'https://', 1)
    response = requests.get(url, headers={'User-Agent': 'Hemeroteca/2 (local research catalogue)', 'Accept-Language': 'es'}, timeout=20)
    response.raise_for_status()
    if urlsplit(response.url).hostname not in ('prensahistorica.mcu.es', 'www.prensahistorica.mcu.es'):
        raise ValueError('la biblioteca ha redirigido a otra página')
    response.encoding = response.encoding if 'charset' in response.headers.get('Content-Type', '') else 'utf-8'
    return parse_record(response.text, url)


# Título y firma ----------------------------------------------------------
PARTICLES = {'de', 'del', 'la', 'las', 'los', 'y', 'e', 'i', 'da', 'do', 'von', 'van', 'san'}
NOT_NAMES = {'fin', 'continuara', 'traduccion', 'especial', 'poesia', 'poema', 'soneto', 'romance', 'cancion', 'para', 'capitulo', 'manila', 'madrid', 'barcelona', 'filipinas'}


def looks_like_name(line, strict=True):
    """«FEDERICO GARCÍA LORCA.», «Claro M. Recto», «F. S. V.»; no una frase ni una dedicatoria."""
    line = line.strip(' .—–-()*')
    parts = line.split()
    if not 1 <= len(parts) <= 7 or len(line) > 60 or re.search(r'[\d:;!?¡¿"«»,]', line) or fold(parts[0].strip('.')) in NOT_NAMES or fold(parts[0]) in ('a', 'al', 'en', 'el', 'la', 'los', 'las', 'un', 'una'):
        return False
    core = [p for p in parts if fold(p) not in PARTICLES]
    if not core or not all(p[0].isupper() for p in core):
        return False
    if any(fold(p) in STOPWORDS and len(p) > 1 and fold(p) not in PARTICLES for p in parts):
        return False
    initials = all(re.fullmatch(r'(?:[A-ZÁÉÍÓÚÑ]\.?)+', p) and len(p) <= 6 and ('.' in p or len(p) == 1) for p in core)
    return initials or len(core) >= 2 or (not strict and len(core[0]) > 3)


def tidy_name(line):
    line = re.sub(r'\s+', ' ', line.strip(' —–-()*'))
    if not re.search(r'(?:^|\s)[A-ZÁÉÍÓÚÑ]\.$', line):
        line = line.rstrip('.')
    if line.isupper():
        line = ' '.join(p if re.fullmatch(r'(?:[A-ZÁÉÍÓÚÑ]\.)+', p) or len(p) == 1 else p.lower() if i and fold(p) in PARTICLES else '-'.join(x[:1] + x[1:].lower() for x in p.split('-'))
                        for i, p in enumerate(line.split()))
    return line


def tidy_title(title, body, names=()):
    """Un título en mayúsculas pasa a minúsculas; conserva la mayúscula de los nombres propios que se reconocen."""
    title = re.sub(r'\s+', ' ', title).strip()
    title = title[:-1] if title.endswith('.') and not title.endswith('..') else title
    if not title.isupper():
        return title
    proper = {fold(w) for n in names for w in n.split() if w[:1].isupper()}
    proper |= {fold(m[1]) for m in re.finditer(r'(?<=[a-záéíóúñ,] )([A-ZÁÉÍÓÚÑ][a-záéíóúñ]{2,})', body)}
    out = re.sub(r'[^\W\d_]+', lambda m: m[0][0] + m[0][1:].lower() if fold(m[0]) in proper else m[0].lower(), title)
    return re.sub(r'[^\W\d_]', lambda m: m[0].upper(), out, count=1)


def match_author(signature, known):
    """Relaciona la firma con una autoría conocida si solo hay una posible: «García Lorca» → «Federico García Lorca»."""
    mine = {w for w in re.findall(r'\w+', fold(signature)) if len(w) > 1 and w not in PARTICLES}
    if not mine:
        return ''
    found = {name for name, forms in known.items() for form in [name] + forms if mine <= set(re.findall(r'\w+', fold(form)))}
    return found.pop() if len(found) == 1 else ''


def read_heading(text, known=None):
    """Propone título, firma, autoría, dedicatoria y tipo a partir del texto. `rest` es el texto sin título ni firma."""
    known = known or {}
    lines = [l.rstrip() for l in (text or '').replace('\r', '').split('\n')]
    filled = [i for i, l in enumerate(lines) if l.strip()]
    out = {}
    if len(filled) < 3:
        return {**out, 'rest': text or ''}
    used = set()
    names = [n for name, forms in known.items() for n in [name] + forms]

    # Título: primeras líneas cortas, en mayúsculas o separadas del cuerpo.
    first = filled[0]
    top = [first]
    if lines[first].isupper():
        for i in filled[1:4]:
            if lines[i].isupper() and not looks_like_name(lines[i]) and not lines[i].strip().startswith(('POR ', 'DE ')) and i - top[-1] <= 2:
                top.append(i)
            else:
                break
    head = ' '.join(lines[i].strip() for i in top)
    alone = first + 1 < len(lines) and not lines[first + 1].strip()
    byline_next = len(filled) > 1 and re.match(r'(?i)por\s+\S', lines[filled[1]].strip())
    if len(head) <= 160 and head[-1:] not in ',;' and not head[0].islower() and head[0] not in '—-' and (head.isupper() or '. ' not in head) and (head.isupper() or ((alone or byline_next) and len(head) <= 110)) \
            and not (looks_like_name(head) and match_author(head, known)) and (head.isupper() or not (head.endswith('.') and len(head.split()) > 8)):
        out['title'] = head
        used |= set(top)

    # Firma: «Por…» al principio, un nombre junto al título, o la última línea.
    start = [i for i in filled if i not in used][:4]
    signature = None
    for i in start:
        m = re.match(r'(?i)^por\s+(?:don\s+|doña\s+|d\.\s+)?(.{4,60})$', lines[i].strip())
        if m and looks_like_name(m[1], strict=False):
            signature = (m[1], [i])
            break
    if not signature:
        for i in filled[-3:][::-1]:
            line = re.sub(r'^(?:Por|POR|De|DE)\s+', '', lines[i].strip())
            if i not in used and looks_like_name(line, strict=not (line.isupper() or match_author(line, known))):
                signature = (line, [i])
                break
            if not re.search(r'\b1[6-9]\d\d\b', line) and not re.fullmatch(r'[\W_]*', line) and not re.fullmatch(r'\(?[A-ZÁÉÍÓÚÑ][\w ]{2,25}\)?[.,]?', line):
                break
    if not signature and used:
        for i in start[:2]:
            if looks_like_name(lines[i]) and (lines[i].isupper() or match_author(lines[i], known) or not lines[min(len(lines) - 1, i + 1)].strip()):
                signature = (lines[i].strip(), [i])
                break
    if signature:
        out['signature'] = re.sub(r'\s+', ' ', signature[0]).strip(' —–-')
        out['author'] = match_author(signature[0], known) or tidy_name(signature[0])
        used |= set(signature[1])

    for i in start[:2] if used else []:
        line = lines[i].strip()
        if i not in used and len(line) < 80 and re.match(r'(?:Para|PARA|A|Al|Dedicad[oa] a|A la memoria de)\s+(?:mi\s+|la\s+|don\s+|doña\s+)?[A-ZÁÉÍÓÚÑ]', line) and line[-1:] not in ',;' \
                and (i + 1 >= len(lines) or not lines[i + 1].strip()):
            out['dedication'] = line.strip(' .')
            break
    tail = lines[filled[-1]].strip()
    if len(tail) < 45 and re.search(r'\b1[6-9]\d\d\b', tail) and filled[-1] not in used:
        out['written'] = tail.strip(' .()')

    rest = [l for i, l in enumerate(lines) if i not in used]
    body = [l.strip() for l in rest if l.strip()]
    if 'title' in out:
        out['title'] = tidy_title(out['title'], '\n'.join(rest), names)
    if len(body) >= 6:
        sizes = [len(l) for l in body]
        length, mean = sorted(sizes)[len(body) // 2], sum(sizes) / len(sizes)
        uneven = (sum((n - mean) ** 2 for n in sizes) / len(sizes)) ** .5 / mean > .18
        capital = sum(l[:1].isupper() or l[:1] in '¡¿—"«' for l in body) / len(body)
        broken = sum(l.endswith('-') for l in body)
        if length < 62 and max(map(len, body)) < 100 and (not broken and (capital > .5 or uneven) or broken <= .04 * len(body) and capital > .5):
            out['kind'] = 'poema'
    out['rest'] = re.sub(r'\n{3,}', '\n\n', '\n'.join(rest)).strip()
    return out
