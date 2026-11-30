# Motor (`motor/`)

Paquete de Python que convierte el material del equipo (PDFs y matriz Excel) en un **set de oro verificado** (pasos 1 a 6) y, con el hito 1, extrae los datos de los acuerdos con DeepSeek y los mide contra ese set (pasos 7 y 8). Corre con `uv run motor <paso>`. Los diagramas están en [uml.md](uml.md).

## Los ocho pasos

`uv run motor todo` corre los seis primeros en orden (los pasos 7 y 8 llaman al modelo y cuestan dinero, así que se piden aparte). Cada paso lee lo que dejó el anterior, así que también se pueden correr por separado.

| # | Comando | Lee | Escribe | Qué hace |
|---|---|---|---|---|
| 1 | `inventario` | `datos/fuente/**/*.pdf` | `datos/inventario/pdfs.csv`, `paginas.csv` | Recorre los PDFs y clasifica cada página: `digital`, `capa_ocr`, `texto_corrupto`, `escaneada` o `vacia`. Es lento (decenas de minutos) |
| 2 | `corpus` | `pdfs.csv` | `datos/corpus/<sha256>.pdf`, `corpus.csv` | Deja una sola copia por contenido (sha256), con un nombre estándar `DANE_Tipo_Número_Año` |
| 3 | `matriz` | la matriz Excel | `datos/oro/matriz_larga.csv` | Pasa de "una fila por municipio y 850 columnas" a "una fila por dato". Aplica las 28 correcciones de Tierralta de las hojas `_Limpieza` |
| 4 | `identidad` | matriz, DIVIPOLA, `corpus.csv`, borradores | `datos/oro/documentos.csv`, `correcciones_dane.csv` | Corrige el código DANE y empareja cada fila de la matriz con su PDF |
| 5 | `catalogo` | la matriz Excel | `motor/catalogo/variables.yaml`, `docs/informes/catalogo-borrador.xlsx` | Infiere bloques y campos, con tipo y valores permitidos. Criterios en `pendiente`. Con `--enriquecer` el modelo redacta el criterio de cada campo y elige las palabras clave de cada bloque (hay que revisarlos a mano) |
| 6 | `verificar` | todo lo anterior | `datos/oro/set_de_oro.csv`, `docs/informes/set-de-oro-resumen.md` | Busca cada cita en su página del PDF y le pone un veredicto a cada dato |
| 7 | `extraer --grupo {ajuste,prueba,todos} --estrategia {localizada,completa} [--limite N] [--si]` | `corpus/`, `variables.yaml`, `set_de_oro.csv` | `datos/extraccion/extracciones_<grupo>_<estrategia>.csv`, `resumen_<grupo>_<estrategia>.json`, `particion.csv`, `cache/` | Por cada documento y bloque, pide al modelo la cita y los valores, verifica la cita contra el PDF y asigna un semáforo. Imprime una estimación de costo y se detiene si supera `TOPE_USD_CORRIDA` (10 USD); `--si` no pide confirmación |
| 8 | `evaluar` | `extracciones_*.csv`, `set_de_oro.csv` | `docs/informes/extraccion-piloto.md` | Compara lo extraído con el set de oro: citas reales, cobertura, acierto en valores y costo. Si hay corridas de las dos estrategias, las compara |

## Módulos

| Módulo | Responsabilidad | Funciones públicas |
|---|---|---|
| `config.py` | Rutas y umbrales. **Es el único lugar con rutas** | `RAIZ`, `MATRIZ`, `DIVIPOLA`, `HOJAS_ALCANCE`, `UMBRAL_CITA`... |
| `normalizar.py` | Normalización de texto y valores | `texto_busqueda`, `valor_canonico`, `slug`, `nombre_lugar`, `es_vacio` |
| `inventario.py` | Paso 1 | `generar`, `tipo_pagina`, `categoria` |
| `corpus.py` | Paso 2 y acceso al texto por página | `construir`, `paginas_con_texto`, `fuente_texto` |
| `matriz.py` | Paso 3: estructura de las hojas y celdas | `estructura`, `identidades`, `celdas`, `escribir_larga` |
| `identidad.py` | Paso 4: DANE y emparejamiento | `resolver_dane`, `acuerdos_citados`, `emparejar`, `escribir_documentos` |
| `catalogo.py` | Paso 5: modelo Pydantic del catálogo | `generar`, `guardar_yaml`, `cargar_yaml`, `exportar_excel` |
| `verificacion.py` | Verificador de citas (lo reutiliza el extractor del hito 1) | `verificar_cita`, `verificar_valor_en_pagina` |
| `oro.py` | Paso 6: arma el set de oro | `construir` |
| `informe.py` | Paso 6: resumen en Markdown | `escribir` |
| `llm.py` | Cliente DeepSeek (API compatible con OpenAI) con caché de respuestas en disco y conteo de tokens y costo | `Cliente`, `Uso`, `Respuesta`, `estimar_tokens` |
| `muestras.py` | Partición ajuste/prueba del set de oro (semilla fija) y referencias para evaluar | `particion`, `referencias`, `ejemplos`, `citas_referencia` |
| `localizar.py` | Elige las páginas del documento que se le entregan al modelo para un bloque | `palabras_clave`, `paginas_localizadas`, `paginas_completas` |
| `extractor.py` | Extrae un bloque: arma el pedido, llama al modelo, verifica la cita y asigna el semáforo | `extraer_bloque`, `armar_mensajes`, `Extraccion` |
| `corrida.py` | Paso 7: procesa documentos en paralelo, estima y suma costos, escribe el CSV | `correr`, `estimar_costo`, `documentos_objetivo` |
| `evaluacion.py` | Paso 8: métricas contra el set de oro | `evaluar`, `comparar_estrategias`, `Metricas` |
| `informe_extraccion.py` | Paso 8: informe en Markdown | `escribir` |
| `cli.py` | Línea de comandos | `main` |

## Reglas clave

### Emparejamiento fila → PDF (`identidad.py`)

La fila se empareja **por el número y el año exactos del acuerdo que cita**. Nunca se sustituye por el acuerdo base ni por el más reciente del municipio.

| `estado` | Significado | Filas |
|---|---|---|
| `coincide` | Hay un PDF con ese número y año | 386 |
| `otro_acuerdo` | El municipio tiene PDF, pero de otro acuerdo | 62 |
| `varios_acuerdos` | La celda cita varios acuerdos (pregunta P2) | 51 |
| `sin_numero_legible` | No se pudo leer el número | 5 |
| `sin_pdf` | El municipio no tiene PDF | 4 |

### Verificación de una cita (`verificacion.py`)

`Pág.` es el **índice de página del PDF** (base 1), no el número impreso. La cita y la página se normalizan (minúsculas, sin tildes, solo letras y cifras) y se comparan con `rapidfuzz.fuzz.partial_ratio_alignment`: se busca el tramo de la página más parecido a la cita.

| `estado` de la cita | Cuándo |
|---|---|
| `pasa` | Similitud ≥ `UMBRAL_CITA` (90) en la página anotada |
| `pagina_ambigua` | `Pág.` trae varias páginas y la cita está en una de ellas |
| `pagina_desplazada` | La cita está en otra página del documento |
| `pagina_invalida` | La página anotada no existe en el PDF |
| `no_encontrada` | No aparece en ninguna página |
| `sin_texto` | La página es escaneada |
| `no_verificable` | La cita tiene menos de `MIN_CHARS_CITA` (30) caracteres |

Si la cita cruza un salto de página, se acepta repartida entre dos páginas seguidas solo cuando tiene al menos `MIN_CHARS_CITA_PAR` (120) caracteres. En ese caso queda marcada `entre_paginas` y nunca llega a `confiable`.

### Veredicto de cada dato (`oro.py`)

La cita se verifica **una vez por bloque y fila**. Todos los campos del bloque heredan ese resultado.

| `veredicto` | Regla |
|---|---|
| `confiable` | `pasa`, página digital, no es borrador y no es `entre_paginas` |
| `revisar` | Página ambigua o desplazada, capa OCR, posible borrador o `entre_paginas` |
| `dudosa` | `no_encontrada`, o `pagina_invalida` sin hallazgo en otra página |
| `sin_texto` | La página es escaneada (espera el hito OCR) |
| `sin_cita` | Cita vacía o demasiado corta |
| `sin_documento` | La fila no quedó en `coincide` |

## Archivos generados

Todos son CSV en UTF-8 con BOM, para que Excel los abra bien. La relación entre ellos está en el diagrama de entidades de [uml.md](uml.md#5-archivos-generados-y-sus-relaciones).

| Archivo | Una fila por | Clave |
|---|---|---|
| `inventario/pdfs.csv` | PDF encontrado en la fuente, incluidos duplicados | `ruta` |
| `inventario/paginas.csv` | Página de cada PDF único | `sha256` + `pagina` |
| `corpus/corpus.csv` | PDF único | `sha256` |
| `oro/matriz_larga.csv` | Celda con dato de la matriz | `fila` + `hoja` + `campo_key` |
| `oro/documentos.csv` | Fila de la matriz | `fila` |
| `oro/correcciones_dane.csv` | DANE corregido | `fila` |
| `oro/set_de_oro.csv` | Celda `campo` o `presencia` con dato | `fila` + `hoja` + `campo_key` |
| `extraccion/particion.csv` | Documento con set de oro: grupo `ajuste` (30) o `prueba` (104), semilla fija | `sha256` |
| `extraccion/extracciones_<grupo>_<estrategia>.csv` | Documento, bloque y campo extraído | `sha256` + `hoja` + `campo_key` |
| `extraccion/resumen_<grupo>_<estrategia>.json` | Una corrida: documentos terminados, `documentos_fallidos`, `costo_usd_real` (lo pagado en esa corrida), `costo_usd_piloto` y `segundos_piloto` (uso original de los documentos terminados, estables entre corridas), `segundos_total` | — |
| `extraccion/localizacion_ajuste.csv` | Bloque de ajuste con página de oro: ¿la localización la incluyó? | `sha256` + `bloque_key` |
| `extraccion/cache/` | Respuestas del modelo, una por pedido (clave sha256 del pedido) | — |

**Costo:** las columnas `tokens_*` del CSV de extracciones cuentan también las respuestas que salieron de la caché. El costo pagado en una corrida, sin lo servido desde la caché ni el de otros intentos, está en `costo_usd_real` de `resumen_*.json` (incluye lo gastado en documentos que fallan a medias); el informe usa `costo_usd_piloto`, que suma el uso original guardado en la caché. En el piloto, grupo `prueba`: 10,14 USD a tarifa pico (techo conservador; unos 9,81 USD tras reemplazar el bloque de Tarifas); el gasto real descontado del saldo fue unos 3,7 USD. `costo_usd_real` es uso × `PRECIO_USD_MTOK` (tarifa pico), no un gasto medido. El informe también muestra la tasa de citas rechazadas (1,0 % en `prueba`) y los documentos fallidos por corrida. La caché ignora entradas corruptas, y `extraer` exige `DEEPSEEK_API_KEY`.

**Fallos por documento:** si un documento falla (por ejemplo, sin saldo en DeepSeek, HTTP 402), la corrida sigue con los demás y lo anota en `documentos_fallidos`. Volver a correr solo paga los que faltan.

**Tablas largas:** en los bloques de `BLOQUES_TABLA` (las dos tablas de Tarifas), la estrategia `localizada` sigue hacia adelante las páginas con cifras de tarifa, hasta `MAX_PAGINAS_CONTEXTO_TABLA` (24).

**`uv run motor localizar-eval`:** mide, sin llamar al modelo y solo en el grupo de ajuste, qué tan seguido las páginas elegidas incluyen la página del set de oro.

## Resultados del piloto

La estrategia elegida en el ajuste es `completa` (`ESTRATEGIA_ELEGIDA` en `config.py`): entrega al modelo todas las páginas con texto del documento. En el grupo `prueba` (104 documentos, 0 fallidos) dio, en la medición original (sin exclusión y con el pedido anterior de Tarifas), citas reales 100 % (garantía del sistema; la tasa de citas rechazadas, 1,0 %, es la que mide al modelo), citas en verde 88,0 %, cobertura 97,0 %, página correcta 93,6 % y acierto en valores 79,8 %. Tarifas quedó en 46,8 %; ese número no medía bien al motor porque la matriz repite valores entre secciones, y la validación manual ([validacion-tarifas.md](../informes/validacion-tarifas.md)) lo confirmó. Las cifras vigentes están en el párrafo siguiente. Los números completos están en `docs/informes/extraccion-piloto.md`.

**Medición intermedia, historia (29 nov 2026, pedido nuevo de Tarifas y exclusión plana; 83,2 % en `prueba`):** el bloque `tarifas_actividades_economicas` ahora pide una tarifa única por categoría y la métrica excluye las referencias de Tarifas planas: documentos con 3 o más secciones con valor numérico, todos iguales (el 0 cuenta como valor; `claves_tarifa_no_informativas` en `evaluacion.py`). Son 13 documentos (8 de `prueba` y 5 de `ajuste`), que equivalen a 304 valores en `prueba` y 190 en `ajuste`. Un documento con 5 en unas categorías y 0 en las demás (Chinavita) no es plano, y tampoco el que trae todo en 0. No se excluyen los rangos con mínimo = máximo, porque un acuerdo con tarifa única por actividad los tiene legítimamente. En `prueba`/`completa`: citas reales 100 %, citas en verde 87,9 %, cobertura 97,0 % (802/827), página correcta 93,6 %, acierto total 83,2 % (5.841/7.021) y Tarifas 65,4 % (477/729), con citas en verde de Tarifas 15,0 %, cobertura de Tarifas 97,2 % (35/36) y citas rechazadas de Tarifas 0,0 %. En `ajuste`/`completa`: total 80,1 % (1.757/2.193) y Tarifas 59,5 % (188/316). Costo de la re-extracción de Tarifas a tarifa pico (tope): 0,16 USD ajuste + 0,56 USD prueba; el gasto real por saldo no se pudo medir por el retraso de la API de saldo (DeepSeek pasó de 3,80 a 3,53 USD en toda la sesión de re-extracción). El grupo `todos` ya se re-corrió con el pedido nuevo y después con los criterios vigentes (ver abajo). El comando `evaluar` prefiere la corrida propia de cada grupo sobre la del grupo `todos`.

**Medición vigente (29 nov 2026, criterios de `base_gravable` revertidos y métrica de texto libre y de exclusión por cita corregida):** es la del informe [docs/informes/extraccion-piloto.md](../informes/extraccion-piloto.md), regenerado sin gasto (0,00 USD; todo salió de la caché). En `prueba`/`completa` (104 documentos): acierto total 83,7 % (5.838/6.972); por hoja, 86,0 % en Actividades No Sujetas (1.044/1.214), 85,8 % en Elementos del tributo (4.317/5.029) y 65,4 % en Tarifas (477/729); cobertura 97,0 % (802/827), citas en verde 87,8 %, página correcta 93,6 % y citas rechazadas 1,0 %. En `ajuste`/`completa` (30 documentos): acierto total 80,8 % (1.761/2.179); Actividades No Sujetas 85,1 % (319/375), Elementos del tributo 84,3 % (1.254/1.488) y Tarifas 59,5 % (188/316); cobertura 97,6 % (242/248). **Los criterios nuevos del catálogo no mejoraron ni `ajuste` ni `prueba`:** las subidas desde el 83,2 % anterior vienen de la métrica (exclusión de referencias `no` que contradicen su propia cita, con guarda de negación, y texto libre normalizado con las cifras comparadas aparte), no del modelo. `base_gravable` se revirtió por evidencia de `ajuste` (se vio antes de correr `prueba`): el criterio nuevo de `otros` se pisaba con el de `ley_1819_de_2016` (aplicar el artículo 28 del Estatuto Tributario cuenta como Ley 1819 y a la vez como otra norma) y `otros` cayó de 23 a 18 de 27 en 7 documentos; el cambio de `ley_1819` fue neutro. Con el criterio anterior, `base_gravable` da 77,8 % en `ajuste` (84/108; con el criterio nuevo daba 73,1 %), `otros` 23/27 y `ley_1819` 13/27, y 77,1 % en `prueba` (249/323; con el criterio nuevo daba 72,1 %), `otros` 69/81 y `ley_1819` 47/81. Su número en `prueba` ya no es una medición a ciegas, porque su caída en `prueba` también se vio antes de revertir. Cifras por bloque con criterio nuevo en `ajuste` (acierto): `sujeto_pasivos` 87,1 % (433/497), `hecho_generador` 81,2 % (182/224), `causacion_del_ingreso_para_el_ica` 80,9 % (76/94), `causacion_de_los_servicios_publicos_domiciliarios_para_el_ica` 87,7 % (93/106), `base_gravable_especial` 77,1 % (185/240), `base_presunta_minima` 75,0 % (9/12), `anticipo` 72,2 % (13/18) y `actividades_no_sujetas` 86,6 % (311/359). En `prueba`, con los criterios nuevos subieron `sujeto_pasivos`, `causacion_del_ingreso_para_el_ica`, `causacion_de_los_servicios_publicos_domiciliarios_para_el_ica` y `actividades_no_sujetas`, y bajaron `hecho_generador` (90,2 a 88,8 %), `base_gravable_especial` y `anticipo` (90,6 a 88,7 %); `base_presunta_minima` no cambió (50,9 %). Los bloques que conservan los mensajes de antes y su caché son 7 (`sujeto_activo`, `hecho_imponible`, `periodo_gravable`, `evidencia_de_la_disminucion_de_la_base_gravable`, `actividades_ocasionales`, `contribuyentes_..._estan_obligados_a` y `base_gravable`, esta última por la reversión) más los 2 de Tarifas. **Qué cambió en la métrica:** una referencia `no` de un campo Sí/No se excluye del acierto cuando su propia cita nombra el campo (la matriz se contradice) salvo que haya una negación cerca ("no son", "salvo"; ventana de 8 palabras): en `ajuste` siguen 13 exclusiones (la guarda no quita ninguna; incluye un falso positivo conocido, `0daa9849` `establecimientos_publicos`, cuya cita no trae negación) y en `prueba` pasaron de 47 a 45. El texto libre se compara normalizado (parecido >= 90) y, si ambos textos traen cifras, deben coincidir en las mismas cifras ("30 %" no es "40 %"; los numerales de lista como "8." no cuentan); "no aplica" frente a un valor vacío o un bloque rojo no se cuenta como acierto ni como comparable (el motor no respondió). Texto libre: 72/165 en `prueba` y 15/40 en `ajuste`. **Mediciones anteriores (historia):** 79,8 % original (sin exclusión y con el pedido anterior de Tarifas); 83,2 % con el pedido nuevo de Tarifas y la exclusión plana; 83,7 % con la métrica nueva y los criterios viejos; 83,5 % con todos los criterios nuevos (la medición que motivó la reversión de `base_gravable`). Costo de la re-extracción con criterios nuevos a tarifa pico: 0,87 USD en `ajuste` (270 bloques nuevos) y 3,05 USD en `prueba` (936 bloques nuevos), 0 fallidos; el saldo de DeepSeek pasó de 3,33 a 0,79 USD. **Grupo `todos` con los criterios vigentes (29 nov 2026):** re-corrido con los 760 bloques nuevos (95 documentos fuera del set de oro por 8 bloques; el resto salió de la caché): 229 de 229 documentos, 0 fallidos. Semáforo por bloque (3.893): verde 2.394 (61,5 %), amarillo 327 (8,4 %), rojo 1.172 (30,1 %); antes, con los criterios viejos, verde 2.407 (61,8 %), amarillo 315 (8,1 %), rojo 1.171 (30,1 %). Rojos por causa (archivo-bloque): sin texto útil 98 (8,4 %), modificación 80 (6,8 %), parte de un acuerdo partido 51 (4,4 %) y documento normal 943 (80,5 %); antes 942 normales y 1.171 rojos en total. Consolidado por acuerdo: 1.125 rojos de 3.842 (29,3 %), con 943 normales (83,8 %); antes 1.124 y 942. Costo a tarifa pico: 0,68 USD el primer tramo (30 documentos nuevos) y 1,50 USD el segundo (65 documentos nuevos), 2,18 USD en total; saldo de DeepSeek de 2,76 a 2,17 USD (la API puede tardar en reflejarlo). Las cifras de `prueba` (83,7 % total, 65,4 % en Tarifas) y de `ajuste` (80,8 %) no cambiaron: solo cambió la sección de rojos del grupo `todos` en el informe. La opción `--segundo-intento-rojos` está implementada y NO se ha corrido; su estimación es un techo de hasta 2N llamadas (la re-pregunta y un reintento de cita por cada bloque no encontrado). Pruebas: `uv run pytest -m "not datos" -q` da 250 passed, 11 deseleccionadas.

Pendientes: probar el contexto de Tarifas en Markdown por página con PyMuPDF4LLM (`to_markdown(page_chunks=True)`), manteniendo el texto plano para el verificador. La validación manual de Tarifas ya está hecha ([validacion-tarifas.md](../informes/validacion-tarifas.md)).

## Pruebas

```powershell
cd motor
uv run pytest -m "not datos"
uv run pytest -m datos
```

- La primera tanda (`-m "not datos"`, 250 pruebas hoy) es sintética: crea PDFs y matrices pequeñas en memoria y tarda segundos.
- La segunda, `-m datos`, usa los datos reales de `datos/` y tarda varios minutos. Incluye la calibración del verificador: 85,9 % de `pasa` en las citas de Elementos sobre PDFs digitales.

## Cómo extender

- **Agregar una hoja de la matriz:** añádela a `HOJAS_ALCANCE` en `config.py`. `matriz.estructura` detecta bloques y roles de columna (`art`, `pag`, `cita`, `presencia`, `campo`) a partir de los encabezados.
- **Cambiar un umbral:** `config.py`. Después corre `uv run pytest -m datos -k tasa` para ver el efecto en la calibración.
- **Una matriz nueva:** reemplaza el archivo en `datos/matriz/`, mantén el nombre (o cambia `MATRIZ`) y corre `uv run motor todo`.
