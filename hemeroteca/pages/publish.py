import streamlit as st
import streamlit.components.v1 as components

from ..publishing import MODES, build_site
from .common import *


def page(db):
    st.title('Publicar en la web')
    st.write('Crea una página de búsqueda con tu corpus: buscador, filtros y fichas. Es un solo archivo, funciona sin servidor y se puede incrustar en otra web. '
             'Tu base de datos sigue en este ordenador; la página es una copia de lo que elijas aquí.')
    texts = filters(db, 'pub')
    if st.checkbox('Solo textos revisados', True):
        texts = [t for t in texts if t['status'] == 'revisado']
    open_count = sum(bool(t['open_text']) for t in texts)
    st.caption(f'Se publicarán {len(texts)} fichas. Marcadas para texto completo: {open_count}.')
    title = st.text_input('Título de la página', db.setting('site_title') or db.setting('project'))
    intro = st.text_area('Presentación', db.setting('site_intro'), height=90)
    mode = st.radio('Qué se publica', list(MODES), 1, format_func=MODES.get)
    st.info('**Derechos de autor.** Que un ejemplar se consulte en una biblioteca digital no significa que el texto se pueda reproducir. En España, la obra de quien falleció antes del 7 de diciembre de 1987 '
            'está protegida hasta 80 años después de su muerte, y 70 en los demás casos. Por eso el texto completo solo sale en las fichas en las que lo marques. Las notas privadas y las imágenes nunca se publican.')
    if mode == 'completo':
        with st.expander('Marcar varias fichas a la vez'):
            labels = {t['id']: label_of(t) for t in texts}
            chosen = st.multiselect('Fichas con texto completo publicable', list(labels), [t['id'] for t in texts if t['open_text']], format_func=labels.get)
            if st.button('Guardar esta selección'):
                for t in texts:
                    db.run('UPDATE texts SET open_text=? WHERE id=?', int(t['id'] in chosen), t['id'])
                st.rerun()
    if not texts:
        st.caption('No hay textos que publicar con esa selección.')
        return
    if st.button('Crear la página', type='primary', disabled=not title.strip()):
        db.set_setting('site_title', title.strip())
        db.set_setting('site_intro', intro.strip())
        st.session_state['site'] = build_site(db, texts, title.strip(), intro.strip(), mode)
    site = st.session_state.get('site')
    if not site:
        return
    st.download_button('Descargar index.html', site, 'index.html', 'text/html', type='primary')
    a, b = st.tabs(['Vista previa', 'Cómo publicarla e incrustarla'])
    with a:
        components.html(site, height=760, scrolling=True)
    with b:
        st.markdown('''
**En GitHub Pages, gratis**

1. Crea un repositorio público en GitHub y sube `index.html`.
2. Ve a *Settings → Pages*, elige la rama `main` y guarda.
3. En unos minutos estará en `https://tu-usuario.github.io/tu-repositorio/`.

También sirve cualquier espacio web: basta con subir el archivo. Para actualizarla, crea la página de nuevo y sustituye el archivo.

**Incrustarla en otra web**

Pega este código donde quieras que aparezca, con tu dirección. En WordPress, usa un bloque «HTML personalizado».
''')
        st.code('<iframe src="https://tu-usuario.github.io/tu-repositorio/" title="Buscador del corpus" width="100%" height="800" style="border:0" loading="lazy"></iframe>', language='html')
        st.caption('Cada búsqueda tiene su propia dirección, así que se puede enlazar o citar.')
