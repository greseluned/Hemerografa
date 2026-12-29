import base64
import hashlib
import html
import json
import re
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from ..accents import correct, doubtful, split_glued, summary
from ..db import GENRES, KINDS, NO_ORIGIN, ORIGINS, VERSE, composers_of, genres_of, now, parse_date
from ..images import TYPES, add_file, apply_edit, find_page, jpeg, load
from ..language import LABELS, fold, measure_themes, unknown_words
from ..references import fetch_record, find_url, is_bvph, parse_reference, read_heading
from ..linkeddata import is_person, signers
from ..places import COUNTRIES, locate
from ..provenance import describe, reading
from ..thesaurus import ATTRIBUTION, default_keywords, get, suggest
from ..topics import keywords
from ..ocr import draw_order, transcribe
from ..works import editions
from .authors import wikidata_box
from .common import *
from .works import open_work

_viewer = components.declare_component('hemeroteca_visor', path=str(Path(__file__).resolve().parents[1] / 'visor'))
SMALL = 10  # alto de línea, en píxeles, por debajo del cual la lectura es poco fiable
TINTS = {'PER': '#cfe9e4', 'LOC': '#fbe0cf', 'ORG': '#dcdcf5', 'MISC': '#e8e8e8'}


@st.cache_data(max_entries=6, show_spinner='Preparando la imagen…')
def edited(path, edit):
    return apply_edit(load(path), json.loads(edit))


def viewer(rgb, mode, key, **args):
    data = 'data:image/jpeg;base64,' + base64.b64encode(jpeg(rgb)).decode()
    return _viewer(image=data, mode=mode, key=key, default=None, **args)


def upload_box(key):
    return st.file_uploader('Fotos, escaneos, capturas o PDF', TYPES, accept_multiple_files=True, key=key,
                            help='Puedes subir varias imágenes si el texto continúa en otra página. Se admiten fotos de iPhone (HEIC).')


def save_uploads(db, id, files):
    added = 0
    # Las páginas entran en el orden de su nombre: …_0011, …_0012, …_0013.
    for f in sorted(files, key=lambda f: [int(x) if x.isdigit() else x.lower() for x in re.split(r'(\d+)', f.name)]):
        try:
            added += add_file(db, id, f.getvalue(), f.name)
        except Exception as exc:
            st.error(f'No se pudo añadir {f.name}: {exc}')
            return None
    return added


def fields(db, old, key):
    """Campos de la ficha. Devuelve una función que los comprueba y prepara."""
    a, b = st.columns([1, 3])
    kind = a.selectbox('Tipo', KINDS, KINDS.index(old['kind']) if old.get('kind') in KINDS else 0, key=key + 'kind')
    title = b.text_input('Título', old.get('title', ''), key=key + 'title', help='Si no lleva título, escribe las primeras palabras entre corchetes.')
    genre, origin, composer, score = (old.get(k) or '' for k in ('genre', 'origin', 'composer', 'score'))
    if kind == 'canción':
        own = genres_of({'genre': genre})
        a, b = st.columns([3, 2])
        chosen = a.multiselect('Género musical', sorted({*GENRES, *genre_list(db.texts()), *own}, key=str.casefold), own, accept_new_options=True, key=key + 'genre',
                                placeholder='Elige uno o varios, o escribe otro', help='Sirve para filtrar en todas las pantallas. Déjalo vacío si no se sabe.')
        genre = '; '.join(dict.fromkeys(g.replace(';', ',').strip() for g in chosen if g.strip()))
        options = ['', *ORIGINS] + ([origin] if origin not in ('', *ORIGINS) else [])
        origin = b.selectbox('Original o traducción', options, options.index(origin), format_func=lambda v: v or NO_ORIGIN, key=key + 'origin', help='Si la letra se escribió en español o procede de otra lengua.')
        own = composers_of({'composer': composer})
        a, b = st.columns([3, 2], vertical_alignment='bottom')
        chosen = a.multiselect('Compositor de la música', sorted({*composer_list(db.texts()), *own}, key=str.casefold), own, accept_new_options=True, key=key + 'composer',
                               placeholder='Elige uno o varios, o escribe otro', help='Quien escribió la música. La letra va en «Autoría».')
        composer = '; '.join(dict.fromkeys(c.replace(';', ',').strip() for c in chosen if c.strip()))
        score = 'sí' if b.checkbox('Trae partitura', bool(score), key=key + 'score', help='Márcalo si esta publicación incluye la música escrita.') else ''
    authors = sorted({t['author'] for t in db.texts() if t['author']} | ({db.setting('figure')} - {''}), key=str.casefold)
    current = old.get('author') or None
    a, b = st.columns(2)
    author = a.selectbox('Autoría', authors, authors.index(current) if current in authors else None, accept_new_options=True, key=key + 'author',
                         placeholder='Elige o escribe un nombre', help='El nombre normalizado, siempre igual, para poder agrupar.')
    signature = b.text_input('Firma tal como aparece (si es distinta)', old.get('signature', ''), key=key + 'signature')
    paper = newspaper_input(db, old.get('newspaper_id'), key + 'paper')
    a, b, c, d = st.columns(4)
    when = a.text_input('Fecha', old.get('date', ''), key=key + 'date', placeholder='15/03/1925 o 1925-03')
    volume = b.text_input('Año del periódico', old.get('volume') or '', key=key + 'volume', placeholder='XXIII')
    number = c.text_input('Número', old.get('number', ''), key=key + 'number')
    page = d.text_input('Página', old.get('page', ''), key=key + 'page')
    url = st.text_input('Enlace al ejemplar', old.get('url', ''), key=key + 'url')
    a, b = st.columns(2)
    archive = a.text_input('Biblioteca digital', old.get('archive', ''), key=key + 'archive')
    library = b.text_input('Archivo que conserva el ejemplar', old.get('library') or '', key=key + 'library', placeholder='Hemeroteca y signatura')
    options = relations(db)
    if old.get('relation') and old['relation'] not in options:
        options = (options or ['']) + [old['relation']]
    relation = old.get('relation', '')
    if options:
        relation = st.segmented_control('Relación', options[1:], default=relation or None, key=key + 'relation') or ''
    with st.expander('Más datos', expanded=any(old.get(k) for k in ('section', 'rights', 'notes', 'reprint_of'))):
        a, b = st.columns(2)
        section = a.text_input('Sección o suplemento', old.get('section', ''), key=key + 'section')
        rights = b.text_input('Derechos', old.get('rights') or '', key=key + 'rights')
        others = {t['id']: label_of(t) for t in db.texts() if t['id'] != old.get('id')}
        reprint = st.selectbox('Reproduce un texto ya registrado', list(others), list(others).index(old['reprint_of']) if old.get('reprint_of') in others else None,
                               format_func=others.get, key=key + 'reprint', placeholder='Solo si es el mismo texto en otro periódico o fecha')
        notes = st.text_area('Notas', old.get('notes', ''), key=key + 'notes', help='Son privadas: no salen en la página publicada.')
        open_text = st.checkbox('El texto completo se puede publicar en la web', bool(old.get('open_text')), key=key + 'open_text',
                                help='Márcalo solo si la obra está en dominio público o tienes permiso.')

    def values(untitled=''):
        if not title.strip() and not untitled:
            raise ValueError('Escribe un título. Si no lo lleva, pon las primeras palabras.')
        checked = parse_date(when)
        if url.strip() and not url.strip().startswith(('http://', 'https://')):
            raise ValueError('El enlace debe empezar por https:// o http://.')
        return dict(kind=kind, genre=genre, origin=origin, composer=composer, score=score, title=title.strip() or untitled, author=(author or '').strip(), signature=signature.strip(), date=checked, page=page.strip(), number=number.strip(),
                    relation=relation, section=section.strip(), archive=archive.strip(), url=url.strip(), volume=volume.strip(), library=library.strip(), rights=rights.strip(), reprint_of=reprint, notes=notes.strip(), open_text=int(open_text), newspaper_id=paper(), updated=now())
    return values


def previous_fields(db, key):
    """Campos de una publicación anterior. Devuelve una función con los datos, o None si se dejan vacíos."""
    paper = newspaper_input(db, None, key + 'paper', 'Periódico o revista donde se publicó antes')
    a, b = st.columns(2)
    when = a.text_input('Fecha de esa publicación', key=key + 'date', placeholder='1928-05 o 1928')
    title = b.text_input('Título, si era distinto', key=key + 'title')
    url = st.text_input('Enlace', key=key + 'url')
    notes = st.text_input('Cómo se sabe, u otras notas', key=key + 'notes', placeholder='«De La Gaceta Literaria», al pie')

    def values():
        if not st.session_state.get(key + 'paper'):
            if any(x.strip() for x in (when, title, url, notes)):
                raise ValueError('Indica en qué periódico o revista se publicó antes.')
            return None
        checked = parse_date(when)
        if url.strip() and not url.strip().startswith(('http://', 'https://')):
            raise ValueError('El enlace debe empezar por https:// o http://.')
        return lambda: dict(newspaper_id=paper(), date=checked, title=title.strip(), url=url.strip(), notes=notes.strip())
    return values


def previous_box(db, t):
    st.subheader('Publicaciones anteriores')
    st.caption('Opcional. Si este texto había salido antes en otro periódico o revista, anótalo aquí. Con estos datos se dibuja la circulación en «Redes».')
    for p in db.previous_of(t['id']):
        with st.container(horizontal=True, vertical_alignment='center'):
            line = ' · '.join(plain(x) for x in [p['newspaper'], p['city'], p['date'] or 's. f.', p['title'], p['notes']] if x)
            st.markdown(line + (f" · [enlace]({p['url']})" if p['url'] else ''), width='stretch')
            if st.button('Quitar', key='prev_rm_' + p['id']):
                db.run('DELETE FROM previous WHERE id=?', p['id'])
                st.rerun()
    n = st.session_state.get('prev_n_' + t['id'], 0)
    with st.expander('Añadir una publicación anterior'):
        values = previous_fields(db, f"prev_{t['id']}_{n}_")
        if st.button('Añadir', key='prev_add_' + t['id']):
            try:
                data = values()
            except ValueError as exc:
                st.error(str(exc))
            else:
                if not data:
                    st.error('Indica en qué periódico o revista se publicó antes.')
                else:
                    db.insert('previous', text_id=t['id'], **data())
                    st.session_state['prev_n_' + t['id']] = n + 1
                    flash('Publicación anterior añadida.')
                    st.rerun()


def look_up(reference):
    """Datos de la referencia pegada y, si es un enlace de la BVPH, también los de su ficha."""
    meta = parse_reference(reference)
    note = None
    url = find_url(reference)
    if 'prensahistorica.mcu.es' in url and not is_bvph(url):
        note = ('Ese enlace lleva a la imagen, no a la ficha. Para completar la ciudad, el archivo y el enlace al periódico, usa el de la ficha del número: '
                'contiene «registro.do?id=».')
    if is_bvph(url):
        try:
            with st.spinner('Consultando la ficha en la Biblioteca Virtual de Prensa Histórica…'):
                meta = {**meta, **fetch_record(url)}
        except Exception:
            missing = not meta.get('newspaper')
            note = ('No se ha podido consultar la ficha en línea. ' + ('Pega también el título del ejemplar. ' if missing else 'He usado lo que dice la referencia. ')
                    + 'Para completar el archivo y la signatura, abre la ficha en el navegador, copia todo su texto (Ctrl+A, Ctrl+C) y pégalo debajo del enlace.')
    return meta, note


def use_newspaper(db, meta, id=None):
    """Busca el periódico o lo crea, y le añade el enlace y el subtítulo si no los tenía."""
    found = db.one('SELECT * FROM newspapers WHERE id=?', id) if id else db.find_newspaper(meta['newspaper'], meta.get('city', ''))
    if not found:
        city, country = meta.get('city', ''), meta.get('country', '')
        lat, lon = locate(city, country)
        id = db.insert('newspapers', name=meta['newspaper'], city=city, country=country, lat=lat, lon=lon)
        found = db.one('SELECT * FROM newspapers WHERE id=?', id)
    if fold(found['name']) == fold(meta.get('newspaper', '')):
        extra = {k: v for k, v in (('url', meta.get('newspaper_url')), ('subtitle', meta.get('subtitle')), ('city', meta.get('city')), ('country', meta.get('country'))) if v and not found[k]}
        if extra:
            if found['lat'] is None:
                extra['lat'], extra['lon'] = locate(extra.get('city', found['city']), extra.get('country', found['country']))
            db.update('newspapers', found['id'], **extra)
    return found['id']


def fill_form(db, key, meta, heading):
    """Pone en el formulario lo que se ha encontrado; el resto se queda como estaba."""
    state = st.session_state
    for field in ('date', 'volume', 'number', 'url', 'archive', 'library', 'rights'):
        if meta.get(field):
            state[key + field] = meta[field]
    for field in ('title', 'author', 'signature', 'kind'):
        if heading.get(field):
            state[key + field] = heading[field]
    if heading.get('signature') and heading.get('author') == heading['signature']:
        state[key + 'signature'] = ''
    notes = [f'Dedicatoria: {heading["dedication"]}.' if heading.get('dedication') else '', f'Al pie: {heading["written"]}.' if heading.get('written') else '']
    if any(notes) and not state.get(key + 'notes'):
        state[key + 'notes'] = ' '.join(n for n in notes if n)
    if heading.get('author') and heading['author'] in (list(db.members()) or [db.setting('figure')]):
        state[key + 'relation'] = relations(db)[1]
    if meta.get('newspaper'):
        found = db.find_newspaper(meta['newspaper'], meta.get('city', ''))
        state[key + 'paper'] = found['id'] if found else meta['newspaper']
        if not found:
            state[key + 'paper_city'] = meta.get('city', '')
            state[key + 'paper_country'] = meta['country'] if meta.get('country') in COUNTRIES else ('Otro' if meta.get('country') else None)


def new_page(db):
    st.title('Añadir un texto')
    key = f"new{st.session_state.get('new_count', 0)}_"
    with st.container(border=True):
        reference = st.text_area('Referencia o enlace de la biblioteca digital', key=key + 'reference', height=80,
                                 placeholder='La Vanguardia : diario filipino independiente: Año XXIII Número 113 - 11 Junio 1932   https://prensahistorica.mcu.es/…',
                                 help='Pega el título del ejemplar, el enlace o ambas cosas. Con un enlace de la Biblioteca Virtual de Prensa Histórica se consulta su ficha.')
        pasted = st.text_area('Texto, si ya lo tienes copiado (opcional)', key=key + 'pasted', height=130, placeholder='Con su título y su firma, si los lleva.')
        files = upload_box(key + 'files')
        if st.button('Rellenar la ficha con estos datos', icon=':material/auto_fix_high:', disabled=not (reference.strip() or pasted.strip())):
            meta, note = look_up(reference) if reference.strip() else ({}, None)
            heading = read_heading(pasted, db.known_authors())
            st.session_state[key + 'meta'], st.session_state[key + 'note'] = meta, note
            fill_form(db, key, meta, heading)
            st.rerun()
        if st.session_state.get(key + 'note'):
            st.warning(st.session_state[key + 'note'])
        elif key + 'meta' in st.session_state:
            st.caption('Ficha rellenada con lo que se ha encontrado. Repásala antes de guardar.')
        strip = st.checkbox('Al guardar, quitar del texto el título y la firma (quedan en la ficha)', True, key=key + 'strip') if pasted.strip() else False
    values = fields(db, {}, key)
    with st.expander('¿Se había publicado antes en otro periódico o revista? (opcional)'):
        earlier = previous_fields(db, key + 'prev_')
    if st.button('Guardar', type='primary'):
        meta = {**parse_reference(reference), **st.session_state.get(key + 'meta', {})}
        untitled = not st.session_state.get(key + 'title', '').strip()
        try:
            before = earlier()
            data = values('[Sin título]' if files or pasted.strip() else '')
        except ValueError as exc:
            st.error(str(exc))
            return
        if data['newspaper_id'] and meta.get('newspaper'):
            use_newspaper(db, meta, data['newspaper_id'])
        id = db.insert('texts', created=now(), reference=meta.get('reference', ''), **data)
        if save_uploads(db, id, files) is None:
            db.delete_text(id)
            return
        if before:
            db.insert('previous', text_id=id, **before())
        if pasted.strip():
            found = read_heading(pasted, db.known_authors())
            # Si has corregido el título propuesto, el texto se guarda entero.
            same = strip and not untitled and (not found.get('title') or found['title'] == data['title'])
            body = found['rest'] if same else pasted
            if same and found['rest'] != pasted.strip():
                db.insert('versions', text_id=id, body=pasted.strip(), origin='texto pegado, completo', created=now())
            with st.spinner('Buscando nombres…'):
                db.save_body(id, body, 'por revisar')
        st.session_state['new_count'] = st.session_state.get('new_count', 0) + 1
        open_text(id)


def form_key(id):
    return f"edit_{id}_{st.session_state.get('reload_' + id, 0)}_"


def forget_form(id):
    """La ficha ha cambiado por otra vía: el formulario se vuelve a cargar con los datos nuevos."""
    st.session_state['reload_' + id] = st.session_state.get('reload_' + id, 0) + 1


def complete_from_reference(db, t):
    with st.expander('Completar con una referencia o un enlace'):
        reference = st.text_area('Referencia, enlace o texto de la ficha', key='ref_' + t['id'], height=80)
        st.caption('Solo se rellenan los campos que están vacíos.')
        if st.button('Completar', key='refgo_' + t['id'], disabled=not reference.strip()):
            meta, note = look_up(reference)
            changes = {k: meta[k] for k in ('date', 'volume', 'number', 'url', 'archive', 'library', 'rights', 'reference') if meta.get(k) and not t[k]}
            if meta.get('newspaper'):
                match = not t['newspaper_id'] or fold(t['newspaper']) == fold(meta['newspaper'])
                if match:
                    changes['newspaper_id'] = use_newspaper(db, meta, t['newspaper_id'])
            if changes:
                db.update('texts', t['id'], **changes, updated=now())
                forget_form(t['id'])
            st.session_state['refnote_' + t['id']] = note or ('Ficha completada.' if changes else 'No había nada nuevo que añadir.')
            st.rerun()
        if 'refnote_' + t['id'] in st.session_state:
            st.info(st.session_state['refnote_' + t['id']])


def heading_box(db, t, body, draft):
    """Tras transcribir, propone el título y la firma que aparecen en el texto."""
    if 'headed_' + t['id'] in st.session_state or not body.strip():
        return
    known = db.known_authors()
    found = read_heading(body, known)
    news = {k: found[k] for k in ('title', 'author') if found.get(k) and (not t[k] or (k == 'title' and t[k] == '[Sin título]'))}
    if not news:
        return
    with st.container(border=True):
        st.write('**Datos encontrados en el texto**')
        for k, label in (('title', 'Título'), ('author', 'Autoría')):
            if k in news:
                st.write(f'{label}: {plain(news[k])}')
        strip = st.checkbox('Quitarlos del texto al pasarlos a la ficha', True, key='hstrip_' + t['id'])
        a, b = st.columns(2)
        if a.button('Pasar a la ficha', type='primary', key='huse_' + t['id'], width='stretch'):
            if 'author' in news and found['signature'] != found['author'] and not t['signature']:
                news['signature'] = found['signature']
            if 'author' in news and not t['relation'] and news['author'] in (list(db.members()) or [db.setting('figure')]):
                news['relation'] = relations(db)[1]
            db.update('texts', t['id'], **news, updated=now())
            forget_form(t['id'])
            if strip:
                st.session_state['pending_' + t['id']] = found['rest']
            flash('Datos pasados a la ficha.')
            st.rerun()
        if b.button('No, gracias', key='hno_' + t['id'], width='stretch'):
            st.session_state['headed_' + t['id']] = True
            st.rerun()


def detail_page(db):
    texts = db.texts()
    if not texts:
        st.title('Ficha abierta')
        st.info('Todavía no hay textos guardados.')
        return
    ids = [t['id'] for t in texts]
    wanted = st.session_state.get('open')
    if wanted not in ids:
        st.title('Ficha abierta')
        labels = {t['id']: label_of(t) for t in texts}
        chosen = st.selectbox('Elige un texto', ids, None, format_func=labels.get, placeholder='Escribe parte del título')
        if chosen:
            open_text(chosen)
        return
    t = texts[ids.index(wanted)]
    st.title(plain(t['title']))
    st.caption(' · '.join(([author_line(db, t['author'])] if t['author'] else []) + [plain(x) for x in [t['newspaper'], t['date'], t['number'] and f"n.º {t['number']}", t['page'] and f"p. {t['page']}", t['status']] if x]))
    where = ' · '.join(plain(x) for x in [t['archive'], t['library']] if x)
    if where:
        st.caption('Dónde está: ' + where)
    if t['url'] or t['newspaper_url']:
        with st.container(horizontal=True):
            if t['url']:
                st.link_button('Ver el ejemplar', t['url'], icon=':material/open_in_new:')
            if t['newspaper_url']:
                st.link_button('Ver el periódico', t['newspaper_url'], icon=':material/newspaper:')
    a, b, c = st.tabs(['Imagen y transcripción', 'Datos de la ficha', 'Temas y nombres'])
    with a:
        transcription(db, t)
    with b:
        complete_from_reference(db, t)
        values = fields(db, t, form_key(t['id']))
        if st.button('Guardar ficha', type='primary'):
            try:
                data = values()
            except ValueError as exc:
                st.error(str(exc))
            else:
                db.update('texts', t['id'], **data)
                flash('Ficha guardada.')
                st.rerun()
        known = {x['author'] for x in texts} | {*composer_list(texts)}
        for name in dict.fromkeys([*signers(t['author'] or '', known), *composers_of(t)]):
            if is_person(name):
                wikidata_box(db, name)
        previous_box(db, t)
        copies = [x for x in next(g for g in editions(texts).values() if t['id'] in {y['id'] for y in g}) if x['id'] != t['id']]
        if copies:
            st.write('**Otras ediciones de este texto**')
            if st.button('Ver todas las ediciones juntas', key='all_' + t['id'], type='primary'):
                open_work(t['id'])
            for x in copies:
                if st.button(label_of(x), key='copy_' + x['id']):
                    open_text(x['id'])
        with st.expander('Borrar este texto'):
            st.write('Se borran la ficha, sus imágenes y su transcripción. No se puede deshacer.')
            if st.checkbox('Sí, quiero borrarlo', key='sure_' + t['id']) and st.button('Borrar', key='delete_' + t['id']):
                db.delete_text(t['id'])
                st.session_state.pop('open')
                flash('Texto borrado.')
                st.switch_page(PAGES['textos'])
    with c:
        analysis(db, t)


def transcription(db, t):
    id, draft = t['id'], 'draft_' + t['id']
    images = db.rows('SELECT * FROM images WHERE text_id=? ORDER BY position, name', id)
    pending = st.session_state.pop('pending_' + id, None)
    if pending is not None:
        st.session_state[draft] = pending
    elif draft not in st.session_state:
        st.session_state[draft] = t['body']
    left, right = st.columns([6, 5], gap='large')
    with left:
        image = image_panel(db, t, images)
    with right:
        text_panel(db, t, images, image, draft)


def image_panel(db, t, images):
    id = t['id']
    current, count, adding = 'img_' + id, 'up_count_' + id, 'adding_' + id
    ids = [im['id'] for im in images]
    if st.session_state.get(current) not in ids:
        st.session_state.pop(current, None)

    def uploader():
        files = upload_box(f'up_{id}_{st.session_state.get(count, 0)}')
        if files and st.button('Guardar imágenes', type='primary', key='upsave_' + id):
            if save_uploads(db, id, files) is not None:
                st.session_state[count] = st.session_state.get(count, 0) + 1
                fresh = [r['id'] for r in db.rows('SELECT id FROM images WHERE text_id=? ORDER BY position, name', id) if r['id'] not in ids]
                if fresh:
                    st.session_state['goto_' + id] = fresh[0]
                st.session_state[adding] = False
                st.rerun()

    if not images:
        uploader()
        return None
    if 'goto_' + id in st.session_state:
        st.session_state[current] = st.session_state.pop('goto_' + id)

    with st.container(horizontal=True, vertical_alignment='bottom'):
        chosen = st.segmented_control(f"{len(images)} {'imagen' if len(images) == 1 else 'imágenes'} en este texto", ids, default=None if current in st.session_state else ids[0],
                                      format_func=lambda i: f'Imagen {ids.index(i) + 1}', key=current, required=True) or ids[0]
        if st.button('Añadir otra imagen', icon=':material/add_photo_alternate:', key='add_' + id):
            st.session_state[adding] = not st.session_state.get(adding, False)
            st.rerun()
    if st.session_state.get(adding):
        with st.container(border=True):
            uploader()
    im = images[ids.index(chosen)]
    if len(images) > 1:
        marked = [f"imagen {n}: {len(json.loads(x['zones'])) or 'entera'}" for n, x in enumerate(images, 1)]
        st.caption(f"{plain(im['name'])}. Marca las zonas de cada imagen por separado: se guardan solas. Zonas que se leerán: {' · '.join(marked)}.")
    edit, path = json.loads(im['edit']), str(db.root / im['path'])
    if not Path(path).is_file():
        st.error(f"Falta el archivo de esta imagen: {im['path']}. Recupéralo de una copia de seguridad. La ficha y la transcripción están bien.")
        return None

    def store_edit(keep_zones=False, **changes):
        new = {k: v for k, v in {**edit, **changes}.items() if v}
        db.update('images', chosen, edit=json.dumps(new), **({} if keep_zones else {'zones': '[]'}))
        st.rerun()

    tools = st.container(horizontal=True, vertical_alignment='center')
    # Cambiar la clave apaga el interruptor al terminar.
    turns_key = 'straight_count_' + chosen
    straighten = tools.toggle('Enderezar foto', key=f"straight_{chosen}_{st.session_state.get(turns_key, 0)}", help='Para fotos hechas en ángulo: marca las cuatro esquinas de la hoja.')
    if tools.button('Girar 90°', icon=':material/rotate_right:', key='turn_' + chosen):
        store_edit(turns=(edit.get('turns', 0) + 1) % 4, corners=None, angle=0)
    clean = tools.toggle('Quitar sombras', bool(edit.get('clean')), key='clean_' + chosen, help='Aclara el papel y reparte la luz. Se activa sola si la foto tiene sombras.')
    if clean != bool(edit.get('clean')):
        store_edit(True, clean=clean)
    if straighten:
        base = edited(path, json.dumps({'turns': edit.get('turns', 0)}))
        value = viewer(base, 'corners', f"corners_{chosen}_{edit.get('turns', 0)}", corners=edit.get('corners') or find_page(base))
        a, b = st.columns(2)
        if a.button('Aplicar', type='primary', key='apply_' + chosen, width='stretch'):
            st.session_state[turns_key] = st.session_state.get(turns_key, 0) + 1
            store_edit(corners=(value or {}).get('corners') or edit.get('corners') or find_page(base))
        if edit.get('corners') and b.button('Volver a la foto original', key='unapply_' + chosen, width='stretch'):
            st.session_state[turns_key] = st.session_state.get(turns_key, 0) + 1
            store_edit(corners=None)
        return None
    signature = json.dumps({k: v for k, v in edit.items() if k != 'clean'}, sort_keys=True)
    rgb = edited(path, json.dumps(edit, sort_keys=True))
    # Las zonas iniciales se fijan al abrir la imagen; después manda lo que se dibuja.
    key = 'zones_' + chosen + hashlib.md5(signature.encode()).hexdigest()[:6] + str(bool(edit.get('clean')))
    value = viewer(rgb, 'zones', key, zones=json.loads(im['zones']))
    if value and value.get('zones') is not None and value['zones'] != json.loads(im['zones']):
        db.update('images', chosen, zones=json.dumps(value['zones']))
        im['zones'] = json.dumps(value['zones'])
    order = st.session_state.get('order_' + chosen)
    if order:
        with st.expander('Ver en qué orden se ha leído'):
            st.image(order)
    if len(images) > 1:
        place = ids.index(chosen)

        def move(step):
            order = ids[:place] + ids[place + 1:]
            order.insert(place + step, chosen)
            for n, i in enumerate(order, 1):
                db.update('images', i, position=n)
            st.rerun()
        with st.container(horizontal=True):
            if st.button('Leer antes', icon=':material/arrow_back:', disabled=place == 0, key='before_' + chosen):
                move(-1)
            if st.button('Leer después', icon=':material/arrow_forward:', disabled=place == len(ids) - 1, key='after_' + chosen):
                move(1)
            if place < len(ids) - 1 and st.button(f'Ir a la imagen {place + 2}', type='primary', key='next_' + chosen):
                st.session_state['goto_' + id] = ids[place + 1]
                st.rerun()
    with st.expander('Más opciones de la imagen'):
        with st.form('fine_' + chosen):
            angle = st.number_input('Inclinación (grados)', -15., 15., float(edit.get('angle', 0)), .5)
            if st.form_submit_button('Guardar'):
                store_edit(angle == edit.get('angle', 0), angle=angle)
        st.download_button('Descargar el original', Path(path).read_bytes(), Path(path).name, key='dl_' + chosen)
        if st.checkbox('Quiero borrar esta imagen', key='rmsure_' + chosen) and st.button('Borrar imagen', key='rm_' + chosen):
            db.delete_image(chosen)
            st.rerun()
    return im


def text_panel(db, t, images, image, draft):
    id = t['id']
    current = st.session_state[draft]
    if images:
        with st.container(border=True):
            keep = st.radio('Forma del texto', ['verso', 'prosa'], 0 if t['kind'] in VERSE else 1, horizontal=True, key='form_' + id,
                            format_func={'verso': 'Verso: respetar las líneas', 'prosa': 'Prosa: rehacer los párrafos'}.get) == 'verso'
            accents = st.checkbox('Corregir tildes y palabras pegadas', True, key='acc_' + id, help='Compara cada palabra con un diccionario que incluye todas las formas verbales y, si hay varias posibles (hablo, habló), decide por el contexto.')
            modern = st.checkbox('Modernizar también las tildes de época (fué, dió, á)', False, key='mod_' + id, disabled=not accents)
            add = st.radio('El texto que ya hay', ['sustituir', 'añadir'], horizontal=True, key='mode_' + id,
                           format_func={'sustituir': 'Sustituirlo', 'añadir': 'Añadir al final'}.get) == 'añadir' if current.strip() else False
            a, b = st.columns(2)
            run = [image] if a.button('Solo esta imagen' if len(images) > 1 else 'Transcribir', type='secondary' if len(images) > 1 else 'primary', disabled=image is None, key='ocr_' + id, width='stretch') else []
            if len(images) > 1 and b.button(f'Transcribir las {len(images)} imágenes', type='primary', key='ocrall_' + id, width='stretch', disabled=image is None):
                run = images
            if run:
                run_ocr(db, t, run, keep, accents, modern, current if add else '')
    report = st.session_state.get('report_' + id)
    if report and report.get('small'):
        st.warning('La letra es muy pequeña en ' + ', '.join(plain(n) for n in report['small']) + ', y la lectura tendrá muchas erratas. '
                   'Amplía la página en la biblioteca digital antes de capturarla, o descarga la imagen o el PDF y súbelo aquí.')
    if report and report['changes']:
        with st.expander(f"{len(report['changes'])} {'corrección hecha' if len(report['changes']) == 1 else 'correcciones distintas hechas'} en tildes y espacios"):
            st.write(' · '.join(plain(c) for c in report['changes']))
    heading_box(db, t, current, draft)
    body = st.text_area('Transcripción', key=draft, height=520, placeholder='Pulsa Transcribir, o escribe o pega aquí el texto.')
    reviewed = st.checkbox('Ya lo he comparado con la imagen: marcar como revisado', t['status'] == 'revisado', key=f"rev_{id}_{t['status']}")
    if st.button('Guardar transcripción', type='primary', key='save_' + id):
        with st.spinner('Guardando y buscando nombres…'):
            db.save_body(id, body, 'revisado' if reviewed else 'por revisar')
        flash('Transcripción guardada.')
        st.rerun()
    if body.strip() != t['body']:
        st.caption('Hay cambios sin guardar.')
    accent_help(t, body, draft)
    doubts = unknown_words(body)
    if doubts:
        st.write('**Palabras que conviene comprobar**')
        st.caption('No constan en el diccionario: suelen ser erratas de lectura, aunque también pueden ser voces poco comunes.')
        st.write(' · '.join(plain(w) for w in doubts[:80]))
    if report and report.get('doubtful'):
        with st.expander(f"{len(report['doubtful'])} líneas leídas con poca seguridad"):
            for line in report['doubtful']:
                st.text(line)
    versions = db.rows('SELECT * FROM versions WHERE text_id=? ORDER BY created DESC, rowid DESC', id)
    if versions:
        with st.expander('Versiones anteriores y lecturas automáticas'):
            labels = {v['id']: v['created'][:16].replace('T', ' ') + ' (UTC) · ' + v['origin'] + (f" ({describe(v['detail'])})" if describe(v['detail']) else '') for v in versions}
            v = st.selectbox('Versión', list(labels), format_func=labels.get, key='ver_' + id)
            old = next(x for x in versions if x['id'] == v)['body']
            st.text(old)
            if st.button('Recuperar en el cuadro de texto', key='recover_' + id):
                st.session_state['pending_' + id] = old
                st.rerun()


def polish(text, modern=False):
    text, spaces = split_glued(text)
    text, accents = correct(text, modern=modern)
    return text, summary(spaces) + summary(accents)


def accent_help(t, body, draft):
    """Corrección a petición y palabras cuya tilde depende del sentido."""
    id = t['id']
    if not body.strip():
        return
    if st.button('Corregir tildes en este texto', icon=':material/spellcheck:', key='fixacc_' + id, help='Para textos pegados o escritos a mano. No se guarda hasta que pulses Guardar.'):
        text, changes = polish(body, st.session_state.get('mod_' + id, False))
        st.session_state['pending_' + id] = text
        st.session_state['report_' + id] = {**(st.session_state.get('report_' + id) or {'doubtful': []}), 'changes': changes}
        flash(f'{len(changes)} correcciones.' if changes else 'No había nada que corregir.')
        st.rerun()
    doubts = doubtful(body)
    if not doubts:
        return
    with st.expander(f"{len(doubts)} {'tilde depende' if len(doubts) == 1 else 'tildes dependen'} del sentido: compruébalas"):
        st.caption('Las dos formas existen y el contexto no basta para estar seguro. Marca las que haya que cambiar.')
        picked = [i for i, d in enumerate(doubts[:60]) if st.checkbox(f"…{plain(d['antes'][-28:])}**{plain(d['palabra'])}**{plain(d['después'][:24])}… → **{plain(d['otra'])}**",
                                                                      key=f"doubt_{id}_{d['antes'][-28:]}_{d['palabra']}_{d['después'][:24]}")]
        if picked and st.button('Cambiar las marcadas', type='primary', key='dofix_' + id):
            text = body
            for i in sorted(picked, key=lambda i: -doubts[i]['inicio']):
                d = doubts[i]
                text = text[:d['inicio']] + d['otra'] + text[d['inicio'] + len(d['palabra']):]
            st.session_state['pending_' + id] = text
            st.rerun()


def run_ocr(db, t, images, keep, accents, modern, before):
    doubtful, raw, engine, small = [], [], '', []
    try:
        with st.spinner('Leyendo… suele tardar unos segundos por imagen.'):
            for im in images:
                fresh = db.one('SELECT * FROM images WHERE id=?', im['id'])
                rgb = edited(str(db.root / im['path']), json.dumps(json.loads(fresh['edit']), sort_keys=True))
                result = transcribe(rgb, json.loads(fresh['zones']), keep)
                engine = result['engine']
                raw.append(result['text'])
                doubtful += result['doubtful']
                if 0 < result['height'] < SMALL:
                    small.append(im['name'])
                if result['frames']:
                    st.session_state['order_' + im['id']] = jpeg(draw_order(rgb, result['frames']))
    except Exception as exc:
        st.error(f'No se pudo leer la imagen: {exc}')
        return
    text = '\n\n'.join(x for x in raw if x)
    if not text:
        st.warning('No se ha encontrado texto. Prueba a marcar la zona o a girar la imagen.')
        return
    db.insert('versions', text_id=t['id'], body=text, origin='lectura automática', detail=reading(engine, accents, [db.one('SELECT * FROM images WHERE id=?', i['id']) for i in images]), created=now())
    changes = []
    if accents:
        text, changes = polish(text, modern)
    st.session_state.pop('headed_' + t['id'], None)
    st.session_state['report_' + t['id']] = {'changes': changes, 'doubtful': doubtful, 'small': small}
    st.session_state['pending_' + t['id']] = (before.rstrip() + '\n\n' + text) if before.strip() else text
    st.rerun()


def analysis(db, t):
    if not t['body']:
        st.info('Guarda antes la transcripción.')
        return
    a, b = st.columns(2, gap='large')
    with a:
        st.subheader('Temas')
        themes = db.rows('SELECT * FROM themes ORDER BY label')
        labels = {x['id']: x['label'] for x in themes}
        measured = [m for m in measure_themes(t['body'], themes) if m['veces']]
        current = db.themes_of(t['id'])
        suggested = [m for m in measured if m['theme_id'] not in current and m['veces'] >= 3 and m['distintas'] >= 2]
        state = 'themes_' + t['id']
        if state not in st.session_state:
            st.session_state[state] = current

        def accept():
            st.session_state[state] = st.session_state[state] + [m['theme_id'] for m in suggested if m['theme_id'] not in st.session_state[state]]
        if suggested:
            st.write('Sugeridos por las palabras del texto: ' + ', '.join(f"**{plain(m['tema'])}**" for m in suggested))
            st.button('Añadir los sugeridos', on_click=accept)
        chosen = st.multiselect('Temas de este texto', list(labels), format_func=labels.get, key=state, placeholder='Elige uno o varios')
        if set(chosen) != set(current) and st.button('Guardar temas', type='primary'):
            db.set_themes(t['id'], chosen)
            flash('Temas guardados.')
            st.rerun()
        descriptors(db, t, state)
        table([{'Tema': m['tema'], 'Apariciones': m['veces'], 'Por 1.000 palabras': m['por_mil'], 'Palabras encontradas': m['palabras']} for m in measured], 'temas_del_texto')
    with b:
        st.subheader('Nombres')
        entities = db.entities({t['id']})
        st.markdown(' '.join(f'<span style="background:{TINTS[k]};padding:1px 8px;border-radius:9px;color:#23342f">{v}</span>' for k, v in LABELS.items()), unsafe_allow_html=True)
        out, last = [], 0
        for e in entities:
            if e['start'] < last or t['body'][e['start']:e['end']] == '':
                continue
            out.append(html.escape(t['body'][last:e['start']]))
            out.append(f'<mark title="{html.escape(e["name"], quote=True)}" style="background:{TINTS[e["label"]]};color:#23342f;border-radius:3px;padding:0 2px">{html.escape(t["body"][e["start"]:e["end"]])}</mark>')
            last = e['end']
        out.append(html.escape(t['body'][last:]))
        with st.container(height=430):
            st.html('<div style="white-space:pre-wrap;line-height:1.6">' + ''.join(out) + '</div>')
        st.caption('Para unir variantes, cambiar el tipo o descartar un nombre, ve a «Personas, lugares y más».')


@st.cache_data(max_entries=300, show_spinner='Comparando con el tesauro…')
def text_suggestions(title, body):
    # Con un solo texto, solo se proponen descriptores cuyo nombre o sinónimo aparece entero en él.
    return [s for s in suggest(keywords(title, body), 60) if s['full']][:8]


def descriptors(db, t, state):
    """Añade un descriptor del tesauro como tema de este texto."""
    with st.container(border=True):
        st.write('**Añadir un tema del tesauro de la UNESCO**')
        uri = concept_input('uri_' + t['id'], text_suggestions(t['title'], t['body']), label='Descriptor (los primeros son sugerencias)')

        def add():
            theme = db.one('SELECT id FROM themes WHERE uri=?', uri) or db.one('SELECT id FROM themes WHERE label=?', get(uri)['es'])
            id = theme['id'] if theme else db.insert('themes', label=get(uri)['es'], keywords=default_keywords(uri), uri=uri)
            db.add_theme(t['id'], id)
            if id not in st.session_state[state]:
                st.session_state[state] = st.session_state[state] + [id]
            flash('Tema añadido.')
        if uri:
            st.button('Añadir a este texto', type='primary', on_click=add, key='adduri_' + t['id'])
        st.caption('Las sugerencias salen de las palabras del texto: orientan, pero no lo entienden. ' + ATTRIBUTION)
