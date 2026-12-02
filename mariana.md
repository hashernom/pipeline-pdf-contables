# OCR para el motor: punto de partida

Mariana, aquí está lo que necesitas para construir el OCR desde cero: un poco de contexto del
proyecto, por qué hace falta, cómo encaja en el código y por dónde te recomiendo empezar.

## Contexto en pocas líneas

El motor (`motor/`, Python) lee acuerdos municipales colombianos en PDF sobre el impuesto de
industria y comercio (ICA) y llena una ficha de unas 70 variables por documento con un modelo de
lenguaje (DeepSeek V4.1 Flash, por OpenCode Go). Cada valor lleva la cita del PDF de donde salió y
un semáforo:

- **Verde:** un programa comprobó el valor contra el PDF (la cita aparece literal en su página,
  viene del articulado del ICA y el concepto está sin negación). Los verdes tienen que acertar
  siempre; en 131 verdes revisados en documentos nuevos no hubo ningún error.
- **Amarillo:** no se pudo comprobar y lo revisa una persona. Ahí el modelo acierta alrededor del
  75 %.
- **Sin extracción:** el modelo no encontró el tema en el documento.

Hoy solo el 22,5 % de los valores sale verde. Estamos trabajando en subir ese número sin aceptar
ni un error en verde, y una parte de lo que falta es texto que el motor no puede leer. Ahí entra el
OCR.

## Por qué hace falta el OCR

El motor solo ve el texto que trae el PDF. Muchos acuerdos son escaneos, o tienen páginas con el
texto roto, y de esas páginas no lee nada. Efectos que ya medimos:

- En una revisión de bloques que el motor no encontró, 170 de 512 estaban en documentos sin texto
  útil (escaneados o con más de la mitad de las páginas con texto corrupto).
- En el grupo de calibración, tres tablas de tarifas que son imagen explican la mitad de los
  errores de la hoja de Tarifas (60 de 119 valores errados). Son estos folios:
  - `8e1afa…`, página 8: la tabla está dibujada como trazos vectoriales (333 trazos), no como
    texto ni como imagen. Para OCR hay que renderizar la página.
  - `c44858…`, página 21: la tabla son tres imágenes.
  - `3d832c…`, página 17: una imagen que ocupa el 39 % de la página.
  El detalle está en `docs/informes/semaforo-estricto.md`, sección del diagnóstico de Tarifas.
- Los documentos sin texto digital hoy quedan fuera de las mediciones, así que de esa parte del
  corpus no sabemos cuánto acierta el motor.

## Cómo entra el texto al motor

Hay dos piezas que importan:

1. **El inventario** (`motor/src/motor/inventario.py`) recorre los PDF y clasifica cada página.
   El resultado está en `datos/inventario/paginas.csv`, una fila por página. Los tipos son:
   - `digital`: texto extraíble y legible.
   - `capa_ocr`: texto encima de una imagen que cubre la página. Es un escaneo al que alguien ya
     le pasó OCR, de calidad desconocida.
   - `texto_corrupto`: hay texto, pero ilegible (codificación rota).
   - `escaneada`: sin texto o casi. Necesita OCR.
   - `vacia`: sin texto ni imágenes.
2. **El corpus** (`motor/src/motor/corpus.py`) es por donde pasa todo el texto que usa el motor:
   - `paginas_con_texto(sha256)` devuelve un diccionario `{número de página: texto}`. Las páginas
     `digital` y `capa_ocr` traen su texto; las demás vienen como `None`.
   - `fuente_texto(sha256, pagina)` dice de dónde salió el texto de una página: `digital`,
     `capa_ocr` o `ninguna`.

Cada documento se identifica por el `sha256` del PDF. El extractor, el localizador de páginas, la
verificación de citas y el semáforo leen todos de `paginas_con_texto`. **Si esa función devuelve
texto para una página que hoy es `None`, el resto del motor la usa sin cambiar nada más.** Ese es
el punto de conexión.

## Una condición importante: el OCR no puede volver verde nada (al principio)

La comprobación del verde busca la cita del modelo **literal** en el texto de la página. Con texto
de OCR eso falla de dos formas:

- El OCR confunde letras ("l" por "1", "rn" por "m", tildes perdidas). La cita del modelo, que
  sale del mismo texto con errores, puede pasar la búsqueda aunque el PDF diga otra cosa.
- Si para compensar buscáramos de forma aproximada, estaríamos aflojando la regla del verde.

Por eso la propuesta es esta: las páginas que vengan de tu OCR se marcan con un origen propio, y
al principio **ningún valor apoyado en una página de OCR puede salir verde**. El OCR sirve para
que el motor lea más y acierte más en amarillo. Después medimos con documentos revisados a mano
si la calidad alcanza para confiar en alguna parte (por ejemplo, números de tabla con buena
confianza de Tesseract) y lo decidimos con datos.

## Plan sugerido

### 1. Preparar el entorno

- Lee `AGENTS.md` en la raíz: setup, reglas del proyecto y comandos.
- La carpeta `datos/` no va por git (pesa unos 8 GB). Te la paso aparte y va en la raíz del repo,
  con `corpus`, `extraccion`, `oro`, `matriz`, `fuente` e `inventario`.
- Necesitas Python 3.12 o más y [uv](https://docs.astral.sh/uv/). Desde `motor/`:
  `uv sync` y luego `uv run pytest -m "not datos"` (tiene que pasar todo).
- Para correr extracciones hace falta la clave de OpenCode Go en la variable
  `OPENCODE_GO_API_KEY`. Para el OCR en sí no la necesitas.

### 2. Escoger la herramienta

Lo que teníamos pensado es **Tesseract** con el idioma español (`spa`), llamado desde
**PyMuPDF**, que ya es dependencia del proyecto:

- `Page.get_textpage_ocr(...)` renderiza la página y le pasa la imagen a Tesseract, a la
  resolución que se le indique (300 dpi es lo habitual para texto impreso).
- Tesseract corre local y no cuesta nada. Calculamos de 2 a 5 segundos por página.
- No está instalado en ningún equipo. En Linux es el paquete `tesseract-ocr` más el idioma
  (`tesseract-ocr-spa`); en Windows, el instalador oficial, con el idioma español marcado.

Revisa la documentación actual de PyMuPDF y de Tesseract antes de escribir código: la interfaz de
OCR de PyMuPDF ha cambiado entre versiones. Si encuentras algo mejor para tablas, lo podemos
discutir, pero toma en cuenta que tiene que correr local y en Windows y Linux.

### 3. Prototipo con las tres tablas

Antes de integrar nada, prueba con las tres páginas de tarifas de arriba. Sirven porque ya sabemos
qué tarifas deberían salir (están en el set de oro), así que se ve enseguida:

- si los números salen bien (por mil, porcentajes, decimales con coma);
- si cada tarifa queda en la misma línea que su actividad o si las columnas se mezclan;
- cuánto tarda por página.

Un script suelto en tu carpeta de trabajo basta para esto. Anota lo que veas, porque decide cómo
se sigue.

### 4. Integrarlo al motor

- Escribe un módulo nuevo (por ejemplo `motor/src/motor/ocr.py`) que, dado un `sha256` y un número
  de página, devuelva el texto OCR.
- Guarda los resultados en `datos/` como caché (por ejemplo `datos/ocr/<sha256>/<página>.txt`),
  para no repetir el OCR en cada corrida. Las rutas del proyecto se arman desde
  `motor/src/motor/config.py`.
- Cambia `corpus.paginas_con_texto` para que las páginas `escaneada` y `texto_corrupto` devuelvan
  el texto OCR cuando esté en la caché, en vez de `None`.
- Agrega un origen nuevo en `corpus.fuente_texto` (por ejemplo `ocr`), para que la verificación
  de citas sepa que esa página viene de OCR y no la deje salir verde.
- Un comando para generar la caché por lotes ayuda (los comandos están en
  `motor/src/motor/cli.py`), porque el OCR del corpus completo es lento.

### 5. Medir

Con el OCR integrado se vuelve a extraer el grupo de calibración (`ajuste`) y se compara con la
corrida actual: cuántos bloques dejan de ser "sin extracción" y cuántos valores de Tarifas pasan a
estar bien. Eso lo podemos correr juntos; las extracciones gastan uso de la API y hay un protocolo
de medición en el handoff `docs/superpowers/handoffs/2026-12-02-hito2-arranque.md`.

## Reglas del repo que te tocan

- Todo con tests que no necesiten `datos/` (TDD es la regla del proyecto). Los que sí la necesitan
  llevan la marca `@pytest.mark.datos`.
- Antes de dar algo por terminado, `uv run pytest -m "not datos"` tiene que pasar.
- Nunca subas `datos/` ni claves al repo. En `git add`, nombra los archivos uno por uno.
- El grupo `prueba` no se mira para ajustar nada; se calibra con `ajuste`.

## Qué no tienes que hacer

Las tablas que **sí** están en el texto del PDF pero salen desordenadas (la tarifa en una línea y
la actividad en otra) las voy a resolver yo, rearmando las filas por las coordenadas de cada
palabra. Tu parte es que el motor pueda leer las páginas que hoy no tienen texto. Si en el
prototipo ves que el texto OCR de las tablas también sale desordenado, me avisas y lo resolvemos
con el mismo mecanismo.
