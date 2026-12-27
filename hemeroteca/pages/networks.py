import streamlit as st

from .. import gephi
from ..network import NETWORKS, build, directed, edge_rows, gexf, node_rows
from .common import *

ABOUT = {'circulation': 'Cada flecha va del periódico donde el texto se publicó antes al de la ficha. Sale de «Publicaciones anteriores» y de «Reproduce un texto ya registrado». '
                        'Indica orden de aparición: no prueba que un periódico copiara directamente del otro.',
         'authors': 'Cada línea une a quien firma con los periódicos donde publica.',
         'people': 'Cada línea une a dos personas nombradas en un mismo texto, sin contar a quien lo firma. Para dejar fuera a los personajes de ficción, elige solo artículos en «Filtros», «Tipo».'}


def page(db):
    st.title('Redes')
    texts = filters(db, 'net')
    kind = st.selectbox('Red', list(NETWORKS), format_func=NETWORKS.get)
    st.caption(ABOUT[kind])
    nodes, edges, skipped = build(db, texts, kind)
    if skipped:
        st.caption(f'{skipped} relaciones no aparecen porque falta el periódico en alguna ficha.')
    if not edges:
        st.info({'circulation': 'Todavía no hay publicaciones anteriores anotadas. Se añaden en cada ficha, en «Datos de la ficha».',
                 'authors': 'Hacen falta textos con autoría y periódico.', 'people': 'Hacen falta transcripciones con al menos dos personas.'}[kind])
        return
    least = st.slider('Mostrar enlaces con al menos estos textos', 1, max(e['peso'] for e in edges), 1) if edges[0]['peso'] > 1 else 1
    shown = [e for e in edges if e['peso'] >= least][:80]
    if len(shown) < sum(e['peso'] >= least for e in edges):
        st.caption('Se dibujan los 80 enlaces con más textos. Las descargas los incluyen todos.')
    st.graphviz_chart(drawing(nodes, shown, kind), width='stretch')
    st.caption(f'{len(nodes)} nodos y {len(edges)} enlaces. El grosor indica el número de textos.')
    name, network = f'red-{kind}.gexf', gexf(nodes, edges, kind)
    exe = gephi.program()
    first, second = st.columns(2)
    first.link_button('Abrir en Gephi Lite', gephi.publish(network, name), icon=':material/open_in_new:', type='primary', width='stretch')
    if exe:
        if second.button('Abrir en Gephi', icon=':material/hub:', width='stretch', help='Tarda unos segundos en arrancar. En «Informe de importación», pulsa Aceptar.'):
            gephi.launch(exe, network, name)
            st.success('Abriendo Gephi…')
    else:
        second.button('Abrir en Gephi', icon=':material/hub:', width='stretch', disabled=True, help='No se ha encontrado Gephi en este ordenador. Se descarga gratis en gephi.org.')
    st.caption('Gephi Lite se abre en el navegador. Si pregunta si puede acceder a tu red local o a aplicaciones de este ordenador, acepta: es para leer esta red. El archivo no se sube a Internet.')
    a, b, c = st.columns(3)
    a.download_button('Descargar para Gephi (GEXF)', network, name, 'application/xml', width='stretch')
    b.download_button('Nodos (CSV)', csv_bytes(node_rows(nodes)), f'red-{kind}-nodos.csv', 'text/csv', width='stretch')
    c.download_button('Enlaces (CSV)', csv_bytes(edge_rows(nodes, edges, kind)), f'red-{kind}-enlaces.csv', 'text/csv', width='stretch')
    st.dataframe([{'De': r['De'], 'A': r['A'], 'Textos': r['Weight'], 'Cuáles': r['Textos']} for r in edge_rows(nodes, edges, kind)], hide_index=True, width='stretch')


def drawing(nodes, edges, kind):
    quote = lambda v: '"' + str(v).replace('\\', '\\\\').replace('"', '\\"') + '"'
    fills = {'periódico': '#0d8878', 'autoría': '#f2f6f5', 'persona': '#f2f6f5'}
    out = [f'{"digraph" if directed(kind) else "graph"} {{ {"rankdir=LR;" if directed(kind) else "layout=neato; overlap=false; splines=true;"} bgcolor="transparent"; '
           'node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=11, color="#0d8878"]; edge [color="#5c6c67", arrowsize=0.7];']
    used = {x for e in edges for x in (e['origen'], e['destino'])}
    out += [f'{quote(i)} [label={quote(nodes[i]["nombre"])}, fillcolor="{fills[nodes[i]["tipo"]]}", fontcolor="{"white" if nodes[i]["tipo"] == "periódico" else INK}"];' for i in used]
    out += [f'{quote(e["origen"])} {"->" if directed(kind) else "--"} {quote(e["destino"])} [penwidth={min(6, 1 + e["peso"] * .6):.1f}, tooltip={quote("; ".join(e["textos"][:6]))}];' for e in edges]
    return '\n'.join(out) + '}'
