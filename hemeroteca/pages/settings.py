from pathlib import Path

import streamlit as st

from .. import tables
from ..credits import LOGOS, logo, save_logo
from ..language import fold
from ..transfer import backup, import_gresel, restore
from .common import *


GROUP_27 = '''Rafael Alberti = Alberti
Vicente Aleixandre = Aleixandre
Dámaso Alonso
Manuel Altolaguirre = Altolaguirre
José Bergamín = Bergamín
Luis Cernuda = Cernuda
Rosa Chacel
Ernestina de Champourcín = Ernestina de Champourcin, Champourcín
Carmen Conde
Gerardo Diego
Juan José Domenchina = Domenchina
Federico García Lorca = García Lorca
Jorge Guillén
Concha Méndez = Concha Méndez Cuesta
Emilio Prados
Pedro Salinas
Josefina de la Torre
María Teresa León
María Zambrano'''


def project_fields(db):
    name = st.text_input('Nombre del proyecto', db.setting('project'), placeholder='La generación del 27 en la prensa filipina')
    figure = st.text_input('Figura o grupo central (opcional)', db.setting('figure'), placeholder='la generación del 27, o Mercedes Pinto',
                           help='Cada ficha podrá decir si el texto es de esa persona o grupo, sobre ellos o solo los menciona.')
    members = st.text_area('Si es un grupo, quiénes lo forman (opcional)', db.setting('members'), height=200 if db.setting('members') else 100,
                           placeholder='Federico García Lorca = García Lorca\nRafael Alberti = Alberti',
                           help='Una persona por línea. Tras el signo = puedes poner otras formas del nombre, separadas por comas. Se buscan siempre en los textos y sirven para reconocer las firmas. '
                                'Si escribes «la generación del 27» y dejas esto vacío, se carga una lista inicial.')
    return name.strip(), figure.strip(), members.strip()


def save_project(db, name, figure, members):
    if '27' in figure and 'generacion' in fold(figure) and not members:
        members = GROUP_27
        flash('He cargado una lista inicial de autores y autoras del 27. Puedes cambiarla en «Copias y ajustes».')
    old, before = db.setting('figure'), db.setting('members')
    if old and figure and old != figure:
        for a, b in zip(relation_labels(old), relation_labels(figure)):
            db.run('UPDATE texts SET relation=? WHERE relation=?', b, a)
    db.set_setting('figure', figure)
    db.set_setting('members', members)
    db.set_setting('project', name)
    if (figure, members) != (old, before) and db.one("SELECT id FROM texts WHERE body!='' LIMIT 1"):
        with st.spinner('Buscando esos nombres en los textos guardados…'):
            db.refresh_all()


def welcome(db):
    st.title('Hemerógrafa')
    st.write('Un catálogo de artículos y poemas de prensa que vive en este ordenador. Ponle nombre para empezar; se puede cambiar después.')
    with st.form('welcome'):
        name, figure, members = project_fields(db)
        if st.form_submit_button('Empezar', type='primary'):
            if name:
                save_project(db, name, figure, members)
                st.rerun()
            st.error('Escribe un nombre para el proyecto.')
    restore_box(db)


def restore_box(db):
    with st.expander('Tengo una copia de seguridad'):
        file = st.file_uploader('Copia (.zip)', ['zip'], key='restore')
        if file and st.button('Restaurar la copia'):
            try:
                restore(db, file.getvalue())
            except Exception as exc:
                st.error(f'No se pudo restaurar: {exc}')
            else:
                flash('Copia restaurada.')
                st.rerun()


def page(db):
    st.title('Copias y ajustes')
    st.subheader('Copia de seguridad')
    st.write('Reúne fichas, transcripciones e imágenes en un solo archivo. Guárdalo fuera de este ordenador de vez en cuando.')
    if st.button('Preparar copia'):
        with st.spinner('Reuniendo los archivos…'):
            try:
                st.session_state['backup'] = backup(db)
            except ValueError as exc:
                st.error(str(exc))
    if 'backup' in st.session_state:
        st.download_button('Descargar copia', st.session_state['backup'], 'copia-hemeroteca.zip', type='primary')
    if not db.one('SELECT id FROM texts LIMIT 1'):
        restore_box(db)
    st.subheader('Proyecto')
    with st.form('project'):
        name, figure, members = project_fields(db)
        if st.form_submit_button('Guardar'):
            if not name:
                st.error('Escribe un nombre para el proyecto.')
            else:
                save_project(db, name, figure, members)
                st.session_state.setdefault('flash', 'Proyecto guardado.')
                st.rerun()
    st.subheader('Importar fichas desde una tabla')
    st.write('Admite un CSV con las mismas columnas que la hoja «Textos» que exporta la aplicación. Solo es obligatoria «Título». Las imágenes no se importan, y las fichas que ya existen no se modifican.')
    st.download_button('Descargar una tabla vacía (CSV)', csv_bytes([dict.fromkeys(tables.KNOWN, '')]).split(b'\n')[0] + b'\n', 'fichas.csv', 'text/csv')
    file = st.file_uploader('Tabla (.csv)', ['csv'], key='table')
    if file:
        rows = tables.read(file.getvalue())
        problems = tables.check(rows)
        for p in problems[:15]:
            st.error(p)
        if len(problems) > 15:
            st.caption(f'Y {len(problems) - 15} problemas más.')
        if not problems and st.button(f"Importar {len(rows)} {'ficha' if len(rows) == 1 else 'fichas'}", type='primary'):
            with st.spinner('Importando y buscando nombres…'):
                added, skipped = tables.load(db, rows)
            st.success(f'{added} fichas añadidas.' + (f' {skipped} ya estaban.' if skipped else ''))
    st.subheader('Traer poemas de GRESEL')
    st.write('Copia las publicaciones de un catálogo GRESEL con sus imágenes y transcripciones. El catálogo de GRESEL solo se lee. La métrica, los libros, las partituras y las fichas biográficas no se traen.')
    folder = st.text_input('Carpeta de datos de GRESEL', str(Path.home() / 'GRESEL-datos'))
    if st.button('Importar'):
        try:
            with st.spinner('Importando…'):
                n = import_gresel(db, folder)
            st.success(f'{n} textos importados.' if n else 'No había textos nuevos que importar.')
        except Exception as exc:
            st.error(f'No se pudo importar: {exc}')
    st.subheader('Logos')
    st.write('Aparecen en el menú y en los créditos. Usa preferentemente un PNG con fondo transparente.')
    columns = st.columns(3)
    for i, (key, label) in enumerate(LOGOS.items()):
        with columns[i % 3]:
            path = logo(db.root, key)
            if path:
                st.image(path, width=110)
            file = st.file_uploader(('Cambiar' if path else 'Añadir') + f' el logo de {label}', ['png', 'jpg', 'jpeg', 'webp'], key=f"logo_{key}_{st.session_state.get('logo_n', 0)}")
            if file:
                try:
                    save_logo(db.root, key, file.getvalue())
                except Exception:
                    st.error('No es una imagen que se pueda abrir.')
                else:
                    st.session_state['logo_n'] = st.session_state.get('logo_n', 0) + 1
                    flash(f'Logo de {label} guardado.')
                    st.rerun()
    st.subheader('Nombres')
    st.write('Vuelve a buscar personas, lugares e instituciones en todas las transcripciones, por ejemplo después de añadir periódicos. Tus correcciones se conservan.')
    if st.button('Volver a detectar los nombres'):
        n = db.refresh_all(progress=st.progress(0.).progress)
        st.success(f'{n} textos repasados.')
