# Guía de uso

Catálogo local de artículos y poemas publicados en prensa: guarda las imágenes, las transcribe, reconoce nombres propios y mide temas. Todo se procesa en tu ordenador; solo se conecta a Internet cuando pides consultar una ficha de la biblioteca digital o una autoría en Wikidata, o enviar textos a Voyant Tools.

## Instalar (Windows de 64 bits)

1. Instala [Python 3.12 de 64 bits](https://www.python.org/downloads/windows/) si no lo tienes. Si ya usabas GRESEL, lo tienes.
2. Extrae el ZIP en una carpeta, por ejemplo `Documentos\Hemerógrafa`.
3. Haz doble clic en **Instalar.bat**. Hace falta conexión y cerca de 2 GB libres. Si Windows avisa de que no reconoce el archivo, pulsa «Más información» y «Ejecutar de todas formas».
4. Para usarla, doble clic en **Abrir.bat**. Se abre en el navegador. Para cerrarla, cierra la ventana negra.

La instalación necesita Internet; después funciona sin conexión, salvo las consultas a la biblioteca digital y a Wikidata y los envíos a Voyant.

## Actualizar desde la versión anterior

Descarga una copia desde **Copias y ajustes**. Después extrae el ZIP nuevo sobre la misma carpeta, acepta sustituir los archivos y vuelve a abrir **Instalar.bat**. Tus textos se conservan.

## La portada

**Inicio** resume el catálogo: cuántas obras y ediciones hay, un gráfico con las autorías que más se repiten y otro con los géneros. Cada obra cuenta una vez, aunque se reimprimiera; si tiene varios géneros, cuenta el primero. Las autorías que solo aparecen una vez van juntas en «Otros». Debajo hay cinco imágenes del archivo, que cambian cada día o al pulsar **Ver otras**.

## Trabajar con un texto

1. **Añadir un texto.** Pega la referencia o el enlace de la biblioteca digital, el texto si ya lo tienes copiado, y sube fotos, escaneos, capturas o PDF. Pulsa **Rellenar la ficha con estos datos** y repasa lo que se haya encontrado:
   - De la referencia salen el periódico, la fecha, el año y el número.
   - Con un enlace de la Biblioteca Virtual de Prensa Histórica se consulta su ficha y se añaden la ciudad, el enlace al periódico, el archivo que conserva el ejemplar con su signatura y los derechos. Si la consulta falla, abre la ficha en el navegador, copia todo su texto (Ctrl+A, Ctrl+C) y pégalo debajo del enlace.
   - Del texto salen el título, la firma y la dedicatoria.
   Cuanto más grande sea la letra, mejor se lee. Si haces capturas de pantalla, amplía antes la página; mejor aún, descarga la imagen o el PDF.
2. **Preparar la imagen**, solo si hace falta: *Enderezar foto* corrige una foto hecha en ángulo y *Quitar sombras* iguala la luz.
3. **Marcar el texto.** Si en la página hay otros artículos, arrastra un rectángulo sobre el tuyo. Dentro de cada zona, las columnas se separan y se ordenan solas, también cuando el pasillo es muy estrecho. Si el artículo salta de sitio, dibuja varias zonas: se leen en el orden en que las marcas.
4. **Transcribir.** En *verso* se respetan las líneas y las estrofas; en *prosa* se rehacen los párrafos y se unen las palabras cortadas con guion. *Ver en qué orden se ha leído* muestra el recorrido por las columnas. Si se equivoca, dibuja una zona por columna.
5. **Título y firma.** Si aparecen en la imagen, se proponen para pasarlos a la ficha.
6. **Corregir y guardar.** Debajo del texto aparecen las palabras que no constan en el diccionario. Marca *revisado* cuando lo hayas comparado con la imagen. La lectura automática original y las versiones anteriores se conservan.

### Varias imágenes

Un texto puede tener todas las imágenes que hagan falta. Súbelas a la vez o con **Añadir otra imagen**, elige cada una arriba («Imagen 1», «Imagen 2»…) y marca sus zonas. **Leer antes** y **Leer después** cambian el orden. **Transcribir las N imágenes** las lee todas seguidas.

### Tildes

Cada palabra se compara con un diccionario que incluye todas las formas verbales. Si hay varias posibles (*hablo*, *habló*), decide el contexto. Las que dependen del sentido se listan bajo el texto para cambiarlas con un clic. **Corregir tildes en este texto** sirve también para textos pegados. Las tildes de época (*fué*, *dió*) se conservan salvo que marques **Modernizar**.

## Canciones: género y original o traducción

Si el tipo de la ficha es *canción*, aparecen dos campos. En **Género musical** se eligen uno o varios (tango, vals, kundiman…) o se escribe uno nuevo. **Original o traducción** indica si la letra se escribió en español, si es traducción o versión, o si es una letra nueva para una música anterior. Los dos están en **Filtros** en todas las pantallas, también para buscar las canciones a las que les falta el dato. En **Temas** y en **Voyant Tools** se pueden comparar los grupos, y los datos salen en Excel y en la página publicada.

**Compositor de la música** y **Trae partitura** están en la ficha de cada canción y en los filtros de todas las pantallas. La letra va en «Autoría» y la música en «Compositor»; pueden ser varios. «Con partitura» se refiere a esa publicación: una canción puede salir con música en un número y solo con la letra en otro.

## Obras y ediciones

Un mismo texto puede haberse publicado muchas veces. Cada publicación tiene su ficha, y las fichas de un mismo texto se unen con **Reproduce un texto ya registrado**.

- **Obras y ediciones** muestra una fila por obra, con el número de ediciones, la primera, la última y dónde salió. Al marcar una fila se abre la ficha de la obra: el texto y, una tras otra, todas las ediciones con su imagen, sus datos y sus notas. También se llega desde la ficha de cualquier edición, con **Ver todas las ediciones juntas**. Desde ahí se pueden **unir** obras repetidas o **separar** una edición. Al final se avisa de las obras distintas que comparten título.
- **Dejar fuera las que no llevan firma** aparece bajo los filtros cuando hay fichas con autoría «Sin firma». Al marcarlo salen de las tablas, los recuentos y los gráficos de esa pantalla. No borra nada.
- **Contar una sola vez los textos reimpresos** aparece bajo los filtros. Viene marcado en **Temas**, **Personas, lugares y más**, **Palabras** y **Voyant Tools**, para que las reimpresiones no inflen las cifras. En **Textos** y en **Mapa y fechas** viene sin marcar, porque ahí interesa cada publicación.
- Basta con transcribir una edición. Si filtras por un periódico donde el texto salió sin transcribir, se usa la transcripción de otra edición.
- El Excel lleva una hoja **Obras**.

## Autorías

En **Autorías** están quienes firman los textos y los compositores de las canciones. Las firmas conjuntas («Lily Raquiza y Ramón Estella») se separan si una de las personas también firma sola. Allí, o en los datos de cada ficha, **Buscar en Wikidata** muestra las personas que pueden ser la que buscas, con su descripción y sus fechas. Pulsa **Es esta persona** y su nombre quedará enlazado en todas sus fichas. Si no la encuentra, puedes pegar el identificador (`Q8774916`) o anotar que no está. También aparecen sus fichas en la BNE, VIAF y Wikipedia, y una orientación sobre el plazo de derechos en España.

### Proponer personas a Wikidata

**Preparar para Wikidata** reúne a las personas que has anotado con «No está», con una descripción y sus referencias. La lista completa se descarga en CSV. De las que tienen nombre completo y una referencia en línea, la aplicación escribe además las órdenes para QuickStatements, la herramienta con la que se crean fichas en Wikidata. No envía nada: las revisas y las ejecutas tú con tu usuario. Las atribuciones dudosas y los compositores tomados de un catálogo externo no se usan como referencia.

## Nombres

Al guardar una transcripción se detectan personas, lugares e instituciones. En **Personas, lugares y más** puedes unir variantes («la señora Pinto» y «Mercedes Pinto»), cambiar el tipo o descartar errores. También puedes añadir un nombre que no se haya detectado. Cada corrección vale para todo el catálogo y se puede deshacer. La detección automática falla a veces, sobre todo en verso: repásala antes de citar cifras.

### Estudiar un grupo

En **Copias y ajustes**, la figura central puede ser una persona o un grupo, como «la generación del 27», con la lista de quienes lo forman y otras formas de su nombre (`Federico García Lorca = García Lorca`). Esas personas se buscan siempre en los textos y sirven para reconocer las firmas. Para el 27 se carga una lista inicial que puedes cambiar.

## Temas

- **Medir** cuenta las palabras clave de cada tema por cada 1.000 palabras y las compara por año, país, periódico, autoría o relación. También puede usar los temas que asignas a mano en cada ficha.
- **Por periódico y autora** muestra los temas principales de cada periódico o autora y las palabras que los distinguen de los demás.
- **Descubrir** busca temas sin lista previa (*topic modeling*). Propone cuántos hay y, para cada uno, un descriptor del tesauro de la UNESCO; en el desplegable puedes elegir otro sugerido o abrir la lista completa. Hacen falta 10 textos y conviene tener al menos 50.
- **Mi lista de temas** es el vocabulario que se mide. Cada tema puede llevar un descriptor de la UNESCO. **Usar los nombres del tesauro** pone a cada tema el nombre exacto de su descriptor.
- En cada ficha, **Temas y nombres** sugiere descriptores para ese texto. Funciona desde el primer texto.

Las palabras clave indican presencia de vocabulario, no el sentido del texto. Para afirmaciones finas, usa los temas asignados a mano.

## Menciones

En **Menciones** se guardan las páginas de las hemerotecas donde aparece el nombre de una autora, con su fecha, su enlace y un fragmento, aunque el texto no esté transcrito. Cada una lleva una etiqueta: texto firmado, sobre ella, mención, anuncio de libro, recitado, homónima o por comprobar. No cuentan en los temas, los mapas ni Voyant. Cuando una merezca ficha, **Crear su ficha** pasa los datos a **Textos**. Las homónimas están ocultas mientras no las pidas.

## Voyant Tools

En **Voyant Tools** se envía el corpus, o la parte que filtres, a [Voyant](https://voyant-tools.org) y se abre con un clic, sin subir archivos a mano. Puede ir un documento por texto, por autora, por periódico, por país o por tipo. Los textos se copian en el servidor público de Voyant y quien tenga la dirección puede leerlos. Si instalas VoyantServer en tu ordenador, escribe su dirección en esa misma pantalla y no saldrán de él.

## Datos, copias y varios catálogos

Los datos están en `Hemeroteca-datos`, dentro de tu carpeta de usuario, separados del programa. En **Copias y ajustes** puedes descargar una copia completa. Para llevar el catálogo a otro ordenador, restaura allí esa copia antes de añadir textos.

Cada persona instala su propio programa y tiene su propio catálogo. Para tener dos en un mismo ordenador, abre el segundo desde una ventana de comandos indicando otra carpeta:

    Abrir.bat "D:\Otro catalogo"

Si ya tienes un inventario, en **Copias y ajustes** puedes importarlo desde un CSV con las mismas columnas que exporta la aplicación; allí se descarga una tabla vacía. Para hacer una prueba hay un corpus inventado en la carpeta `ejemplos`.

En **Copias y ajustes** también se pueden traer los poemas de un catálogo GRESEL. El original no se modifica.

## Exportar

Desde **Textos** se exporta la selección filtrada a Excel, o a un corpus de archivos TXT con tablas CSV para AntConc, Voyant y programas similares. **Preparar TEI** crea un XML para edición digital, con la fuente y la procedencia de cada texto. **Preparar CoNLL-U** crea un archivo con una palabra por línea y su lema, categoría, sintaxis y nombre propio.

## Publicaciones anteriores y redes

En **Datos de la ficha** puedes anotar, si lo sabes, en qué otros periódicos o revistas había salido antes el mismo texto. Es opcional y admite varias. En **Redes** se dibuja esa circulación, y también las autorías y las personas que aparecen juntas. **Abrir en Gephi Lite** la abre en el navegador sin subir el archivo a Internet, y **Abrir en Gephi** en el programa, si está instalado. También se puede descargar en GEXF y CSV.

## Buscar y publicar

- **Buscar en tu catálogo.** En **Textos** se busca por palabras o frases en fichas y transcripciones, con filtros. En **Palabras** se ve cada aparición en su contexto. El archivo `hemeroteca.sqlite3` admite además consultas SQL con cualquier programa compatible.
- **Publicar un buscador.** En **Publicar en la web** se crea un archivo `index.html` con buscador y filtros. Se sube a GitHub Pages o a cualquier web, y se puede incrustar. Por defecto permite buscar por palabras sin mostrar los textos; el texto completo solo sale en las fichas en las que marques que se puede publicar. La página lleva también el catálogo en JSON-LD (schema.org), sin transcripciones, con los identificadores de Wikidata, VIAF, BNE y el tesauro de la UNESCO, para que lo lean buscadores y otros programas.

## Créditos

Rocío Ortuño Casanova. LINHD, GRESEL-UNED, Grupo INHDIE, UNED. Proyecto PID2023-151280OB-C22. La licencia y los componentes están en `LICENCIAS.md`, y los detalles técnicos en la pantalla **Cómo funciona**.
