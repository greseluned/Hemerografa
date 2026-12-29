from collections import defaultdict

import plotly.graph_objects as go
import streamlit as st

from .. import topics
from ..contrast import distinctive
from ..language import fold, theme_pattern, words
from ..works import roots
from ..thesaurus import ATTRIBUTION, default_keywords, get, suggest, wildcard
from .common import *

DIMENSIONS = {'date': 'Año', 'country': 'País', 'newspaper': 'Periódico', 'relation': 'Relación', 'author': 'Autoría', 'kind': 'Tipo', 'genre': 'Género musical', 'composer': 'Compositor', 'origin': 'Original o traducción'}


def page(db):
    st.title('Temas')
    a, b, c, d = st.tabs(['Medir', 'Por periódico y autora', 'Descubrir', 'Mi lista de temas'])
    with a:
        measure(db)
    with b:
        profiles(db)
    with c:
        discover(db)
    with d:
        manage(db)


@st.cache_data(max_entries=4000, show_spinner=False)
def hits(body, keywords):
    pattern = theme_pattern(keywords)
    return sum(1 for _ in pattern.finditer(fold(body))) if pattern else 0


def measure(db):
    texts = with_text(filters(db, 'themes', single=True))
    if not texts:
        st.info('Guarda alguna transcripción para medir sus temas.')
        return
    themes = db.rows('SELECT * FROM themes ORDER BY label')
    a, b = st.columns(2)
    dims = [d for d in DIMENSIONS if (d != 'relation' or db.setting('figure')) and (d not in ('genre', 'origin', 'composer') or any(t[d] for t in texts))]
    dim = a.selectbox('Comparar por', dims, format_func=DIMENSIONS.get)
    how = b.radio('Medida', ['palabras', 'asignados'], horizontal=True,
                  format_func={'palabras': 'Palabras del tema por cada 1.000', 'asignados': '% de textos con el tema asignado'}.get,
                  help='La primera cuenta las palabras clave de «Mi lista de temas». La segunda usa los temas que tú has asignado en cada ficha.')
    groups = defaultdict(list)
    for t in texts:
        groups[(t['date'][:4] if dim == 'date' else t[dim]) or 'Sin dato'].append(t)
    names = sorted(groups, key=lambda g: (g == 'Sin dato', g if dim == 'date' else -len(groups[g]), g))
    if len(names) > 25 and dim == 'date':
        decades = defaultdict(list)
        for g in names:
            decades[g if g == 'Sin dato' else g[:3] + '0-' + g[:3] + '9'] += groups[g]
        groups, names = decades, sorted(decades, key=lambda g: (g == 'Sin dato', g))
    elif len(names) > 25:
        st.caption(f'Se muestran los 25 grupos con más textos, de {len(names)}.')
        names = names[:25]
    assigned = defaultdict(set)
    root = roots(db.texts())  # un tema asignado a una edición vale para todas las de su obra
    for r in db.rows('SELECT * FROM text_themes'):
        assigned[r['theme_id']].add(root[r['text_id']])
    sizes = {g: sum(len(words(t['body'])) for t in groups[g]) for g in names}
    rows, totals = {}, {}
    for th in themes:
        if how == 'palabras':
            count = {g: sum(hits(t['body'], th['keywords']) for t in groups[g]) for g in names}
            rows[th['label']] = [round(1000 * count[g] / sizes[g], 1) if sizes[g] else 0 for g in names]
            totals[th['label']] = round(1000 * sum(count.values()) / max(1, sum(sizes.values())), 1)
        else:
            rows[th['label']] = [round(100 * sum(root[t['id']] in assigned[th['id']] for t in groups[g]) / len(groups[g])) for g in names]
            totals[th['label']] = round(100 * sum(root[t['id']] in assigned[th['id']] for g in names for t in groups[g]) / sum(len(groups[g]) for g in names))
    order = [k for k in sorted(totals, key=lambda k: -totals[k]) if any(rows[k])]
    if not order:
        st.info('No hay temas que mostrar con esta medida. Si has elegido «asignados», asigna antes temas en las fichas.')
        return
    unit = 'por 1.000 palabras' if how == 'palabras' else '% de los textos'
    st.write('**En el conjunto de la selección**')
    bars([(k, totals[k]) for k in order if totals[k]], unit, 'themes_total')
    st.write(f'**Por {DIMENSIONS[dim].lower()}**')
    st.caption('Cuanto más oscuro, más presencia. Entre paréntesis, los textos de cada grupo: con pocos textos, una cifra alta dice poco.')
    axis = [f'{g} ({len(groups[g])})' for g in names]
    grid = [rows[k] for k in order]
    top = max(max(r) for r in grid) or 1
    fig = go.Figure(go.Heatmap(z=grid, x=axis, y=order, colorscale=[[0, '#f3f8f7'], [1, '#07594f']], zmin=0, zmax=top, xgap=2, ygap=2, showscale=False,
                               hovertemplate='%{y}<br>%{x}<br>%{z} ' + unit + '<extra></extra>'))
    if len(axis) <= 14:
        for i, k in enumerate(order):
            for j, v in enumerate(rows[k]):
                if v:
                    fig.add_annotation(x=axis[j], y=k, text=f'{v:g}'.replace('.', ','), showarrow=False, font=dict(size=12, color='white' if v / top > .5 else INK))
    style(fig, 90 + 34 * len(order))
    fig.update_xaxes(type='category', showgrid=False, side='top', tickfont_color=INK)
    fig.update_yaxes(autorange='reversed', showgrid=False, tickfont_color=INK, automargin=True)
    st.plotly_chart(fig, width='stretch', config={'displayModeBar': False})
    with st.expander('Ver los números'):
        table([{DIMENSIONS[dim]: g, 'Textos': len(groups[g]), 'Palabras': sizes[g], **{k: rows[k][j] for k in order}} for j, g in enumerate(names)], 'temas_por_grupo')


PROFILES = {'newspaper': 'Periódico', 'author': 'Autoría', 'country': 'País', 'kind': 'Tipo', 'genre': 'Género musical', 'composer': 'Compositor', 'origin': 'Original o traducción'}


@st.cache_data(max_entries=50, show_spinner='Comparando el vocabulario…')
def contrast(groups):
    return distinctive(dict(groups))


def profiles(db):
    """Temas principales de cada periódico o autora y palabras que los distinguen del resto."""
    st.write('Los temas con más presencia en cada grupo y las palabras que lo distinguen de los demás.')
    texts = with_text(filters(db, 'profiles', single=True))
    if not texts:
        st.info('Guarda alguna transcripción para ver sus temas.')
        return
    a, b = st.columns(2)
    dim = a.segmented_control('Ver por', [p for p in PROFILES if p not in ('genre', 'origin', 'composer') or any(t[p] for t in texts)], default='newspaper', format_func=PROFILES.get, key='profiles_dim') or 'newspaper'
    top = b.slider('Temas por grupo', 3, 10, 5, key='profiles_top')
    themes = db.rows('SELECT * FROM themes ORDER BY label')
    groups = defaultdict(list)
    for t in texts:
        groups[t[dim] or 'Sin dato'].append(t)
    names = sorted(groups, key=lambda g: (g == 'Sin dato', -len(groups[g]), g))
    marks = contrast(tuple((g, tuple(t['body'] for t in groups[g])) for g in names))
    rows, shown = [], []
    for g in names:
        size = sum(len(words(t['body'])) for t in groups[g])
        found = []
        for th in themes:
            per_text = [hits(t['body'], th['keywords']) for t in groups[g]]
            if sum(per_text):
                found.append((round(1000 * sum(per_text) / size, 1), th['label'], sum(map(bool, per_text))))
        found.sort(key=lambda x: (-x[0], x[1]))
        shown.append((g, size, found))
        rows += [{PROFILES[dim]: g, 'Textos': len(groups[g]), 'Palabras': size, 'Puesto': i, 'Tema': k, 'Por 1.000 palabras': v, 'Textos con el tema': n, 'Palabras características': ', '.join(marks[g])}
                 for i, (v, k, n) in enumerate(found, 1)]
    for i, (g, size, found) in enumerate(shown[:30]):
        with st.container(border=True):
            n = len(groups[g])
            st.markdown(f"**{plain(g)}** · {n} {'texto' if n == 1 else 'textos'} · {size:,} palabras".replace(',', '.'))
            if n < 3:
                st.caption('Con menos de tres textos, esto describe esos textos más que al grupo.')
            x, y = st.columns([3, 2], gap='large')
            with x:
                if found:
                    bars([(k, v) for v, k, _ in found[:top]], 'por 1.000 palabras', f'profile_{dim}_{i}')
                else:
                    st.caption('Ningún tema de tu lista aparece en estos textos.')
            with y:
                st.write('**Palabras características**' if len(names) > 1 else '**Palabras más frecuentes**')
                st.write(plain(', '.join(marks[g])) or '—')
    if len(shown) > 30:
        st.caption(f'Se muestran los 30 grupos con más textos, de {len(shown)}. La tabla los incluye todos.')
    st.caption('Los temas son los de «Mi lista de temas», contados por cada 1.000 palabras. Las palabras características son las que cada grupo usa mucho más que los demás.')
    with st.expander('Ver los números'):
        table(rows, 'temas_principales')


def discover(db):
    st.write('Busca grupos de palabras que suelen aparecer juntas, sin partir de una lista (*topic modeling*). A cada grupo se le propone un descriptor del tesauro de la UNESCO; tú decides.')
    texts = with_text(filters(db, 'discover', single=True))
    if len(texts) < 10:
        st.info(f'Hacen falta al menos 10 textos con transcripción (hay {len(texts)}). Los resultados empiezan a ser fiables a partir de unos 50. '
                'Mientras tanto, cada ficha sugiere descriptores para su texto en «Temas y nombres».')
        return
    if len(texts) < 50:
        st.caption('Con menos de 50 textos, tómalo solo como una orientación.')
    a, b = st.columns(2)
    methods = [m for m in topics.METHODS if m != 'lda' or topics.lda_available()]
    method = a.selectbox('Método', methods, format_func=topics.METHODS.get, help='NMF dio temas más coherentes en nuestras pruebas. LDA permite comparar con otros estudios. Los detalles están en «Cómo funciona».')
    auto = b.radio('Número de temas', ['auto', 'fijo'], horizontal=True, format_func={'auto': 'Proponerlo', 'fijo': 'Elegirlo yo'}.get) == 'auto'
    count = None if auto else b.slider('Cuántos', 2, min(30, len(texts) // 2), min(6, len(texts) // 3))
    signature = (count, method, tuple(sorted((t['id'], t['updated']) for t in texts)))
    if st.button('Buscar temas', type='primary'):
        bar = st.progress(0., 'Leyendo los textos…')
        try:
            st.session_state['discovered'] = (signature, topics.discover(texts, count, method, lambda x: bar.progress(x, 'Probando cuántos temas convienen…')))
            st.session_state['disc_run'] = st.session_state.get('disc_run', 0) + 1
        except ValueError:
            st.warning('Los textos comparten muy poco vocabulario para agruparlos.')
        bar.empty()
    saved = st.session_state.get('discovered')
    if not saved:
        return
    if saved[0] != signature:
        st.caption('Has cambiado la selección. Pulsa «Buscar temas» para actualizar.')
    result = saved[1]
    if result['pruebas']:
        with st.expander(f"Por qué {result['numero']} temas"):
            st.write('Se prueban varios números y se elige el que mejor combina dos medidas. **Coherencia**: las palabras de cada tema aparecen de verdad juntas (NPMI, de −1 a 1). '
                     '**Estabilidad**: los temas se repiten al quitar parte de los textos (de 0 a 1). Es una propuesta: un número mayor da temas más concretos.')
            table([{'Temas': t['temas'], 'Coherencia': round(t['coherencia'], 2), 'Estabilidad': round(t['estabilidad'], 2), 'Elegido': '✓' if t['temas'] == result['numero'] else ''} for t in result['pruebas']], 'numero_de_temas')
    run = st.session_state['disc_run']
    for i, g in enumerate(result['temas']):
        topic_card(db, g, f'{run}_{i}')
    st.caption(ATTRIBUTION)


@st.cache_data(max_entries=300, show_spinner=False)
def suggestions(weights):
    return suggest(weights)


def topic_card(db, g, key):
    with st.container(border=True):
        a, b = st.columns(2, gap='large')
        with a:
            st.write(f"**{' · '.join(plain(w) for w in g['palabras'])}**")
            st.caption(f"{len(g['textos'])} textos · coherencia {g['coherencia']:.2f}".replace('.', ','))
            with st.expander('Ver textos'):
                for share, t in g['textos'][:15]:
                    x, y = st.columns([5, 1], vertical_alignment='center')
                    x.write(f"{plain(label_of(t))} · {share:.0%}")
                    if y.button('Abrir', key=f"disc_{key}_{t['id']}"):
                        open_text(t['id'])
        with b:
            uri = concept_input('disc_uri_' + key, suggestions(tuple(g['pesos'])))
            with st.popover('Guardar como tema'):
                # El nombre propuesto cambia con el descriptor elegido.
                label = st.text_input('Nombre del tema', get(uri)['es'] if uri else '', key=f'disc_name_{key}_{uri}')
                keys = st.text_area('Palabras clave', ', '.join(dict.fromkeys(wildcard(w) for w in g['palabras'])), key='disc_keys_' + key)
                assign = st.checkbox(f"Asignarlo también a los {len(g['textos'])} textos del grupo", key='disc_assign_' + key)
                if st.button('Guardar', type='primary', key='disc_save_' + key):
                    saved = save_theme(db, None, label, keys, uri)
                    if saved:
                        for _, t in g['textos'] if assign else []:
                            db.add_theme(t['id'], saved)
                        st.rerun()


def save_theme(db, id, label, keywords, uri=''):
    label = label.strip()
    if not label:
        st.error('Escribe un nombre.')
    elif any(fold(t['label']) == fold(label) and t['id'] != id for t in db.rows('SELECT * FROM themes')):
        st.error('Ya hay un tema con ese nombre.')
    else:
        if id:
            db.update('themes', id, label=label, keywords=keywords, uri=uri)
        else:
            id = db.insert('themes', label=label, keywords=keywords, uri=uri)
        flash('Tema guardado.')
        return id
    return None


def manage(db):
    st.write('Cada tema se mide por sus palabras clave y puede llevar un descriptor del tesauro de la UNESCO, para que tu lista sea comparable con otras. '
             'Un asterisco abarca todas las terminaciones: `divorci*` cuenta divorcio, divorcios y divorciada. No importan las tildes.')
    themes = db.rows('SELECT * FROM themes ORDER BY label')
    labels = {t['id']: t['label'] for t in themes}
    chosen = st.selectbox('Tema', [None] + list(labels), format_func=lambda v: labels.get(v, '＋ Tema nuevo'))
    old = next((t for t in themes if t['id'] == chosen), {'label': '', 'keywords': '', 'uri': ''})
    key = f'theme_{chosen}_{len(themes)}_'
    label = st.text_input('Nombre', old['label'], key=key + 'label')
    found = suggestions(tuple((w, 1. if i == 0 else .7) for i, x in enumerate([label] + old['keywords'].split(',')) for w in words(x.lower()) if len(w) > 2)) if label.strip() else []
    uri = concept_input(key + 'uri', found, old['uri'])
    # Un tema nuevo parte de las palabras del descriptor elegido.
    start = old['keywords'] or (default_keywords(uri) if uri and not chosen else '')
    keywords = st.text_area('Palabras clave, separadas por comas', start, key=key + 'keys' + ('' if chosen else uri))
    if st.button('Guardar', type='primary', key=key + 'save') and save_theme(db, chosen, label or (get(uri)['es'] if uri else ''), keywords, uri):
        st.rerun()
    if chosen:
        used = db.one('SELECT count(*) AS n FROM text_themes WHERE theme_id=?', chosen)['n']
        if st.checkbox(f'Quiero borrar este tema (asignado en {used} textos)', key='rmtheme_' + chosen) and st.button('Borrar tema'):
            db.run('DELETE FROM themes WHERE id=?', chosen)
            flash('Tema borrado.')
            st.rerun()
    table([{'Tema': t['label'], 'Descriptor UNESCO': get(t['uri'])['es'] if get(t['uri']) else '', 'Enlace': t['uri'] or '', 'Palabras clave': t['keywords']} for t in themes], 'lista_de_temas',
          column_config={'Enlace': st.column_config.LinkColumn(display_text='Abrir')})
    rename(db, themes)
    st.caption(ATTRIBUTION)


def rename(db, themes):
    """Pone a los temas el nombre exacto de su descriptor, si no choca con otro."""
    taken = {fold(t['label']) for t in themes}
    changes, seen = [], set()
    for t in themes:
        c = get(t['uri'])
        if c and c['es'] != t['label'] and (fold(c['es']) not in taken or fold(c['es']) == fold(t['label'])) and t['uri'] not in seen:
            changes.append((t, c['es']))
            seen.add(t['uri'])
    if changes:
        with st.expander('Usar los nombres del tesauro'):
            st.write('Cambia solo el nombre; las palabras clave y los textos asignados se conservan.')
            st.write('\n'.join(f"- {plain(t['label'])} → **{plain(n)}**" for t, n in changes))
            if st.button('Cambiar los nombres'):
                for t, n in changes:
                    db.update('themes', t['id'], label=n)
                flash('Nombres cambiados.')
                st.rerun()
