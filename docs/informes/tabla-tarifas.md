# Tabla de tarifas verificada fila por fila (Hito 3, camino B)

Fecha: 2026-12-04 (ronda 3: 2026-12-05). Estado: **medida y aceptada**. Vigente:
`tabla-tarifas-v3.1` (columnas de agrupación, ver «Ronda 3»). Antes: `tabla-tarifas-v2` (unidad de
la tabla). Antes: `tabla-tarifas-v1` (commit f2074eb). Diseño: `docs/superpowers/specs/2026-12-04-tabla-tarifas-verificada-design.md`.

## Qué es

La ficha suma una sección nueva: la tabla de tarifas del acuerdo, con una fila por actividad
(código tal como lo escribe el acuerdo, actividad, tarifa en por mil y folio). Un programa la lee
del PDF, sin el modelo. Cada fila es verde (comprobada por dos lecturas independientes del PDF) o
amarilla con su motivo. Las 168 casillas de la ficha y su cobertura no cambian. La tabla es
información nueva y se informa aparte.

Comando: `uv run motor tabla-tarifas --grupo <grupo>` → `datos/extraccion/tabla_tarifas_<grupo>.csv`.

## Calibración

Se hizo solo en `ajuste`, con seis rondas de revisión manual (detalle en el diseño). La última dio
42/42 filas verdes correctas.

## Medición en `nuevos` y `nuevos2`

Ninguno de los dos holdouts se usó para diseñar.

- **Muestra:** `motor/scripts/revision_tabla.py armar --grupos nuevos nuevos2 --nombre holdout
  --por-doc 5`, semilla 20261204. Hasta 5 filas verdes al azar por documento: **188 filas de 38
  documentos y 118 folios**. Lista ciega en `motor/catalogo/revision_tabla_holdout.csv`; la clave,
  aparte, en `datos/extraccion/`.
- **Revisión:** dos revisores Sonnet ciegos e independientes (A y B), en tres lotes cada uno. Cada
  revisor abrió el folio como imagen, buscó la fila con el código dado y anotó la actividad y la
  tarifa sin ver la lectura del programa. Decisiones en `motor/catalogo/decisiones_tabla_{A,B}_{1,2,3}.csv`.
- **Criterio de acierto:** la tarifa es numéricamente igual, y la actividad empieza con la misma
  palabra y comparte al menos la mitad de las palabras de la versión más corta.

| | Filas | Confirmadas por A y B | Desacuerdos | Errores |
|---|---|---|---|---|
| `nuevos` + `nuevos2` | 188 | **188** | 0 | 0 |

Precisión: **188/188**, cota inferior de Wilson al 95 % ≥ 98,0 %. Decisión: la tabla verificada
entra al producto.

Casos que los revisores anotaron. Ninguno es un error:

- **Tablas con dos columnas de código** (código municipal y CIIU) en San Rafael, Moniquirá,
  Miraflores, Cajamarca, Panqueba y Marsella. El código del programa coincide con una sola fila en
  alguna de las dos columnas. En Moniquirá, el 0812 es el CIIU de la fila de código municipal 113.
- **Errata del acuerdo:** Sevilla, folio 57, imprime el código 5311 donde iría 3511 («Generación de
  energía eléctrica»). El programa lo da tal como está impreso, que es lo correcto para una cita
  literal.
- **«10 X 1000 mensual»** en La Victoria, artículo 43, la tabla general del ICA. La tarifa es por
  mil; «mensual» se refiere al período. Se deja verde y queda **marcado para un experto**: si
  «mensual» cambiara la lectura, haría falta una regla para esa palabra.

## Cobertura

| Grupo | Documentos con tabla | Con alguna fila verde | Filas leídas | Verdes | % verde |
|---|---|---|---|---|---|
| `ajuste` (30 docs) | 24 | 21 | 5.004 | 3.887 | 77,7 % |
| `nuevos` (40 docs) | 33 | 21 | 7.433 | 3.214 | 43,2 % |
| `nuevos2` (40 docs) | 23 | 17 | 3.842 | 1.707 | 44,4 % |

En los holdouts, el motivo principal de amarillo es `fila_sin_unidad`: 3.025 filas en `nuevos` y
1.396 en `nuevos2`. Salen de 15 documentos con tablas grandes (Mutatá, Jesús María, Pueblo Rico,
La Ceja, Abejorral, Matanza, Galán, Murindó…) donde la unidad («por mil») no está en la celda ni
en el encabezado de la tabla, sino probablemente en el texto del artículo. En `ajuste` casi no
aparece, por eso la calibración no lo cubrió.

## Ronda 2: la unidad de la tabla (`tabla-tarifas-v2`)

**Qué faltaba.** En los holdouts, el amarillo principal era `fila_sin_unidad`: el programa no
encontraba la palabra que dice que la tarifa es «por mil». Hay cuatro situaciones:

1. **La unidad está en la celda, pero el lector no la ve:**
   - Pajarito: «12 por Mil.», con punto final;
   - Cucunubá: «4» y «x 1000» a la misma altura, guardados por el PDF como líneas distintas.

   Arreglo (`tarifas_ciiu._unidad_siguiente`): cuenta la altura de la palabra y no la línea del
   PDF, y no tiene en cuenta la puntuación.
2. **Encabezado de la columna partido en líneas cortas** (`_encabezado_partido`):
   - Guatapé: «TARIF / A POR / MIL»;
   - Pueblo Rico: «MILAJ / E X / 1000»;
   - Mutatá: «Tarifa / (x / 1.000)»;
   - Santa Rosa: una columna «MILAJE».

   Un «milaje» suelto en texto corrido no cuenta.
3. **Encabezado al pie de la página anterior a la primera fila** (Mutatá, Pueblo Rico):
   `tabla_tarifas.unidad_pagina_anterior`. Esa página no tiene filas; si las tuviera, sería parte
   de la tabla. Las condiciones son:
   - solo cuenta lo escrito después de su último «Artículo N»;
   - solo «por mil», y nunca si hay un «%»;
   - nunca si la página de la tabla abre un artículo antes de la primera fila.
4. **Sin unidad en ningún lado** (La Ceja, Abejorral, Jesús María, Tibacuy): siguen en amarillo.
   Suponer «por mil» por el rango legal sería una decisión tributaria. Queda **para un experto**.

**Cómo se diseñó y midió.** `ajuste` casi no tiene estos casos, así que la regla se diseñó con
`nuevos` (diez pruebas nuevas) y se congeló en el tag `tabla-tarifas-v2` antes de recalcular
`nuevos2`.

- **Sin cambios donde no debía haberlos:** `ajuste` queda igual (3.887 verdes, ninguno nuevo ni
  perdido) y no se pierde ningún verde en ningún grupo.
- **Medición limpia en `nuevos2`:** solo cambió Galán (421 filas verdes nuevas; encabezado «Tarifa
  por Mil» en el folio 42 y la tabla sigue hasta el 75). Se revisaron 60 filas al azar, con dos
  revisores ciegos con instrucción expresa de comprobar la unidad: **60/60** (Wilson ≥ 94,0 %).
  Decisiones en `motor/catalogo/decisiones_tabla_unidad_n2_{A,B}.csv`.
- **Control en `nuevos`** (el grupo del diseño, así que no es una medición limpia): 31 filas, 5
  por documento de los 7 que cambiaron, mismos revisores. Resultado **31/31**. Los revisores
  hallaron la unidad donde la encontró el programa (celda, encabezado o folio anterior).
  Decisiones en `motor/catalogo/decisiones_tabla_unidad_n1_{A,B}.csv`.

Las dos muestras salen de `revision_tabla.py armar … --base v1`, que toma solo las filas que
pasaron a verde.

**Cobertura v2:**

| Grupo | Docs con tabla | Con alguna fila verde | Filas | Verdes v1 | Verdes v2 | % v2 |
|---|---|---|---|---|---|---|
| `ajuste` | 24 | 21 | 5.004 | 3.887 | 3.887 | 77,7 % |
| `nuevos` | 33 | 26 | 7.433 | 3.214 | **4.120** | 55,4 % |
| `nuevos2` | 23 | 18 | 3.842 | 1.707 | **2.128** | 55,4 % |

**Anotado por los revisores, sin error:** en Siachoque el encabezado dice «Tarifa mensual» y la
celda «6 por mil.». Es el mismo caso de «mensual» que La Victoria: queda marcado para un experto.

## Ronda 3: columnas de agrupación y tipo (`tabla-tarifas-v3`, `v3.1`)

**Problema.** Algunas tablas traen, además del código y la descripción, una columna de agrupación
(un número que se repite en muchas filas, como «105» o «201») y a veces una de tipo («Comercial»,
«Servicios»):

- **Mutatá** (`nuevos`): CÓDIGO | DESCRIPCIÓN | AGRUPACIÓN | TARIFA. En la mayoría de los folios el
  lector tomaba la columna «105» como la de códigos, porque arma filas sin dudas (las filas de
  título también tienen agrupación y tarifa). 514 filas quedaban amarillas por `fila_orden_distinto`.
  En el folio 29, donde sí acertaba, la actividad arrastraba el «105» al final.
- **Santa Rosa de Osos** (`nuevos`): TIPO | AGRUPACIÓN | CÓDIGO | DESCRIPCIÓN | MILAJE. La actividad
  empezaba con «Comercial 201», y 127 filas quedaban amarillas por `fila_actividad_distinta`.
- **Miraflores** (`nuevos`): la celda está centrada y el número de agrupación quedaba en medio de la
  actividad («… dentro del 302 establecimiento») o al final.

**Arreglo** (sin modelo, en `tarifas_ciiu.leer_filas` y `tabla_tarifas.comprobar`):

1. Una columna de códigos cuyos valores se repiten (menos de la mitad son distintos) se descarta
   **si hay otra columna de códigos que no se repite**. En ese caso sus valores quedan anotados como
   la agrupación de cada fila. Si no hay otra, se queda como antes: en Guateque y Bolívar los códigos
   son grupos de tarifa, y las filas siguen en amarillo por código repetido.
2. La tabla verificada quita de la actividad el valor de agrupación de la fila, esté donde esté, y la
   palabra de tipo pegada delante cuando la tabla tiene columna de tipo (tres filas o más con
   «Comercial 201», «Servicios 304», etc.).
3. Una sigla entre paréntesis al final («(RPM)», «(RAI)») ya no se confunde con un título en
   mayúsculas. Antes se borraba en una docena de documentos.

Las dos lecturas independientes (coordenadas y orden del texto plano) siguen igual: el arreglo solo
cambia qué columna es la de códigos y limpia la actividad.

**Cómo se diseñó y midió.** Se diseñó con `nuevos` (Mutatá, Santa Rosa y Miraflores). La v3 se
congeló (tag `tabla-tarifas-v3`) antes de recalcular `nuevos2`. Al recalcular apareció un efecto no
deseado: en `nuevos2` desaparecían de la tabla Bolívar (53 filas, todas amarillas) y dos folios de
Guateque (35 filas, una verde). La causa era que descartaba la columna repetida aunque no hubiera
otra. Se corrigió en la v3.1 (punto 1, tag `tabla-tarifas-v3.1`). Esa corrección solo devuelve esas
páginas a como estaban en la v2 y no agrega verdes. Se dice aquí para que se sepa que `nuevos2` se
miró una vez antes de la versión final, aunque sin revisar ningún verde.

- **Sin pérdidas indebidas:** en `ajuste` y `nuevos2` no se pierde ningún verde ni ninguna fila. En
  `nuevos` se pierden 4 verdes de Marsella, y es correcto: al leer bien el folio 30, el programa ve
  que esos códigos aparecen en otra sección con otra tarifa y los deja amarillos por
  `fila_codigo_repetido`.
- **Medición limpia en `nuevos2`:** 31 filas al azar entre las que pasaron a verde o cambiaron de
  actividad respecto de la v2 (Panqueba, donde la agrupación iba pegada a la actividad, y Galán).
  Hubo dos revisores ciegos. Resultado: **31/31** (Wilson ≥ 89,0 %). El grupo trae pocos casos y casi
  todos son de un documento.
- **Control en `nuevos` y `ajuste`** (no limpio, porque `nuevos` es el grupo del diseño): 50 filas,
  hasta 8 por documento, con los mismos revisores. Resultado: **50/50** (Wilson ≥ 92,9 %). En
  Guatapé, un revisor no buscó la unidad. El otro la ubicó y se comprobó en el texto: columna «TARIFA
  POR MIL» del artículo 144, sin otro artículo antes del folio de la fila.
- Listas y decisiones: `motor/catalogo/revision_tabla_agrupacion_{n2,ctl}.csv` y
  `decisiones_tabla_agrupacion_{n2,ctl}_{A,B}.csv`. Las muestras salen de `revision_tabla.py armar
  … --base v2`.

**Cobertura v3.1:**

| Grupo | Docs con tabla | Con alguna fila verde | Filas | Verdes v2 | Verdes v3.1 | % v3.1 |
|---|---|---|---|---|---|---|
| `ajuste` | 24 | 21 | 5.004 | 3.887 | 3.896 | 77,9 % |
| `nuevos` | 33 | 27 | 7.434 | 4.120 | **4.629** | 62,3 % |
| `nuevos2` | 23 | 18 | 3.842 | 2.128 | 2.135 | 55,6 % |

Además, unas 700 filas que ya eran verdes quedaron con la actividad limpia: sin el número de
agrupación y con la sigla recuperada.

## Límites y pendientes

- **Unidad:** hecha en la v2 (ver arriba). Quedan amarillas por falta de unidad 1.429 filas en
  `nuevos` y 902 en `nuevos2`, de tablas que no dicen la unidad en ningún lado.
- **Columnas de agrupación y tipo:** hechas en la v3.1 (ver arriba).
- **Motivos de amarillo que siguen** (v3.1): en `nuevos`, `fila_orden_distinto` 443,
  `fila_sin_codigo` 441 y `fila_varias_tarifas` 126; en `nuevos2`, `fila_sin_codigo` 245,
  `fila_orden_distinto` 193 y `fila_codigo_repetido` 127.
- **Tarifa 0 y «N/A»** quedan amarillas (convención sin experto).
- **«mensual»** junto a la tarifa: marcado para un experto (ver arriba).
- `prueba` no se tocó.
