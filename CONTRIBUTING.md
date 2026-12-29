# Desarrollo y mantenimiento

Instala la aplicación con las instrucciones del README. Desde la raíz, con el entorno virtual activo y Python 3.12, instala las dependencias de pruebas y ejecuta la batería.

```sh
python -m pip install pytest
python -m pytest -q
```

Utiliza un catálogo vacío para pruebas manuales. Selecciona una carpeta independiente con HEMEROTECA_DATOS. Comprueba que se pueda añadir una ficha, guardar una transcripción, exportar un GEXF, generar un ZIP de TXT y restaurar la copia en otra carpeta vacía.

Para comunicar un error indica versión, sistema, pasos, resultado esperado y observado. Usa un caso sintético sin datos personales ni imágenes de terceros, por ejemplo el [corpus de ejemplo](ejemplos/LEEME.md). Para cambiar el esquema, añade la migración en hemeroteca/db.py, actualiza el diccionario de la pantalla «Cómo funciona» y prueba la actualización de un catálogo anterior.

Para publicar una versión, sincroniza la versión de Python, CITATION.cff, codemeta.json y CHANGELOG.md. Verifica licencias y exclusiones, ejecuta las pruebas, crea la release en GitHub y sube después su ZIP a Zenodo con el botón **New version** del [registro existente](https://doi.org/10.5281/zenodo.25694712). Así la versión nueva queda unida a las anteriores bajo el mismo DOI general. La integración automática de GitHub con Zenodo crearía un registro aparte, sin relación con el actual. Mantén separados software, corpus y listas de autoridades.
