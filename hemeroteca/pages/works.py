import json

import streamlit as st

from ..images import apply_edit, jpeg, load
from ..works import link, representative, roots, rows, same_title, separate
from .common import *

SHOWN = ('Título', 'Autoría', 'Género', 'Original o traducción', 'Compositor', 'Partitura', 'Ediciones', 'Primera', 'Última', 'Publicada en', 'Transcrita')


def page(db):
    everything = db.texts()
    songs = bool(everything) and all(t['kind'] == 'canción' for t in everything)
    noun, one = ('canciones', 'canción') if songs else ('obras', 'obra')
    st.title('Canciones y ediciones' if songs else 'Obras y ediciones')
    asked = st.session_state.get('work')
    if asked:
        root = roots(everything).get(asked)
        work = next((w for w in rows(everything, everything) if w['root'] == root), None)
        if st.button('Volver a la lista', icon=':material/arrow_back:') or not work:
            st.session_state.pop('work')
            st.rerun()
        detail(db, work, one)
        return
    st.write(f'Cada fila es una {one}, aunque se haya publicado varias veces. Al elegirla se abre debajo su ficha, con todas las ediciones juntas.')
    found = filters(db, 'works')
    works = rows(found, everything)
    if not works:
        st.info('No hay textos en esta selección.')
        return
    many = [w for w in works if w['Ediciones'] > 1]
    a, b, c = st.columns(3)
    a.metric(noun.capitalize(), len(works))
    b.metric('Ediciones', sum(w['Ediciones'] for w in works))
    c.metric('Publicadas más de una vez', len(many))
    if st.toggle('Ver solo las que tienen varias ediciones', key='works_many'):
        works = many
    shown = [k for k in SHOWN if k not in ('Género', 'Original o traducción', 'Compositor', 'Partitura') or any(w[k] for w in works)]
    data = [{k: w[k] for k in shown} for w in works]
    event = table(data, noun, height=min(520, 40 + 35 * max(1, len(data))), on_select='rerun', selection_mode='single-row')
    picked = event.selection.rows if event else []
    if picked and picked[0] < len(works):
        detail(db, works[picked[0]], one)
    elif works:
        st.caption('Marca la casilla de una fila para ver sus ediciones.')
    repeated = same_title(rows(everything, everything))
    if repeated:
        with st.expander(f'Mismo título, {one} distinta ({len(repeated)})'):
            st.write('Tienen el mismo título, pero no están unidas. Pueden ser versiones diferentes o la misma repetida: en el segundo caso, únelas desde la lista.')
            st.dataframe([{k: w[k] for k in ('Título', 'Autoría', 'Primera', 'Publicada en', 'Ediciones')} for g in repeated for w in g], hide_index=True, width='stretch')


def open_work(root):
    """Desde otra pantalla: la ficha de la obra, con todas sus ediciones."""
    st.session_state['work'] = root
    st.switch_page(PAGES['obras'])


@st.cache_data(max_entries=80, show_spinner=False)
def picture(path, stamp, edit):
    return jpeg(apply_edit(load(path), json.loads(edit or '{}')), 1400)


def place(t):
    parts = [t['newspaper'], t['date'] or 's. f.', 'vol. ' + t['volume'] if t['volume'] else '', 'n.º ' + t['number'] if t['number'] else '', 'p. ' + t['page'] if t['page'] else '']
    return ', '.join(plain(x) for x in parts if x)


def lines(text):
    return '  \n'.join(plain(x) for x in text.splitlines())


def detail(db, work, one):
    """La obra en una sola ficha: datos, letra y todas las ediciones con su imagen."""
    group, best = work['editions'], representative(work['editions'])
    with st.container(border=True):
        st.subheader(plain(work['Título']))
        st.caption(' · '.join(plain(x) for x in (work['Autoría'] or 'Sin autoría', work['Género'], work['Original o traducción'], 'Música: ' + work['Compositor'] if work['Compositor'] else '') if x))
        a, b = st.columns(2, gap='large')
        with a:
            st.markdown('**Texto**')
            if best['body']:
                st.markdown(lines(best['body']))
                st.caption(f'Transcrito de: {place(best)}')
            else:
                st.caption('Ninguna edición está transcrita todavía.')
        with b:
            st.markdown(f"**{len(group)} {'edición' if len(group) == 1 else 'ediciones'}**")
            st.markdown('\n'.join(f'{i}. {place(t)}' + (f" · «{plain(t['title'])}»" if t['title'] != work['Título'] else '') for i, t in enumerate(group, 1)))
        for i, t in enumerate(group, 1):
            st.divider()
            edition(db, work, i, t, t['id'] == best['id'], one)
        st.divider()
        everything = db.texts()
        others = {w['root']: f"{w['Título']} · {w['Autoría'] or 'sin autoría'} · {w['Primera'] or 's. f.'}" for w in rows(everything, everything) if w['root'] != work['root']}
        a, b = st.columns([5, 2], vertical_alignment='bottom')
        other = a.selectbox(f'Es la misma {one} que…', list(others), None, format_func=others.get, key='same_' + work['root'], placeholder='Elige otra para unirlas')
        if b.button('Unir', key='link_' + work['root'], disabled=not other, width='stretch'):
            link(db, work['root'], other)
            flash('Ediciones unidas.')
            st.rerun()


def edition(db, work, i, t, shown, one):
    a, b = st.columns(2, gap='large')
    with a:
        images = [im for im in db.rows('SELECT * FROM images WHERE text_id=? ORDER BY position, name', t['id']) if (db.root / im['path']).exists()]
        show = lambda im: st.image(picture(str(db.root / im['path']), (db.root / im['path']).stat().st_mtime, im['edit']), width='stretch')
        if images:
            show(images[0])
            if len(images) > 1 and st.toggle(f'Ver las otras imágenes ({len(images) - 1})', key='more_' + t['id']):
                for im in images[1:]:
                    show(im)
        else:
            st.caption('Sin imagen.')
    with b:
        st.markdown(f'**{i}. {place(t)}**')
        data = [(k, t[f]) for k, f in (('Título impreso', 'title'), ('Autoría', 'author'), ('Firma impresa', 'signature'), ('Música', 'composer'), ('Partitura', 'score'), ('Sección', 'section')) if t[f]]
        st.markdown('  \n'.join(f'{k}: {plain(v)}' for k, v in data))
        if t['notes']:
            st.caption(lines(t['notes']))
        if (t['url'] or '').startswith(('http://', 'https://')):
            st.link_button('Ver en el archivo', t['url'], icon=':material/open_in_new:')
        if t['body'] and not shown:
            with st.expander('Transcripción de esta edición'):
                st.markdown(lines(t['body']))
        elif shown:
            st.caption('Su transcripción es el texto de arriba.')
        with st.container(horizontal=True):
            if st.button('Abrir para editar', key='open_' + t['id']):
                open_text(t['id'])
            if len(work['editions']) > 1 and st.button('Separar', key='split_' + t['id'], help=f'Deja de contar como edición de esta {one}.'):
                separate(db, t['id'])
                flash('Edición separada.')
                st.rerun()
