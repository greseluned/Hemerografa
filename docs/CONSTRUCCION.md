# Construcción

Este documento explica cómo está hecha la aplicación, para que se pueda revisar, reutilizar o ampliar.

### Principios

- **Local.** Los datos y las imágenes no salen del ordenador, salvo las transcripciones que se decida enviar a Voyant Tools. Solo hay dos consultas a Internet, a la Biblioteca Virtual de Prensa Histórica y a Wikidata, y solo cuando se piden.
- **Lo original no se pierde.** Las imágenes se guardan intactas y cada lectura automática se conserva junto a las versiones anteriores del texto.
- **La máquina propone y la persona decide.** Títulos, tildes dudosas, nombres y temas se muestran para revisarlos.
- **Datos abiertos.** SQLite, CSV, Excel, TXT, TEI, CoNLL-U, JSON-LD y GEXF. Nada queda encerrado en el programa.
- **Vocabularios compartidos.** Los temas se enlazan con el tesauro de la UNESCO y las autorías con Wikidata, para que los datos se puedan cruzar con los de otros proyectos.

### Arquitectura

La aplicación está escrita en Python 3.12. La interfaz es Streamlit, que se abre en el navegador pero se ejecuta en el propio ordenador. Los datos van en SQLite, sin capa intermedia.

| Archivo | Qué hace |
|---|---|
| `app.py` | Arranque y menú |
| `hemeroteca/db.py` | Esquema, migraciones, consultas y búsqueda |
| `hemeroteca/images.py` | Archivos, orientación, perspectiva y sombras |
| `hemeroteca/columns.py` | Localización y ensanchado de los pasillos entre columnas |
| `hemeroteca/ocr.py` | Lectura, orden de los bloques y composición de párrafos o versos |
| `hemeroteca/accents.py` | Tildes y palabras pegadas |
| `hemeroteca/language.py` | Nombres propios, medida de temas, frecuencias y concordancias |
| `hemeroteca/topics.py` | Búsqueda automática de temas y elección de su número |
| `hemeroteca/thesaurus.py` | Tesauro de la UNESCO y sugerencia de descriptores |
| `hemeroteca/wikidata.py` | Consulta de autorías |
| `hemeroteca/references.py` | Referencias, fichas de la biblioteca digital, título y firma |
| `hemeroteca/works.py` | Obras y ediciones: agrupa las reimpresiones de un mismo texto |
| `hemeroteca/network.py` | Redes y exportación a Gephi |
| `hemeroteca/linkeddata.py` | Personas, propuestas para Wikidata y JSON-LD |
| `hemeroteca/tei.py` | Exportación en TEI |
| `hemeroteca/tables.py` | Importación de fichas desde CSV |
| `hemeroteca/provenance.py` | Con qué se hizo cada lectura automática |
| `hemeroteca/publishing.py` | Página de búsqueda publicable |
| `hemeroteca/transfer.py` | Excel, corpus TXT, copias de seguridad e importación |
| `hemeroteca/pages/` | Una pantalla por archivo |
| `hemeroteca/visor/` | Visor para marcar zonas y esquinas (HTML y JavaScript) |
| `hemeroteca/datos/` | Diccionario de formas, modelo de tildes y tesauro |
| `herramientas/entrenar_tildes.py` | Reconstruye los datos de acentuación desde sus fuentes |
| `tests/` | Pruebas automáticas |

### Decisiones y motivos

**RapidOCR en lugar de Kraken o Tesseract.** Se instala con `pip`, sin programas aparte, y sus modelos vienen incluidos. En cuatro poemas de prensa filipina con transcripción validada, el error por caracteres fue este (menos es mejor):

| Poema | Kraken | RapidOCR |
|---|---|---|
| Al desayuno | 6,7 % | 3,4 % |
| ¡Bendita seas! | 6,0 % | 3,6 % |
| Flor de mayo | 4,9 % | 5,9 % |
| Canción | 0,1 % | 1,8 % |

La muestra es pequeña y las transcripciones validadas pudieron partir de la lectura de Kraken, lo que lo favorecería.

**Separar las columnas antes de leer.** El detector de líneas junta columnas cuando el pasillo es más estrecho que un espacio entre palabras. Se busca el pasillo por franjas horizontales, con distintas inclinaciones, y se ensancha en una copia. Las coordenadas se deshacen después para dibujar el orden de lectura sobre la imagen original.

**Tildes con diccionario y contexto.** El diccionario resuelve las palabras con una sola forma posible. Las ambiguas las decide una regresión logística sobre las palabras vecinas, que ocupa 400 KB y no necesita tarjeta gráfica. No usa modelos generativos, así que no añade ni reescribe palabras.

**Temas con listas de palabras visibles.** Se puede comprobar por qué un texto puntúa en un tema. El descubrimiento automático es complementario.

**NMF por defecto y LDA como alternativa.** Se compararon con 995 fragmentos de cinco fuentes conocidas y con 400 noticias:

| Método | Acierto (NMI), todos | Acierto, 60 textos | Coherencia (NPMI) | Variedad |
|---|---|---|---|---|
| NMF sobre TF-IDF | 0,49 | 0,47 | 0,28 | 0,94 |
| LDA (Gibbs) | 0,45 | 0,39 | 0,12 | 0,88 |
| LDA con textos divididos | 0,42 | 0,40 | 0,13 | 0,86 |
| Vectores de palabras y c-TF-IDF | 0,41 | 0,43 | 0,12 | 0,79 |

LDA se ofrece porque es el más citado y permite comparar con otros estudios. No se probó BERTopic: necesita PyTorch, que multiplica el tamaño de la instalación. Las pruebas usan textos actuales y novelas, no prensa histórica.

**El tesauro, dentro del programa.** Se incluye una copia reducida de 107 KB, así que las sugerencias no dependen de la conexión. Los temas guardan la dirección del descriptor, no solo su nombre.

**Datos enlazados (`linkeddata.py`).** El buscador publicable incluye una descripción del catálogo en JSON-LD con schema.org: `Dataset`, `MusicComposition` con `lyricist` y `composer`, `CreativeWork` para lo demás y `Person` con `sameAs`. Las propuestas para Wikidata se escriben en el formato V1 de QuickStatements, con la dirección (P854) y la fecha de consulta (P813) en cada dato. No se propone ninguna fecha de actividad, porque una letra puede publicarse mucho después de escribirse.

**Wikidata, con confirmación.** El programa nunca enlaza solo: muestra las personas que coinciden y elige quien cataloga, porque los homónimos son frecuentes.

**Una página publicable sin servidor.** Un solo archivo HTML dura más y cuesta menos de mantener que una base de datos en línea. En el modo por palabras solo contiene el vocabulario de cada texto, en orden alfabético.

### Reproducir los datos de acentuación

```
python herramientas/entrenar_tildes.py trabajo --evaluar
python herramientas/entrenar_tildes.py trabajo
```

La primera orden mide los aciertos con textos reservados; la segunda genera los archivos definitivos.

### Pruebas

```
pip install pytest
python -m pytest
```

Cubren la base de datos y sus migraciones, las columnas, la lectura de imágenes, las tildes, los nombres, los metadatos, las copias de seguridad, las redes y la página publicable. Una de ellas comprueba que cada campo de la base de datos esté explicado en la aplicación.

### Límites conocidos

- La lectura empeora con letra de menos de unos 10 píxeles de alto y no sirve para manuscritos.
- El reconocimiento de nombres está entrenado con español actual. No se ha medido su acierto en prensa histórica.
- Dos personas con el mismo nombre cuentan como una.
- La lectura de fichas en línea solo está preparada para la Biblioteca Virtual de Prensa Histórica. De otras hemerotecas se reconoce el nombre, no la ficha.
- Es una aplicación para una persona: no tiene usuarios ni permisos, y no debe exponerse directamente en Internet.
