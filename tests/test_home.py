from hemeroteca.pages.home import shares


def test_shares():
    values = ['Gavira'] * 5 + ['Nolasco'] * 3 + ['Sin firma'] * 4 + ['Uno', 'Dos']
    assert shares(values) == [('Gavira', 5), ('Nolasco', 3), ('Otros (2)', 2), ('Sin firma', 4)]
    assert sum(n for _, n in shares(values, 1)) == len(values)
    assert shares(['Uno', 'Dos']) == [('Dos', 1), ('Uno', 1)]
    assert shares([]) == []
