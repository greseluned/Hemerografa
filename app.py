import streamlit as st

from hemeroteca.db import Store, data_dir
from hemeroteca.pages import about, authors, catalog, common, explore, home, leads, names, networks, publish, settings, text, themes, voyant, works

st.set_page_config(page_title='Hemerógrafa', page_icon='📰', layout='wide')


@st.cache_resource
def connect(root):
    return Store(root)


db = connect(data_dir())
common.show_flash()
if not db.setting('project'):
    settings.welcome(db)
    common.footer(db)
    st.stop()


def page(function, title, path, icon):
    return st.Page(lambda: function(db), title=title, url_path=path, icon=icon)


pages = {
    '': [page(home.page, 'Inicio', 'inicio', ':material/home:')],
    'Catálogo': [page(catalog.texts_page, 'Textos', 'textos', ':material/article:'), page(works.page, 'Obras y ediciones', 'obras', ':material/library_books:'), page(text.new_page, 'Añadir un texto', 'nuevo', ':material/add_a_photo:'),
                 page(text.detail_page, 'Ficha abierta', 'ficha', ':material/edit_document:'), page(catalog.papers_page, 'Periódicos', 'periodicos', ':material/newspaper:'),
                 page(authors.page, 'Autorías', 'autorias', ':material/person_search:'),
                 page(leads.page, 'Menciones', 'menciones', ':material/manage_search:')],
    'Analizar': [page(themes.page, 'Temas', 'temas', ':material/category:'), page(names.page, 'Personas, lugares y más', 'nombres', ':material/groups:'),
                 page(explore.words_page, 'Palabras', 'palabras', ':material/text_fields:'), page(explore.maps_page, 'Mapa y fechas', 'mapa', ':material/map:'),
                 page(networks.page, 'Redes', 'redes', ':material/hub:'), page(voyant.page, 'Voyant Tools', 'voyant', ':material/cloud_upload:')],
    'Gestión': [page(publish.page, 'Publicar en la web', 'publicar', ':material/public:'), page(settings.page, 'Copias y ajustes', 'ajustes', ':material/settings:'), page(about.page, 'Cómo funciona', 'como-funciona', ':material/info:')],
}
common.PAGES.update({p.url_path or 'inicio': p for group in pages.values() for p in group})
current = st.navigation(pages, expanded=True)
st.sidebar.markdown(f"**{common.plain(db.setting('project'))}**")
st.sidebar.caption(f'Datos guardados en {db.root}')
current.run()
common.footer(db)
