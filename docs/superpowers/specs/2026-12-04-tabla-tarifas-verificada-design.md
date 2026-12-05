# Diseño: tabla de tarifas verificada fila por fila (Hito 3, camino B)

Fecha: 2026-12-04. Estado: **implementado y medido** (188/188 en `nuevos`+`nuevos2`; `docs/informes/tabla-tarifas.md`).

## Por qué

Las tarifas son ~50 de las 168 casillas de un documento nuevo, y casi ninguna es verde: el mínimo y
el máximo por sección exigen saber a qué sección CIIU pertenece cada fila, y eso solo es
comprobable con códigos CIIU (paso 3, `tarifas-ciiu-calibracion.md`: 6 de 30 documentos). Pero cada
fila de la tabla («216 Venta de electrodomésticos … 9 por mil») sí es comprobable contra el PDF,
tenga el código que tenga. Para el estudiante, la tabla completa y verificada vale más que un mínimo
y un máximo sin comprobar.

## Qué cambia para el estudiante

La ficha suma una sección nueva, **«Tabla de tarifas del acuerdo»**: una fila por actividad, con
código tal como lo escribe el acuerdo, actividad, tarifa en por mil y folio. Cada fila es verde o
amarilla. Las 38 casillas de mínimo y máximo por sección siguen igual (verdes solo con tabla CIIU
válida, paso 3; si no, amarillas con el valor del modelo).

**Efecto en la cifra de cobertura:** las 168 casillas no cambian. La tabla es información nueva, y
su cobertura se informa aparte (filas verdes sobre filas de la tabla).

## Medición previa en `ajuste` (2026-12-04, sin código nuevo)

Lector existente `tarifas_ciiu.leer_filas` (coordenadas de palabras), región = páginas citadas por
el modelo y contiguas con filas:

- 20 de 30 documentos dan filas: 4.488 filas, 4.039 con una sola tarifa y unidad conocida.
- Muestra de 20 filas de 5 documentos (CIIU, códigos municipales «103-01», códigos de 3 cifras),
  comparadas con el texto de la página: **20/20 con código y tarifa correctos**. Las descripciones
  traen restos del lector («mil INDUSTRIAL», «1000», pie de página): hay que limpiarlas.
- De los 10 sin filas, 5 tienen la tabla 1 a 3 folios después del citado (el modelo cita el
  artículo, no la tabla): se recuperan buscando cerca de la cita. Los otros 5 no tienen columna de
  códigos (tarifas por categoría en prosa o tablas sin código): quedan sin tabla verificada.

## Diseño

### Lectura (programa, sin LLM)
1. **Región:** la tabla más cercana a las páginas citadas por el modelo para el bloque de tarifas,
   buscando hasta 3 folios después y 1 antes, y extendida a las contiguas con filas (como hoy).
   Solo páginas digitales; si la tabla toca una página escaneada, no hay tabla verificada.
2. **Filas:** `leer_filas` (código, descripción, tarifas, unidad, folio).
3. **Descripción limpia:** se quitan las palabras de unidad («por mil», «x 1000», «‰»), las
   etiquetas de categoría en la columna de tarifas y las líneas que se repiten en todas las páginas
   (encabezado y pie).

### Comprobación de cada fila (verde)
Una fila es verde si se cumplen todas:
- **a. Una sola tarifa** legible, con unidad conocida (en la celda o en el encabezado de la tabla),
  llevada a por mil (R10), entre 0 y 100 por mil. Tarifa 0 o «N/A»: amarilla (convención sin
  experto).
- **b. Segunda lectura independiente, en el orden del texto:** en el texto plano del folio
  (`get_text()`, otro orden que las coordenadas), el código aparece y, entre él y el código de la
  fila siguiente, la tarifa aparece una sola vez como número. Así una tarifa asignada a la fila
  vecina por el lector de coordenadas queda amarilla.
- **c. Del ICA:** la región cae en un artículo del ICA (`tributo_de_linea` es None) y no en una
  tabla de avisos y tableros, sobretasa, e-commerce u otro tributo.
- **d. Sin dudas del lector:** la fila no comparte tarifa con otra (tarifa ambigua) y no es una
  tarifa huérfana sin código.

Una fila que falla alguna queda amarilla con su motivo (`fila_varias_tarifas`, `fila_sin_unidad`,
`fila_orden_distinto`, `fila_otro_tributo`, `fila_tarifa_cero`…).

### Papel del modelo
Ninguno en la fila verde: el modelo solo aporta las páginas citadas que ubican la tabla. El valor
de cada fila sale del PDF, no del modelo.

### Interruptor y salida
- `TABLA_TARIFAS = False` hasta medir. Salida en `valores_<grupo>_completa.csv` no cambia; la tabla
  va a `tabla_tarifas_<grupo>.csv` (sha256, folio, código, actividad, tarifa_por_mil, semáforo,
  motivo).
- Comando: `motor tabla-tarifas --grupo <grupo>` (sin API).

## Medición (protocolo del Hito 2)
1. Construir y calibrar solo con `ajuste`: revisar a mano una muestra de filas verdes por
   documento y cada fila amarilla por orden distinto.
2. Congelar (`verde-congelado-v8`, tabla aparte).
3. Medir en `nuevos` y `nuevos2` (no usados para diseñar esto): muestra estratificada de filas
   verdes (por documento y por tipo de código), dos revisores ciegos que ven el folio y deciden
   código, actividad y tarifa. Un solo error en verde y no entra.
4. `prueba` no se toca.

## Riesgos
- Tablas con dos columnas de tarifas (por año, por rango): `varias` → amarillo.
- Tablas partidas entre páginas con la fila cortada: la b debería atraparlas; se miden aparte.
- Descripción mal limpiada: no cambia el código ni la tarifa, pero el revisor la juzga; si la
  actividad queda irreconocible, la fila es error.

## Calibración en `ajuste` (2026-12-04)

Seis rondas de revisión manual de filas verdes contra el texto del folio. Cada problema se volvió
una regla con su prueba (`tests/test_tabla_tarifas.py`):

1. Tenza: «5 por mes», «1 por día» (vendedores) leídos como por mil → `fila_unidad_no_por_mil`.
2. Actividad de la fila vecina en tablas de celdas altas (Zipacón, Barranquilla, Tausa) → la
   actividad también pasa la segunda lectura: sus palabras están en el tramo de texto plano de su
   código y empieza con la misma palabra (`fila_actividad_distinta`).
3. Encabezado de la tabla pegado a la primera fila y títulos en mayúsculas al final → se quitan.
4. Última fila que arrastra el parágrafo siguiente → corte en «Parágrafo/Artículo» numerado.
5. Una palabra suelta repetida («actividades») tomada como pie de página → los pies son líneas de
   dos palabras o más en el borde de la página.
6. El Roble: el texto plano junta las tarifas de varias filas («3.5 4.0 5.5 10.0») y la tarifa
   asignada era la de otra fila → el tramo debe tener **un solo** número con forma de tarifa.

Resultado congelado: 24 de 30 documentos con tabla (5 sin tabla con códigos, 1 en página
escaneada), **3.887 filas verdes** y 1.117 amarillas. Última ronda: 42/42 filas verdes correctas
(código, actividad y tarifa). Sin interruptor: la tabla va a `tabla_tarifas_<grupo>.csv` y no
cambia `valores_*`.
