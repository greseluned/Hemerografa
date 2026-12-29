import json
from collections import Counter, defaultdict
from pathlib import Path

import plotly.graph_objects as go
import streamlit as st

from ..language import concordance, frequencies
from .common import *


def words_page(db):
    st.title('Palabras')
    texts = with_text(filters(db, 'words', single=True))
    if not texts:
        st.info('Guarda alguna transcripción para estudiar su vocabulario.')
        return
    a, b = st.tabs(['Una palabra en su contexto', 'Palabras más frecuentes'])
    with a:
        query = st.text_input('Palabra o expresión', placeholder='divorci*, voto femenino', help='Con * se buscan todas las terminaciones. Separa varias con comas.')
        if query.strip():
            rows = concordance(texts, query)
            st.write(f"**{len(rows)} apariciones en {len({r['id'] for r in rows})} textos**")
            table([{k: v for k, v in r.items() if k != 'id'} for r in rows], 'contextos_palabra')
            found = {t['id']: label_of(t) for t in texts if t['id'] in {r['id'] for r in rows}}
            chosen = st.selectbox('Abrir texto', list(found), None, format_func=found.get, key='words_open', placeholder='Elige un texto')
            if chosen:
                st.session_state.pop('words_open')
                open_text(chosen)
    with b:
        x, y = st.columns(2)
        n = x.segmented_control('Contar', [1, 2, 3], default=1, format_func={1: 'Palabras', 2: 'Parejas', 3: 'Tríos'}.get) or 1
        stop = y.checkbox('Dejar fuera palabras vacías (de, la, que…)', True)
        counts, total = frequencies(texts, n, stop)
        top = counts.most_common(300)
        if top:
            bars(top[:20], 'veces', 'freq_chart')
        table([{'Término': k, 'Veces': v, 'Por 1.000 palabras': round(1000 * v / total, 2)} for k, v in top], 'frecuencias')


@st.cache_data
def coast():
    xs, ys = [], []
    for shape in json.loads((Path(__file__).resolve().parents[1] / 'world.json').read_text(encoding='utf-8')):
        for i, p in enumerate(shape):
            if i and abs(p[0] - shape[i - 1][0]) > 180:  # islas a ambos lados del antimeridiano
                xs.append(None)
                ys.append(None)
            xs.append(p[0])
            ys.append(p[1])
        xs.append(None)
        ys.append(None)
    return xs, ys


def maps_page(db):
    st.title('Mapa y fechas')
    texts = filters(db, 'map', single=False)
    st.caption(f'{len(texts)} textos en la selección.')
    if not texts:
        return
    papers = {n['id']: n for n in db.rows('SELECT * FROM newspapers')}
    places, missing = defaultdict(list), 0
    for t in texts:
        n = papers.get(t['newspaper_id'])
        if n and n['lat'] is not None and n['lon'] is not None:
            places[(n['lat'], n['lon'], n['city'])].append(t)
        else:
            missing += 1
    st.subheader('Dónde se publicaron')
    if places:
        xs, ys = coast()
        fig = go.Figure(go.Scatter(x=xs, y=ys, mode='lines', line=dict(width=1, color='#b3bfbc'), hoverinfo='skip'))
        points = sorted(places.items(), key=lambda p: -len(p[1]))
        most = len(points[0][1])
        fig.add_trace(go.Scatter(x=[p[0][1] for p in points], y=[p[0][0] for p in points], mode='markers',
                                 marker=dict(size=[10 + 30 * (len(p[1]) / most) ** .5 for p in points], color=ACCENT, opacity=.8, line=dict(color='white', width=2)),
                                 text=[f"{p[0][2]}: {len(p[1])} {'texto' if len(p[1]) == 1 else 'textos'}<br>" + '<br>'.join(f'{k} ({v})' for k, v in Counter(t['newspaper'] for t in p[1]).most_common(8)) for p in points],
                                 hovertemplate='%{text}<extra></extra>'))
        lon, lat = [p[0][1] for p in points], [p[0][0] for p in points]
        style(fig, 520).update_layout(dragmode='pan')
        fig.update_xaxes(visible=False, range=[min(lon) - 18, max(lon) + 18])
        fig.update_yaxes(visible=False, range=[min(lat) - 12, max(lat) + 12], scaleanchor='x', scaleratio=1.15)
        st.plotly_chart(fig, width='stretch', config={'scrollZoom': True, 'displaylogo': False})
        table([{'Ciudad': p[0][2], 'País': p[1][0]['country'], 'Textos': len(p[1]), 'Periódicos': ', '.join(sorted({t['newspaper'] for t in p[1]}))} for p in points], 'mapa')
    if missing:
        st.caption(f'{missing} textos no están en el mapa porque falta el periódico o la situación de su ciudad (se completa en «Periódicos»).')
    st.subheader('Cuándo se publicaron')
    years = Counter(t['date'][:4] for t in texts if t['date'])
    if years:
        span = range(int(min(years)), int(max(years)) + 1)
        fig = go.Figure(go.Bar(x=list(span), y=[years.get(str(y), 0) for y in span], marker=dict(color=ACCENT, cornerradius=4), hovertemplate='%{x}: %{y} textos<extra></extra>'))
        style(fig, 300).update_layout(bargap=.25)
        fig.update_xaxes(showgrid=False, dtick=1 if len(span) <= 16 else None, tickformat='d')
        fig.update_yaxes(dtick=1 if max(years.values()) < 8 else None)
        st.plotly_chart(fig, width='stretch', config={'displayModeBar': False})
        table([{'Año': y, 'Textos': n} for y, n in sorted(years.items())], 'por_ano')
    undated = sum(not t['date'] for t in texts)
    if undated:
        st.caption(f'{undated} textos sin fecha no aparecen en el gráfico.')
