# Revisión del oro del grupo de prueba — 2026-11-30

## Qué cambió y qué no

Lo que mejoró es la **medición**, no el motor. El modelo y sus respuestas son los mismos de
antes. Lo que se corrigió es el set de oro con que se lo compara: tenía errores que contaban
como fallos del modelo respuestas que eran correctas según el acuerdo. Las correcciones viven
en `motor/catalogo/oro_correcciones.csv`. El original (`datos/oro/set_de_oro.csv`) no se tocó.

## Resultado

| Corte | Oro original | Oro corregido | Corregido ajustado (IC 95 %) |
|---|---|---|---|
| Total | 83,7 % | 90,7 % | **88,0 %** (87,1–88,7) |
| Actividades No Sujetas | 86,0 % | 92,3 % | 89,4 % |
| Elementos del tributo | 85,8 % | 92,2 % | 89,4 % |
| Tarifas | 65,4 % | 77,4 % | 76,1 % |
| Semáforo verde | 87,3 % | 93,6 % | 90,7 % |
| Semáforo amarillo | 67,7 % | 80,1 % | 78,8 % |
| Sin extracción | 1,0 % | 1,0 % | 1,0 % |

Bloques todo correctos (sin ajustar): verde 55,7 % → 73,9 %; amarillo 24,0 % → 40,0 %.

El ajuste existe porque se revisaron todos los desacuerdos, pero solo una muestra de los
acuerdos. En esa muestra el oro estaba mal en el 4,0 % de los casos (45 de 1.134; IC 95 %
3,0–5,3 %). Se supone la misma tasa en los 4.704 acuerdos sin revisar y se descuentan esos
aciertos dudosos. La cifra honesta es la ajustada: **88,0 %**.

Comparación con el grupo de ajuste: 85,8 % ajustado. Prueba queda incluso algo por encima, así
que no hay señal de que los criterios se hayan acomodado al grupo de ajuste.

## Qué se revisó

| Hoja | Ítems | Sin cambio | Corregir | Duda |
|---|---|---|---|---|
| Actividades No Sujetas | 340 | 207 | 84 | 49 |
| Elementos del tributo | 1.424 | 980 | 397 | 47 |
| Tarifas | 504 | 286 | 110 | 108 |
| **Total** | **2.268** | **1.473** | **591** | **204** |

La revisión fue **ciega**: los revisores no vieron la respuesta del modelo, el semáforo ni si
el ítem era acuerdo o desacuerdo. Toda corrección a un valor distinto de `no` lleva evidencia
literal del acuerdo, verificada automáticamente en su página.

## Correcciones por regla

"Desacuerdo" = el modelo discrepaba del oro original (la corrección le da la razón). "Acuerdo" =
el modelo coincidía (la corrección lo vuelve fallo).

| Regla | Qué corrige | Desacuerdo | Acuerdo | Total |
|---|---|---|---|---|
| R01 | Concepto nombrado en el texto y el oro decía `no` | 178 | 8 | 186 |
| R10 | Tarifa mínima o máxima mal tomada de la tabla | 102 | 8 | 110 |
| R02 | Oro `si` para un concepto ausente del documento | 102 | 2 | 104 |
| R04 | Causación: facción del año frente a primer ingreso | 57 | 5 | 62 |
| R08 | Campos `otra` / `otros` | 26 | 13 | 39 |
| R07 | Sujetos en parágrafos o en artículos de otro tributo | 32 | 5 | 37 |
| R03 | Ley 1819 no citada en el artículo de base gravable | 25 | 2 | 27 |
| R05 | Ley 14 citada solo en el artículo de autorización | 18 | 2 | 20 |
| R11 | Concepto mencionado solo para negarlo | 6 | 0 | 6 |
| **Total** | | **546** | **45** | **591** |

Errores del oro más comunes:
- Modalidades del hecho generador ("directa o indirecta, permanente u ocasional, con o sin
  establecimiento") marcadas como `no`.
- Bases especiales que están en parágrafos o artículos que no se miraron: corredores de
  seguros, EPS/IPS, combustibles, energía de empresas no generadoras.
- Conceptos tomados del predial o de la retención en vez del ICA.
- Tarifas: una fila de otra sección, o una tarifa genérica para toda la sección en lugar del
  mínimo o el máximo.

## Controles de calidad

- **Elementos B se revisó dos veces.** Un control sobre 25 filas que el primer revisor había
  dejado sin cambio encontró errores claros pasados por alto en 4 (16 %). Se re-revisaron las
  685 filas «sin_cambio» y salieron 165 correcciones más.
- **Tarifas tuvo segunda lectura** de las correcciones en tablas por categorías propias, más
  una muestra de las tablas CIIU: 74 de 76 confirmadas y ninguna revertida.
- **Se pasaron a duda 17 correcciones:**
  - P0625 y P1264 (La Virginia): hay dos lecturas razonables;
  - las 14 de San Juan del Cesar: la tabla está desalineada en el texto extraído (R10);
  - P0969 (Alpujarra): la menos firme según el propio revisor.

## Límites

- Las 204 dudas se dejaron con el valor del oro original. Si alguna era un error, la cifra
  real está algo por encima.
- En Elementos A, en los bloques extensos (base especial «otra», tarifas, base presunta) solo
  se revisaron a fondo los ítems con indicio de error.
- Tarifas sigue en ~76 %. Gran parte de lo que falla son tablas que no están en el texto
  extraído o que tienen categorías propias del municipio. Es un problema del motor, no del oro.

## Convenciones sin regla (candidatas a enmienda de criterios-oro.md)

- Remisión genérica al art. 39 de la Ley 14 sin nombrar actividades: ¿cuenta como no sujeta?
- Actividades exentas frente a no sujetas, cuando el acuerdo solo tiene artículo de exentas.
- Margen bruto de combustibles sin separar mayorista y minorista.
- Recursos de EPS/IPS como base especial ("solo son gravables las primas de sobreaseguramiento").
- Período gravable definido como "número de meses del año".
- Filas genéricas ("demás actividades…") dentro de una sección de la tabla de tarifas.

## Qué sigue

Ahora la medición es confiable, así que las mejoras al motor ya se pueden medir contra este oro:

1. Evidencia literal verificada por cada `si`; si falta, el bloque baja a amarillo.
2. Verificar que la cita sea del ICA y no del predial u otro tributo.
3. Tarifas: extraer o hacer OCR de las tablas que no salen en el texto.
4. Aplicar los cambios de catálogo y prompt que salen de R03–R08.
