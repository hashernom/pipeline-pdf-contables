# Tabla de tarifas verificada fila por fila (Hito 3, camino B)

Fecha: 2026-12-04 (rondas 3 a 6 y limpieza: 2026-12-05). Estado: **medida y aceptada**. Vigente:
`tabla-tarifas-v6` (membrete o pie pegado a la actividad, ver «Ronda 6»). Antes:
`tabla-tarifas-v5.1` (v5 sin membretes ni pies de página en la lista, ver «Limpieza»; el verde es
el de la v5). Antes: `tabla-tarifas-v5` (códigos de 5 cifras, ver «Ronda 5»). Antes: `tabla-tarifas-v4` (orden en el
texto plano, ver «Ronda 4»). Antes: `tabla-tarifas-v3.1` (columnas
de agrupación, ver «Ronda 3»). Antes: `tabla-tarifas-v2` (unidad de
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

## Ronda 4: orden en el texto plano (`tabla-tarifas-v4`)

**Problema.** `fila_orden_distinto` era el primer motivo de amarillo en `nuevos` (443 filas) y en
`ajuste` (299). La segunda lectura pedía que, entre el código de la fila y el siguiente, el texto
plano trajera un solo número con forma de tarifa y que fuera el de la fila. En unas 400 de las 443
filas había más de un número, y la tarifa de la fila era uno de ellos. Los otros eran:

- el número de un título de la clasificación: «7 División 06. Extracción de petróleo…» (Támesis,
  Entrerríos);
- el multiplicador de la unidad: «7 X 1.000» se lee como 7 y 1 (Chinú, Sucre);
- el título del grupo del código siguiente: «7 52 Extracción de carbón lignito» antes del 520
  (Fusagasugá);
- la tarifa de una fila sin código del mismo valor: «…silvicultura 105 7 Pesca y acuicultura Pesca
  105 7» (Mutatá, título de grupo con tarifa; Miraflores, fila «SD»).

**Regla (v4, diseñada con `nuevos` y `ajuste`).**

1. No cuentan como tarifa: el número después de «División», «Grupo», «Sección» o «Clase»; el «1.000»
   (o «1000», «mil») después de «x» o «por»; y, solo después de la primera tarifa del tramo, un
   número de dos cifras que es el comienzo del código siguiente y va seguido de palabras.
2. La fila pasa si queda al menos un número y **todos valen lo mismo que la tarifa de la fila**.
   Si el texto plano trae tarifas distintas en el tramo, no se sabe cuál es la de la fila y sigue
   amarilla. Si todas valen lo mismo, la de la fila es esa, sea cual sea. Es igual de exigente que
   antes frente a un error del lector: si el lector hubiera tomado la tarifa de otra fila, la
   verdadera aparecería en el tramo con otro valor.

Se probó primero exigir, además, las tarifas de las filas sin código que el lector arma entre las
dos. Se descartó en el diseño: esas filas a veces son pies de página («Página 26 de…») con números
que no son tarifas, y se perdían 33 verdes en `nuevos`.

Cambia una prueba vieja: «201 Venta de víveres del decreto 7 de 2001 7» con tarifa 7 antes era
ambiguo; ahora pasa, porque los dos números valen 7. El caso con dos valores distintos sigue
amarillo.

**Medición.** Regla congelada en el commit c656e76 (tag `tabla-tarifas-v4`) antes de recalcular
`nuevos2`.

- **Sin pérdidas:** en los tres grupos no se pierde ningún verde ni cambia ninguna actividad.
- **Medición limpia en `nuevos2`:** las 84 filas que pasaron a verde (Socorro 51, Cajamarca 17,
  Casabianca 14, Panqueba 1, Galán 1), todas, con dos revisores ciegos en dos lotes cada uno.
  Resultado: **84/84** confirmadas por los dos (Wilson ≥ 95,6 %).
- **Control en `nuevos` y `ajuste`** (no limpio, porque son los grupos del diseño): 47 filas, hasta
  3 por documento. Resultado: **47/47** (Wilson ≥ 92,4 %). 46 las confirman los dos. En una
  (Miraflores, 5519, folio 39) un revisor anotó la actividad de la fila 5630, dos renglones más
  abajo. Se adjudicó con la imagen: el programa tiene razón («Los centros de convenciones. (ley
  1558 de 2012)», 6 por mil). El Roble trae cuatro columnas por tamaño de empresa; en las filas que
  pasaron a verde las cuatro valen lo mismo, y los dos revisores las dieron por buenas.
- Listas y decisiones: `motor/catalogo/revision_tabla_orden_{n2,ctl}.csv`,
  `decisiones_tabla_orden_n2_{A1,A2,B1,B2}.csv`, `decisiones_tabla_orden_ctl_{A,B}.csv` y
  `adjudicacion_tabla_orden_ctl.csv`. Las muestras salen de `revision_tabla.py armar … --base v31`.

**Cobertura v4:**

| Grupo | Filas | Verdes v3.1 | Verdes v4 | % v4 |
|---|---|---|---|---|
| `ajuste` | 5.004 | 3.896 | 4.102 | 82,0 % |
| `nuevos` | 7.434 | 4.629 | **4.933** | 66,4 % |
| `nuevos2` | 3.842 | 2.135 | 2.219 | 57,8 % |

Detalle de forma que no cambia la cifra: en San Antonio (`ajuste`) y Cajamarca (`nuevos2`) la
actividad empieza con la agrupación «101-02» (con guion). Ya pasaba antes en filas verdes; queda
para una ronda de limpieza.

## Ronda 5: códigos de 5 cifras (`tabla-tarifas-v5`)

**Problema.** `fila_sin_codigo` era el segundo motivo de amarillo en `nuevos` (441 filas). Se
miraron sus filas y son de tres clases:

- **pies y encabezados de página** que el lector toma por fila («Página de 217», «PAG.»,
  «ACUERDO MUNICIPAL NO. DE 2022»): no son filas de la tabla;
- **títulos de grupo sin código** con tarifa (Mutatá: «Pesca 105 7»): no tienen código, así que
  no pueden ser una fila de la ficha;
- **filas con código de 5 cifras**, el CIIU con una subclase municipal («18201», «40101»,
  «10201»), mezcladas con códigos de 4 cifras en la misma columna (El Santuario, Guatapé, San
  Antonio). El lector solo aceptaba 3 o 4 cifras. La tarifa de esas filas quedaba suelta, sin
  código, y su actividad se perdía.

Solo la tercera clase puede volverse verde.

**Regla (v5, diseñada con `nuevos` y `ajuste`).** En la tabla verificada, un número de 5 cifras
es código si forma columna con los códigos de 3 o 4 cifras: una columna hecha solo de números de
5 cifras no cuenta, porque pueden ser valores en pesos. El paso 3 (rango por sección, apagado) no
cambia: la opción `cinco_cifras` solo la usa la tabla verificada. Todo lo demás sigue igual: la
fila de 5 cifras pasa por las mismas comprobaciones (orden en el texto plano, unidad, actividad).

**Medición.** Regla congelada en el commit a7987a0 (tag `tabla-tarifas-v5`) antes de recalcular
`nuevos2`.

- **Pérdidas, las dos hacia amarillo:** una en `nuevos` (Guatapé 4741, folio 75: con las filas
  nuevas, el lector le suma el número de página «75» como segunda tarifa) y una en `nuevos2`
  (Casabianca 1741: `fila_orden_distinto`). Ninguna actividad cambia.
- **Medición limpia en `nuevos2`:** pasaron a verde 158 filas (Cajamarca 69, Casabianca 67 y
  California 22, un documento donde antes no se encontraba la tabla). Se revisaron 82, hasta 30
  por documento y las 22 de California, con dos revisores ciegos en dos lotes cada uno.
  Resultado: **82/82** (Wilson ≥ 95,5 %), 81 confirmadas por los dos. En una (Cajamarca, 51391,
  folio 19) un revisor anotó otra fila. Se adjudicó con la imagen: el programa tiene razón
  («206-01 Ventas de joyas», 7,0).
- **Control en `nuevos` y `ajuste`** (no limpio): 45 filas, 15 por documento (Guatapé, El
  Santuario, San Antonio). Resultado: **45/45** (Wilson ≥ 92,1 %), todas confirmadas por los dos.
- Listas y decisiones: `motor/catalogo/revision_tabla_cinco_{n2,ctl}.csv`,
  `decisiones_tabla_cinco_n2_{A1,A2,B1,B2}.csv`, `decisiones_tabla_cinco_ctl_{A,B}.csv` y
  `adjudicacion_tabla_cinco_n2.csv`. Las muestras salen de `revision_tabla.py armar … --base v4`.

**Cobertura v5:**

| Grupo | Filas | Verdes v4 | Verdes v5 | % v5 | Sin código v4 → v5 |
|---|---|---|---|---|---|
| `ajuste` | 5.004 | 4.102 | 4.173 | 83,4 % | 160 → 97 |
| `nuevos` | 7.433 | 4.933 | **5.069** | 68,2 % | 441 → 308 |
| `nuevos2` | 3.865 | 2.219 | **2.376** | 61,5 % | 245 → 116 |

Las filas sin código que quedan son casi todas pies de página y títulos de grupo. No dañan el
verde, pero ensucian la lista que verá el estudiante: quitarlas de la ficha es una limpieza
pendiente.

## Limpieza: membretes y pies de página (`tabla-tarifas-v5.1`)

**Problema.** El lector arma filas sin código con el membrete o el pie de la página: «Página 18
de 57» sale como una fila «Página de 57» con tarifa 18; «FECHA: ABRIL 28» como «ABRIL» con 28;
el número de página suelto «37» como una fila vacía con tarifa 37. Son amarillas y no tocan el
verde, pero el estudiante las vería en la lista.

No todas las filas sin código son basura: hay segundas tablas sin códigos (Jericó, Taraira, La
Victoria: «x 1000» con tarifas 5, 8, 10), títulos de grupo con tarifa (Mutatá: «Pesca 105 7») y
celdas de tarifa sueltas al borde de la página. Esas se quedan, amarillas.

**Regla (diseñada con `nuevos` y `ajuste`).** Una fila sin código sale de la lista solo si se
prueba que es membrete o pie:

- tiene alguna palabra, y todas sus palabras y números están en una línea de las diez primeras o
  las diez últimas de la página que se repite (con otros números) en tres páginas o más del
  documento y tiene una palabra que no es de unidades («Página 18 de 57», «Versión: 01»,
  «ACUERDO No. 22 DE 2017 página 26», la dirección de la alcaldía). «7 X 1000» o «6 por mil»
  repetidos al borde de varias páginas son celdas de la tabla y no cuentan;
- o es solo un número igual al folio, y en tres páginas seguidas el borde trae el folio.

Con la primera versión, un número suelto contaba si seguía cualquier numeración en tres páginas
seguidas. Se descartó: en Mutatá (8, 9, 10) y Santa Bárbara (4, 5, 6) las tarifas suben de página
en página e imitan una numeración. Por eso solo vale la numeración igual al folio.

**Comprobación.** La regla no cambia ninguna fila con código: en los tres grupos las filas con
código son idénticas a las de la v5, y el verde también (4.173, 5.069 y 2.376 filas). Se listaron
todas las filas quitadas con la línea de la página que las respalda. En `nuevos2`, que no se usó
para diseñar, salen 39, todas pies o membretes: Moniquirá «Página N de 13» (13), Casabianca
«ABRIL 28» y número de página (22), Guateque «ACUERDO No. 22 DE 2017 página N» (2), la dirección
de Capitanejo (1) y el número de página de Cajamarca (1).

| Grupo | Filas v5 → v5.1 | Sin código v5 → v5.1 | Quitadas | Verdes (sin cambio) | % verde v5.1 |
|---|---|---|---|---|---|
| `ajuste` | 5.004 → 5.001 | 97 → 94 | 3 | 4.173 | 83,4 % |
| `nuevos` | 7.433 → 7.273 | 308 → 148 | 160 | 5.069 | 69,7 % |
| `nuevos2` | 3.865 → 3.826 | 116 → 77 | 39 | 2.376 | 62,1 % |

El porcentaje de verde sube solo porque la lista tiene menos filas: no hay filas verdes nuevas.

## Ronda 6: membrete o pie pegado a la actividad (`tabla-tarifas-v6`)

**Problema.** `fila_actividad_distinta` era el primer motivo de amarillo en `ajuste` (217) y el
sexto en `nuevos` (103). La causa más común: el lector pega a la última fila de la página el pie
(dirección, teléfono, correo, lema de la alcaldía: Támesis, Páez, Sutatausa, Pueblo Rico, Mutatá,
Marsella, Miraflores, Vegachí, El Peñón) y a la primera el membrete. Esas palabras no están en
el tramo de la fila en el texto plano y la fila queda amarilla aunque actividad y tarifa estén
bien. Otras causas, que siguen amarillas: el número de grupo en medio de la actividad («… y 102
tubérculos», El Peñón) y tablas con la actividad antes del código (Santa Bárbara, Tausa).

**Regla (v6, diseñada con `nuevos` y `ajuste`).**

- **Líneas de membrete o pie:** entre las diez primeras o las diez últimas de la página, repetidas
  (con otros números) en tres páginas o más y en al menos un tercio de las páginas del documento,
  con alguna palabra que no es de unidades; o una sola palabra que es dirección web o correo. El
  tercio hace falta porque en un acuerdo largo (Medellín, 142 folios) la tabla del CIIU se repite
  y sus líneas no son pie: con solo «tres páginas» se cortaban actividades reales.
- **Corte:** las líneas enteras de membrete al comienzo de la actividad se quitan; al final, la
  actividad se corta donde empieza una línea de pie (entera, o sus tres primeras palabras si la
  actividad se acaba antes), y se quitan las rayas de relleno («_____») y el número de la página
  que quedan colgando.
- **Protección:** si el corte del final rescata una fila que sin él no estaba respaldada, la fila
  queda amarilla (`fila_actividad_incompleta`) cuando la actividad termina en «de», «y», «no»,
  coma o paréntesis abierto, o cuando la página siguiente trae, antes de su primer código, texto en
  minúsculas que puede ser su continuación (la fila puede seguir en la otra hoja: Marsella, «…
  bolsos de mano y artículos»). Las filas que ya estaban respaldadas no pasan por la protección y
  siguen como antes.

**Medición.** Regla congelada en el commit c955958 (tag `tabla-tarifas-v6`) antes de recalcular
`nuevos2`. Esta vez se pidió a los revisores la actividad **completa**, aunque siga en el folio
siguiente, y además de `medir` se comparó palabra por palabra que a la del programa no le falte ni
le sobre nada.

- **Filas que ya eran verdes:** ninguna cambia de color en los tres grupos; una cambia de texto, a
  mejor (Sucre 4111: se quita el «411» que quedaba tras el membrete).
- **Medición limpia en `nuevos2`:** pasaron a verde 27 filas (Socorro, Panqueba, Cajamarca,
  Almeida, Galán) y 13 quedaron `fila_actividad_incompleta`. Se revisaron las 27 con dos
  revisores ciegos: **27/27** (Wilson ≥ 87,5 %), todas confirmadas por los dos. Ninguna actividad
  sigue en el folio siguiente. Palabra por palabra, una diferencia de forma: Cajamarca 399, el PDF
  dice «Otras actividades industriales NCP» y la regla anterior de títulos en mayúsculas al final
  quita «NCP» (misma actividad; pendiente abajo).
- **Control en `nuevos` y `ajuste`** (no limpio): 36 filas, hasta 3 por documento. Resultado:
  **36/36** (Wilson ≥ 90,4 %), todas confirmadas por los dos y sin diferencias palabra por palabra.
- Listas y decisiones: `motor/catalogo/revision_tabla_pie_{n2,ctl}.csv` y
  `decisiones_tabla_pie_{n2,ctl}_{A,B}.csv`. Las muestras salen de `revision_tabla.py armar …
  --base v51`.

**Cobertura v6:**

| Grupo | Filas | Verdes v5.1 | Verdes v6 | % v6 | Actividad distinta v5.1 → v6 | Incompleta v6 |
|---|---|---|---|---|---|---|
| `ajuste` | 5.001 | 4.173 | 4.193 | 83,8 % | 217 → 162 | 35 |
| `nuevos` | 7.273 | 5.069 | **5.118** | 70,4 % | 103 → 21 | 33 |
| `nuevos2` | 3.826 | 2.376 | **2.403** | 62,8 % | 115 → 75 | 13 |

## Límites y pendientes

- **Unidad:** hecha en la v2 (ver arriba). Quedan amarillas por falta de unidad 1.429 filas en
  `nuevos` y 902 en `nuevos2`, de tablas que no dicen la unidad en ningún lado.
- **Columnas de agrupación y tipo:** hechas en la v3.1 (ver arriba).
- **Orden en el texto plano:** hecho en la v4 (ver arriba). Quedan 124 filas en `nuevos`, sobre
  todo tramos con tarifas distintas (filas que el lector no arma, como el 1083 de Páez) y última
  fila de la página seguida de parágrafos con números.
- **Códigos de 5 cifras:** hechos en la v5 (ver arriba).
- **Membretes y pies de página:** quitados en la v5.1 (ver arriba). Las filas sin código que
  quedan (148 en `nuevos`, 77 en `nuevos2`) son títulos de grupo, segundas tablas sin códigos y
  celdas sueltas: se quedan amarillas porque pueden traer información.
- **Membrete o pie pegado a la actividad:** hecho en la v6 (ver arriba). Quedan en
  `fila_actividad_distinta` el número de grupo en medio de la actividad (El Peñón) y las tablas con
  la actividad antes del código (Santa Bárbara, Tausa), donde la descripción queda del otro lado
  del código en el texto plano.
- **Detalles de forma en verdes** (misma actividad, tarifa correcta): la regla de títulos en
  mayúsculas al final quita una sigla «NCP» (Cajamarca 399); y el código de grupo de la columna
  vecina queda a veces dentro de la actividad («… otros productos 205 alimenticios…», Panqueba;
  «101-02 …», San Antonio). Para la ficha del estudiante conviene limpiarlos.
- **Motivos de amarillo que siguen** (v6): en `nuevos`, `fila_sin_unidad` 1.429,
  `fila_sin_codigo` 148, `fila_varias_tarifas` 128 y `fila_orden_distinto` 117; en `nuevos2`,
  `fila_sin_unidad` 902, `fila_codigo_repetido` 129, `fila_orden_distinto` 82 y `fila_sin_codigo`
  77; en `ajuste`, `fila_actividad_distinta` 162, `fila_sin_tarifa` 130 y `fila_varias_tarifas`
  102.
- **Tarifa 0 y «N/A»** quedan amarillas (convención sin experto).
- **«mensual»** junto a la tarifa: marcado para un experto (ver arriba).
- `prueba` no se tocó.
