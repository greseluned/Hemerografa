# Corpus de ejemplo

`corpus-de-ejemplo.csv` tiene cuatro fichas para probar la aplicación sin datos reales: un poema, su reimpresión en otro periódico, un artículo y una canción. **Los textos, los periódicos y las personas son inventados.** Se cede al dominio público con [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/deed.es).

1. Abre la aplicación con un catálogo vacío. En Windows, desde una ventana de comandos: `Abrir.bat "%USERPROFILE%\Prueba-Hemerografa"`.
2. En **Copias y ajustes**, ve a **Importar fichas desde una tabla** y elige el archivo.
3. Resultado esperado: cuatro fichas, dos periódicos y tres obras, porque el poema tiene dos ediciones. En **Redes**, la circulación muestra un enlace de *El Faro de Ejemplo* a *La Gaceta Inventada*.

Las pruebas automáticas usan este mismo archivo (`tests/test_exchange.py`).
