# Recálculo de tarifas con tablas CIIU — plan de implementación

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** que el mínimo y el máximo de tarifa por sección sean verdes cuando un programa los
recalcula desde una tabla CIIU del PDF y coinciden con el valor del modelo.

**Architecture:** un módulo nuevo `motor/tarifas_ciiu.py` lee la tabla (palabras con coordenadas
de PyMuPDF), valida cada fila contra la lista oficial `catalogo/ciiu_rev4ac.csv` y devuelve una
`Tabla` todo-o-nada con el mínimo y el máximo por sección. `verde_verificado.decidir` recibe esa
`Tabla` y quita `tarifa_sin_recalculo` solo si el valor coincide. Un interruptor
`TARIFAS_VERDES` permite recalcular con la regla v3 y con la nueva sobre los mismos datos.

**Tech Stack:** Python ≥ 3.12, uv, pytest, PyMuPDF ≥ 2.2 (`Page.get_text("words")`,
`Page.find_tables()`; consultado en context7 `/pymupdf/pymupdf`).

**Spec:** `docs/superpowers/specs/2026-12-03-tarifas-ciiu-design.md`

## Global Constraints

- Un verde de tarifa errado es inaceptable: ante cualquier duda del lector, ninguna tarifa verde en
  ese documento (todo o nada por documento).
- Solo campos `tarifas.tarifas_actividades_economicas.<seccion>_minimo|_maximo`, secciones A–S.
  E-commerce y presencia no cambian.
- Comparación exacta en `Decimal` por mil (`Decimal("7.0") == Decimal("7")`); el porcentaje se
  multiplica por 10 (R10).
- `no_aplica` nunca es verde en v1.
- Páginas: solo las citadas por el modelo para el bloque y sus contiguas; nunca el documento entero.
- Calibrar solo con `ajuste`. No abrir `prueba` ni `datos/extraccion/revision_prueba_clave.csv`.
- TDD; `uv run pytest -m "not datos"` debe pasar antes de cada commit. `git add` con rutas
  explícitas; push a `origin main` después de cada commit.
- Los PDF de prueba se generan en el test con PyMuPDF (`page.insert_text`); no se suben PDF reales.

## Review Focus

1. Tabla partida entre dos páginas (continúa en la siguiente sin encabezado): las filas de las dos
   cuentan para el mínimo y el máximo.
2. Fila cuya descripción ocupa varias líneas y la tarifa queda en la línea del medio o la última:
   se arma una sola fila, no dos.
3. Código municipal de 4 cifras que no existe en la CIIU (`2204 Venta de maderas`): el documento no
   tiene tarifas verdes.
4. Número que no es tarifa dentro de la región (folio «Página 41 de 142», «Resolución 1236 de
   2017» dentro de la descripción): no se toma como tarifa ni como código.
5. Dos tablas con los mismos códigos y tarifas distintas (vieja y modificada): bloquea.

---

### Task 1: Lista CIIU y lector de filas

**Files:**
- Create: `motor/src/motor/tarifas_ciiu.py`
- Create: `motor/tests/test_tarifas_ciiu.py`
- Modify: `motor/src/motor/config.py` (constante `CIIU = RAIZ / "motor/catalogo/ciiu_rev4ac.csv"`)

**Interfaces:**
- Produces:
  - `SECCION_CAMPO: dict[str, str]` letra → prefijo del campo (p. ej. `"A": "agricultura_ganaderia_caza_silvicultura_y_pesca"`, `"S": "otras_actividades_de_servicios"`), las 19 secciones A–S tomadas de `catalogo/variables.yaml`.
  - `@dataclass(frozen=True) class Ciiu: secciones: dict[str, str]; descripciones: dict[str, str]` (clave: código de clase de 4 cifras o grupo de 3).
  - `cargar_ciiu(ruta: Path) -> Ciiu`
  - `seccion_de(codigo: str, ciiu: Ciiu) -> str | None` (acepta sufijo de letra: `9329A` → R; `0090` y `2204` → None).
  - `@dataclass class FilaCruda: codigo: str; descripcion: str; tarifas: list[str]; unidad: str | None; pagina: int`
  - `leer_filas(pagina: pymupdf.Page, numero: int) -> list[FilaCruda]`

- [ ] **Step 1: Tests que fallan**

```python
def test_seccion_de_clase_grupo_y_sufijo(ciiu):
    assert seccion_de("4711", ciiu) == "G"
    assert seccion_de("471", ciiu) == "G"
    assert seccion_de("9329A", ciiu) == "R"
    assert seccion_de("2204", ciiu) is None
    assert seccion_de("0090", ciiu) is None

def test_seccion_campo_cubre_a_s():
    assert sorted(SECCION_CAMPO) == list("ABCDEFGHIJKLMNOPQRS")

def test_filas_de_tabla_sin_lineas(tmp_path):
    # página sintética: encabezado «CÓDIGO CIIU / DESCRIPCIÓN / TARIFA X MIL», tres filas;
    # la de 9329A con descripción en tres líneas y la tarifa en la última; un folio
    # «Página 41 de 142» arriba
    filas = leer_filas(pagina_sintetica(tmp_path, ...), 41)
    assert [(f.codigo, f.tarifas) for f in filas] == [("9329A", ["7"]), ("9511", ["10"]), ("9602", ["10"])]
    assert all(f.unidad == "por_mil" for f in filas)

def test_numero_dentro_de_descripcion_no_es_tarifa(tmp_path):
    # «9329A Otras actividades ... (Resolución 1236 de 2017 ...) 7»
    assert leer_filas(...)[0].tarifas == ["7"]

def test_fila_con_dos_tarifas_queda_con_dos(tmp_path):
    assert leer_filas(...)[0].tarifas == ["5", "6"]

def test_tarifa_en_porcentaje_y_en_celda(tmp_path):
    # «4711 ... 0,7 %» y «4719 ... 10X1.000»
    assert [(f.tarifas, f.unidad) for f in leer_filas(...)] == [(["0,7"], "porcentaje"), (["10"], "por_mil")]
```

`ciiu` es un fixture que carga `config.CIIU` (está en el repo). `pagina_sintetica` es un helper del
test que crea un PDF con `pymupdf.open()`, `new_page()` e `insert_text((x, y), texto)` y columnas
en x fijas (código ≈ 60, descripción ≈ 120, tarifa ≈ 480).

- [ ] **Step 2:** `uv run pytest tests/test_tarifas_ciiu.py -q` → FAIL (módulo no existe).
- [ ] **Step 3: Implementar.** Filas por coordenadas: una fila empieza en una palabra con forma de
  código (`^\d{3,4}[A-Z]?$`) en la columna izquierda (x0 menor que el 25 % del ancho del texto de
  la página); acaba donde empieza la siguiente. Tarifas: números en la columna derecha (x0 mayor
  que el borde derecho de la descripción más ancha) dentro de la franja vertical de la fila.
  Unidad: de la celda (`%`, `x mil`, `X1.000`, `‰`, `por mil`) o del encabezado de la columna.
  Reutilizar `_NUM`, `_PORCENTAJE` y `_POR_MIL` de `verde_verificado` (moverlos a un módulo
  compartido si hace falta para evitar import circular).
- [ ] **Step 4:** `uv run pytest tests/test_tarifas_ciiu.py -q` → PASS; `uv run pytest -m "not datos" -q` → PASS.
- [ ] **Step 5: Commit** `feat(tarifas): lista CIIU y lector de filas de tablas de tarifas`.

### Task 2: Validación todo-o-nada y recálculo por sección

**Files:**
- Modify: `motor/src/motor/tarifas_ciiu.py`
- Modify: `motor/tests/test_tarifas_ciiu.py`

**Interfaces:**
- Consumes: `Ciiu`, `FilaCruda`, `seccion_de`, `leer_filas` (Task 1).
- Produces:
  - `@dataclass class Tabla: valida: bool; motivo: str | None; por_seccion: dict[str, tuple[Decimal, Decimal]]; paginas: list[int]`
  - `validar(filas: list[FilaCruda], ciiu: Ciiu, nombra_ciiu: bool) -> Tabla`
  - `leer_tabla(pdf: Path, paginas_citadas: list[int], ciiu: Ciiu) -> Tabla`
  - Motivos: `tabla_sin_paginas`, `tabla_no_ciiu`, `fila_sin_codigo`, `codigo_no_ciiu`,
    `descripcion_no_coincide`, `varias_tarifas`, `tarifa_sin_unidad`, `tabla_duplicada`.

- [ ] **Step 1: Tests que fallan**

```python
def test_tabla_valida_calcula_min_max(ciiu):
    t = validar([fc("5511", "Alojamiento en hoteles", ["8"]), fc("5530", "Servicio de estancia por horas", ["9"]),
                 fc("5611", "Expendio a la mesa de comidas preparadas", ["6,5"])], ciiu, True)
    assert t.valida and t.por_seccion["I"] == (Decimal("6.5"), Decimal("9"))

def test_porcentaje_a_por_mil(ciiu):
    assert validar([fc("4711", "Comercio al por menor ... alimentos", ["0,7"], "porcentaje")], ciiu, True).por_seccion["G"] == (Decimal("7"), Decimal("7"))

@pytest.mark.parametrize("filas,motivo", [
    ([fc("2204", "Venta de maderas", ["7"])], "codigo_no_ciiu"),
    ([fc("4711", "Discotecas y bares", ["10"])], "descripcion_no_coincide"),
    ([fc("4711", "Comercio al por menor ... alimentos", ["5", "6"])], "varias_tarifas"),
    ([fc("4711", "Comercio al por menor ... alimentos", ["5"], None)], "tarifa_sin_unidad"),
    ([fc("4711", "... alimentos", ["5"]), fc("4711", "... alimentos", ["6"])], "tabla_duplicada"),
])
def test_cualquier_duda_bloquea_el_documento(ciiu, filas, motivo):
    t = validar(filas + [fc("5511", "Alojamiento en hoteles", ["8"])], ciiu, True)
    assert not t.valida and t.motivo == motivo and t.por_seccion == {}

def test_sin_mencion_ciiu_exige_proporcion(ciiu):
    assert validar(filas_validas, ciiu, nombra_ciiu=False).valida  # todas oficiales y coincidentes

def test_leer_tabla_une_pagina_siguiente(tmp_path, ciiu):
    # PDF de 3 páginas: la tabla empieza en la 2 (citada) y sigue en la 3 sin encabezado
    t = leer_tabla(pdf, [2], ciiu)
    assert t.valida and t.paginas == [2, 3] and "S" in t.por_seccion

def test_leer_tabla_sin_paginas(ciiu, tmp_path):
    assert leer_tabla(pdf, [], ciiu).motivo == "tabla_sin_paginas"
```

`fc(codigo, descripcion, tarifas, unidad="por_mil")` es un helper del test.

- [ ] **Step 2:** correr → FAIL.
- [ ] **Step 3: Implementar.** Coincidencia de descripción: al menos una palabra de contenido
  (normalizada con `normalizar.texto_busqueda`, sin vacías, ≥ 4 letras) en común con la oficial;
  el umbral exacto se ajusta en la Task 4 y queda escrito como constante con su justificación.
  `nombra_ciiu`: la palabra «CIIU» aparece en las páginas de la tabla o en el título del artículo.
  Sin ella, la tabla es válida solo si el 100 % de los códigos son oficiales y coinciden (ya lo
  exige la validación por fila) y hay al menos 10 filas. `leer_tabla` extiende a las páginas
  vecinas (anterior y siguiente) mientras tengan filas con código; una fila sin código con
  tarifa dentro de la región → `fila_sin_codigo`.
- [ ] **Step 4:** correr el archivo y la suite `-m "not datos"` → PASS.
- [ ] **Step 5: Commit** `feat(tarifas): validación todo-o-nada y mínimo/máximo por sección`.

### Task 3: Conectar al semáforo por valor

**Files:**
- Modify: `motor/src/motor/verde_verificado.py` (`decidir`, `recalcular_csv`, docstring punto c)
- Modify: `motor/src/motor/cli.py` (`_verde_valor` pasa el lector de tablas)
- Modify: `motor/tests/test_verde_verificado.py`

**Interfaces:**
- Consumes: `Tabla`, `leer_tabla`, `cargar_ciiu`, `SECCION_CAMPO` (Tasks 1–2).
- Produces:
  - `TARIFAS_VERDES = True` (constante del módulo; `False` reproduce la v3).
  - `motivos_tarifa(campo: Campo, valor: str, tabla: Tabla | None) -> list[str]`
  - `decidir(..., tabla: Tabla | None = None)` y `recalcular_csv(..., tablas_de: Callable[[str, list[int]], Tabla] | None = None)`.

- [ ] **Step 1: Tests que fallan**

```python
def test_tarifa_coincide_sin_motivo_de_tarifa(campo_g_min, tabla_g):     # G: (5, 10)
    assert motivos_tarifa(campo_g_min, "5", tabla_g) == []
def test_tarifa_7_0_igual_a_7(campo_g_max, tabla_g_7): assert motivos_tarifa(campo_g_max, "7.0", tabla_g_7) == []
def test_tarifa_distinta(campo_g_min, tabla_g):
    assert motivos_tarifa(campo_g_min, "6", tabla_g) == ["tarifa_recalculo_distinto:5"]
def test_no_aplica_con_filas(campo_g_min, tabla_g):
    assert motivos_tarifa(campo_g_min, "no_aplica", tabla_g) == ["tarifa_recalculo_distinto:5"]
def test_seccion_sin_filas(campo_a_min, tabla_g):
    assert motivos_tarifa(campo_a_min, "5", tabla_g) == ["tarifa_seccion_sin_filas"]
def test_tabla_invalida(campo_g_min):
    assert motivos_tarifa(campo_g_min, "5", Tabla(False, "codigo_no_ciiu", {}, [2])) == ["tarifa_sin_recalculo", "codigo_no_ciiu"]
def test_interruptor_apagado_es_v3(monkeypatch, campo_g_min, tabla_g):
    monkeypatch.setattr(verde_verificado, "TARIFAS_VERDES", False)
    assert motivos_tarifa(campo_g_min, "5", tabla_g) == ["tarifa_sin_recalculo"]
def test_ecommerce_sigue_sin_recalculo(campo_ecommerce, tabla_g):
    assert motivos_tarifa(campo_ecommerce, "5", tabla_g) == ["tarifa_sin_recalculo"]
def test_decidir_tarifa_verde_exige_cita_del_ica(...):
    # valor igual al recálculo pero cita de otro tributo → amarillo con otro_tributo
```

- [ ] **Step 2:** correr → FAIL.
- [ ] **Step 3: Implementar.** En `recalcular_csv`, para el bloque `tarifas.tarifas_actividades_economicas`
  se llama `tablas_de(sha, paginas)` una vez por documento, con las páginas de la columna
  `pagina` de sus filas (enteros únicos). `_verde_valor` pasa
  `lambda sha, pags: tarifas_ciiu.leer_tabla(ruta_pdf(sha), pags, ciiu)` con `ciiu` cargado una
  vez. Actualizar el docstring (punto c) con la regla nueva.
- [ ] **Step 4:** archivo y suite `-m "not datos"` → PASS.
- [ ] **Step 5: Commit** `feat(verde): tarifas verdes con recálculo CIIU (interruptor TARIFAS_VERDES)`.

### Task 4: Calibración con `ajuste` (necesita `datos/`)

**Files:**
- Create: `motor/scripts/calibrar_tarifas.py`
- Modify: `motor/src/motor/tarifas_ciiu.py` (solo umbrales y casos que la calibración muestre)
- Create: `docs/informes/tarifas-ciiu-calibracion.md`

- [ ] **Step 1:** guardar `datos/extraccion/valores_ajuste_completa_v3.csv` (copia del actual).
- [ ] **Step 2:** `calibrar_tarifas.py --grupo ajuste` escribe, por documento, el estado de la
  tabla (válida o motivo, páginas, filas) y por valor de tarifa: valor del modelo, recálculo, oro
  corregido. Fuente del oro: `eval_valor.evaluar_valores` como en `cli._evaluar_valor`.
- [ ] **Step 3:** `uv run motor verde-valor --grupo ajuste` y `uv run motor evaluar-valor --grupo ajuste`.
  Criterio: **0 verdes de tarifa errados** en `verdes_errados_ajuste_completa.csv`.
- [ ] **Step 4:** revisar a mano cada documento bloqueado con motivo frecuente y cada verde nuevo
  contra el PDF. Todo ajuste del lector entra con un test nuevo en `test_tarifas_ciiu.py`.
- [ ] **Step 5:** escribir el informe: documentos CIIU leídos/bloqueados por motivo, verdes nuevos,
  cobertura de Tarifas antes/después, discrepancias programa-modelo y quién tenía razón según el
  oro. Si la cobertura de tarifas queda cerca de cero, parar y consultar al usuario.
- [ ] **Step 6: Commit y etiqueta** `verde-congelado-v4`; push con `--tags`.

### Task 5: Medición en holdout `nuevos2` (necesita API; la corre el agente)

- [ ] `uv run motor extraer --grupo nuevos2 --estrategia completa` (estima y pide confirmación).
- [ ] `verde-valor --grupo nuevos2` con `TARIFAS_VERDES = False` → guardar como
  `valores_nuevos2_completa_v3.csv`; luego con `True`.
- [ ] `revision-verdes-armar --grupo nuevos2 --base datos/extraccion/valores_nuevos2_completa_v3.csv`.
- [ ] Dos revisores Sonnet en paralelo con `scripts/prompt_revisor.md`, adjudicación,
  `revision-verdes-medir --grupo nuevos2 --delta --a A.csv --b B.csv`.
- [ ] Un error en verde → el cambio no entra. Informe en `docs/informes/verde-verificado.md`,
  sección «Regla v4», y handoff nuevo.

---

## Estimación (skill `estimacion`)

Base: tabla inicial (historial vacío). Modificador ×1.5 en el Nodo 01 (lectura de tablas PDF sin
patrón previo en el repo).

| Nodo | Depende de | Tipo | Riesgo | Horas dev |
|---|---|---|---|---|
| 01 Lista CIIU + lector de filas | — | api | Alto (una fila mal armada es un verde errado; se nota en la calibración) | 5–10 ×1.5 → 8–15, dividido con el 02 |
| 02 Validación + recálculo | 01 | api | Alto | 3–5 |
| 03 Semáforo | 02 | api | Medio | 2–3 |
| 04 Calibración `ajuste` | 03 | tests | Alto (revisión humana de verdes) | 4–8 |
| 05 Holdout + dos revisores | 04 | tests | Medio | 2–4 |

- **Camino crítico:** 01 → 02 → 03 → 04 → 05 (todo en serie; cada nodo usa la salida del anterior).
- **Paralelismo máximo:** 1.
- **Revisión humana:** fin del 04 (el usuario ve el informe de calibración) y fin del 05 (cifra
  medida).
- **Supuestos:** las tablas CIIU con capa de texto se pueden reconstruir por coordenadas en la
  mayoría de los 13 documentos de `ajuste`; si menos de la mitad pasan sin bloqueo, se reestima.
- **Bloqueos externos:** tope de uso de OpenCode Go para el holdout (el motor espera solo).

| Hito | Nodos | Horas dev | Días hábiles | Depende del cliente |
|---|---|---|---|---|
| 0. Definición | — | 0 (hecho en esta sesión) | 0 | — |
| 1. Lector y semáforo | 01–03 | 16–29 | 4–6 | — |
| 2. Calibración | 04 | 5–10 | 1–2 | ver el informe |
| 3. Medición holdout | 05 | 3–5 | 1 | — |
| **Total** | | **24–44** | **6–9** | |

Compromiso sugerido: 9 días hábiles. Se reestima al cerrar el Nodo 04.
