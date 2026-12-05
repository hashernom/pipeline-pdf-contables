# Guía para agentes — pipeline-pdf-contables

Léela entera antes de tocar nada. Sirve en cualquier PC (Windows o Linux/Kubuntu) y para cualquier
harness (Claude Code, OpenCode). El estado vivo del trabajo está en la sección **Estado actual** y en
el handoff más reciente de `docs/superpowers/handoffs/`.

## Qué es el proyecto

Un motor (`motor/`, Python) que lee acuerdos municipales colombianos en PDF sobre el impuesto de
industria y comercio (ICA) y llena una ficha de ~70 variables con un LLM (DeepSeek V4.1 Flash).
Cada valor lleva una cita del PDF y un semáforo: verde (comprobado), amarillo (revisar), sin
extracción. Se mide contra un set de oro hecho a mano y corregido por reglas
(`docs/informes/criterios-oro.md`).

**Requisito del producto:** un valor verde tiene que ser correcto el 100 % de las veces. Verde no
significa "el modelo está seguro", significa "un programa lo comprobó contra el PDF". Después se
busca que haya cada vez más verde, nunca a costa de errores en verde.

## Primer arranque en un PC nuevo (checklist)

Al empezar una sesión en un PC donde esto no está listo, **recuérdale al usuario lo que falte** y no
sigas con extracciones hasta tenerlo.

1. **Clave de OpenCode Go (obligatoria para extraer).** No está en el repo ni debe estarlo. Pídele al
   usuario que la defina como variable de entorno en ese PC:
   - Linux/Kubuntu: agregar a `~/.profile` (o `~/.bashrc`) la línea
     `export OPENCODE_GO_API_KEY="<su clave>"` y abrir una terminal nueva
     (o `source ~/.profile`). Comprobar con `test -n "$OPENCODE_GO_API_KEY" && echo ok`.
   - Windows: `[Environment]::SetEnvironmentVariable('OPENCODE_GO_API_KEY','<su clave>','User')`.
   - Opcional: `DEEPSEEK_API_KEY` (DeepSeek directo, saldo casi agotado; solo de respaldo).
   - Nunca imprimas, copies a archivos del repo ni subas una clave.
2. **Datos (`datos/`, ~8 GB sin el zip).** Están en `.gitignore`: no viajan por git. El usuario tiene
   que copiarlos a mano (disco externo, OneDrive) a `datos/` en la raíz del repo, con esta estructura:
   `datos/corpus` (PDFs y texto), `datos/extraccion` (extracciones, caché del LLM y la clave privada
   de la revisión ciega), `datos/oro`, `datos/matriz`, `datos/fuente`, `datos/inventario`.
   `datos/OneDrive_2026-11-26.zip` (8 GB) es el original y no hace falta copiarlo.
   Sin `datos/` funcionan los tests offline, pero no se puede extraer ni evaluar.
3. **Python y uv.** Python ≥ 3.12 y [uv](https://docs.astral.sh/uv/). Desde `motor/`:
   `uv sync` y luego `uv run pytest -m "not datos"` (debe pasar todo).
4. **Prueba de la clave:** `uv run pytest -m datos tests/test_llm.py -k opencode -q` → `1 passed`.
   Si sale `skipped`, la variable no está cargada en esa terminal.

Las rutas del código son relativas a la raíz del repo (`motor/src/motor/config.py`), así que no hay
nada que cambiar entre Windows y Linux.

## Proveedor del LLM

- `MOTOR_PROVEEDOR=opencode_go|deepseek`. Por defecto usa OpenCode Go si existe
  `OPENCODE_GO_API_KEY`. Es el mismo modelo (DeepSeek V4.1 Flash) con otro nombre de endpoint; la caché
  en `datos/extraccion/cache` se comparte entre proveedores.
- Go tiene topes de uso (5 horas, semanal, mensual). El motor consulta el tope y espera solo cuando se
  agota. Úsalo sin restricción, según haga falta. Con Go no aplica el tope en USD por corrida.
- No uses un segundo modelo (DeepSeek Pro u otros más viejos) para verificar: la segunda lectura del
  verde es determinista (regex y búsqueda en el documento).

## Comandos (desde `motor/`)

- `uv run motor --help`: lista de comandos.
- `uv run motor extraer ...`: corrida de extracción (estima, pide confirmación salvo `--si`).
- `uv run motor evaluar`: regenera `docs/informes/extraccion-piloto.md` contra el oro corregido.
- `uv run motor semaforo`: recalcula el semáforo estricto sobre `datos/extraccion/`.
- `uv run motor revision-fusionar`: valida y fusiona revisiones del oro al overlay.
- `uv run python scripts/revisar_item.py <item_id>`: texto del acuerdo para un ítem de revisión.
- `uv run motor diagnostico [--grupos ajuste nuevos]`: paso 0 del Hito 2, cobertura y motivos de
  amarillo por grupo y clase de campo → `docs/informes/diagnostico-amarillos.md`.
- Holdouts sucesivos: `motor extraer --grupo nuevos2 …` elige 40 documentos nuevos (fijos en
  `datos/extraccion/nuevos2.csv`) que excluyen el oro, la partición y los documentos y municipios
  de los holdouts anteriores.
- Medir un cambio de regla: guardar `valores_<holdout>_completa.csv` con la regla congelada,
  recalcular con la nueva y `motor revision-verdes-armar --grupo <holdout> --base <csv congelado>
  [--n-por-estrato 50]` (solo lo que pasó a verde, por estrato, lista `D###`). Dos revisores ciegos
  e independientes llenan copias aparte; `motor revision-verdes-medir --grupo <holdout> --delta
  --a <A.csv> --b <B.csv> [--adjudicacion <adj.csv>]`. Solo cuenta lo que los dos confirman; los
  desacuerdos se adjudican antes de dar la cifra.
- `uv run python scripts/validar_decisiones.py <csv> <hoja> [--mitad A|B]`: valida decisiones de un revisor.

## Reglas de trabajo

- El usuario decide los criterios; no hay un equipo que apruebe. Se entrega producto terminado.
- **Grupos `ajuste` y `prueba`:** se diseña y calibra solo con `ajuste`. `prueba` se mide una vez,
  con la regla ya congelada y commiteada. Nunca se ajusta nada mirando `prueba`.
- Revisión del oro siempre ciega: el revisor no ve la respuesta del modelo, el semáforo, las cifras
  ni `datos/extraccion/revision_prueba_clave.csv` (no abrir).
- El oro original (`datos/oro/set_de_oro.csv`) no se edita; las correcciones van a
  `motor/catalogo/oro_correcciones.csv` con regla y evidencia literal.
- TDD; antes de declarar algo terminado, `uv run pytest -m "not datos"` tiene que pasar.
- Git: `git add` con rutas explícitas; nunca commitear `.claude/launch.json` ni claves.
  **Mantener el remoto siempre al día: hacer push a `origin main` después de cada commit o grupo de
  commits** (autorizado por el usuario).
- Subagentes de código con modelo Sonnet; análisis y mejoras de diseño del motor, Opus.
- Cuidar el uso: lotes chicos por documento en revisiones masivas (un agente que lee cientos de
  ítems acumula contexto y se encarece); consultar antes de lanzar controles extra caros.
- Las extracciones en vivo las corre el agente, no el usuario.

## Estado actual (2026-12-05)

**Para retomar: `docs/superpowers/handoffs/2026-12-05-tabla-tarifas-v6.md`** (sesión del 2026-12-05: tabla de tarifas v3 → v6, decisiones, archivos, qué sigue, plantilla de revisores ciegos y scripts de comparación). Informe completo de esa sesión: `docs/informes/sesion-2026-12-05-tabla-tarifas.md`. Antes: `docs/superpowers/handoffs/2026-12-04-hito3-tabla-tarifas.md` (cierre del Hito 2, tabla v1/v2).

**Hito 3 en curso.** Camino A (ausencia de bloque) medido y descartado (`docs/informes/hito3-exploracion.md`). **Camino B hecho: tabla de tarifas verificada fila por fila** (`motor tabla-tarifas --grupo <g>` → `datos/extraccion/tabla_tarifas_<g>.csv`; tag `tabla-tarifas-v1`; sin modelo). Medida en `nuevos`+`nuevos2`: 188/188 filas verdes confirmadas por dos revisores ciegos (Wilson ≥ 98,0 %). No cambia las 168 casillas: es una sección nueva de la ficha. **Vigente `tabla-tarifas-v6`** (2026-12-05: el membrete o pie que el lector pega a la actividad se quita o corta; la fila rescatada queda `fila_actividad_incompleta` si termina en «de»/«y»/coma/paréntesis abierto o la página siguiente puede traer su continuación; diseñada con `nuevos` y `ajuste`, medida en `nuevos2` 27/27 más control 36/36, con la actividad completa comprobada palabra por palabra; filas verdes `ajuste` 83,8 %, `nuevos` 70,4 %, `nuevos2` 62,8 %). Antes, `tabla-tarifas-v5.1` (2026-12-05: la v5 sin membretes ni pies de página en la lista; solo filas sin código que se prueban pie, con la línea repetida en 3 páginas o el número de folio en 3 páginas seguidas; las filas con código y el verde no cambian; quitadas 3 en `ajuste`, 160 en `nuevos`, 39 en `nuevos2`, todas pies). Antes, `tabla-tarifas-v5` (2026-12-05: códigos de 5 cifras «18201» en la columna de códigos, solo en la tabla verificada; diseñada con `nuevos` y `ajuste`, medida en `nuevos2` 82/82 más control 45/45; filas verdes `ajuste` 83,4 %, `nuevos` 68,2 %, `nuevos2` 61,5 %). Antes, `tabla-tarifas-v4` (2026-12-05: en la segunda lectura no cuentan como tarifa el número de un título «División 06.», el multiplicador «X 1.000» ni el comienzo del código siguiente; y si todos los números del tramo valen lo mismo que la tarifa, pasa; diseñada con `nuevos` y `ajuste`, medida en `nuevos2` 84/84 más control 47/47; filas verdes `ajuste` 82,0 %, `nuevos` 66,4 %, `nuevos2` 57,8 %). Antes, `tabla-tarifas-v3.1` (columna de agrupación repetida descartada si hay otra de códigos y quitada de la actividad; medida en `nuevos2` 31/31 más control 50/50; filas verdes `ajuste` 77,9 %, `nuevos` 62,3 %, `nuevos2` 55,6 %). Antes, `tabla-tarifas-v2` (unidad en la celda a la misma altura, encabezado partido y página anterior; diseñada con `nuevos`, medida en `nuevos2`: 60/60, más control 31/31 en `nuevos`; filas verdes v2: `ajuste` 77,7 %, `nuevos` 55,4 %, `nuevos2` 55,4 %). Tablas sin unidad en ningún lado: amarillas (para un experto). Informe: `docs/informes/tabla-tarifas.md`. Siguen: detalles de forma en verdes (sigla «NCP» al final, código de grupo dentro de la actividad), los otros motivos de amarillo (`fila_codigo_repetido`, `fila_actividad_distinta`, `fila_varias_tarifas`), camino C (re-preguntar por mejor evidencia, rendimiento chico) y el hito de producción (compuerta de entrada, flujo PDF→ficha, conectar `web/`).

**Hito 2 cerrado (2026-12-04): regla vigente `verde-congelado-v7`** (v6 más «bimestral/trimestral/semestral» en la búsqueda de ausencia de `condiciones_de_periodicidad…`, que solo quita verde). Medición de cierre en `prueba` (delta v3→v6, 185 ítems, dos revisores ciegos): 184/185; el único error (Espinal, D006) lo corrige la v7. Cobertura v7: `ajuste` 29,0 %, `nuevos` 23,5 %, `nuevos2` 22,2 %, `prueba` 25,8 %. Informe: `docs/informes/cierre-hito2.md`.

Antes: **`verde-congelado-v6`** (base especial por título «base gravable para <sujeto>» y causación de servicios públicos, sobre la v5). Medida en `nuevos` y `nuevos2`: 84/84 verdes nuevos correctos (78 confirmados por dos revisores, 6 dudas decididas por el usuario como reglas R20 y aclaración de R15, enmienda 2 de `criterios-oro.md`). Cobertura verde: `ajuste` 29,1 %, `nuevos` 23,5 %, `nuevos2` 22,2 %. Informe: `docs/informes/verde-v6.md`. **El OCR no es de este equipo:** solo el motor de texto digital. **No quedan documentos digitales sin usar** (9 de 638): las reglas se miden en `nuevos` y `nuevos2` si se diseñaron solo con `ajuste`. Temporales/aseo y vigilancia quedan fuera del verde (AIU frente a ingresos menos salarios: sin decidir). **El usuario no tiene conocimiento tributario:** las dudas de dominio las decide el agente con la opción conservadora (la que no agrega verde) y quedan marcadas para un experto; R20 y la aclaración de R15 se adoptaron así, por recomendación del agente. Los «no» dudosos restantes y la segunda pregunta a los no encontrados se estudiaron y quedan como están (`docs/informes/no-dudosos-estudio.md`: 48 de 509 errados, sin señal determinista que los separe). Siguen: las tarifas CIIU (paso 3, apagado, `docs/informes/tarifas-ciiu-calibracion.md`).

Antes: la v5 (artículo paraguas), `docs/informes/verde-v5.md`: 106/106 verdes nuevos correctos.

Antes: la v4 (pasos 2 y 4), `docs/informes/verde-v4.md`: 29/29 verdes nuevos correctos en `nuevos2`.

Antes: `docs/superpowers/handoffs/2026-12-03-hito2-pasos-2-y-4.md` (construcción de los pasos 2 y 4).

Antes: **`docs/superpowers/handoffs/2026-12-02-hito2-arranque.md`**: el Hito 2 arrancó con un orden nuevo; ahí está qué se hizo y qué sigue (el paso 0, que necesita `datos/`). El handoff anterior, `2026-12-02-hito1-verde-verificado.md`, cuenta el Hito 1; su plan del Hito 2 quedó reemplazado.

- Oro corregido en ambos grupos. Acierto: `ajuste` 85,8 % ajustado; `prueba` 88,0 % ajustado (verde
  90,7 %). Ver `docs/informes/revision-oro-prueba.md`.
- Semáforo estricto (`otro_tributo` funciona; `sin_soporte` es demasiado agresivo):
  `docs/informes/semaforo-estricto.md`.
- **Hito 1 "verde verificado": aprobado** para Sí/No y numéricos (holdout `nuevos`: 131/131 verdes correctos, Wilson ≥ 97,1 %; texto libre ya no es verde). Antes: Cita por cada valor (no una por bloque) y semáforo por
  valor, determinista: cita literal en su folio, del articulado del ICA, número dentro de la cita,
  regex del concepto para los `si` y búsqueda en todo el documento para los `no`. Informe:
  `docs/informes/verde-verificado.md` (cuando exista). Después: corrida real con Go sobre `ajuste`,
  adjudicar cada verde errado hasta llegar a cero, congelar y medir `prueba` una vez.
- Regla anterior: `verde-congelado-v3` (los números no son verdes, `numero_sin_medir`, hasta medirlos; sigue igual en la v4).
- **Hito 2 arrancó (2026-12-02) con otro orden**, tras una revisión escéptica del plan: (0) contar los
  motivos de amarillo de la v2 en `ajuste` y `nuevos`, explicar la caída de cobertura (38,5 % → 22,5 %)
  y medir aparte los verdes numéricos (en el holdout hubo uno solo); (1) criterios ambiguos: **hecho**,
  R13–R19 en la enmienda 1 de `criterios-oro.md`; (2) guiones y citas cortas; (3) tarifas con capa de
  texto; (4) «no» dudosos solo con clasificador determinista de títulos; (5) OCR, tablas en imagen y
  genéricos. Cada cambio se mide con una muestra estratificada de los valores que pasaron a verde y
  dos revisores independientes. El paso 0 espera los datos (en el PC Kubuntu `datos/` aún no está).
- Plan original del Hito 2 (más verde): tablas de tarifas que son imagen (el modelo de Go acepta imágenes; OCR de
  respaldo), cerrar convenciones pendientes de `criterios-oro.md`, re-preguntas dirigidas para los
  amarillos. Hito 3: cada amarillo revisado se vuelve regla o test; ninguna corrida se acepta con un
  error en verde.
