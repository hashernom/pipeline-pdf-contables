# Web ICA conectada al motor local — Plan de implementación

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Conectar `web/` (Next.js 16 + PDF.js) al motor Python (`motor/`) mediante una API FastAPI local para que un estudiante suba un PDF real de un acuerdo municipal del ICA, vea el avance en vivo, revise la Ficha ICA (15 bloques de Elementos + No Sujetas con `verde-congelado-v7`) y la Tabla de tarifas verificada (`tabla-tarifas-v6`) con citas y menciones resaltadas sobre el PDF, y exporte el resultado final a Excel/CSV.

**Architecture:** `motor/` expone un flujo autocontenido de un solo PDF (`ficha.py`, `cajas.py`, `almacen.py`, `api.py` + `uv run motor servir` en `localhost:8000`) usando ejemplos congelados en `motor/catalogo/ejemplos_produccion.json`, cajas PyMuPDF ajustadas con `rotation_matrix`, persistencia atómica en `datos/app/<sha256[:12]>/` y SSE nativo (`EventSourceResponse`). `web/` elimina los mocks de estados financieros y `/coordinacion`, adapta tipos y pantallas al dominio ICA respetando `DESIGN.md` (*Folio*) y `visor-pdf.tsx`, y consume la API desde `web/src/lib/data/index.ts`.

**Tech Stack:** Python 3.12, `uv`, PyMuPDF (`pymupdf`), Pydantic v2, RapidFuzz, `openpyxl`, FastAPI, Uvicorn, `python-multipart`, `httpx` (`TestClient`), Next.js 16.4.3 (`cacheComponents: true`), React 19.3, Tailwind CSS 4, `pdfjs-dist` 6.4.299, TypeScript.

**Spec:** [docs/superpowers/specs/2026-12-12-web-ica-produccion-design.md](file:///home/santiafanador24/Proyectos/pipeline-pdf-contables/docs/superpowers/specs/2026-12-12-web-ica-produccion-design.md)

## Global Constraints

- Las reglas congeladas `verde-congelado-v7` (`motor/src/motor/verde_verificado.py`) y `tabla-tarifas-v6` (`motor/src/motor/tabla_tarifas.py`) NO se modifican; los 600 tests offline existentes (`cd motor && uv run pytest -m "not datos"`) deben seguir pasando tras cada tarea de Python.
- Idioma de interfaz, mensajes, motivos y commits: español (Colombia). Identificadores y código tal cual.
- Principio #1 innegociable: ninguna corrección humana se guarda sin `cita` literal y `folio`; `resultado.json` y `original.pdf` son inmutables.
- Respetar el sistema visual *Folio* de `DESIGN.md` (semáforo siempre con icono + etiqueta, operable por teclado) y usar el skill `impeccable` antes de escribir componentes UI en Tasks 5 y 6.
- `web/` usa Next.js 16 con `cacheComponents: true` (`web/next.config.ts`): las lecturas en tiempo real contra la API local se hacen en cliente o dentro de `<Suspense>`; `npm --prefix web run typecheck`, `lint` y `build` deben pasar en verde.
- Git: `git add` con rutas explícitas (nunca `datos/`, `.claude/launch.json` ni claves); mantener `origin main` al día.

## Review Focus

1. **Páginas rotadas (90°/270°):** PyMuPDF entrega `Rect` sobre página sin rotar mientras PDF.js aplica la rotación; `cajas.py` debe transformar cada rectángulo con `page.rotation_matrix` (fijado en Task 2: `test_caja_cita_en_pagina_rotada`).
2. **Subida duplicada del mismo PDF (por `sha256`):** `POST /api/documentos` debe reutilizar el documento existente sin lanzar dos extracciones paralelas ni duplicar carpetas (fijado en Task 3: `test_subir_mismo_pdf_reutiliza_resultado_sin_duplicar`).
3. **PDF `requiere_ocr` o ejecución sin clave API (`sin_clave`):** nunca 500 ni llamadas al LLM en `requiere_ocr`; sin clave API debe devolver compuerta + tabla de tarifas verificada determinista (fijado en Task 2: `test_procesar_pdf_requiere_ocr_no_llama_llm`, `test_procesar_sin_clave_ejecuta_tabla_tarifas`).
4. **Corrección sin cita o folio en backend:** `PUT /api/documentos/{id}/decisiones` debe rechazar con `422` toda decisión `corregido` sin `cita` o sin `folio` (fijado en Task 3: `test_decision_corregido_sin_cita_o_folio_falla_422`).
5. **Confirmación por lote de unidad en tablas mixtas:** `PUT /api/documentos/{id}/tarifas/confirmar-unidad` solo marca filas cuyo motivo sea exclusivamente `fila_sin_unidad`, dejando intactas filas con otros motivos amarillos (fijado en Task 3: `test_confirmar_unidad_solo_afecta_filas_sin_unidad_exclusivo`).

---

## Mapa de archivos

### `motor/`
- Create: `motor/catalogo/ejemplos_produccion.json` — 3 ejemplos congelados por cada uno de los 15 bloques de Elementos + No Sujetas.
- Create: `motor/src/motor/esquemas_app.py` — modelos Pydantic del contrato JSON compartido (`Caja`, `MencionSospechosa`, `DiagnosticoPdf`, `PaginaInfo`, `CampoFicha`, `BloqueError`, `FilaTarifa`, `TablaTarifasResumen`, `ResultadoFicha`, `DecisionCampo`, `DecisionTarifa`, `ConfirmacionUnidad`, `RevisionGuardada`, `EventoProgreso`, `ResumenDocumento`, `EstadoSalud`).
- Create: `motor/src/motor/cajas.py` — `caja_cita`, `caja_fila_tarifa`, `mencion_sospechosa`, `explicar_motivo`.
- Create: `motor/src/motor/ficha.py` — `cargar_ejemplos_produccion`, `exportar_ejemplos_produccion`, `diagnosticar_pdf`, `localizar_paginas_tarifas`, `procesar_pdf`.
- Create: `motor/src/motor/almacen.py` — persistencia en `datos/app/<doc_id>/` (`original.pdf`, `resultado.json`, `revision.json` atómico) y exportación `exportar_excel` / `exportar_csv`.
- Create: `motor/src/motor/api.py` — aplicación FastAPI (`crear_app`), cola en memoria + SSE (`EventSourceResponse`), CORS `localhost:3000`, `FileResponse`.
- Modify: `motor/pyproject.toml` — añadir `fastapi`, `uvicorn[standard]`, `python-multipart` en `dependencies`, y `httpx` en `dev`.
- Modify: `motor/src/motor/config.py` — añadir `APP_DATOS`, `EJEMPLOS_PRODUCCION`, `HOJAS_FICHA_APP`, `VERSION_VERDE`, `VERSION_TARIFAS`.
- Modify: `motor/src/motor/cli.py` — añadir subcomandos `servir` (`--host`, `--port`) y `exportar-ejemplos`.
- Test: `motor/tests/test_esquemas_app.py`, `motor/tests/test_cajas.py`, `motor/tests/test_ficha.py`, `motor/tests/test_almacen.py`, `motor/tests/test_api.py`.

### `web/` y raíz
- Delete: `web/src/lib/mock/`, `web/src/lib/csv.ts`, `web/src/app/(coordinacion)/`, `web/src/components/coordinacion/`, `web/src/components/shell/`, `web/src/components/revision/coherencia.tsx`, `web/src/app/(estudiante)/`, `web/scripts/generate-mock-pdfs.mjs`, `web/public/mock/`.
- Modify: `web/src/lib/types.ts`, `web/src/lib/data/index.ts`, `web/src/lib/etapas.ts`, `web/src/lib/format.ts`, `web/src/app/layout.tsx`, `web/src/app/page.tsx`, `web/src/components/pdf/visor-pdf.tsx`, `web/src/components/revision/estado.ts`, `web/src/components/revision/espacio-revision.tsx`, `web/src/components/revision/fila-variable.tsx`, `web/src/components/revision/editor-correccion.tsx`, `web/src/components/revision/panel-atajos.tsx`, `web/package.json`.
- Create: `web/src/components/portada/bandeja-local.tsx`, `web/src/components/portada/subida-pdf.tsx`, `web/src/components/portada/estado-motor.tsx`, `web/src/app/documentos/[id]/page.tsx`, `web/src/components/documento/vista-documento.tsx`, `web/src/components/documento/progreso-extraccion.tsx`, `web/src/components/documento/aviso-ocr.tsx`, `web/src/components/revision/tabla-tarifas-panel.tsx`, `web/src/components/revision/banner-unidad.tsx`, `web/src/components/revision/menu-exportar.tsx`.
- Create: `scripts/dev.sh` — arranca `motor servir` (:8000) y `web` (:3000) con parada limpia.
- Modify: `DESIGN.md`, `README.md` — actualizar descripción al dominio ICA real y comandos de arranque.

---

### Task 1: Contrato compartido (`esquemas_app.py`) y ejemplos de producción congelados (Nodo N01)

**Files:**
- Modify: `motor/src/motor/config.py:20-35`
- Create: `motor/src/motor/esquemas_app.py`
- Create: `motor/catalogo/ejemplos_produccion.json`
- Modify: `motor/src/motor/cli.py:11-35,490-528` (subcomando `exportar-ejemplos`)
- Test: `motor/tests/test_esquemas_app.py`

**Interfaces:**
- Consumes: `motor.config`, `motor.catalogo.cargar_yaml`, `motor.muestras.Ejemplo`, `motor.muestras.referencias`, `motor.muestras.leer_particion`, `motor.muestras.ejemplos`.
- Produces:
  - `config.APP_DATOS: Path` (`RAIZ / "datos/app"`), `config.EJEMPLOS_PRODUCCION: Path` (`RAIZ / "motor/catalogo/ejemplos_produccion.json"`), `config.HOJAS_FICHA_APP = ("Elementos del tributo", "Actividades No Sujetas")`, `config.VERSION_VERDE = "verde-congelado-v7"`, `config.VERSION_TARIFAS = "tabla-tarifas-v6"`.
  - Modelos Pydantic en `motor/src/motor/esquemas_app.py`: `Caja(x, y, w, h)`, `MencionSospechosa(folio, extracto, caja)`, `PaginaInfo(n, tipo, chars)`, `DiagnosticoPdf(estado: Literal["apto", "parcial", "requiere_ocr"], paginas_total, digital, capa_ocr, texto_corrupto, escaneada, vacia, menciones_ica, parece_ica)`, `CampoFicha(...)`, `BloqueError(bloque_key, bloque_nombre, detalle)`, `FilaTarifa(id, folio, codigo, actividad, tarifa_por_mil, semaforo, motivo_codigo, motivo_texto, caja)`, `TablaTarifasResumen(paginas, motivo, filas, filas_sin_unidad, folio_encabezado)`, `ResultadoFicha(...)`, `DecisionCampo(estado, valor, folio, cita, caja, motivo, fecha)`, `DecisionTarifa(estado, tarifa_por_mil, actividad, nota, fecha)`, `ConfirmacionUnidad(confirmada, folio_encabezado, fecha)`, `RevisionGuardada(campos, tarifas, unidad_tarifas)`, `EventoProgreso(etapa, mensaje, actual, total, estado)`, `ResumenDocumento(...)`, `EstadoSalud(ok, proveedor, tiene_clave, version_verde, version_tarifas)`.

- [ ] **Step 1: Write failing tests for schemas and frozen examples**

En `motor/tests/test_esquemas_app.py`:
```python
import json
from pydantic import ValidationError
import pytest
from motor import catalogo, config
from motor.esquemas_app import Caja, DecisionCampo, ResultadoFicha, RevisionGuardada


def test_decision_campo_corregido_exige_cita_y_folio():
    with pytest.raises(ValidationError):
        DecisionCampo(estado="corregido", valor="si", folio=None, cita=None)
    with pytest.raises(ValidationError):
        DecisionCampo(estado="corregido", valor="si", folio=5, cita="   ")
    ok = DecisionCampo(estado="corregido", valor="si", folio=5, cita="Son sujetos pasivos...")
    assert ok.folio == 5


def test_revision_guardada_roundtrip_json():
    rev = RevisionGuardada()
    raw = rev.model_dump_json()
    assert RevisionGuardada.model_validate_json(raw) == rev


def test_ejemplos_produccion_cubre_todos_los_bloques_de_ficha():
    assert config.EJEMPLOS_PRODUCCION.exists()
    data = json.loads(config.EJEMPLOS_PRODUCCION.read_text(encoding="utf-8"))
    cat = catalogo.cargar_yaml(config.CATALOGO)
    esperados = [b.key for b in cat.bloques if b.hoja in config.HOJAS_FICHA_APP]
    assert len(esperados) == 15
    assert set(esperados) <= set(data.keys())
    for k in esperados:
        assert isinstance(data[k], list)
        for ej in data[k]:
            assert {"sha256", "cita", "valores"} <= set(ej.keys())
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd motor && uv run pytest -m "not datos" tests/test_esquemas_app.py -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'motor.esquemas_app'`).

- [ ] **Step 3: Add constants in `motor/src/motor/config.py` and implement `motor/src/motor/esquemas_app.py`**

- En `motor/src/motor/config.py`: agregar `APP_DATOS`, `EJEMPLOS_PRODUCCION`, `HOJAS_FICHA_APP`, `VERSION_VERDE`, `VERSION_TARIFAS`.
- En `motor/src/motor/esquemas_app.py`: definir todos los modelos Pydantic listados en `Interfaces`, con `@model_validator(mode="after")` en `DecisionCampo` que rechace `estado == "corregido"` cuando `folio is None or folio < 1 or not (cita or "").strip()`.

- [ ] **Step 4: Add `exportar-ejemplos` subcommand in `cli.py` and generate `motor/catalogo/ejemplos_produccion.json`**

- Agregar en `motor/src/motor/cli.py` el subcomando `exportar-ejemplos` que lee `datos/oro/set_de_oro.csv` y `datos/extraccion/particion.csv`, toma `muestras.ejemplos(refs, part, b.key)` para los 15 bloques de `HOJAS_FICHA_APP` y escribe `motor/catalogo/ejemplos_produccion.json` (JSON indentado UTF-8, `sort_keys=True`).
- Ejecutar: `cd motor && uv run motor exportar-ejemplos`.

- [ ] **Step 5: Run tests to verify pass + regression**

Run: `cd motor && uv run pytest -m "not datos" tests/test_esquemas_app.py -v`
Expected: `3 passed`.
Run: `cd motor && uv run pytest -m "not datos" -q`
Expected: `603 passed`.

- [ ] **Step 6: Commit**

```bash
git add motor/src/motor/config.py motor/src/motor/esquemas_app.py motor/src/motor/cli.py motor/catalogo/ejemplos_produccion.json motor/tests/test_esquemas_app.py
git commit -m "feat(motor): contrato JSON de la app y ejemplos de producción congelados"
```

---

### Task 2: Cajas PyMuPDF con rotación (`cajas.py`) y orquestador de un PDF (`ficha.py`) (Nodo N02)

**Files:**
- Create: `motor/src/motor/cajas.py`
- Create: `motor/src/motor/ficha.py`
- Test: `motor/tests/test_cajas.py`
- Test: `motor/tests/test_ficha.py`

**Interfaces:**
- Consumes: `motor.esquemas_app.*`, `motor.inventario.tipo_pagina`, `motor.extractor.extraer_bloque`, `motor.verde_verificado` (`documento`, `concepto_ausencia`, `apariciones`, `VENTANA_AUSENCIA`, `es_titulo_tramite`, `HOJAS_SIN_NEGACION`, `TRAMITE_EN_AUSENCIA`), `motor.tabla_tarifas.tabla_verificada`, `motor.localizar.parece_tabla_tarifas`, `motor.normalizar.texto_busqueda`, `motor.catalogo.cargar_yaml`.
- Produces:
  - `cajas.caja_cita(page: pymupdf.Page, texto: str) -> Caja | None`
  - `cajas.caja_fila_tarifa(page: pymupdf.Page, codigo: str, actividad: str, tarifa: str) -> Caja | None`
  - `cajas.mencion_sospechosa(doc_vv: vv.Documento, campo: Campo, hoja: str, pdf: pymupdf.Document) -> MencionSospechosa | None`
  - `cajas.explicar_motivo(motivo_codigo: str) -> str`
  - `ficha.cargar_ejemplos_produccion(ruta: Path = config.EJEMPLOS_PRODUCCION) -> dict[str, list[Ejemplo]]`
  - `ficha.diagnosticar_pdf(pdf_path: Path) -> tuple[DiagnosticoPdf, list[PaginaInfo], dict[int, str | None]]`
  - `ficha.localizar_paginas_tarifas(paginas: dict[int, str | None], digitales: set[int]) -> list[int]`
  - `ficha.procesar_pdf(pdf_path: Path, archivo: str, doc_id: str, sha256: str, cliente: llm.Cliente | None = None, on_progreso: Callable[[EventoProgreso], None] | None = None, solo_bloques: set[str] | None = None, previo: ResultadoFicha | None = None) -> ResultadoFicha`

- [ ] **Step 1: Write failing tests for `cajas.py` (including rotated page & suspicious mention)**

En `motor/tests/test_cajas.py`, usar `pymupdf.open()` en memoria para crear PDFs sintéticos:
- `test_caja_cita_encuentra_texto_con_tildes_y_salto_de_linea`: inserta un artículo con tildes en dos líneas y verifica que `caja_cita` devuelve un `Caja` dentro de los límites de `page.rect` con `w > 0, h > 0`.
- `test_caja_cita_en_pagina_rotada`: crea una página tamaño carta, inserta texto en la esquina superior izquierda, aplica `page.set_rotation(90)` y verifica que la caja devuelta por `caja_cita` está transformada con `page.rotation_matrix` (coordenadas dentro del `page.rect` rotado y distintas del `Rect` sin rotar).
- `test_caja_fila_tarifa_ubica_fila_por_codigo_y_tarifa`: inserta 3 filas `1011 Elaboración de carne 5`, `1020 Pescados 7`, `1030 Frutas 6` y verifica que las `y` de sus cajas están estrictamente ordenadas (`c1.y < c2.y < c3.y`).
- `test_mencion_sospechosa_extrae_folio_extracto_y_caja`: crea PDF de 2 folios con «fideicomiso» en un artículo ICA del folio 2 y verifica que `mencion_sospechosa` devuelve `folio == 2`, `"fideicomiso"` en `extracto.lower()` y `caja is not None`.
- `test_explicar_motivo_traduce_codigos_conocidos_y_compuestos`: verifica que `concepto_en_documento:18`, `fila_sin_unidad`, `sin_soporte`, `tarifa_sin_recalculo` devuelven frases en español legibles sin guiones bajos internos.

- [ ] **Step 2: Run `test_cajas.py` to verify it fails**

Run: `cd motor && uv run pytest -m "not datos" tests/test_cajas.py -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'motor.cajas'`).

- [ ] **Step 3: Implement `motor/src/motor/cajas.py`**

- Para `caja_cita`: extraer `words = page.get_text("words")` (cada tupla `(x0, y0, x1, y1, palabra, block, line, word_no)`), normalizar cada palabra con `texto_busqueda`, expandir tokens multi-palabra manteniendo referencia al `Rect` de su palabra original, buscar primero subsecuencia exacta de las palabras normalizadas de `texto` (recortado a las primeras 25 palabras si es largo), y si no hay exacta buscar la ventana de mayor cobertura (>= 0.80 con orden aproximado). Unir los `Rect` de las palabras emparejadas, aplicar `rect * page.rotation_matrix` si `page.rotation`, y devolver `Caja(x=round(r.x0, 2), y=round(r.y0, 2), w=round(r.width, 2), h=round(r.height, 2))`.
- Para `caja_fila_tarifa`: localizar la palabra cuyo texto limpio coincide con `codigo`, tomar las palabras en la misma banda vertical (`abs(y_centro - y_cod) <= 22` o líneas contiguas hasta la siguiente fila que pertenezcan a la actividad/tarifa), unir sus `Rect` y aplicar `page.rotation_matrix`.
- Para `mencion_sospechosa`: reutilizar la misma lógica de búsqueda de `verde_verificado.concepto_en_ica` para hallar el primer índice de línea `li` válido, tomar `lineas[max(0, li-1):li+2]` del mismo folio para el extracto, y calcular su `Caja` con `caja_cita(pdf[folio - 1], lineas[li].crudo)`.
- Para `explicar_motivo`: diccionario explícito para todos los motivos de `verde_verificado.py` y `tabla_tarifas.py`, manejando sufijos `:folio` o `:tributo`.

- [ ] **Step 4: Run `test_cajas.py` to verify it passes**

Run: `cd motor && uv run pytest -m "not datos" tests/test_cajas.py -v`
Expected: `5 passed`.

- [ ] **Step 5: Write failing tests for `ficha.py` (compuerta, `requiere_ocr`, `sin_clave`, tabla y reintento parcial)**

En `motor/tests/test_ficha.py`, usando PDFs sintéticos y un cliente LLM falso (stub de `llm.Cliente` con método `completar`):
- `test_diagnosticar_pdf_apto_parcial_y_requiere_ocr`: comprueba clasificación `apto` (digital), `parcial` (1 página digital + 1 página con imagen sin texto), `requiere_ocr` (solo imagen) y bandera `parece_ica` (`False` con < 3 menciones, `True` con >= 3).
- `test_procesar_pdf_requiere_ocr_no_llama_llm`: un cliente stub que lanza `AssertionError` si se invoca `completar`; verifica que `procesar_pdf` devuelve `diagnostico.estado == "requiere_ocr"`, `campos == []`, `tabla_tarifas.filas == []` sin tocar el cliente.
- `test_procesar_sin_clave_ejecuta_tabla_tarifas`: llama `procesar_pdf(..., cliente=None)` sobre un PDF sintético con una tabla de tarifas ICA válida (sin unidad o con unidad «por mil»); verifica que `tabla_tarifas.filas` se extrae y que los bloques quedan marcados en `bloques_error` con mensaje de falta de clave API.
- `test_procesar_pdf_completo_y_reporta_progreso`: con cliente stub que responde JSON válido para `sujeto_activo` y `NO_ENCONTRADO` para el resto, verifica que `on_progreso` recibe eventos ordenados (`diagnostico`, `bloques`, `tarifas`, `cajas`, `listo`), que los campos de `verde-congelado-v7` traen `motivo_texto` y `caja` cuando corresponde, y que `tabla_tarifas.filas_sin_unidad` y `folio_encabezado` se calculan bien.
- `test_procesar_pdf_fallo_en_un_bloque_no_aborta_el_resto`: cliente stub que lanza `RuntimeError("cuota")` en un bloque específico y responde bien en los demás; verifica que se guarda el error en `bloques_error` y el resto de bloques queda en `campos`.

- [ ] **Step 6: Run `test_ficha.py` to verify it fails**

Run: `cd motor && uv run pytest -m "not datos" tests/test_ficha.py -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'motor.ficha'`).

- [ ] **Step 7: Implement `motor/src/motor/ficha.py`**

- `diagnosticar_pdf`: abre el PDF con `pymupdf.open`, corre `inventario.tipo_pagina(page)` en cada página, arma `paginas: dict[int, str | None]` (texto en `digital` y `capa_ocr`, `None` en el resto) y cuenta `\bindustria (?:y|e) comercio\b` sobre texto normalizado. Reglas de estado exactas de la spec (`apto`, `parcial`, `requiere_ocr`, `parece_ica`).
- `localizar_paginas_tarifas`: construye `vv.documento(paginas)` para descartar páginas cuyo tributo dominante es ajeno, marca páginas digitales donde `localizar.parece_tabla_tarifas(texto)` es True y (como respaldo si no hay ninguna) páginas digitales que contienen «tarifa» + «industria y comercio».
- `procesar_pdf`: ejecuta las 4 etapas emitiendo `EventoProgreso`, respetando `solo_bloques` + `previo` para reintentar únicamente bloques fallidos sin recalcular lo que ya salió bien. Calcula `folio_encabezado` (primer folio de `tabla.paginas` o anterior si la unidad suele estar ahí) y `filas_sin_unidad` (conteo de filas con `motivo == "fila_sin_unidad"` exacto).

- [ ] **Step 8: Run tests to verify pass + full offline suite**

Run: `cd motor && uv run pytest -m "not datos" tests/test_cajas.py tests/test_ficha.py -v`
Expected: all PASS.
Run: `cd motor && uv run pytest -m "not datos" -q`
Expected: all PASS (600+ tests).

- [ ] **Step 9: Commit**

```bash
git add motor/src/motor/cajas.py motor/src/motor/ficha.py motor/tests/test_cajas.py motor/tests/test_ficha.py
git commit -m "feat(motor): cajas PyMuPDF con rotación y orquestador PDF a ficha ICA"
```

---

### Task 3: Persistencia atómica, exportación Excel/CSV y API FastAPI (`almacen.py`, `api.py`, `motor servir`) (Nodo N03)

**Files:**
- Modify: `motor/pyproject.toml`
- Create: `motor/src/motor/almacen.py`
- Create: `motor/src/motor/api.py`
- Modify: `motor/src/motor/cli.py` (subcomando `servir`)
- Test: `motor/tests/test_almacen.py`
- Test: `motor/tests/test_api.py`

**Interfaces:**
- Consumes: `motor.esquemas_app.*`, `motor.ficha.procesar_pdf`, `motor.config`, `motor.llm.Cliente`.
- Produces:
  - `almacen.Almacen(raiz: Path = config.APP_DATOS)`: `guardar_pdf(data: bytes, nombre: str) -> tuple[str, str, Path, bool]`, `guardar_resultado(doc_id: str, res: ResultadoFicha) -> None`, `leer_resultado(doc_id: str) -> ResultadoFicha | None`, `leer_revision(doc_id: str) -> RevisionGuardada`, `guardar_revision(doc_id: str, rev: RevisionGuardada) -> None`, `listar() -> list[ResumenDocumento]`, `ruta_pdf(doc_id: str) -> Path | None`, `eliminar(doc_id: str) -> bool`.
  - `almacen.exportar_excel(res: ResultadoFicha, rev: RevisionGuardada) -> bytes` (3 hojas: `Resumen`, `Ficha ICA`, `Tabla de tarifas`).
  - `almacen.exportar_csv(res: ResultadoFicha, rev: RevisionGuardada, parte: Literal["ficha", "tarifas"]) -> str`.
  - `api.crear_app(raiz_datos: Path | None = None, cliente_factory: Callable[[], llm.Cliente | None] | None = None) -> FastAPI` con todos los endpoints de la Sección 3 de la spec y CORS `http://localhost:3000` / `http://127.0.0.1:3000`.
  - CLI: `uv run motor servir [--host 127.0.0.1] [--port 8000]`.

- [ ] **Step 1: Add FastAPI/Uvicorn/multipart/httpx dependencies in `motor/pyproject.toml` and sync**

Run: `cd motor && uv add fastapi "uvicorn[standard]" python-multipart && uv add --dev httpx`
Expected: `pyproject.toml` y `uv.lock` actualizados sin errores. (Si el sandbox bloquea red al descargar paquetes, pedir aprobación puntual solo para `uv add`).

- [ ] **Step 2: Write failing tests for `almacen.py`**

En `motor/tests/test_almacen.py` (usando `tmp_path`):
- `test_guardar_y_leer_resultado_y_revision_atomica`: guarda `original.pdf`, `resultado.json` y `revision.json`, comprueba que `guardar_revision` nunca altera `resultado.json` y persiste al recargar una instancia nueva de `Almacen`.
- `test_exportar_excel_tres_hojas_y_prioridad_humana`: crea un `ResultadoFicha` con 1 campo verde, 1 amarillo corregido en `RevisionGuardada` y 2 filas de tarifas (una `fila_sin_unidad` confirmada por lote y una `fila_sin_tarifa`); verifica con `openpyxl.load_workbook(BytesIO(xlsx))` que las hojas son `["Resumen", "Ficha ICA", "Tabla de tarifas"]`, que la corrección humana prevalece sobre el valor del motor y que `confirmado_unidad` solo aplica a la fila cuyo motivo era únicamente `fila_sin_unidad`.
- `test_exportar_csv_ficha_y_tarifas`: verifica cabeceras y filas en UTF-8 con BOM (`utf-8-sig`) para `parte="ficha"` y `parte="tarifas"`.

- [ ] **Step 3: Run `test_almacen.py` to verify it fails**

Run: `cd motor && uv run pytest -m "not datos" tests/test_almacen.py -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'motor.almacen'`).

- [ ] **Step 4: Implement `motor/src/motor/almacen.py`**

- `doc_id = sha256[:12]`. Escritura atómica de JSON con `NamedTemporaryFile` en la misma carpeta + `os.replace`. Lock por `doc_id` (`threading.Lock`) para escrituras concurrentes.
- `exportar_excel` y `exportar_csv`: resuelven estado final de cada campo (`corregido` > `no_encontrado` > `confirmado` > `motor_verde` > `pendiente`) y de cada fila de tarifa (`corregido` > `descartada` > `confirmado` > `confirmado_unidad` si `rev.unidad_tarifas.confirmada and fila.motivo_codigo == "fila_sin_unidad"` > `verde` > `pendiente`).

- [ ] **Step 5: Run `test_almacen.py` to verify it passes**

Run: `cd motor && uv run pytest -m "not datos" tests/test_almacen.py -v`
Expected: `3 passed`.

- [ ] **Step 6: Write failing tests for `api.py` (including Review Focus cases 2, 4, 5)**

En `motor/tests/test_api.py`, usando `fastapi.testclient.TestClient` sobre `crear_app(raiz_datos=tmp_path, cliente_factory=lambda: cliente_stub)`:
- `test_salud_reporta_estado_y_versiones`: `GET /api/salud` devuelve `200` con `version_verde == "verde-congelado-v7"` y `version_tarifas == "tabla-tarifas-v6"`.
- `test_subir_archivo_no_pdf_devuelve_400`: sube bytes de texto plano → `400` y `tmp_path` queda vacío.
- `test_flujo_completo_subida_progreso_ficha_pdf_y_export`: `POST /api/documentos` (PDF sintético) → `202`, `GET /api/documentos/{id}/progreso` devuelve `text/event-stream` terminando en `listo`, `GET /api/documentos/{id}` devuelve ficha + tabla, `GET /api/documentos/{id}/pdf` devuelve `200` con `application/pdf`, `GET /api/documentos/{id}/exportar?formato=xlsx` devuelve `.xlsx` válido.
- `test_subir_mismo_pdf_reutiliza_resultado_sin_duplicar`: sube el mismo PDF dos veces; la segunda vez devuelve `ya_existia: true` y el cliente stub no recibe llamadas extra.
- `test_decision_corregido_sin_cita_o_folio_falla_422`: `PUT /api/documentos/{id}/decisiones` con `estado="corregido"` sin `cita` o sin `folio` → `422`.
- `test_confirmar_unidad_solo_afecta_filas_sin_unidad_exclusivo`: sobre un documento con una fila `fila_sin_unidad` y otra `fila_sin_unidad;fila_sin_tarifa`, llama `PUT /api/documentos/{id}/tarifas/confirmar-unidad` y luego descarga el CSV de tarifas: solo la primera aparece como `confirmado_unidad`, la segunda sigue `pendiente`.

- [ ] **Step 7: Run `test_api.py` to verify it fails**

Run: `cd motor && uv run pytest -m "not datos" tests/test_api.py -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'motor.api'`).

- [ ] **Step 8: Implement `motor/src/motor/api.py` and register `servir` in `motor/src/motor/cli.py`**

- `api.py`: `crear_app(...)` con `CORSMiddleware` (`allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"]`), gestor de trabajos en memoria (`dict[str, Trabajo]` con lista de eventos + `threading.Condition` para que `EventSourceResponse` emita eventos en tiempo real sin polling agresivo), validación de PDF con `pymupdf.open(stream=data, filetype="pdf")` antes de guardar, y todos los endpoints de la Sección 3 de la spec. Contrato de escritura: `PUT /api/documentos/{id}/decisiones` recibe `{"campos": dict[str, DecisionCampo | None]}` (`None` elimina la decisión = deshacer); `PUT /api/documentos/{id}/tarifas/confirmar-unidad` recibe `ConfirmacionUnidad`; `PUT /api/documentos/{id}/tarifas/{fila_id}` recibe `DecisionTarifa | None` (`None` deshace).
- `cli.py`: añadir `"servir"` a `SUBCOMANDOS`, argumentos `--host` (default `127.0.0.1`) y `--port` (default `8000`), y llamar `uvicorn.run(crear_app(), host=host, port=port)`.

- [ ] **Step 9: Run all Python tests to verify pass + regression**

Run: `cd motor && uv run pytest -m "not datos" -v`
Expected: all PASS (600+ existentes + todos los tests nuevos).

- [ ] **Step 10: Commit**

```bash
git add motor/pyproject.toml motor/uv.lock motor/src/motor/almacen.py motor/src/motor/api.py motor/src/motor/cli.py motor/tests/test_almacen.py motor/tests/test_api.py
git commit -m "feat(motor): almacén local, exportación Excel/CSV y API FastAPI con SSE"
```

---

### Task 4: Limpieza de mocks, tipos ICA y capa de datos HTTP/SSE en `web/` (Nodo N04)

**Files:**
- Delete: `web/src/lib/mock/`, `web/src/lib/csv.ts`, `web/src/app/(coordinacion)/`, `web/src/components/coordinacion/`, `web/src/components/shell/`, `web/src/components/revision/coherencia.tsx`, `web/src/app/(estudiante)/`, `web/scripts/generate-mock-pdfs.mjs`, `web/public/mock/`
- Modify: `web/package.json` (quitar script `mock:pdfs` y dependencia `pdf-lib` si ya no se usa)
- Modify: `web/src/lib/types.ts`
- Modify: `web/src/lib/etapas.ts`
- Modify: `web/src/lib/format.ts`
- Modify: `web/src/lib/data/index.ts`
- Modify: `web/src/app/layout.tsx` (metadata del dominio ICA)

**Interfaces:**
- Consumes: contratos HTTP y JSON definidos en Task 1 y Task 3 (`NEXT_PUBLIC_API_URL`, por defecto `http://127.0.0.1:8000`).
- Produces:
  - Tipos TS en `web/src/lib/types.ts` espejo exacto del contrato Python (`Caja`, `MencionSospechosa`, `PaginaInfo`, `DiagnosticoPdf`, `CampoFicha`, `BloqueError`, `FilaTarifa`, `TablaTarifasResumen`, `DocumentoCompleto`, `DecisionCampo`, `DecisionTarifa`, `ConfirmacionUnidad`, `RevisionGuardada`, `EventoProgreso`, `ResumenDocumento`, `EstadoSalud`, `SemaforoCampo`, `SemaforoTarifa`).
  - Cliente en `web/src/lib/data/index.ts`: `apiUrl(ruta)`, `obtenerSalud()`, `listarDocumentos()`, `subirDocumento(archivo: File, reprocesar?: boolean)`, `obtenerDocumento(id: string)`, `urlPdf(id: string)`, `suscribirProgreso(id: string, onEvento, onError)`, `guardarDecisiones(id: string, patch)`, `confirmarUnidadTabla(id: string, body)`, `guardarDecisionTarifa(id: string, filaId: string, body)`, `reintentarDocumento(id: string, completo?: boolean)`, `urlExportar(id: string, formato, parte?)`, `eliminarDocumento(id: string)`.

- [ ] **Step 1: Delete mock files, `(coordinacion)`, `(estudiante)` and `coherencia.tsx`**

Eliminar explícitamente las carpetas y archivos listados en `Files` y limpiar `mock:pdfs` en `web/package.json`.

- [ ] **Step 2: Rewrite `web/src/lib/types.ts`, `etapas.ts`, `format.ts` and `app/layout.tsx` for ICA**

- `types.ts`: contrato exacto de los endpoints de Task 3 (conversión consistente snake_case/camelCase documentada en un solo lugar; preferir exactamente los nombres JSON que entrega FastAPI para evitar mapeos propensos a bugs, o un mapper único tipado en `data/index.ts`).
- `etapas.ts`: etiquetas e iconos en español para los 3 estados del semáforo ICA (`verde`: «Verificado», `amarillo`: «Por revisar», `sin_extraccion`: «Sin extracción») y diagnóstico (`apto`, `parcial`, `requiere_ocr`).
- `format.ts`: quitar `formatNit` / lógica de estados financieros si no se usa y dejar `formatFecha`, `formatEntero`, `formatPorMil` (p. ej. `7 ‰`), `formatValorCampo` (`si` → «Sí», `no` → «No», `no_aplica` → «No aplica»).
- `app/layout.tsx`: actualizar `description` a «Extracción verificable de acuerdos municipales del ICA: cada dato con su cita y su folio.»

- [ ] **Step 3: Implement `web/src/lib/data/index.ts` against the FastAPI server**

Implementar todas las funciones de `Produces` usando `fetch` con manejo claro de errores de red (`ErrorApi`) y `EventSource` en `suscribirProgreso` devolviendo función de cierre (`() => void`).

- [ ] **Step 4: Verify no stray references to mocks remain**

Run: `grep -rn "lib/mock\|coordinacion\|formatNit\|coherencia" web/src/ || true`
Expected: solo aparecen los componentes de revisión que se actualizarán en Tasks 5 y 6 (y ninguna referencia en `web/src/lib/`).

- [ ] **Step 5: Commit**

```bash
git add -A web/src/lib web/src/app web/src/components/coordinacion web/src/components/revision/coherencia.tsx web/scripts web/public web/package.json
git commit -m "refactor(web): eliminar mocks de estados financieros y definir tipos y cliente ICA"
```

*(Nota: si `web/src/components/revision/` aún no compila hasta Task 6, en Task 4 dejamos `page.tsx` mínimo o hacemos typecheck sobre `lib/` y cerramos el build completo al terminar Tasks 5–6; ver nota en Task 5).*

---

### Task 5: Portada de subida, bandeja local y pantalla de progreso SSE (Nodo N05)

> **Nota UI:** Antes de escribir los componentes de esta tarea, leer y aplicar el skill `impeccable` respetando los tokens de `DESIGN.md` (*Folio*).

**Files:**
- Modify: `web/src/app/page.tsx`
- Create: `web/src/components/portada/estado-motor.tsx`
- Create: `web/src/components/portada/subida-pdf.tsx`
- Create: `web/src/components/portada/bandeja-local.tsx`
- Create: `web/src/app/documentos/[id]/page.tsx`
- Create: `web/src/components/documento/vista-documento.tsx`
- Create: `web/src/components/documento/progreso-extraccion.tsx`
- Create: `web/src/components/documento/aviso-ocr.tsx`

**Interfaces:**
- Consumes: `web/src/lib/types.ts`, `web/src/lib/data/index.ts` (`obtenerSalud`, `listarDocumentos`, `subirDocumento`, `obtenerDocumento`, `suscribirProgreso`, `reintentarDocumento`, `eliminarDocumento`, `urlExportar`), primitivas en `web/src/components/ui/base.tsx` y `marcas.tsx`.
- Produces:
  - Portada `/` funcional: estado del motor, dropzone de PDF, bandeja local con acciones `Revisar`, `Exportar .xlsx` y `Eliminar`.
  - Ruta `/documentos/[id]` (compatible con Next.js 16 `cacheComponents`: `params: Promise<{ id: string }>` leído dentro de `<Suspense>`), montando `VistaDocumento` que orquesta 3 estados: `procesando` → `ProgresoExtraccion`, `requiere_ocr` → `AvisoOcr` (con botón para abrir el visor en modo manual), y `listo` → `EspacioRevision` (de Task 6).

- [ ] **Step 1: Build `estado-motor.tsx`, `subida-pdf.tsx` and `bandeja-local.tsx` and wire `web/src/app/page.tsx`**

- `estado-motor.tsx`: consulta `obtenerSalud()`; muestra estado conectado + proveedor activo (`OpenCode Go` / `DeepSeek`), o aviso si el servidor está apagado (`uv run --directory motor motor servir`) o falta `OPENCODE_GO_API_KEY`.
- `subida-pdf.tsx`: drag & drop + input `.pdf`, validación cliente de extensión, estado subiendo, manejo de error 400/red, y `router.push(\`/documentos/${res.id}\`)`.
- `bandeja-local.tsx`: lista de `ResumenDocumento` con nombre de archivo, fecha, badge de diagnóstico (`Digital` / `Parcial` / `Requiere OCR`), contadores separados de **Ficha ICA** y **Tabla de tarifas**, enlace «Abrir revisión», descarga directa `.xlsx` y botón eliminar con confirmación simple.
- `app/page.tsx`: portada split o encabezado limpio estilo *Folio* (`bg-rail` + `bg-paper`) sin mocks.

- [ ] **Step 2: Build `/documentos/[id]/page.tsx`, `vista-documento.tsx`, `progreso-extraccion.tsx` and `aviso-ocr.tsx`**

- `app/documentos/[id]/page.tsx`: espera `params` dentro de `<Suspense>` (regla Next.js 16 `cacheComponents`) y renderiza `<VistaDocumento docId={id} />`.
- `vista-documento.tsx`: carga `obtenerDocumento(docId)`; si el documento está en curso (o llega 404/procesando), se suscribe a `suscribirProgreso(docId)` y al recibir `estado === "listo"` recarga `obtenerDocumento(docId)`.
- `progreso-extraccion.tsx`: muestra el avance real por etapas (`Diagnóstico` → `Extracción de bloques k/15` → `Verificación v7` → `Tabla de tarifas v6` → `Cajas de citas`) con barra de progreso, mensaje en vivo y botón «Reintentar» si llega `estado === "error"`.
- `aviso-ocr.tsx`: muestra conteo de páginas escaneadas/corruptas/vacías, explica que el motor no usa OCR para no inventar citas y ofrece «Volver a portada» o «Abrir visor en modo manual».

- [ ] **Step 3: Verify TypeScript on the new files**

Run: `npm --prefix web run typecheck`
Expected: 0 errores en `app/page.tsx`, `app/documentos/`, `components/portada/` y `components/documento/`. (Si quedan errores temporales solo en los archivos viejos de `components/revision/`, se resuelven en Task 6 antes de cerrar `next build`).

- [ ] **Step 4: Commit**

```bash
git add web/src/app/page.tsx web/src/app/documentos web/src/components/portada web/src/components/documento
git commit -m "feat(web): portada de subida, bandeja local y progreso SSE para acuerdos ICA"
```

---

### Task 6: Espacio de revisión ICA, amarillos accionables, Tabla de tarifas con confirmación por lote y Visor PDF (Nodo N06)

> **Nota UI:** Aplicar el skill `impeccable` y respetar `DESIGN.md` (*Folio*) y la operación completa por teclado.

**Files:**
- Modify: `web/src/components/pdf/visor-pdf.tsx` (soporte para estilo diferenciado de resaltado: `tipo?: "cita" | "mencion"`)
- Modify: `web/src/components/revision/estado.ts` (sincronización con la API `PUT /decisiones`, `PUT /tarifas/*`, estado optimista + rollback si falla)
- Modify: `web/src/components/revision/fila-variable.tsx` (mostrar motivo en español, extracto de 2 líneas de `mencion` y botón «Ver mención en f. X»)
- Modify: `web/src/components/revision/editor-correccion.tsx` (valores `si`/`no`/`no_aplica`, número o texto libre según `CampoFicha.tipo`, exigiendo cita + folio)
- Modify: `web/src/components/revision/panel-atajos.tsx` (actualizar texto de atajos a ICA + cambio de pestaña)
- Create: `web/src/components/revision/banner-unidad.tsx` (confirmación por lote de `fila_sin_unidad`)
- Create: `web/src/components/revision/tabla-tarifas-panel.tsx` (lista buscable/filtrable + edición inline por fila + foco en visor)
- Create: `web/src/components/revision/menu-exportar.tsx` (descarga `.xlsx`, CSV ficha, CSV tarifas + indicador de pendientes)
- Modify: `web/src/components/revision/espacio-revision.tsx` (orquestar barra superior, avisos `parcial`/`!parece_ica`/`bloques_error`, dos pestañas Ficha ICA y Tabla de tarifas, y `VisorPdf`)
- Delete: `web/src/components/revision/cola.tsx`, `web/src/components/revision/dialogo-enviar.tsx` (si ya no se usan tras quitar el flujo mock de envío al lote)

**Interfaces:**
- Consumes: `DocumentoCompleto`, `CampoFicha`, `FilaTarifa`, `RevisionGuardada`, funciones de `web/src/lib/data/index.ts`.
- Produces: `<EspacioRevision documento={...} onRecargar={...} />` consumido por `VistaDocumento` (Task 5).

- [ ] **Step 1: Enhance `visor-pdf.tsx` for differentiated highlight (`cita` vs `mencion`) and missing-bbox notice**

Agregar `tipo?: "cita" | "mencion"` en `Resaltado` (p. ej. borde ámbar/sello para `cita` y estilo distintivo para `mencion`) y mostrar un aviso discreto en la barra superior del visor cuando el ítem activo tiene `folio` pero `caja === null` («Enfocado folio X · texto exacto sin marco»).

- [ ] **Step 2: Rewrite `estado.ts` to persist decisions via API**

Reemplazar `localStorage` por llamadas a `guardarDecisiones`, `confirmarUnidadTabla` y `guardarDecisionTarifa` con actualización optimista en estado React, indicador `guardando` / `errorGuardado` y deshacer sincronizado con la API.

- [ ] **Step 3: Adapt `fila-variable.tsx`, `editor-correccion.tsx` and `panel-atajos.tsx` to ICA**

- `fila-variable.tsx`: muestra `valor` formateado («Sí» / «No» / valor), badge de semáforo (`Verificado`, `Por revisar`, `Sin extracción`), `motivoTexto`, cita literal + folio clicable, y cuando `campo.mencion` existe, una sub-tarjeta «Mención encontrada en f. X» con el extracto de 2 líneas y botón «Ver en PDF» que enfoca `mencion.folio` y `mencion.caja`.
- `editor-correccion.tsx`: selector rápido `Sí` / `No` / `No aplica` cuando `tipo === "si_no"`, input numérico o texto para `numero`/`texto_libre`, y obligatoriedad de cita + folio con botón «Marcar en PDF» que activa el modo de arrastre de `visor-pdf.tsx`.

- [ ] **Step 4: Build `banner-unidad.tsx`, `tabla-tarifas-panel.tsx` and `menu-exportar.tsx`**

- `banner-unidad.tsx`: visible cuando `tabla.filas_sin_unidad > 0`; muestra conteo, botón «Ver encabezado en f. X» (enfoca `folio_encabezado` en el visor) y botón «Confirmar N filas en por mil» / «Deshacer confirmación».
- `tabla-tarifas-panel.tsx`: filtro (`Todas`, `Por revisar`, `Verificadas`) + búsqueda por código/actividad, clic en fila enfoca folio y caja en el visor, y edición inline (tarifa, actividad o descartar fila).
- `menu-exportar.tsx`: enlaces/botones de descarga para Excel completo (`.xlsx`, 3 hojas), CSV de Ficha ICA y CSV de Tabla de tarifas.

- [ ] **Step 5: Wire `espacio-revision.tsx` and connect it inside `vista-documento.tsx`**

- Barra superior: volver a `/`, nombre del acuerdo, contadores separados (**Ficha ICA** y **Tabla de tarifas**), banners discretos si `diagnostico.estado === "parcial"`, `!diagnostico.parece_ica` o `bloques_error.length > 0` (con botón «Reintentar bloques faltantes»), y `<MenuExportar />`.
- Pestañas `Ficha ICA` y `Tabla de tarifas` en el panel izquierdo; en `Ficha ICA` conservar los atajos (`j`/`k`, `Enter`, `e`, `n`, `[`/`]`, `Ctrl+Z`) y el botón «Confirmar N verificados».

- [ ] **Step 6: Verify full web typecheck, lint and production build**

Run: `npm --prefix web run typecheck && npm --prefix web run lint && npm --prefix web run build`
Expected: los 3 comandos terminan con exit code 0 y sin errores de `cacheComponents`.

- [ ] **Step 7: Commit**

```bash
git add web/src/components/pdf/visor-pdf.tsx web/src/components/revision web/src/components/documento/vista-documento.tsx
git commit -m "feat(web): espacio de revisión ICA con amarillos accionables, tabla de tarifas y exportación"
```

---

### Task 7: Script de arranque local, documentación y validación integral con acuerdos reales (Nodo N07)

**Files:**
- Create: `scripts/dev.sh`
- Modify: `DESIGN.md:1-15` (actualizar descripción a acuerdos ICA)
- Modify: `README.md` (documentar arranque local de la app web + motor)

**Interfaces:**
- Consumes: `uv run --directory motor motor servir` (Task 3) y `npm --prefix web run dev` (Tasks 4–6).
- Produces: flujo reproducible `./scripts/dev.sh` verificado de punta a punta con acuerdos reales.

- [ ] **Step 1: Create `scripts/dev.sh` and make it executable**

Script bash con `trap 'kill 0' EXIT INT TERM` que verifica que existan `uv` y `npm`, levanta `uv run --directory motor motor servir --host 127.0.0.1 --port 8000` y `npm --prefix web run dev`, e imprime las dos URLs (`http://localhost:3000` y `http://127.0.0.1:8000/docs`).

- [ ] **Step 2: Update `DESIGN.md` header and `README.md` usage section**

Actualizar el encabezado de `DESIGN.md` (de estados financieros a acuerdos municipales ICA) y añadir la sección de arranque de la interfaz web conectada en `README.md`.

- [ ] **Step 3: Run full automated checks (Python + Web)**

Run: `cd motor && uv run pytest -m "not datos" -q`
Expected: todos los tests pasan (600+ existentes + nuevos).
Run: `npm --prefix web run typecheck && npm --prefix web run lint && npm --prefix web run build`
Expected: exit code 0 en los tres.

- [ ] **Step 4: End-to-end smoke test in a real browser with real PDFs**

Levantar motor + web en local y probar en navegador real:
1. Subir un acuerdo digital real de `ajuste` con tabla de tarifas y algún `concepto_en_documento`: verificar progreso SSE, recuadros sobre el texto real del PDF, salto a mención sospechosa, confirmación de verdes y descarga/apertura del `.xlsx` (3 hojas).
2. Subir un acuerdo con `fila_sin_unidad`: verificar el banner de confirmación por lote y que el `.xlsx` refleje `confirmado_unidad`.
3. Subir un PDF escaneado (`requiere_ocr`): verificar diagnóstico limpio sin llamar al LLM.

- [ ] **Step 5: Commit and push**

```bash
git add scripts/dev.sh DESIGN.md README.md
git commit -m "chore: script de arranque local y documentación actualizada para web ICA"
git push origin main
```
