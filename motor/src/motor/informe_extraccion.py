"""Informe en Markdown del piloto de extracción (determinista)."""

from collections.abc import Sequence
from pathlib import Path

from motor.catalogo import Catalogo
from motor.evaluacion import COLORES, Metricas, comparar_estrategias, precision_por_color
from motor.revision_oro import Ajuste, intervalo_wilson
from motor.rojos import ReporteRojos, lineas_informe

N_EXTREMOS = 10
N_EJEMPLOS = 5
SIN_COSTO = "sin datos de costo"


def criterios_catalogo(cat: Catalogo) -> list[tuple[str, str]]:
    """(clave, criterio) de cada bloque (presencia) y cada campo del catálogo."""
    salida = []
    for b in cat.bloques:
        salida.append((f"{b.key} (presencia)", b.criterio_presencia))
        salida += [(c.key, c.criterio) for c in b.campos]
    return salida


def _pct(v: float | None) -> str:
    return "n/d" if v is None else f"{v * 100:.1f} %"


def _frac(a: int, b: int) -> str:
    return f"{a}/{b}"


def _fila(nombre: str, m: Metricas) -> str:
    pag = m.pagina_correcta / m.pagina_comparable if m.pagina_comparable else None
    return (f"| {nombre} | {_pct(m.citas_reales)} | {_pct(m.tasa_citas_rechazadas)} "
            f"| {_pct(m.citas_verdes_tasa)} "
            f"| {_pct(m.cobertura)} ({_frac(m.bloques_ref_encontrados, m.bloques_ref)}) "
            f"| {_pct(pag)} | {_pct(m.acierto)} ({_frac(m.valores_ok, m.valores_comparables)}) "
            f"| {m.hallazgos_sin_referencia} |")


_ENCABEZADO = ("| {} | Citas reales | Citas rechazadas | Citas en verde | Cobertura "
               "| Página correcta | Acierto en valores | Hallazgos sin referencia |\n"
               "|---|---|---|---|---|---|---|---|")


def _tabla(primera: str, filas: Sequence[tuple[str, Metricas]]) -> list[str]:
    return [_ENCABEZADO.format(primera)] + [_fila(n, m) for n, m in filas]


def _por_prefijo(res: dict[str, Metricas], prefijo: str) -> list[tuple[str, Metricas]]:
    return [(k[len(prefijo):], res[k]) for k in sorted(res) if k.startswith(prefijo)]


def _extremos(res: dict[str, Metricas]) -> tuple[list, list]:
    con_valores = [(n, m) for n, m in _por_prefijo(res, "bloque:") if m.valores_comparables]
    orden = sorted(con_valores, key=lambda x: (x[1].acierto, x[0]))
    return orden[:N_EXTREMOS], sorted(con_valores, key=lambda x: (-x[1].acierto, x[0]))[:N_EXTREMOS]


def _lineas_color(res: dict[str, Metricas]) -> list[str]:
    filas = precision_por_color(res)
    if not filas:
        return []
    L = ["### Precisión por color del semáforo", "",
         "El color es el semáforo del bloque extraído; `sin extracción` agrupa los bloques que "
         "el motor no encontró. Los valores son los del acierto principal (referencias "
         "`confiable`, sin texto libre, mismas exclusiones), por eso la suma por color es el "
         "total. Un bloque \"evaluable\" tiene al menos un valor evaluable; \"bloque correcto\" "
         "es el que lo tiene todo bien.", "",
         "| Color | Hoja | Bloques | Bloques evaluables | Valores correctos | Acierto en valores "
         "| Bloques correctos |", "|---|---|---|---|---|---|---|"]
    for color, hoja, m in filas:
        bl = (m.bloques_todo_ok / m.bloques_con_valor) if m.bloques_con_valor else None
        L.append(f"| {color} | {hoja or 'todas'} | {m.bloques} | {m.bloques_con_valor} "
                 f"| {_frac(m.valores_ok, m.valores_comparables)} | {_pct(m.acierto)} "
                 f"| {_pct(bl)} ({_frac(m.bloques_todo_ok, m.bloques_con_valor)}) |")
    por_color = [m for _, h, m in filas if h is None]
    ok, n = sum(m.valores_ok for m in por_color), sum(m.valores_comparables for m in por_color)
    t = res["total"]
    L += ["", f"Conciliación: {_frac(ok, n)} por color frente a "
          f"{_frac(t.valores_ok, t.valores_comparables)} del total "
          f"({'coincide' if (ok, n) == (t.valores_ok, t.valores_comparables) else 'NO coincide'}).", ""]
    return L


def _par(a: Metricas, b: Metricas) -> str:
    return (f"{_pct(a.acierto)} ({_frac(a.valores_ok, a.valores_comparables)}) "
            f"| {_pct(b.acierto)} ({_frac(b.valores_ok, b.valores_comparables)})")


def _lineas_corregido(orig: dict[str, Metricas], corr: dict[str, Metricas]) -> list[str]:
    """Acierto con el oro original frente al corregido (overlay `oro_correcciones.csv`)."""
    L = ["### Oro original frente a oro corregido", "",
         "La cifra de arriba usa el oro original de la matriz. Esta sección repite el acierto "
         "principal con las correcciones de `motor/catalogo/oro_correcciones.csv` (reglas de "
         "`docs/informes/criterios-oro.md`); el original no se edita. El evaluador es el mismo, "
         "con la misma comparación por presencia en e-commerce.", "",
         "| Corte | Oro original | Oro corregido |", "|---|---|---|",
         f"| Total | {_par(orig['total'], corr['total'])} |"]
    for k in sorted(orig):
        if k.startswith("hoja:") and k in corr:
            L.append(f"| {k[5:]} | {_par(orig[k], corr[k])} |")
    co, cc = ({c: m for c, h, m in precision_por_color(r) if h is None} for r in (orig, corr))
    for color in COLORES:
        if color in co and color in cc:
            L.append(f"| Semáforo {color} | {_par(co[color], cc[color])} |")
    L += ["", "| Semáforo | Bloques correctos, oro original | Bloques correctos, oro corregido |",
          "|---|---|---|"]
    for color in COLORES:
        if color in co and color in cc:
            f = lambda m: (f"{_pct(m.bloques_todo_ok / m.bloques_con_valor if m.bloques_con_valor else None)} "
                           f"({_frac(m.bloques_todo_ok, m.bloques_con_valor)})")
            L.append(f"| {color} | {f(co[color])} | {f(cc[color])} |")
    c = corr["total"].correcciones
    reglas = sorted({r for r, _ in c})
    L += ["", "Correcciones evaluadas por regla; \"desacuerdo\" es un valor en que el modelo "
          "discrepaba del oro original y \"acuerdo\" uno en que coincidía (la corrección lo "
          "vuelve discrepante):", "",
          "| Regla | En desacuerdo | En acuerdo | Total |", "|---|---|---|---|"]
    for r in reglas:
        d, a = c.get((r, "desacuerdo"), 0), c.get((r, "acuerdo"), 0)
        L.append(f"| {r} | {d} | {a} | {d + a} |")
    D = sum(v for (r, t), v in c.items() if t == "desacuerdo")
    A = sum(v for (r, t), v in c.items() if t == "acuerdo")
    L += [f"| Total | {D} | {A} | {D + A} |" if reglas else "| Sin correcciones evaluadas | | | |",
          ""]
    return L


def _lineas_ajustado(aj: dict[str, Ajuste], k: int, n_muestra: int) -> list[str]:
    """Acierto corregido ajustado por los acuerdos que no se revisaron."""
    lo, hi = intervalo_wilson(k, n_muestra)
    t = aj["total"]
    ic = lambda a: f"{_pct(a.ajustado)} [{_pct(a.lo)} a {_pct(a.hi)}]"
    L = ["### Acierto corregido ajustado", "",
         "Se revisaron todos los desacuerdos pero solo una muestra de los acuerdos. En esa muestra "
         f"el oro estaba mal en {k} de {n_muestra} acuerdos (p = {_pct(k / n_muestra)}, Wilson 95 % "
         f"{_pct(lo)} a {_pct(hi)}). Los acuerdos sin revisar probablemente tienen la misma tasa de "
         "error, y corregirlos convertiría aciertos en fallos, así que el acierto corregido "
         "sobrestima. El ajustado resta `p` por cada acierto no revisado: "
         "(aciertos corregidos - p x aciertos no revisados) / valores evaluables. El intervalo "
         "solo propaga la incertidumbre de `p`; no incluye la variación de cuáles acuerdos "
         "quedaron sin revisar.", "",
         f"Acierto corregido sin ajustar: {_pct(t.acierto)} ({_frac(t.ok, t.n)}); acuerdos sin "
         f"revisar: {t.no_revisados}; errores esperados del oro entre ellos: "
         f"{t.p * t.no_revisados:.1f}.", "",
         "| Corte | Acierto corregido | Aciertos sin revisar | Acierto corregido ajustado (IC 95 %) |",
         "|---|---|---|---|"]
    for nombre, a in aj.items():
        etiqueta = ("Total" if nombre == "total" else nombre.replace("hoja:", "").replace(
            "color:", "Semáforo "))
        L.append(f"| {etiqueta} | {_pct(a.acierto)} ({_frac(a.ok, a.n)}) | {a.no_revisados} "
                 f"| {ic(a)} |")
    return L + [""]


def _costo(costo: dict, nombre: str) -> str:
    c = costo.get(nombre)
    if not c or not c.get("documentos"):
        return SIN_COSTO
    n = c["documentos"]
    # costo y tiempo originales del piloto (los resúmenes viejos solo tienen lo de la corrida)
    usd = c.get("costo_usd_piloto", c["costo_usd_real"])
    seg = c.get("segundos_piloto", c["segundos_total"])
    return (f"{usd / n:.2f} USD por documento ({usd:.2f} USD en {n} documentos), "
            f"{seg / n:.1f} s por documento")


def _comparaciones(resultados: dict[str, dict[str, Metricas]]) -> list[str]:
    lineas = []
    for grupo in ("ajuste",):  # §5: las estrategias se comparan en el grupo de ajuste
        a, b = resultados.get(f"{grupo}_localizada"), resultados.get(f"{grupo}_completa")
        if a and b:
            lineas += [f"### Grupo {grupo}", "", *_tabla("Estrategia", [
                ("localizada", a["total"]), ("completa", b["total"])]), "",
                f"Estrategia elegida: **{comparar_estrategias(a, b)}** (gana la de mejores "
                "citas reales y, a igualdad, la de mejor acierto; si empatan, `localizada` "
                "por costo y velocidad).", ""]
    return lineas or ["Solo hay corridas de una estrategia por grupo; no hay nada que comparar.", ""]


def escribir(resultados: dict[str, dict[str, Metricas]], costo: dict,
             criterios: list[tuple[str, str]], destino: Path,
             sin_ejemplos: Sequence[str] = (),
             rojos: tuple[str, ReporteRojos] | None = None,
             corregidos: dict[str, dict[str, Metricas]] | None = None,
             ajustados: dict[str, tuple[dict[str, Ajuste], int, int]] | None = None) -> Path:
    """Escribe el informe. `resultados` va por corrida (`<grupo>_<estrategia>`).

    `corregidos` trae, por corrida, las métricas con el oro corregido; `resultados` sigue siendo
    el oro original (la cifra principal).
    """
    L: list[str] = [
        "# Informe del piloto de extracción", "",
        "Citas reales mide alucinación: de los bloques `ENCONTRADO`, cuántos tienen una cita "
        "que aparece en el documento (verde o amarillo). La cobertura se lee siempre junto a "
        "las citas reales: de los bloques confiables del set de oro, cuántos encontró el "
        "motor. El acierto en valores usa solo referencias `confiable`.", "",
        "El 100 % de citas reales es una garantía del sistema, no una medida del modelo: el "
        "verificador descarta toda cita que no aparece en el documento y deja ese bloque en "
        "rojo. Lo que mide al modelo es la tasa de citas rechazadas: de las citas que "
        "devolvió, qué parte inventó o copió mal y fue descartada.", ""]
    # la medición final es el grupo de prueba; el de ajuste va aparte, como referencia
    for nombre in sorted(resultados, key=lambda n: (not n.startswith("prueba"), n)):
        res = resultados[nombre]
        etiqueta = ("" if nombre.startswith("prueba") else
                    " (referencia de ajuste, no es la medición final)")
        L += [f"## Corrida {nombre}{etiqueta}", "", "### Total", "",
              *_tabla("Corrida", [("total", res["total"])]), "",
              *(["Cifras con el oro original de la matriz.", "",
                 *_lineas_corregido(res, corregidos[nombre]),
                 *(_lineas_ajustado(*ajustados[nombre]) if nombre in (ajustados or {}) else [])]
                if nombre in (corregidos or {}) else []),
              "### Por hoja", "", *_tabla("Hoja", _por_prefijo(res, "hoja:")), ""]
        peores, mejores = _extremos(res)
        L += ["### Los 10 bloques con peor acierto", "", *_tabla("Bloque", peores), "",
              "### Los 10 bloques con mejor acierto", "", *_tabla("Bloque", mejores), ""]
        L += _lineas_color(res)
        t = res["total"]
        L += ["### Señales secundarias", "",
              f"- Campos de texto libre (texto normalizado, parecido >= 90): {_frac(t.texto_libre_ok, t.texto_libre_comparables)}.",
              f"- Referencias `revisar` (no entran al acierto): {_frac(t.revisar_ok, t.revisar_comparables)} coinciden.",
              f"- Hallazgos sin referencia (no cuentan como error): {t.hallazgos_sin_referencia}.",
              f"- Costo y tiempo: {_costo(costo, nombre)}.", ""]
        L += ["### Ejemplos de desacuerdo", ""]
        if t.desacuerdos:
            for sha, bloque, campo, esperado, extraido, cita in t.desacuerdos[:N_EJEMPLOS]:
                L += [f"- `{sha[:12]}` {campo}: la matriz dice `{esperado}` y el motor `{extraido}`.",
                      f"  Cita del motor: {cita or '(sin cita)'}"]
        else:
            L.append("Sin desacuerdos en los campos confiables.")
        L.append("")
    if rojos is not None:
        L += lineas_informe(rojos[1], rojos[0])
    L += ["## Comparación de estrategias", "", *_comparaciones(resultados)]
    excluidas = max((r["total"].claves_excluidas for r in resultados.values()), default=0)
    fallidos = [f"`{n}`: {len(c.get('documentos_fallidos') or [])}"
                for n, c in sorted(costo.items())]
    excl = [f"`{n}`: {r['total'].valores_excluidos_tarifas}" for n, r in sorted(resultados.items())]
    excl_cita = [f"`{n}`: {r['total'].valores_excluidos_cita_contradice}"
                 for n, r in sorted(resultados.items())]
    L += ["## Limitaciones", "",
          "- Referencias de Tarifas excluidas de la métrica porque no son informativas (la matriz "
          "repite un mismo valor en todas las secciones del documento; regla en "
          "`claves_tarifa_no_informativas`), por corrida: "
          + ", ".join(excl) + ".",
          "- Referencias `no` de campos Sí/No que se excluyen porque la matriz contradice su "
          "propia cita (el nombre del campo, de dos palabras o más, aparece literal en la cita "
          "de la referencia; regla en `claves_referencia_contradictoria`), por corrida: "
          + ", ".join(excl_cita) + ".",
          f"- Claves excluidas por valores en conflicto entre filas de la matriz: {excluidas}.",
          "- Documentos que fallaron y se omitieron, por corrida: "
          + (", ".join(fallidos) if fallidos else "sin datos") + ".",
          "- Bloques sin ejemplos en el grupo de ajuste (el pedido va sin ejemplos): "
          + (", ".join(f"`{b}`" for b in sorted(sin_ejemplos)) if sin_ejemplos else "ninguno") + ".",
          "", "## Criterios definidos por el equipo de desarrollo", "",
          "Son criterios del equipo de desarrollo, sujetos a revisión. No provienen de la matriz "
          "de los estudiantes.", ""]
    L += [f"- `{clave}`: {criterio}" for clave, criterio in criterios]
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(("\n".join(L) + "\n").encode("utf-8"))
    return destino
