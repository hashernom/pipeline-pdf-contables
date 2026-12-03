# Diseño: recálculo determinista de tarifas con tablas CIIU (Hito 2, paso 3)

Fecha: 2026-12-03. Estado: borrador para aprobación del usuario.

## Por qué

El paso 0 (`docs/informes/diagnostico-amarillos.md`) muestra que las tarifas son el mayor motivo
de amarillo (`tarifa_sin_recalculo`: 908 valores en `ajuste`, 1.023 en `nuevos`). La hoja Tarifas
tiene 2 % de verde, y el modelo acierta solo el 58,5 % de esas tarifas: es la clase con peor
acierto. Las tarifas son el centro del ICA (cuánto se cobra a cada actividad). Hoy ninguna tarifa
puede ser verde porque el mínimo y el máximo de una sección salen de la tabla entera (R10, R18) y
nadie los recalcula.

## Objetivo, no objetivos y antiobjetivos

- **Objetivo:** que las tarifas mínima y máxima por sección (campos
  `tarifas.tarifas_actividades_economicas.*_minimo|_maximo`, secciones A a S) sean verdes cuando un
  programa las recalculó desde la tabla del PDF y coinciden con el valor del modelo.
- **No objetivos (v1):** tablas con códigos municipales (101, 201, 301…), tablas en imagen u OCR,
  tarifas de e-commerce, el valor `no_aplica` (sección sin filas) y reemplazar el valor del modelo
  por el del programa.
- **Antiobjetivo:** un solo verde de tarifa errado. Ante cualquier duda del lector de tablas, el
  documento entero queda sin tarifas verdes. Bajar cobertura es aceptable; un error en verde no.

## Hallazgos que fijan el diseño

- Formatos (documentos con extracción de tarifas): `ajuste` 13 de 30 con códigos CIIU, `nuevos` 22
  de 40, `prueba` 45 de 104. El resto usa códigos municipales.
- Con un código CIIU, la sección se deduce del código sin interpretar texto: la clase (4 cifras)
  o el grupo (3 cifras) pertenecen a una división (2 primeras cifras) y la división a una sección.
- Un código de 4 cifras no siempre es CIIU: en un documento «2204 Venta de maderas» es un código
  municipal (la clase 2204 no existe; la división 22 sería industria). Por eso cada código se
  valida contra la lista oficial y su descripción contra la oficial.
- PyMuPDF `find_tables()` saca bien algunas tablas (con líneas de celda) y no detecta otras (Medellín,
  sin líneas). En otras, las filas salen partidas en varias líneas. El lector debe probar que no se
  le escapó ninguna fila.

## Enfoques considerados

1. **Solo tablas CIIU validadas; verde si programa y modelo coinciden (elegido).** La sección sale
   del código oficial; la coincidencia con el modelo es una segunda lectura independiente.
2. **También tablas municipales, con diccionarios de palabras por sección.** Descartado: decidir que
   «venta de maderas» es comercio es un juicio (como R08), no una comprobación de programa.
3. **El valor del programa reemplaza al del modelo.** Aplazado: puede venir si la calibración en
   `ajuste` muestra que el programa casi siempre acierta cuando discrepa del modelo. Hoy la
   coincidencia protege contra un error del lector.

El usuario eligió el enfoque 1 (2026-12-03) y delegó en el agente las decisiones técnicas.

## Diseño

### Datos de referencia
- `motor/catalogo/ciiu_rev4ac.csv`: lista oficial CIIU Rev. 4 A.C. del DANE (estructuras detalladas
  2020, 2021 y 2022, unidas), columnas `nivel` (division, grupo, clase), `codigo`, `seccion`,
  `descripcion`, `versiones`. 497 clases presentes en las tres versiones y 7 en alguna. Fuente:
  `https://www.dane.gov.co/files/sen/nomenclatura/ciiu/Estructura-detallada-CIIU-4AC-20{20-,21,22}.xls[x]`.
  Se versiona en el repo (es pública y chica).
- Correspondencia sección → campo: tabla fija en código (A = agricultura…, S = otras actividades
  de servicios). T y U no tienen campo.

### Lectura de la tabla (`motor/tarifas_ciiu.py`, módulo nuevo)
1. **Páginas:** las que cita el modelo para el bloque de tarifas, extendidas a las contiguas mientras
   sigan apareciendo filas con código.
2. **Filas:** de cada página se sacan filas `(código, descripción, tarifa)` a partir de las palabras
   con coordenadas (`page.get_text("words")`), con `find_tables()` como ayuda donde detecta la
   tabla. El método exacto lo fija el constructor, calibrando con `ajuste`.
3. **Validación de cada fila:**
   - el código existe en la lista oficial como clase o grupo (con sufijo de letra permitido, p. ej.
     `9329A` → clase 9329);
   - la descripción comparte palabras significativas con la oficial (umbral calibrado en `ajuste`);
   - hay exactamente una tarifa y su unidad se conoce (en la celda o en el encabezado de la columna:
     «x mil», «por mil», «‰», «%»); el porcentaje se pasa a por mil (R10).
4. **Validación de la tabla (todo o nada por documento):**
   - todo token con forma de código en la región de la tabla terminó en una fila válida (no se
     escapó ninguna);
   - ninguna fila con tarifa queda sin código válido (una fila genérica sin código CIIU puede
     pertenecer a una sección, R18, y cambiar el mínimo o el máximo; en v1 eso bloquea el
     documento, salvo una excepción escrita y calibrada en `ajuste`);
   - no hay dos tablas CIIU distintas (códigos repetidos con otra tarifa, versiones vieja y nueva);
   - el encabezado de la tabla o del artículo nombra CIIU, o al menos el 90 % de los códigos son
     clases oficiales con descripción coincidente (umbral a fijar en `ajuste`).
   Si algo falla, el documento queda con un motivo de tabla (`tabla_no_ciiu`, `fila_sin_leer`,
   `fila_sin_codigo`, `tabla_duplicada`, …) y ninguna tarifa verde.
5. **Recálculo:** mínimo y máximo de las tarifas de las filas de cada sección.

### Semáforo (`verde_verificado.decidir`)
- Para un campo de tarifa por sección: si la tabla es válida, la sección tiene filas y el valor del
  modelo es igual al recalculado (mínimo o máximo), el motivo `tarifa_sin_recalculo` desaparece y
  el valor pasa por las demás comprobaciones (cita del ICA, etc.).
- Si discrepan: amarillo con `tarifa_recalculo_distinto:<valor del programa>`.
- Sección sin filas en una tabla válida: amarillo `tarifa_seccion_sin_filas`.
- Tabla inválida o sin CIIU: se queda `tarifa_sin_recalculo` y se agrega el motivo de la tabla.
- La regla nueva se activa con un interruptor (como `NUMEROS_VERDES`) para poder recalcular con la
  regla congelada v3 y con la nueva sobre los mismos datos.

### Medición (protocolo del Hito 2)
1. Calibrar solo con `ajuste`: revisar uno por uno los verdes nuevos y cada discrepancia
   programa-modelo contra el oro corregido. Cero verdes errados en `ajuste`.
2. Congelar como `verde-congelado-v4`.
3. Holdout nuevo `nuevos2` (`motor extraer --grupo nuevos2 --estrategia completa`), valores con v3 y
   con v4, `revision-verdes-armar --base`, dos revisores Sonnet con `scripts/prompt_revisor.md`,
   adjudicación, `revision-verdes-medir --delta`. Un solo error en verde y el cambio no entra.
4. `prueba` no se toca.

### Pruebas
TDD con fixtures: filas sintéticas (códigos válidos, municipales, con sufijo, partidas, en
porcentaje, sin unidad, duplicadas) y al menos dos páginas reales recortadas a fixture (una con
líneas de celda, otra sin ellas). `uv run pytest -m "not datos"` debe pasar.

## Decisiones tras la revisión del constructor (decididas por el agente, el usuario las delegó)

- **Región de la tabla:** la tabla CIIU contigua a las páginas citadas. Las tablas aparte en otros
  artículos (avisos y tableros, e-commerce, sobretasas) no son parte de la región y no bloquean.
  Una fila con tarifa **dentro** de la región sin código CIIU válido bloquea el documento en v1.
- **Comparación:** numérica exacta después de llevar los dos lados a `Decimal` en por mil
  (`7.0 == 7`). Si el modelo da `no_aplica`, vacío o texto y el programa encuentra filas: amarillo
  `tarifa_recalculo_distinto`. Si el modelo da un número y la sección no tiene filas:
  `tarifa_seccion_sin_filas`.
- **Páginas:** solo las citadas por el modelo para el bloque y sus contiguas. Sin páginas citadas,
  o con la cita del bloque sin verificar, no hay recálculo (no se escanea el documento entero,
  para no arrastrar tablas de otro tributo). Las comprobaciones de cita del ICA que ya existen
  siguen aplicando.
- **Versiones CIIU:** comprobado al armar el CSV: ningún código cambia de sección entre 2020, 2021 y
  2022, y en la CIIU ningún grupo cruza secciones. Se acepta un código presente en cualquiera de
  las tres versiones. Si una revisión futura de la lista mostrara un cambio de sección, el código
  bloquea.
- **Varias tarifas por fila** (por año, por rango de ingresos): bloquea el documento en v1. Se
  cuenta como motivo en la calibración; si pesa mucho, se estudia aparte.
- **Criterio de entrega:** v4 entra con cero errores en verde en `ajuste` y en el holdout, con
  cualquier ganancia de cobertura. No hay un mínimo de cobertura. Si en `ajuste` la cobertura de
  tarifas queda cerca de cero, se vuelve al usuario antes de seguir.
- **Lista DANE:** ya descargada y convertida (2026-12-03); el CSV entra al repo en la primera tarea.

## Enmienda 1 (2026-12-03): bloqueo por sección acotado, no por documento

La calibración en `ajuste` mostró que el todo o nada por documento deja cobertura cero: casi todos
los acuerdos con tabla CIIU tienen alguna fila con un código internacional, mal digitado o sin
tarifa. El usuario aprobó seguir con esta regla:

- Una fila dudosa cuya **sección se conoce** (código oficial y descripción coincidente; falta la
  tarifa, tiene varias o no se sabe la unidad) vuelve insegura solo su sección.
- Una fila dudosa cuya **sección no se conoce** (código no oficial, descripción que no coincide,
  tarifa sin código) pero con tarifas legibles solo puede mover el mínimo o el máximo de una
  sección si alguna de sus tarifas cae fuera del rango de esa sección. Las secciones cuyo rango
  contiene todas esas tarifas siguen seguras.
- Una fila dudosa sin sección y sin tarifa legible, una tabla duplicada o una tabla sin mención de
  CIIU con pocas filas siguen invalidando el documento entero.
- Una sección insegura da amarillo `tarifa_seccion_insegura`.

## Lo que queda al constructor
- Cómo reconstruir las filas desde las palabras (columnas por coordenada x, filas partidas).
- Umbrales de coincidencia de descripción y de proporción de códigos oficiales, calibrados con
  `ajuste` y escritos en el código con su justificación.
- Nombres exactos de los motivos nuevos.
