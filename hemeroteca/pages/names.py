from collections import Counter, defaultdict

import streamlit as st

from ..language import LABELS, concordance, fold, similar_names
from .common import *


def page(db):
    st.title('Personas, lugares y más')
    st.caption('Nombres propios detectados automáticamente en las transcripciones. Conviene repasarlos: aquí puedes unir variantes, corregir el tipo o descartar errores.')
    texts = with_text(filters(db, 'names', single=True))
    by_id = {t.get('body_id') or t['id']: t for t in texts}
    add_name(db)
    entities = db.entities(set(by_id))
    if not entities:
        st.info('No hay nombres en esta selección. Aparecen al guardar una transcripción.')
        rules(db)
        return
    kind = st.segmented_control('Mostrar', list(LABELS), default='PER', format_func=LABELS.get, key='names_kind') or 'PER'
    mentions, docs = Counter(), defaultdict(set)
    for e in entities:
        if e['label'] == kind:
            mentions[e['name']] += 1
            docs[e['name']].add(e['text_id'])
    if not mentions:
        st.info('No hay nombres de este tipo en la selección.')
    else:
        ranked = sorted(mentions, key=lambda n: (-len(docs[n]), -mentions[n], n))
        left, right = st.columns(2, gap='large')
        with left:
            st.write('**En cuántos textos aparece cada nombre**')
            bars([(n, len(docs[n])) for n in ranked[:20]], 'textos', 'names_chart')
        with right:
            table([{'Nombre': n, 'Textos': len(docs[n]), 'Menciones': mentions[n]} for n in ranked], 'nombres_' + kind.lower(), height=min(460, 40 + 35 * len(ranked)))
        st.subheader('Ver o corregir un nombre')
        chosen = st.multiselect('Nombres', ranked, key='names_chosen_' + kind, placeholder='Elige uno para verlo, o varios para unirlos')
        if chosen:
            correct(db, chosen, kind, mentions)
            detail(db, chosen, entities, by_id, kind)
    suggestions(db, entities)
    rules(db)


def add_name(db):
    with st.popover('Añadir un nombre que falta'):
        with st.form('add_name', border=False, clear_on_submit=True):
            name = st.text_input('Nombre', help='Se buscará tal cual, sin distinguir tildes, en todos los textos presentes y futuros.')
            label = st.selectbox('Tipo', list(LABELS), format_func=LABELS.get)
            if st.form_submit_button('Buscar en todo el catálogo') and name.strip():
                name = ' '.join(name.split())
                db.entity_rule([name], name, label)
                db.refresh_all(name)
                n = len({e['text_id'] for e in db.entities() if fold(e['name']) == fold(name)})
                flash(f'«{name}»: aparece en {n} {"texto" if n == 1 else "textos"}.' if n else f'«{name}» no aparece por ahora. Se buscará también en los textos nuevos.')
                st.rerun()


def correct(db, chosen, kind, mentions):
    with st.container(border=True):
        a, b = st.columns([2, 1])
        best = max(chosen, key=lambda n: (len(n.split()), mentions[n]))
        target = a.text_input('Nombre con el que se guarda', best, key='target_' + '|'.join(chosen))
        label = b.selectbox('Tipo', list(LABELS), list(LABELS).index(kind), format_func=LABELS.get, key='label_' + '|'.join(chosen))
        a, b = st.columns(2)
        if a.button('Unir en un solo nombre' if len(chosen) > 1 else 'Guardar el cambio', type='primary', width='stretch', disabled=not target.strip()):
            db.entity_rule(chosen, target.strip(), label)
            flash('Nombre actualizado en todo el catálogo.')
            st.rerun()
        if b.button('No es un nombre: descartar', width='stretch'):
            for n in chosen:
                db.entity_rule([n], n, kind, ignored=True)
            flash('Descartado en todo el catálogo.')
            st.rerun()


def detail(db, chosen, entities, by_id, kind):
    here = [e for e in entities if e['name'] in chosen and e['label'] == kind]
    ids = list(dict.fromkeys(e['text_id'] for e in here))
    a, b = st.columns([3, 2], gap='large')
    with a:
        st.write('**Dónde aparece**')
        table([{'Texto': by_id[e['text_id']]['title'], 'Fecha': by_id[e['text_id']]['date'],
                'Contexto': '…' + by_id[e['text_id']]['body'][max(0, e['start'] - 50):e['end'] + 50].replace('\n', ' ') + '…'} for e in here], 'contextos')
        go_to = st.selectbox('Abrir texto', ids, None, format_func=lambda i: label_of(by_id[i]), key='names_open', placeholder='Elige un texto')
        if go_to:
            st.session_state.pop('names_open')
            open_text(by_id[go_to]['id'])
    with b:
        st.write('**Con quién y con qué aparece**')
        together = defaultdict(set)
        for e in entities:
            if e['text_id'] in ids and not (e['name'] in chosen and e['label'] == kind) and e['label'] != 'MISC':
                together[(e['name'], e['label'])].add(e['text_id'])
        table([{'Nombre': n, 'Tipo': LABELS[l], 'Textos en común': len(s)} for (n, l), s in sorted(together.items(), key=lambda x: (-len(x[1]), x[0]))], 'coapariciones')


def suggestions(db, entities):
    hidden = set(db.setting('not_same').split('\n'))
    pairs = [p for p in similar_names(entities) if f'{fold(p[0])}|{fold(p[1])}' not in hidden]
    if not pairs:
        return
    st.subheader('¿Son el mismo nombre?')
    for i, (drop, keep, label, why) in enumerate(pairs[:15]):
        a, b, c = st.columns([4, 1, 1], vertical_alignment='center')
        a.write(f'**{plain(drop)}** y **{plain(keep)}** · {why}')
        if b.button('Unir', key=f'join_{i}_{drop}_{keep}', width='stretch'):
            db.entity_rule([drop], keep, label)
            st.rerun()
        if c.button('Son distintos', key=f'apart_{i}_{drop}_{keep}', width='stretch'):
            db.set_setting('not_same', '\n'.join(sorted(hidden | {f'{fold(drop)}|{fold(keep)}'})))
            st.rerun()


def rules(db):
    saved = db.rows('SELECT * FROM entity_rules ORDER BY ignored, target, variant')
    if saved:
        with st.expander(f'Correcciones guardadas ({len(saved)})'):
            names = {r['variant']: f"{r['variant']} → " + ('descartado' if r['ignored'] else f"{r['target']} ({LABELS[r['label']]})") for r in saved}
            undo = st.multiselect('Deshacer', list(names), format_func=names.get, placeholder='Elige las correcciones que quieras quitar')
            if undo and st.button('Quitar estas correcciones'):
                for v in undo:
                    db.run('DELETE FROM entity_rules WHERE variant=?', v)
                st.rerun()
