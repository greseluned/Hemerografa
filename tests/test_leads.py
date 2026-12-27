import sqlite3

from hemeroteca.db import MIGRATIONS, SCHEMA, Store
from hemeroteca.pages.leads import create_text


def test_leads_become_texts_and_survive_them(tmp_path):
    db = Store(tmp_path)
    db.set_setting('figure', 'las escritoras')
    paper = db.insert('newspapers', name='Diario', city='La Habana')
    lead = db.insert('leads', author='Eugenia Astur', newspaper_id=paper, date='1932-01-18', page='9', url='https://x', snippet='uno', kind='texto firmado')
    id = create_text(db, db.leads()[0])
    t = db.text(id)
    assert (t['author'], t['relation'], t['date'], t['page'], t['status']) == ('Eugenia Astur', 'de las escritoras', '1932-01-18', '9', 'sin transcribir')
    assert db.leads()[0]['text_id'] == id and db.leads()[0]['newspaper'] == 'Diario'
    db.delete_text(id)
    assert db.one('SELECT text_id FROM leads WHERE id=?', lead)['text_id'] is None


def test_catalogue_from_version_4(tmp_path):
    c = sqlite3.connect(tmp_path / 'hemeroteca.sqlite3')
    c.executescript(SCHEMA + ';'.join(MIGRATIONS[2] + MIGRATIONS[3] + MIGRATIONS[4]) + ";INSERT INTO texts(id,kind,title) VALUES ('a','poema','Viejo');PRAGMA user_version=4;")
    c.close()
    db = Store(tmp_path)
    assert db.leads() == [] and db.text('a')['title'] == 'Viejo'
