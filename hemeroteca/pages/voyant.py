import io
import json
import zipfile
from datetime import date

import streamlit as st

from .. import voyant, wikidata
from .common import *


def protected(db, texts):
    """Autorías cuya obra podría seguir protegida en España, según las fechas de Wikidata."""
    known = db.authors()
    return sorted({t['author'] for t in texts if t['author'] and wikidata.protected_until(known.get(t['author'], {}).get('death', ''))})


def zipped(docs):
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for name, body in docs:
            z.writestr(name, body)
    return out.getvalue()


def page(db):
    st.title('Voyant Tools')
    st.write('Envía tus transcripciones a [Voyant Tools](https://voyant-tools.org) y ábrelas allí: nubes de palabras, tendencias, contextos, correlaciones y temas. '
             'Elige qué textos se envían y cómo se agrupan.')
    texts = with_text(filters(db, 'voyant', single=True))
    by = st.radio('Cómo se agrupan', list(voyant.GROUPS), format_func=voyant.GROUPS.get, key='voyant_by',
                  help='Voyant compara documentos entre sí. Con un documento por periódico o por autora, sus gráficos comparan periódicos o autoras; con uno por texto, siguen el orden cronológico.')
    docs = voyant.documents(texts, by)
    if not docs:
        st.info('No hay transcripciones en esta selección.')
        return
    with st.expander(f"Ver {'el documento' if len(docs) == 1 else f'los {len(docs)} documentos'} que se envían"):
        table([{'Documento': n.removesuffix('.txt'), 'Palabras': len(b.split())} for n, b in docs], 'voyant_docs')
    own = db.setting('voyant_server')
    server = own or voyant.SERVER
    if own:
        st.caption(f'Se envían a tu servidor: {plain(own)}')
        agreed = True
    else:
        names = protected(db, texts)
        st.info('**Los textos salen de tu ordenador.** Se copian en el servidor público de Voyant, y quien tenga la dirección del corpus puede leerlos.'
                + (f" Por la fecha de fallecimiento, la obra de {plain(', '.join(names))} podría seguir protegida en España." if names else ''))
        agreed = st.checkbox('De acuerdo, enviar estos textos', key='voyant_ok')
    if st.button('Enviar a Voyant', type='primary', icon=':material/upload:', disabled=not agreed):
        try:
            with st.spinner('Enviando los textos…'):
                url = voyant.send(docs, server)
        except Exception:
            st.error('No se ha podido crear el corpus. Comprueba la conexión e inténtalo de nuevo, o descarga el ZIP y súbelo a mano en Voyant.')
        else:
            sent = json.loads(db.setting('voyant_corpora', '[]'))
            sent.insert(0, {'url': url, 'fecha': date.today().isoformat(), 'documentos': len(docs), 'textos': len(texts), 'grupo': voyant.GROUPS[by]})
            db.set_setting('voyant_corpora', json.dumps(sent[:30], ensure_ascii=False))
            st.session_state['voyant_last'] = url
    if 'voyant_last' in st.session_state:
        st.success('Corpus creado.')
        st.link_button('Abrir en Voyant', st.session_state['voyant_last'], type='primary', icon=':material/open_in_new:')
    st.download_button('Descargar los documentos (ZIP)', zipped(docs), 'corpus-voyant.zip', 'application/zip', help='Para subirlos a mano en Voyant o usarlos en otro programa.')
    sent = json.loads(db.setting('voyant_corpora', '[]'))
    if sent:
        st.subheader('Corpus enviados')
        st.caption('Son copias del día en que se enviaron: si corriges o añades textos, envíalos de nuevo.')
        table([{'Fecha': s['fecha'], 'Textos': s['textos'], 'Documentos': s['documentos'], 'Agrupación': s['grupo'], 'Enlace': s['url']} for s in sent], 'voyant_enviados',
              column_config={'Enlace': st.column_config.LinkColumn(display_text='Abrir')})
    with st.expander('Usar Voyant en este ordenador'):
        st.write('Si tienes instalado VoyantServer, ábrelo y escribe aquí su dirección. Los textos no salen entonces de tu ordenador. Déjalo vacío para volver al servidor público.')
        address = st.text_input('Dirección', own, placeholder='http://127.0.0.1:8888')
        if st.button('Guardar la dirección'):
            try:
                db.set_setting('voyant_server', voyant.clean_server(address) if address.strip() else '')
            except ValueError as exc:
                st.error(str(exc))
            else:
                st.rerun()
