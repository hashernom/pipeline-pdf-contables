# Handoff: Hito 1 "verde verificado" cerrado, Hito 2 pendiente (2026-12-02)

Léelo entero antes de seguir, junto con `AGENTS.md` en la raíz, que trae el setup, las reglas de trabajo
y el estado. Este archivo cuenta todo lo que se hizo entre el 2026-11-30 y el 2026-12-02 y cómo
arrancar el Hito 2. **El usuario todavía no autorizó empezar el Hito 2:** confírmalo con él antes de
escribir código.

## 1. Contexto en tres líneas

- El motor (`motor/`) lee acuerdos municipales de ICA en PDF y llena ~70 variables con
  DeepSeek V4.1 Flash. A cada valor le pone un semáforo: verde, amarillo o sin extracción.
- **El requisito del usuario es que un verde sea correcto el 100 % de las veces.** Primero la
  confianza, después la cobertura.
- Verde ya no significa "la IA está segura". Significa **"un programa lo comprobó contra el PDF"**.

## 2. Decisiones y preferencias del usuario (vigentes)

- **Proveedor:** OpenCode Go por defecto (variable `OPENCODE_GO_API_KEY`), usado "sin límite y según
  haga falta". El motor espera solo cuando se agota un tope. DeepSeek directo (`DEEPSEEK_API_KEY`)
  queda de respaldo, con saldo casi en cero. **En un PC nuevo, recuérdale al usuario que defina la
  clave** (ver AGENTS.md).
- **Sin segundo modelo:** nada de DeepSeek Pro ni de modelos viejos para verificar. La segunda lectura
  del verde es determinista (regex y búsqueda en el documento).
- **Las extracciones en vivo las corre el agente**, no el usuario.
- **Push a `origin main` después de cada commit**, sin preguntar (autorizado). Nunca subir
  `.claude/launch.json` ni claves.
- **Nada de artefactos ni docs de claude.ai:** las explicaciones van en el chat; la documentación del
  proyecto, en `.md` del repo.
- **Cuidar el uso de Claude:** la revisión de 2.268 ítems con agentes de cientos de ítems salió muy
  cara. En tareas de volumen, lotes de 30 a 75 ítems por agente. Consultar antes de lanzar controles
  extra caros. Si un agente se corta, reanudarlo (SendMessage), no relanzarlo.
- **Modelos de subagentes:** Sonnet para revisiones y código acotado; Opus para el diseño del motor.
  El CLAUDE.md global trae una guía de delegación nueva (subida con `harness push`).
- **El set de oro NO es la verdad absoluta:** tiene muchos errores. Todo desacuerdo verde contra el oro
  se revisa a ciegas contra el PDF; lo ambiguo queda como duda y nunca cuenta a favor del motor.

## 3. Qué se hizo, en orden

### 3.1 Revisión ciega del oro del grupo `prueba` (2026-11-30/12-01)
- Se revisaron 2.268 ítems: todos los desacuerdos más una muestra de los acuerdos.
- Elementos B se revisó dos veces, porque un control encontró que el primer revisor había dejado pasar
  errores en el 16 % de lo que marcó sin cambio.
- Las correcciones de Tarifas tuvieron segunda lectura: 74 de 76 se confirmaron.
- Resultado: 591 correcciones fusionadas. `prueba` quedó en 83,7 % original → 90,7 % corregido →
  **88,0 % ajustado**.
- Informe: `docs/informes/revision-oro-prueba.md`. Script nuevo: `motor/scripts/validar_decisiones.py`.

### 3.2 Semáforo estricto (agente Opus)
- `semaforo_estricto.py` y `uv run motor semaforo`. Informe: `docs/informes/semaforo-estricto.md`.
- `otro_tributo` funciona: atrapa citas tomadas del predial y de otros impuestos.
- `sin_soporte` resultó demasiado agresivo: sacaba del verde valores que estaban bien.
- Quedó superado por el verde por valor (3.4), pero `otro_tributo` se reusa ahí.

### 3.3 Proveedor OpenCode Go (commit `e66abd8`)
- `config.PROVEEDORES` y `MOTOR_PROVEEDOR=opencode_go|deepseek`.
- El pedido sigue diciendo `deepseek-flash`, así que la caché se comparte entre proveedores; el
  transporte lo traduce a `deepseek-v4.1-flash`.
- Go manda `User-Agent: pipeline-pdf-contables/1.0` y `x-opencode-session` (un id estable por
  documento).
- Con Go no aplica el tope en USD. Cuando se agota un tope de uso, el motor consulta
  `/inference/go/v1/usage` y espera hasta que se libere.
- Prueba en vivo: `uv run pytest -m datos tests/test_llm.py -k opencode -q` → `1 passed`.

### 3.4 Hito 1: verde verificado por valor (agente Opus, varias iteraciones)
- **Prompt nuevo** (`SISTEMA` en `extractor.py`): una cita por cada campo, con `{valor, unidad, cita,
  pagina, no_regulado}`. El prompt viejo se conserva como `SISTEMA_BLOQUE`.
- **Semáforo por valor** (`verde_verificado.py`). Un valor es verde solo si pasa todo:
  1. cita literal en su folio;
  2. articulado del ICA, sin `otro_tributo`;
  3. la cita viene del artículo del elemento;
  4. para un `si`: el concepto aparece en la cita o en el artículo, sin negación;
  5. para un `no`: el concepto no aparece en ningún artículo del ICA del documento.
- **Nunca son verdes:**
  - tarifas numéricas (`tarifa_sin_recalculo`);
  - genéricos `otra` y `otros`;
  - texto libre;
  - seis campos que piden interpretar (`si_requiere_criterio`);
  - remisión genérica a la Ley 14 (`remision_generica`);
  - artículos de exenciones en no sujetas.
- **Comandos:** `motor verde-valor`, `motor evaluar-valor` (los dos con `--grupo`),
  `motor revision-verdes-armar` y `motor revision-verdes-medir` (holdout sin oro).
- **Iteraciones:**

  | Versión | Qué hizo | Resultado |
  |---|---|---|
  | Línea de base, con las extracciones viejas | Primera medición | Verde 99,0 % en `ajuste` |
  | Corrida real con el prompt nuevo (Go, 30 docs) | — | Verde 93,6 % |
  | Revisión ciega de 150 verdes | 40 de los 75 errores eran del oro; se corrigió el overlay | — |
  | v1b | Tarifas fuera del verde, genéricos fuera, sinónimos | Verde 100 % en `ajuste` |
  | v1c | Citas cortas verificadas dentro del artículo del bloque | Cobertura 45,2 % en `ajuste` |
  | Etiqueta `verde-congelado-v1` → `prueba` (104 docs) | Verde 97,6 % contra el oro | Revisión ciega de 158 verdes: 52 de 79 errores eran del oro; quedaron 6 errores claros y 21 dudas |
  | v2 | Artículo del elemento, exenciones, remisión genérica, conceptos más estrictos | Etiqueta `verde-congelado-v2` |

  `prueba` ya está **gastado**: sus casos se usaron para diseñar la v2.
- **Medición final (holdout `nuevos`):**
  - 40 acuerdos sin oro (`datos/extraccion/nuevos.csv`) y 1.514 verdes.
  - Muestra ciega de 150, revisada contra el PDF por 3 revisores Sonnet.
  - **Sí/No y numéricos: 131/131 correctos** (Wilson 95 %: ≥ 97,1 %; regla de 3: error < 2,3 %).
    Las 5 dudas coinciden con la mejor lectura del revisor.
  - Texto libre: no es comparable como valor. Por eso ahora **nunca es verde** (commit `39be1d0`).
  - En la muestra hubo un solo número (fuera de tarifas): la confianza demostrada es para los sí/no.
  - Cobertura verde en `nuevos`: 22,5 % de los valores.
- **Informe completo:** `docs/informes/verde-verificado.md` (secciones Hito 1, 1b, 1c, Regla
  congelada, Regla congelada v2 y Medición final).
- **Bug arreglado de paso** (`7eec482`): dos regex tenían `\b` convertido en retroceso.
- **Costo equivalente de las corridas con Go:** ajuste 3,3 USD, prueba 13,6 USD, nuevos 6,9 USD.
  Lo cubre la suscripción de Go.

### 3.5 Revisiones ciegas de verdes contra el oro
- Scripts reutilizables (antes vivían en el scratchpad): `motor/scripts/revision_verdes_oro/`.
  - `armar.py`: lista de N verdes errados mezclados con N aciertos, más la clave.
  - `cruzar.py`: cruza las decisiones con la clave.
  - `fusionar.py`: valida y fusiona las correcciones al overlay; maneja reversiones y evidencias no
    verificables.
  - Están con las rutas del grupo `prueba` (`revision_verdesp_prueba*`, ids `W###`); para otro grupo,
    cambia las rutas. Se corren desde `motor/` con `uv run python`.
- Listas y decisiones commiteadas en `motor/catalogo/`:
  - `revision_verdes_ajuste.csv`, `decisiones_verdes_ajuste_{1,2}.csv`, `oro_revision_verdes_ajuste.csv`;
  - `revision_verdesp_prueba.csv`, `decisiones_verdesp_prueba_{1,2}.csv`, `oro_revision_verdesp_prueba.csv`;
  - `revision_nuevos_verdes.csv` y `decisiones_nuevos_{1,2,3}.csv`.
- Las claves privadas están en `datos/extraccion/*_clave.csv` (fuera de git). **No abrirlas** al
  revisar.
- **Respaldo:** las extracciones viejas, de una cita por bloque, están en
  `datos/extraccion/respaldo_2026-12-01/`.

## 4. Estado al cerrar

- `main` está igual que `origin/main`. Etiquetas: `verde-congelado-v1` y `verde-congelado-v2`.
  Pasan los 387 tests (`uv run pytest -m "not datos"`).
- Las extracciones vigentes de `ajuste`, `prueba` y `nuevos` usan el prompt de cita por valor.
- El overlay del oro tiene ~874 correcciones (`motor/catalogo/oro_correcciones.csv`).
- **Pendiente del handoff anterior que sigue abierto:** cambios de catálogo y prompt derivados de
  R03–R08 (artículo de hecho imponible, EICE en parágrafos, la fórmula no es cita de ley, inicio de
  actividades frente a primer ingreso). Algunos ya los resuelve el semáforo, pero el catálogo no se
  tocó.

## 5. Hito 2: subir la cobertura del verde sin perder el 100 %

Principio: **conseguir la prueba que hoy falta, nunca relajar reglas.** Los amarillos de `ajuste` por
motivo único, con la fracción que estaba bien:

| Motivo | Valores | Correctos | Idea |
|---|---|---|---|
| `tarifa_sin_recalculo` | 280 | 58 % | Recalcular el mínimo y el máximo desde la tabla |
| `concepto_en_documento` (no dudoso) | 259 | 91 % | Re-pregunta dirigida |
| `generico_no_verificable` | 124 | 86 % | Elemento concreto con cita, al final |
| `cita_no_verificada` | 119 | 97 % | Arreglar el verificador y OCR |
| `si_requiere_criterio` | 48 | 83 % | Re-pregunta o criterio |

Orden propuesto, del más barato y seguro al más difícil:

1. **Citas no verificadas.**
   - Guiones de corte de línea ("in- muebles").
   - Citas cortas: pedir una más larga en una re-pregunta.
   - Folios escaneados sin texto: OCR con PyMuPDF y Tesseract `spa`. Antes de instalar, consulta
     context7.
2. **«No» dudosos.** Re-pregunta a la IA con el artículo exacto donde aparece el concepto: "¿este
   artículo incluye a X como <elemento>? cita". Un programa verifica la cita y el título del artículo.
   Si el artículo es de otro tema (declaración, retención…), el `no` queda demostrado.
3. **Tarifas.** Reconstruir la tabla de forma determinista (`page.find_tables` o palabras con
   coordenadas en PyMuPDF; consulta context7) y calcular el mínimo y el máximo por sección según R10.
   Verde solo si el valor de la IA coincide con el recálculo. Para tablas en imagen: el modelo de Go
   acepta imágenes como entrada, y OCR de respaldo. En ajuste, 3 bloques con tabla en imagen explican
   la mitad de los errores de Tarifas (diagnóstico en `docs/informes/semaforo-estricto.md`).
4. **Criterios ambiguos.** Enmienda fechada de `docs/informes/criterios-oro.md`. Pendientes:
   - remisión al art. 39 de la Ley 14;
   - exentas frente a no sujetas;
   - margen de combustibles sin separar mayorista y minorista;
   - EPS/IPS;
   - período como "número de meses";
   - filas genéricas en las tablas de tarifas;
   - campos `otra` frente a `cual`.
5. **Genéricos y campos de interpretación.** Al final y con cuidado: el elemento concreto con cita, y
   que no repita otro campo.
6. **Bucle de mejora:** cada amarillo revisado por una persona se vuelve regla o test.

**Protocolo de medición (obligatorio en cada paso):**
1. Diseñar y calibrar solo con `ajuste`.
2. Congelar la regla con una etiqueta git `verde-congelado-vN`.
3. Medir en un **holdout nuevo**: otros documentos del corpus sin oro, `motor extraer --grupo …` con
   otra semilla, `revision-verdes-armar`, revisión ciega en lotes de 50 y `revision-verdes-medir`.
4. **Si entra un solo error en verde, el cambio no entra.**
5. Para afirmar "≥ 99 %" se necesitan unos 300 verdes revisados sin errores.

Para elegir un holdout nuevo hay que agregar una semilla o una exclusión al selector de `nuevos`, de
modo que no repita los 40 documentos ya usados.
