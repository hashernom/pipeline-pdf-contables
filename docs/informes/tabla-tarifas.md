# Tabla de tarifas verificada fila por fila (Hito 3, camino B)

Fecha: 2026-12-04. Estado: **medida y aceptada**. Regla congelada en el tag `tabla-tarifas-v1`
(commit f2074eb). Diseño: `docs/superpowers/specs/2026-12-04-tabla-tarifas-verificada-design.md`.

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

## Límites y pendientes

- **Unidad en el texto del artículo:** es la mejora más grande a la vista, unas 4.400 filas
  amarillas. No hay documentos digitales sin usar para medirla limpia (`ajuste` no tiene casos).
  Habría que diseñarla en `nuevos` y medirla en `nuevos2`, o al revés, y decirlo así.
- **Tarifa 0 y «N/A»** quedan amarillas (convención sin experto).
- **«mensual»** junto a la tarifa: marcado para un experto (ver arriba).
- `prueba` no se tocó.
