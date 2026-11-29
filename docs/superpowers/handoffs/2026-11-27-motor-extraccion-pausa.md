# Handoff: motor de extracción (hito 1), piloto medido

Fecha: 27 nov 2026. Pausado por falta de saldo en DeepSeek (HTTP 402).

## Dónde está

- **Rama:** `feat/motor-extraccion`, pusheada a GitHub. **No está mergeada en `main`.**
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
| Revisión final de la rama | ✅ hecha; arreglos aplicados (caché, costos del resumen, citas rechazadas, clave). Falta decidir el merge |

Pruebas: `cd motor && uv run pytest -m "not datos" -q` → 157 passed.

## Resultados

Medición final (grupo `prueba`, 104/104 documentos, 0 fallidos, estrategia `completa`): citas reales 100 %, citas en verde 88,0 %, cobertura 97,0 % (802/827), página correcta 93,6 %, acierto en valores 79,8 % (5.847/7.325). Por hoja: Actividades No Sujetas 85,2 %, Elementos del tributo 85,3 %, Tarifas 46,8 % (citas en verde 15,1 %). Costo real unos 3,7 USD; unos 25 s por documento.

**Pedido nuevo de Tarifas (29 nov 2026):** el bloque `tarifas_actividades_economicas` ahora pide una tarifa única por categoría. La métrica excluye las referencias de Tarifas planas (el mismo valor en 3 o más secciones del documento; `claves_tarifa_no_informativas` en `evaluacion.py`): 316 valores en `prueba` y 214 en `ajuste`. No se excluyen los rangos con mínimo = máximo en todas las secciones, porque un acuerdo con tarifa única por actividad los tiene legítimamente. Con el pedido nuevo, `prueba`/`completa` pasa de 79,8 % de acierto total y 46,8 % en Tarifas (sin exclusión) a 83,2 % (5.829/7.009) y 64,9 % (465/717); con la exclusión y el pedido viejo eran 82,8 % y 60,8 %. Citas en verde de Tarifas 15,0 %, cobertura de Tarifas 97,2 % (35/36), citas rechazadas de Tarifas 0,0 %. En `ajuste`/`completa`: total 79,9 % (1.733/2.169) y Tarifas 56,2 % (164/292), frente a 79,8 % y 55,1 % con el pedido viejo. Gasto real de la re-extracción de Tarifas: 0,158 USD en 30 documentos de ajuste y 0,559 USD en los 104 de `prueba` (unos 0,0053 USD por documento, solo el bloque nuevo; el saldo mostrado por DeepSeek se actualiza con retraso). El grupo `todos` quedó con el pedido viejo de Tarifas; re-correrlo costaría unos 95 × 0,0053 ≈ 0,5 USD. El comando `evaluar` ahora prefiere la corrida propia de cada grupo sobre la del grupo `todos` (antes esta última sobrescribía a `prueba` y `ajuste` en el informe).

## Resultados del grupo de ajuste (referencia, anteriores a la medición final)

Están en [informes/extraccion-piloto.md](../../informes/extraccion-piloto.md), generado con `motor evaluar`.

| Corrida | Docs | Citas reales | Cobertura | Página correcta | Acierto en valores |
|---|---|---|---|---|---|
| ajuste / completa | 24 de 30 (desde caché) | 100 % | 97,1 % | 93,5 % | 71,6 % |
| ajuste / localizada | 3 | 100 % | 90,5 % | 78,9 % | 59,8 % |

La corrida `localizada` es anterior a la extensión de tablas de Tarifas; hay que repetirla.

Costo del piloto a tarifa pico (suma del uso original guardado en la caché): prueba/completa 10,14 USD (0,10 por documento), ajuste/completa 2,85 USD, ajuste/localizada 1,19 USD. La tarifa pico es un techo conservador: el gasto real de la corrida de `prueba`, medido por el saldo de DeepSeek (4,18 → 0,50 USD), fue unos 3,7 USD; el grupo `prueba` no se había corrido antes, así que no hubo caché previa. Tasa de citas rechazadas: prueba/completa 1,0 %, ajuste/completa 0,8 %, ajuste/localizada 0,3 %.

## Hallazgo importante: Tarifas

El acierto de Tarifas contra la matriz es bajo (27 % en `completa`). Probablemente **no mide bien al motor**:
- El veredicto `confiable` del set de oro solo dice que la cita existe en el PDF, no que los valores estén bien copiados.
- En varios documentos, la matriz trae el mismo valor en todas las secciones de la tabla. Ejemplo: el documento `35a80f80…` tiene 8 en todas, mientras el motor lee entre 5 y 10 según la sección.

**Siguiente paso recomendado:** validar a mano unos 5 documentos de Tarifas contra el PDF antes de sacar conclusiones.

## Pendientes

- **Corrida `--grupo todos`:** hecha el 29 nov 2026. 229 de 229 documentos, 0 fallidos, 3.893 bloques (38.472 filas de campo); 2.721 ENCONTRADO y 1.172 NO_ENCONTRADO. Semáforo por bloque del grupo `todos`: verde 2.415 (62,0 %), amarillo 306 (7,9 %), rojo 1.172 (30,1 %). Gasto real medido por saldo de DeepSeek en los 95 documentos nuevos: 2,66 USD (5,04 a 2,38 USD), unos 0,028 USD por documento nuevo; a tarifa pico la corrida costó 5,61 USD. El grupo `todos` casi no tiene referencias en la matriz, así que no se mide acierto en él; la medición final sigue siendo la del grupo `prueba`. Saldo final: 2,38 USD.
- **Tarifas:** la validación manual del ajuste está en `docs/informes/validacion-tarifas.md`; falta decidir si se re-corre el grupo `todos` con el pedido nuevo.
- **Experimento posible:** pasar el contexto de Tarifas como Markdown por página con PyMuPDF4LLM (`to_markdown(page_chunks=True)`), con el texto plano para el verificador.
- **Revisión final de la rama** y repaso de los hallazgos menores diferidos. Preguntar al usuario antes de mergear a `main`.

## Cómo retomar (cuando haya saldo), referencia de los pasos originales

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
