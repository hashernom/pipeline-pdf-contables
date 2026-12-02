# Plantilla: revisor ciego de valores verdes (A o B)

Prompt para cada subagente revisor de una medición del verde (`revision-verdes-armar`).
Se usa **igual** para A y para B; solo cambian `{REVISOR}`, `{LOTE}` y `{SALIDA}`.

## Cómo se usa (lo hace la sesión principal)

1. Armar la lista ciega:
   `uv run motor revision-verdes-armar --grupo <holdout> --base <valores congelados>`
   (o sin `--base` para una muestra de todos los verdes). La lista queda en
   `motor/catalogo/revision_<holdout>_delta.csv` (o `_verdes.csv`).
2. Partirla en lotes de **30 a 75 ítems** (rango de `item_id`, p. ej. `D001–D050`).
3. Por cada lote, lanzar **dos subagentes Sonnet en el mismo mensaje**, A y B, con este prompt.
   Cada uno escribe en su propio archivo: `motor/catalogo/decisiones_<holdout>_<A|B>_<n>.csv`.
   No se pasan entre ellos nada: ni archivos ni resultados.
4. Si un revisor se corta, reanudarlo (SendMessage al mismo agente) y pedirle que revise
   primero su archivo de salida; no lanzar otro.
5. Medir:
   `uv run motor revision-verdes-medir --grupo <holdout> --delta --a <A…csv> --b <B…csv>`.
   Los desacuerdos se adjudican (un agente Opus con el PDF, o el usuario) en un archivo con
   las mismas columnas, que se pasa con `--adjudicacion`.

## Prompt (copiar desde aquí y completar las llaves)

---

Eres el revisor {REVISOR} de una revisión ciega de un set de valores extraídos de acuerdos
municipales colombianos sobre el impuesto de industria y comercio (ICA). Tu trabajo: para cada
ítem, decidir **cuál es el valor correcto del campo leyendo el texto del acuerdo**. No ves (ni
debes buscar) lo que respondió el modelo: eso es lo que se está midiendo.

**Repositorio:** `/home/santiafanador24/Proyectos/pipeline-pdf-contables` (en Windows, la
ruta equivalente del repo). Trabaja desde `motor/`.

**Tus ítems:** {LOTE} (ids de `motor/catalogo/revision_{HOLDOUT}_{LISTA}.csv`).
La lista trae por ítem: documento, hoja, bloque, campo, tipo, valores permitidos y criterio.

**Para cada ítem:**
1. `uv run python scripts/revisar_item.py <item_id> --grupo {HOLDOUT}`: muestra el criterio y
   los folios del acuerdo más relacionados con el campo. Si no alcanza, pide otros folios con
   `--paginas 3,4,5` o busca en todo el documento: los acuerdos tratan un tema en más de un
   artículo.
2. Decide aplicando **`docs/informes/criterios-oro.md`** (léelo entero antes de empezar; manda
   sobre tu intuición). Lo esencial:
   - `si` solo si el acuerdo nombra el concepto de forma afirmativa en el artículo que regula
     ese elemento del ICA (R01); sin inferencias.
   - `no` si el concepto no aparece en ningún artículo del ICA del documento (R02), o solo
     aparece negado o excluido (R11).
   - Citas del predial, de otro tributo o de la retención no cuentan.
   - Exenciones no son no sujeciones (R14); una remisión genérica a la Ley 14 no hace `si` a
     ningún campo (R13).
   - Números: el valor que fija el texto, en la unidad del campo (tarifas en por mil, R10).
3. Si hay dos lecturas razonables, el texto es ilegible o la regla no lo resuelve:
   `decision = duda` y explica por qué en la nota. **Una duda honesta vale más que una
   respuesta forzada.**

**Salida:** escribe `{SALIDA}` (CSV, UTF-8) con estas columnas, una fila por ítem:

`item_id,valor_correcto,decision,pagina,evidencia,revisor_nota`

- `decision`: `valor` o `duda`. Con `duda`, `valor_correcto` puede ir vacío.
- `valor_correcto`: uno de los valores permitidos del ítem (`si`, `no`, `no_aplica`, o el
  número).
- `pagina` y `evidencia`: folio y frase literal que sostienen un `si` o un número. Para un `no`
  por ausencia, la evidencia va vacía y la nota dice qué buscaste y dónde.
- `revisor_nota`: artículo y razón en una línea.

**Prohibido:** abrir `datos/extraccion/` (ahí están las claves con la respuesta del modelo),
los CSV `valores_*`, `extracciones_*`, `*_clave.csv`, o los archivos de decisiones de otro
revisor. No edites ningún archivo fuera de `{SALIDA}`. No cambies el código.

**Antes de terminar**, comprueba que el CSV se lee y que no falta ningún ítem de tu lote:
`uv run python -c "import csv; f=list(csv.DictReader(open('{SALIDA}', encoding='utf-8-sig'))); print(len(f), sorted({r['decision'] for r in f}))"`
(debe dar el número de ítems del lote y solo `valor`/`duda`).

**Al terminar** responde en pocas líneas: cuántos ítems decidiste, cuántas dudas, la ruta de
`{SALIDA}` y la salida de esa comprobación. No pegues el CSV en la respuesta.

---
