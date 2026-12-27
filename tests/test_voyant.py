import pytest

from hemeroteca import voyant
from hemeroteca.contrast import distinctive
from hemeroteca.db import KINDS

T = [dict(title='B/1', body='uno', author='Ana', newspaper='P', country='X', kind='poema', date='1934-01-02'), dict(title='A', body='dos', author='Eva', newspaper='P', country='X', kind='poema', date='1932'),
     dict(title='A', body='tres', author='Eva', newspaper='Q', country='X', kind='poema', date='1932'), dict(title='Z', body='', author='Eva', newspaper='Q', country='X', kind='poema', date='')]


def test_documents():
    assert voyant.documents(T) == [('1932 - Eva - A.txt', 'dos'), ('1932 - Eva - A (2).txt', 'tres'), ('1934-01-02 - Ana - B 1.txt', 'uno')]
    assert voyant.documents(T, 'author') == [('Ana.txt', 'uno'), ('Eva.txt', 'dos\n\ntres')]
    assert [n for n, _ in voyant.documents(T, 'newspaper')] == ['P.txt', 'Q.txt']


def test_server_address():
    assert voyant.clean_server('') == voyant.SERVER and voyant.clean_server('127.0.0.1:8888/') == 'http://127.0.0.1:8888'
    with pytest.raises(ValueError):
        voyant.clean_server('ftp://x')


def test_send(monkeypatch):
    import requests
    seen = {}

    class Answer:
        def __init__(self, data): self.data = data
        def raise_for_status(self): pass
        def json(self): return self.data

    def post(url, data, files, timeout):
        seen.update(url=url, files=files)
        return Answer({'corpus': {'metadata': {'id': 'abc123'}}})
    monkeypatch.setattr(requests, 'post', post)
    assert voyant.send([('ñ.txt', 'año')]) == 'https://voyant-tools.org/?corpus=abc123&lang=es'
    assert seen['url'].endswith('/trombone') and seen['files'] == [('upload', ('ñ.txt', 'año'.encode(), 'text/plain'))]
    monkeypatch.setattr(requests, 'post', lambda *a, **k: Answer({}))
    with pytest.raises(RuntimeError):
        voyant.send([('a.txt', 'a')])
    with pytest.raises(ValueError):
        voyant.send([])


def test_distinctive_words():
    found = distinctive({'mar': ['El barco cruza la bahía. El barco vuelve a la bahía con una carta.'] * 2, 'aula': ['La maestra abre la escuela. La maestra cierra la escuela con una carta.'] * 2})
    assert set(found['mar'][:2]) == {'barco', 'bahía'} and set(found['aula'][:2]) == {'maestra', 'escuela'}
    assert distinctive({'solo': ['El barco y el barco.']}) == {'solo': ['barco']}


def test_children_stories_have_their_own_kind():
    assert 'cuento infantil' in KINDS and 'cuento o relato' in KINDS
