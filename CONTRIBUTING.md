# Desarrollo y mantenimiento

Instala la aplicación con las instrucciones del README. Desde la raíz, con el entorno virtual activo y Python 3.12, instala las dependencias de pruebas y ejecuta la batería.

```sh
python -m pip install pytest
python -m pytest -q
```

Utiliza un catálogo vacío para pruebas manuales. Selecciona una carpeta independiente con HEMEROTECA_DATOS. Comprueba que se pueda añadir una ficha, guardar una transcripción, exportar un GEXF, generar un ZIP de TXT y restaurar la copia en otra carpeta vacía.

Para comunicar un error indica versión, sistema, pasos, resultado esperado y observado. Usa un caso sintético sin datos personales ni imágenes de terceros. Para cambiar el esquema, añade la migración en hemeroteca/db.py, actualiza el diccionario de la pantalla «Cómo funciona» y prueba la actualización de un catálogo anterior.

Para publicar una versión, sincroniza la versión de Python, CITATION.cff, codemeta.json y CHANGELOG.md. Verifica licencias y exclusiones, ejecuta las pruebas, activa la integración de Zenodo para el repositorio antes de crear la release y comprueba el registro generado. Cita el DOI que corresponda a la versión. Mantén separados software, corpus y listas de autoridades.
