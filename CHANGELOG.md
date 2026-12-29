# Registro de versiones

## 1.11.0 · 29 de diciembre de 2026

Primera versión publicada desde la 1.4.0. Reúne los cambios de las versiones intermedias. Los catálogos anteriores se actualizan solos al esquema 7; después ya no se abren con la 1.4.0, así que conviene descargar antes una copia de seguridad.

### Nuevo

- **Portada** con las cifras del proyecto y dos gráficos de tarta, de autorías y de géneros.
- **Obras y ediciones.** Reúne en una ficha todas las publicaciones de un mismo texto y permite contarlo una sola vez.
- **Canciones.** Género musical, original o traducción, compositor y partitura, con sus filtros. Solo aparecen si el catálogo tiene canciones. Cada proyecto añade sus propios géneros.
- **Autorías sin firma** que se pueden dejar fuera de los recuentos.
- **Wikidata.** Enlaza también a los compositores, separa las firmas conjuntas y prepara propuestas con referencias, en formato QuickStatements, para quien no tiene ficha.
- **Datos enlazados.** El buscador publicable describe el catálogo en JSON-LD con schema.org.
- **TEI.** Exporta los textos transcritos en un XML con su fuente y su procedencia.
- **Importar fichas desde CSV**, con las mismas columnas que se exportan.
- **Procedencia.** Cada lectura automática guarda el motor, la versión de la aplicación, las zonas y los ajustes de imagen.
- **Corpus de ejemplo** con textos inventados y licencia CC0.
- Pruebas automáticas en GitHub, en Linux y Windows.

### Cambios

- La cita usa el DOI que reúne todas las versiones. El de cada versión está en Zenodo.
- La lista inicial de géneros es general; los propios de cada corpus se añaden al escribirlos.

## 1.4.0 · 26 de diciembre de 2026

Versión de referencia de esta distribución. Incluye catálogo SQLite con esquema 5, seguimiento de hallazgos en prensa, OCR por zonas, análisis lingüístico y temático, redes para Gephi, envío configurable a Voyant Tools y publicación selectiva en HTML. La distribución incorpora documentación de interoperabilidad, metadatos de cita y pruebas. La fecha procede del archivo de cita del proyecto.
