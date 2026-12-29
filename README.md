# Hemerógrafa

**Catálogo, transcripción y análisis de prensa histórica · v1.11.0**

Hemerógrafa es una aplicación independiente de investigación en humanidades digitales. Cada proyecto guarda en su propio catálogo las imágenes, el texto transcrito, la firma impresa, la autoría normalizada y los datos del ejemplar. Puedes comenzar con un catálogo vacío, sin una cuenta de GRESEL ni una base de datos previa.

[Instalación](#instalar) · [Manual](LEEME.md) · [Interoperabilidad y FAIR4RS](docs/INTEROPERABILIDAD.md) · [Desarrollo y pruebas](CONTRIBUTING.md) · [Historial](CHANGELOG.md)

[Software en Zenodo](https://doi.org/10.5281/zenodo.25694712) · [Corpus de 59 textos](https://doi.org/10.5281/zenodo.25694733) · [Repertorio de 206 escritoras](https://doi.org/10.5281/zenodo.25694736)

## Origen y adaptación

Hemerógrafa se inspira en [hesiOX](https://hesiox.es/), sistema de gestión hemerográfica creado por David García Pascual, y adapta su enfoque a las necesidades de GRESEL-UNED. Para estudiar cómo circula un texto entre periódicos, permite cotejar la firma impresa con la autoría normalizada, vincular reimpresiones y preparar redes para Gephi y corpus para Voyant Tools.

## De la página de prensa al análisis

1. Añade un artículo o poema con su referencia y el facsímil. Delimita las columnas en orden de lectura y revisa la transcripción.
2. Separa las menciones de prensa de los textos firmados. Conserva las formas impresas aunque unifiques variantes al enlazar la autoría con Wikidata.
3. En **Redes**, abre en [Gephi](https://gephi.org/) una red de circulación, de autorías o de personas mencionadas juntas. Puedes descargar el GEXF o las dos tablas CSV y analizarlas fuera de la aplicación.
4. En **Voyant Tools**, elige un documento por texto, autoría, cabecera, país o género documental. Examina la selección antes de transmitirla. Puedes usar [Voyant](https://voyant-tools.org/) o una instalación local de VoyantServer.

## Interoperabilidad y reutilización

| Necesidad | Salida o enlace |
|---|---|
| Conservar un proyecto y restaurarlo | ZIP con SQLite, imágenes y manifiesto |
| Cruzar fichas con otros repertorios | CSV, XLSX, Wikidata, BNE y VIAF |
| Estudiar vocabulario, contextos y evolución | TXT, ZIP y envío opcional a Voyant |
| Analizar redes y recuperar sus evidencias | GEXF 1.2 y CSV de nodos y enlaces |
| Procesar anotaciones lingüísticas | CoNLL-U con información adicional en MISC |
| Preparar una edición digital | TEI P5 con fuente, responsables y procedencia |
| Incorporar un inventario existente | Importación de fichas desde CSV |
| Compartir una selección | Buscador HTML con control de publicación del texto completo y JSON-LD de schema.org |

El diseño sigue los [principios FAIR para software de investigación](https://doi.org/10.15497/RDA00068). La guía de interoperabilidad indica qué permite comprobar cada formato, qué información se pierde y qué se debe registrar para repetir el análisis.

![Imagen con zonas marcadas y su transcripción](docs/imagenes/transcripcion.png)

## Qué hace

- **Transcribe** fotos de móvil, escaneos y PDF. Endereza la hoja, quita sombras y separa las columnas.
- **Corrige las tildes** con un diccionario de 660.000 formas y el contexto de la frase.
- **Rellena la ficha** a partir de la referencia o el enlace de la Biblioteca Virtual de Prensa Histórica, y propone título y firma a partir del texto.
- **Detecta** personas, lugares e instituciones, y permite unir variantes y corregir errores.
- **Descubre temas** (NMF y LDA) y los enlaza con el tesauro de la UNESCO. Los mide por año, país, periódico o autoría.
- **Resume los temas principales** de cada periódico y autora, con sus palabras características.
- **Guarda las menciones** localizadas en hemerotecas, aparte de los textos transcritos.
- **Envía el corpus a Voyant Tools** y lo abre allí, por texto, autora o periódico.
- **Agrupa las ediciones** de una misma obra y permite contarla una sola vez.
- **Describe canciones** con su género, compositor y partitura, si el catálogo las tiene.
- **Enlaza las autorías y los compositores con Wikidata**, y con ella a la BNE, VIAF y Wikipedia. De quienes no están, prepara una propuesta con sus referencias.
- **Dibuja redes** de circulación entre periódicos, de autorías y de personas mencionadas, que se abren con un clic en Gephi o Gephi Lite.
- **Exporta en TEI y en CoNLL-U**, con lemas, categorías, sintaxis y nombres propios.
- **Publica** un buscador del corpus en un solo archivo HTML, que se puede incrustar en otra web.
- **Exporta** a Excel, CSV y TXT, e importa fichas desde CSV.

![Página de búsqueda publicable](docs/imagenes/buscador.png)

## Instalar

Hace falta [Python 3.12](https://www.python.org/downloads/) de 64 bits, conexión a Internet durante la instalación y unos 2 GB libres.

**Windows.** Descarga el repositorio (*Code → Download ZIP*), extráelo y haz doble clic en `Instalar.bat`. Después, en `Abrir.bat`.

**Linux y macOS.**

```
sh mac-y-linux/instalar.sh
sh mac-y-linux/abrir.sh
```

Para probarla sin datos propios hay un [corpus de ejemplo](ejemplos/LEEME.md). La guía de uso está en [LEEME.md](LEEME.md). Los detalles técnicos, en [docs/CONSTRUCCION.md](docs/CONSTRUCCION.md) y en la pantalla «Cómo funciona».

## Datos

El catálogo se guarda en `Hemeroteca-datos`, en la carpeta de usuario, fuera de este repositorio. Se puede elegir otra carpeta con la variable `HEMEROTECA_DATOS`.

## Citar

[Rocío Ortuño Casanova](https://orcid.org/0000-0003-2636-8279). (2026). *Hemerógrafa: catálogo y análisis de textos en prensa histórica* (v1.11.0) [software]. LINHD, UNED. https://doi.org/10.5281/zenodo.25694712. Ese DOI reúne todas las versiones; para citar una concreta, usa el que muestra Zenodo. Los datos para gestores bibliográficos están en [CITATION.cff](CITATION.cff).

## Licencia

El código se distribuye con licencia [GNU GPL 3 o posterior](LICENSE). Los datos y componentes de terceros conservan la suya: consulta [LICENCIAS.md](LICENCIAS.md). Los logos pertenecen a sus instituciones y quedan fuera de la licencia del código.

## Financiación

Proyecto PID2023-151280OB-C22 financiado por el Ministerio de Ciencia, Innovación y Universidades del Gobierno de España, la Unión Europea y la Agencia Estatal de Investigación.

<p>
<img src="hemeroteca/logos/ministerio.png" alt="Ministerio de Ciencia, Innovación y Universidades, Unión Europea y Agencia Estatal de Investigación" width="300">
<img src="hemeroteca/logos/linhd.png" alt="LINHD, Laboratorio de Innovación en Humanidades Digitales" width="170">
<img src="hemeroteca/logos/gresel.png" alt="GRESEL" width="140">
<img src="hemeroteca/logos/inhdie.png" alt="Grupo INHDIE" width="80">
</p>
