"""Portada: el catálogo de un vistazo."""
import json
import random
from collections import Counter
from datetime import date
from textwrap import wrap

import cv2
import streamlit as st

from ..images import apply_edit, jpeg, load
from ..works import rows
from .common import *

# Orden fijo, comprobado para que los tonos vecinos se distingan también con daltonismo.
SLICES = ('#257de0', '#f47230', '#00b894', '#f2a600', '#ee7fac', '#008a17', '#6a4ce2', '#ec4647')
OTHER, UNSIGNED = '#c3cbc8', '#8f9a96'


def shares(values, limit=6):
    """[(nombre, cuántos)] de mayor a menor. Lo que pasa del límite, y lo que solo sale una vez, se suma en «Otros»."""
    count = Counter(values)
    unsigned = sum(n for k, n in count.items() if k.strip().casefold() == 'sin firma')
    named = sorted(((k, n) for k, n in count.items() if k.strip().casefold() != 'sin firma'), key=lambda p: (-p[1], p[0].casefold()))
    head = [p for p in named[:limit] if p[1] > 1] or named[:limit]
    rest = named[len(head):]
    if len(rest) == 1:
        head, rest = head + rest, []
    return head + ([(f'Otros ({len(rest)})', sum(n for _, n in rest))] if rest else []) + ([('Sin firma', unsigned)] if unsigned else [])


def pie(pairs, unit, key):
    tones = iter(SLICES)
    colors = [UNSIGNED if k == 'Sin firma' else OTHER if k.startswith('Otros (') else next(tones, OTHER) for k, _ in pairs]
    total = sum(n for _, n in pairs)
    fig = go.Figure(go.Pie(labels=[k for k, _ in pairs], values=[n for _, n in pairs], sort=False, direction='clockwise', marker=dict(colors=colors, line=dict(color='white', width=2)),
                           text=['<br>'.join(wrap(k, 15)) + f' · {n}' for k, n in pairs], textinfo='text', textposition='outside', textfont=dict(color=INK, size=13), automargin=True,
                           hovertemplate='%{label}<br>%{value} ' + unit + ' (%{percent})<extra></extra>'))
    style(fig, 400).update_layout(margin=dict(l=20, r=20, t=30, b=30), separators=',.')
    st.plotly_chart(fig, width='stretch', key=key, config={'displayModeBar': False})
    with st.expander('Ver los datos'):
        st.dataframe([{'Nombre': k, unit.capitalize(): n, '%': round(100 * n / total, 1)} for k, n in pairs], hide_index=True, width='stretch')


@st.cache_data(max_entries=60, show_spinner=False)
def thumbnail(path, stamp, edit):
    """La parte de arriba de la imagen, con la misma proporción en todas."""
    rgb = apply_edit(load(path), json.loads(edit or '{}'))
    h, w = rgb.shape[:2]
    rgb = rgb[:min(h, round(w * 1.25))]
    pad = max(0, round(w * 1.25) - rgb.shape[0])
    if pad:
        rgb = cv2.copyMakeBorder(rgb, pad // 2, pad - pad // 2, 0, 0, cv2.BORDER_CONSTANT, value=(242, 246, 245))
    return jpeg(rgb, 700)


def page(db):
    texts = db.texts()
    st.title(db.setting('project') or 'Hemerógrafa')
    if not texts:
        st.info('Todavía no hay textos. Empieza con la foto o el escaneo de un artículo o un poema.')
        if st.button('Añadir el primer texto', type='primary'):
            st.switch_page(PAGES['nuevo'])
        return
    works = rows(texts, texts)
    songs = all(t['kind'] == 'canción' for t in texts)
    unit = 'canciones' if songs else 'textos'
    years = sorted(t['date'][:4] for t in texts if t['date'])
    places = len({t['newspaper_id'] for t in texts if t['newspaper_id']})
    a, b, c, d = st.columns(4)
    a.metric(unit.capitalize(), len(works))
    b.metric('Ediciones', len(texts))
    c.metric('Publicaciones', places)
    d.metric('Años', '–'.join(dict.fromkeys((years[0], years[-1]))) if years else '—')

    signed = [w['Autoría'] for w in works if w['Autoría']]
    genres = [w['Género'].split(';')[0].strip() for w in works if w['Género']]
    a, b = st.columns(2, gap='large')
    with a:
        st.subheader('Autores con más canciones' if songs else 'Autorías con más textos')
        if signed:
            pie(shares(signed), unit, 'pie_authors')
        if len(signed) < len(works):
            st.caption(f'{len(works) - len(signed)} no tienen autoría en su ficha y no cuentan aquí.')
    with b:
        if genres:
            st.subheader('Géneros más frecuentes')
            pie(shares(genres, 7), unit, 'pie_genres')
            if len(genres) < len(works):
                st.caption(f'Sobre las {len(genres)} {unit} que tienen género en su ficha. A {len(works) - len(genres)} les falta.')
        else:
            st.subheader('Publicaciones más frecuentes')
            pie(shares([t['newspaper'] for t in texts if t['newspaper']], 7), 'textos', 'pie_papers')

    pictures = db.rows('SELECT i.*, t.title, t.date FROM images i JOIN texts t ON t.id=i.text_id ORDER BY i.position, i.name')
    first = {}
    for im in pictures:
        first.setdefault(im['text_id'], im)
    chosen = list(first.values())
    random.Random(f"{date.today()}{st.session_state.get('home_turn', 0)}").shuffle(chosen)
    chosen = [im for im in chosen[:20] if (db.root / im['path']).exists()][:5]
    if chosen:
        a, b = st.columns([5, 1], vertical_alignment='bottom')
        a.subheader('Del archivo')
        if b.button('Ver otras', icon=':material/shuffle:', width='stretch'):
            st.session_state['home_turn'] = st.session_state.get('home_turn', 0) + 1
            st.rerun()
        for column, im in zip(st.columns(5), chosen):
            path = db.root / im['path']
            column.image(thumbnail(str(path), path.stat().st_mtime, im['edit']), width='stretch')
            if column.button(im['title'], key='home_' + im['id'], width='stretch', help=im['date'] or None):
                open_text(im['text_id'])
