# Handoff: cierre del Hito 2 y Hito 3 en curso (tabla de tarifas verificada v2) — 2026-12-04, PC Kubuntu

Léelo entero antes de seguir, junto con `AGENTS.md`. Es el estado al cerrar la sesión del
2026-12-04. Los handoffs anteriores (`2026-12-03-hito2-pasos-2-y-4.md` y los previos) cuentan cómo
se llegó a la v6.

## 0. Cómo trabajar con este usuario (léelo primero)

- **Todo lo que ve el usuario va en español simple y amable**, sin jerga técnica. Antes de pedirle
  que apruebe algo, explícale qué cambia y por qué (memorias `responder-en-espanol` y
  `explicar-sin-tecnicismos`).
- **No tiene conocimiento tributario.** Las dudas de dominio las decide el agente con la opción
  conservadora (la que **no** agrega verde), las explica y las deja marcadas para un experto. No
  le preguntes cosas de derecho tributario. Sí decide lo de producto (qué ve el estudiante).
- **Visión del producto** (la dijo en esta sesión y está en la memoria
  `producto-motor-para-estudiantes`): no se entregan resultados ya resueltos sobre el corpus. Se
  lleva el motor a su máxima funcionalidad confiable para que un estudiante suba **su propio PDF**
  y obtenga la ficha. Lo que importa es qué tan bien sale un PDF nuevo, no el corpus.
- **Plan general acordado:** primero el Hito 3 (mejorar la extracción) y después un hito de
  producción. El usuario dijo «hagamos todo lo que propones, pero aún no»: el hito de producción
  todavía no se empieza.
- El usuario suele charlar mientras el agente trabaja («sigue construyendo, solo estoy
  charlando»): contesta y sigue.

## 1. Dónde estamos

| Pieza | Estado | Tag | Informe |
|---|---|---|---|
| Semáforo de las 168 casillas | **`verde-congelado-v7` vigente**; Hito 2 cerrado | `verde-congelado-v7` | `docs/informes/cierre-hito2.md` |
| Tabla de tarifas verificada (Hito 3, camino B) | **`tabla-tarifas-v2` vigente**, medida y aceptada | `tabla-tarifas-v1`, `tabla-tarifas-v2` | `docs/informes/tabla-tarifas.md` |
| Camino A (ausencia de bloque) | Medido y descartado | — | `docs/informes/hito3-exploracion.md` |
| Camino C (re-preguntar por mejor cita) | Pendiente, rendimiento chico | — | `docs/informes/hito3-exploracion.md` |
| Tarifas CIIU mínimo/máximo (paso 3) | Construido y **apagado** (`TARIFAS_VERDES = False`) | — | `docs/informes/tarifas-ciiu-calibracion.md` |

**Cobertura del semáforo v7** (verdes sobre las 168 casillas): `ajuste` 29,0 %, `nuevos` 23,5 %,
`nuevos2` 22,2 %, `prueba` 25,8 %.

**Un PDF nuevo hoy:** mediana de unas 38 a 43 casillas verdes de 168. Al usuario se le dijo con
franqueza que **todavía no está listo para el público**: falta el hito de producción y el verde
sigue bajo fuera de las tarifas.

**Tabla de tarifas v2:**

| Grupo | Docs con tabla | Con alguna fila verde | Filas | Verdes | % verde |
|---|---|---|---|---|---|
| `ajuste` | 24 | 21 | 5.004 | 3.887 | 77,7 % |
| `nuevos` | 33 | 26 | 7.433 | 4.120 | 55,4 % |
| `nuevos2` | 23 | 18 | 3.842 | 2.128 | 55,4 % |

**Pruebas:** `uv run pytest -m "not datos"` → **568 passed** (desde `motor/`). Remoto al día
(último commit de código `8fbe37d`, docs `4345d95` y el de este handoff).

## 2. Qué se hizo en esta sesión, en orden

1. **«No» dudosos y segunda pregunta a los no encontrados:** se estudiaron y quedan como están
   (48 de 509 errados, sin señal determinista que los separe). `docs/informes/no-dudosos-estudio.md`.
2. **Repaso de tarifas CIIU** con la v6: solo 6 de 30 documentos de `ajuste` tienen una tabla CIIU
   legible; techo de 30 a 60 tarifas verdes. Se dejó apagado. Anexo del 2026-12-04 en
   `tarifas-ciiu-calibracion.md`.
3. **Cierre del Hito 2** (el usuario eligió una muestra de 180):
   - la v6 se midió en `prueba` (delta v3→v6, 185 ítems, dos revisores ciegos) y dio 184/185;
   - el único error (Espinal, D006, declaración bimestral) se corrigió con la **v7**, que agrega
     bimestral, trimestral, cuatrimestral y semestral a la búsqueda de ausencia de
     `condiciones_de_periodicidad_si_son_mas_de_un_periodo` (solo puede quitar verde);
   - en el oro, Prado: 3 celdas corregidas por R01.
   - Informe: `cierre-hito2.md`.
4. **Conversación de producto:** el usuario aclaró la visión (punto 0). Preguntó cuántas verdes
   saldrían en un PDF nuevo y si el producto está listo: 38 a 43 de 168, no está listo. Preguntó si
   ese es el techo: no lo es. Se propusieron los caminos A, B y C (punto 3).
5. **Camino A** medido sin construir: unas 32 casillas en 30 documentos (~1 por documento) y ya con
   un verde errado (Vetas). Descartado. Corrección honesta al usuario: la estimación previa
   («de 38 a 50-55 casillas con A y C») era demasiado optimista.
6. **Camino B, v1:**
   - diseño aprobado por el usuario («Sí, diséñala», «okey construyela»);
   - construido con TDD en `motor/src/motor/tabla_tarifas.py`;
   - seis rondas de calibración en `ajuste`;
   - medido en `nuevos`+`nuevos2`: 188/188 con dos revisores ciegos (tres lotes cada uno).
7. **Camino B, v2 (unidad de la tabla):** el usuario eligió «Sí, la unidad».
   - Arreglos: unidad en la celda a la misma altura (Pajarito, Cucunubá), encabezado partido en
     líneas cortas o columna «MILAJE», y encabezado al pie de la página anterior.
   - Diseñada con `nuevos`, porque `ajuste` no tiene casos, y congelada antes de recalcular
     `nuevos2`.
   - Medición: 60/60 en `nuevos2`, que solo trae un documento nuevo (Galán), y 31/31 de control en
     `nuevos`.
   - Ningún verde perdido.

## 3. Decisiones tomadas y por qué

- **La tabla de tarifas no cambia las 168 casillas.** Es una sección nueva de la ficha («Tabla de
  tarifas del acuerdo») y su cobertura se informa aparte. La pidió el usuario porque, para el
  estudiante, una tabla completa y verificada vale más que un mínimo y un máximo sin comprobar.
- **El modelo no participa en la fila verde.** Solo aporta las páginas citadas que ubican la tabla.
  Cada fila sale del PDF y pasa dos lecturas independientes: coordenadas (`tarifas_ciiu.leer_filas`)
  y orden del texto plano (`segmento`, `tarifa_en_orden`, `actividad_respaldada`).
- **Sin unidad en ningún lado → amarilla.** Es el caso de La Ceja, Abejorral, Jesús María y
  Tibacuy. Suponer «por mil» por el rango legal sería una decisión tributaria; queda para un
  experto.
- **«mensual» junto a «por mil»** se deja verde y marcado para un experto. Aparece en La Victoria
  («10 X 1000 mensual», artículo 43) y en Siachoque (encabezado «Tarifa mensual», celda «6 por
  mil.»).
- **Tarifa 0 y «N/A» → amarillas** (convención sin experto).
- **La v2 se diseñó con `nuevos`, no con `ajuste`**, porque `ajuste` casi no tiene tablas sin
  unidad. Por eso su medición limpia es solo `nuevos2`, y el control en `nuevos` se informa aparte
  como no limpio. **No quedan documentos digitales sin usar** (9 de 638): toda regla futura se
  diseña con un grupo y se mide con otro, y se dice así.
- **Descartado de entrada:** dar verde cuando dos lecturas del modelo coinciden. El verde dejaría
  de significar «comprobado por un programa».
- **OCR y tablas en imagen:** fuera del alcance de este equipo (memoria `alcance-solo-texto-digital`).

## 4. Archivos y comandos

**Código** (desde `motor/`):

- `src/motor/tabla_tarifas.py`:
  - `tabla_verificada(pdf, paginas_citadas, digitales, textos)`;
  - `comprobar`, `limpiar_actividad`, `unidad_pagina_anterior`, `tablas_del_grupo`.
- `src/motor/tarifas_ciiu.py`:
  - lector por coordenadas `leer_filas`;
  - unidad: `_unidad_siguiente`, `_unidad_encabezado`, `_encabezado_partido`.
  - Cambiar este archivo también afecta el paso 3 (que está apagado).
- `tests/test_tabla_tarifas.py`: unas 34 pruebas, una por cada problema hallado en calibración.
- `uv run motor tabla-tarifas --grupo <g>` → `datos/extraccion/tabla_tarifas_<g>.csv`. Tarda unos
  2 minutos o más por grupo: córrelo en segundo plano.
- `scripts/revision_tabla.py`:
  - `armar --grupos … --nombre … --por-doc N [--base v1]`: lista ciega en `catalogo/` y clave en
    `datos/extraccion/`; con `--base`, solo las filas que pasaron a verde respecto de
    `tabla_tarifas_<g>_<base>.csv`;
  - `medir --nombre … --a … --b … [--adjudicacion …]`: cifra y cota de Wilson.
  - Se niega a usar `prueba`.

**Catálogo** (en git):

- `revision_tabla_holdout.csv` y `decisiones_tabla_{A,B}_{1,2,3}.csv`: medición de la v1.
- `revision_tabla_unidad_n2.csv` y `decisiones_tabla_unidad_n2_{A,B}.csv`: medición de la v2 en
  `nuevos2`.
- `revision_tabla_unidad_n1.csv` y `decisiones_tabla_unidad_n1_{A,B}.csv`: control de la v2 en
  `nuevos`.

**Datos** (fuera de git, en `datos/extraccion/`):

- `tabla_tarifas_{ajuste,nuevos,nuevos2}.csv` (v2) y `tabla_tarifas_{…}_v1.csv` (respaldo v1).
- Claves: `revision_tabla_{holdout,unidad_n1,unidad_n2}_clave.csv`. Los revisores no deben verlas.
- `valores_*_completa.csv` (v7), con copias `_v6.csv` y `_v7.csv`, y
  `valores_prueba_completa_v3.csv`. Respaldo previo a la v7 en `datos/extraccion/respaldo_2026-12-04_v6/` (hay respaldos de v2, v4 y v5 al lado).

## 5. Qué sigue, en el orden recomendado

1. **Pulir la actividad de la tabla** (chico, sube verde sin riesgo nuevo):
   - Santa Rosa de Osos (`nuevos`) trae delante «Comercial 201 …» (columnas de tipo y grupo), y
     sus 127 filas quedan en amarillo por `fila_actividad_distinta`;
   - Mutatá arrastra el código municipal al final («Cultivo de tabaco 105»): son verdes y
     reconocibles, pero con ruido.

   Hay que quitar etiquetas de tipo y códigos de grupo de las columnas vecinas en
   `limpiar_actividad`. Diseñar con `nuevos`, medir en `nuevos2` (o al revés) y decirlo.
2. **Revisar los otros motivos de amarillo de la tabla** en los holdouts: `fila_orden_distinto`
   (936 en `nuevos`, sobre todo Mutatá, por la columna intermedia de código ICA),
   `fila_sin_codigo` y `fila_codigo_repetido`. Cada regla nueva solo entra si una medición ciega
   no encuentra ningún error.
3. **Camino C:** volver a preguntarle al modelo por una cita mejor cuando el amarillo tiene un
   motivo concreto. Unas 4 casillas por documento en el mejor caso. Usa la API (Go): estima el
   costo antes de correr.
4. **Hito de producción** (cuando el usuario dé luz verde):
   - compuerta de entrada que detecte PDF escaneado o que no sea del ICA;
   - un solo flujo PDF→ficha;
   - conectar `web/` (hoy es una demo simulada) al motor, incluida la sección de la tabla;
   - operación y costos.
5. **Para un experto** (cuando haya uno):
   - temporales y aseo/vigilancia (AIU frente a ingresos menos salarios);
   - tarifa 0;
   - tablas sin unidad;
   - «mensual» junto a la tarifa;
   - las adjudicaciones de la v6 en `prueba` (`adjudicacion_v6_prueba.csv`);
   - R20 y la aclaración de R15.

## 6. Protocolo de medición y trampas conocidas

- **Protocolo:** diseñar y calibrar con un grupo; congelar con commit y tag; recalcular el otro
  grupo; muestra al azar de lo que pasó a verde; **dos revisores Sonnet ciegos e independientes**
  que miran el folio como imagen. Solo cuenta lo que confirman los dos; los desacuerdos se
  adjudican contra el PDF antes de dar la cifra. Un solo error en verde y la regla no entra.
  `prueba` no se toca.
- **Los revisores no pueden leer el scratchpad de la sesión:** pásales el encargo completo en el
  prompt. Plantilla en el apéndice.
- **Límite de uso de 5 horas:** si los revisores se cortan, reanúdalos con SendMessage al mismo
  agente; no lances agentes nuevos. Pídeles primero comprobar si su archivo de salida existe y
  está sano.
- Las tablas con dos columnas de código (municipal y CIIU) son normales. El código del programa
  puede coincidir con cualquiera de las dos, y los revisores lo entienden si se les avisa.
- `git add` con rutas explícitas y push a `origin main` después de cada commit (autorizado).

## Apéndice: plantilla del encargo a un revisor ciego de la tabla

Sustituye `{REV}` (A o B), `{ITEMS}`, `{LISTA}` (p. ej. `unidad_n2`), `{CARPETA}` (propia por
revisor, dentro del scratchpad) y `{SALIDA}` (p. ej. `decisiones_tabla_unidad_n2_A.csv`).

> Eres el revisor {REV} de una revisión ciega de tablas de tarifas de acuerdos municipales
> colombianos sobre el impuesto de industria y comercio (ICA). Para cada ítem te damos un
> documento, un folio (página, contando desde 1) y un código de actividad. Tu trabajo: leer en el
> PDF la fila de la tabla de tarifas que tiene ese código y anotar su actividad y su tarifa. No ves
> (ni debes buscar) lo que leyó el programa: eso es lo que se mide.
>
> Repositorio `/home/santiafanador24/Proyectos/pipeline-pdf-contables`; trabaja desde `motor/`.
> Tus ítems: {ITEMS} de `motor/catalogo/revision_tabla_{LISTA}.csv` (item_id, grupo, sha256,
> archivo, folio, codigo).
>
> Ver el folio como imagen (es la lectura que vale):
> `uv run python -c "import pymupdf; from motor import corpus; sha='<sha256>'; folio=<folio>;
> d=pymupdf.open(corpus.ruta_pdf(sha)); d[folio-1].get_pixmap(dpi=120).save('{CARPETA}/f.png')"`
> y abrir la imagen. Para hacer zoom, `get_pixmap(dpi=200, clip=pymupdf.Rect(...))`. El texto plano
> (`corpus.paginas_con_texto(sha)[folio]`) solo ayuda a copiar palabras.
>
> Unidad: comprueba que la tarifa esté en por mil. Puede estar en la celda, en el encabezado de la
> columna (a veces partido en varias líneas) o en el texto del artículo justo antes de la tabla,
> que puede estar en el folio anterior. Si está en porcentaje, conviértela (0,7 % → 7). Si no hay
> unidad, o la tabla dice UVT, pesos, salarios o «por mes/día», marca `duda`. Si la tabla tiene dos
> columnas de código, el código del ítem puede estar en cualquiera de las dos.
>
> Para cada ítem anota:
> - `actividad`: tal como está en el PDF; puedes cortarla después de unas 12 palabras, pero
>   siempre desde su primera palabra;
> - `tarifa_por_mil`: solo el número;
> - `decision`: `valor` | `duda` | `no_existe`;
> - `nota`: una línea, obligatoria si es duda o no_existe.
>
> Salida: `motor/catalogo/{SALIDA}` con las columnas `item_id,actividad,tarifa_por_mil,decision,nota`.
>
> Prohibido:
> - abrir `datos/extraccion/`, `tabla_tarifas_*`, `valores_*`, `extracciones_*`, `*_clave.csv` o
>   las decisiones de otros revisores;
> - correr `motor tabla-tarifas` o importar `motor.tabla_tarifas` o `motor.tarifas_ciiu`;
> - mirar el scratchpad fuera de `{CARPETA}` o el historial de git;
> - editar nada fuera de tu salida.
>
> Antes de terminar, comprueba el número de filas, que no haya ids repetidos y que las decisiones
> sean válidas. Responde en pocas líneas.
