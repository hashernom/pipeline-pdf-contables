"""Tabla de tarifas verificada fila por fila (Hito 3, camino B).

Cada fila de la tabla de tarifas del acuerdo (código, actividad, tarifa) sale del PDF, no del
modelo: el modelo solo aporta las páginas citadas que ubican la tabla. Una fila es verde si dos
lecturas independientes del folio coinciden (coordenadas de palabras y orden del texto plano), la
tarifa es única y legible y la tabla está en un artículo del ICA. Diseño:
`docs/superpowers/specs/2026-12-04-tabla-tarifas-verificada-design.md`.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path

import pymupdf

from motor import tarifas_ciiu as tc
from motor import verde_verificado as vv
from motor.normalizar import texto_busqueda

VERDE, AMARILLO = "verde", "amarillo"

# La tabla se busca en las páginas citadas y cerca: el modelo suele citar el artículo que la
# anuncia y la tabla empieza uno a tres folios después (medido en `ajuste`).
FOLIOS_DESPUES = 3
FOLIOS_ANTES = 1
_TAR_MAX = Decimal(100)


@dataclass
class FilaTabla:
    folio: int
    codigo: str
    actividad: str
    tarifa_por_mil: str
    semaforo: str
    motivo: str = ""


@dataclass
class TablaVerificada:
    paginas: list[int]
    filas: list[FilaTabla] = field(default_factory=list)
    motivo: str = ""  # por qué no hay tabla (sin_tabla, tabla_no_digital, sin_paginas)


# ---- números ----

def _decimal(texto: str) -> Decimal | None:
    try:
        return Decimal(texto.replace(",", "."))
    except (InvalidOperation, AttributeError):
        return None


def _por_mil(tarifa: str, unidad: str) -> Decimal | None:
    d = _decimal(tarifa)
    if d is None:
        return None
    return d * 10 if unidad == "porcentaje" else d


def _formato(d: Decimal) -> str:
    s = format(d.normalize(), "f")
    return s.rstrip("0").rstrip(".") if "." in s else s


# ---- segunda lectura: orden del texto plano ----

_TOKEN = re.compile(r"[^\s]+")


def _tokens(texto: str) -> list[str]:
    return _TOKEN.findall(texto)


def _limpio(t: str) -> str:
    return t.strip("().;:,")


def _posiciones(tokens: list[str], codigo: str) -> list[int]:
    return [i for i, t in enumerate(tokens) if _limpio(t) == codigo]


def _valor_token(t: str) -> Decimal | None:
    m = tc._TARIFA.match(_limpio(t))
    return _decimal(m.group(1)) if m else None


def segmento(texto: str, codigo: str, siguiente: str | None) -> list[str] | None:
    """Palabras del texto plano del folio entre el código y el código de la fila siguiente (o el
    final del texto). None si el código no aparece una sola vez o el siguiente no lo sigue."""
    tokens = _tokens(texto)
    pos = _posiciones(tokens, codigo)
    if len(pos) != 1:
        return None
    fin = len(tokens)
    if siguiente is not None:
        sig = _posiciones(tokens, siguiente)
        if len(sig) != 1 or sig[0] <= pos[0]:
            return None
        fin = sig[0]
    return tokens[pos[0] + 1:fin]


# Palabras que rotulan el número de un título de la clasificación («División 06.», «Grupo 061»).
_ROTULO = {"division", "divisiones", "grupo", "seccion", "clase"}
_MILES = {"1.000", "1000", "1,000", "mil"}


def _numeros_tarifa(seg: list[str], siguiente: str | None) -> list[Decimal]:
    """Números con forma de tarifa del tramo, sin los que el texto dice que no son tarifas: el de
    un título rotulado («División 06.»), el multiplicador («7 X 1.000», «7 por 1.000») y, después
    de la primera tarifa, el comienzo de dos cifras del código siguiente seguido de palabras (el
    título de su grupo: «7 52 Extracción de carbón» antes del 520)."""
    out: list[Decimal] = []
    for j, t in enumerate(seg):
        v = _valor_token(t)
        if v is None or v > _TAR_MAX or tc._COD.match(_limpio(t)):
            continue
        antes = texto_busqueda(_limpio(seg[j - 1])) if j else ""
        if antes in _ROTULO:
            continue
        if antes in ("x", "por") and _limpio(t).lower() in _MILES:
            continue
        tok = _limpio(t)
        despues = seg[j + 1] if j + 1 < len(seg) else ""
        if (out and siguiente and len(tok) == 2 and tok.isdigit() and len(siguiente) > 2
                and siguiente.startswith(tok) and despues[:1].isalpha()):
            continue
        out.append(v)
    return out


def tarifa_en_orden(texto: str, codigo: str, siguiente: str | None, tarifa: str,
                    unidad: str) -> bool:
    """True si, en el texto plano del folio, el código aparece una sola vez y, entre él y el código
    de la fila siguiente (o el final del texto), hay al menos un número con forma de tarifa y todos
    valen lo mismo que la tarifa de la fila. Si el texto plano junta tarifas distintas de varias
    filas («3.5 4.0 5.5»), no se puede saber cuál es la de esta; si todas valen lo mismo (Mutatá:
    «…silvicultura 105 7 Pesca y acuicultura Pesca 105 7», el título de un grupo con su propia
    tarifa y sin código), la de esta es esa, sea cual sea de ellas."""
    seg = segmento(texto, codigo, siguiente)
    valor = _decimal(tarifa)
    if seg is None or valor is None:
        return False
    numeros = _numeros_tarifa(seg, siguiente)
    return bool(numeros) and all(v == valor for v in numeros)


# Unidades que dicen que el número no es una tarifa por mil sobre ingresos: valores fijos por
# tiempo o en UVT, salarios o pesos (tablas de vendedores ambulantes, mínimos, sanciones).
_NO_POR_MIL = {"mes", "meses", "mensual", "dia", "dias", "diario", "ano", "anos", "anual",
               "uvt", "smmlv", "smlmv", "smdlv", "smldv", "salario", "salarios", "pesos", "semana"}


def unidad_no_por_mil(seg: list[str], tarifa: str) -> bool:
    """True si, después de la tarifa en el segmento, viene una unidad de tiempo o de valor fijo
    («1 por día», «5 por mes», «2 UVT»)."""
    valor = _decimal(tarifa)
    for i, t in enumerate(seg):
        if _valor_token(t) == valor:
            sig = [texto_busqueda(x) for x in seg[i + 1:i + 3]]
            if sig and sig[0] in _NO_POR_MIL:
                return True
            if len(sig) == 2 and sig[0] in ("por", "x", "al", "/") and sig[1] in _NO_POR_MIL:
                return True
        if t == "$":
            return True
    return False


def sin_encabezado(actividad: str, seg: list[str]) -> str:
    """Quita del inicio las palabras en MAYÚSCULAS que no están en el texto de la fila: el
    encabezado de la tabla («CÓDIGO ACTIVIDAD TARIFA X MIL») que el lector pega a la primera."""
    en_seg = _palabras(" ".join(seg))
    palabras = actividad.split()
    while palabras and (re.sub(r"[^A-Za-zÁÉÍÓÚÑáéíóúñ]", "", palabras[0]).isupper()
                        or len(re.sub(r"[^A-Za-zÁÉÍÓÚÑáéíóúñ]", "", palabras[0])) <= 1) \
            and not (_palabras(palabras[0]) & en_seg):
        palabras = palabras[1:]
    return " ".join(palabras)


def _mayus(p: str) -> bool:
    letras = re.sub(r"[^A-Za-zÁÉÍÓÚÑáéíóúñ]", "", p)
    return bool(letras) and letras.isupper()


def sin_titulo_final(actividad: str) -> str:
    """Quita al final las palabras en MAYÚSCULAS (título de la sección siguiente) si antes hay
    texto en minúsculas."""
    palabras = actividad.split()
    if not any(not _mayus(p) and re.search(r"[a-záéíóúñ]", p) for p in palabras):
        return actividad
    while palabras and _mayus(palabras[-1]) and not palabras[-1].endswith(")"):
        palabras.pop()  # una sigla entre paréntesis («(RPM)») es de la actividad, no un título
    return " ".join(palabras)


def antes_de_la_tarifa(seg: list[str], tarifa: str) -> list[str]:
    """Palabras del segmento antes de la tarifa (la descripción en orden de lectura)."""
    valor = _decimal(tarifa)
    for i, t in enumerate(seg):
        if _valor_token(t) == valor:
            return seg[:i]
    return []


def _palabras(texto: str) -> set[str]:
    return {w for w in texto_busqueda(texto).split() if len(w) >= 3}


def _primera(palabras: list[str]) -> str | None:
    """Primera palabra con contenido (tres letras o más, sin números)."""
    for p in palabras:
        w = texto_busqueda(p)
        if len(w) >= 3 and w.isalpha():
            return w
    return None


def actividad_respaldada(actividad: str, seg: list[str]) -> bool:
    """True si la actividad empieza con la misma palabra que el texto plano de la fila y todas sus
    palabras están entre su código y el siguiente: así una descripción tomada de la fila vecina, o
    mutilada al inicio, queda amarilla."""
    propias = _palabras(actividad)
    if not propias or not propias <= _palabras(" ".join(seg)):
        return False
    inicio = _primera(actividad.split())
    return inicio is not None and inicio == _primera(seg)


# ---- descripción ----

_UNIDAD = re.compile(r"\b(?:x|por|\*)\s*(?:mil|1\.?000)\b|‰|\b1\.?000\b|\bmil\b", re.IGNORECASE)
_CATEGORIA = re.compile(r"\b(?:INDUSTRIAL(?:ES)?|COMERCIAL(?:ES)?|SERVICIOS?|FINANCIER[OA]S?)\b")


def limpiar_actividad(descripcion: str, codigo: str, pies: list[str] = ()) -> str:
    """Quita del texto de la actividad los restos del lector: unidades de la columna de tarifas,
    etiquetas de categoría en mayúsculas, el código del grupo repetido al inicio y los textos de
    encabezado o pie de página."""
    t = re.split(r"\b(?:par[áa]grafo|art[íi]culo)\s*(?:\d|[IVXL]+\b|primero|segundo|tercero|"
                 r"transitorio|[úu]nico)", descripcion, maxsplit=1, flags=re.IGNORECASE)[0]
    for pie in pies:
        if pie and pie in t:
            t = t.replace(pie, " ")
    t = re.sub(r"\bP[áa]gina\s+\d+(\s+de\s+\d+)?", " ", t, flags=re.IGNORECASE)
    t = _UNIDAD.sub(" ", t)
    t = _CATEGORIA.sub(" ", t)
    base = re.match(r"\d+", codigo)
    palabras = t.split()
    if palabras and base and re.fullmatch(r"\d{2,4}", palabras[0]) and \
            base.group(0).startswith(palabras[0]):
        palabras = palabras[1:]
    t = re.sub(r"[\s\-–]+$", "", " ".join(palabras))
    return re.sub(r"\s+\.$", "", t).lstrip(" -–")


_TIPO = re.compile(r"^(?:Comercial(?:es)?|Industrial(?:es)?|Servicios?|Financier[oa]s?)$")


def sin_agrupacion(actividad: str, agrupacion: tuple, tipo: bool) -> str:
    """Quita de la actividad la primera aparición de cada valor de la columna de agrupación de la
    fila («Cultivo de tabaco 105», «… dentro del 302 establecimiento») y, si la tabla tiene columna
    de tipo, la palabra de tipo pegada delante («Comercial 201 …»)."""
    p = actividad.split()
    for valor in agrupacion:
        if valor in p:
            j = p.index(valor)
            ini = j - 1 if tipo and j and _TIPO.match(p[j - 1]) else j
            p = p[:ini] + p[j + 1:]
    return " ".join(p)


def columna_de_tipo(filas: list[tc.FilaCruda], minimo: int = 3) -> bool:
    """True si en `minimo` filas o más la agrupación va precedida de una palabra de tipo
    («Comercial 201», «Servicios 304»): la tabla tiene una columna de tipo de actividad."""
    n = 0
    for f in filas:
        p = f.descripcion.split()
        n += any(v in p and p.index(v) > 0 and _TIPO.match(p[p.index(v) - 1])
                 for v in f.agrupacion)
    return n >= minimo


def _pies(textos: dict[int, str], paginas: list[int]) -> list[str]:
    """Encabezados y pies: líneas de dos palabras o más, entre las cuatro primeras o las cuatro
    últimas de la página, que se repiten en dos páginas o más de la región. Una palabra suelta
    («actividades») no es un pie aunque se repita."""
    if len(paginas) < 2:
        return []
    cuenta: Counter = Counter()
    for p in paginas:
        lineas = [l.strip() for l in (textos.get(p) or "").splitlines() if l.strip()]
        bordes = lineas[:4] + lineas[-4:]
        cuenta.update({l for l in bordes if len(l) >= 10 and len(l.split()) >= 2})
    return [l for l, n in cuenta.items() if n >= 2]


_BORDE = 10  # líneas del membrete o del pie que se miran arriba y abajo de cada página
_UNIDADES = {"x", "por", "mil", "mensual", "anual", "bimestral", "diario"}


def _fichas(texto: str) -> list[str]:
    return re.findall(r"[a-zñ]+|\d+", texto_busqueda(texto))


def pie_de_pagina(textos: dict[int, str]):
    """`es_pie(pagina, descripcion, tarifas)`: True si una fila sin código es un membrete o un pie
    de página. Sale de una línea entre las diez primeras o las diez últimas de la página que se
    repite en tres páginas o más (cambiando sus números) y tiene alguna palabra que no es de
    unidades («Página 18 de 64», «ACUERDO No. 22 DE 2017», «Versión: 01»); todas las palabras y
    números de la fila tienen que estar en ella. Un número suelto («37») solo es el número de la
    página si es el folio y en tres páginas seguidas el borde trae el folio. Una celda de
    tarifa («7 X 1000», «7») repetida al borde de varias páginas no es un pie."""
    bordes: dict[int, list[str]] = {}
    cuenta: Counter = Counter()
    for p, texto in textos.items():
        lineas = [l.strip() for l in (texto or "").splitlines() if l.strip()]
        bordes[p] = lineas[:_BORDE] + lineas[-_BORDE:]
        cuenta.update({re.sub(r"\d+", "#", texto_busqueda(l)) for l in bordes[p]})

    def numeros(p: int) -> set[int]:
        return {int(l) for l in bordes.get(p, []) if re.fullmatch(r"\d{1,4}", l)}

    def numerada(p: int, v: int) -> bool:
        # solo la numeración igual al folio: con otra, tarifas que suben de página en página
        # (4, 5, 6 en Santa Bárbara) la imitan
        return v == p and any(all(q in numeros(q) for q in range(a, a + 3))
                              for a in (p - 2, p - 1, p))

    def es_pie(pagina: int, descripcion: str, tarifas: list[str]) -> bool:
        palabras = _fichas(descripcion)
        numeros_fila = [n for t in tarifas for n in _fichas(t)]
        if not palabras:
            return (len(tarifas) == 1 and re.fullmatch(r"\d{1,4}", tarifas[0].strip()) is not None
                    and numerada(pagina, int(tarifas[0])))
        fila = set(palabras + numeros_fila)
        for l in bordes.get(pagina, []):
            fichas = _fichas(l)
            if (cuenta[re.sub(r"\d+", "#", texto_busqueda(l))] >= 3
                    and any(len(w) >= 2 and w.isalpha() and w not in _UNIDADES for w in fichas)
                    and fila <= set(fichas)):
                return True
        return False

    return es_pie


def _ficha_pie(t: str) -> str:
    return re.sub(r"\d+", "#", texto_busqueda(t))


def lineas_de_pie(textos: dict[int, str]) -> set[tuple[str, ...]]:
    """Líneas de membrete o pie del documento, normalizadas palabra por palabra (números como
    «#»): entre las diez primeras o las diez últimas de la página, repetidas en tres páginas o más
    y en un tercio de las páginas por lo menos (en un acuerdo largo la tabla del CIIU se repite y
    sus líneas no son pie), con alguna palabra que no es de unidades, o una sola palabra que es
    una dirección web o un correo («www.….gov.co»)."""
    cuenta: Counter = Counter()
    web: set[tuple[str, ...]] = set()
    for texto in textos.values():
        lineas = [l.strip() for l in (texto or "").splitlines() if l.strip()]
        vistas = set()
        for l in lineas[:_BORDE] + lineas[-_BORDE:]:
            ficha = tuple(f for w in l.split() if (f := _ficha_pie(w)))
            vistas.add(ficha)
            if len(ficha) == 1 and re.search(r"www\.|@|\.(?:com|co|gov|org)\b", l, re.I):
                web.add(ficha)
        cuenta.update(vistas)
    minimo = max(3, len(textos) / 3)
    salida = set()
    for linea, n in cuenta.items():
        palabras = [w for f in linea for w in f.split() if w.isalpha()]
        if n >= minimo and linea and (
                (len(linea) >= 2 and any(len(w) >= 2 and w not in _UNIDADES for w in palabras))
                or linea in web):
            salida.add(linea)
    return salida


_CONECTOR = {"de", "del", "y", "e", "o", "u", "para", "con", "en", "a", "al", "la", "las", "el",
             "los", "por", "que", "sin", "entre", "sobre", "como"}


def _coincide(resto: tuple[str, ...], linea: tuple[str, ...]) -> bool:
    return resto[:len(linea)] == linea or (
        3 <= len(resto) < len(linea) and resto == linea[:len(resto)])


def quitar_pie(actividad: str, lineas: set[tuple[str, ...]], folio: int) -> tuple[str, bool]:
    """Quita el membrete del comienzo de la actividad (líneas enteras) y la corta donde empieza un
    pie de página pegado al final (la línea entera, o sus tres primeras palabras o más si la
    actividad se acaba antes); quita lo que queda colgando al final: rayas de relleno y el número
    de la página. Devuelve la actividad y si se cortó un pie al final."""
    toks = actividad.split()
    fichas = [(i, f) for i, t in enumerate(toks) if (f := _ficha_pie(t))]
    inicio = 0
    while inicio < len(fichas):
        resto = tuple(f for _, f in fichas[inicio:])
        linea = next((l for l in lineas if resto[:len(l)] == l and len(l) < len(resto)), None)
        if linea is None:
            break
        inicio += len(linea)
    corte = None
    for j in range(inicio + 1, len(fichas)):
        resto = tuple(f for _, f in fichas[j:])
        if any(_coincide(resto, linea) for linea in lineas):
            corte = fichas[j][0]
            break
    desde = fichas[inicio][0] if inicio < len(fichas) else len(toks)
    t = toks[desde:corte] if corte is not None else toks[desde:]
    if corte is not None:
        while t and (not _ficha_pie(t[-1]) or t[-1] == str(folio)):
            t.pop()
    return " ".join(t), corte is not None


def cortar_pie(actividad: str, lineas: set[tuple[str, ...]], folio: int) -> str:
    return quitar_pie(actividad, lineas, folio)[0]


_CONECTOR = {"de", "del", "y", "e", "o", "u", "para", "con", "en", "a", "al", "la", "las", "el",
             "los", "por", "que", "sin", "entre", "sobre", "como", "no"}


def incompleta(actividad: str) -> bool:
    """True si la actividad termina en una palabra que pide continuación («… productos de»), en
    coma o con un paréntesis sin cerrar."""
    palabras = texto_busqueda(actividad).split()
    return bool(palabras) and (palabras[-1] in _CONECTOR or actividad.rstrip().endswith(",")
                               or actividad.count("(") > actividad.count(")"))


_ENCABEZADO = {"codigo", "codigos", "ciiu", "actividad", "actividades", "economica", "economicas",
               "descripcion", "tarifa", "tarifas", "mil", "por", "clase", "grupo", "agrupacion",
               "division", "seccion", "tipo"}


def sigue_en_la_pagina_siguiente(texto: str, primer_codigo: str | None,
                                 lineas: set[tuple[str, ...]]) -> bool:
    """True si la página siguiente trae, antes de su primer código, texto en minúsculas que puede
    ser el resto de la última actividad de esta página (sin membrete, pie, títulos en mayúsculas
    ni encabezado de la tabla). Sin primer código, cualquier texto cuenta."""
    for l in (texto or "").splitlines():
        l = l.strip()
        if not l:
            continue
        palabras = l.split()
        if primer_codigo and primer_codigo in palabras:
            return False
        if tuple(f for w in palabras if (f := _ficha_pie(w))) in lineas:
            continue
        letras = re.sub(r"[^A-Za-zÁÉÍÓÚÑáéíóúñ]", "", l)
        if not letras or letras.isupper():
            continue
        if any(len(w) >= 3 and w.isalpha() and w not in _ENCABEZADO
               for w in texto_busqueda(l).split()):
            return True
    return False


# ---- comprobación de las filas ----

def comprobar(filas: list[tc.FilaCruda], textos: dict[int, str],
              tributo_de: "callable | None" = None, pies: list[str] = (),
              es_pie: "callable | None" = None,
              lineas_pie: set[tuple[str, ...]] = frozenset()) -> list[FilaTabla]:
    """Semáforo de cada fila. `tributo_de(folio, codigo)` da el tributo ajeno de la línea del
    código (None si es del ICA o no se sabe). `es_pie` (de `pie_de_pagina`): las filas sin código
    que son membretes o pies de página no salen en la tabla. `lineas_pie` (de `lineas_de_pie`):
    el membrete pegado a una actividad se quita y el pie se corta; si tras cortar el pie la
    actividad termina en «de», «y», coma…, o la página siguiente empieza con texto que puede ser
    su continuación, es amarilla (`fila_actividad_incompleta`)."""
    tarifas_por_codigo: dict[str, set[Decimal]] = {}
    for f in filas:
        if f.codigo and len(f.tarifas) == 1 and f.unidad:
            v = _por_mil(f.tarifas[0], f.unidad)
            if v is not None:
                tarifas_por_codigo.setdefault(f.codigo, set()).add(v)
    tipo = columna_de_tipo(filas)

    salida: list[FilaTabla] = []
    for i, f in enumerate(filas):
        if not f.codigo and es_pie is not None and es_pie(f.pagina, f.descripcion, f.tarifas):
            continue
        siguiente = next((g.codigo for g in filas[i + 1:] if g.pagina == f.pagina and g.codigo),
                         None)
        seg = segmento(textos.get(f.pagina) or "", f.codigo, siguiente) if f.codigo else None
        tarifas = [t for t in f.tarifas if t != tc.NO_APLICA]

        def armar(lineas: set[tuple[str, ...]]) -> tuple[str, bool]:
            cortada = False

            def limpiar(texto: str) -> str:
                nonlocal cortada
                sin_pie, cola = quitar_pie(texto, lineas, f.pagina) if lineas else (texto, False)
                cortada = cortada or cola
                return limpiar_actividad(sin_agrupacion(sin_pie, f.agrupacion, tipo), f.codigo,
                                         pies)

            actividad = limpiar(f.descripcion)
            amplia = limpiar(f.descripcion_amplia)
            if seg is not None:
                actividad = sin_encabezado(actividad, seg)
                amplia = sin_encabezado(amplia, seg)
            if seg is not None and amplia and actividad_respaldada(amplia, seg):
                actividad = amplia  # las palabras ambiguas que el texto plano pone en esta fila
            actividad = sin_titulo_final(actividad)
            if seg is not None and len(tarifas) == 1 and actividad:
                # el texto plano trae la descripción completa antes de la tarifa: si contiene
                # todas las palabras de la del lector y empieza igual, es la misma fila y se usa
                # la completa
                pre = limpiar(" ".join(antes_de_la_tarifa(seg, tarifas[0])))
                pre = sin_titulo_final(pre)
                if pre and _palabras(actividad) <= _palabras(pre) and \
                        _primera(pre.split()) == _primera(actividad.split()):
                    actividad = pre
            return actividad, cortada

        actividad, cortada = armar(lineas_pie)
        # el corte del pie rescata la fila si sin él la actividad no estaba respaldada: solo
        # entonces se comprueba que no quede incompleta (las demás siguen como antes)
        rescatada = cortada and not actividad_respaldada(armar(frozenset())[0], seg or [])
        valor = _por_mil(tarifas[0], f.unidad) if len(tarifas) == 1 and f.unidad else None
        texto_valor = _formato(valor) if valor is not None else ";".join(f.tarifas)

        def fila(motivo: str) -> FilaTabla:
            return FilaTabla(f.pagina, f.codigo, actividad, texto_valor,
                             AMARILLO if motivo else VERDE, motivo)

        if not f.codigo:
            salida.append(fila("fila_sin_codigo"))
        elif f.tarifas and not tarifas:
            salida.append(fila("fila_no_aplica"))
        elif not tarifas:
            salida.append(fila("fila_sin_tarifa"))
        elif len(tarifas) > 1:
            salida.append(fila("fila_varias_tarifas"))
        elif not f.unidad:
            salida.append(fila("fila_sin_unidad"))
        elif valor is None or not (0 <= valor <= _TAR_MAX):
            salida.append(fila("fila_tarifa_ilegible"))
        elif valor == 0:
            salida.append(fila("fila_tarifa_cero"))
        elif len(tarifas_por_codigo.get(f.codigo, ())) > 1:
            salida.append(fila("fila_codigo_repetido"))
        elif not tarifa_en_orden(textos.get(f.pagina) or "", f.codigo, siguiente, tarifas[0],
                                 f.unidad):
            salida.append(fila("fila_orden_distinto"))
        elif unidad_no_por_mil(seg or [], tarifas[0]):
            salida.append(fila("fila_unidad_no_por_mil"))
        elif not actividad:
            salida.append(fila("fila_sin_actividad"))
        elif not actividad_respaldada(actividad, seg or []):
            salida.append(fila("fila_actividad_distinta"))
        elif rescatada and (incompleta(actividad) or sigue_en_la_pagina_siguiente(
                textos.get(f.pagina + 1) or "",
                next((g.codigo for g in filas if g.pagina == f.pagina + 1 and g.codigo), None),
                lineas_pie)):
            salida.append(fila("fila_actividad_incompleta"))
        elif tributo_de is not None and (ajeno := tributo_de(f.pagina, f.codigo)):
            salida.append(fila(f"fila_otro_tributo:{ajeno}"))
        else:
            salida.append(fila(""))
    return salida


# ---- región y tabla completa ----

def _filas_utiles(filas: list[tc.FilaCruda]) -> int:
    return sum(1 for f in filas if f.codigo and len(f.tarifas) == 1)


def _tributo_de(doc_idx: vv.Documento):
    def tributo(folio: int, codigo: str) -> str | None:
        for li, l in enumerate(doc_idx.lineas):
            if l.pagina == folio and codigo in l.crudo.split():
                return doc_idx.tributo_de_linea[li]
        return None
    return tributo


_ARTICULO = re.compile(r"(?im)^\s*art[íi]culo\s+\d+")


def unidad_pagina_anterior(texto: str, texto_inicio: str = "", primer_codigo: str = "") -> str | None:
    """Unidad del encabezado de la tabla cuando el encabezado queda al pie de la página anterior a
    la primera fila (Mutatá: «Tarifa (x 1.000)»; esa página no tiene filas, si las tuviera sería
    parte de la tabla). Cuenta lo escrito después del último «Artículo N» de esa página (o toda la
    página si no tiene ninguno), solo «por mil» y sin «%» (un porcentaje puede ser de otra tabla).
    No cuenta si la página de la tabla abre un artículo antes de la primera fila: la tabla es de
    ese artículo."""
    if primer_codigo:
        pos = re.search(rf"(?m)^\s*{re.escape(primer_codigo)}\b", texto_inicio)
        if _ARTICULO.search(texto_inicio[:pos.start() if pos else len(texto_inicio)]):
            return None
    ms = list(_ARTICULO.finditer(texto))
    resto = texto[ms[-1].start():] if ms else texto
    return "por_mil" if tc._unidad_encabezado(resto) == "por_mil" and "%" not in resto else None


def tabla_verificada(pdf: Path, paginas_citadas: list[int], digitales: set[int] | None,
                     textos: dict[int, str]) -> TablaVerificada:
    """Lee la tabla de tarifas cercana a las páginas citadas y comprueba cada fila. `textos`: texto
    de todas las páginas del documento (para el tributo y la segunda lectura). `digitales` None =
    todas las páginas son digitales."""
    if not paginas_citadas:
        return TablaVerificada([], motivo="sin_paginas")
    with pymupdf.open(pdf) as doc:
        n = doc.page_count
        cache: dict[int, list[tc.FilaCruda]] = {}

        def es_digital(p: int) -> bool:
            return digitales is None or p in digitales

        def filas_de(p: int) -> list[tc.FilaCruda]:
            if p not in cache:
                cache[p] = (tc.leer_filas(doc[p - 1], p, cinco_cifras=True) if 1 <= p <= n and es_digital(p)
                            else [])
            return cache[p]

        def con_tabla(p: int) -> bool:
            return _filas_utiles(filas_de(p)) >= tc._MIN_FILAS

        orden: list[int] = []
        for p in sorted(set(paginas_citadas)):
            for q in [p, *range(p + 1, p + FOLIOS_DESPUES + 1),
                      *range(p - 1, p - FOLIOS_ANTES - 1, -1)]:
                if q not in orden:
                    orden.append(q)
        inicio = next((q for q in orden if con_tabla(q)), None)
        if inicio is None:
            return TablaVerificada([], motivo="sin_tabla")
        region = {inicio}
        for paso in (-1, 1):
            q = inicio + paso
            # la tabla sigue en las páginas contiguas con al menos una fila (una página con
            # pocas filas no corta la tabla, como en el lector del paso 3)
            while _filas_utiles(filas_de(q)) >= 1:
                region.add(q)
                q += paso
        paginas = sorted(region)
        if any(1 <= q <= n and not es_digital(q) for q in (paginas[0] - 1, paginas[-1] + 1)):
            return TablaVerificada(paginas, motivo="tabla_no_digital")
        unidad = next((u for p in paginas if (u := tc._unidad_encabezado(textos.get(p) or ""))),
                      None)
        filas = [f for p in paginas for f in tc.leer_filas(doc[p - 1], p, unidad, cinco_cifras=True)]
        if unidad is None:
            primero = next((f.codigo for f in filas if f.codigo and f.pagina == paginas[0]), "")
            unidad = unidad_pagina_anterior(textos.get(paginas[0] - 1) or "",
                                            textos.get(paginas[0]) or "", primero)
            if unidad:
                filas = [f for p in paginas for f in tc.leer_filas(doc[p - 1], p, unidad, cinco_cifras=True)]
    indice = vv.documento({k: v for k, v in textos.items()})
    return TablaVerificada(paginas, comprobar(filas, textos, _tributo_de(indice),
                                              _pies(textos, paginas), pie_de_pagina(textos),
                                              lineas_de_pie(textos)))


# ---- grupo completo ----

BLOQUE_TARIFAS = "tarifas.tarifas_actividades_economicas"
COLUMNAS = ["sha256", "archivo", "folio", "codigo", "actividad", "tarifa_por_mil", "semaforo",
            "motivo"]


def tablas_del_grupo(extracciones_csv: Path, destino: Path) -> Counter:
    """Tabla verificada de cada documento del CSV de extracción (páginas citadas del bloque de
    tarifas). Escribe `destino` y devuelve el conteo de filas por semáforo y de documentos por
    motivo sin tabla. Sin llamadas al modelo."""
    import csv

    from motor import corpus

    citadas: dict[str, set[int]] = {}
    archivos: dict[str, str] = {}
    with open(extracciones_csv, newline="", encoding="utf-8-sig") as fh:
        for f in csv.DictReader(fh):
            if f["bloque_key"] != BLOQUE_TARIFAS:
                continue
            archivos[f["sha256"]] = f.get("archivo", "")
            s = citadas.setdefault(f["sha256"], set())
            p = (f.get("pagina") or "").strip()
            if f.get("estado") == "ENCONTRADO" and re.fullmatch(r"\d+(\.0+)?", p):
                s.add(int(float(p)))
    cuenta: Counter = Counter()
    filas_csv: list[dict] = []
    for sha in sorted(citadas):
        textos = {k: v or "" for k, v in corpus.paginas_con_texto(sha).items()}
        t = tabla_verificada(corpus.ruta_pdf(sha), sorted(citadas[sha]),
                             corpus.paginas_digitales(sha), textos)
        if not t.filas:
            cuenta[f"documento_{t.motivo}"] += 1
            continue
        cuenta["documento_con_tabla"] += 1
        for f in t.filas:
            cuenta[f.semaforo] += 1
            filas_csv.append({"sha256": sha, "archivo": archivos.get(sha, ""), "folio": f.folio,
                              "codigo": f.codigo, "actividad": f.actividad,
                              "tarifa_por_mil": f.tarifa_por_mil, "semaforo": f.semaforo,
                              "motivo": f.motivo})
    with open(destino, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNAS)
        w.writeheader()
        w.writerows(filas_csv)
    return cuenta
