"""Semáforo estricto: un verde exige soporte literal de cada `si` y una cita del ICA.

Post-proceso determinista (no llama al modelo). Se aplica a un bloque que ya salió verde con
la regla base (cita literal en su folio y valores numéricos verificados) y lo baja a amarillo si:

1. **Sin soporte** (`sin_soporte:<campo>`): un campo Sí/No vale `si` y no hay texto que lo
   sostenga. Si el modelo dio una cita propia del campo (`citas_campo`) y el verificador la
   encuentra en el documento, el campo queda sostenido. Si no, el concepto del campo debe
   aparecer en la región de evidencia: el artículo que contiene la cita del bloque (desde su
   encabezado hasta el del artículo siguiente) más el folio citado y el siguiente. El concepto
   es una lista de alternativas de raíces; una alternativa se cumple si todas sus raíces
   aparecen dentro de `VENTANA_CONCEPTO` palabras ("personas naturales" sostiene «Persona
   Natural»). Los campos genéricos (otra, otros, cuál) no se juzgan: su nombre no dice qué buscar.
2. **Otro tributo** (`otro_tributo:<tributo>`): el artículo citado es de otro tributo
   (predial, estampillas, sobretasas, alumbrado, avisos y tableros sin el ICA, etc.). Decide el
   encabezado más cercano que nombre un solo tributo: el título del artículo y, hacia atrás,
   capítulos, títulos y líneas sueltas en mayúsculas que nombran un tributo. Un encabezado que
   nombra el ICA lo da por ICA; uno que enumera varios tributos sin el ICA no decide.
3. **Sin ubicación** (`sin_ubicacion`): la cita no se pudo ubicar en su folio para armar la
   región (no pasa con citas que el verificador aceptó; es una salvaguarda).

La regla congelada y su medición están en `docs/informes/semaforo-estricto.md`.
"""
from __future__ import annotations

import csv
import re
import threading
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from rapidfuzz import fuzz

from motor.catalogo import Bloque, Campo, Catalogo
from motor.normalizar import texto_busqueda
from motor.verificacion import verificar_cita

# Ventana (en palabras) en que deben aparecer juntas las raíces de una alternativa.
VENTANA_CONCEPTO = 8
# Raíz: los primeros caracteres de cada palabra larga (plural y género: "naturales" ~ "natural").
LARGO_RAIZ = 6
# Tope de la región de evidencia después de la cita, si no aparece el artículo siguiente.
MAX_CHARS_REGION = 12000
# Caracteres del título de un artículo o capítulo que se miran para el tributo.
MAX_CHARS_TITULO = 160
MIN_SCORE_UBICAR = 85.0

# Campos "otra / otros / cuál": su nombre no dice qué concepto buscar.
CAMPOS_GENERICOS = ("otra", "otros", "cual", "cual_2", "cual_3", "cuales")

_VACIAS = {
    "de", "del", "la", "las", "el", "los", "y", "e", "o", "u", "a", "al", "en", "con", "por",
    "para", "sin", "su", "sus", "que", "se", "si", "son", "mas", "un", "una", "cuando", "como",
    "entre", "art", "ley", "decreto", "valor", "expresado", "otros", "otra", "cual",
}

# Conceptos escritos a mano donde el nombre del campo no basta (sufijo de la clave del campo ->
# alternativas; cada alternativa es una lista de raíces que deben aparecer juntas).
CONCEPTOS: dict[str, list[list[str]]] = {
    # sujetos pasivos
    "persona_natural": [["persona", "natural"]],
    "persona_juridica": [["persona", "juridic"], ["sociedad"]],
    "sociedad_de_hecho": [["sociedad", "hecho"]],
    "comunidades_organizadas": [["comunidad", "organiz"]],
    "sucesiones_iliquidas": [["sucesion", "iliqui"]],
    "consorcios": [["consorc"]],
    "empresas_unipersonales": [["uniperso"]],
    "uniones_temporales": [["union", "tempora"]],
    "patrimonios_autonomos": [["patrimo", "autono"]],
    "fiducias": [["fiduc"], ["patrimo", "autono"]],
    "cuentas_de_participacion": [["cuenta", "partici"]],
    "entidades_sin_animo_de_lucro": [["animo", "lucro"], ["sin", "lucro"]],
    "propiedad_horizontal": [["propied", "horizo"]],
    "establecimientos_publicos": [["estable", "public"]],
    "empresas_industriales_y_comerciales_del_estado": [["industr", "comerci", "estado"],
                                                       ["empres", "industr", "comerci"]],
    "sociedades_de_economia_mixta": [["economi", "mixta"]],
    "unidades_administrativas_con_regimen_especial": [["unidad", "adminis", "especial"]],
    "departamento": [["departa"]],
    "nacion": [["nacion"]],
    # hecho generador
    "realizacion_directa": [["directa"], ["realic"], ["realiz"], ["ejerc"], ["desarr"]],
    "realizacion_indirecta": [["indirec"]],
    "de_forma_permanente": [["permane"]],
    "de_forma_ocasional": [["ocasion"]],
    "con_establecimiento": [["con", "estable"], ["establecimiento"]],
    "sin_establecimiento": [["sin", "estable"]],
    "a_traves_del_uso_de_las_tic": [["tic"], ["tecnolo", "informa"], ["electron"], ["digital"],
                                    ["plataform"]],
    # período gravable
    "anual": [["anual"], ["ano"], ["enero", "diciemb"], ["vigenci"], ["meses"]],
    "semestral": [["semestr"]],
    "cuatrimestral": [["cuatrim"]],
    "trimestral": [["trimest"]],
    "bimestral": [["bimest"]],
    "mensual": [["mensual"], ["mes"]],
    "condiciones_de_periodicidad_si_son_mas_de_un_periodo": [["mas", "period"], ["varios", "period"],
                                                             ["fraccion"]],
    # causación
    "fecha_de_generacion_del_primer_ingreso_gravable": [["primer", "ingreso"]],
    "faccion_del_ano_inicio_fin": [["inicio"], ["inici"], ["fraccion"], ["faccion"],
                                   ["termina"], ["cese"], ["cancel"]],
    "realizacion_del_ingreso_art_28_et": [["28", "estatut"], ["realiz", "ingreso"]],
    "generacion_de_energia_ley_56_de_1981": [["56", "1981"], ["genera", "energi"]],
    "transmision_y_conexion_de_energia": [["transmi", "energi"], ["conexi", "energi"]],
    "transporte_de_gas_combustible": [["transpo", "gas"]],
    "energia_electrica_de_empresas_no_generadoras": [["energi", "no", "genera"],
                                                      ["compra", "energi"],
                                                      ["comerci", "energi"]],
    # base gravable
    "ley_14_de_1983": [["14", "1983"]],
    "ley_1819_de_2016": [["1819"], ["28", "estatut"], ["28", "et"]],
    # base gravable especial
    "mercancias_en_consignacion": [["consign"]],
    "distribuido_de_gas_propano": [["propano"], ["gas", "licuad"], ["glp"], ["derivad", "petrol"],
                                   ["combust"]],
    "cooperativas_de_trabajo_asociado": [["coopera", "trabajo"]],
    "temporales_y_aseo_y_vigilancia": [["tempora"], ["aseo"], ["vigilan"]],
    "ips_eps_arl_y_ars": [["eps"], ["ips"], ["arl"], ["ars"], ["salud"], ["riesgo", "labora"]],
    "industriales": [["industr"]],
    "impuesto_al_consumo": [["consumo"]],
    "venta_de_medios_de_pago": [["medio", "pago"]],
    "arrendamientos": [["arrend"]],
    "intermediacion_agencias_de_publicidad_administradoras_y_corredoras_de_bienes_inmuebles_y_corredores_de_seguros":
        [["agenci", "publici"], ["corredo"], ["adminis", "inmueb"], ["intermed"]],
    "margen_bruto_de_comercializacion_de_los_combustibles_distribuidor_mayorista":
        [["margen"], ["combust"], ["derivad", "petrol"]],
    "margen_bruto_de_comercializacion_de_los_combustibles_distribuidor_minorista":
        [["margen"], ["combust"], ["derivad", "petrol"]],
    "distribucion_de_ingresos_transporte_terrestre_entre_empresa_y_propietario":
        [["transpo"], ["propiet", "vehicul"]],
    # base presunta
    "valor_expresado_uvt": [["uvt"], ["unidad", "valor", "tributa"]],
    "valor_expresado_smmlv": [["salari", "minimo"], ["smmlv"], ["smlmv"], ["smlv"]],
    # actividades no sujetas
    "actividades_de_beneficencia": [["benefic"]],
    "entidades_culturales": [["cultura"]],
    "entidades_deportivas": [["deporti"]],
    "sindicatos": [["sindica"]],
    "asociaciones_profesionales_sin_lucro": [["profesi"]],
    "asociaciones_gremiales_sin_lucro": [["gremia"]],
    "partidos_politicos": [["partido"], ["movimie", "politic"]],
    "establecimientos_educativos_publicos": [["educati"], ["educaci"]],
    "exportaciones": [["export"]],
    "produccion_primaria_agricola_ganadera_y_avicola_sin_proceso_industrial":
        [["agrico"], ["ganade"], ["avicol"], ["produc", "primar"]],
    "primera_etapa_de_transformacion_de_predios_rurales_cuando_se_trate_de_actividades_agropecuarias":
        [["primer", "etapa"], ["transfo", "agrope"], ["predio", "rural"]],
    "la_explotacion_de_canteras_y_minas_diferentes_a_las_de_sal_esmeraldas_y_metales_preciosos":
        [["canter"], ["minas"], ["esmera"]],
    "mercancia_en_transito_ley_26_de_1904": [["transit"], ["1904"]],
    "propiedad_horizontal_ley_675_de_2001_y_decreto_1060_de_2019": [["propie", "horizo"], ["675"]],
    "hospitales_vinculados_al_sistema_de_salud": [["hospit"], ["salud"]],
    "juegos_de_suerte_y_azar_ley_643_de_2001_art_49": [["suerte", "azar"], ["643"]],
    "ips_y_eps_por_los_ingresos_del_pos": [["salud"], ["pos"], ["eps"], ["ips"]],
    "registrarse_en_ica": [["regist"], ["inscri"], ["matric"]],
    "declarar_ica": [["declar"]],
}

# Tributos distintos del ICA y su patrón (sobre texto normalizado, ver `texto_busqueda`).
OTROS_TRIBUTOS: dict[str, str] = {
    "predial": r"\bpredial",
    "estampilla": r"\bestampilla",
    "retencion": r"\bretencion|\breteica|\bautorretencion",
    "sobretasa": r"\bsobretasa",
    "alumbrado": r"\balumbrado\b",
    "avisos_y_tableros": r"\bavisos y tableros\b",
    "publicidad_exterior": r"\bpublicidad exterior",
    "delineacion": r"\bdelineacion",
    "deguello": r"\bdeguello",
    "espectaculos": r"\bespectaculos publicos",
    "vehiculos": r"\bvehiculos automotores|\bcirculacion y transito",
    "valorizacion": r"\bvalorizacion",
    "plusvalia": r"\bplusvalia",
    "transporte_hidrocarburos": r"\btransporte de hidrocarburos|\boleoductos|\bgasoductos",
    "telefonia": r"\btelefonia urbana",
    "rifas": r"\brifas\b",
    "contribucion": r"\bcontribucion (especial|de valorizacion|parafiscal)",
    "tasa": r"\btasa (pro|de|por)\b",
}
_ICA = r"\bindustria (y |e )?comercio\b|\bica\b"

_ENC_ARTICULO = re.compile(
    r"^\s*(?:ART[IÍ]CULO|Art[ií]culo|ART\.|Art\.)\s*(?:\d+|[A-ZÁÉÍÓÚÑ]{3,}|[Úú]nico)"
    r"\s*[º°o]?\s*[.\-–—:)]")
_ORDINAL = r"(?:PRIMER|SEGUND|TERCER|CUART|QUINT|SEXT|S[EÉ]PTIM|OCTAV|NOVEN|D[EÉ]CIM|[UÚ]NIC)[A-ZÁÉÍÓÚÑ]*"
_ENC_SUPERIOR = re.compile(
    r"^\s*(CAP[IÍ]TULO|Cap[ií]tulo|T[IÍ]TULO|LIBRO|PARTE|SECCI[OÓ]N)\s+"
    rf"(?:[IVXLC]+|\d+|{_ORDINAL}|[Úú]nico)\b(?![^\W\d_]*[a-záéíóúñ])")


# Encabezados (capítulo, título o línea de tributo) que se miran hacia atrás desde el artículo.
MAX_ENCABEZADOS = 12
_TRIBUTO_EN_LINEA = re.compile(r"\b(impuesto|sobretasa|estampilla|tasa|contribucion)")


def _nombra_tributo(norm: str) -> bool:
    return bool(re.search(_ICA, norm) or any(re.search(p, norm) for p in OTROS_TRIBUTOS.values()))


def _es_encabezado_tributo(l: "Linea") -> bool:
    """Línea suelta en mayúsculas que nombra un tributo ("2. IMPUESTO DE INDUSTRIA Y COMERCIO").

    Muchos estatutos titulan las secciones de cada tributo así, sin la palabra CAPÍTULO."""
    crudo = l.crudo.strip()
    letras = re.sub(r"[^A-Za-zÁÉÍÓÚÑáéíóúñ]", "", crudo)
    if not (8 <= len(crudo) <= 120) or len(letras) < 6 or any(c.islower() for c in letras):
        return False
    if _ENC_ARTICULO.match(crudo):
        return False
    return bool(_TRIBUTO_EN_LINEA.search(l.norm)) and _nombra_tributo(l.norm)


@dataclass
class Linea:
    pagina: int
    crudo: str
    norm: str


@dataclass
class Contexto:
    """Dónde cayó la cita: región del artículo y títulos de artículo / capítulo / título."""
    region: str  # normalizada: el artículo que contiene la cita
    titulo_articulo: str
    titulos_superiores: list[str] = field(default_factory=list)  # capítulo, título... (cercano primero)
    folio: str = ""  # normalizado: folio de la cita y el siguiente
    ventana: str = ""  # normalizado: folios de la cita -1 a +2


_CACHE = threading.local()  # el último documento visto por hilo (las corridas son concurrentes)


def _lineas(paginas: dict[int, str | None]) -> list[Linea]:
    previo = getattr(_CACHE, "lineas", None)
    if previo is not None and previo[0] is paginas:
        return previo[1]
    salida = _lineas_sin_cache(paginas)
    _CACHE.lineas = (paginas, salida)
    return salida


def _lineas_sin_cache(paginas: dict[int, str | None]) -> list[Linea]:
    salida = []
    for n in sorted(paginas):
        # NFC: algunos PDF traen la tilde como carácter combinante ("CAPÍTULO")
        for crudo in unicodedata.normalize("NFC", paginas[n] or "").splitlines():
            norm = texto_busqueda(crudo)
            if norm:
                salida.append(Linea(n, crudo, norm))
    return salida


def _titulo_articulo(lineas: list[Linea], i: int) -> str:
    """Título del artículo que empieza en la línea i: el tramo en mayúsculas tras el número
    o, si no lo hay, hasta el primer punto."""
    texto = " ".join(l.crudo.strip() for l in lineas[i:i + 3])
    m = _ENC_ARTICULO.match(texto)
    resto = texto[m.end():] if m else texto
    resto = resto[:MAX_CHARS_TITULO * 2]
    mayus = re.match(r"[^a-záéíóúñ]*", resto).group(0)
    # la mayúscula inicial de la primera palabra del cuerpo ("E" de "El") no es del título
    mayus = re.sub(r"\s+[A-ZÁÉÍÓÚÑ]$", "", mayus.rstrip())
    if len(texto_busqueda(mayus)) >= 4:
        return texto_busqueda(mayus)[:MAX_CHARS_TITULO]
    return texto_busqueda(resto.split(". ")[0])[:MAX_CHARS_TITULO]


def _titulo_superior(lineas: list[Linea], i: int) -> str:
    partes = []
    for l in lineas[i:i + 3]:
        if partes and _ENC_ARTICULO.match(l.crudo):
            break
        partes.append(l.norm)
    return " ".join(partes)[:MAX_CHARS_TITULO]


def ubicar(cita: str, pagina: int, paginas: dict[int, str | None]) -> Contexto | None:
    """Contexto de la cita en el documento, o None si no se la ubica en su folio."""
    lineas = _lineas(paginas)
    idx = [i for i, l in enumerate(lineas) if l.pagina in (pagina, pagina + 1)]
    if not idx:
        return None
    ini, fin = idx[0], idx[-1] + 1
    # texto plano del folio y el siguiente, con el desplazamiento de cada línea
    offs, partes, pos = [], [], 0
    for l in lineas[ini:fin]:
        offs.append(pos)
        partes.append(l.norm)
        pos += len(l.norm) + 1
    plano = " ".join(partes)
    cita_n = texto_busqueda(cita or "")[:400]
    if not cita_n:
        return None
    al = fuzz.partial_ratio_alignment(cita_n, plano)
    if al is None or al.score < MIN_SCORE_UBICAR:
        return None
    li = ini + max(k for k, o in enumerate(offs) if o <= al.dest_start)
    lf = ini + max(k for k, o in enumerate(offs) if o <= max(al.dest_end - 1, 0))
    # encabezado del artículo: hacia atrás desde la línea de la cita
    art = next((j for j in range(li, -1, -1) if _ENC_ARTICULO.match(lineas[j].crudo)), None)
    # fin de la región: el próximo encabezado de artículo después de la cita
    sig = next((j for j in range(lf + 1, len(lineas)) if _ENC_ARTICULO.match(lineas[j].crudo)
                or _ENC_SUPERIOR.match(lineas[j].crudo)), len(lineas))
    desde = art if art is not None else li
    region = " ".join(l.norm for l in lineas[desde:sig])
    if len(region) > MAX_CHARS_REGION:
        corte = " ".join(l.norm for l in lineas[desde:lf + 1])
        region = region[:max(MAX_CHARS_REGION, len(corte))]
    titulo = _titulo_articulo(lineas, art) if art is not None else ""
    superiores: list[str] = []
    for j in range(desde - 1, -1, -1):
        if len(superiores) >= MAX_ENCABEZADOS:
            break
        if _ENC_SUPERIOR.match(lineas[j].crudo):
            superiores.append(_titulo_superior(lineas, j))
        elif _es_encabezado_tributo(lineas[j]):
            superiores.append(lineas[j].norm)
    vecinas = [i for i, l in enumerate(lineas) if pagina - 1 <= l.pagina <= pagina + 2]
    folio = " ".join(l.norm for l in lineas[ini:fin])
    ventana = " ".join(lineas[i].norm for i in vecinas)
    return Contexto(region, titulo, superiores, folio, ventana)


def _raiz(palabra: str) -> str:
    return palabra[:LARGO_RAIZ] if len(palabra) > LARGO_RAIZ else palabra


def conceptos(campo: Campo) -> list[list[str]] | None:
    """Alternativas de raíces del campo; None si el campo es genérico (no verificable)."""
    sufijo = campo.key.rsplit(".", 1)[-1]
    if sufijo in CAMPOS_GENERICOS:
        return None
    if sufijo in CONCEPTOS:
        return CONCEPTOS[sufijo]
    palabras = [p for p in texto_busqueda(campo.nombre).split() if p not in _VACIAS]
    return [[_raiz(p) for p in palabras]] if palabras else None


def concepto_presente(alternativas: list[list[str]], region: str,
                      ventana: int = VENTANA_CONCEPTO) -> bool:
    """True si alguna alternativa tiene todas sus raíces dentro de `ventana` palabras."""
    palabras = region.split()
    for alt in alternativas:
        pos = [[i for i, p in enumerate(palabras) if p.startswith(r)] for r in alt]
        if not all(pos):
            continue
        if len(alt) == 1:
            return True
        for i in pos[0]:
            if all(any(abs(j - i) <= ventana for j in ps) for ps in pos[1:]):
                return True
    return False


def tributo_ajeno(ctx: Contexto, cita: str = "") -> str | None:
    """Nombre del otro tributo si el artículo citado no es del ICA; None si lo es o no se sabe.

    Decide el encabezado más cercano que nombre un solo tributo: título del artículo y luego,
    hacia atrás, capítulos, títulos y líneas sueltas en mayúsculas que nombran un tributo. Si
    ese encabezado nombra el ICA, es del ICA. Un encabezado que enumera varios tributos sin el
    ICA es general y no decide."""
    for texto in [ctx.titulo_articulo, *ctx.titulos_superiores]:
        otros = [k for k, pat in OTROS_TRIBUTOS.items() if re.search(pat, texto)]
        if re.search(_ICA, texto):
            return None
        if len(otros) == 1:
            return otros[0]
        # dos o más tributos sin el ICA ("impuestos, tasas, sobretasas y estampillas"): es un
        # encabezado general, no decide
    return None


def motivos_bloque(bloque: Bloque, valores: dict[str, str | None], cita: str | None,
                   pagina: int | None, paginas: dict[int, str | None],
                   citas_campo: dict[str, str] | None = None,
                   genericos_sin_soporte: bool = False, alcance: str = "folio",
                   reglas: tuple[str, ...] = ("soporte", "tributo")) -> list[str]:
    """Motivos por los que un bloque verde no puede seguir verde (lista vacía = sigue verde).

    `alcance`, `genericos_sin_soporte` y `reglas` existen para medir variantes; los valores
    por defecto son la regla congelada."""
    if pagina is None or not cita:
        return ["sin_ubicacion"]
    ctx = ubicar(cita, pagina, paginas)
    if ctx is None:
        return ["sin_ubicacion"]
    motivos = []
    ajeno = tributo_ajeno(ctx, cita) if "tributo" in reglas else None
    if ajeno:
        motivos.append(f"otro_tributo:{ajeno}")
    region = {"articulo": ctx.region, "folio": ctx.region + " " + ctx.folio,
              "ventana": ctx.region + " " + ctx.ventana}[alcance]
    for c in bloque.campos if "soporte" in reglas else []:
        if c.tipo != "si_no" or valores.get(c.key) != "si":
            continue
        propia = (citas_campo or {}).get(c.key)
        if propia and verificar_cita(propia, str(pagina), paginas).pagina_encontrada is not None:
            continue
        alts = conceptos(c)
        if alts is None:
            if genericos_sin_soporte:
                motivos.append(f"sin_soporte:{c.key.rsplit('.', 1)[-1]}")
            continue
        if not concepto_presente(alts, region):
            motivos.append(f"sin_soporte:{c.key.rsplit('.', 1)[-1]}")
    return motivos


# ---- recálculo sobre CSV de extracción existentes ----

def recalcular_csv(ruta: Path, cat: Catalogo,
                   paginas_de: Callable[[str], dict[int, str | None]]) -> dict[str, int]:
    """Reescribe `semaforo` del CSV con la regla estricta; idempotente.

    Guarda el color de la regla base en `semaforo_base` (la primera vez es el `semaforo`
    vigente) y los motivos en `motivo_semaforo`. Devuelve cuentas por color resultante."""
    with open(ruta, newline="", encoding="utf-8-sig") as fh:
        lector = csv.DictReader(fh)
        columnas = list(lector.fieldnames or [])
        filas = list(lector)
    for col in ("semaforo_base", "motivo_semaforo"):
        if col not in columnas:
            columnas.append(col)
    bloques = {b.key: b for b in cat.bloques}
    por_bloque: dict[tuple[str, str], list[dict]] = {}
    for f in filas:
        por_bloque.setdefault((f["sha256"], f["bloque_key"]), []).append(f)
    cuentas: dict[str, int] = {}
    cache_sha: tuple[str, dict[int, str | None]] | None = None
    for (sha, bkey), fs in sorted(por_bloque.items()):
        base = fs[0].get("semaforo_base") or fs[0]["semaforo"]
        motivos: list[str] = []
        if base == "verde" and bkey in bloques:
            if cache_sha is None or cache_sha[0] != sha:
                cache_sha = (sha, paginas_de(sha))
            enc = fs[0].get("pagina_encontrada") or ""
            pag = int(float(enc)) if enc.strip() else None
            valores = {f["campo_key"]: (f["valor"] or None) for f in fs}
            motivos = motivos_bloque(bloques[bkey], valores, fs[0]["cita"], pag, cache_sha[1])
        nuevo = "amarillo" if motivos else base
        for f in fs:
            f["semaforo_base"] = base
            f["semaforo"] = nuevo
            f["motivo_semaforo"] = ";".join(motivos)
        cuentas[nuevo] = cuentas.get(nuevo, 0) + 1
    with open(ruta, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=columnas)
        w.writeheader()
        w.writerows(filas)
    return cuentas
