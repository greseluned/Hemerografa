# Licencias de datos y componentes

El código de este repositorio se distribuye con licencia GNU GPL 3 o posterior (`LICENSE`).

## Datos incluidos

| Archivo | Procede de | Licencia |
|---|---|---|
| `hemeroteca/datos/formas.bin` | Diccionario es_ES de RLA-ES, publicado por LibreOffice | GPL 3, LGPL 3 o MPL 1.1, a elegir |
| `hemeroteca/datos/acentos.bin`, `acentos.json` | Modelo entrenado con AnCora (Universal Dependencies) | CC BY 4.0 |
| | GSD (Universal Dependencies) | CC BY-SA 4.0 |
| | Europarl | Uso libre |
| | *La Regenta*, *Los pazos de Ulloa* y *Marianela* (Project Gutenberg) | Dominio público |
| `hemeroteca/datos/unesco.json.z` | Tesauro de la UNESCO, edición 2026-04-17: nombres en español e inglés, sinónimos y jerarquía | CC BY-SA 3.0 IGO |
| `ejemplos/corpus-de-ejemplo.csv` | Textos inventados para este programa | CC0 1.0 |
| `hemeroteca/world.json` | Natural Earth | Dominio público |
| `hemeroteca/logos/` | LINHD, GRESEL, UNED, Grupo INHDIE, Ministerio de Ciencia, Innovación y Universidades, Unión Europea y Agencia Estatal de Investigación | De sus titulares. No se ceden con el código |

*Contains information from The UNESCO Thesaurus which is made available by UNESCO under the CC-BY-SA 3.0 IGO license.* Fuente: http://vocabularies.unesco.org/thesaurus

Los datos de autorías que se descargan de Wikidata tienen licencia CC0.

El modelo de tildes contiene pesos numéricos, no los textos de entrenamiento.

## Componentes que descarga el instalador

RapidOCR y modelos PP-OCR (Apache 2.0), ONNX Runtime (MIT), OpenCV (Apache 2.0), spaCy (MIT), `es_core_news_md` (GPL 3.0), wordfreq (Apache 2.0; datos CC BY-SA 4.0), scikit-learn (BSD), tomotopy (MIT), Streamlit (Apache 2.0), Plotly (MIT), Pillow (HPND), pypdfium2 (Apache 2.0 o BSD), openpyxl (MIT).
