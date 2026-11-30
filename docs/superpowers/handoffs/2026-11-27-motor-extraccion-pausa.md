# Handoff: motor de extracción (hito 1), cerrado

Fecha: 27 nov 2026; actualizado el 29 nov 2026. Estado: cerrado. Ya no está pausado: el saldo de DeepSeek se repuso, la corrida `todos` está hecha y la rama está mergeada en `main`.

## Dónde está

- **Rama:** `feat/motor-extraccion`, ya mergeada en `main` (se conserva la historia de abajo).
- **Worktree local:** `D:\pipeline-pdf-contables\.claude\worktrees\motor-extraccion`. Dentro, `datos/` es una *junction* a `D:\pipeline-pdf-contables\datos`.
- **Diseño:** [specs/2026-11-26-motor-extraccion-design.md](../specs/2026-11-26-motor-extraccion-design.md). La sección 6.8 recoge las decisiones tomadas tras la revisión.
- **Plan:** [plans/2026-11-26-motor-extraccion.md](../plans/2026-11-26-motor-extraccion.md).
- **Bitácora local** (no está en git, solo en el worktree): `.superpowers/sdd/2026-11-26-motor-extraccion/progress.md`. Trae los *rulings*, los hallazgos menores diferidos y los reportes de cada tarea.

## Estado

| Tarea | Estado |
|---|---|
| 1 a 7: partición, cliente DeepSeek, localización, catálogo, extractor, `extraer`, `evaluar` | ✅ hechas y revisadas |
| 8b: tolerancia a fallos por documento, `localizar-eval`, tablas largas de Tarifas | ✅ hecha y revisada |
| 8c: el `0` de la matriz no cuenta como referencia | ✅ hecha y revisada |
| 8: corrida real del piloto, documentación y estrategia elegida (`completa`) | ✅ hecha, incluida la corrida `--grupo todos` (229 documentos, 0 fallidos) |
| Revisión final de la rama | ✅ hecha; arreglos aplicados (caché, costos del resumen, citas rechazadas, clave); rama mergeada en `main` |

Pruebas: `cd motor && uv run pytest -m "not datos" -q` → 185 passed, 11 deseleccionadas (`datos`).

## Resultados

Medición original, sin exclusión y con el pedido anterior de Tarifas (grupo `prueba`, 104/104 documentos, 0 fallidos, estrategia `completa`): citas reales 100 %, citas en verde 88,0 %, cobertura 97,0 % (802/827), página correcta 93,6 %, acierto en valores 79,8 % (5.847/7.325). Por hoja: Actividades No Sujetas 85,2 %, Elementos del tributo 85,3 %, Tarifas 46,8 % (citas en verde 15,1 %). Gasto real por saldo unos 3,7 USD; unos 25 s por documento.

**Medición vigente (29 nov 2026, pedido nuevo de Tarifas y exclusión plana):** el bloque `tarifas_actividades_economicas` ahora pide una tarifa única por categoría y la métrica excluye las referencias de Tarifas planas: documentos con 3 o más secciones con valor numérico, todos iguales (el 0 cuenta como valor; `claves_tarifa_no_informativas` en `evaluacion.py`). Son 13 documentos (8 de `prueba` y 5 de `ajuste`), que equivalen a 304 valores en `prueba` y 190 en `ajuste`. Un documento con 5 en unas categorías y 0 en las demás (Chinavita) no es plano, y tampoco el que trae todo en 0. No se excluyen los rangos con mínimo = máximo, porque un acuerdo con tarifa única por actividad los tiene legítimamente. En `prueba`/`completa`: citas reales 100 %, citas en verde 87,9 %, cobertura 97,0 % (802/827), página correcta 93,6 %, acierto total 83,2 % (5.841/7.021) y Tarifas 65,4 % (477/729), con citas en verde de Tarifas 15,0 %, cobertura de Tarifas 97,2 % (35/36) y citas rechazadas de Tarifas 0,0 %. En `ajuste`/`completa`: total 80,1 % (1.757/2.193) y Tarifas 59,5 % (188/316). Costo de la re-extracción de Tarifas a tarifa pico (tope): 0,16 USD ajuste + 0,56 USD prueba; el gasto real por saldo no se pudo medir por el retraso de la API de saldo (DeepSeek pasó de 3,80 a 3,53 USD en toda la sesión de re-extracción). El grupo `todos` ya se re-corrió con el pedido nuevo (ver pendientes). El comando `evaluar` prefiere la corrida propia de cada grupo sobre la del grupo `todos`.

**Criterios nuevos del catálogo (29 nov 2026):** se desambiguaron los criterios de 9 bloques (`sujeto_pasivos`, `hecho_generador`, `causacion_del_ingreso_para_el_ica`, `causacion_de_los_servicios_publicos_domiciliarios_para_el_ica`, `base_gravable`, `base_gravable_especial`, `base_presunta_minima`, `anticipo` y `actividades_no_sujetas`): se separó `faccion_del_ano` de `fecha_de_generacion`, se fijó la regla de los campos `otra`/`otros`, el alcance de `ley_1819` y el sentido de `juegos_de_suerte_y_azar`, y `anticipo.cual` pasó a texto libre (`TIPOS_FORZADOS`). Los 9 bloques se re-extrajeron; los otros 6 siguen con su caché. La métrica cambió así: un valor de referencia `no` de un campo Sí/No se excluye del acierto cuando su propia cita nombra el campo (la matriz se contradice), y el texto libre se compara normalizado (parecido >= 90). Los bloques en rojo se clasifican por causa y se consolidan por acuerdo (`rojos_todos_completa.csv`, sección de rojos del informe). Se implementó la opción `--segundo-intento-rojos` (segundo intento opcional para los bloques no encontrados), que NO se ha corrido. Resultados en `prueba`/`completa`: acierto total 83,5 % (5.820/6.970), frente a 83,7 % (5.831/6.970) con la métrica nueva y los criterios viejos y 83,2 % con la métrica anterior; cobertura 97,0 % (802/827), citas en verde 87,9 % y citas rechazadas 1,0 % (14), sin cambio relevante. Por bloque cambiado, el acierto subió en `sujeto_pasivos`, `causacion_del_ingreso_para_el_ica`, `causacion_de_los_servicios_publicos_domiciliarios_para_el_ica` y `actividades_no_sujetas`, y bajó en `hecho_generador` (90,2 a 88,8 %), `base_gravable` (77,1 a 72,1 %), `base_gravable_especial`, `base_presunta_minima` (sin cambio, 50,9 %) y `anticipo` (90,6 a 88,7 %). En `ajuste`/`completa`: acierto 80,6 % (1.756/2.179), igual que antes, y cobertura 97,6 %. Costo a tarifa pico: 0,87 USD en `ajuste` (270 bloques nuevos) y 3,05 USD en `prueba` (936 bloques nuevos), 0 fallidos; el saldo de DeepSeek pasó de 3,33 a 0,79 USD (gasto real cercano a dos tercios de la tarifa pico). El grupo `todos` quedó pendiente: faltan 855 bloques nuevos (los 95 documentos fuera del set de oro), unos 4,08 USD de estimación y cerca de 2 USD reales; con el saldo actual no alcanza y se necesitan unos 1,5 USD más de recarga.

Nota de transparencia: la regla (b) "colapsada" (mínimo = máximo en todas las secciones) se quitó después de que ya se había generado un informe con resultados del grupo `prueba` a la vista. El motivo (hay acuerdos con tarifa única por actividad, verificado en Sucre de ajuste) viene del grupo ajuste, no de `prueba`.

## Resultados del grupo de ajuste (referencia, anteriores a la medición final)

Están en [informes/extraccion-piloto.md](../../informes/extraccion-piloto.md), generado con `motor evaluar`.

| Corrida | Docs | Citas reales | Cobertura | Página correcta | Acierto en valores |
|---|---|---|---|---|---|
| ajuste / completa | 24 de 30 (desde caché) | 100 % | 97,1 % | 93,5 % | 71,6 % |
| ajuste / localizada | 3 | 100 % | 90,5 % | 78,9 % | 59,8 % |

La corrida `localizada` es anterior a la extensión de tablas de Tarifas; hay que repetirla.

Costo del piloto a tarifa pico (suma del uso original guardado en la caché): prueba/completa 10,14 USD (0,10 por documento; el informe vigente da unos 9,81 USD al reemplazar el bloque de Tarifas: 10,14 − 0,889 + 0,559; el costo no cambia al repetir una corrida desde la caché, pero sí al reemplazar un bloque), ajuste/completa 2,85 USD, ajuste/localizada 1,19 USD. La tarifa pico es un techo conservador: el gasto real de la corrida de `prueba`, medido por el saldo de DeepSeek (4,18 → 0,50 USD), fue unos 3,7 USD; el grupo `prueba` no se había corrido antes, así que no hubo caché previa. Tasa de citas rechazadas: prueba/completa 1,0 %, ajuste/completa 0,8 %, ajuste/localizada 0,3 %.

## Hallazgo importante: Tarifas

El acierto de Tarifas contra la matriz es bajo (27 % en `completa`). Probablemente **no mide bien al motor**:
- El veredicto `confiable` del set de oro solo dice que la cita existe en el PDF, no que los valores estén bien copiados.
- En varios documentos, la matriz trae el mismo valor en todas las secciones de la tabla. Ejemplo: el documento `35a80f80…` tiene 8 en todas, mientras el motor lee entre 5 y 10 según la sección.

**Siguiente paso recomendado:** validar a mano unos 5 documentos de Tarifas contra el PDF antes de sacar conclusiones.

## Pendientes

- **Corrida `--grupo todos`:** hecha el 29 nov 2026 y re-corrida con el pedido nuevo de Tarifas (detalle en la medición de este bloque abajo). Medición anterior: 229 de 229 documentos, 0 fallidos, 3.893 bloques (38.472 filas de campo); 2.721 ENCONTRADO y 1.172 NO_ENCONTRADO. Semáforo por bloque del grupo `todos`: verde 2.415 (62,0 %), amarillo 306 (7,9 %), rojo 1.172 (30,1 %). Gasto real medido por saldo de DeepSeek en los 95 documentos nuevos: 2,66 USD (5,04 a 2,38 USD), unos 0,028 USD por documento nuevo; a tarifa pico la corrida costó 5,61 USD. El grupo `todos` casi no tiene referencias en la matriz, así que no se mide acierto en él; la medición final sigue siendo la del grupo `prueba`. Re-corrida con el pedido nuevo: 0 fallidos, semáforo por bloque verde 2.407 (61,8 %), amarillo 315 (8,1 %), rojo 1.171 (30,1 %); en Tarifas verde 27 (11,8 %), amarillo 190 (83,0 %), rojo 12 (5,2 %) (antes 35/181/13); filas de Tarifas con valor 6.869 (antes 6.007); 0,48 USD a tarifa pico; saldo 3,52 a 3,38 USD. Cifras de `prueba` y `ajuste` sin cambios.
- **Tarifas:** la validación manual está hecha ([validacion-tarifas.md](../../informes/validacion-tarifas.md)). El grupo `todos` ya se re-corrió con el pedido nuevo (0,48 USD a tarifa pico; saldo 3,52 a 3,38 USD).
- **Experimento posible:** pasar el contexto de Tarifas como Markdown por página con PyMuPDF4LLM (`to_markdown(page_chunks=True)`), con el texto plano para el verificador.
- **Revisión final de la rama:** hecha; la rama ya está mergeada en `main`. Quedan los hallazgos menores diferidos de abajo.

## Cómo se corrió el piloto (referencia histórica de los pasos originales)

Desde `motor/`:

1. `uv run motor extraer --grupo ajuste --estrategia completa --si`. Hay 24 documentos en caché, que no se pagan; faltan 6.
2. `uv run motor extraer --grupo ajuste --estrategia localizada --si`. Se estima en unos 1,3 USD; con la extensión de tablas puede costar algo más.
3. `uv run motor evaluar`. Elegir la estrategia (gana la de mejor "citas reales", luego la de mejor acierto; si empatan, `localizada`). Fijar `ESTRATEGIA_ELEGIDA` en `config.py` y commitear.
4. `extraer --grupo prueba --estrategia <elegida> --si` y después `--grupo todos`. Si la estimación supera `TOPE_USD_CORRIDA` (10 USD), partir la corrida con `--limite`.
5. `uv run motor evaluar` otra vez. Actualizar el estado del hito 1 con los números del grupo de prueba en `README.md` y en `docs/arquitectura/vision-general.md`.
6. `uv run pytest -q`, incluidas las pruebas `datos`.
7. Revisión final de toda la rama. Repasar los hallazgos menores diferidos de la bitácora. Preguntar al usuario antes de mergear a `main`.

## Hallazgos menores diferidos (los más relevantes)

- **Caché:** resuelto (entradas corruptas se ignoran y el temporal es único).
- **`corrida.py`:** atrapa `except Exception` de forma amplia (oculta errores de programación) (el costo de un documento que falla a medias ya se suma).
- **Medición de páginas de tabla en Tarifas:** es en parte circular. El efecto real se ve solo en una corrida `localizada` pagada.
- **Catálogo:** los campos `cual`/`cual_2` de `base_gravable_especial` quedaron como `si_no`, aunque por su nombre parecen texto.
- **Limpieza:** resuelta.

## Decisiones vigentes

- Los subagentes usan `model: sonnet`.
- El equipo de contaduría no aprueba nada intermedio. Los criterios los definimos nosotros y quedan escritos en el informe.
- OCR fuera de este hito.
- La medición final se hace solo sobre el grupo `prueba`. Nunca se ajustan pedidos ni criterios mirando ese grupo.
