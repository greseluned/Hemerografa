import streamlit as st

from .. import linkeddata, wikidata
from .common import *

OFFLINE = 'No se ha podido consultar Wikidata. Comprueba la conexión e inténtalo de nuevo.'


def describe(p):
    """Datos de una ficha en una línea, para distinguir homónimos."""
    return ' · '.join(plain(x) for x in [p['description'], wikidata.life(p)] if x) or 'sin descripción'


def links(p):
    out = [f"[Wikidata]({wikidata.ITEM}{p['qid']})"]
    if p['wikipedia']:
        out.append(f"[Wikipedia]({p['wikipedia']})")
    if p['viaf']:
        out.append(f"[VIAF](https://viaf.org/viaf/{p['viaf']})")
    if p['bne']:
        out.append(f"[BNE](https://datos.bne.es/resource/{p['bne']})")
    return ' · '.join(out)


def wikidata_box(db, name):
    st.subheader(f'{plain(name)} en Wikidata')
    a = db.authors().get(name)
    state = 'wd_' + name
    if a and a['qid']:
        st.markdown(f'**{plain(name)}** — {describe(a)}')
        st.markdown(links(a))
        until = wikidata.protected_until(a['death'])
        if until:
            st.caption(f"Derechos en España, como orientación: por la fecha de fallecimiento, su obra estaría protegida hasta el 31/12/{until}. En otros países el plazo cambia.")
        if st.button('Quitar el enlace', key='wdrm_' + name):
            db.unlink_author(name)
            st.session_state.pop(state, None)
            st.rerun()
        return
    if a:
        st.caption(f"Anotado: {plain(name)} no está en Wikidata (buscado el {a['checked'][:10]}).")
    if st.button('Buscar de nuevo' if a else 'Buscar en Wikidata', icon=':material/search:', key='wdgo_' + name, help='Se envía a Wikidata solo este nombre.'):
        try:
            with st.spinner('Consultando Wikidata…'):
                st.session_state[state] = wikidata.search(name)
        except Exception:
            st.error(OFFLINE)
    if state in st.session_state:
        choose(db, name, st.session_state[state], state)


def choose(db, name, people, state):
    """Candidatas con su descripción: la persona confirma cuál es."""
    def link(person=None):
        db.link_author(name, person)
        st.session_state.pop(state, None)
        flash('Persona enlazada.' if person else 'Anotado.')
    if not people:
        st.info(f'No se ha encontrado a {plain(name)} en Wikidata.')
    for i, p in enumerate(people):
        with st.container(horizontal=True, vertical_alignment='center'):
            st.markdown(f"**{plain(p['label'])}** — {describe(p)} · [ver]({wikidata.ITEM}{p['qid']})", width='stretch')
            st.button('Es esta persona', key=f'wdok_{name}_{i}', type='primary' if i == 0 and p['exact'] else 'secondary', on_click=link, args=(p,))
    with st.container(horizontal=True, vertical_alignment='bottom'):
        manual = st.text_input('O pega el identificador o la dirección de su ficha', key='wdid_' + name, placeholder='Q8774916')
        if st.button('Enlazar', key='wdman_' + name, disabled=not manual.strip()):
            try:
                link(wikidata.by_id(manual))
            except ValueError as exc:
                st.error(str(exc))
            except Exception:
                st.error(OFFLINE)
            else:
                st.rerun()
        st.button('No está', key='wdno_' + name, on_click=link, help='Se anota que se ha buscado, para no volver a preguntarlo.')


def page(db):
    st.title('Autorías')
    people = linkeddata.people(db.texts())
    if not people:
        st.info('Aquí aparecerán las autorías de tus textos y los compositores de las canciones, para enlazarlos con Wikidata.')
        return
    link, propose = st.tabs(['Enlazar con Wikidata', 'Preparar para Wikidata'])
    with link:
        linking(db, people)
    with propose:
        proposing(db)


def linking(db, people):
    st.write('Enlazar a cada persona con su ficha de Wikidata la identifica sin ambigüedad y añade sus fechas y sus fichas en la BNE, VIAF y Wikipedia.')
    composers = any(r[linkeddata.MUSIC] for r in people.values())
    known = db.authors()
    if composers:
        shown = st.segmented_control('Ver', ['Todas', 'Letra o texto', 'Música'], default='Todas', key='people_role', help='Las firmas conjuntas cuentan para cada persona.')
        role = {'Letra o texto': linkeddata.WORDS, 'Música': linkeddata.MUSIC}.get(shown)
        people = {n: r for n, r in people.items() if not role or r[role]}
    table([{'Nombre': n, **({'Función': linkeddata.role_names(r)} if composers else {}), 'Textos': linkeddata.count(r), 'Wikidata': wikidata.ITEM + known[n]['qid'] if known.get(n, {}).get('qid') else '',
            'Estado': 'enlazada' if known.get(n, {}).get('qid') else 'no está en Wikidata' if n in known else 'sin buscar', 'Nacimiento': known.get(n, {}).get('birth', ''),
            'Fallecimiento': known.get(n, {}).get('death', ''), 'Descripción': known.get(n, {}).get('description', '')} for n, r in people.items()], 'autorias',
          column_config={'Wikidata': st.column_config.LinkColumn(display_text=r'(Q\d+)$')})
    missing = [n for n in people if n not in known]
    waiting = [n for n in missing if 'wd_' + n in st.session_state]
    todo = [n for n in missing if n not in waiting]
    if todo and st.button(f"Buscar en Wikidata {'la que falta' if len(todo) == 1 else f'las {len(todo)} que faltan'}", type='primary', help='Se envían a Wikidata solo los nombres. Después confirmas cada una.'):
        bar = st.progress(0., 'Consultando Wikidata…')
        for i, n in enumerate(todo):
            try:
                st.session_state['wd_' + n] = wikidata.search(n)
            except Exception:
                st.session_state['wd_failed'] = True
                break
            bar.progress((i + 1) / len(todo), 'Consultando Wikidata…')
        st.rerun()
    if st.session_state.pop('wd_failed', None):
        st.error(OFFLINE)
    if waiting:
        st.subheader('Por confirmar')
        for n in waiting[:20]:
            with st.container(border=True):
                st.write(f'**{plain(n)}** · {linkeddata.role_names(people[n])}')
                choose(db, n, st.session_state['wd_' + n], 'wd_' + n)
        if len(waiting) > 20:
            st.caption(f'Quedan {len(waiting) - 20} más: aparecerán al ir confirmando.')
    chosen = st.selectbox('Ver o corregir una persona', sorted(people, key=str.casefold), None, placeholder='Elige un nombre')
    if chosen and chosen not in waiting:
        wikidata_box(db, chosen)


def proposing(db):
    """Personas que no están en Wikidata, con las referencias que permitirían crear su ficha."""
    st.write('Aquí aparecen las personas que has buscado y no están en Wikidata, con las referencias de tu catálogo. La aplicación prepara los archivos, pero **no envía nada**: decides tú qué fichas crear.')
    found = linkeddata.candidates(db.texts(), db.authors())
    if not found:
        st.info('Todavía no hay ninguna. Busca primero en «Enlazar con Wikidata» y pulsa «No está» en las que no aparezcan.')
        return
    rows = linkeddata.table(found)
    table(rows, 'personas-sin-ficha-en-wikidata')
    ready = [c for c in found if not c['problem']]
    st.subheader('Crear las fichas')
    if not ready:
        st.caption('Ninguna reúne nombre completo y una referencia en línea. Puedes crearlas a mano en Wikidata con las referencias impresas de la lista.')
        return
    chosen = st.multiselect('Personas que quieres proponer', [c['name'] for c in ready], [], placeholder='Elige una o varias', help='Solo salen las que tienen nombre completo y al menos una referencia en línea.')
    if chosen:
        code = linkeddata.quickstatements([c for c in ready if c['name'] in chosen])
        st.code(code, language=None, height=260)
        st.download_button('Descargar las órdenes (TXT)', code, 'quickstatements.txt', 'text/plain', type='primary')
    st.markdown("""Antes de crearlas:
1. Comprueba otra vez que no estén, también con otras grafías o con el segundo apellido.
2. Revisa la descripción: debe bastar para distinguir a la persona de otra con el mismo nombre. Los años son los de publicación, que puede ser muy posterior.
3. Entra en Wikidata con tu usuario, abre [QuickStatements](https://quickstatements.toolforge.org/), elige el formato V1, pega las órdenes y revisa la vista previa antes de ejecutarlas.
4. Cuando exista la ficha, vuelve a «Enlazar con Wikidata» y pega su identificador.""")
