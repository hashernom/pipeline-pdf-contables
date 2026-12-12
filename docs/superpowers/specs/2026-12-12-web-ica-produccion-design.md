# Especificación de diseño: Web ICA conectada al motor local (Hito de producción)

Fecha: 2026-12-12.
Estado: Borrador para revisión del usuario.
Tecnologías consultadas en Context7: **Next.js 16.4.3** (`cacheComponents`, `Route Handlers`, `FormData`), **FastAPI** (`UploadFile`, `FileResponse`, `EventSourceResponse`), **PyMuPDF** (`search_for`, `get_text("words")`, `rotation_matrix`).

---

## 1. Propósito, alcance y principios

### Objetivo
Permitir que un estudiante suba cualquier PDF real de un acuerdo municipal colombiano del impuesto de industria y comercio (ICA) en `web/`, el motor Python (`motor/`) lo procese de punta a punta y la interfaz lo abra en el visor con todas sus guías visuales: citas resaltadas sobre el PDF real, semáforo con explicación clara, amarillos accionables, tabla de tarifas verificada fila por fila y exportación final a Excel/CSV.

### Decisiones acordadas
- **Despliegue:** aplicación **local** conectada directo al motor Python (sin login, sin Supabase ni infraestructura en la nube en esta primera versión).
- **Tarifas:** se reemplazan las 51 casillas CIIU heredadas por la **Tabla de tarifas verificada fila por fila** (`tabla-tarifas-v6`), sumando **confirmación por lote** cuando una tabla queda amarilla solo por `fila_sin_unidad`.
- **Enfoque de `web/`:** centrado en el flujo real del estudiante (subir PDF, historial local de PDFs procesados, revisar y exportar). Se eliminan los mocks de estados financieros y se dejan las pantallas de Coordinación para una fase multiusuario posterior.
- **Reglas congeladas intactas:** `verde-congelado-v7` ([verde_verificado.py](file:///home/santiafanador24/Proyectos/pipeline-pdf-contables/motor/src/motor/verde_verificado.py)) y `tabla-tarifas-v6` ([tabla_tarifas.py](file:///home/santiafanador24/Proyectos/pipeline-pdf-contables/motor/src/motor/tabla_tarifas.py)) no se relajan ni se alteran. Los 600 tests offline existentes deben seguir pasando.
- **Idioma y sistema visual:** español de Colombia; se conserva el diseño *Folio* documentado en [DESIGN.md](file:///home/santiafanador24/Proyectos/pipeline-pdf-contables/DESIGN.md) y el visor PDF.js con cajas y marcado por arrastre de [visor-pdf.tsx](file:///home/santiafanador24/Proyectos/pipeline-pdf-contables/web/src/components/pdf/visor-pdf.tsx).

### Fuera de alcance
- OCR de páginas escaneadas (sigue en la rama separada del proyecto; la compuerta de entrada informa con honestidad qué páginas son escaneadas).
- Cuentas de usuario, autenticación, asignación de lotes y panel de Coordinación.
- Cambios a los umbrales o criterios de `verde-congelado-v7` o `tabla-tarifas-v6`.

---

## 2. Arquitectura general (Enfoque A)

```mermaid
flowchart LR
    U[Estudiante<br/>Navegador :3000] --> WEB[web/ · Next.js 16<br/>Visor PDF.js + Revisión ICA]
    WEB -- HTTP JSON / Upload / Export --> API[motor/api.py · FastAPI :8000]
    WEB -- SSE EventSourceResponse --> API
    WEB -- FileResponse Range --> API
    API --> FICHA[motor/ficha.py<br/>Compuerta + v7 + tarifas v6 + cajas]
    FICHA --> LLM[OpenCode Go / DeepSeek<br/>+ caché compartida]
    FICHA --> STORE[(datos/app/&lt;sha256&gt;/<br/>original.pdf · resultado.json · revision.json)]
```

### Componentes nuevos en `motor/`

1. **`motor/catalogo/ejemplos_produccion.json`** (versionado en git)
   - Contiene los 3 ejemplos de referencia por bloque de `Elementos del tributo` y `Actividades No Sujetas` (15 bloques), exportados una única vez desde el grupo `ajuste` mediante un comando/script reproducible.
   - Desacopla la ejecución en vivo de `datos/oro/set_de_oro.csv`, permitiendo procesar PDFs nuevos incluso en máquinas sin los 8 GB del corpus histórico.

2. **`motor/src/motor/cajas.py`** (ubicación de citas y evidencias accionables)
   - `caja_cita(page: pymupdf.Page, texto: str) -> Caja | None`: extrae `page.get_text("words")`, normaliza cada token con `motor.normalizar.texto_busqueda` (tolerante a tildes, mayúsculas, guiones de corte y saltos de línea), localiza la subsecuencia de palabras que mejor empareja la cita (primero exacta; si no, ventana de mayor coincidencia >= 85 %), une los `Rect` de las palabras encontradas y aplica `rect * page.rotation_matrix` cuando `page.rotation != 0` para que las coordenadas coincidan con `page.getViewport({ scale: 1 })` de PDF.js.
   - `caja_fila_tarifa(page: pymupdf.Page, codigo: str, actividad: str, tarifa: str) -> Caja | None`: ubica la banda horizontal de la fila en la página combinando el código y el inicio de la actividad con `get_text("words")` + `rotation_matrix`.
   - `mencion_sospechosa(doc: vv.Documento, campo: Campo, hoja: str, pdf: pymupdf.Document) -> Mencion | None`: para campos amarillos por `concepto_en_documento:<folio>`, localiza la primera aparición válida del concepto en el índice de `verde_verificado`, construye un extracto literal de 2 líneas alrededor de esa línea y calcula su `Caja` en el folio correspondiente.
   - `explicar_motivo(motivo: str) -> str`: diccionario completo que traduce cada código interno (`sin_soporte`, `concepto_en_documento`, `articulo_de_otro_elemento`, `otro_tributo`, `ica_no_nombrado`, `generico_no_verificable`, `texto_libre`, `si_requiere_criterio`, `remision_generica`, `fila_sin_unidad`, etc.) a una explicación clara en español para estudiantes de Contaduría.

3. **`motor/src/motor/ficha.py`** (orquestador PDF → Ficha ICA)
   - `diagnosticar_pdf(pdf_path: Path) -> DiagnosticoPdf`: recorre las páginas con `inventario.tipo_pagina`, cuenta `digital`, `capa_ocr`, `texto_corrupto`, `escaneada` y `vacia`, calcula menciones de «industria y comercio» y clasifica el documento:
     - `apto`: todas las páginas con contenido son `digital` (o >= 90 % digitales y 0 escaneadas).
     - `parcial`: mezcla páginas digitales y escaneadas/corruptas (o `capa_ocr`), con al menos 1 página digital o `capa_ocr` utilizable.
     - `requiere_ocr`: 0 páginas digitales ni `capa_ocr` utilizables.
     - Bandera independiente `parece_ica: bool` (`menciones_ica >= 3`): no bloquea el procesamiento, pero dispara una advertencia visible en la interfaz.
   - `localizar_paginas_tarifas(paginas: dict[int, str | None], digitales: set[int]) -> list[int]`: encuentra páginas candidatas de tabla de tarifas **sin llamar al LLM**, combinando `localizar.parece_tabla_tarifas` y el índice de tributos `vv.documento` (descartando páginas cuyo artículo pertenece a otro tributo) con fallback a palabras clave del bloque de tarifas.
   - `procesar_pdf(pdf_path: Path, ..., on_progreso: Callable[[EventoProgreso], None] | None = None) -> ResultadoFicha`:
     1. Diagnóstico y extracción de texto por página (`digital` y `capa_ocr`; las demás `None`). Si es `requiere_ocr`, devuelve el resultado de diagnóstico sin llamar al LLM.
     2. Extracción de los **15 bloques** de `Elementos del tributo` y `Actividades No Sujetas` usando `extractor.extraer_bloque(..., estrategia="completa")`, `ejemplos_produccion.json` y la caché compartida en `datos/extraccion/cache`. Reporta progreso por bloque (`bloque_i / 15`). Si un bloque falla por error de red/cuota, registra el error en ese bloque sin perder los demás.
     3. Verificación por valor con `verde-congelado-v7` (ya integrada en `extraer_bloque`), cálculo de `Caja` y de `Mencion` sospechosa para `concepto_en_documento`.
     4. Ejecución de `tabla_tarifas.tabla_verificada` (**`tabla-tarifas-v6`**) sobre las páginas localizadas y cálculo de `Caja` por fila. Detecta si existen filas retenidas únicamente por `fila_sin_unidad` y calcula el folio del encabezado de la tabla para la confirmación por lote.
     5. Retorna `ResultadoFicha` (modelo Pydantic serializable a JSON).

4. **`motor/src/motor/almacen.py`** (persistencia local y exportación)
   - Carpeta raíz configurable (`config.APP_DATOS = RAIZ / "datos/app"`).
   - Por cada documento (`doc_id = sha256[:12]`):
     - `original.pdf` (inmutable).
     - `resultado.json` (inmutable; solo cambia si el usuario pide reprocesar explícitamente).
     - `revision.json` (decisiones del estudiante, escrito de forma atómica vía archivo temporal + `os.replace`).
   - `exportar_excel(resultado, revision) -> bytes` con `openpyxl` (3 hojas: **Resumen**, **Ficha ICA**, **Tabla de tarifas**) y `exportar_csv(resultado, revision, parte: Literal["ficha", "tarifas"]) -> str`.

5. **`motor/src/motor/api.py` + subcomando `motor servir`**
   - Dependencias nuevas en `motor/pyproject.toml`: `fastapi`, `uvicorn[standard]`, `python-multipart` (y `httpx` en grupo `dev` para `TestClient`).
   - CORS habilitado para `http://localhost:3000` y `http://127.0.0.1:3000`.
   - Cola de procesamiento en memoria con `ThreadPoolExecutor(max_workers=2)` y estado/eventos por `doc_id` para alimentar SSE sin bloquear el loop principal.

---

## 3. Contratos de API y datos compartidos

### Endpoints HTTP (`localhost:8000`)

| Método y ruta | Propósito |
|---|---|
| `GET /api/salud` | Estado del motor, proveedor LLM activo (`opencode_go` / `deepseek` / `sin_clave`) y versiones de reglas (`verde-congelado-v7`, `tabla-tarifas-v6`). |
| `GET /api/documentos` | Lista de acuerdos guardados en `datos/app/` (metadatos, estado de proceso, diagnóstico de páginas y resumen de avance). |
| `POST /api/documentos` | Recibe `multipart/form-data` con `archivo` (`.pdf`), valida cabecera/apertura PyMuPDF, calcula `sha256`, reutiliza resultado si ya existe (salvo `?reprocesar=true`) o lanza el procesamiento en segundo plano. Devuelve `202` con `{ id, estado, ya_existia }`. |
| `GET /api/documentos/{id}/progreso` | Stream SSE (`EventSourceResponse`) con eventos `{ etapa, mensaje, actual, total, estado }` hasta `listo` o `error`. Si ya terminó, emite el evento final y cierra. |
| `GET /api/documentos/{id}` | Ficha completa: metadatos, diagnóstico de páginas, lista de páginas (`n`, `tipo`), bloques/campos ICA con cajas y menciones, tabla de tarifas con cajas y resumen de unidad, y `revision` actual. |
| `GET /api/documentos/{id}/pdf` | Sirve `original.pdf` con `FileResponse(..., media_type="application/pdf")` (soporte nativo de `Range`). |
| `POST /api/documentos/{id}/reintentar` | Reintenta solo los bloques que fallaron (o reprocesa desde cero si `?completo=true`), reutilizando caché LLM. |
| `PUT /api/documentos/{id}/decisiones` | Guarda o actualiza una o varias decisiones de campos de la Ficha ICA (incluye confirmar verdes en bloque y deshacer). Valida que toda corrección lleve `cita` y `folio`. |
| `PUT /api/documentos/{id}/tarifas/confirmar-unidad` | Confirma en bloque (o revierte) que las filas amarillas únicamente por `fila_sin_unidad` están en `por_mil`, registrando timestamp y folio del encabezado revisado. |
| `PUT /api/documentos/{id}/tarifas/{fila_id}` | Guarda una decisión sobre una fila puntual de la tabla de tarifas (`confirmado`, `corregido` con nueva tarifa/actividad, o `descartada`). |
| `GET /api/documentos/{id}/exportar?formato=xlsx\|csv&parte=ficha\|tarifas` | Descarga el Excel de 3 hojas o el CSV correspondiente con valores finales (decisión humana sobre motor). |
| `DELETE /api/documentos/{id}` | Elimina un documento local de `datos/app/` (opcional en la bandeja para limpiar pruebas). |

### Esquema clave de un campo ICA y una fila de tarifa

```ts
export interface Caja {
  x: number;
  y: number;
  w: number;
  h: number;
}

export interface MencionSospechosa {
  folio: number;
  extracto: string; // 2 líneas alrededor de la aparición del concepto
  caja: Caja | null;
}

export interface CampoFicha {
  key: string;             // p. ej. "elementos_del_tributo.sujeto_pasivos.fiducias"
  hoja: "Elementos del tributo" | "Actividades No Sujetas";
  bloqueKey: string;
  bloqueNombre: string;
  nombre: string;
  tipo: "si_no" | "numero" | "texto_libre";
  criterio: string;
  valor: string | null;
  semaforo: "verde" | "amarillo" | "sin_extraccion";
  motivoCodigo: string;
  motivoTexto: string;     // explicación en español claro
  articulo: string | null;
  folio: number | null;
  cita: string | null;
  caja: Caja | null;
  mencion: MencionSospechosa | null; // presente en `concepto_en_documento`
}

export interface FilaTarifa {
  id: string;              // estable dentro del documento (folio + índice)
  folio: number;
  codigo: string;
  actividad: string;
  tarifaPorMil: string;
  semaforo: "verde" | "amarillo";
  motivoCodigo: string;
  motivoTexto: string;
  caja: Caja | null;
}
```

---

## 4. Diseño de la interfaz (`web/`)

### Rutas y limpieza
- Se eliminan `web/src/lib/mock/`, `web/src/app/(coordinacion)/`, `web/src/components/coordinacion/`, `web/src/components/revision/coherencia.tsx`, `web/scripts/generate-mock-pdfs.mjs` y `web/public/mock/`.
- Se mantienen dos rutas limpias:
  1. **`/` — Portada y bandeja local:**
     - Banner discreto de estado del motor (`/api/salud`): muestra si el servidor está conectado y qué proveedor LLM está activo (o instrucciones claras si falta encender `uv run motor servir` o cargar `OPENCODE_GO_API_KEY`).
     - Zona de carga de PDF (arrastrar y soltar o selector de archivo) que valida extensión `.pdf` y sube directo a `POST /api/documentos`, redirigiendo a `/documentos/[id]`.
     - Tabla/lista de acuerdos procesados en esta máquina: archivo, fecha, diagnóstico de páginas (etiqueta `Digital` / `Parcial` / `Requiere OCR`), contadores separados de **Ficha ICA** y **Tabla de tarifas**, y acciones (`Revisar`, `Exportar .xlsx`).
  2. **`/documentos/[id]` — Progreso en vivo → Espacio de revisión ICA:**
     - **Estado procesando:** vista centrada con lista de etapas en vivo desde SSE (`Diagnóstico de páginas` → `Extracción de bloques (k/15)` → `Verificación verde-v7` → `Tabla de tarifas v6` → `Cajas de citas`), barra de progreso y aviso de error con botón reintentar si algo falla.
     - **Estado `requiere_ocr`:** muestra el desglose de páginas escaneadas/corruptas, explica que el motor no ejecuta OCR para no inventar citas y permite volver a portada o abrir el visor en modo manual.
     - **Estado listo (split-pane):**
       - **Barra superior:** volver a portada, nombre del acuerdo, alerta si `parcial` o `!parece_ica`, contadores separados de **Ficha ICA** y **Tabla de tarifas**, y menú **Exportar** (`.xlsx` / `.csv`).
       - **Panel izquierdo con dos pestañas:**
         - **Ficha ICA:** filtros (`Pendientes`, `Sin extracción`, `Amarillo`, `Verde`, `Todas` y filtro por hoja/bloque). Botón «Confirmar N verdes» (todos comprobados por código). Cada tarjeta muestra valor, criterio resumido, folio clicable, cita literal y explicación en español del motivo. Si trae `mencion`, muestra un recuadro con el extracto de 2 líneas y botón «Ver mención en folio X» que cambia el resaltado del visor a la caja de esa mención. Mantiene atajos de teclado (`j`/`k`, `Enter`, `e`, `n`, `[`/`]`, `Ctrl+Z`) y editor de corrección que exige cita + folio (usando el marcado por arrastre sobre el PDF).
         - **Tabla de tarifas:** buscador por código/actividad y filtro (`Todas`, `Amarillas`, `Verdes`). Si existen filas con `motivoCodigo === "fila_sin_unidad"`, muestra el **banner de confirmación por lote**: cuántas filas tienen código, actividad y número verificados sin unidad declarada, botón «Ver encabezado en folio X» y botón «Confirmar N filas en por mil» (reversible). Clic en cualquier fila enfoca su folio y caja en el visor; botón editar permite corregir tarifa/actividad o descartar la fila.
       - **Panel derecho (`visor-pdf.tsx`):** recibe `/api/documentos/{id}/pdf`, salta al folio seleccionado, resalta `caja` principal o de `mencion` con estilo diferenciado, y permite arrastrar un rectángulo para capturar cita literal + caja al corregir.
- **Compatibilidad Next.js 16 `cacheComponents`:** las llamadas a la API local en tiempo real se manejan desde componentes cliente o funciones dinámicas dentro de `<Suspense>`, manteniendo `npm run build` en verde sin errores de prerender.

### Arranque cómodo en local
- Un script ejecutable `scripts/dev.sh` en la raíz levanta en paralelo `uv run --directory motor motor servir` (puerto 8000) y `npm --prefix web run dev` (puerto 3000) y detiene ambos limpiamente con `Ctrl+C`.

---

## 5. Manejo de errores y casos borde

- **Archivo no-PDF o corrupto/cifrado:** `POST /api/documentos` devuelve `400` con mensaje claro; no se crea carpeta en `datos/app/`.
- **Sin clave LLM:** el servidor arranca igual; `/api/salud` reporta `proveedor: "sin_clave"`. Se pueden abrir documentos ya procesados, exportar, y si se sube un PDF nuevo se ejecuta la compuerta + tabla de tarifas (sin LLM) dejando los 15 bloques marcados con aviso para ejecutar cuando haya clave.
- **Error de red o cuota en uno o más bloques:** el motor no aborta todo el PDF; guarda lo completado y marca los bloques fallidos con botón «Reintentar bloques faltantes» (aprovecha la caché en disco de los bloques que ya salieron).
- **Citas sin caja encontrada (`caja: null`):** si por codificación rara del PDF no se encuentra el rectángulo exacto de una cita, el visor igual salta al folio correspondiente y muestra un aviso discreto ("Enfocado el folio X; no se pudo enmarcar el texto exacto"), sin romper la revisión.
- **Integridad de revisiones:** toda escritura en `revision.json` usa temporal + `os.replace` y lock por `doc_id` en el proceso FastAPI.

---

## 6. Verificación y pruebas (TDD)

1. **Suite `motor/` (`uv run pytest -m "not datos"`):**
   - Regresión: los **600 tests existentes** siguen pasando sin modificar reglas de `v7` ni `tabla-tarifas-v6`.
   - `tests/test_cajas.py`: PDF sintético creado en memoria con PyMuPDF (texto con tildes, guion de fin de línea, página rotada 90°, tabla de tarifas) verificando coordenadas tras `rotation_matrix` y extracción de `mencion_sospechosa`.
   - `tests/test_ficha.py`: flujo completo con cliente LLM simulado para PDF `apto`, `parcial`, `requiere_ocr`, PDF sin menciones ICA y fallo parcial en un bloque.
   - `tests/test_almacen.py`: guardado atómico de `revision.json` sin alterar `resultado.json`, validación de exportación `.xlsx` (3 hojas y preferencia de decisión humana sobre motor) y `.csv`.
   - `tests/test_api.py`: `FastAPI TestClient` probando subida, deduplicación por `sha256`, stream SSE, `FileResponse` del PDF, decisiones de ficha, confirmación por lote de unidad, edición de fila y descarga de Excel/CSV.
2. **Suite `web/`:**
   - `npm run typecheck`, `npm run lint` y `npm run build` en verde.
   - Prueba de humo en navegador real con un acuerdo digital real del corpus (p. ej. uno de `ajuste` con tabla de tarifas y `concepto_en_documento`), verificando visualmente que los recuadros caen sobre el texto real del PDF, que el SSE avanza en vivo y que el `.xlsx` exportado abre limpio.

---

## 7. Desglose por nodos y estimación

Base: **tabla inicial** (sin historial previo en `~/.agents/estimacion/historial.csv`).

### Nodos

- **Nodo N01: Contrato compartido y ejemplos de producción congelados**
  - **Depende de:** ninguno.
  - **Desbloquea:** N02, N03, N04.
  - **En paralelo con:** ninguno (fija el contrato).
  - **Contrato compartido:** modelos Pydantic (`ResultadoFicha`, `CampoFicha`, `FilaTarifa`, `MencionSospechosa`, `RevisionGuardada`, `EventoProgreso`) en `motor/src/motor/esquemas_app.py` y `motor/catalogo/ejemplos_produccion.json`.
  - **Tipo:** datos.
  - **Riesgo:** Bajo — esquema Pydantic validado por tests; si un campo sobra o falta, se detecta al instante.
  - **Horas dev:** **1–2 h** (tabla base datos-Bajo: 1–2 h).
  - **Verificación:** `uv run pytest -m "not datos" tests/test_esquemas_app.py` y comprobación de que `ejemplos_produccion.json` cubre los 15 bloques de Elementos + No Sujetas.
  - **Bloqueos externos:** ninguno.

- **Nodo N02: Orquestador `ficha.py`, localización determinista de tarifas y `cajas.py`**
  - **Depende de:** N01.
  - **Desbloquea:** N03, N07.
  - **En paralelo con:** N04 (una vez fijado el contrato en N01).
  - **Contrato compartido:** `ResultadoFicha`, `Caja`, `MencionSospechosa` de N01.
  - **Tipo:** api.
  - **Riesgo:** Medio — las coordenadas de citas/filas en PDFs reales con rotación, guiones o tablas densas pueden desfasarse respecto a PDF.js y se notaría al inspeccionar el visor.
  - **Horas dev:** **3–8 h** (tabla base api-Medio: 2–5 h × 1.5 por falta de patrón previo de extracción de bboxes PyMuPDF con `rotation_matrix` en el repo).
  - **Verificación:** `uv run pytest -m "not datos" tests/test_cajas.py tests/test_ficha.py` + verificación en 2 PDFs reales del corpus de que las cajas coinciden con el texto visible.
  - **Bloqueos externos:** ninguno.

- **Nodo N03: Persistencia local, exportación Excel/CSV y API FastAPI (`almacen.py`, `api.py`, `motor servir`)**
  - **Depende de:** N01, N02.
  - **Desbloquea:** N05, N06, N07.
  - **En paralelo con:** N04 (N04 solo requiere el contrato HTTP fijado en N01/spec).
  - **Contrato compartido:** endpoints `/api/*` y JSON de respuesta.
  - **Tipo:** api.
  - **Riesgo:** Medio — concurrencia entre procesamiento en segundo plano, streaming SSE y escrituras en `revision.json`; un error se nota en cortes del stream o pérdida de decisiones al refrescar.
  - **Horas dev:** **3–8 h** (tabla base api-Medio: 2–5 h × 1.5 por ser FastAPI/SSE tecnología nueva en el repo).
  - **Verificación:** `uv run pytest -m "not datos" tests/test_almacen.py tests/test_api.py` + suite completa de 600+ tests en verde.
  - **Bloqueos externos:** ninguno.

- **Nodo N04: Limpieza de mocks, tipos ICA y capa de datos HTTP/SSE en `web/`**
  - **Depende de:** N01.
  - **Desbloquea:** N05, N06.
  - **En paralelo con:** N02, N03 (el contrato JSON y endpoints quedan cerrados en esta spec y en N01).
  - **Contrato compartido:** `web/src/lib/types.ts` y `web/src/lib/data/index.ts`.
  - **Tipo:** ui.
  - **Riesgo:** Bajo — cambio localizado en la capa de tipos y limpieza de mocks; `tsc` detecta cualquier referencia rota.
  - **Horas dev:** **1–2 h** (tabla base ui-Bajo: 1–3 h × 0.7 por existir ya la arquitectura de capa de datos en `web/`).
  - **Verificación:** eliminación verificada de `lib/mock/`, `(coordinacion)/` y `coherencia.tsx`; `npm --prefix web run typecheck` sin errores en `lib/`.
  - **Bloqueos externos:** ninguno.

- **Nodo N05: Portada de subida, bandeja local y pantalla de progreso SSE**
  - **Depende de:** N03, N04.
  - **Desbloquea:** N07.
  - **En paralelo con:** N06 (comparten tipos de N04 pero son pantallas/componentes distintos).
  - **Contrato compartido:** `POST /api/documentos`, `GET /api/documentos`, `GET /api/documentos/{id}/progreso`, `GET /api/salud`.
  - **Tipo:** ui.
  - **Riesgo:** Medio — manejo de estados de carga, reconexión SSE, `requiere_ocr` y servidor apagado; un fallo dejaría al estudiante sin feedback claro durante los 30–60 s de extracción.
  - **Horas dev:** **3–6 h** (tabla base ui-Medio: 3–6 h).
  - **Verificación:** `npm --prefix web run typecheck && npm --prefix web run build` + subida de PDF real y PDF escaneado verificando estados en navegador.
  - **Bloqueos externos:** ninguno.

- **Nodo N06: Espacio de revisión ICA (Ficha + amarillos accionables + Tabla de tarifas con confirmación por lote + Visor PDF)**
  - **Depende de:** N03, N04.
  - **Desbloquea:** N07.
  - **En paralelo con:** N05.
  - **Contrato compartido:** `GET /api/documentos/{id}`, `PUT /api/documentos/{id}/decisiones`, `PUT /api/documentos/{id}/tarifas/*`, `GET /api/documentos/{id}/pdf`, `GET /api/documentos/{id}/exportar`.
  - **Tipo:** ui.
  - **Riesgo:** Alto — es la interfaz central de trabajo (atajos de teclado, sincronización de foco con PDF.js, resaltado de citas y menciones sospechosas, marcado por arrastre, edición inline de tabla y confirmación por lote de unidad). Merece revisión humana explícita sobre acuerdos reales.
  - **Horas dev:** **6–10 h** (tabla base ui-Alto: 6–10 h).
  - **Verificación:** `npm --prefix web run typecheck && npm --prefix web run lint && npm --prefix web run build` + sesión completa de revisión por teclado y exportación `.xlsx` sobre un acuerdo real.
  - **Bloqueos externos:** ninguno.

- **Nodo N07: Script de arranque local y verificación integral con acuerdos reales**
  - **Depende de:** N02, N03, N05, N06.
  - **Desbloquea:** ninguno (cierre de entregable).
  - **En paralelo con:** ninguno.
  - **Contrato compartido:** `scripts/dev.sh` y actualización de `DESIGN.md` / `README.md`.
  - **Tipo:** tests.
  - **Riesgo:** Medio — integra los dos procesos, PDFs reales variados (con rotación, tablas largas y páginas escaneadas) y descarga final de Excel.
  - **Horas dev:** **2–4 h** (tabla base tests-Medio: 2–4 h).
  - **Verificación:** arranque con `scripts/dev.sh`, corrida completa de 3 acuerdos reales en navegador (digital completo, parcial y con `fila_sin_unidad`), apertura del `.xlsx` exportado y paso de `pytest` + `next build`.
  - **Bloqueos externos:** clave activa `OPENCODE_GO_API_KEY` (o `DEEPSEEK_API_KEY`) en el entorno del dev para la prueba en vivo con LLM.

### Camino crítico, paralelismo, revisión y supuestos

- **Camino crítico:** `N01 → N02 → N03 → N06 → N07`.
- **Paralelismo máximo:** 2 nodos en paralelo en dos puntos (`N02`/`N03` junto con `N04`; y `N05` junto con `N06` una vez cerrados `N03` y `N04`).
- **Puntos de revisión humana:**
  - Al cerrar **N02**: revisar visualmente las cajas generadas por `cajas.py` sobre PDFs reales (incluyendo uno con página rotada o tabla densa).
  - Al cerrar **N06** (único nodo de riesgo **Alto**): probar la experiencia de revisión completa por teclado, el salto a menciones sospechosas y la confirmación por lote de unidad de tabla.
- **Supuestos:**
  - `OPENCODE_GO_API_KEY` está disponible para las pruebas en vivo en esta máquina (sin clave, solo se valida con caché y tabla de tarifas).
  - El diseño visual *Folio* de `DESIGN.md` y el componente `visor-pdf.tsx` se reutilizan tal cual sin rediseñar el sistema visual desde cero.
  - Las reglas congeladas `verde-congelado-v7` y `tabla-tarifas-v6` no cambian durante este hito.

### Estimación por hitos

| Hito | Nodos | Horas dev | Días hábiles | Depende del usuario |
|---|---|---:|---:|---|
| 0. Definición y validación de criterios | — | 4–8 | 1–2 | Aprobación de esta spec y clave API disponible en el PC |
| 1. Motor PDF → Ficha ICA y API local | N01, N02, N03 | 9–23 | 2–5 | Revisión de cajas en 2 PDFs reales al cerrar N02 |
| 2. Web ICA conectada, revisión y exportación | N04, N05, N06, N07 | 17–32 | 4–7 | Ronda de feedback visual/UX sobre N06 y prueba en navegador |
| **Total** | **N01–N07** | **30–63** | **7–14** | |

*(Cálculo: Hito 1 = 7–18 h de nodos + 25 % integración = 9–23 h; Hito 2 = 12–22 h de nodos + 25 % integración + 2–4 h de feedback UI = 17–32 h. Días hábiles a 5 h productivas/día, redondeados hacia arriba.)*

**Compromiso sugerido:** **14 días hábiles** (parte alta del total), arrancando tras la aprobación de esta especificación y con la clave de OpenCode Go/DeepSeek activa para las pruebas en vivo. **Reestimación:** al cerrar el Hito 1 (y ajuste final tras revisar N06). Base: tabla inicial.
