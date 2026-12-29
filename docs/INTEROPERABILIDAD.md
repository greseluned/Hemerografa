# Interoperabilidad y principios FAIR4RS

El punto de partida es una ficha por publicación. Una noticia que anuncia la lectura de un poema es una localización. Solo se registra como texto el documento que se ha identificado como tal. Una reproducción en otra cabecera puede tener ficha propia y enlazarse con su antecedente.

## De SQLite a los formatos de intercambio

La versión 1.11.0 usa el esquema 7. En «Cómo funciona» se pueden consultar las tablas y sus campos. En el código, [db.py](../hemeroteca/db.py) contiene las migraciones y [transfer.py](../hemeroteca/transfer.py) las exportaciones.

| Objeto | Clave o relación | Precaución |
|---|---|---|
| Publicación | texts.id y texts.newspaper_id → newspapers.id | Conservar fechas y páginas como texto cuando se importen en una hoja de cálculo |
| Firma y autoridad | texts.signature y texts.author, con identificadores en authors | Un nombre coincidente no demuestra identidad |
| Reproducción | texts.reprint_of → texts.id y previous.text_id | Un antecedente puede carecer de transcripción |
| Canción | texts.genre, origin, composer y score; varios valores separados por punto y coma | El género puede venir del impreso o de un catálogo externo: anótalo en las notas |
| Lectura automática | versions.detail, en JSON | Las lecturas anteriores a la 1.11.0 solo guardan el motor y las imágenes |
| Hallazgo | leads.text_id opcional | Los resultados sin comprobar no equivalen a colaboraciones |
| Facsímil | images.text_id, posición, zonas y SHA-256 | Un archivo puede servir a más de una ficha |
| Anotación | mentions.text_id y text_themes | Corregir OCR y entidades antes de comparar frecuencias |

Los CSV generados por la aplicación usan punto y coma. Los TXT están en UTF-8. El CoNLL-U contiene lemas, etiquetas, dependencias y entidades en MISC. «Al» y «del» no se desdoblan. Los identificadores de Wikidata y las URI de la UNESCO facilitan el cruce entre proyectos. Un nombre libre sin identificador requiere revisión.

## Importar y exportar tablas

En **Copias y ajustes** se importan fichas desde un CSV con las columnas de la hoja «Textos». La importación comprueba toda la tabla antes de añadir nada y no modifica las fichas existentes. Conserva identificadores, relaciones de reimpresión y transcripciones. No recupera imágenes, temas, correcciones de nombres ni enlaces con Wikidata: para eso está la copia de seguridad.

## TEI

**Preparar TEI** crea un `teiCorpus` con un documento por texto transcrito. El encabezado recoge autoría y compositor, con su identificador de Wikidata si lo tienen, la publicación de origen, el enlace al ejemplar, el estado de la transcripción, los descriptores de la UNESCO y el historial de versiones. El verso se marca con `lg` y `l`; la prosa, con `p`. No se marcan los nombres propios, las columnas ni los saltos de línea del original.

## JSON-LD y Wikidata

El buscador publicable lleva el catálogo descrito con schema.org, sin transcripciones: `MusicComposition` para las canciones, `CreativeWork` para lo demás y `Person` con `sameAs`. En **Autorías**, las propuestas para Wikidata se preparan en el formato de QuickStatements y solo se envían si alguien las ejecuta allí con su usuario.

## Gephi y Gephi Lite

Selecciona el corpus en **Redes**. Guarda el GEXF junto a los CSV de nodos y enlaces. Si Gephi está instalado, puedes abrirlo desde la aplicación. Para Gephi Lite, deja abierta Hemerógrafa mientras la página lee el grafo mediante el servidor local. Si el navegador bloquea la conexión local, importa el GEXF manualmente.

| Red | Sentido del enlace | Lectura |
|---|---|---|
| Circulación | Cabecera anterior → cabecera que reproduce | Solo relaciones documentadas |
| Autorías | Autoría → cabecera | Bipartita, con nodos de distinta naturaleza |
| Personas | Sin dirección | Dos personas mencionadas en el mismo texto, sin inferir trato personal |

El peso cuenta fichas distintas que justifican el enlace. En la red de personas se excluyen las formas reconocidas de la firma y la autoría de esa ficha. Una repetición dentro del mismo texto no incrementa el peso. El dibujo inicial es una disposición visual. Las distancias no son una medida histórica. Comprueba en Gephi la dirección y el atributo Weight antes de calcular grados ponderados.

**Ejemplo reproducible.** Dos textos distintos de la misma autora en una cabecera generan dos nodos y un enlace de peso 2 en la red de autorías. Si una sola ficha nombra a dos personas ajenas a la firma, la red de personas une ese par con peso 1. Véanse [las pruebas](../tests/test_gephi.py).

## Voyant Tools

Filtra las fichas en **Voyant Tools**, escoge la agrupación y revisa la lista de documentos. Sin transcripción la ficha queda fuera. Por texto, los nombres incorporan la fecha, la autoría y el título cuando están disponibles. Por grupo, las transcripciones se concatenan con saltos de párrafo. Al agrupar por cabecera, una coincidencia en dos artículos del mismo diario pertenece a un único documento en Voyant.

Para comparar cabeceras de tamaños distintos, usa frecuencias relativas y revisa los contextos. Guarda el ZIP, los filtros, la agrupación y la lista de palabras vacías. Enviar al servidor público transmite los textos y los nombres de archivo. Quien tenga la dirección del corpus podrá consultarlos. Para fondos restringidos configura VoyantServer local en los ajustes o trabaja con el ZIP sin enviarlo. El indicador de publicación del buscador HTML no sustituye la revisión de la selección de Voyant.

## Evidencias de alineación con FAIR4RS

| Principio | Evidencias y límites |
|---|---|
| Localizable (F) | CITATION.cff y codemeta.json incluyen título, versión, autoría y ORCID. El DOI 10.5281/zenodo.25694712 reúne todas las versiones archivadas en Zenodo, y cada una tiene además el suyo. Un identificador local de ficha no es un DOI. |
| Accesible (A) | El código se distribuye como archivos convencionales y se ejecuta localmente. La instalación inicial necesita conectividad. Las colecciones tienen permisos independientes. |
| Interoperable (I) | GEXF, TEI, CoNLL-U, JSON-LD, TXT y CSV permiten separar etapas del análisis. Wikidata y UNESCO aportan referencias compartidas. Las exportaciones parciales no restauran todo el proyecto. |
| Reutilizable (R) | Licencia, dependencias, instrucciones, pruebas, corpus de ejemplo, procedencia de cada lectura y documentación del esquema permiten inspeccionar y adaptar el software. Los componentes externos conservan sus condiciones. |

Esta tabla es una autoevaluación documental. Para reproducir un estudio, anota la versión del programa, sistema operativo, modelo lingüístico, fecha del corpus, filtros, estado de revisión y decisiones de normalización. Guarda una copia íntegra en un espacio adecuado a sus derechos. Una copia de seguridad incluye imágenes, versiones antiguas y ajustes privados. Revisa los archivos antes de abrirlos al público.

Referencia metodológica: Barker et al. (2022), [FAIR Principles for Research Software (FAIR4RS Principles), v1.0](https://doi.org/10.15497/RDA00068).
