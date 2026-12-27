import sqlite3

import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFont

from hemeroteca.db import VERSION, SCHEMA, Store
from hemeroteca.language import find_mentions
from hemeroteca.references import is_bvph, parse_record, parse_reference, read_heading

URL = 'https://prensahistorica.mcu.es/es/consulta/registro.do?id=11000412497'
TITLE = 'La Vanguardia : diario filipino independiente: Año XXIII Número 113 - 11 Junio 1932'
# Estructura de una ficha real de la Biblioteca Virtual de Prensa Histórica.
RECORD = f'''<html><head><title>x</title><script>var a="Título: no";</script></head><body><section class="cabecera"><div class="ficha_valor"><span class="etiqueta">Título: </span>
<span class="valor"><bdi>{TITLE}</bdi></span></div></section><section><div class="ficha_valor"><span>Publicación: </span><span><bdi>Manila : [s.n.], 11/06/1932</bdi></span></div>
<div class="ficha_valor"><span>Registros relacionados: </span><span><bdi><span>En: </span><a href="../consulta/registro.do?control=BVPH20160000757">La Vanguardia : diario filipino independiente. - Manila : [s.n.] , [1910-1944]</a></bdi></span></div>
<div class="ficha_valor"><span>Nombre jerárquico lugar: </span><span><a href="../consulta_aut/registro.do?control=BVPHA20120012073">Filipinas - Manila</a></span></div></section>
<div><p class="ficha_valor"><span>Derechos: </span> <span> <a href="http://creativecommons.org/licenses/by/4.0/">Attribution 4.0 International (CC BY 4.0)</a></span></p></div>
<div class="ejemplares"><p><span>Ejemplares: </span></p><div class="registro_hol"><div class="hol_biblioteca"><span><div class="biblioteca">Hemeroteca Municipal de Madrid</div>Signatura: HMM2016_64</span></div>
<details><summary>Comprende</summary><span>Año XXIII Número 113 - 11 Junio 1932</span></details></div></div></body></html>'''
KNOWN = {'Federico García Lorca': ['García Lorca'], 'Rafael Alberti': ['Alberti']}


def test_reference_with_link():
    for raw in (f'[{TITLE}]({URL})', f'{TITLE} {URL}', f'{URL}\n{TITLE}'):
        r = parse_reference(raw)
        assert (r['newspaper'], r['subtitle'], r['volume'], r['number'], r['date'], r['url']) == ('La Vanguardia', 'diario filipino independiente', 'XXIII', '113', '1932-06-11', URL)
        assert r['archive'] == 'Biblioteca Virtual de Prensa Histórica' and r['reference'] == TITLE and r['country'] == 'Filipinas'


def test_record_page():
    r = parse_record(RECORD, URL)
    assert (r['city'], r['country'], r['library']) == ('Manila', 'Filipinas', 'Hemeroteca Municipal de Madrid (sign. HMM2016_64)')
    assert r['newspaper_url'] == 'https://prensahistorica.mcu.es/es/consulta/registro.do?control=BVPH20160000757'
    assert r['rights'].startswith('Attribution 4.0') and r['date'] == '1932-06-11'
    with pytest.raises(ValueError):
        parse_record('<html><body>Error</body></html>', URL)


def test_copied_record_text():
    text = f'{URL}\nSección:\nPrensa y Revistas\n\nTítulo:\n{TITLE}\nPublicación:\nManila : [s.n.], 11/06/1932\nNombre jerárquico lugar:\nFilipinas - Manila \u200c\nCDU:\n(054)\n\nEjemplares:\n\nHemeroteca Municipal de Madrid\nSignatura: HMM2016_64\nComprende'
    r = parse_reference(text)
    assert r['city'] == 'Manila' and r['library'] == 'Hemeroteca Municipal de Madrid (sign. HMM2016_64)' and r['newspaper'] == 'La Vanguardia'


def test_only_bvph_is_consulted():
    assert is_bvph(URL)
    for bad in ('https://prensahistorica.mcu.es.evil.com/es/consulta/registro.do?id=1', 'https://evil.com/registro.do?id=1', 'file:///registro.do?id=1', 'https://prensahistorica.mcu.es@evil.com/registro.do?id=1'):
        assert not is_bvph(bad)


def test_heading_from_poem_and_article():
    r = read_heading('ROMANCE DE LA LUNA\n\nPara Manuel Rávago.\n\nVerso primero que va,\nverso segundo de aquí,\nverso tercero,\ny un cuarto\nque llega más lejos que nadie\ny acaba.\n\nGARCIA LORCA', KNOWN)
    assert (r['title'], r['author'], r['signature'], r['kind'], r['dedication']) == ('Romance de la luna', 'Federico García Lorca', 'GARCIA LORCA', 'poema', 'Para Manuel Rávago')
    assert 'ROMANCE' not in r['rest'] and 'LORCA' not in r['rest'] and r['rest'].startswith('Para Manuel')
    r = read_heading('Los poetas nuevos\nPor Jesús Balmori\n\nEn Madrid triunfa un grupo de poetas jóvenes que renueva el verso castellano.\n\nEntre ellos destaca Alberti.', KNOWN)
    assert r['title'] == 'Los poetas nuevos' and r['author'] == 'Jesús Balmori' and 'kind' not in r


def test_heading_invents_nothing():
    text = 'tar. Trabaja en el departamento de sonidos.\n\n—Hace diez años que veo el flujo y reflujo de actores.\n\nFender termina su artículo con estas palabras.'
    assert read_heading(text, KNOWN) == {'rest': text}


def test_group_members_are_found(tmp_path):
    db = Store(tmp_path)
    db.set_setting('figure', 'la generación del 27'); db.set_setting('members', 'Federico García Lorca = García Lorca\nRafael Alberti = Alberti')
    id = db.insert('texts', kind='artículo', title='x', created='', updated='')
    db.save_body(id, 'Se leyeron versos de García Lorca y de Alberti en Manila.', 'revisado')
    assert {'Federico García Lorca', 'Rafael Alberti'} <= {e['name'] for e in db.entities() if e['label'] == 'PER'}
    db.entity_rule(['Romancero gitano'], 'Romancero gitano', 'MISC')
    assert ('Romancero gitano', 'MISC') in [(m['surface'], m['label']) for m in find_mentions('Publicó el Romancero gitano.', False, db.known_names())]


def test_catalogue_from_first_version(tmp_path):
    c = sqlite3.connect(tmp_path / 'hemeroteca.sqlite3')
    c.executescript(SCHEMA + 'PRAGMA user_version=1;')
    c.execute("INSERT INTO newspapers(id,name,city,country) VALUES ('n','El Sol','Madrid','España')")
    c.execute("INSERT INTO texts(id,kind,title,newspaper_id,date,created,updated) VALUES ('t','poema','Viejo','n','1930','','')")
    c.commit(); c.close()
    t = Store(tmp_path).text('t')
    assert t['title'] == 'Viejo' and t['library'] == '' and t['newspaper_url'] == '' and Store(tmp_path).one('PRAGMA user_version')['user_version'] == VERSION


def test_narrow_columns_with_rule():
    from hemeroteca.ocr import transcribe
    font = ImageFont.load_default(16)
    words = [['los poetas jovenes de', 'Madrid leyeron anoche', 'sus versos ante mucho', 'publico en el Ateneo', 'y fueron celebrados', 'por toda la prensa de', 'la capital sin reserva'],
             ['mientras en Manila se', 'esperan con interes', 'los libros nuevos que', 'traera el vapor de la', 'semana proxima segun', 'anuncia la libreria', 'de la calle Escolta']]
    width = int(max(font.getlength(l) for col in words for l in col))
    im = Image.new('RGB', (2 * width + 30, 170), (215, 212, 205)); d = ImageDraw.Draw(im)
    for c, col in enumerate(words):
        for i, line in enumerate(col):
            # Justificada, como en la prensa: el pasillo queda en unos pocos píxeles.
            parts = line.split(); gap = (width - sum(font.getlength(p) for p in parts)) / (len(parts) - 1); x = 8 + c * (width + 12)
            for p in parts:
                d.text((x, 8 + i * 21), p, fill=(50, 48, 45), font=font); x += font.getlength(p) + gap
    d.line((8 + width + 6, 0, 8 + width + 6, 170), fill=(90, 88, 85), width=1)
    text = transcribe(np.asarray(im), keep_lines=True)['text']
    assert text.index('reserva') < text.index('mientras') and 'Escolta' in text
