from hemeroteca.db import Store, search
from hemeroteca.transfer import corpus_tables
from hemeroteca.works import editions, link, once, roots, rows, same_title, separate


def make(tmp_path):
    db = Store(tmp_path)
    paper = {n: db.insert('newspapers', name=n, city='Manila') for n in ('V', 'L')}
    add = lambda title, date, paper_='V', body='', of=None, **kw: db.insert('texts', kind='canción', title=title, date=date, newspaper_id=paper[paper_], body=body, reprint_of=of, created='', updated='', **kw)
    a = add('Amor mío', '1933', author='Nolasco')
    b = add('My love', '1935', 'L', 'amor amor', a)
    c = add('Amor mío', '1936', 'L', '', b)  # encadenada: remite a una reimpresión
    d = add('Amor mío', '1934', 'V', 'otro amor', author='Gavira')
    return db, (a, b, c, d)


def test_count_once(tmp_path):
    db, (a, b, c, d) = make(tmp_path)
    texts = db.texts()
    assert roots(texts) == {a: a, b: a, c: a, d: d}
    assert [t['id'] for t in editions(texts)[a]] == [a, b, c]
    assert {t['id'] for t in once(texts, texts)} == {b, d}  # la edición con letra vale por la obra
    only = once(search(texts, newspaper=['V']), texts)  # en V salió sin transcribir: toma la letra de la otra edición
    assert [(t['id'], t['body'], t.get('body_id')) for t in only] == [(a, 'amor amor', b), (d, 'otro amor', None)]
    assert once([], texts) == []


def test_rows_link_and_separate(tmp_path):
    db, (a, b, c, d) = make(tmp_path)
    works = rows(db.texts(), db.texts())
    assert [(w['Ediciones'], w['Primera'], w['Última'], w['Autoría'], w['Publicada en']) for w in works] == [(1, '1934', '1934', 'Gavira', 'V'), (3, '1933', '1936', 'Nolasco', 'V, L')]
    assert not same_title(works)  # la obra toma el título de la edición transcrita
    separate(db, a)
    assert roots(db.texts()) == {a: a, b: b, c: b, d: d}
    assert len(same_title(rows(db.texts(), db.texts()))[0]) == 2
    link(db, d, c)
    assert roots(db.texts()) == {a: a, b: d, c: d, d: d}
    assert [w['Ediciones'] for w in corpus_tables(db, db.texts())['Obras']] == [1, 3]


def test_mutual_reference_does_not_hang(tmp_path):
    db, (a, b, c, d) = make(tmp_path)
    db.update('texts', a, reprint_of=c)
    assert len(set(roots(db.texts()).values())) == 2


def test_unsigned():
    from hemeroteca.pages.common import unsigned
    assert unsigned({'author': 'Sin firma'}) and unsigned({'author': ' sin firma '})
    assert not unsigned({'author': ''}) and not unsigned({'author': 'Jesús Balmori'})


def test_disputed_authorship_shows_every_name(tmp_path):
    db, (a, b, c, d) = make(tmp_path)
    db.update('texts', b, author='Gavira')
    assert next(w for w in rows(db.texts(), db.texts()) if w['root'] == a)['Autoría'] == 'Nolasco / Gavira'
