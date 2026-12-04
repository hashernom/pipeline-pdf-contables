# Handoff: arranque del Hito 2 sin datos (2026-12-02, PC Kubuntu)

Léelo entero antes de seguir, junto con `AGENTS.md` en la raíz. Lo de antes de esta sesión está en
`2026-12-02-hito1-verde-verificado.md` (Hito 1 cerrado, verde 131/131 en el holdout `nuevos`).
**Este archivo manda sobre el plan del Hito 2 de aquel handoff:** el orden cambió.

## 1. Dónde estamos, en tres líneas

- El Hito 2 (más verde sin perder el 100 %) **arrancó**, con un orden nuevo que el usuario aprobó.
- Esta sesión se hizo en un PC **sin `datos/`**: todo lo hecho es sin llamadas a la API ni datos
  reales (criterios, código de medición, una regla más estricta). Nada se midió todavía.
- **Lo siguiente es el paso 0**, que necesita los datos. Alguien los va a mandar desde el otro PC.

## 2. Qué se hizo en esta sesión, en orden

### 2.1 Revisión escéptica del plan del Hito 2
El usuario pidió una segunda opinión. Conclusión: la dirección es buena (conseguir la prueba que
falta, nunca relajar reglas; calibrar con `ajuste` y medir en un holdout), pero el orden y la forma
de medir tenían problemas:

1. **La tabla de motivos del plan es vieja** (v1b, 2.295 valores): es anterior a la v2 y a sacar el
   texto libre del verde. La cobertura cae de 38,5 % en `ajuste` a 22,5 % en `nuevos` y nadie
   explicó por qué. Hay que priorizar con la población de un holdout, no solo con `ajuste`.
2. **Los números no estaban demostrados**: en la muestra de `nuevos` hubo un solo número.
3. **Medir sobre todos los verdes no detecta errores de una clase nueva y chica**: hay que muestrear
   solo lo que pasó a verde, por estrato.
4. **Un solo revisor Sonnet** puede dejar pasar un error en verde (Elementos B: 16 % de fallos del
   primer revisor). Hace falta otro revisor independiente.
5. **Los holdouts se gastan**: un holdout por paso consume municipios. Agrupar cambios por holdout.

Riesgos por paso que se acordaron:
- «No» dudosos con re-pregunta a la IA: una respuesta del modelo no es una comprobación de
  programa. Solo sirve un **clasificador determinista del título del artículo**; va casi al final.
- OCR: abre documentos que hoy no se miden (el holdout excluye los escaneados) y obliga a comparar
  con búsqueda aproximada, que es relajar la regla. Va aparte y al final.
- Tablas en imagen: que el modelo y Tesseract coincidan no es una comprobación hecha por un
  programa. Primero solo tablas con capa de texto.

### 2.2 Orden nuevo del Hito 2 (aprobado por el usuario)

| Paso | Qué | Estado |
|---|---|---|
| 0 | Motivos de amarillo de la v3 en `ajuste` y `nuevos`; explicar la caída de cobertura; contar los números que pasarían la regla | **Pendiente: necesita datos.** El código está listo (`motor diagnostico`) |
| 1 | Cerrar criterios ambiguos | **Hecho** (R13–R19) |
| 2 | Citas: guiones de corte de línea y citas cortas, solo documentos digitales | Pendiente (mirar primero cómo fallan las 119 citas reales) |
| 3 | Tarifas con capa de texto: recálculo determinista de mínimo y máximo (R10, R18) | Pendiente |
| 4 | «No» dudosos, solo con un clasificador determinista de títulos | Pendiente |
| 5 | OCR, tablas en imagen, genéricos | Al final |
| — | Medir los números para devolverlos al verde | Cuando haya una muestra que los cubra |

Pregunta abierta al usuario, sin respuesta todavía: **¿qué variables pesan más para el uso final
de la ficha?** (tarifas, sí/no de no sujetas o elementos). Si son las tarifas, el paso 3 puede ir
antes que el 2. Pregúntala de nuevo cuando muestres el diagnóstico del paso 0.

### 2.3 Paso 1 hecho: enmienda 1 de `criterios-oro.md` (commit `d1a67d1`)
El usuario aprobó las 7 recomendaciones. Reglas nuevas:

- **R13** Remisión genérica al art. 39 de la Ley 14: no hace `si` a ningún campo; `otra = no`.
- **R14** Exención ≠ no sujeción, salvo que el texto diga «no sujeta» o «no causa el impuesto».
- **R15** Margen de combustibles para «los distribuidores» sin restringir: `si` en mayorista y en
  minorista. Gas propano solo si lo nombra (o GLP, gas licuado).
- **R16** EPS/IPS: «no forman parte de la base» es base especial, no no sujeción.
- **R17** «Número de meses del año»: `anual = si`; la fracción de año no es período compuesto.
- **R18** Fila genérica dentro de una sección de la tabla: cuenta para el mínimo y el máximo.
- **R19** `cual` transcribe todas las actividades que sostienen `otra = si`; los `cual` sí/no de
  base especial se rigen como `otra`.

**Pendiente de esta enmienda:**
- Cambios de catálogo de R13, R15, R16 y R19: anotados en la tabla de pendientes de
  `criterios-oro.md`, **no aplicados**. Cambian el prompt y con él la caché del LLM; se aplican
  junto con la próxima corrida de `ajuste` y su medición.
- **R16 contradice correcciones viejas del overlay** (al menos Tausa `f9b56568`, campo
  `ips_y_eps_por_los_ingresos_del_pos`). Cuando haya datos: buscar en
  `motor/catalogo/oro_correcciones.csv` las correcciones a `si` de ese campo apoyadas en «no forman
  parte de la base» y pasarlas a duda.

### 2.4 Infraestructura de medición (commit `ec8faaf`)
Todo con TDD, probado con fixtures; **no se probó con datos reales**.

- **Holdouts sucesivos** (`corrida.es_holdout`, `corrida.nuevos(grupo=…)`):
  `motor extraer --grupo nuevos2 --estrategia completa` elige 40 acuerdos y los fija en
  `datos/extraccion/nuevos2.csv`. Excluye el oro, la partición y los **documentos y municipios** de
  los holdouts que ya existen (si no, saldría otra versión del mismo acuerdo). Semilla
  `SEMILLA + número`. `nuevos` queda igual que antes.
- **Muestra del delta** (`revision_verde.delta` y `armar_delta`):
  `motor revision-verdes-armar --grupo nuevos2 --base <valores con la regla congelada>` toma solo
  lo que pasó de amarillo a verde, y lo que sigue verde con otro valor (estrato `valor_cambiado`).
  Hasta `--n-por-estrato` (50) por estrato; estrato = motivo de amarillo de la base. Lista
  `revision_<holdout>_delta.csv` con ids `D###`, en orden al azar; el estrato va solo en la clave
  (`datos/extraccion/revision_<holdout>_delta_clave.csv`), porque el motivo sugiere el valor.
- **Dos revisores** (`revision_verde.medir_doble`):
  `motor revision-verdes-medir --grupo nuevos2 --delta --a A.csv --b B.csv [--adjudicacion adj.csv]`.
  Solo cuenta lo que A y B confirman con el mismo valor. Si discrepan o uno duda, el ítem va a
  desacuerdos y el informe dice «Medición incompleta» hasta adjudicarlo. Informa el acuerdo entre
  revisores y el acierto por estrato con su intervalo de Wilson.
- **Paso 0** (`motor/src/motor/diagnostico.py`):
  `motor diagnostico [--grupos ajuste nuevos]` escribe `docs/informes/diagnostico-amarillos.md`
  con la cobertura por clase de campo (presencia, si_no, numero, tarifa, texto_libre) y por hoja,
  los motivos de amarillo (único y en cualquier posición), los verdes numéricos y, en grupos con oro,
  cuántos de cada motivo único estaban bien (`eval_valor.ResultadoValor.ok_por_valor`, nuevo).

### 2.5 Regla v3: números fuera del verde (etiqueta `verde-congelado-v3`)
Decisión del usuario (opción a): mientras no haya una medición propia, **ningún número es verde**.
- `verde_verificado.NUMEROS_VERDES = False`; motivo `numero_sin_medir` en todo campo `numero` fuera
  de Tarifas. La comprobación del número en la cita se sigue haciendo y queda en los motivos.
- Es un endurecimiento: solo baja la cobertura. Explicado en `docs/informes/verde-verificado.md`
  (sección «Regla congelada v3»). **La base para medir cada cambio del Hito 2 es la v3.**
- Las extracciones y los `valores_*.csv` viejos se recalculan sin la API con
  `motor verde-valor --grupo …`.

### 2.6 Plantilla de los revisores
`motor/scripts/prompt_revisor.md`: cómo se lanzan A y B (Sonnet, en paralelo, lotes de 30 a 75,
archivos separados, sin verse entre ellos ni ver la clave) y el prompt exacto con llaves
`{REVISOR}`, `{LOTE}`, `{HOLDOUT}`, `{LISTA}` y `{SALIDA}`. Úsala tal cual en cada revisión.

### 2.7 Configuración del PC Kubuntu (fuera del repo)
- `OPENCODE_GO_API_KEY` quedó en `~/.profile` y responde (llamada de prueba con el cliente del
  motor). El test oficial (`tests/test_llm.py -k opencode`) se salta mientras no exista
  `datos/fuente`. **No imprimas la clave.** El usuario la pegó en el chat: si quiere, la rota.
- **Bug de `harness` arreglado:** `~/.claude/CLAUDE.md` y `~/.config/opencode/AGENTS.md` eran
  enlaces de octubre a `~/.agents/AGENTS.md`. `harness sync` escribía los tres sobre el mismo
  archivo y ganaba la última escritura (solo `comun.md`): Claude no recibía `claude.md`, que trae la
  guía de delegación y elección de modelo. Ahora son archivos reales y `harness` reemplaza un enlace
  así cuando genera (commit `e8f80d5` en `agents-config`, subido con `harness push`). **En el otro
  PC basta `harness pull` y `harness sync`**; comprobar con `harness doctor` y
  `grep -c Delegación ~/.claude/CLAUDE.md`.

## 3. Estado al cerrar
- `main` = `origin/main`. Etiquetas: `verde-congelado-v1`, `-v2`, `-v3`.
- Pasan los 402 tests (`uv run pytest -m "not datos"`). No hay `ruff` instalado.
- `datos/` **no existe** en el PC Kubuntu. En el otro PC está completo.

## 4. Qué hacer ahora, paso a paso

1. **Datos.** Si estás en el PC Kubuntu, comprobar que llegó `datos/` a la raíz del repo, con
   `corpus`, `extraccion`, `oro`, `matriz`, `fuente` e `inventario`. Lo indispensable:
   `extraccion` (extracciones, caché y claves), `oro` y el texto de `corpus`. El zip
   `OneDrive_2026-11-26.zip` no sirve: es el original, sin el trabajo posterior. Luego
   `uv run pytest -m datos tests/test_llm.py -k opencode -q` → `1 passed`.
2. **Paso 0** (sin API, desde `motor/`):
   ```
   uv run motor verde-valor --grupo ajuste
   uv run motor verde-valor --grupo nuevos
   uv run motor diagnostico
   ```
   Antes de recalcular, **guarda una copia** de `datos/extraccion/valores_<grupo>_completa.csv`
   (regla v2) por si hace falta comparar. Lee `docs/informes/diagnostico-amarillos.md` y responde:
   - qué motivos pesan en `nuevos` frente a `ajuste`, y por qué cae la cobertura (¿documentos más
     largos o distintos, más tarifas, más `concepto_en_documento`?);
   - cuántos números quedan con motivo único `numero_sin_medir` (los que habría que medir).
3. **Mostrarle el diagnóstico al usuario** y volver a preguntar qué variables pesan más. Con eso se
   decide si el paso siguiente es el 2 (citas) o el 3 (tarifas).
4. **Revisar R16 en el overlay** (sección 2.3).
5. Cada cambio de regla sigue el protocolo:
   1. diseñar y calibrar solo con `ajuste`;
   2. congelar con una etiqueta `verde-congelado-vN`;
   3. holdout nuevo (`motor extraer --grupo nuevosN --estrategia completa`, luego
      `motor verde-valor --grupo nuevosN` con la regla congelada **y** con la nueva, guardando los
      dos CSV);
   4. `revision-verdes-armar --base`, dos revisores con `scripts/prompt_revisor.md`, adjudicar
      desacuerdos, `revision-verdes-medir --delta --a --b`;
   5. **un solo error en verde y el cambio no entra**. Para decir «≥ 99 %» hacen falta ~300 verdes
      revisados sin errores; con varios cambios, agruparlos en un mismo holdout y estratificar.

## 5. Preferencias del usuario vistas en esta sesión
- Quiere opiniones escépticas y recomendaciones claras, no listas de opciones sin postura.
- Las explicaciones van en el chat, cortas y concretas; la documentación del proyecto va en `.md`
  del repo. Nada de artefactos ni docs de claude.ai.
- Quiere ver cuándo se usan subagentes y por qué. No lances agentes sin algo que hacer; cuando los
  lances, dilo.
- Antes de un plan o roadmap, carga el skill `estimacion` (esta sesión no lo hizo al reordenar el
  Hito 2; no se dieron duraciones).
- Push a `origin main` después de cada commit, sin preguntar (autorizado).

## 6. Paso 0 hecho (2026-12-03, PC Kubuntu con `datos/`)

- `datos/` llegó completo. El zip de OneDrive era una copia byte a byte de `datos/fuente` (mismos
  905 archivos y tamaños) y se mandó a la papelera. La clave de Go responde; pasan los 402 tests.
- Respaldo de los `valores_*_completa.csv` con regla v2 en `datos/extraccion/respaldo_2026-12-03_v2/`.
  Recalculados con v3 `ajuste`, `nuevos` y `prueba` (sin API).
- Informe: `docs/informes/diagnostico-amarillos.md`. Conclusiones:
  - Con la v3 la brecha casi desaparece: cobertura 24,9 % en `ajuste` y 20,9 % en `nuevos`. La
    caída vieja (38,5 % → 22,5 %) venía sobre todo del texto libre y los números que la v2 dejaba
    verdes en `ajuste`. Lo que queda: más sin extracción en `nuevos` (19,2 % frente a 14,8 %) y
    mucho más `otro_tributo` (88 frente a 25) e `ica_no_nombrado` (54 frente a 8) como motivo único,
    que bajan «Actividades No Sujetas» de 59,8 % a 40,6 %.
  - `tarifa_sin_recalculo` es el motivo más grande (908 en `ajuste`, 1.023 en `nuevos`) y la hoja
    Tarifas tiene 2 % de cobertura. Además el modelo acierta solo el 58,5 % de esas tarifas: es la
    peor clase en acierto y en verde.
  - `concepto_en_documento` es el segundo (746 / 860), con 90,6 % de acierto: es el paso 4.
  - Los motivos de citas (paso 2) son chicos: `cita_no_verificada` 33, `cita_corta_insuficiente` 7
    como motivo único en `ajuste`.
  - `numero_sin_medir` como motivo único: 9 en cada grupo. Medir los números no vale la pena aún.
- **Decisión (el usuario la delegó):** el paso siguiente es el **3 (tarifas)**. El paso 2 se baja de
  prioridad y, si se hace, va en el mismo holdout que otro cambio.
- **R16 y el overlay: no hay contradicción.** Tausa `f9b56568` tiene dos correcciones, las dos
  coherentes con R16: `ips_y_eps_por_los_ingresos_del_pos` de `si` a `no` y
  `base_gravable_especial.ips_eps_arl_y_ars` de `no` a `si`. La única corrección a `si` de no
  sujeción (Corozal `a690518f`, art. 106 num. 3) es una no sujeción explícita.

## 7. Paso 3 (tarifas CIIU) construido y apagado (2026-12-03)

- Diseño `docs/superpowers/specs/2026-12-03-tarifas-ciiu-design.md` (con enmienda 1), plan
  `docs/superpowers/plans/2026-12-03-tarifas-ciiu.md`, lista oficial `motor/catalogo/ciiu_rev4ac.csv`.
- Calibración en `ajuste`: 11 tarifas verdes de 1.470 (5 revisadas a mano correctas; 6 que el oro
  marca distintas son error del oro en `35a80f80`). Por debajo del umbral acordado (~100):
  **`TARIFAS_VERDES = False`**. Informe: `docs/informes/tarifas-ciiu-calibracion.md`.
- Pendiente: revisión ciega de las tarifas de `35a80f80` (el oro copió 8 del art. 107, informales).
- Siguiente paso propuesto: el 4 («no» dudosos con clasificador determinista de títulos).
- En este PC el equipo se suspende solo: para corridas largas, `systemd-inhibit` o el «mantener
  despierto» de la app.
