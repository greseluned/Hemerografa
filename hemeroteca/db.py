"""Base de datos SQLite: una ficha por texto publicado."""
import json
import os
import re
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timezone
from pathlib import Path
from uuid import uuid4

from .language import fold

VERSION = 7
SCHEMA = '''
CREATE TABLE newspapers (id TEXT PRIMARY KEY, name TEXT NOT NULL, city TEXT DEFAULT '', country TEXT DEFAULT '',
  lat REAL, lon REAL, notes TEXT DEFAULT '', UNIQUE(name, city));
CREATE TABLE texts (id TEXT PRIMARY KEY, kind TEXT NOT NULL, title TEXT NOT NULL, author TEXT DEFAULT '',
  signature TEXT DEFAULT '', newspaper_id TEXT REFERENCES newspapers(id), date TEXT DEFAULT '', number TEXT DEFAULT '',
  page TEXT DEFAULT '', section TEXT DEFAULT '', relation TEXT DEFAULT '', url TEXT DEFAULT '', archive TEXT DEFAULT '',
  notes TEXT DEFAULT '', reprint_of TEXT REFERENCES texts(id) ON DELETE SET NULL, body TEXT DEFAULT '',
  status TEXT DEFAULT 'sin transcribir', created TEXT, updated TEXT);
CREATE TABLE images (id TEXT PRIMARY KEY, text_id TEXT NOT NULL REFERENCES texts(id) ON DELETE CASCADE, path TEXT NOT NULL,
  sha256 TEXT, name TEXT, position INTEGER, edit TEXT DEFAULT '{}', zones TEXT DEFAULT '[]');
CREATE TABLE versions (id TEXT PRIMARY KEY, text_id TEXT NOT NULL REFERENCES texts(id) ON DELETE CASCADE, body TEXT NOT NULL,
  origin TEXT, detail TEXT DEFAULT '{}', created TEXT);
CREATE TABLE themes (id TEXT PRIMARY KEY, label TEXT NOT NULL UNIQUE, keywords TEXT DEFAULT '');
CREATE TABLE text_themes (text_id TEXT NOT NULL REFERENCES texts(id) ON DELETE CASCADE,
  theme_id TEXT NOT NULL REFERENCES themes(id) ON DELETE CASCADE, PRIMARY KEY(text_id, theme_id));
CREATE TABLE mentions (id TEXT PRIMARY KEY, text_id TEXT NOT NULL REFERENCES texts(id) ON DELETE CASCADE, surface TEXT NOT NULL,
  label TEXT NOT NULL, start INTEGER, end INTEGER);
CREATE TABLE entity_rules (variant TEXT PRIMARY KEY, target TEXT NOT NULL, label TEXT NOT NULL, ignored INTEGER DEFAULT 0);
CREATE TABLE settings (id TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE INDEX mentions_text ON mentions(text_id);
CREATE INDEX images_text ON images(text_id);
'''
TABLES = ('newspapers', 'texts', 'images', 'versions', 'themes', 'text_themes', 'mentions', 'entity_rules', 'settings', 'previous', 'authors', 'leads')

KINDS = ['artículo', 'poema', 'canción', 'entrevista', 'crónica', 'reseña o crítica', 'cuento o relato', 'cuento infantil', 'carta', 'conferencia o discurso',
         'noticia breve', 'anuncio', 'otro']
VERSE = {'poema', 'canción'}  # respetan las líneas y las estrofas
# Qué es cada aparición localizada en una hemeroteca. Las homónimas se guardan para no volver a revisarlas.
LEADS = ['por comprobar', 'texto firmado', 'sobre ella', 'mención', 'anuncio de libro', 'recitado o representación', 'homónima']
# Géneros musicales propuestos para las canciones. Cada proyecto añade los suyos al escribirlos; una canción puede tener varios, separados por «; ».
GENRES = ['Balada', 'Bolero', 'Canción', 'Danza', 'Fox-trot', 'Habanera', 'Himno', 'Rumba', 'Tango', 'Vals']
NO_GENRE = 'Sin género indicado'
NO_COMPOSER = 'Sin compositor'
WITH_SCORE, WITHOUT_SCORE = 'Con partitura', 'Sin partitura'
# Si la letra se escribió en español o viene de otra lengua. Vacío: sin determinar.
ORIGINS = ['Original', 'Traducción o versión', 'Letra nueva para una música anterior']
NO_ORIGIN = 'Sin determinar'
STATUS = ['sin transcribir', 'por revisar', 'revisado']
# Temas iniciales de un catálogo nuevo: descriptor del tesauro de la UNESCO, su nombre y palabras clave.
SEED_THEMES = {
    'Matrimonio': (436, 'matrimoni*, conyugal*, cónyuge*, esposo*, esposa*, casad*, boda*'),
    'Divorcio': (7816, 'divorci*, separación conyugal'),
    'Derechos de la mujer': (7728, 'feminis*, sufragi*, voto femenino, derechos de la mujer, emancipa*, igualdad'),
    'Educación': (2, 'educa*, escuela*, maestr*, enseñanza, pedag*, universi*, instrucción'),
    'Madre': (11949, 'madre*, matern*'),
    'Infancia': (1666, 'niñ*, infan*, huérfan*'),
    'Exiliado': (10577, 'exili*, destierr*, desterrad*, expatriad*'),
    'Emigración': (9602, 'emigra*'),
    'Viaje': (661, 'viaj*, barco*, travesía'),
    'Literatura': (328, 'novela*, poesía*, poeta*, poetisa*, verso*, escritor*, literat*, libro*'),
    'Teatro': (356, 'teatr*, comedia*, drama*, escenari*, actriz, actrices, actor*'),
    'Cine': (350, 'cine*, película*'),
    'Vida cultural': (6971, 'conferenci*, ateneo*, recital*, tribuna, homenaje*, velada*'),
    'Política': (15289, 'gobierno*, repúblic*, dictad*, ministr*, polític*, elecci*, parlament*, presidente*'),
    'Religión': (289, 'iglesia*, dios, religi*, católic*, virgen, altar*, oraci*, sacerdot*'),
    'Salud': (238, 'higien*, salud, médic*, enferm*, locura, psiquiat*, manicomio*'),
    'Trabajo': (683, 'obrer*, trabajador*, huelga*, sindicat*, salario*'),
    'Pobreza': (7235, 'pobreza, miseria, mendig*'),
    'Afectividad': (1597, 'amor*, amad*, beso*, cariño*, pasión'),
    'Medio ambiente natural': (3278, 'flor, flores, jardín*, mar, montaña*, río*, cielo, primavera'),
    'Muerte': (1672, 'muert*, morir, tumba*, sepulcr*, luto'),
}
# Descriptor que corresponde a los temas que traían las versiones anteriores.
OLD_THEMES = {'Matrimonio y divorcio': 436, 'Derechos de la mujer': 7728, 'Educación': 2, 'Maternidad e infancia': 1666, 'Exilio y viaje': 10577, 'Literatura': 328, 'Teatro y cine': 356,
              'Conferencias y vida cultural': 6971, 'Política': 15289, 'Religión': 289, 'Salud e higiene': 238, 'Trabajo y cuestión social': 683, 'Amor': 1597, 'Naturaleza': 3278, 'Muerte': 1672}
UNESCO = 'http://vocabularies.unesco.org/thesaurus/concept'


# Cambios desde la primera versión, para no perder catálogos ya empezados.
MIGRATIONS = {2: ["ALTER TABLE newspapers ADD COLUMN subtitle TEXT DEFAULT ''", "ALTER TABLE newspapers ADD COLUMN url TEXT DEFAULT ''",
                  "ALTER TABLE texts ADD COLUMN volume TEXT DEFAULT ''", "ALTER TABLE texts ADD COLUMN library TEXT DEFAULT ''",
                  "ALTER TABLE texts ADD COLUMN rights TEXT DEFAULT ''", "ALTER TABLE texts ADD COLUMN reference TEXT DEFAULT ''"],
              3: ['''CREATE TABLE previous (id TEXT PRIMARY KEY, text_id TEXT NOT NULL REFERENCES texts(id) ON DELETE CASCADE,
                     newspaper_id TEXT NOT NULL REFERENCES newspapers(id), date TEXT DEFAULT '', title TEXT DEFAULT '', url TEXT DEFAULT '', notes TEXT DEFAULT '')''',
                  'CREATE INDEX previous_text ON previous(text_id)', 'ALTER TABLE texts ADD COLUMN open_text INTEGER DEFAULT 0'],
              4: ["ALTER TABLE themes ADD COLUMN uri TEXT DEFAULT ''",
                  '''CREATE TABLE authors (id TEXT PRIMARY KEY, name TEXT NOT NULL UNIQUE, qid TEXT DEFAULT '', label TEXT DEFAULT '', description TEXT DEFAULT '', birth TEXT DEFAULT '',
                     death TEXT DEFAULT '', viaf TEXT DEFAULT '', bne TEXT DEFAULT '', wikipedia TEXT DEFAULT '', checked TEXT DEFAULT '')''']
              + [f"UPDATE themes SET uri='{UNESCO}{id}' WHERE label='{label}'" for label, id in OLD_THEMES.items()],
              5: ['''CREATE TABLE leads (id TEXT PRIMARY KEY, author TEXT NOT NULL, newspaper_id TEXT REFERENCES newspapers(id), date TEXT DEFAULT '', volume TEXT DEFAULT '', number TEXT DEFAULT '',
                     page TEXT DEFAULT '', url TEXT DEFAULT '', snippet TEXT DEFAULT '', kind TEXT DEFAULT 'por comprobar', notes TEXT DEFAULT '', text_id TEXT REFERENCES texts(id) ON DELETE SET NULL, created TEXT)''',
                  'CREATE INDEX leads_author ON leads(author)'],
              6: ["ALTER TABLE texts ADD COLUMN genre TEXT DEFAULT ''", "ALTER TABLE texts ADD COLUMN origin TEXT DEFAULT ''"],
              7: ["ALTER TABLE texts ADD COLUMN composer TEXT DEFAULT ''", "ALTER TABLE texts ADD COLUMN score TEXT DEFAULT ''"]}


def data_dir():
    root = Path(os.environ.get('HEMEROTECA_DATOS') or Path.home() / 'Hemeroteca-datos').expanduser().resolve()
    (root / 'imagenes').mkdir(parents=True, exist_ok=True)
    return root


def genres_of(text):
    """Géneros musicales de una ficha, como lista."""
    return [g.strip() for g in (text.get('genre') or '').split(';') if g.strip()]


def composers_of(text):
    """Compositores de una ficha, como lista."""
    return [c.strip() for c in (text.get('composer') or '').split(';') if c.strip()]


def uid():
    return uuid4().hex


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def parse_date(value):
    """Admite AAAA, AAAA-MM, AAAA-MM-DD y DD/MM/AAAA. Una fecha incompleta se guarda incompleta."""
    value = (value or '').strip()
    if not value:
        return ''
    m = re.fullmatch(r'(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})', value)
    if m:
        value = f'{m[3]}-{int(m[2]):02d}-{int(m[1]):02d}'
    if not re.fullmatch(r'\d{4}(-\d{2}){0,2}', value):
        raise ValueError('Escribe la fecha como 15/03/1925, 1925-03-15, 1925-03 o 1925.')
    parts = [int(p) for p in value.split('-')] + [1, 1]
    try:
        date(*parts[:3])
    except ValueError:
        raise ValueError('Esa fecha no existe en el calendario.') from None
    return value


class Store:
    def __init__(self, root):
        self.root = Path(root)
        (self.root / 'imagenes').mkdir(parents=True, exist_ok=True)
        self.path = self.root / 'hemeroteca.sqlite3'
        with self.connect() as c:
            found = c.execute('PRAGMA user_version').fetchone()[0]
            if found > VERSION:
                raise RuntimeError('Estos datos se crearon con una versión más reciente de la aplicación.')
            if found == 0:
                # Todo o nada: si se corta a medias, la próxima vez se vuelve a crear.
                c.executescript('BEGIN;' + SCHEMA + 'PRAGMA user_version=1;COMMIT;')
        self.migrate()
        if found == 0:
            for label, (concept, words) in SEED_THEMES.items():
                self.insert('themes', label=label, keywords=words, uri=UNESCO + str(concept))

    def migrate(self):
        with self.connect() as c:
            for step in range(c.execute('PRAGMA user_version').fetchone()[0] + 1, VERSION + 1):
                c.executescript('BEGIN;' + ';'.join(MIGRATIONS[step]) + f';PRAGMA user_version={step};COMMIT;')

    @contextmanager
    def connect(self):
        c = sqlite3.connect(self.path, timeout=30)
        c.row_factory = sqlite3.Row
        c.execute('PRAGMA foreign_keys=ON')
        try:
            with c:
                yield c
        finally:
            c.close()

    def rows(self, sql, *args):
        with self.connect() as c:
            return [dict(r) for r in c.execute(sql, args)]

    def one(self, sql, *args):
        return next(iter(self.rows(sql, *args)), None)

    def run(self, sql, *args):
        with self.connect() as c:
            return c.execute(sql, args).rowcount

    def insert(self, table, **values):
        assert table in TABLES
        values.setdefault('id', uid())
        self.run(f"INSERT INTO {table} ({','.join(values)}) VALUES ({','.join('?' * len(values))})", *values.values())
        return values['id']

    def update(self, table, id, **values):
        assert table in TABLES
        self.run(f"UPDATE {table} SET {','.join(k + '=?' for k in values)} WHERE id=?", *values.values(), id)

    def setting(self, key, default=''):
        found = self.one('SELECT value FROM settings WHERE id=?', key)
        return found['value'] if found else default

    def set_setting(self, key, value):
        self.run('INSERT INTO settings VALUES (?,?) ON CONFLICT(id) DO UPDATE SET value=excluded.value', key, value)

    # Textos ------------------------------------------------------------
    def texts(self):
        return self.rows('''SELECT t.*, coalesce(n.name,'') AS newspaper, coalesce(n.city,'') AS city, coalesce(n.country,'') AS country,
          coalesce(n.url,'') AS newspaper_url, coalesce(n.subtitle,'') AS subtitle
          FROM texts t LEFT JOIN newspapers n ON n.id=t.newspaper_id ORDER BY t.date='' , t.date, t.title''')

    def text(self, id):
        return next((t for t in self.texts() if t['id'] == id), None)

    def save_body(self, id, body, status):
        """Guarda la transcripción, conserva la anterior y actualiza los nombres detectados."""
        from .language import find_mentions
        body = body.replace('\r\n', '\n').strip()
        text = self.text(id)
        found = find_mentions(body, text['kind'] in VERSE, self.known_names())
        with self.connect() as c:
            if text['body'] and text['body'] != body:
                c.execute('INSERT INTO versions VALUES (?,?,?,?,?,?)', (uid(), id, text['body'], 'versión anterior', '{}', now()))
            c.execute('UPDATE texts SET body=?, status=?, updated=? WHERE id=?', (body, status if body else 'sin transcribir', now(), id))
            c.execute('DELETE FROM mentions WHERE text_id=?', (id,))
            c.executemany('INSERT INTO mentions VALUES (?,?,?,?,?,?)', [(uid(), id, m['surface'], m['label'], m['start'], m['end']) for m in found])

    def refresh_mentions(self, id):
        from .language import find_mentions
        text = self.text(id)
        found = find_mentions(text['body'], text['kind'] in VERSE, self.known_names())
        with self.connect() as c:
            c.execute('DELETE FROM mentions WHERE text_id=?', (id,))
            c.executemany('INSERT INTO mentions VALUES (?,?,?,?,?,?)', [(uid(), id, m['surface'], m['label'], m['start'], m['end']) for m in found])

    def refresh_all(self, containing=None, progress=None):
        texts = [t for t in self.texts() if t['body'] and (containing is None or fold(containing) in fold(t['body']))]
        for i, t in enumerate(texts):
            self.refresh_mentions(t['id'])
            if progress:
                progress((i + 1) / len(texts))
        return len(texts)

    def known_authors(self):
        """Autorías ya registradas y personas del grupo estudiado, con sus otras formas."""
        known = {t['author']: [] for t in self.texts() if t['author']}
        known.update(self.members())
        figure = self.setting('figure')
        if figure and not self.members():
            known.setdefault(figure, [])
        return known

    def authors(self):
        """Fichas de Wikidata ya consultadas, por nombre de autoría."""
        return {a['name']: a for a in self.rows('SELECT * FROM authors')}

    def link_author(self, name, person=None):
        """Enlaza una autoría con su ficha; sin ficha, anota que se ha buscado y no está."""
        keep = {k: (person or {}).get(k, '') for k in ('qid', 'label', 'description', 'birth', 'death', 'viaf', 'bne', 'wikipedia')}
        self.unlink_author(name)
        self.insert('authors', name=name, checked=now(), **keep)

    def unlink_author(self, name):
        self.run('DELETE FROM authors WHERE name=?', name)

    def find_newspaper(self, name, city=''):
        same = [n for n in self.rows('SELECT * FROM newspapers') if fold(n['name']) == fold(name.strip())]
        exact = [n for n in same if fold(n['city']) == fold(city.strip())]
        return exact[0] if exact else same[0] if len(same) == 1 and (not city or not same[0]['city']) else None

    def delete_text(self, id):
        paths = [r['path'] for r in self.rows('SELECT path FROM images WHERE text_id=?', id)]
        self.run('DELETE FROM texts WHERE id=?', id)
        self._drop_files(paths)

    def delete_image(self, id):
        image = self.one('SELECT * FROM images WHERE id=?', id)
        self.run('DELETE FROM images WHERE id=?', id)
        self._drop_files([image['path']])

    def _drop_files(self, paths):
        for path in set(paths):
            if not self.one('SELECT id FROM images WHERE path=?', path):
                (self.root / path).unlink(missing_ok=True)

    def members(self):
        """Personas que forman el grupo estudiado: una por línea, con otras formas del nombre tras el signo =."""
        out = {}
        for line in self.setting('members').splitlines():
            name, _, rest = line.partition('=')
            if name.strip():
                out[name.strip()] = [a.strip() for a in rest.split(',') if a.strip()]
        return out

    # Nombres -----------------------------------------------------------
    def known_names(self):
        """Nombres que se buscan siempre, aunque el reconocimiento automático no los vea."""
        names = {}
        figure = self.setting('figure')
        members = self.members()
        if figure and not members:
            names[figure] = 'PER'
        for name, aliases in members.items():
            names.update({n: 'PER' for n in [name] + aliases})
        for n in self.rows('SELECT name FROM newspapers'):
            if len(n['name'].split()) > 1:
                names[n['name']] = 'ORG'
        for r in self.rows('SELECT * FROM entity_rules WHERE ignored=0'):
            names[r['target']] = names[r['variant']] = r['label']
        return names

    def entities(self, text_ids=None):
        """Menciones con las correcciones aplicadas (variantes unidas, tipos corregidos, descartes)."""
        rules = {fold(a): {'target': name, 'label': 'PER', 'ignored': 0} for name, aliases in self.members().items() for a in [name] + aliases}
        rules.update({r['variant']: r for r in self.rows('SELECT * FROM entity_rules')})
        out = []
        for m in self.rows('SELECT * FROM mentions ORDER BY text_id, start'):
            if text_ids is not None and m['text_id'] not in text_ids:
                continue
            rule = rules.get(fold(m['surface']))
            if rule and rule['ignored']:
                continue
            out.append({**m, 'name': rule['target'] if rule else m['surface'], 'label': rule['label'] if rule else m['label']})
        # Una misma grafía con mayúsculas o tildes distintas cuenta como un solo nombre.
        forms = {}
        for m in out:
            group = forms.setdefault((m['label'], fold(m['name'])), {})
            group[m['name']] = group.get(m['name'], 0) + 1
        for m in out:
            group = forms[(m['label'], fold(m['name']))]
            m['name'] = max(group, key=lambda k: (group[k], k))
        return out

    def entity_rule(self, variants, target, label, ignored=False):
        with self.connect() as c:
            for variant in variants:
                # Si ese nombre ya reunía otras variantes, pasan todas al nuevo.
                for r in c.execute('SELECT variant, target FROM entity_rules').fetchall():
                    if fold(r['target']) == fold(variant):
                        c.execute('UPDATE entity_rules SET target=?, label=?, ignored=? WHERE variant=?', (target, label, int(ignored), r['variant']))
                c.execute('INSERT INTO entity_rules VALUES (?,?,?,?) ON CONFLICT(variant) DO UPDATE SET target=excluded.target, label=excluded.label, ignored=excluded.ignored',
                          (fold(variant), target, label, int(ignored)))

    def previous_of(self, text_id=None):
        """Publicaciones anteriores del mismo texto en otros periódicos o revistas."""
        return self.rows('''SELECT p.*, n.name AS newspaper, n.city, n.country FROM previous p JOIN newspapers n ON n.id=p.newspaper_id
          WHERE ? IS NULL OR p.text_id=? ORDER BY p.date='', p.date, n.name''', text_id, text_id)

    def leads(self):
        return self.rows('''SELECT l.*, coalesce(n.name,'') AS newspaper, coalesce(n.city,'') AS city, coalesce(n.country,'') AS country, coalesce(t.title,'') AS text
          FROM leads l LEFT JOIN newspapers n ON n.id=l.newspaper_id LEFT JOIN texts t ON t.id=l.text_id ORDER BY l.date='', l.date, l.page, l.author''')

    def themes_of(self, text_id):
        return [r['theme_id'] for r in self.rows('SELECT theme_id FROM text_themes WHERE text_id=?', text_id)]

    def add_theme(self, text_id, theme_id):
        self.run('INSERT OR IGNORE INTO text_themes VALUES (?,?)', text_id, theme_id)

    def set_themes(self, text_id, theme_ids):
        with self.connect() as c:
            c.execute('DELETE FROM text_themes WHERE text_id=?', (text_id,))
            c.executemany('INSERT INTO text_themes VALUES (?,?)', [(text_id, t) for t in theme_ids])


def search(texts, query='', **filters):
    """Todas las palabras deben aparecer; entre comillas, la frase exacta. No distingue tildes ni mayúsculas."""
    needles = [fold(a or b) for a, b in re.findall(r'"([^"]+)"|(\S+)', query)]
    out = []
    for t in texts:
        skip = False
        for key, value in filters.items():
            if value in (None, '', []):
                continue
            if key == 'start':
                skip |= not t['date'] or t['date'][:len(value)] < value[:len(t['date'])]
            elif key == 'end':
                skip |= not t['date'] or t['date'][:len(value)] > value[:len(t['date'])]
            elif key == 'genre':
                own = genres_of(t) or ([NO_GENRE] if t['kind'] == 'canción' else [])
                skip |= not set(own) & set(value)
            elif key == 'origin':
                skip |= (t['origin'] or (NO_ORIGIN if t['kind'] == 'canción' else '')) not in value
            elif key == 'composer':
                own = composers_of(t) or ([NO_COMPOSER] if t['kind'] == 'canción' else [])
                skip |= not set(own) & set(value)
            elif key == 'score':
                skip |= bool(t['score']) != (value == WITH_SCORE)
            elif key == 'ids':
                skip |= t['id'] not in value
            elif isinstance(value, list):
                skip |= t[key] not in value
            else:
                skip |= t[key] != value
        if skip:
            continue
        if needles:
            haystack = fold('\n'.join([t['title'], t['author'], t['signature'], t['newspaper'], t['section'], t['notes'], t['composer'], t['number'], t['library'], t['body']]))
            flat = re.sub(r'\s+', ' ', haystack)
            if not all(n in flat for n in needles):
                continue
        out.append(t)
    return out
