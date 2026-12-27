from collections import Counter

import streamlit as st

from ..db import LEADS, now
from ..language import fold
from .common import *


def create_text(db, lead):
    """Pasa una mención a Textos, con lo que ya se sabe de ella."""
    signed = lead['kind'] == 'texto firmado'
    options = relations(db)
    relation = options[1 if signed else 2 if lead['kind'] == 'sobre ella' else 3] if options else ''
    id = db.insert('texts', kind='artículo' if signed else 'otro', title='[Sin título]', author=lead['author'] if signed else '', relation=relation, newspaper_id=lead['newspaper_id'], date=lead['date'],
                   volume=lead['volume'], number=lead['number'], page=lead['page'], url=lead['url'], notes='Fragmento localizado: ' + lead['snippet'] if lead['snippet'] else '', created=now(), updated=now())
    db.update('leads', lead['id'], text_id=id)
    return id


def page(db):
    st.title('Menciones')
    rows = db.leads()
    if not rows:
        st.info('Aquí aparecerán las páginas de hemeroteca donde se ha localizado el nombre de una autora, tengan o no ficha en Textos.')
        return
    st.write('Páginas donde aparece el nombre de una autora. No cuentan en los temas ni en los mapas hasta que les crees una ficha. Los fragmentos son lecturas automáticas y pueden tener erratas.')
    present = lambda k: sorted({r[k] for r in rows if r[k]}, key=str.casefold)
    query = st.text_input('Buscar', key='leads_q', placeholder='Palabras del fragmento o de las notas')
    a, b, c = st.columns(3)
    people = a.multiselect('Autora', present('author'), key='leads_a', placeholder='Todas')
    papers = b.multiselect('Periódico', present('newspaper'), key='leads_n', placeholder='Todos')
    kinds = c.multiselect('Qué es', LEADS, key='leads_k', placeholder='Todo menos homónimas')
    needles = fold(query).split()
    found = [r for r in rows if (not people or r['author'] in people) and (not papers or r['newspaper'] in papers) and (r['kind'] in kinds if kinds else r['kind'] != 'homónima')
             and all(n in fold(' '.join((r['snippet'], r['notes'], r['author']))) for n in needles)]
    hidden = sum(r['kind'] == 'homónima' for r in rows)
    st.caption(f'{len(found)} menciones en la selección, de {len(rows)}.' + (f' {hidden} son homónimas y solo salen si las eliges en «Qué es».' if hidden and 'homónima' not in kinds else ''))
    if not found:
        return
    event = table([{'Fecha': r['date'], 'Autora': r['author'], 'Periódico': r['newspaper'], 'Página': r['page'], 'Qué es': r['kind'], 'Fragmento': r['snippet'], 'Ficha': r['text'], 'Enlace': r['url'], 'Notas': r['notes']}
                   for r in found], 'menciones', on_select='rerun', selection_mode='single-row', height=min(520, 38 + 35 * len(found)),
                  column_config={'Enlace': st.column_config.LinkColumn(display_text='Abrir'), 'Fragmento': st.column_config.TextColumn(width='large')})
    st.caption('Haz clic en la casilla de una fila para ver el fragmento entero, cambiar su etiqueta o crear su ficha.')
    if event.selection.rows and event.selection.rows[0] < len(found):
        detail(db, found[event.selection.rows[0]])
    st.subheader('Resumen')
    counts = Counter((r['author'], r['newspaper']) for r in found)
    columns = sorted({n for _, n in counts})
    totals = Counter(r['author'] for r in found)
    st.dataframe([{'Autora': name, **{n or 'Sin periódico': counts.get((name, n), 0) for n in columns}, 'Total': total} for name, total in totals.most_common()], hide_index=True, width='stretch')


def detail(db, r):
    with st.container(border=True):
        st.markdown(f"**{plain(r['author'])}** · {plain(r['newspaper'])}, {r['date']}, p. {plain(r['page'])}" + (f" · [ver la página]({r['url']})" if r['url'] else ''))
        st.write(plain(r['snippet']) or '—')
        a, b = st.columns([1, 2])
        kind = a.selectbox('Qué es', LEADS, LEADS.index(r['kind']) if r['kind'] in LEADS else 0, key='lead_kind_' + r['id'])
        notes = b.text_input('Notas', r['notes'], key='lead_notes_' + r['id'])
        with st.container(horizontal=True):
            if st.button('Guardar', key='lead_save_' + r['id'], type='primary'):
                db.update('leads', r['id'], kind=kind, notes=notes.strip())
                flash('Mención guardada.')
                st.rerun()
            if r['text_id']:
                if st.button('Abrir su ficha', key='lead_open_' + r['id']):
                    open_text(r['text_id'])
            elif st.button('Crear su ficha', key='lead_new_' + r['id'], help='Pasa la fecha, la página y el enlace a Textos, para añadir la imagen y la transcripción.'):
                open_text(create_text(db, {**r, 'kind': kind}))
