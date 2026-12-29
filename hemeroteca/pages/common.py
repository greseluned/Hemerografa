import re

import plotly.graph_objects as go
import streamlit as st

from ..credits import AUTHOR, FUNDING, logos_html
from ..db import KINDS, NO_COMPOSER, NO_GENRE, NO_ORIGIN, ORIGINS, STATUS, WITH_SCORE, WITHOUT_SCORE, composers_of, genres_of, parse_date, search
from ..places import COUNTRIES, locate
from ..transfer import csv_bytes
from ..works import once
from .. import thesaurus

PAGES = {}
ACCENT, INK, MUTED, GRID = '#0d8878', '#23342f', '#5c6c67', '#e3eae8'


def plain(value):
    """Texto de las fichas dentro de Markdown, sin que sus signos cambien el formato."""
    return re.sub(r'([\\`*_{}\[\]<>#|~$:])', r'\\\1', str(value))


def flash(message):
    st.session_state['flash'] = message


def show_flash():
    if 'flash' in st.session_state:
        st.toast(st.session_state.pop('flash'), icon='✅')


def open_text(id):
    st.session_state['open'] = id
    st.switch_page(PAGES['ficha'])


def label_of(t):
    return f"{t['date'] or 's. f.'} · {t['title']}" + (f" · {t['newspaper']}" if t['newspaper'] else '')


def relation_labels(figure):
    of, to = ('del ' + figure[3:], 'al ' + figure[3:]) if figure.lower().startswith('el ') else ('de ' + figure, 'a ' + figure)
    return [of, 'sobre ' + figure, 'menciona ' + to]


def relations(db):
    figure = db.setting('figure')
    return [''] + relation_labels(figure) if figure else []


def genre_list(texts):
    """Géneros musicales que ya aparecen en las fichas."""
    return sorted({g for t in texts for g in genres_of(t)}, key=str.casefold)


def composer_list(texts):
    return sorted({c for t in texts for c in composers_of(t)}, key=str.casefold)


def unsigned(text):
    """La publicación no da autoría y así consta en la ficha."""
    return (text['author'] or '').strip().casefold() == 'sin firma'


def filters(db, key, expanded=False, single=None):
    """Filtros comunes a todas las pantallas. Devuelve los textos que los cumplen.
    Con «single» se ofrece contar una sola vez los textos reimpresos; su valor indica si viene marcado."""
    texts = db.texts()
    present = lambda k: sorted({t[k] for t in texts if t[k]}, key=str.casefold)
    query = st.text_input('Buscar', key=key + '_q', placeholder='Título, autoría, periódico o palabras del texto. Entre comillas, la frase exacta.')
    with st.expander('Filtros', expanded=expanded):
        a, b, c, d = st.columns(4)
        f = {'newspaper': a.multiselect('Periódico', present('newspaper'), key=key + '_n', placeholder='Todos'),
             'country': b.multiselect('País', present('country'), key=key + '_c', placeholder='Todos'),
             'author': c.multiselect('Autoría', present('author'), key=key + '_a', placeholder='Todas'),
             'kind': d.multiselect('Tipo', present('kind'), key=key + '_k', placeholder='Todos')}
        a, b, c, d = st.columns(4)
        try:
            f['start'] = parse_date(a.text_input('Desde', key=key + '_s', placeholder='1920'))
            f['end'] = parse_date(b.text_input('Hasta', key=key + '_e', placeholder='1935'))
        except ValueError as exc:
            st.error(str(exc))
        options = relations(db)
        if options:
            f['relation'] = c.multiselect('Relación', options[1:], key=key + '_r', placeholder='Todas')
        f['status'] = d.multiselect('Estado', STATUS, key=key + '_st', placeholder='Todos')
        labels = {t['id']: t['label'] for t in db.rows('SELECT * FROM themes ORDER BY label')}
        songs = [t for t in texts if t['kind'] == 'canción']
        genres = genre_list(texts)
        place = st
        if songs or genres:
            a, b = st.columns(2)
            f['genre'] = a.multiselect('Género musical', genres + ([NO_GENRE] if any(not genres_of(t) for t in songs) else []), key=key + '_g', placeholder='Todos')
            f['origin'] = b.multiselect('Original o traducción', ORIGINS + [NO_ORIGIN], key=key + '_o', placeholder='Todas')
            a, b, place = st.columns(3)
            known = composer_list(texts)
            f['composer'] = a.multiselect('Compositor de la música', known + ([NO_COMPOSER] if any(not composers_of(t) for t in songs) else []), key=key + '_mu', placeholder='Todos')
            f['score'] = b.selectbox('Partitura', [WITH_SCORE, WITHOUT_SCORE], None, key=key + '_sc', placeholder='Da igual', help='Si esa publicación trae la música escrita, además de la letra.')
        chosen = place.multiselect('Tema asignado', list(labels), format_func=labels.get, key=key + '_t', placeholder='Todos')
        if chosen:
            marks = ','.join('?' * len(chosen))
            f['ids'] = {r['text_id'] for r in db.rows(f'SELECT text_id FROM text_themes WHERE theme_id IN ({marks})', *chosen)} or {'ninguno'}
    found = search(texts, query, **f)
    if any(unsigned(t) for t in texts) and st.toggle('Dejar fuera las que no llevan firma', key=key + '_signed', help='Quita de la pantalla y de los recuentos las fichas con autoría «Sin firma». No borra nada.'):
        found = [t for t in found if not unsigned(t)]
    if single is None or not any(t['reprint_of'] for t in texts):
        return found
    if not st.toggle('Contar una sola vez los textos reimpresos', single, key=key + '_once', help='Cada obra cuenta una vez, aunque tenga varias ediciones. Las ediciones se ven en «Obras y ediciones».'):
        return found
    works = once(found, texts)
    if len(works) < len(found):
        st.caption(f'{len(found)} fichas, que corresponden a {len(works)} obras distintas.')
    return works


def with_text(texts):
    found = [t for t in texts if t['body']]
    st.caption(f'{len(texts)} textos en la selección, {len(found)} con transcripción.')
    return found


def table(rows, key, **options):
    if not rows:
        st.caption('No hay datos para mostrar.')
        return None
    event = st.dataframe(rows, hide_index=True, width='stretch', key=key, **options)
    st.download_button('Descargar esta tabla (CSV)', csv_bytes(rows), f'{key}.csv', 'text/csv', key=key + '_csv')
    return event


def newspaper_input(db, current=None, key='paper', label='Periódico o revista'):
    """Elegir un periódico o escribir uno nuevo. Devuelve una función que lo guarda si hace falta."""
    papers = db.rows('SELECT * FROM newspapers ORDER BY name')
    names = {n['id']: n['name'] + (f" ({n['city']})" if n['city'] else '') for n in papers}
    choice = st.selectbox(label, list(names), index=list(names).index(current) if current in names else None, format_func=lambda v: names.get(v, v),
                          accept_new_options=True, placeholder='Elige uno o escribe un nombre nuevo', key=key)
    if choice is None or choice in names:
        return lambda: choice
    a, b = st.columns(2)
    city = a.text_input('Ciudad del periódico', key=key + '_city')
    country = b.selectbox('País', COUNTRIES, None, key=key + '_country', placeholder='Elige el país') or ''

    def create():
        same = db.one('SELECT id FROM newspapers WHERE name=? AND city=?', choice.strip(), city.strip())
        if same:
            return same['id']
        lat, lon = locate(city, country)
        return db.insert('newspapers', name=choice.strip(), city=city.strip(), country=country, lat=lat, lon=lon)
    return create


def concept_input(key, suggestions=(), current='', label='Descriptor del tesauro de la UNESCO'):
    """Primero los descriptores sugeridos; con «Otro» se abre la lista completa. Devuelve la dirección del descriptor o ''."""
    other, none = 'otro', ''
    options = list(dict.fromkeys(([current] if current else []) + [s['uri'] for s in suggestions])) + [other, none]
    names = {other: 'Otro descriptor: ver la lista completa…', none: 'Sin descriptor'}
    chosen = st.selectbox(label, options, 0 if len(options) > 2 else 1, format_func=lambda u: names.get(u) or thesaurus.label(u), key=key)
    if chosen == other:
        chosen = st.selectbox('Lista completa', thesaurus.ordered(), None, format_func=thesaurus.label, key=key + '_all', placeholder='Escribe para buscar entre 4.500 descriptores') or ''
    if chosen:
        why = next((s['why'] for s in suggestions if s['uri'] == chosen), [])
        st.caption(plain(thesaurus.path(thesaurus.get(chosen))) + (f" · sugerido por: {plain(', '.join(why))}" if why else '') + f' · [ver en la UNESCO]({chosen})')
    return chosen


def author_line(db, name):
    """Nombre de autoría con enlace a su ficha de Wikidata, si la tiene."""
    from ..wikidata import ITEM, life
    a = db.authors().get(name)
    if not a or not a['qid']:
        return plain(name)
    return f"[{plain(name)}]({ITEM}{a['qid']})" + (f' ({life(a)})' if life(a) else '')


def footer(db):
    """Pie institucional, común a todas las pantallas."""
    st.divider()
    st.html(logos_html(db.root, (('ministerio', 300), ('linhd', 150), ('gresel', 130), ('inhdie', 80))))
    st.caption(f'{FUNDING}. {AUTHOR}, LINHD-UNED.')


# Gráficos --------------------------------------------------------------
def style(fig, height):
    fig.update_layout(height=height, margin=dict(l=10, r=20, t=10, b=10), plot_bgcolor='white', paper_bgcolor='white', showlegend=False,
                      font=dict(color=INK, size=13), hoverlabel=dict(bgcolor='white', font_color=INK), separators=',.')
    fig.update_xaxes(gridcolor=GRID, zeroline=False, tickfont_color=MUTED)
    fig.update_yaxes(gridcolor=GRID, zeroline=False, tickfont_color=MUTED)
    return fig


def bars(pairs, unit, key):
    """Barras horizontales, de mayor a menor."""
    pairs = pairs[::-1]
    fig = go.Figure(go.Bar(x=[v for _, v in pairs], y=[k for k, _ in pairs], orientation='h', marker=dict(color=ACCENT, cornerradius=4), text=[str(v).replace('.', ',') for _, v in pairs],
                           textposition='outside', cliponaxis=False, hovertemplate='%{y}<br>%{x} ' + unit + '<extra></extra>'))
    style(fig, 60 + 27 * len(pairs)).update_layout(bargap=.3)
    fig.update_xaxes(visible=False)
    fig.update_yaxes(showgrid=False, tickfont_color=INK, type='category', automargin=True)
    st.plotly_chart(fig, width='stretch', key=key, config={'displayModeBar': False})
