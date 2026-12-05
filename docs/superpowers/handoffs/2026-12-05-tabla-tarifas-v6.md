# Handoff: tabla de tarifas verificada v3 → v6 (Hito 3, camino B) — 2026-12-05, PC Kubuntu

Léelo entero antes de seguir, junto con `AGENTS.md`. **Informe completo de la sesión:
`docs/informes/sesion-2026-12-05-tabla-tarifas.md`** (rondas, cifras, motivos de amarillo que
quedan, lecciones). Detalle técnico de cada ronda: `docs/informes/tabla-tarifas.md`. El handoff
anterior, `2026-12-04-hito3-tabla-tarifas.md`, cuenta el cierre del Hito 2 y la tabla v1/v2.

## 0. Cómo trabajar con este usuario (léelo primero)

- **Todo lo que ve el usuario va en español simple y amable**, sin jerga técnica. Antes de pedirle
  que apruebe algo, explícale qué cambia y por qué (memorias `responder-en-espanol` y
  `explicar-sin-tecnicismos`).
- **No tiene conocimiento tributario.** Las dudas de dominio las decide el agente con la opción
  conservadora (la que **no** agrega verde), las explica y las deja marcadas para un experto.
- **Visión del producto** (memoria `producto-motor-para-estudiantes`): no se entregan resultados
  del corpus; el motor tiene que funcionar bien con el PDF nuevo que suba un estudiante.
- **Plan general:** primero el Hito 3 (mejorar la extracción); el hito de producción todavía no se
  empieza.
- En esta sesión el usuario respondió «Sí, sigue» a cada propuesta: le gusta que el agente
  proponga el siguiente paso con dos opciones y siga cuando acepta.
- OCR y tablas en imagen están fuera del alcance (memoria `alcance-solo-texto-digital`).

## 1. Dónde estamos

| Pieza | Estado | Tag | Informe |
|---|---|---|---|
| Semáforo de las 168 casillas | `verde-congelado-v7` vigente; Hito 2 cerrado | `verde-congelado-v7` | `docs/informes/cierre-hito2.md` |
| Tabla de tarifas verificada | **`tabla-tarifas-v6` vigente**, medida y aceptada | `tabla-tarifas-v1` … `v6` | `docs/informes/tabla-tarifas.md` |
| Camino A (ausencia de bloque) | Medido y descartado | — | `docs/informes/hito3-exploracion.md` |
| Camino C (re-preguntar por mejor cita) | Pendiente, rendimiento chico, usa la API | — | `docs/informes/hito3-exploracion.md` |
| Tarifas CIIU mínimo/máximo (paso 3) | Construido y apagado | — | `docs/informes/tarifas-ciiu-calibracion.md` |

**Tabla de tarifas v6** (filas verdes):

| Grupo | Docs con tabla | Con alguna fila verde | Filas | Verdes | % verde |
|---|---|---|---|---|---|
| `ajuste` | 24 | 21 | 5.001 | 4.193 | 83,8 % |
| `nuevos` | 33 | 28 | 7.273 | 5.118 | 70,4 % |
| `nuevos2` | 24 | 19 | 3.826 | 2.403 | 62,8 % |

Al empezar la sesión (v2) era 77,7 % / 55,4 % / 55,4 %. **Ningún error en verde** en las mediciones
de la sesión: 255 filas nuevas en `nuevos2` y 178 de control, todas correctas.

**Pruebas:** `uv run pytest -m "not datos"` → **600 passed** (desde `motor/`). Remoto al día.
Commits: código v6 `c955958`, docs v6 `92339b9`, más el de este handoff.

## 2. Qué se hizo en esta sesión

Resumen; el detalle está en el informe de la sesión.

1. **v3 / v3.1** — columna de agrupación repetida y palabra de tipo (Mutatá, Santa Rosa,
   Miraflores). `nuevos2` 31/31, control 50/50.
2. **v4** — orden en el texto plano: «División 06.», «X 1.000», comienzo del código siguiente,
   tarifas repetidas iguales. `nuevos2` 84/84, control 47/47.
3. **v5** — códigos de 5 cifras en la columna de códigos. `nuevos2` 82/82, control 45/45.
4. **v5.1** — limpieza: membretes y pies sin código ya no salen como filas (no cambia el verde;
   202 filas quitadas, las 39 de `nuevos2` revisadas una por una).
5. **v6** — membrete o pie pegado a la actividad: se quita o se corta, con protección
   `fila_actividad_incompleta` para las filas rescatadas. `nuevos2` 27/27, control 36/36, con la
   actividad completa comprobada palabra por palabra.

## 3. Decisiones tomadas y por qué

- **Cada regla:** diseño con `nuevos` y `ajuste`; congelar con commit y tag; recalcular `nuevos2`;
  medir lo que pasó a verde con dos revisores Sonnet ciegos; control en `nuevos`+`ajuste` (no
  limpio, se dice así). `prueba` no se toca. **No quedan documentos digitales sin usar**: no hay
  un cuarto grupo para medir; `nuevos2` ya se usó en seis mediciones (siempre después de congelar).
- **Filas sin código que traen información se quedan** (títulos de grupo con tarifa, segundas
  tablas sin códigos): amarillas, para que el estudiante las vea. Solo se quitan las que se prueban
  membrete o pie.
- **Número de página suelto:** solo si es igual al folio en tres páginas seguidas (las tarifas que
  suben imitan una numeración).
- **Línea de pie:** en al menos un tercio de las páginas del documento (en acuerdos largos la tabla
  del CIIU se repite).
- **Protección de la v6 solo para filas rescatadas:** las que ya estaban respaldadas siguen como
  antes, para no tocar lo que ya estaba medido.
- **Detalles de forma** («NCP» que se pierde, código de grupo dentro de la actividad) se dieron por
  correctos en las mediciones (misma actividad, tarifa bien) y quedan como pendiente de limpieza.
- Siguen para un experto: tablas sin unidad (1.429 filas en `nuevos`, 902 en `nuevos2`), tarifa 0,
  «N/A», «mensual» junto a la tarifa, AIU de temporales y vigilancia, R20 y aclaración de R15.

## 4. Archivos y comandos

**Código** (desde `motor/`):

- `src/motor/tabla_tarifas.py`: `tabla_verificada`, `comprobar`, `limpiar_actividad`,
  `_numeros_tarifa`/`tarifa_en_orden` (v4), `pie_de_pagina` (v5.1), `lineas_de_pie`, `quitar_pie`,
  `cortar_pie`, `incompleta`, `sigue_en_la_pagina_siguiente` (v6).
- `src/motor/tarifas_ciiu.py`: `leer_filas(pagina, numero, unidad_tabla=None, cinco_cifras=False)`.
  Cambiarlo afecta el paso 3 (apagado); `cinco_cifras` solo lo usa la tabla verificada.
- `uv run motor tabla-tarifas --grupo <g>` → `datos/extraccion/tabla_tarifas_<g>.csv`. Tarda unos
  2 minutos por grupo: córrelo en segundo plano (los tres grupos en paralelo funcionan).
- `scripts/revision_tabla.py armar --grupos … --nombre … --por-doc N --base <sufijo>` (lista
  ciega en `catalogo/`, clave en `datos/extraccion/`; con `--base`, solo lo que pasó a verde
  respecto de `tabla_tarifas_<g>_<sufijo>.csv`) y `medir --nombre … --a … --b …
  [--adjudicacion …]`.

**Antes de cambiar una regla**, guarda la versión actual:
`cp datos/extraccion/tabla_tarifas_<g>.csv datos/extraccion/tabla_tarifas_<g>_v6.csv` para los
tres grupos. La siguiente medición usa `--base v6`.

**Datos** (fuera de git, `datos/extraccion/`): `tabla_tarifas_{ajuste,nuevos,nuevos2}.csv` (v6)
y respaldos `_v1`, `_v2`, `_v31`, `_v4`, `_v5`, `_v51`; claves `revision_tabla_*_clave.csv`.

**Catálogo** (en git): `revision_tabla_{agrupacion,orden,cinco,pie}_{n2,ctl}.csv`, sus
`decisiones_tabla_*` y las adjudicaciones `adjudicacion_tabla_orden_ctl.csv` y
`adjudicacion_tabla_cinco_n2.csv`.

## 5. Qué sigue, en el orden recomendado

Lo último que se le ofreció al usuario, sin respuesta todavía: «¿Sigo con los detalles de forma de
las actividades verdes, o prefieres otro motivo de amarillo?».

1. **Detalles de forma en filas verdes** (no sube el verde, limpia la ficha del estudiante):
   - conservar la sigla «NCP»/«N.C.P.» al final en `sin_titulo_final` (Cajamarca 399);
   - quitar el código de grupo de la columna vecina dentro de la actividad: «… productos 205
     alimenticios …» (Panqueba), «101-02 …»/«107-01 …» (San Antonio, Cajamarca, Casabianca),
     «107 productos de caucho» (San Rafael).
   Cambia el texto de filas ya verdes: hay que comparar todas las filas contra `_v6` y revisar con
   revisores ciegos las que cambian de texto, pidiendo la actividad completa.
2. **`fila_actividad_distinta` que queda** (162 en `ajuste`, 75 en `nuevos2`):
   - tablas con la actividad **antes** del código (Santa Bárbara 83, Tausa 15): en el texto plano
     la descripción queda antes del código. Idea estudiada: decidir por tabla si el orden es
     «descripción → código → tarifa» (la mayoría de sus filas se respaldan con el tramo anterior y
     no con el siguiente) y solo entonces comprobar con el tramo anterior. Cuidado: en una tabla
     normal el tramo anterior trae la descripción de la fila vecina, por eso la decisión es por
     tabla y no por fila;
   - número de grupo en medio de la actividad (El Peñón: «… y 102 tubérculos», el 102 es el
     comienzo del código 1020).
3. **`fila_codigo_repetido`** (129 en `nuevos2`; Cajamarca, Bolívar, Guateque, Socorro; El Roble y
   Sucre en `ajuste`): sin estudiar. Ojo: si se diseña mirando `nuevos2`, ya no se puede medir ahí.
4. **`fila_varias_tarifas`** (Cisneros, Santa Bárbara, Silvania, Guatapé, Capitanejo): columnas por
   tamaño de empresa o régimen. Probablemente es una decisión de producto (mostrar todas) más que
   de verde.
5. **Camino C** (re-preguntar al modelo por una cita mejor): usa la API de Go; estimar el costo
   antes de correr. `OPENCODE_GO_API_KEY` no estaba cargada en la terminal de esta sesión.
6. **Hito de producción** (cuando el usuario dé luz verde): compuerta de entrada, flujo PDF→ficha,
   conectar `web/` con la sección de la tabla.

## 6. Protocolo de medición y trampas conocidas

- **Protocolo:** diseñar; congelar con commit y tag; recalcular `nuevos2`; comparar **todas** las
  filas contra la versión anterior (script `dif7.py` del apéndice B: color, motivo y texto de las
  verdes); muestra de lo que pasó a verde; dos revisores Sonnet ciegos; solo cuenta lo que
  confirman los dos; desacuerdos adjudicados con la imagen del folio. Un error en verde y la regla
  no entra.
- **Si la regla toca el texto de la actividad**, pide a los revisores la actividad completa
  (aunque siga en el folio siguiente, sin pies ni membretes) y corre la comparación palabra por
  palabra del apéndice B: `medir` es tolerante y no ve actividades cortadas.
- **Los revisores no leen el scratchpad:** pásales el encargo completo en el prompt (apéndice A).
  Carpeta propia por revisor dentro del scratchpad. Si se cortan por límite de uso, reanúdalos con
  SendMessage; no lances otros.
- Con lotes de unas 30 filas por revisor, cuatro revisores (A/B × `n2`/`ctl`) en paralelo tardaron
  unos 2 a 4 minutos.
- Trampas vistas: tarifas que suben imitan numeración de páginas; líneas del CIIU repetidas en
  acuerdos largos parecen pies; el membrete puede ir al comienzo de la actividad; la última fila de
  la hoja puede seguir en la otra; tablas con dos columnas de código (el código del programa puede
  estar en cualquiera); unidad en un folio anterior (Cajamarca folio 24, Galán folio 42, Mutatá
  folio 28, Colosó en el artículo 118 «Milajes»).
- `git add` con rutas explícitas y push a `origin main` después de cada commit (autorizado).

## Apéndice A: plantilla del encargo a un revisor ciego de la tabla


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

**Agregado de la v6** (cuando la regla toca la actividad), insertar antes de «Para cada ítem
anota»:

> MUY IMPORTANTE en esta revisión: la actividad va COMPLETA, toda la celda, desde su primera
> palabra hasta la última, aunque ocupe varias líneas. Si la celda sigue arriba del folio siguiente
> (texto suelto antes de la primera fila de ese folio), mira también el folio siguiente, agrega ese
> resto a la actividad y escribe en la nota «sigue en el folio siguiente». No copies membretes,
> pies de página, direcciones, teléfonos, correos, lemas de la alcaldía ni números de página.

## Apéndice B: scripts de comparación (guardarlos en el scratchpad)

**`dif7.py <base> <grupos…>`**: compara `tabla_tarifas_<g>.csv` con `tabla_tarifas_<g>_<base>.csv`
(cambios de color o motivo, verdes con texto cambiado, cobertura).

```python
import csv, sys, collections
base = "/home/santiafanador24/Proyectos/pipeline-pdf-contables/datos/extraccion/tabla_tarifas_"
ver = sys.argv[1]
for g in sys.argv[2:]:
    a = list(csv.DictReader(open(f"{base}{g}_{ver}.csv", encoding="utf-8-sig")))
    b = list(csv.DictReader(open(f"{base}{g}.csv", encoding="utf-8-sig")))
    def k(rows):
        c = collections.Counter(); out = {}
        for r in rows:
            key = (r["sha256"], r["folio"], r["codigo"]); c[key] += 1; out[key + (c[key],)] = r
        return out
    ka, kb = k(a), k(b)
    print(f"== {g}: filas {len(a)} -> {len(b)}; claves iguales {set(ka) == set(kb)}")
    cambios = collections.Counter(); verde_texto = []
    for key in ka:
        ra, rb = ka[key], kb.get(key)
        if rb is None: continue
        if (ra["semaforo"], ra["motivo"]) != (rb["semaforo"], rb["motivo"]):
            cambios[(ra["motivo"] or "verde", rb["motivo"] or "verde")] += 1
        elif ra["semaforo"] == "verde" and ra["actividad"] != rb["actividad"]:
            verde_texto.append((ra, rb))
    for c, n in cambios.most_common(): print("   ", c, n)
    print("   verdes con texto cambiado:", len(verde_texto))
    for ra, rb in verde_texto[:15]:
        print(f"      {ra['archivo'][6:30]} {ra['codigo']}: {ra['actividad'][-60:]!r} -> {rb['actividad'][-40:]!r}")
    v = lambda rows: sum(r["semaforo"] == "verde" for r in rows)
    print(f"   verdes {v(a)} -> {v(b)} ({100*v(b)/len(b):.1f} %)")
```

**`completa.py <nombre>`**: actividad del programa contra la de cada revisor, palabra por palabra
(lo que falta y lo que sobra). Se corre desde `motor/` con `uv run python …`. Es para la sesión
principal: lee la clave, que los revisores no deben ver.

```python
import csv, sys
sys.path.insert(0, "/home/santiafanador24/Proyectos/pipeline-pdf-contables/motor/src")
from motor.normalizar import texto_busqueda
R = "/home/santiafanador24/Proyectos/pipeline-pdf-contables/"
nombre = sys.argv[1]
clave = {r["item_id"]: r for r in csv.DictReader(open(f"{R}datos/extraccion/revision_tabla_{nombre}_clave.csv", encoding="utf-8-sig"))}
def pal(t): return {w for w in texto_busqueda(t or "").split() if len(w) >= 3 and w.isalpha()}
dec = {}
for rev in ("A", "B"):
    for r in csv.DictReader(open(f"{R}motor/catalogo/decisiones_tabla_{nombre}_{rev}.csv", encoding="utf-8-sig")):
        dec.setdefault(r["item_id"], {})[rev] = r
for i, c in sorted(clave.items()):
    m = pal(c["actividad"]); linea = []
    for rev in ("A", "B"):
        d = dec.get(i, {}).get(rev, {})
        r = pal(d.get("actividad"))
        falta, sobra = sorted(r - m), sorted(m - r)
        if falta or sobra or d.get("decision") != "valor" or d.get("nota"):
            linea.append(f"{rev}: falta={falta[:8]} sobra={sobra[:8]} dec={d.get('decision')} t={d.get('tarifa_por_mil')} nota={d.get('nota','')[:70]!r}")
    if linea:
        print(f"{i} {c.get('archivo', c.get('sha256',''))[:12]} f{c['folio']} {c['codigo']} t={c['tarifa_por_mil']} motor={c['actividad'][-70:]!r}")
        for l in linea: print("    " + l)
```
