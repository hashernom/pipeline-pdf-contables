"""Recálculo determinista de tarifas por sección desde tablas con códigos CIIU (Hito 2, paso 3).

La sección de una fila sale de su código CIIU (lista oficial del DANE, `catalogo/ciiu_rev4ac.csv`),
no de interpretar la descripción. Ante cualquier duda del lector, el documento no tiene tarifas
verdes (todo o nada). Diseño: `docs/superpowers/specs/2026-12-03-tarifas-ciiu-design.md`.
"""
from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path

import pymupdf

from motor.normalizar import texto_busqueda

# Sección CIIU → prefijo del campo en `tarifas.tarifas_actividades_economicas` (sin _minimo/_maximo).
SECCION_CAMPO: dict[str, str] = {
    "A": "agricultura_ganaderia_caza_silvicultura_y_pesca",
    "B": "explotacion_de_minas_y_canteras",
    "C": "industrias_manufactureras",
    "D": "suministro_de_electricidad_gas_vapor_y_aire_acondicionado",
    "E": "distribucion_de_agua_evacuacion_y_tratamiento_de_aguas_residuales_gestion_de_desechos_y_actividades",
    "F": "construccion",
    "G": "comercio_al_por_mayor_y_al_por_menor_reparacion_de_vehiculos_automotores_y_motocicletas",
    "H": "transporte_y_almacenamiento",
    "I": "alojamiento_y_servicios_de_comida",
    "J": "informacion_y_comunicaciones",
    "K": "actividades_financieras_y_de_seguros",
    "L": "actividades_inmobiliarias",
    "M": "actividades_profesionales_cientificas_y_tecnicas",
    "N": "actividades_de_servicios_administrativos_y_de_apoyo",
    "O": "administracion_publica_y_defensa_planes_de_seguridad_social_de_afiliacion_obligatoria",
    "P": "educacion",
    "Q": "actividades_de_atencion_de_la_salud_humana_y_de_asistencia_social",
    "R": "actividades_artisticas_de_entretenimiento_y_recreacion",
    "S": "otras_actividades_de_servicios",
}


@dataclass(frozen=True)
class Ciiu:
    secciones: dict[str, str]  # código de clase (4 cifras) o grupo (3) → sección
    descripciones: dict[str, str]


def cargar_ciiu(ruta: Path) -> Ciiu:
    secciones, descripciones = {}, {}
    with open(ruta, newline="", encoding="utf-8") as fh:
        for f in csv.DictReader(fh):
            if f["nivel"] in ("clase", "grupo"):
                secciones[f["codigo"]] = f["seccion"]
                descripciones[f["codigo"]] = f["descripcion"]
    return Ciiu(secciones, descripciones)


_COD = re.compile(r"^(\d{3,4})([A-Z])?$")
_COD5 = re.compile(r"^\d{5}$")
_DIGITOS = re.compile(r"\d+")


def seccion_de(codigo: str, ciiu: Ciiu) -> str | None:
    """Sección de un código de clase o grupo; admite sufijo de letra (`9329A` → clase 9329)."""
    m = _COD.match(codigo)
    return ciiu.secciones.get(m.group(1)) if m else None


@dataclass
class FilaCruda:
    codigo: str
    descripcion: str
    tarifas: list[str]
    unidad: str | None
    pagina: int
    y: float = field(default=0.0, compare=False)
    # descripción con las palabras ambiguas entre dos filas: solo para compararla con la oficial
    descripcion_amplia: str = field(default="", compare=False)
    # valores de una columna de agrupación («105», «201») a la altura de la fila: el lector los deja
    # en la descripción y la tabla verificada los quita
    agrupacion: tuple = field(default=(), compare=False)


# Una palabra que puede ser una tarifa: número, con unidad pegada o no ("10X1.000", "0,7%").
_TARIFA = re.compile(r"^(\d+(?:[.,]\d+)?)(%|‰|[xX]\s*1\.?000|[xX]\s*mil)?$", re.IGNORECASE)
_MARCA_POR_MIL = {"x", "por", "*"}
# Tarifa escrita como «no aplica»: la fila no aporta valor al mínimo ni al máximo.
_NO_APLICA = re.compile(r"^(N/?A|N\.A\.?)$", re.IGNORECASE)
NO_APLICA = "N/A"
_TOL_COLUMNA_COD = 4.0
_TOL_COLUMNA_TAR = 20.0
_MIN_FILAS = 3


# Ninguna tarifa del ICA pasa de 100 por mil (la ley fija topes de 7 y 10): un número mayor es
# un código, un año o un folio.
_TARIFA_MAX = Decimal(100)


def _es_tarifa(texto: str) -> bool:
    m = _TARIFA.match(texto)
    if not m or _COD.match(texto):  # «072», «0721»: forma de código, no de tarifa
        return False
    try:
        return Decimal(m.group(1).replace(",", ".")) <= _TARIFA_MAX
    except InvalidOperation:
        return False


def _unidad_pegada(sufijo: str | None) -> str | None:
    if not sufijo:
        return None
    return "porcentaje" if sufijo == "%" else "por_mil"


def _unidad_siguiente(palabras: list[tuple], i: int) -> str | None:
    """Unidad escrita después del número a la misma altura: «%», «‰», «x 1000», «por mil».
    Cuenta la altura y no la línea del PDF, que a veces guarda «x 1000» como otra línea, y
    no cuenta la puntuación final («por Mil.»)."""
    w = palabras[i]
    misma = sorted((p for p in palabras if p is not w and abs(p[1] - w[1]) < 3
                    and abs(p[3] - w[3]) < 3 and p[0] >= w[2] - 1), key=lambda p: p[0])
    siguientes, borde = [], w[2]
    for p in misma[:3]:
        if p[0] - borde >= 40:
            break
        siguientes.append(p)
        borde = p[2]
    t = [p[4].lower().strip(".,;:()") for p in siguientes]
    if t and t[0] in ("%", "‰"):
        return "porcentaje" if t[0] == "%" else "por_mil"
    if t and t[0] in ("mil", "x1000", "x1.000", "x mil"):
        return "por_mil"
    if len(t) >= 2 and t[0] in _MARCA_POR_MIL and t[1] in ("mil", "1000", "1.000"):
        return "por_mil"
    return None


# Encabezado de la columna de tarifas partido en líneas cortas: «TARIF / A POR / MIL»,
# «MILAJ / E X / 1000», «Tarifa / (x / 1.000)», o una columna «MILAJE».
_ENC_CELDA = re.compile(r"^(?:tarifas?|milajes?)\(?(?:(?:x|por|\*)(?:mil|1\.?000)|‰)\)?$|^milajes?$")


def _encabezado_partido(texto: str) -> bool:
    lineas = [l.strip().lower() for l in texto.splitlines()]
    for j, l in enumerate(lineas):
        if not l.startswith(("tarif", "milaj")):
            continue
        junta = ""
        for k in range(j, min(j + 3, len(lineas))):
            junta += re.sub(r"\s+", "", lineas[k])
            if len(junta) > 20:
                break
            if _ENC_CELDA.match(junta):
                return True
    return False


def _unidad_encabezado(texto: str) -> str | None:
    t = texto.lower()
    if re.search(r"tarifa\W{0,5}(?:\w+\W+){0,2}?(?:x|por|\*)\s*(?:mil|1\.?000)|tarifa\W{0,5}"
                 r"(?:\w+\W+){0,2}?‰|tarifa\s+por\s+mil|tarifa\W{0,5}mil+aje", t):
        return "por_mil"
    if _encabezado_partido(texto):
        return "por_mil"
    if re.search(r"tarifa\W{0,5}(?:\w+\W+){0,2}?(?:%|porcentaje)", t):
        return "porcentaje"
    return None


def _limpiar_bandas(bandas: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Quita las «filas» que find_tables a veces arma sobre toda la tabla (más de 4 veces el
    alto típico): meterían en una celda las tarifas de muchas filas."""
    if not bandas:
        return []
    altos = sorted(b - a for a, b in bandas)
    tipico = altos[len(altos) // 2]
    return [b for b in bandas if b[1] - b[0] <= 4 * tipico]


def _banda_de(bandas: list[tuple[float, float]], y: float) -> tuple[float, float] | None:
    """La celda más estrecha que contiene `y`."""
    dentro = [b for b in bandas if b[0] <= y < b[1]]
    return min(dentro, key=lambda b: b[1] - b[0]) if dentro else None


def _cluster_mayor(items: list, bordes, tol: float) -> list:
    """El grupo más grande de `items` alineados con uno de ellos por la izquierda, el centro o la
    derecha (`bordes(item)` = (x0, centro, x1)) dentro de `tol`."""
    mejor: list = []
    for it in items:
        b = bordes(it)
        grupo = [o for o in items if any(abs(a - c) <= tol for a, c in zip(bordes(o), b))]
        if len(grupo) > len(mejor):
            mejor = grupo
    return mejor


def leer_filas(pagina: pymupdf.Page, numero: int,
               unidad_tabla: str | None = None, cinco_cifras: bool = False) -> list[FilaCruda]:
    """Filas `(código, descripción, tarifas)` de una tabla de tarifas, por coordenadas.

    La columna de códigos es el grupo más grande de palabras con forma de código alineadas a la
    izquierda; la de tarifas, el grupo más grande de números alineados por su centro. Cada fila va
    desde su código hasta el siguiente: una tarifa a media altura de la celda cuenta para la fila
    del código anterior. Una tarifa mal asignada deja a otra fila con dos tarifas o con ninguna,
    y la validación bloquea el documento.

    `cinco_cifras`: también son códigos los de 5 cifras («18201», CIIU con subclase municipal; San
    Antonio, El Santuario), solo en una columna que tenga además alguno de 3 o 4 cifras. Lo usa la
    tabla verificada; el paso 3 (rango por sección) no."""
    palabras, vistas = [], set()
    for w in pagina.get_text("words"):
        clave = (w[4], round(w[0]), round(w[1]))
        if w[4].strip() and clave not in vistas:  # negrita simulada: texto repetido en el sitio
            vistas.add(clave)
            palabras.append(w)
    previas = {}
    for i, w in enumerate(palabras):
        previas[i] = palabras[i - 1] if i and palabras[i - 1][5:7] == w[5:7] else None

    def tras_marca(i: int) -> bool:
        p = previas[i]
        return p is not None and p[4].lower() in _MARCA_POR_MIL

    def bordes(i: int) -> tuple[float, float, float]:
        w = palabras[i]
        return (w[0], (w[0] + w[2]) / 2, w[2])

    def es_codigo(t: str) -> bool:
        return bool(_COD.match(t) or (cinco_cifras and _COD5.match(t)))

    codigos = [i for i, w in enumerate(palabras) if es_codigo(w[4]) and not tras_marca(i)]
    def armar(col_cod: list[int]) -> list[FilaCruda]:
        col_cod.sort(key=lambda i: (palabras[i][1], palabras[i][0]))
        en_col_cod = set(col_cod)

        candidatas = [i for i, w in enumerate(palabras) if i not in en_col_cod and (
            (_es_tarifa(w[4]) and not tras_marca(i)) or _NO_APLICA.match(w[4]))]
        col_tar = _cluster_mayor(candidatas, lambda i: (bordes(i)[1],) * 3, _TOL_COLUMNA_TAR)
        if len(col_tar) < 2:
            col_tar = []
        x_min = min((palabras[i][0] for i in col_tar), default=0) - 5
        x_max = max((palabras[i][2] for i in col_tar), default=0) + 5
        en_col_tar = {i for i in candidatas if col_tar and x_min <= palabras[i][0]
                      and palabras[i][2] <= x_max}
        unidad_pag = _unidad_encabezado(pagina.get_text()) or unidad_tabla

        ys = [palabras[i][1] for i in col_cod]
        altos = [b - a for a, b in zip(ys, ys[1:])]
        alto_tipico = sorted(altos)[len(altos) // 2] if altos else 40.0
        y_tope = ys[-1] + 3 * alto_tipico

        # Filas con bordes dibujados: la celda decide sin ambigüedad (find_tables, estrategia «lines»).
        try:
            bandas = [(r.bbox[1], r.bbox[3]) for t in pagina.find_tables(strategy="lines", use_layout=False).tables
                      for r in t.rows]
        except Exception:  # noqa: BLE001 — una página rara no debe tumbar el recálculo
            bandas = []

        def centro(i: int) -> float:
            return (palabras[i][1] + palabras[i][3]) / 2

        def banda_de(y: float) -> tuple[float, float] | None:
            return _banda_de(bandas, y)

        def filas_de(i: int) -> list[int]:
            """Filas a las que pertenece la palabra `i`. En una tabla con bordes, los códigos de su
            celda (ninguno: tarifa huérfana). Sin bordes, la del código anterior y la del más
            cercano; si no coinciden, la palabra es ambigua y se devuelven las dos."""
            b = banda_de(centro(i))
            if b is not None:
                return [k for k, ic in enumerate(col_cod) if b[0] <= centro(ic) < b[1]]
            y = palabras[i][1]
            if y >= y_tope or y < ys[0] - alto_tipico:
                return []
            cerca = min(range(len(ys)), key=lambda k: abs(ys[k] - y))
            previas_ = [k for k, yc in enumerate(ys) if yc - 3 <= y]
            if not previas_:
                return [cerca]
            prev = previas_[-1]
            return [prev] if prev == cerca else sorted({prev, cerca})

        tarifas: list[list[str]] = [[] for _ in col_cod]
        unidades: list[str | None] = [None for _ in col_cod]
        desc: list[list[tuple]] = [[] for _ in col_cod]
        desc_amplia: list[list[tuple]] = [[] for _ in col_cod]
        agrup: list[list[str]] = [[] for _ in col_cod]
        huerfanas: list[int] = []
        for i, w in enumerate(palabras):
            if i in en_col_cod:
                continue
            ks = filas_de(i)
            if i in rechazadas:
                for k in ks:
                    agrup[k].append(w[4])
            if i in en_col_tar and not ks:
                if not _NO_APLICA.match(w[4]):
                    huerfanas.append(i)
            elif i in en_col_tar and _NO_APLICA.match(w[4]):
                for k in ks:
                    tarifas[k].append(NO_APLICA)
            elif i in en_col_tar:
                m = _TARIFA.match(w[4])
                for k in ks:
                    tarifas[k].append(m.group(1))
                    unidades[k] = (unidades[k] or _unidad_pegada(m.group(2))
                                   or _unidad_siguiente(palabras, i))
            elif not (col_tar and x_min <= w[0] <= x_max):
                if len(ks) == 1:
                    desc[ks[0]].append(w)
                for k in ks:
                    desc_amplia[k].append(w)
        filas: list[FilaCruda] = []
        for k, ic in enumerate(col_cod):
            def texto(ws):
                return " ".join(w[4] for w in sorted(ws, key=lambda w: (round(w[1]), w[0])))
            filas.append(FilaCruda(palabras[ic][4], texto(desc[k]), tarifas[k],
                                   (unidades[k] or unidad_pag) if tarifas[k] else None, numero,
                                   palabras[ic][1], texto(desc_amplia[k]), tuple(agrup[k])))
        for i in huerfanas:  # tarifa sin código: posible fila genérica (R18); la validación bloquea
            w = palabras[i]
            linea = [p for p in palabras if p[5:7] == w[5:7] and p is not w]
            filas.append(FilaCruda("", " ".join(p[4] for p in linea), [_TARIFA.match(w[4]).group(1)],
                                   unidad_pag, numero, w[1]))
        return filas

    def repetida(col: list[int]) -> bool:
        """Columna de agrupación o tipo («105» en casi todas las filas): sus valores se repiten,
        los de una columna de códigos de actividad casi nunca."""
        return len({palabras[i][4] for i in col}) * 2 < len(col)

    def columnas(largo: int | None) -> list[list[int]]:
        """La columna mayor de códigos de ese largo y, si sus valores se repiten, las siguientes
        hasta una que no se repita."""
        cs = [i for i in codigos if largo is None or len(_DIGITOS.match(palabras[i][4]).group()) == largo]
        out: list[list[int]] = []
        fuera: set[int] = set()
        while col := _cluster_mayor([i for i in cs if i not in fuera], bordes, _TOL_COLUMNA_COD):
            out.append(col)
            if not repetida(col):
                break
            fuera |= set(col)
        return out

    # Columnas candidatas de códigos: la de clases (4 cifras), la de grupos (3) y la mayor de
    # cualquiera. Una columna de valores repetidos (agrupación «105») se descarta si hay otra que no
    # se repite, y sus valores quedan como agrupación de cada fila; si todas se repiten (los códigos
    # son grupos de tarifa, Guateque), se quedan. Se queda la que arma las filas con menos dudas
    # (filas sin una sola tarifa y tarifas huérfanas); a igualdad, la de clases. La validación
    # posterior sigue siendo todo o nada.
    rechazadas: set[int] = set()
    candidatos: list[list[int]] = []
    for col in columnas(4) + columnas(3) + columnas(None):
        # una columna solo de números de 5 cifras no es de códigos (valores en pesos)
        if len(col) >= _MIN_FILAS and sorted(col) not in [sorted(c) for c in candidatos] \
                and any(_COD.match(palabras[i][4]) for i in col):
            candidatos.append(col)
    if any(not repetida(c) for c in candidatos):
        for c in candidatos:
            if repetida(c):
                rechazadas.update(c)
        candidatos = [c for c in candidatos if not repetida(c)]
    if not candidatos:
        return []

    def dudas(filas: list[FilaCruda]) -> int:
        return sum(1 for f in filas if not f.codigo or len(f.tarifas) != 1)

    armadas = [armar(list(col)) for col in candidatos]
    return min(armadas, key=dudas)



# ---- validación todo-o-nada y recálculo ----

@dataclass
class Tabla:
    valida: bool
    motivo: str | None
    por_seccion: dict[str, tuple[Decimal, Decimal]]
    paginas: list[int]
    detalle: list[str] = field(default_factory=list)  # todos los problemas, para calibrar
    inseguras: set[str] = field(default_factory=set)  # secciones que una fila dudosa puede mover


# Palabras que comparten casi todas las descripciones: no prueban que la fila sea esa clase.
_GENERICAS = {"actividades", "actividad", "otras", "otros", "demas", "servicios", "servicio",
              "comercio", "venta", "ventas", "productos", "producto", "general", "excepto",
              "establecimientos", "establecimiento", "mayor", "menor", "elaboracion", "fabricacion",
              "explotacion", "relacionadas", "conexas", "partes", "piezas", "tipos", "clases"}
_MIN_FILAS_SIN_CIIU = 10
_ORDEN_MOTIVOS = ("fila_sin_codigo", "codigo_no_ciiu", "descripcion_no_coincide", "fila_sin_tarifa",
                  "varias_tarifas", "tarifa_sin_unidad", "tarifa_cero", "tabla_duplicada",
                  "pocas_filas_sin_ciiu")


_RAIZ = 5  # letras de la raíz con que se comparan las palabras («temporal» ~ «temporales»)


def _contenido(texto: str) -> set[str]:
    return {p[:_RAIZ] for p in texto_busqueda(texto).split()
            if len(p) >= 4 and not p.isdigit() and p not in _GENERICAS}


def _coincide_descripcion(fila: str, oficial: str) -> bool:
    """Comparten una raíz de contenido. Si la oficial solo tiene palabras genéricas («Comercio
    al por mayor de otros productos n.c.p.»), todas sus palabras tienen que estar en la fila."""
    raices = _contenido(oficial)
    if raices:
        return bool(_contenido(fila) & raices)
    return set(texto_busqueda(oficial).split()) <= set(texto_busqueda(fila).split())


def _base(codigo: str) -> str:
    m = _COD.match(codigo)
    return m.group(1) if m else codigo


def _por_mil(tarifa: str, unidad: str) -> Decimal | None:
    try:
        d = Decimal(tarifa.replace(",", "."))
    except InvalidOperation:
        return None
    return d * 10 if unidad == "porcentaje" else d


def _ubicar(f: FilaCruda, ciiu: Ciiu) -> tuple[str | None, str | None]:
    """Sección de una fila por su código y su descripción, o (None, motivo).

    Un código de 3 cifras puede ser un grupo o una clase sin su cero inicial («620» = 0620): vale
    la lectura cuya descripción oficial coincide, si todas las que coinciden dan una sola sección."""
    lecturas = [c for c in ([f.codigo] + (["0" + f.codigo] if len(_base(f.codigo)) == 3 else []))
                if seccion_de(c, ciiu) is not None]
    if not lecturas:
        return None, "codigo_no_ciiu"
    texto_fila = f.descripcion_amplia or f.descripcion

    def coincide(codigo: str) -> bool:
        base = _base(codigo)
        oficiales = [d for c, d in ciiu.descripciones.items()
                     if c == base or (len(base) == 3 and len(c) == 4 and c.startswith(base))]
        return any(_coincide_descripcion(texto_fila, d) for d in oficiales)

    secciones = {seccion_de(c, ciiu) for c in lecturas if coincide(c)}
    if len(secciones) != 1:
        return None, "descripcion_no_coincide"
    return secciones.pop(), None


def validar(filas: list[FilaCruda], ciiu: Ciiu, nombra_ciiu: bool) -> Tabla:
    """Mínimo y máximo por sección, solo de las secciones que ninguna fila dudosa puede mover.

    - Fila dudosa con sección conocida (código oficial, descripción coincidente; sin tarifa, con
      varias o sin unidad): su sección es insegura.
    - Fila dudosa sin sección conocida (código no oficial, descripción que no coincide, tarifa sin
      código) con tarifas legibles: es insegura toda sección cuyo rango no contiene esas tarifas,
      porque solo así podría mover su mínimo o su máximo.
    - Fila sin sección ni tarifa legible, tabla duplicada o tabla sin mención de CIIU con pocas
      filas: el documento entero queda inválido."""
    problemas: list[str] = []
    bases_con_hijos = {_base(f.codigo) for f in filas if _COD.match(f.codigo or "")
                       and _COD.match(f.codigo).group(2)}
    vistos: dict[tuple[str, str], Decimal] = {}
    por_seccion: dict[str, list[Decimal]] = {}
    inseguras: set[str] = set()
    sueltas: list[Decimal] = []
    todo_invalido = False
    con_tarifa = 0

    madres = {f.codigo: sec for f in filas if _COD.match(f.codigo or "")
              and not _COD.match(f.codigo).group(2) and (sec := _ubicar(f, ciiu)[0])}

    def legibles(f: FilaCruda) -> list[Decimal] | None:
        tarifas = [t for t in f.tarifas if t != NO_APLICA]
        if f.tarifas and not tarifas:
            return []
        if not tarifas or f.unidad is None:
            return None
        vals = [_por_mil(t, f.unidad) for t in tarifas]
        return None if any(v is None for v in vals) else vals

    def sin_seccion(f: FilaCruda, motivo: str) -> None:
        nonlocal todo_invalido
        problemas.append(motivo)
        vals = legibles(f)
        if vals is None:
            todo_invalido = True
        else:
            sueltas.extend(vals)

    for f in filas:
        if not f.codigo:
            sin_seccion(f, "fila_sin_codigo")
            continue
        if _COD.match(f.codigo).group(2) and _base(f.codigo) in madres:
            # subactividad («4631A») de una clase cuya fila madre está en la tabla y coincide
            seccion = madres[_base(f.codigo)]
        else:
            seccion, motivo_ubicar = _ubicar(f, ciiu)
            if seccion is None:
                sin_seccion(f, motivo_ubicar)
                continue
        if f.tarifas and all(t == NO_APLICA for t in f.tarifas):
            continue  # «N/A»: la actividad no tiene tarifa; no aporta al mínimo ni al máximo
        if not f.tarifas:
            es_padre = not _COD.match(f.codigo).group(2) and f.codigo in bases_con_hijos
            if not es_padre:
                problemas.append("fila_sin_tarifa")
                inseguras.add(seccion)
            continue
        if len(f.tarifas) > 1:
            problemas.append("varias_tarifas")
            inseguras.add(seccion)
            continue
        valor = _por_mil(f.tarifas[0], f.unidad) if f.unidad else None
        if valor is None:
            problemas.append("tarifa_sin_unidad")
            inseguras.add(seccion)
            continue
        if valor == 0:
            # si «0 por mil» cuenta como mínimo de la sección no lo decide aún criterios-oro
            problemas.append("tarifa_cero")
            inseguras.add(seccion)
            continue
        # dos versiones de la tabla: mismo código y misma descripción con otra tarifa (un grupo
        # puede repetirse en varias filas con descripciones distintas)
        clave = (f.codigo, texto_busqueda(f.descripcion_amplia or f.descripcion))
        if clave in vistos and vistos[clave] != valor:
            problemas.append("tabla_duplicada")
            todo_invalido = True
            continue
        vistos[clave] = valor
        por_seccion.setdefault(seccion, []).append(valor)
        con_tarifa += 1
    if not nombra_ciiu and con_tarifa < _MIN_FILAS_SIN_CIIU:
        problemas.append("pocas_filas_sin_ciiu")
        todo_invalido = True
    paginas = sorted({f.pagina for f in filas})
    motivo = min(problemas, key=_ORDEN_MOTIVOS.index) if problemas else None
    if todo_invalido:
        if "tabla_duplicada" in problemas:
            motivo = "tabla_duplicada"
        return Tabla(False, motivo, {}, paginas, problemas)
    rangos = {s: (min(v), max(v)) for s, v in por_seccion.items()}
    for s_, (mn, mx) in rangos.items():
        if any(not (mn <= x <= mx) for x in sueltas):
            inseguras.add(s_)
    seguras = {s_: r for s_, r in rangos.items() if s_ not in inseguras}
    return Tabla(True, motivo, seguras, paginas, problemas, inseguras)


def leer_tabla(pdf: Path, paginas_citadas: list[int], ciiu: Ciiu,
               digitales: set[int] | None = None) -> Tabla:
    """Lee la tabla CIIU desde las páginas citadas, extendida a las vecinas mientras tengan filas.
    Solo páginas digitales (`digitales`; None = todas): si la tabla toca o podría seguir en una
    página escaneada, sus filas no se ven y la tabla es inválida (`tabla_no_digital`)."""
    if not paginas_citadas:
        return Tabla(False, "tabla_sin_paginas", {}, [], ["tabla_sin_paginas"])
    no_digital = Tabla(False, "tabla_no_digital", {}, sorted(set(paginas_citadas)),
                       ["tabla_no_digital"])
    with pymupdf.open(pdf) as doc:
        n = doc.page_count
        tiene = {}

        def es_digital(p: int) -> bool:
            return digitales is None or p in digitales

        def con_filas(p: int) -> bool:
            if p not in tiene:
                tiene[p] = 1 <= p <= n and es_digital(p) and bool(leer_filas(doc[p - 1], p))
            return tiene[p]

        if not any(es_digital(p) for p in paginas_citadas):
            return no_digital

        region: set[int] = set()
        for p in sorted(set(paginas_citadas)):
            if not con_filas(p):
                continue
            region.add(p)
            for paso in (-1, 1):
                q = p + paso
                while con_filas(q) and q not in region:
                    region.add(q)
                    q += paso
        if not region:
            return Tabla(False, "tabla_no_ciiu", {}, sorted(set(paginas_citadas)), ["tabla_no_ciiu"])
        paginas = sorted(region)
        if any(1 <= q <= n and not es_digital(q) for q in (paginas[0] - 1, paginas[-1] + 1)):
            return no_digital
        textos = {p: doc[p - 1].get_text() for p in paginas}
        unidad = next((u for p in paginas if (u := _unidad_encabezado(textos[p]))), None)
        filas = [f for p in paginas for f in leer_filas(doc[p - 1], p, unidad)]
    nombra = any("ciiu" in texto_busqueda(textos[p]).split() for p in paginas)
    t = validar(filas, ciiu, nombra)
    t.paginas = paginas
    return t
