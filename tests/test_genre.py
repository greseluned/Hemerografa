from hemeroteca.db import NO_GENRE, Store, genres_of, search
from hemeroteca.publishing import records


def test_genre_filter(tmp_path):
    db = Store(tmp_path)
    add = lambda title, kind, genre='': db.insert('texts', kind=kind, title=title, genre=genre, date='1935', created='', updated='')
    add('a', 'canción', 'Tango'); add('b', 'canción', 'Tango; Tango-rumba'); add('c', 'canción', 'Vals'); add('d', 'canción'); add('e', 'poema')
    found = lambda *g: ''.join(t['title'] for t in search(db.texts(), genre=list(g)))
    assert found('Tango') == 'ab' and found('Tango-rumba') == 'b' and found('Vals', NO_GENRE) == 'cd' and found() == 'abcde'
    assert genres_of({'genre': 'Tango; Tango-rumba'}) == ['Tango', 'Tango-rumba'] and genres_of({'genre': None}) == []
    assert [r.get('g') for r in records(db, db.texts(), 'fichas')] == [['Tango'], ['Tango', 'Tango-rumba'], ['Vals'], None, None]


def test_origin_filter(tmp_path):
    db = Store(tmp_path)
    for title, kind, origin in (('a', 'canción', 'Original'), ('b', 'canción', 'Traducción o versión'), ('c', 'canción', ''), ('d', 'poema', '')):
        db.insert('texts', kind=kind, title=title, origin=origin, date='1935', created='', updated='')
    found = lambda *o: ''.join(t['title'] for t in search(db.texts(), origin=list(o)))
    assert found('Original') == 'a' and found('Sin determinar') == 'c' and found('Original', 'Traducción o versión') == 'ab' and found() == 'abcd'


def test_composer_and_score_filters(tmp_path):
    db = Store(tmp_path)
    for title, composer, score in (('a', 'José L. Cortés', 'sí'), ('b', 'Con Conrad; Ben Oakland', ''), ('c', '', '')):
        db.insert('texts', kind='canción', title=title, composer=composer, score=score, date='1935', created='', updated='')
    found = lambda **f: ''.join(t['title'] for t in search(db.texts(), **f))
    assert found(composer=['Ben Oakland']) == 'b' and found(composer=['Sin compositor']) == 'c' and found(composer=[]) == 'abc'
    assert found(score='Con partitura') == 'a' and found(score='Sin partitura') == 'bc' and found(score=None) == 'abc'
    assert [r.get('mu') for r in records(db, db.texts(), 'fichas')] == [['José L. Cortés'], ['Con Conrad', 'Ben Oakland'], None]
