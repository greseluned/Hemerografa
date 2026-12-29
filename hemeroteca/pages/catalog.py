import streamlit as st

from ..conllu import corpus_conllu
from ..places import COUNTRIES, locate
from ..tei import corpus_tei
from ..transfer import COLUMNS, corpus_zip, excel
from .common import *


def texts_page(db):
    st.title('Textos')
    found = filters(db, 'list', single=False)
    if not db.one('SELECT id FROM texts LIMIT 1'):
        st.info('Todavía no hay textos. Empieza con la foto o el escaneo de un artículo o un poema.')
        if st.button('Añadir el primer texto', type='primary'):
            st.switch_page(PAGES['nuevo'])
        return
    st.caption(f'{len(found)} textos. Haz clic en la casilla de una fila para abrir su ficha.')
    shown = [('date', 'Fecha'), ('title', 'Título'), ('author', 'Autoría'), ('newspaper', 'Periódico'), ('country', 'País'), ('kind', 'Tipo')]
    if any(t['genre'] for t in found):
        shown.append(('genre', 'Género'))
    if any(t['origin'] for t in found):
        shown.append(('origin', 'Original o traducción'))
    if any(t['composer'] for t in found):
        shown.append(('composer', 'Compositor'))
    if any(t['score'] for t in found):
        shown.append(('score', 'Partitura'))
    if db.setting('figure'):
        shown.append(('relation', 'Relación'))
    shown.append(('status', 'Estado'))
    if not found:
        st.info('Ningún texto cumple esos filtros.')
        return
    event = st.dataframe([{label: t[key] for key, label in shown} for t in found], hide_index=True, width='stretch', height=min(640, 38 + 35 * len(found)),
                         on_select='rerun', selection_mode='single-row', key='list_' + str(st.session_state.get('list_reset', 0)))
    if event.selection.rows:
        st.session_state['list_reset'] = st.session_state.get('list_reset', 0) + 1  # al volver, sin fila marcada
        open_text(found[event.selection.rows[0]]['id'])
    st.subheader('Exportar esta selección')
    a, b, c, d = st.columns(4)
    if a.button('Preparar Excel', help='Fichas, transcripciones, nombres, temas y periódicos en hojas separadas.', width='stretch'):
        st.session_state['excel'] = excel(db, found)
    if 'excel' in st.session_state:
        a.download_button('Descargar Excel', st.session_state['excel'], 'hemeroteca.xlsx', type='primary', width='stretch')
    if b.button('Preparar corpus TXT + CSV', help='Un archivo de texto por ficha, para AntConc, Voyant y programas similares.', width='stretch'):
        st.session_state['corpus'] = corpus_zip(db, found)
    if 'corpus' in st.session_state:
        b.download_button('Descargar corpus', st.session_state['corpus'], 'corpus.zip', type='primary', width='stretch')
    if c.button('Preparar CoNLL-U', help='Una palabra por línea, con lema, categoría, sintaxis y nombre propio, para herramientas de lingüística de corpus.', width='stretch'):
        with st.spinner('Analizando los textos…'):
            st.session_state['conllu'] = corpus_conllu(db, found)
    if 'conllu' in st.session_state:
        c.download_button('Descargar CoNLL-U', st.session_state['conllu'], 'corpus.conllu', 'text/plain', type='primary', width='stretch')
    if d.button('Preparar TEI', help='Un XML con todos los textos transcritos, su fuente y su procedencia, para edición digital.', width='stretch'):
        st.session_state['tei'] = corpus_tei(db, found, db.setting('project'))
    if 'tei' in st.session_state:
        d.download_button('Descargar TEI', st.session_state['tei'], 'corpus.xml', 'application/xml', type='primary', width='stretch')


def papers_page(db):
    st.title('Periódicos')
    papers = db.rows('''SELECT n.*, count(t.id) AS total, min(nullif(t.date,'')) AS first, max(nullif(t.date,'')) AS last
      FROM newspapers n LEFT JOIN texts t ON t.newspaper_id=n.id GROUP BY n.id ORDER BY n.name''')
    table([{'Periódico': n['name'], 'Ciudad': n['city'], 'País': n['country'], 'Textos': n['total'], 'Primero': n['first'] or '', 'Último': n['last'] or '',
            'Enlace': n['url'], 'En el mapa': 'sí' if n['lat'] is not None else 'falta situarlo'} for n in papers], 'periodicos', column_config={'Enlace': st.column_config.LinkColumn(display_text='Abrir')})
    names = {n['id']: n['name'] + (f" ({n['city']})" if n['city'] else '') for n in papers}
    chosen = st.selectbox('Editar', [None] + list(names), format_func=lambda v: names.get(v, '＋ Periódico nuevo'))
    old = next((n for n in papers if n['id'] == chosen), {})
    with st.form('paper_' + str(chosen)):
        name = st.text_input('Nombre', old.get('name', ''))
        a, b = st.columns(2)
        city = a.text_input('Ciudad', old.get('city', ''))
        country = b.selectbox('País', COUNTRIES, COUNTRIES.index(old['country']) if old.get('country') in COUNTRIES else 0)
        subtitle = st.text_input('Subtítulo', old.get('subtitle') or '')
        url = st.text_input('Enlace a la ficha del periódico', old.get('url') or '')
        a, b = st.columns(2)
        lat = a.number_input('Latitud', -90., 90., old.get('lat'), format='%.2f', help='Déjalo vacío: las ciudades más habituales se sitúan solas.')
        lon = b.number_input('Longitud', -180., 180., old.get('lon'), format='%.2f')
        notes = st.text_area('Notas', old.get('notes', ''))
        if st.form_submit_button('Guardar', type='primary'):
            if not name.strip():
                st.error('Escribe el nombre del periódico.')
            elif url.strip() and not url.strip().startswith(('http://', 'https://')):
                st.error('El enlace debe empezar por https:// o http://.')
            elif db.one('SELECT id FROM newspapers WHERE name=? AND city=? AND id!=?', name.strip(), city.strip(), chosen or ''):
                st.error('Ya hay un periódico con ese nombre en esa ciudad.')
            else:
                moved = (city.strip(), country) != (old.get('city'), old.get('country'))
                if lat is None or lon is None or (moved and (lat, lon) == (old.get('lat'), old.get('lon'))):
                    lat, lon = locate(city, country)
                values = dict(name=name.strip(), city=city.strip(), country=country, lat=lat, lon=lon, notes=notes, subtitle=subtitle.strip(), url=url.strip())
                db.update('newspapers', chosen, **values) if chosen else db.insert('newspapers', **values)
                flash('Periódico guardado.')
                st.rerun()
    if chosen and not old['total'] and not db.one('SELECT id FROM leads WHERE newspaper_id=?', chosen) and st.button('Borrar este periódico'):
        db.run('DELETE FROM newspapers WHERE id=?', chosen)
        flash('Periódico borrado.')
        st.rerun()
