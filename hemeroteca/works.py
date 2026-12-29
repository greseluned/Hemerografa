"""Obras y ediciones: un mismo texto publicado varias veces cuenta como una sola obra."""
import re

from .language import fold


def moment(t):
    """Para ordenar: sin fecha, al final; con fecha incompleta, al final de su año o de su mes."""
    return (not t['date'], (t['date'] or '').ljust(10, '~'), t['title'])


def roots(texts):
    """Para cada ficha, la primera de su obra, siguiendo «Reproduce un texto ya registrado»."""
    parent, out = {t['id']: t['reprint_of'] for t in texts}, {}
    for id in parent:
        seen, here = [], id
        while parent.get(here) in parent and parent[here] and here not in seen:
            seen.append(here)
            here = parent[here]
        out[id] = min(seen[seen.index(here):]) if here in seen else here  # si se remiten entre sí, siempre la misma
    return out


def editions(texts):
    """{obra: sus ediciones, de la más antigua a la más reciente}. Las que no tienen fecha van al final."""
    root, out = roots(texts), {}
    for t in texts:
        out.setdefault(root[t['id']], []).append(t)
    for group in out.values():
        group.sort(key=moment)
    return out


def representative(group):
    """La edición que vale por la obra: la primera con transcripción o, si ninguna la tiene, la primera."""
    return next((t for t in group if t['body']), group[0])


def once(found, texts):
    """Deja una ficha por obra. Si la edición elegida no está transcrita, toma la letra de otra edición y anota de cuál en «body_id»."""
    ids, out = {t['id'] for t in found}, []
    for group in editions(texts).values():
        inside = [t for t in group if t['id'] in ids]
        if not inside:
            continue
        chosen, source = representative(inside), representative(group)
        out.append(chosen if chosen['body'] or not source['body'] else {**chosen, 'body': source['body'], 'body_id': source['id']})
    order = {t['id']: i for i, t in enumerate(texts)}
    return sorted(out, key=lambda t: order[t['id']])


def rows(texts, all_texts):
    """Una fila por obra presente en «texts», con todas sus ediciones."""
    ids, out = {t['id'] for t in texts}, []
    for root, group in editions(all_texts).items():
        if not any(t['id'] in ids for t in group):
            continue
        t = representative(group)
        first = lambda key: t[key] or next((x[key] for x in group if x[key]), '')
        dates = [x['date'] for x in group if x['date']]
        out.append({'root': root, 'editions': group, 'Título': t['title'], 'Autoría': ' / '.join(dict.fromkeys(x['author'] for x in group if x['author'])), 'Tipo': t['kind'], 'Género': first('genre'), 'Original o traducción': first('origin'), 'Compositor': first('composer'), 'Partitura': 'sí' if any(x['score'] for x in group) else '', 'Ediciones': len(group),
                    'Primera': dates[0] if dates else '', 'Última': dates[-1] if dates else '', 'Publicada en': ', '.join(dict.fromkeys(x['newspaper'] for x in group if x['newspaper'])), 'Transcrita': 'sí' if t['body'] else 'no'})
    return sorted(out, key=lambda r: (fold(re.sub(r'^\W+', '', r['Título'])), r['Primera']))


def same_title(works):
    """Obras distintas con el mismo título: pueden ser versiones diferentes o repeticiones sin enlazar."""
    groups = {}
    for w in works:
        groups.setdefault(' '.join(re.findall(r'\w+', fold(w['Título']))), []).append(w)
    return [g for k, g in groups.items() if len(g) > 1 and k and k != 'sin titulo']


def link(store, id, target):
    """Une la obra a la que pertenece «id» con la de «target». La primera edición queda como referencia de las demás."""
    texts = store.texts()
    root, groups = roots(texts), editions(texts)
    if root[id] == root[target]:
        return
    settle(store, groups[root[id]] + groups[root[target]])


def separate(store, id):
    """Saca una edición de su obra; las demás siguen unidas."""
    texts = store.texts()
    group = editions(texts)[roots(texts)[id]]
    store.update('texts', id, reprint_of=None)
    settle(store, [t for t in group if t['id'] != id])


def settle(store, group):
    group = sorted(group, key=moment)
    for t in group:
        store.update('texts', t['id'], reprint_of=None if t is group[0] else group[0]['id'])
