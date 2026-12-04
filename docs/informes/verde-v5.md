# Regla `verde-congelado-v5` (Hito 2, paso 6): artículo «paraguas»

Fecha: 2026-12-04. Estado: **vigente** (reemplaza a la v4, `docs/informes/verde-v4.md`).

## Qué cambia

`ARTICULO_PARAGUAS` en `motor/src/motor/verde_verificado.py`. Muchos acuerdos reúnen los
elementos del ICA en un solo artículo («ELEMENTOS DEL IMPUESTO DE INDUSTRIA Y COMERCIO»,
«ELEMENTOS DEL TRIBUTO», «AUTORIZACIÓN LEGAL», «El impuesto de industria y comercio autorizado
por…»). Antes, un `si` citado de ese artículo quedaba amarillo (`articulo_de_otro_elemento`)
porque el título no nombra el elemento. Ahora cuenta como artículo del elemento, solo en hecho
generador, sujeto pasivo, causación del ingreso y período gravable, y nunca si el título nombra
otro tributo. Siguen todas las demás comprobaciones (cita literal, concepto en la cita, ICA).
No se aplica a base gravable especial, cuyo criterio exige que el título diga «especial».

## Calibración en `ajuste`

`scripts/calibrar_regla.py --bandera ARTICULO_PARAGUAS`: 77 verdes nuevos, 0 perdidos.
53 coinciden con el oro corregido, 0 distintos, 24 sin oro comparable: los 24 correctos en
revisión ciega (un revisor que decidía el valor sin ver el del modelo).

## Medición

Ya no quedan documentos digitales sin usar (9 de 638), así que la v5 se midió en los holdouts
`nuevos` (40 documentos) y `nuevos2` (33), que no se usaron para diseñar esta regla. Base: los
valores con la v4 (`valores_<holdout>_completa_v4.csv`). Se revisaron **todos** los verdes
nuevos, no una muestra, con dos revisores Sonnet ciegos e independientes por lote.

| Holdout | Verdes nuevos | Correctos | Wilson 95 % | Acuerdo A–B |
|---|---|---|---|---|
| `nuevos` | 83 | 83 | ≥ 95,6 % | 83/83 |
| `nuevos2` | 23 | 23 | ≥ 85,7 % | 23/23 |
| **Total** | **106** | **106** | **≥ 96,5 %** | 106/106, sin dudas |

Decisión: **cero verdes errados → la v5 queda vigente.**

Archivos: listas `motor/catalogo/revision_nuevos_delta.csv` y `revision_nuevos2_delta.csv`
(la lista de la v4 quedó en `revision_v4_nuevos2_delta.csv`); decisiones
`decisiones_nuevos_delta_{A,B}_{1,2}.csv` y `decisiones_nuevos2_{A,B}_2.csv`.

## Cobertura verde

| Grupo | v3 | v4 | v5 |
|---|---|---|---|
| `ajuste` (5.040 valores) | 24,9 % | 26,1 % | **27,6 %** |
| `nuevos` (6.720) | — | 21,6 % | **22,8 %** |
| `nuevos2` (5.544) | 20,7 % | 21,2 % | **21,6 %** |

Casi todos los documentos medidos tienen texto digital (29 de 30 en `ajuste`, 32 de 33 en
`nuevos2`): la cobertura baja no viene del OCR. El techo lo ponen las tarifas (casi un tercio
de los valores, 0 % verde) y los textos libres y números, que no son verdes por regla.

## Límites

- Volver a usar `nuevos` y `nuevos2` es válido para esta regla, pero no para ajustarla: si
  hubiera fallado no se podía corregir mirando esos documentos y medir otra vez en ellos.
- Para la próxima regla no hay holdout fresco: hay que decidir cómo medirla.
