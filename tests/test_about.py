from hemeroteca.credits import LOGOS, logo, save_logo
from hemeroteca.db import TABLES as REAL, Store
from hemeroteca.pages.about import TABLES, diagram, schema


def test_every_field_is_explained(tmp_path):
    db = Store(tmp_path)
    assert set(TABLES) == set(REAL)
    for name, columns in schema(db).items():
        assert {c['campo'] for c in columns} == set(TABLES[name][1]), name
    assert 'images:text_id -> texts:id' in diagram(schema(db))


def test_logos(tmp_path):
    from pathlib import Path
    assert all(logo(tmp_path, k) for k in LOGOS)
    save_logo(tmp_path, 'linhd', Path(logo(tmp_path, 'uned')).read_bytes())
    assert logo(tmp_path, 'linhd') == str(tmp_path / 'logos' / 'linhd.png')
