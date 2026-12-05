# Hito 3: exploración de caminos para más verde (2026-12-04)

Regla de partida: `verde-congelado-v7`. Reparto de las 168 casillas de un documento nuevo
(promedio de `nuevos` y `nuevos2`, 73 documentos): verde 38,5; tarifas sin verde ~50; sin
extracción fuera de tarifas 24,9; «no» dudosos 20,8; genéricos y texto libre 13,7; motivos chicos
~20.

## Camino A: ausencia comprobada de un bloque no encontrado (descartado)

Idea: cuando el modelo no encuentra un bloque, poner `no` en sus campos sí/no y en su presencia y
darlos por verdes si el concepto no aparece en ningún artículo del ICA (la misma búsqueda de
ausencia de los `no`).

Simulación en `ajuste` (422 casillas sin extracción fuera de tarifas, 30 documentos):

- 218 son números, textos o genéricos: no tienen un `no` que comprobar (el oro pone `0` o vacío,
  convención sin decidir).
- Campos sí/no: 24 verdes (22 con oro `no`, 1 sin oro, **1 con oro `si`**: Vetas,
  `generacion_de_energia_ley_56_de_1981`), 101 amarillos.
- Presencia del bloque: 8 verdes (oro `no`), 71 amarillos.

Unas 32 casillas en 30 documentos (~1 por documento) y ya con un verde errado. No paga el riesgo
ni la medición. Lo que el modelo no encuentra suele ser un tema cuyas palabras sí aparecen en el
acuerdo (en otro contexto), y ahí la búsqueda de ausencia no puede decidir.
