# Estudio de los «no» dudosos (`concepto_en_documento`) con la regla v6

Fecha: 2026-12-04. Grupo: `ajuste`. Resultado: **no hay una señal determinista segura; quedan en
amarillo.** Ningún cambio de código.

## Cifras

742 valores `no` en amarillo porque la palabra del campo aparece en un artículo del ICA que no es de
trámite. Contra el oro corregido: 461 correctos, **48 errados** (el modelo dijo `no` y el oro dice
`si`), 233 sin oro comparable. Ningún bloque sale limpio (sujetos pasivos 12/206 errados, base
gravable especial 14/94, periodo gravable 2/38, causación del ingreso 1/34).

## Qué se buscó

1. **Dónde cae la palabra en los 48 errados.** Casi siempre en el artículo que regula ese
   elemento: sujeto pasivo (cuentas de participación, sucesiones ilíquidas), hecho generador
   (realización indirecta, forma ocasional), base gravable especial (gas propano, cooperativas),
   territorialidad (uso de las TIC). Es justo donde el modelo se equivoca.
2. **Número de apariciones.** No separa: hay errados con una sola aparición (empresas
   unipersonales en Purísima, predios rurales en Gámbita, TIC en Firavitoba y Aquitania).
3. **Títulos de artículos generales** (lista de tributos del municipio, principios,
   administración de los tributos, ámbito, imposición de tributos, emplazamientos, remisión de
   deudas y otros procedimientos fuera de `_TITULO_TRAMITE`). Simulación: un `no` pasaría a verde
   solo si todas las apariciones caen en esos títulos. Da 8 verdes nuevos (5 correctos según el oro,
   3 sin oro), 12 si se suma el texto antes del primer artículo. Son +0,2 puntos de cobertura, lo
   que no paga una medición con dos revisores. Además, el texto sin título no es fiable: en
   Buenavista el lector no detecta artículos y todo el documento queda sin título.
4. **Ya descartado en el diseño de los pasos 2 y 4:** contar también los títulos de otros
   elementos del ICA dio 87 verdes nuevos y 2 errados
   (`docs/superpowers/specs/2026-12-03-pasos-2-y-4-design.md`).

## Conclusión

La palabra aparece en muchos artículos a la vez (mediana de 8 apariciones por valor; 10 en los errados), y los
elementos del ICA se regulan en artículos de otros temas. Un programa que solo mira títulos no
distingue el «no» correcto del descuido del modelo. Estos valores siguen en amarillo.

## Segunda pregunta para los no encontrados (camino descartado)

`motor extraer --segundo-intento-rojos` re-pregunta los bloques que el modelo dio por no
encontrados (120 bloques en `ajuste`, ≤ 240 llamadas, techo de 11,22 USD de referencia). De los
422 valores sí/no sin extracción, 413 no tienen nada en el oro (el elemento no está en el
acuerdo) y solo 8 son `si` que el modelo se saltó. No se corrió.
