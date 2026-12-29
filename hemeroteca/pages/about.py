from importlib.metadata import PackageNotFoundError, version

import streamlit as st

from pathlib import Path

from .. import __version__
from ..credits import AUTHOR, CITATION, FUNDING, logos_html
from ..db import VERSION
from ..language import LABELS
from ..thesaurus import ATTRIBUTION, edition
from .common import *

TABLES = {
    'newspapers': ('Periódicos y revistas', {
        'id': 'Identificador interno', 'name': 'Nombre', 'city': 'Ciudad', 'country': 'País', 'lat': 'Latitud, para el mapa', 'lon': 'Longitud, para el mapa', 'notes': 'Notas',
        'subtitle': 'Subtítulo de la cabecera', 'url': 'Enlace a la ficha del periódico en la biblioteca digital'}),
    'texts': ('Una fila por texto publicado: artículo, poema, entrevista…', {
        'id': 'Identificador interno', 'kind': 'Tipo de texto', 'title': 'Título', 'author': 'Autoría normalizada', 'signature': 'Firma tal como aparece impresa',
        'newspaper_id': 'Periódico en que se publicó', 'date': 'Fecha: AAAA, AAAA-MM o AAAA-MM-DD', 'number': 'Número del ejemplar', 'page': 'Página', 'section': 'Sección o suplemento',
        'relation': 'Relación con la figura o el grupo central: de, sobre o menciona', 'url': 'Enlace al ejemplar', 'archive': 'Biblioteca digital donde se consulta', 'notes': 'Notas',
        'reprint_of': 'Otro registro del mismo texto, si es una reproducción', 'body': 'Transcripción vigente', 'status': 'Sin transcribir, por revisar o revisado', 'created': 'Fecha de alta',
        'updated': 'Último cambio', 'volume': 'Año del periódico (XXIII)', 'library': 'Archivo que conserva el ejemplar y signatura', 'rights': 'Derechos de la copia digital',
        'reference': 'Referencia original pegada', 'genre': 'Género musical de las canciones; si hay varios, separados por punto y coma', 'origin': 'Si la letra de la canción es original en español, traducción o letra nueva para una música anterior; vacío, sin determinar', 'composer': 'Compositor de la música; si hay varios, separados por punto y coma', 'score': '«sí» cuando esa publicación trae la partitura', 'open_text': '1 si el texto completo se puede publicar en la web'}),
    'previous': ('Publicaciones anteriores del mismo texto en otros periódicos o revistas', {
        'id': 'Identificador interno', 'text_id': 'Texto de la ficha', 'newspaper_id': 'Periódico o revista donde se publicó antes', 'date': 'Fecha, completa o parcial', 'title': 'Título, si era distinto',
        'url': 'Enlace', 'notes': 'Cómo se sabe, u otras notas'}),
    'images': ('Imágenes de cada texto, en su orden de lectura', {
        'id': 'Identificador interno', 'text_id': 'Texto al que pertenece', 'path': 'Archivo original dentro de la carpeta «imagenes»', 'sha256': 'Huella digital: detecta duplicados y cambios',
        'name': 'Nombre con que se subió', 'position': 'Orden de lectura', 'edit': 'Ajustes de giro, perspectiva y luz (JSON); el original no se toca', 'zones': 'Zonas marcadas, en su orden (JSON, de 0 a 1)'}),
    'versions': ('Historial: lecturas automáticas y textos anteriores', {
        'id': 'Identificador interno', 'text_id': 'Texto al que pertenece', 'body': 'Texto completo de esa versión', 'origin': 'Lectura automática, versión anterior o texto pegado', 'detail': 'Motor y versión, versión de la aplicación, imágenes, zonas y ajustes usados (JSON)',
        'created': 'Fecha'}),
    'themes': ('Temas y sus palabras clave', {'id': 'Identificador interno', 'label': 'Nombre', 'keywords': 'Palabras clave; * abarca las terminaciones',
        'uri': 'Descriptor del tesauro de la UNESCO: su dirección permanente'}),
    'authors': ('Autorías y compositores consultados en Wikidata', {
        'id': 'Identificador interno', 'name': 'Nombre, igual que en la autoría de las fichas', 'qid': 'Identificador de Wikidata; vacío si se buscó y no estaba', 'label': 'Nombre en Wikidata',
        'description': 'Descripción en Wikidata', 'birth': 'Nacimiento, con la precisión conocida', 'death': 'Fallecimiento', 'viaf': 'Identificador VIAF', 'bne': 'Identificador de la Biblioteca Nacional de España',
        'wikipedia': 'Artículo en la Wikipedia en español', 'checked': 'Fecha de la consulta'}),
    'leads': ('Apariciones de una autora localizadas en hemerotecas, tengan o no ficha', {
        'id': 'Identificador interno', 'author': 'Autora buscada', 'newspaper_id': 'Periódico', 'date': 'Fecha', 'volume': 'Año del periódico', 'number': 'Número', 'page': 'Página', 'url': 'Enlace a la página',
        'snippet': 'Fragmento de la lectura automática', 'kind': 'Qué es: texto firmado, mención, homónima…', 'notes': 'Notas', 'text_id': 'Ficha del texto, si la tiene', 'created': 'Fecha de alta'}),
    'text_themes': ('Temas asignados a mano a cada texto', {'text_id': 'Texto', 'theme_id': 'Tema'}),
    'mentions': ('Nombres propios detectados, con su posición en el texto', {
        'id': 'Identificador interno', 'text_id': 'Texto', 'surface': 'Forma que aparece en el texto', 'label': 'Tipo: PER, LOC, ORG o MISC', 'start': 'Posición inicial', 'end': 'Posición final'}),
    'entity_rules': ('Correcciones de nombres, válidas para todo el catálogo', {
        'variant': 'Forma detectada, sin tildes ni mayúsculas', 'target': 'Nombre con que se guarda', 'label': 'Tipo corregido', 'ignored': '1 si se ha descartado'}),
    'settings': ('Ajustes del proyecto', {'id': 'Nombre del ajuste', 'value': 'Valor'}),
}

# Método, acierto (NMI) con todos los textos, con 60, coherencia NPMI y variedad de palabras.
TOPIC_TESTS = [('NMF, el que se usa', 0.49, 0.47, 0.28, 0.94), ('LDA', 0.45, 0.39, 0.12, 0.88), ('LDA con textos divididos', 0.42, 0.40, 0.13, 0.86),
               ('Vectores de palabras y c-TF-IDF', 0.41, 0.43, 0.12, 0.79)]

FLOW = '''digraph { rankdir=LR; bgcolor="transparent"; node [shape=box, style="rounded,filled", fillcolor="#f2f6f5", color="#0d8878", fontname="Helvetica", fontsize=12, fontcolor="#23342f", margin="0.15,0.1"]; edge [color="#5c6c67", arrowsize=0.7];
a [label="Imagen\\noriginal"]; b [label="Giro, perspectiva\\ny sombras"]; c [label="Zonas\\nmarcadas"]; d [label="Separación\\nde columnas"]; e [label="Lectura\\nde líneas"]; f [label="Orden y\\npárrafos"]; g [label="Tildes y\\nespacios"]; h [label="Revisión\\npersonal", fillcolor="#0d8878", fontcolor="white"];
a -> b -> c -> d -> e -> f -> g -> h; }'''


def installed(name):
    try:
        return version(name)
    except PackageNotFoundError:
        return ''


def page(db):
    st.title('Cómo funciona')
    a, b, c, d, f, e = st.tabs(['Transcripción', 'Tildes', 'Nombres y temas', 'Base de datos', 'Construcción', 'Créditos'])
    with a:
        reading()
    with b:
        accents()
    with c:
        analysis()
    with d:
        database(db)
    with f:
        st.markdown((Path(__file__).resolve().parents[2] / 'docs' / 'CONSTRUCCION.md').read_text(encoding='utf-8').split('\n', 1)[1])
    with e:
        credits(db)


def reading():
    st.write('Todo el proceso ocurre en este ordenador. Las imágenes no se envían a ningún servicio.')
    st.graphviz_chart(FLOW, width='stretch')
    st.markdown(f'''
**1. Preparar la imagen.** El archivo original se guarda intacto. Los ajustes se aplican sobre una copia: giro, corrección de perspectiva con cuatro esquinas (OpenCV) y eliminación de sombras, que divide la imagen por el tono estimado del papel.

**2. Zonas.** Cada zona marcada se lee por separado, en el orden en que se dibujó. Sin zonas, se lee la imagen entera. Si hay varias imágenes, se leen una detrás de otra.

**3. Separar las columnas.** Se buscan pasillos verticales casi sin tinta, con varias líneas de texto a cada lado, y filetes impresos. Se admiten pasillos inclinados o algo curvados. Después se ensanchan en la copia para que el lector no una líneas de columnas distintas.

**4. Leer.** RapidOCR {installed('rapidocr')} localiza cada línea y la convierte en texto con redes neuronales PP-OCR, que se instalan con el programa. Las páginas grandes se leen por franjas y la letra pequeña se amplía antes. Si entre dos líneas queda un hueco con tinta, se vuelve a leer.

**5. Ordenar.** Los titulares que cruzan la página separan bloques; dentro de cada bloque, las columnas van de izquierda a derecha. En verso se conserva cada línea. En prosa se rehacen los párrafos por la sangría y el final de línea, y se unen las palabras cortadas con guion.

**6. Corregir tildes y espacios.** Se explica en la pestaña «Tildes». La lectura previa a la corrección se conserva en *Versiones anteriores*.

**7. Revisar.** Se señalan las palabras que no están en el diccionario, las líneas leídas con poca seguridad y las imágenes con letra demasiado pequeña. La revisión final es siempre de una persona.
''')
    st.info('**Límites.** Con letra de menos de unos 10 píxeles de alto la lectura es poco fiable: conviene descargar la imagen o el PDF en lugar de hacer una captura. No está pensado para manuscritos.')


def accents():
    st.markdown('''
Cada palabra se compara, sin tener en cuenta sus tildes, con un **diccionario de unas 660.000 formas** del español: el de LibreOffice, desplegado con todas las conjugaciones, plurales y femeninos.

- **Solo existe una forma:** se usa esa. *tambien → también*, *éscuela → escuela*.
- **Existen varias:** *hablo / habló*, *esta / está*, *mas / más*. Decide un modelo estadístico que mira las dos palabras anteriores, las dos siguientes, la terminación y si la frase pregunta o exclama. Se entrenó con prensa actual y con novelas de Leopoldo Alas, Emilia Pardo Bazán y Benito Pérez Galdós.
- **Verbos con pronombres y superlativos:** se aplican las reglas generales. *sonriendoles → sonriéndoles*, *pobrisimas → pobrísimas*.
- **Nombres propios:** hay una lista de los más comunes (*Garcia → García*); los demás solo cambian si la forma con tilde es claramente la usual.

**Qué no se toca.** *Solo / sólo* y los demostrativos (*este / éste*) quedan como estén impresos. Las tildes de época (*fué, dió, á*) se respetan, salvo que marques «Modernizar».

**Palabras pegadas.** Si una palabra no existe pero se puede partir en dos que sí, se separa (*Tenianuna → Tenían una*).
''')
    st.write('**Cuánto acierta**')
    table([{'Prueba': 'Prensa española no usada en el entrenamiento, sin ninguna tilde', 'Palabras': 25770, 'Palabras bien': '98,9 %'},
           {'Prueba': '«Los pazos de Ulloa», reservada para la prueba, sin ninguna tilde', 'Palabras': 83836, 'Palabras bien': '98,8 %'},
           {'Prueba': 'Una página de La Vanguardia (Manila, 1932) leída por la aplicación y corregida a mano', 'Palabras': 1245, 'Palabras bien': '99,3 %'}], 'tildes_aciertos')
    st.caption('En las dos primeras, parte de los fallos son sólo/solo y éste/este, que son optativos. Las tildes que dependen del sentido se muestran bajo cada transcripción para comprobarlas.')


def analysis():
    st.markdown(f'''
**Nombres propios.** Al guardar una transcripción se buscan, en este orden:

1. Los nombres que ya conoce el catálogo: la figura o las personas del grupo central, los periódicos y los corregidos o añadidos a mano.
2. Personas precedidas de tratamiento: *la señora Pinto*, *don José Pérez*.
3. El resto, con spaCy {installed('spacy')} y su modelo `es_core_news_md`, que distingue {', '.join(v.lower() for v in LABELS.values())}.

Lo que propone el modelo se revisa después con el texto entero a la vista: se separan los nombres pegados por rayas o signos, se descartan las palabras corrientes con mayúscula, se consulta una lista de lugares, nombres de pila y apellidos de la época, y cada nombre recibe un solo tipo en cada texto. Un nombre desconocido que *dice*, *pregunta* o *quiere* algo se toma por persona.

Comparado con una lista hecha a mano sobre diez textos no usados para ajustar las reglas, el acierto (F1) pasó del 75 % al 97 %. En otros corpus será menor. Las correcciones se aplican a todo el catálogo, pero no lo reentrenan. Dos personas con el mismo nombre cuentan como una.

**Temas, por palabras clave.** Se cuentan las palabras de cada tema y se dividen entre el total: *apariciones por cada 1.000 palabras*. Mide presencia de vocabulario, no opinión ni sentido. Los temas asignados a mano se cuentan aparte.

**Temas por periódico y autora.** Los temas se ordenan por su presencia en cada grupo. Las palabras características se obtienen comparando los lemas de cada grupo con los de los demás, con la razón de probabilidades ponderada de Monroe, Colaresi y Quinn (2008), que resta peso a las diferencias debidas a pocos datos.

**Gephi.** La red se guarda en formato GEXF con una disposición inicial por fuerzas. Gephi Lite es una web, pero lee el archivo desde este ordenador: la aplicación solo se lo deja leer a esa página. Los tipos de red y sus límites se explican en «Redes».

**CoNLL-U.** Es el formato habitual para textos anotados: una palabra por línea con lema, categoría, rasgos y sintaxis. No detecta nada por sí mismo; guarda lo que propone spaCy. Los nombres propios van en la última columna (`NER=B-PER`, `Nombre=…`), con las correcciones del catálogo. Las contracciones *del* y *al* no se desdoblan.

**Voyant Tools.** Solo se envían las transcripciones que eliges, y solo al pulsar «Enviar a Voyant». Quedan en el servidor de Voyant, accesibles con la dirección del corpus. También se puede usar un VoyantServer instalado en el propio ordenador.

**Temas, por descubrimiento (*topic modeling*).** Cada texto se reduce a los lemas de sus nombres, adjetivos y verbos, sin los verbos vacíos (*ser, hacer, decir*…). Hay dos métodos:

- **NMF** sobre TF-IDF (scikit-learn {installed('scikit-learn')}): da más peso a las palabras características y las agrupa.
- **LDA** (tomotopy {installed('tomotopy')}): el modelo probabilístico habitual en humanidades digitales, con muestreo de Gibbs, como MALLET.

El número de temas se propone probando varios y midiendo si las palabras de cada tema aparecen juntas (*coherencia NPMI*) y si los temas se repiten al quitar un 20 % de los textos (*estabilidad*). Con la misma selección, el resultado es siempre igual. Un texto puede pertenecer a varios temas: se muestran aquellos en los que un tema ocupa al menos el 30 %.

**Tesauro de la UNESCO.** El programa incluye sus 4.500 descriptores (edición {edition()}), así que funciona sin conexión. Las sugerencias suman dos indicios: que las palabras del tema o del texto coincidan con el nombre o los sinónimos de un descriptor, y que tengan un significado cercano según los vectores de spaCy. En las sugerencias no entran países ni grupos de lenguas, que sí están en la lista completa. Para un solo texto, solo se sugieren descriptores cuyo nombre o sinónimo aparece entero entre sus palabras características. Es un tesauro actual y general: a veces el término más próximo no es el que usaba la época.

**Autorías en Wikidata.** Solo se consulta cuando pulsas «Buscar», y solo se envía el nombre. Se descarta lo que no son personas y tú confirmas cuál es, porque hay homónimos. Se guardan el identificador, las fechas y los enlaces a la BNE, VIAF y Wikipedia. El plazo de derechos se calcula con la ley española a partir de la fecha de muerte y es orientativo.

**Propuestas para Wikidata y datos enlazados.** De las personas que no están en Wikidata se prepara una descripción con sus referencias; no se envía nada. El buscador publicable describe el catálogo en JSON-LD con schema.org, sin transcripciones.

**Datos de la biblioteca digital.** La referencia pegada se analiza en este ordenador. Solo se consulta la Biblioteca Virtual de Prensa Histórica cuando pides rellenar una ficha con un enlace suyo.

**Título y firma.** Se proponen por su posición y su forma: mayúsculas, línea aislada, «Por…» o un nombre al final. La firma se relaciona con una autoría conocida solo si hay una única posible.
''')
    st.write('**Comparación de métodos de búsqueda de temas**')
    table([{'Método': m, 'Acierto con todos': x, 'Acierto con 60 textos': y, 'Coherencia': z, 'Variedad': v} for m, x, y, z, v in TOPIC_TESTS], 'comparacion_temas')
    st.caption('Prueba con 995 fragmentos de cinco fuentes conocidas. Acierto: cuánto coinciden los temas con la fuente real (0 a 1). Coherencia: NPMI de 15 temas en 400 noticias. Variedad: proporción de palabras que no se repiten entre temas. '
               'En todas, más es mejor. Son textos actuales y novelas, no prensa histórica: orientan, no garantizan.')


def schema(db):
    """Estructura real del archivo de datos, no una copia escrita aparte."""
    out = {}
    for name in TABLES:
        links = {r['from']: r['table'] for r in db.rows(f'PRAGMA foreign_key_list({name})')}
        out[name] = [{'campo': r['name'], 'tipo': r['type'], 'clave': bool(r['pk']), 'enlaza': links.get(r['name'], '')} for r in db.rows(f'PRAGMA table_info({name})')]
    return out


def diagram(tables):
    lines = ['digraph { rankdir=LR; bgcolor="transparent"; nodesep=0.2; ranksep=0.8; node [shape=plain, fontname="Helvetica", fontsize=9, fontcolor="#23342f"]; edge [color="#0d8878", arrowsize=0.7];']
    for name, columns in tables.items():
        cells = ''.join(f'<TR><TD ALIGN="LEFT" PORT="{c["campo"]}">{"<B>" if c["clave"] else ""}{c["campo"]}{"</B>" if c["clave"] else ""}{" →" if c["enlaza"] else ""}</TD></TR>' for c in columns)
        lines.append(f'{name} [label=<<TABLE BORDER="1" CELLBORDER="0" CELLSPACING="0" CELLPADDING="2" COLOR="#9db3ad" BGCOLOR="white"><TR><TD BGCOLOR="#0d8878"><FONT COLOR="white"><B>{name}</B></FONT></TD></TR>{cells}</TABLE>>];')
        lines += [f'{name}:{c["campo"]} -> {c["enlaza"]}:id;' for c in columns if c['enlaza']]
    return '\n'.join(lines) + '}'


def database(db):
    st.write(f'Los datos están en un único archivo SQLite, `hemeroteca.sqlite3`, y las imágenes en la carpeta `imagenes`, dentro de `{db.root}`. Se puede abrir con cualquier programa compatible con SQLite. '
             f'Versión del esquema: {VERSION}.')
    tables = schema(db)
    st.graphviz_chart(diagram(tables), width='content')
    st.caption('En negrita, la clave de cada tabla. Las flechas unen cada campo con la tabla a la que se refiere.')
    for name, columns in tables.items():
        about, fields = TABLES[name]
        count = db.one(f'SELECT count(*) AS n FROM {name}')['n']
        with st.expander(f'{name}: {about} · {count} {"fila" if count == 1 else "filas"}'):
            st.dataframe([{'Campo': c['campo'], 'Tipo': c['tipo'], 'Qué guarda': fields.get(c['campo'], ''), 'Enlaza con': c['enlaza']} for c in columns], hide_index=True, width='stretch', key='schema_' + name)
    sql = '\n\n'.join(r['sql'] + ';' for r in db.rows("SELECT sql FROM sqlite_master WHERE sql IS NOT NULL AND name NOT LIKE 'sqlite_%' ORDER BY type DESC, name"))
    st.download_button('Descargar el esquema (SQL)', sql, 'esquema-hemeroteca.sql', 'text/plain')


def credits(db):
    st.html(logos_html(db.root, (('linhd', 200), ('gresel', 170), ('inhdie', 100), ('uned', 70), ('ministerio', 300))))
    st.subheader(AUTHOR)
    st.write('Laboratorio de Innovación en Humanidades Digitales (LINHD) · Proyecto GRESEL-UNED · Grupo de Investigación en Humanidades Digitales (INHDIE) · Universidad Nacional de Educación a Distancia (UNED)')
    st.write(FUNDING + '.')
    st.write('Programación asistida con Claude, de Anthropic.')
    st.markdown('Hemerógrafa se inspira en [hesiOX](https://hesiox.es/), sistema de gestión hemerográfica creado por David García Pascual, y adapta su enfoque a las necesidades de GRESEL-UNED. Para estudiar cómo circula un texto entre periódicos, permite cotejar la firma impresa con la autoría normalizada, vincular reimpresiones y preparar redes para Gephi y corpus para Voyant Tools.')
    st.write(f'**Cómo citar:** {CITATION} Versión {__version__}.')
    st.write('Código con licencia GNU GPL 3 o posterior. Los logos pertenecen a sus instituciones y no entran en esa licencia.')
    st.write('**Componentes**')
    parts = [('RapidOCR y modelos PP-OCR', 'rapidocr', 'Lectura de imágenes', 'Apache 2.0'), ('OpenCV', 'opencv-python-headless', 'Tratamiento de imágenes', 'Apache 2.0'),
             ('spaCy', 'spacy', 'Nombres propios y lemas', 'MIT'), ('es_core_news_md', 'es_core_news_md', 'Modelo de español de spaCy', 'GPL 3.0'),
             ('Diccionario es_ES (RLA-ES, LibreOffice)', '', 'Formas del español', 'GPL 3 / LGPL 3 / MPL 1.1'), ('wordfreq', 'wordfreq', 'Frecuencia de palabras', 'Apache 2.0; datos CC BY-SA 4.0'),
             ('AnCora y GSD, Universal Dependencies', '', 'Entrenamiento de las tildes', 'CC BY 4.0 / CC BY-SA 4.0'), ('Europarl', '', 'Entrenamiento de las tildes', 'Uso libre'),
             ('Project Gutenberg', '', 'Novelas para entrenar las tildes', 'Dominio público'),
             ('scikit-learn', 'scikit-learn', 'Agrupación de temas (NMF)', 'BSD'), ('tomotopy', 'tomotopy', 'Agrupación de temas (LDA)', 'MIT'),
             ('Tesauro de la UNESCO', '', 'Descriptores de los temas', 'CC BY-SA 3.0 IGO'), ('Wikidata', '', 'Identificación de autorías', 'CC0'), ('Streamlit', 'streamlit', 'Interfaz', 'Apache 2.0'), ('Plotly', 'plotly', 'Gráficos', 'MIT'), ('Natural Earth', '', 'Contornos del mapa', 'Dominio público')]
    table([{'Componente': n, 'Versión': installed(p) if p else '', 'Para qué': w, 'Licencia': l} for n, p, w, l in parts], 'componentes')
    st.caption(ATTRIBUTION)
