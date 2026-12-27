import io
import zipfile
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFont

from hemeroteca.accents import correct, doubtful, split_glued
from hemeroteca.db import Store, parse_date, search
from hemeroteca.images import TYPES, add_file, apply_edit
from hemeroteca.language import find_mentions, fold, measure_themes, similar_names, tidy_line
from hemeroteca.ocr import Line, compose, reading_blocks
from hemeroteca.topics import discover
from hemeroteca.transfer import backup, corpus_zip, excel, restore

ARTICLE = ('Mercedes Pinto llegó ayer a Montevideo. La señora Pinto habló del divorcio y de la educación de los niños en la escuela. '
           'La presentó don Baltasar Brum. Mañana saldrá para Buenos Aires.')


@pytest.fixture
def db(tmp_path):
    return Store(tmp_path)


def add(db, **kw):
    return db.insert('texts', **{'kind': 'artículo', 'title': 'Prueba', 'date': '1925-03-15', 'created': '', 'updated': '', **kw})


def png(size=(300, 200)):
    out = io.BytesIO(); Image.new('RGB', size, 'white').save(out, 'PNG'); return out.getvalue()


def column(x, y, n, text='palabras de prueba', w=200):
    return [Line(x, y + i * 20, x + w, y + i * 20 + 16, f'{text} {i}', 1) for i in range(n)]


def test_dates():
    assert parse_date('15/3/1925') == '1925-03-15' and parse_date('1925-03') == '1925-03' and parse_date('') == ''
    for bad in ('31/02/1925', '15 de marzo', '1925-13'):
        with pytest.raises(ValueError):
            parse_date(bad)


def test_fold_keeps_length_and_ene():
    s = 'ÁÉÍ Ñandú İ ß año'
    assert len(fold(s)) == len(s) and fold('Año') == 'año' and fold('Canción') == 'cancion'


def test_accents():
    fix = lambda s, **k: correct(s, **k)[0]
    assert fix('Anoche hablo el poeta y todos los demas aplaudieron tambien.') == 'Anoche habló el poeta y todos los demás aplaudieron también.'
    assert fix('Si usara la mascara, no seria mas que una mujer.') == 'Si usara la máscara, no sería más que una mujer.'
    assert fix('Eran pobrisimas; sonriendoles, dijo: digame usted.') == 'Eran pobrísimas; sonriéndoles, dijo: dígame usted.'
    assert fix('Garcia Lorca nacio en Granada') == 'García Lorca nació en Granada'
    assert fix('segun mí creencia') == 'según mi creencia' and fix('su éscuela') == 'su escuela'
    assert fix('Aquel dia fué y dió á todos') == 'Aquel día fué y dió á todos' and fix('fué y dió á todos', modern=True) == 'fue y dio a todos'
    text, changes = correct('Que dia mas largo')
    assert all(text[c['inicio']:c['fin']] == c['después'] for c in changes)
    assert tidy_line('està deł Râvago') == 'está del Rávago'


def test_glued_words():
    assert split_glued('Tenianuna clientela yel publico.Despues salieron')[0] == 'Tenian una clientela y el publico. Despues salieron'
    assert split_glued('ieso jamas! Voy a EE.UU. con extraordinariamente')[0] == '¡eso jamas! Voy a EE.UU. con extraordinariamente'


def test_doubtful_accents_point_to_the_word():
    text = 'vio que no, llamo al notario'
    assert all(text[d['inicio']:].startswith(d['palabra']) for d in doubtful(text)) and any(d['otra'] == 'llamó' for d in doubtful(text))


def test_columns_with_headline_between():
    lines = [Line(0, 0, 640, 30, 'TITULAR', 1)] + column(0, 50, 8, 'uno') + column(220, 50, 8, 'dos') + column(440, 50, 8, 'tres')
    lines += [Line(0, 230, 640, 260, 'SEGUNDO', 1)] + column(0, 280, 6, 'cuatro') + column(220, 280, 6, 'cinco')
    first = [b[0].text for b in reading_blocks(lines[::-1])]
    assert first == ['TITULAR', 'uno 0', 'dos 0', 'tres 0', 'SEGUNDO', 'cuatro 0', 'cinco 0']


def test_single_column_verse_is_not_split():
    lines = column(0, 0, 8) + [Line(120, 170, 200, 186, 'Firma', 1)]
    assert len(reading_blocks(lines)) == 1
    a = [Line(0, 0, 90, 16, 'verso uno,', 1), Line(0, 20, 90, 36, 'verso dos', 1), Line(0, 40, 90, 56, 'verso tres', 1), Line(0, 80, 90, 96, 'otra estrofa', 1)]
    assert compose([a], True) == 'verso uno,\nverso dos\nverso tres\n\notra estrofa'


def test_prose_joins_hyphens():
    rows = [Line(15, 0, 200, 16, 'La conferen-', 1), Line(0, 20, 200, 36, 'cia fue larga y', 1), Line(0, 40, 90, 56, 'termin\u00f3 tarde.', 1), Line(15, 60, 200, 76, 'Despu\u00e9s hubo m\u00fasica', 1)]
    assert compose([rows], False) == 'La conferencia fue larga y terminó tarde.\n\nDespués hubo música'


def test_mentions_rules_and_search(db):
    db.set_setting('figure', 'Mercedes Pinto')
    id = add(db); db.save_body(id, ARTICLE, 'revisado')
    names = {(e['name'], e['label']) for e in db.entities()}
    assert {('Mercedes Pinto', 'PER'), ('Pinto', 'PER'), ('Montevideo', 'LOC'), ('Buenos Aires', 'LOC'), ('Baltasar Brum', 'PER')} <= names
    body = db.text(id)['body']
    assert all(body[e['start']:e['end']] == e['surface'] for e in db.entities())
    assert ('Pinto', 'Mercedes Pinto') in [p[:2] for p in similar_names(db.entities())]
    db.entity_rule(['Pinto'], 'Mercedes Pinto', 'PER')
    assert sum(e['name'] == 'Mercedes Pinto' for e in db.entities()) == 2
    db.entity_rule(['Mercedes Pinto'], 'Mercedes Pinto Armas', 'PER')  # arrastra las variantes ya unidas
    assert sum(e['name'] == 'Mercedes Pinto Armas' for e in db.entities()) == 2
    db.entity_rule(['Montevideo'], 'Montevideo', 'LOC', ignored=True)
    assert 'Montevideo' not in {e['name'] for e in db.entities()}
    assert search(db.texts(), 'educacion NIÑOS') and search(db.texts(), '"habló del divorcio"') and not search(db.texts(), '"divorcio habló"')


def test_treatment_names_and_headlines():
    found = lambda s, **k: [(m['surface'], m['label']) for m in find_mentions(s, **k)]
    assert ('Pinto', 'PER') in found('La señora Pinto desembarcó en Buenos Aires.')
    assert ('Juana de Ibarbourou', 'PER') in found('Vino después doña Juana de Ibarbourou.')
    assert found('EL ATENEO RECIBE A LA ESCRITORA') == []


def test_partial_date_filters(db):
    for d in ('1925', '1925-03-15', '1930-01', ''):
        add(db, date=d)
    dates = lambda **f: [t['date'] for t in search(db.texts(), **f)]
    assert dates(start='1925-06') == ['1925', '1930-01'] and dates(end='1925') == ['1925', '1925-03-15']


def test_versions_and_themes(db):
    id = add(db); db.save_body(id, 'uno', 'por revisar'); db.save_body(id, ARTICLE, 'revisado'); db.save_body(id, ARTICLE, 'revisado')
    assert [v['body'] for v in db.rows('SELECT body FROM versions')] == ['uno']
    found = {m['tema']: m['veces'] for m in measure_themes(ARTICLE, db.rows('SELECT * FROM themes'))}
    assert found['Divorcio'] == 1 and found['Educación'] == 2
    assert measure_themes('amoroso', [{'id': 'x', 'label': 'x', 'keywords': 'amor'}])[0]['veces'] == 0


def test_images_and_edit(db):
    id = add(db)
    assert add_file(db, id, png(), 'foto.png') == 1 and add_file(db, id, png(), 'foto.png') == 0
    with pytest.raises(ValueError):
        add_file(db, id, b'no', 'mala.jpg')
    im = Image.new('RGB', (300, 200), 'white')
    assert apply_edit(im, {'turns': 1}).shape[:2] == (300, 200)
    assert apply_edit(im, {'corners': [[.1, .1], [.9, .1], [.9, .9], [.1, .9]]}).shape[:2] == (160, 240)
    path = db.root / db.one('SELECT path FROM images')['path']
    other = add(db); add_file(db, other, png(), 'misma.png')
    db.delete_text(other); assert path.exists()
    db.delete_text(id); assert not path.exists()


def test_backup_and_exports(db, tmp_path):
    from openpyxl import load_workbook
    id = add(db, title='=1+1'); add_file(db, id, png(), 'a.png'); db.save_body(id, ARTICLE, 'revisado')
    data = backup(db)
    with pytest.raises(ValueError):
        restore(db, data)
    new = Store(tmp_path / 'nueva'); restore(new, data)
    assert new.text(id)['body'] == ARTICLE and (new.root / new.one('SELECT path FROM images')['path']).exists()
    book = load_workbook(io.BytesIO(excel(db, db.texts())))
    assert book['Textos']['C2'].value == '=1+1' and book['Textos']['C2'].data_type == 's' and book['Nombres'].max_row > 3
    assert any(n.startswith('textos/') for n in zipfile.ZipFile(io.BytesIO(corpus_zip(db, db.texts()))).namelist())
    bad = io.BytesIO()
    with zipfile.ZipFile(bad, 'w') as z:
        z.writestr('copia.json', '{"formato":"hemeroteca"}'); z.writestr('../fuera.txt', 'x')
    with pytest.raises(ValueError):
        restore(Store(tmp_path / 'otra'), bad.getvalue())


@pytest.mark.parametrize('method', ['nmf', 'lda'])
def test_discover_themes(method):
    a = 'La escuela enseña a los niños y la maestra educa con paciencia en el aula. La enseñanza necesita maestros.'
    b = 'El barco navega por el mar y los marineros llegan al puerto con viento. La travesía del barco termina.'
    groups = discover([{'body': x + f' {i}', 'id': str(i)} for i, x in enumerate([a, b] * 6)], 2, method)['temas']
    assert {frozenset(int(t['id']) % 2 for _, t in g['textos']) for g in groups} == {frozenset({0}), frozenset({1})}


def test_reads_real_image():
    from hemeroteca.ocr import transcribe
    font = ImageFont.load_default(28)
    im = Image.new('RGB', (900, 260), 'white'); d = ImageDraw.Draw(im)
    for i in range(6):
        d.text((20, 20 + i * 36), f'Columna primera {i}', fill='black', font=font); d.text((480, 20 + i * 36), f'Columna segunda {i}', fill='black', font=font)
    text = transcribe(np.asarray(im), keep_lines=True)['text']
    assert text.index('primera 5') < text.index('segunda 0')
