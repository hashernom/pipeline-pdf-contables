"""Semáforo por valor: verde solo si un programa comprobó el valor contra el PDF.

Determinista, sin segundo modelo. La unidad de decisión es el valor de un campo, no el bloque.
Un valor es verde solo si pasa todas las comprobaciones que le tocan:

a. **Cita**: su cita (propia o, en extracciones viejas, la del bloque) aparece literal en su
   folio (`verificar_cita` con estado `pasa`, sin repartirse entre dos folios).
b. **ICA**: el artículo de la cita no es de otro tributo (`semaforo_estricto.tributo_ajeno`) y
   el encabezado que decide nombra el ICA (`nombra_ica`).
c. **Números**: el número aparece en la cita (sin rangos, referencias normativas ni fechas).
   Un número vacío, 0 o `no_aplica` no se comprueba: amarillo. **Tarifas: nunca verdes**
   (`tarifa_sin_recalculo`) hasta que el mínimo y el máximo se recalculen desde la tabla.
   Con `TARIFAS_VERDES`, una tarifa por sección es verde si una tabla CIIU válida
   (`tarifas_ciiu`, todo o nada por documento) da el mismo mínimo o máximo que el modelo.
   **Números fuera de tarifas: tampoco verdes por ahora** (`numero_sin_medir`, decisión del
   2026-12-02): en la medición del holdout `nuevos` hubo un solo número, así que su 100 % no
   está demostrado. La comprobación (c) se sigue haciendo y queda en los motivos; vuelven a
   verde con `NUMEROS_VERDES = True` solo después de una medición propia.
d. **`si`**: el concepto del campo (raíces escritas a mano, `semaforo_estricto.CONCEPTOS`)
   aparece en la cita o en el artículo citado, y no solo en una frase que lo niega (R11).
e. **`no`**: el concepto no aparece en NINGÚN artículo del ICA del documento (R02). Si aparece
   en alguno, el valor es amarillo (posible `si` omitido). La búsqueda de ausencia es más
   permisiva que la de presencia (ventana de palabras más ancha y sinónimos extra en
   `CONCEPTOS_AUSENCIA`): un error aquí pinta de verde un `no` errado, así que ante la duda
   el concepto «aparece».

Campos genéricos Sí/No (otra, otros): nunca verdes (R08 es un juicio). Texto libre (cuál):
verde solo con cita PROPIA verificada, del ICA, que contenga todas sus palabras.
Un `si` no es verde en los campos de `CAMPOS_SI_CON_CRITERIO`.

La regla, la línea de base y los riesgos están en `docs/informes/verde-verificado.md`.
"""
from __future__ import annotations

import csv
import re
from bisect import bisect_left
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path

from motor.catalogo import Bloque, Campo, Catalogo
from motor.normalizar import texto_busqueda, valor_canonico
from motor.semaforo_estricto import (CAMPOS_GENERICOS, Contexto, _ENC_ARTICULO, _ENC_SUPERIOR,
                                     MAX_ENCABEZADOS, _es_encabezado_tributo, _lineas,
                                     _titulo_articulo, _titulo_superior, conceptos,
                                     tributo_ajeno, ubicar)
from motor.tarifas_ciiu import SECCION_CAMPO, Tabla
from motor.verificacion import ResultadoCita, verificar_cita

VERDE, AMARILLO, SIN_EXTRACCION = "verde", "amarillo", "sin_extraccion"
TODO_VERDE, PARCIAL = "todo_verde", "parcial"
# Ventana (palabras) de la búsqueda de ausencia en todo el documento: más ancha que la de
# presencia, para que un `no` solo sea verde si el concepto de verdad no está.
VENTANA_AUSENCIA = 20
# Palabras antes del concepto en que una negación lo anula ("no son sujetos pasivos los ...").
VENTANA_NEGACION = 6
_NEGACIONES = {"no", "ni", "excepto", "salvo", "exceptuan", "exceptua", "exceptuados",
               "exceptuadas", "excluyen", "excluidos", "excluidas", "exclusion", "tampoco"}
# Hojas cuyo tema ya es una negación ("no se gravan las siguientes actividades"): ahí la
# negación no anula el concepto.
HOJAS_SIN_NEGACION = ("Actividades No Sujetas",)
# b estricto: el encabezado que decide (título del artículo, capítulo...) debe NOMBRAR el ICA; no
# basta con que no sea de otro tributo (un artículo general de sujetos pasivos de todo el
# estatuto no es evidencia del ICA). Medido en ajuste: -2 verdes errados, -0,8 pp de cobertura.
EXIGIR_ICA_POSITIVO = True

# Concepto de la presencia de cada bloque (sufijo de la clave del bloque -> alternativas).
CONCEPTOS_PRESENCIA: dict[str, list[list[str]]] = {
    "sujeto_activo": [["sujeto", "activo"]],
    "sujeto_pasivos": [["sujeto", "pasivo"], ["contrib"]],
    "hecho_generador": [["hecho", "genera"], ["hecho", "imponi"]],
    "hecho_imponible": [["hecho", "imponi"], ["materia", "imponi"]],
    "periodo_gravable": [["period"]],
    "causacion_del_ingreso_para_el_ica": [["causac"], ["causa"]],
    "causacion_de_los_servicios_publicos_domiciliarios_para_el_ica":
        [["servic", "public", "domici"]],
    "base_gravable": [["base", "gravab"]],
    "base_gravable_especial": [["base", "gravab"]],
    "base_presunta_minima": [["presun"], ["base", "minima"], ["impues", "minimo"]],
    "evidencia_de_la_disminucion_de_la_base_gravable": [["soport"], ["prueba"], ["deducc"],
                                                        ["conserv"]],
    "actividades_ocasionales": [["ocasion"]],
    "anticipo": [["anticip"]],
    "actividades_no_sujetas": [["no", "sujeta"], ["no", "grava"], ["no", "causan"]],
    "tarifas_actividades_economicas": [["tarifa"]],
    "tarifas_de_ica_e_commerce": [["electro"], ["digita"], ["plataf"], ["virtua"]],
}

# Conceptos de presencia más estrictos que los del semáforo estricto (que quedan congelados):
# para que un `si` sea verde el texto debe nombrar el elemento, no algo vecino. Una raíz que
# termina en "$" exige la palabra exacta ("nacion$" no acepta "nacional"). Calibrado con los
# verdes errados del grupo de ajuste (ver el informe).
CONCEPTOS_VERDE: dict[str, list[list[str]]] = {
    # causación de servicios públicos (paso 7b): la palabra que decide cada regla, no solo
    # «energía» o «gas» (el criterio pide la subestación, la puerta de ciudad, la Ley 56)
    "generacion_de_energia_ley_56_de_1981": [["56", "1981"]],
    "transmision_y_conexion_de_energia": [["subestaci"]],
    "transporte_de_gas_combustible": [["puerta"]],
    # "industrial" suelto también es la Clasificación Industrial Internacional Uniforme (CIIU)
    "industriales": [["industriales$"], ["sede", "fabril"]],
    "empresas_industriales_y_comerciales_del_estado": [["industrial", "comercial", "estado"],
                                                       ["eice$"]],
    "persona_juridica": [["juridic"]],
    "departamento": [["departamentos$"], ["departamento$", "nacion$"]],
    "nacion": [["nacion$"]],
    "fiducias": [["fiduc"]],
    "realizacion_directa": [["directa"], ["si$", "mism"]],
    "con_establecimiento": [["con$", "estable"]],
    "anual": [["anual"], ["enero", "diciemb"]],
    "mensual": [["mensual"]],
    "faccion_del_ano_inicio_fin": [["inici"], ["fraccion"], ["faccion"]],
    "energia_electrica_de_empresas_no_generadoras": [["energi", "no$", "genera"],
                                                      ["empres", "no$", "genera"]],
    "ley_1819_de_2016": [["1819$"]],
    "distribuido_de_gas_propano": [["propano"], ["gas$", "licuad"], ["glp$"]],
    "temporales_y_aseo_y_vigilancia": [["servic", "tempora"], ["empres", "tempora"], ["aseo$"],
                                       ["vigilan"]],
    "ips_eps_arl_y_ars": [["eps$"], ["ips$"], ["arl$"], ["ars$"], ["promot", "salud"],
                          ["prestad", "salud"], ["riesgo", "labora"]],
    "margen_bruto_de_comercializacion_de_los_combustibles_distribuidor_mayorista":
        [["mayorist"]],
    "margen_bruto_de_comercializacion_de_los_combustibles_distribuidor_minorista":
        [["minorist"]],
    "distribucion_de_ingresos_transporte_terrestre_entre_empresa_y_propietario":
        [["transpo", "terrest"], ["propiet", "vehicul"], ["transpo", "propiet"]],
    # el criterio pide «sin ánimo de lucro»: sin esa frase el `si` no se sostiene
    "asociaciones_profesionales_sin_lucro": [["asocia", "profesi", "lucro"],
                                             ["colegi", "profesi", "lucro"]],
    "asociaciones_gremiales_sin_lucro": [["gremia", "lucro"]],
    # los intermediarios que nombra el campo, no la intermediación en general
    "intermediacion_agencias_de_publicidad_administradoras_y_corredoras_de_bienes_inmuebles_y_corredores_de_seguros":
        [["agenci", "publici"], ["corredo"], ["adminis", "inmueb"]],
    "establecimientos_educativos_publicos": [["educa", "public"], ["educa", "oficial"],
                                             ["educa", "estado"]],
    "mercancia_en_transito_ley_26_de_1904": [["mercanc", "transit"], ["1904$"]],
    "hospitales_vinculados_al_sistema_de_salud": [["hospit"]],
    "ips_y_eps_por_los_ingresos_del_pos": [["pos$"], ["eps$"], ["ips$"],
                                           ["plan", "obligat", "salud"]],
}

# Sinónimos extra solo para la búsqueda de ausencia (amplían, nunca restringen): un `no` es
# verde solo si tampoco aparece ninguna de estas formas.
CONCEPTOS_AUSENCIA: dict[str, list[list[str]]] = {
    # v7: un período menor (declaración bimestral, aunque sea voluntaria) puede hacer compuesto
    # el período (R17); salió del único verde errado de la medición de la v6 en prueba (D006)
    "condiciones_de_periodicidad_si_son_mas_de_un_periodo": [["bimest"], ["trimest"],
                                                              ["cuatrimest"], ["semest"]],
    "persona_natural": [["natural"]],
    "persona_juridica": [["juridic"]],
    "sociedad_de_hecho": [["hecho", "socied"]],
    "comunidades_organizadas": [["comunid"]],
    "sucesiones_iliquidas": [["sucesi"]],
    "uniones_temporales": [["tempora"]],
    "patrimonios_autonomos": [["patrim"], ["fidei"]],
    "fiducias": [["fiduc"], ["fidei"]],
    "cuentas_de_participacion": [["partici"]],
    "entidades_sin_animo_de_lucro": [["lucro"], ["coopera"], ["fundaci"], ["corpora"]],
    "establecimientos_publicos": [["estable", "public"], ["entida", "public"]],
    "empresas_industriales_y_comerciales_del_estado": [["estado"], ["eice"]],
    "sociedades_de_economia_mixta": [["mixta"]],
    "unidades_administrativas_con_regimen_especial": [["regime", "especi"],
                                                      ["unidad", "adminis"]],
    "departamento": [["departa"]],
    "nacion": [["nacion"]],
    "realizacion_indirecta": [["indirec"], ["terce"], ["interpu"]],
    "de_forma_permanente": [["permane"], ["habitual"], ["continu"]],
    "de_forma_ocasional": [["ocasion"], ["transit"], ["tempora"], ["esporad"]],
    "sin_establecimiento": [["sin", "estable"], ["sin", "sede"], ["ambulan"]],
    "fecha_de_generacion_del_primer_ingreso_gravable": [["primer"], ["ingreso", "gravab"]],
    "realizacion_del_ingreso_art_28_et": [["28"], ["realiz"]],
    "ley_14_de_1983": [["14"], ["1333"], ["1983"]],
    "ley_1819_de_2016": [["1819"], ["28"], ["2016"]],
    "valor_expresado_uvt": [["uvt"], ["unidad", "valor"]],
    "valor_expresado_smmlv": [["salari"], ["sml"], ["smm"]],
    "asociaciones_profesionales_sin_lucro": [["profesi"], ["asocia"]],
    "asociaciones_gremiales_sin_lucro": [["gremia"], ["asocia"]],
    "establecimientos_educativos_publicos": [["educa"], ["ensena"], ["escuel"], ["colegi"]],
    "hospitales_vinculados_al_sistema_de_salud": [["hospit"], ["salud"], ["clinic"]],
    "ips_y_eps_por_los_ingresos_del_pos": [["salud"], ["pos"], ["eps"], ["ips"], ["sgsss"]],
    "registrarse_en_ica": [["regist"], ["inscri"], ["matric"]],
    "declarar_ica": [["declar"]],
}


# ---- índice del documento (una vez por documento y por hilo) ----

@dataclass
class Documento:
    paginas: dict[int, str | None]
    palabras: list[str] = field(default_factory=list)
    linea_de_palabra: list[int] = field(default_factory=list)
    lineas: list = field(default_factory=list)
    tributo_de_linea: list[str | None] = field(default_factory=list)
    titulo_de_linea: list[str] = field(default_factory=list)
    _citas: dict = field(default_factory=dict)
    _contextos: dict = field(default_factory=dict)
    _raices: dict = field(default_factory=dict)

    def posiciones(self, raiz: str) -> list[int]:
        if raiz not in self._raices:
            self._raices[raiz] = [i for i, p in enumerate(self.palabras) if _coincide(p, raiz)]
        return self._raices[raiz]

    def verificar(self, cita: str, pagina: str) -> ResultadoCita:
        k = (cita, pagina)
        if k not in self._citas:
            self._citas[k] = verificar_cita(cita, pagina, self.paginas)
        return self._citas[k]

    def ubicar(self, cita: str, pagina: int) -> Contexto | None:
        k = (cita, pagina)
        if k not in self._contextos:
            self._contextos[k] = ubicar(cita, pagina, self.paginas)
        return self._contextos[k]


def _titulos_por_linea(lineas: list) -> list[str]:
    """Título (normalizado) del artículo al que pertenece cada línea; "" antes del primero."""
    salida, actual = [], ""
    for i, l in enumerate(lineas):
        if _ENC_ARTICULO.match(l.crudo):
            actual = _titulo_articulo(lineas, i)
        salida.append(actual)
    return salida


def _tributos_por_linea(lineas: list) -> list[str | None]:
    """Tributo ajeno (o None = ICA o sin saber) del artículo al que pertenece cada línea.

    Misma decisión que `tributo_ajeno` sobre `ubicar`: título del artículo y, hacia atrás,
    hasta `MAX_ENCABEZADOS` capítulos, títulos o líneas en mayúsculas que nombran un tributo."""
    salida: list[str | None] = []
    encabezados: list[str] = []
    actual: str | None = None
    for i, l in enumerate(lineas):
        if _ENC_ARTICULO.match(l.crudo):
            ctx = Contexto("", _titulo_articulo(lineas, i),
                           list(reversed(encabezados[-MAX_ENCABEZADOS:])))
            actual = tributo_ajeno(ctx)
        elif _ENC_SUPERIOR.match(l.crudo) or _es_encabezado_tributo(l):
            texto = (_titulo_superior(lineas, i) if _ENC_SUPERIOR.match(l.crudo) else l.norm)
            encabezados.append(texto)
            # texto suelto antes del primer artículo de la sección: decide el encabezado
            actual = tributo_ajeno(Contexto("", "", list(reversed(encabezados[-MAX_ENCABEZADOS:]))))
        salida.append(actual)
    return salida


_CACHE = threading.local()


def documento(paginas: dict[int, str | None]) -> Documento:
    previo = getattr(_CACHE, "doc", None)
    if previo is not None and previo.paginas is paginas:
        return previo
    lineas = _lineas(paginas)
    doc = Documento(paginas, lineas=lineas)
    for p, i in _tokens_con_origen([(l.norm, i) for i, l in enumerate(lineas)]):
        doc.palabras.append(p)
        doc.linea_de_palabra.append(i)
    doc.tributo_de_linea = _tributos_por_linea(lineas)
    doc.titulo_de_linea = _titulos_por_linea(lineas)
    _CACHE.doc = doc
    return doc


# ---- conceptos ----

def _sufijo(key: str) -> str:
    return key.rsplit(".", 1)[-1]


def es_generico(campo: Campo | None) -> bool:
    return campo is not None and (_sufijo(campo.key) in CAMPOS_GENERICOS
                                  or campo.tipo == "texto_libre")


def concepto_de(campo: Campo | None, bloque: Bloque) -> list[list[str]] | None:
    """Concepto que debe aparecer para que un `si` sea verde (estricto)."""
    if campo is None:
        return CONCEPTOS_PRESENCIA.get(_sufijo(bloque.key))
    return CONCEPTOS_VERDE.get(_sufijo(campo.key)) or conceptos(campo)


def concepto_ausencia(campo: Campo) -> list[list[str]]:
    """Concepto amplio para la búsqueda de ausencia de un `no`: la unión del estricto, el del
    semáforo estricto y los sinónimos de `CONCEPTOS_AUSENCIA` (más formas = más amarillo)."""
    alts: list[list[str]] = []
    for fuente in (CONCEPTOS_VERDE.get(_sufijo(campo.key)), conceptos(campo),
                   CONCEPTOS_AUSENCIA.get(_sufijo(campo.key))):
        alts += [a for a in (fuente or []) if a not in alts]
    return alts


def _coincide(palabra: str, raiz: str) -> bool:
    return palabra == raiz[:-1] if raiz.endswith("$") else palabra.startswith(raiz)


_ICA_FRASE = {("industria", "y", "comercio"), ("industria", "e", "comercio")}


def tokens(texto_norm: str) -> list[str]:
    """Palabras de un texto normalizado con «industria y comercio» colapsado en «ica»: el
    nombre del impuesto no sostiene «industriales» ni «comercio»."""
    return [p for p, _ in _tokens_con_origen([(texto_norm, 0)])]


def _tokens_con_origen(partes: list[tuple[str, int]]) -> list[tuple[str, int]]:
    planas = [(p, o) for t, o in partes for p in t.split()]
    salida: list[tuple[str, int]] = []
    i = 0
    while i < len(planas):
        if tuple(p for p, _ in planas[i:i + 3]) in _ICA_FRASE:
            salida.append(("ica", planas[i][1]))
            i += 3
        else:
            salida.append(planas[i])
            i += 1
    return salida


def apariciones(alternativas: list[list[str]], palabras: list[str], ventana: int,
                posiciones: Callable[[str], list[int]] | None = None) -> list[int]:
    """Posiciones (de la primera raíz) donde alguna alternativa tiene todas sus raíces cerca."""
    salida: set[int] = set()
    for alt in alternativas:
        pos = [posiciones(r) if posiciones else
               [i for i, p in enumerate(palabras) if _coincide(p, r)] for r in alt]
        if not all(pos):
            continue
        for i in pos[0]:
            if all(_cerca(ps, i, ventana) for ps in pos[1:]):
                salida.add(i)
    return sorted(salida)


def _cerca(ordenadas: list[int], i: int, ventana: int) -> bool:
    k = bisect_left(ordenadas, i - ventana)
    return k < len(ordenadas) and ordenadas[k] <= i + ventana


def _negada(palabras: list[str], i: int) -> bool:
    return bool(_NEGACIONES.intersection(palabras[max(0, i - VENTANA_NEGACION):i]))


def concepto_afirmado(alternativas: list[list[str]], texto: str, negacion: bool) -> str:
    """"si" si el concepto aparece sin negación cerca; "negado" si solo aparece negado;
    "no" si no aparece."""
    palabras = tokens(texto)
    pos = apariciones(alternativas, palabras, 8)
    if not pos:
        return "no"
    if not negacion or any(not _negada(palabras, i) for i in pos):
        return "si"
    return "negado"


# Variantes de la búsqueda de ausencia medidas en ajuste (ver el informe):
# - NEGACION_EN_AUSENCIA: no cuenta una aparición negada ("no son sujetos pasivos los ...").
# - EXCLUSION_EN_AUSENCIA: no cuenta una aparición dentro de un artículo cuyo título es de
#   exclusión (no sujetas, exclusiones, prohibiciones, exenciones).
# Ninguna aplica en Actividades No Sujetas, donde la negación es el tema.
NEGACION_EN_AUSENCIA = False
EXCLUSION_EN_AUSENCIA = False
_TITULO_EXCLUSION = re.compile(r"\bno sujet|\bexclu|\bprohib|\bexen|\bno gravad|\bno causan")

# Hito 2, paso 4 (diseño docs/superpowers/specs/2026-12-03-pasos-2-y-4-design.md): una aparición
# del concepto en un artículo de trámite (notificaciones, sanciones, cobro, plazos, retención...)
# no cuenta para la búsqueda de ausencia: esos artículos no regulan ningún elemento del ICA.
# Lista cerrada; no se amplía sin medir en ajuste. Simulación en ajuste: 49 verdes nuevos, 33
# correctos según el oro, 0 distintos, 16 sin oro comparable. Encendido en la v4 (calibración uno por uno en ajuste: 40
# verdes nuevos, 0 errados). Incluir los artículos de OTROS temas del ICA dio 2 verdes errados: descartado.
TRAMITE_EN_AUSENCIA = True
_TITULO_TRAMITE = re.compile(
    r"notific|sancion|recurso|cobro|embargo|remate|devoluc|compensac|prescrip|fiscaliz|"
    r"investigac|requerimiento|"
    r"liquidacion (oficial|de revision|de aforo|provisional|de correccion)|aforo|firmeza|"
    r"correccion|declaraci|plazo|facilidades|titulos? ejecutiv|solidari|subsidiari|"
    r"prelacion|intereses|certificad|presuncion de veracidad|competencia|inspeccion|contabilidad|"
    r"informacion|vigencia|derogatori|apoderad|representacion|direccion para|ejecutoria|"
    r"revocatoria|transito de legislacion|computo de los terminos|^termino|terminos para|"
    r"confesi|indivisibilidad|visitas|citacion|formulario|escritos|error aritmetico|"
    r"contencioso|inembargab|cancelacion de las obligac|actualizacion del valor|"
    r"cruce de cuentas|desestimacion|garantia de la reserva|reserva de|"
    r"actos administrativ|administracion y control|\bmora\b|moratori|extemporane|"
    r"acuerdos? de pago|"
    r"clausura|retenc|retened|retenido")
# Un título que nombra un elemento del ICA nunca es de trámite, aunque tenga una palabra de
# trámite («periodo de declaración y pago», «pago anticipado», «sucesiones ilíquidas»): puede
# regular el elemento.
_TITULO_ELEMENTO = re.compile(
    r"periodo|base gravable|bases gravables|base impositiva|sujeto|contribuyente|"
    r"hecho generador|hecho imponible|materia imponible|tarifa|no sujet|exclu|exen|causac|"
    r"anticip|actividad|territorial|tecnolog|sucesion|consorci|union|fiduc|cooperativ|"
    r"entidad|empresa|persona|sociedad")
# Un título más largo es casi siempre cuerpo del artículo tomado como título (artículo sin
# título propio): nunca es de trámite.
MAX_CHARS_TITULO_TRAMITE = 90


def es_titulo_tramite(titulo: str) -> bool:
    """True si el título (normalizado) del artículo es de trámite (`_TITULO_TRAMITE`)."""
    return (0 < len(titulo) <= MAX_CHARS_TITULO_TRAMITE
            and _TITULO_TRAMITE.search(titulo) is not None
            and _TITULO_ELEMENTO.search(titulo) is None)


def concepto_en_ica(alternativas: list[list[str]], doc: Documento,
                    hoja: str | None = None) -> int | None:
    """Folio de la primera aparición del concepto en un artículo del ICA (o de tributo
    desconocido); None si no aparece en ninguno."""
    filtrar = hoja not in HOJAS_SIN_NEGACION
    for i in apariciones(alternativas, doc.palabras, VENTANA_AUSENCIA, doc.posiciones):
        li = doc.linea_de_palabra[i]
        if doc.tributo_de_linea[li] is not None:
            continue
        if filtrar and NEGACION_EN_AUSENCIA and _negada(doc.palabras, i):
            continue
        if (filtrar and EXCLUSION_EN_AUSENCIA
                and _TITULO_EXCLUSION.search(doc.titulo_de_linea[li])):
            continue
        if TRAMITE_EN_AUSENCIA and es_titulo_tramite(doc.titulo_de_linea[li]):
            continue
        return doc.lineas[li].pagina
    return None


# ---- cita propia corta ----

# Una cita propia de menos de MIN_CHARS_CITA caracteres ("personas naturales") no la acepta el
# verificador general. Se acepta si aparece LITERAL (palabras completas, texto normalizado):
#   1. dentro del artículo de la cita del bloque, que debe estar verificada (estado `pasa`); o
#   2. una sola vez en el folio anotado del valor.
# En los dos casos el artículo donde cae pasa después por el paso b (ICA). Para que no coincida
# por azar, la cita corta debe tener al menos MIN_PALABRAS_CITA_CORTA palabras con contenido
# (sin artículos ni preposiciones) y MIN_CHARS_CITA_CORTA caracteres normalizados: una o dos
# palabras comunes («los demás», «sociedades») quedan amarillas.
MIN_PALABRAS_CITA_CORTA = 2
MIN_CHARS_CITA_CORTA = 12


def _contenido(norm: str) -> list[str]:
    return [p for p in norm.split() if p not in _VACIAS_TEXTO and len(p) >= 3]


def _apariciones_literal(frase: str, texto: str) -> int:
    return len(re.findall(rf"(?<![a-z0-9]){re.escape(frase)}(?![a-z0-9])", texto))


def verificar_cita_corta(ev: "Evidencia", doc: Documento) -> tuple[int, Contexto] | str:
    """(folio, contexto) si la cita propia corta se verifica; si no, el motivo."""
    frase = texto_busqueda(ev.cita or "")
    if len(frase) < MIN_CHARS_CITA_CORTA or len(_contenido(frase)) < MIN_PALABRAS_CITA_CORTA:
        return "cita_corta_insuficiente"
    if (ev.cita_bloque or "").strip():
        vb = doc.verificar(ev.cita_bloque, str(ev.pagina_bloque or ""))
        if vb.estado == "pasa" and not vb.entre_paginas and vb.pagina_encontrada is not None:
            ctx_b = doc.ubicar(ev.cita_bloque, vb.pagina_encontrada)
            if ctx_b is not None and _apariciones_literal(frase, ctx_b.region):
                return vb.pagina_encontrada, ctx_b
    nums = [int(x) for x in re.findall(r"\d+", str(ev.pagina or ""))]
    if len(nums) == 1 and doc.paginas.get(nums[0]):
        folio = texto_busqueda(doc.paginas[nums[0]] or "")
        if _apariciones_literal(frase, folio) == 1:
            ctx = doc.ubicar(ev.cita, nums[0])
            if ctx is not None:
                return nums[0], ctx
    return "cita_corta_no_encontrada"


# ---- decisión por valor ----

@dataclass
class Evidencia:
    """Lo que el modelo dio para un valor."""
    valor: str | None
    cita: str | None = None
    pagina: str = ""  # folio anotado, tal como vino
    propia: bool = False  # la cita es del valor (prompt nuevo), no prestada del bloque
    no_regulado: bool = False  # el modelo marcó que el tema no está regulado
    # cita y folio del bloque: ancla para verificar una cita propia corta
    cita_bloque: str | None = None
    pagina_bloque: str = ""


@dataclass
class Decision:
    semaforo: str
    motivos: list[str]
    pagina_encontrada: int | None = None

    @property
    def motivo(self) -> str:
        return ";".join(self.motivos)


_NUM = re.compile(r"(?<![\d.,])(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?)(?![\d])")
_PORCENTAJE = re.compile(r"^\s*(%|por\s*ciento|porciento)", re.IGNORECASE)
_POR_MIL = re.compile(r"^\s*(‰|o/oo|0/00|por\s*mil|x\s*mil|x\s*1\.?000|por\s*1\.?000|"
                      r"\*\s*1\.?000|mil\b)", re.IGNORECASE)


def _decimales(token: str) -> set[Decimal]:
    """Lecturas posibles de un número escrito ("1.000" = 1000 o 1; "4,5" = 4.5)."""
    lecturas = {token.replace(",", "."), token.replace(".", "").replace(",", ".")}
    salida = set()
    for t in lecturas:
        try:
            salida.add(Decimal(t))
        except InvalidOperation:
            pass
    return salida


# Antes de un número que no es un valor: referencia normativa, código o fecha.
_REFERENCIA = re.compile(r"(art[ií]culos?|art\.?|arts\.?|ley|leyes|decreto|acuerdo|resoluci[oó]n|"
                         r"c[oó]digo|ciiu|par[aá]grafo|numeral|literal|inciso|no\.|n[º°]|"
                         r"a[nñ]o|vigencia|(?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|"
                         r"septiembre|setiembre|octubre|noviembre|diciembre)\s+de)\s*$",
                         re.IGNORECASE)
_DESPUES_FECHA = re.compile(r"^\s*(de\s+(enero|febrero|marzo|abril|mayo|junio|julio|agosto|"
                            r"septiembre|setiembre|octubre|noviembre|diciembre)|°|º)",
                            re.IGNORECASE)
_RANGO = re.compile(r"(?:\bdel?|\bentre)\s+(\d+(?:[.,]\d+)?)\s*(?:%|por\s*mil|x\s*mil)?\s*"
                    r"(?:\bal?|\by|\bhasta|-)\s+(\d+(?:[.,]\d+)?)", re.IGNORECASE)


def numero_en_cita(valor: str, cita: str, por_mil: bool) -> bool:
    """True si el número `valor` aparece en la cita como valor. En tarifas (`por_mil`) el número
    de la cita se lleva a por mil según la unidad que lo sigue: "0,7 %" sostiene 7; "7 %" no
    sostiene 7. No cuentan los extremos de un rango («del 2 al 8 por mil» es la horquilla de
    la categoría, no la tarifa de una sección) ni los números de referencias normativas,
    códigos o fechas («artículo 8», «Acuerdo 020», «30 de noviembre»)."""
    try:
        objetivo = Decimal(valor)
    except InvalidOperation:
        return False
    cita = cita or ""
    en_rango = {k for m in _RANGO.finditer(cita) for k in (m.start(1), m.start(2))}
    for m in _NUM.finditer(cita):
        if m.start() in en_rango or _REFERENCIA.search(cita[max(0, m.start() - 14):m.start()]):
            continue
        resto = cita[m.end():m.end() + 12]
        if _DESPUES_FECHA.match(cita[m.end():m.end() + 24]):
            continue
        for d in _decimales(m.group(1)):
            if por_mil and _PORCENTAJE.match(resto):
                d = d * 10
            if d == objetivo:
                return True
    return False


# Números fuera de tarifas: no son verdes hasta tener una medición propia (ver docstring, c).
NUMEROS_VERDES = False


# Tarifas por sección verdes con recálculo CIIU. Apagado hasta congelar la regla v4 (calibrada en
# `ajuste`): con False la regla es la v3.
TARIFAS_VERDES = False
BLOQUE_TARIFAS = "tarifas.tarifas_actividades_economicas"
_CAMPO_SECCION = {v: k for k, v in SECCION_CAMPO.items()}


def motivos_tarifa(campo: Campo, valor: str, tabla: Tabla | None) -> list[str]:
    """Motivos de amarillo de una tarifa por sección frente al recálculo de la tabla."""
    sufijo = campo.key.rsplit(".", 1)[-1]
    m = re.fullmatch(r"(.+)_(minimo|maximo)", sufijo)
    seccion = _CAMPO_SECCION.get(m.group(1)) if m else None
    if (not TARIFAS_VERDES or tabla is None or seccion is None
            or not campo.key.startswith(BLOQUE_TARIFAS + ".")):
        return ["tarifa_sin_recalculo"]
    if not tabla.valida:
        return ["tarifa_sin_recalculo", tabla.motivo or "tabla_invalida"]
    if seccion in tabla.inseguras:
        return ["tarifa_seccion_insegura", tabla.motivo or "fila_dudosa"]
    if seccion not in tabla.por_seccion:
        return ["tarifa_seccion_sin_filas"]
    esperado = tabla.por_seccion[seccion][0 if m.group(2) == "minimo" else 1]
    try:
        igual = Decimal(valor) == esperado
    except InvalidOperation:
        igual = False
    return [] if igual else [f"tarifa_recalculo_distinto:{format(esperado.normalize(), 'f')}"]


# Hito 2, paso 2 (diseño docs/superpowers/specs/2026-12-03-pasos-2-y-4-design.md): el modelo a
# veces anota el folio corrido en uno (la cita está literal en el folio de al lado). Se acepta
# la cita en el folio encontrado si es el anotado ±1, no salió de unir dos folios y supera el
# umbral en un solo folio del documento (en dos no se sabe de qué artículo es). Después siguen
# todas las comprobaciones. Simulación en ajuste: 20 verdes nuevos, 3 correctos según el oro,
# 1 distinto (error del oro, corregido tras revisión ciega), 16 sin oro comparable. Encendido en
# la v4 (calibración uno por uno en ajuste: 20 verdes nuevos, 0 errados).
CITA_FOLIO_VECINO = True


def cita_en_folio_vecino(ver: ResultadoCita, cita: str | None,
                         paginas: dict[int, str | None]) -> bool:
    """True si la cita `pagina_desplazada` está en el folio contiguo al anotado y en ningún otro."""
    if (ver.estado != "pagina_desplazada" or ver.entre_paginas or ver.pagina_anotada is None
            or ver.pagina_encontrada is None
            or abs(ver.pagina_encontrada - ver.pagina_anotada) != 1):
        return False
    from motor.config import UMBRAL_CITA
    from motor.verificacion import MAX_CHARS_CITA, _norm, _score
    cita_n = _norm(cita or "")[:MAX_CHARS_CITA].strip()
    folios = sum(1 for t in paginas.values()
                 if t is not None and _score(cita_n, _norm(t)) >= UMBRAL_CITA)
    return folios == 1


def decidir(campo: Campo | None, bloque: Bloque, ev: Evidencia,
            paginas: dict[int, str | None], tabla: Tabla | None = None) -> Decision:
    """Color de un valor. `campo` None es la presencia del bloque."""
    doc = documento(paginas)
    valor = valor_canonico(ev.valor) if ev.valor is not None else None
    if valor is None:
        return Decision(AMARILLO, ["sin_valor"])
    tipo = campo.tipo if campo is not None else "si_no"
    generico = es_generico(campo)
    motivos: list[str] = []
    pag_enc: int | None = None
    ctx: Contexto | None = None

    # a + b: cita literal en su folio y del ICA
    if not (ev.cita or "").strip():
        motivos.append("sin_cita")
    else:
        ver = doc.verificar(ev.cita, str(ev.pagina or ""))
        pag_enc = ver.pagina_encontrada
        corta = None
        if ver.estado == "no_verificable" and ev.propia:
            corta = verificar_cita_corta(ev, doc)
        if corta is not None:
            if isinstance(corta, str):
                motivos.append(corta)
            else:
                pag_enc, ctx = corta
        elif ver.estado != "pasa" and not (CITA_FOLIO_VECINO
                                            and cita_en_folio_vecino(ver, ev.cita, paginas)):
            motivos.append(f"cita_no_verificada:{ver.estado}")
        elif ver.entre_paginas:
            motivos.append("cita_entre_folios")
        if pag_enc is not None and ctx is None and not isinstance(corta, str):
            ctx = doc.ubicar(ev.cita, pag_enc)
            if ctx is None:
                motivos.append("sin_ubicacion")
        if ctx is not None:
            ajeno = tributo_ajeno(ctx, ev.cita)
            if ajeno:
                motivos.append(f"otro_tributo:{ajeno}")
            elif EXIGIR_ICA_POSITIVO and not nombra_ica(ctx):
                motivos.append("ica_no_nombrado")

    if (campo is not None and ctx is not None and bloque.key.endswith(BLOQUE_NO_SUJETAS)
            and remision_generica(ctx, bloque)):
        motivos.append("remision_generica")
    if generico and tipo == "si_no":
        # otra / otros: si el elemento adicional es concreto y no repite otro campo es un juicio
        # (R08) que las palabras clave no resuelven; nunca verde
        motivos.append("generico_no_verificable")
    elif generico:  # texto libre (cuál, tarifa del anticipo...)
        # un texto no se verifica como valor: en el holdout `nuevos` 8 de 11 textos verdes eran
        # paráfrasis o un elemento de una lista, no comparables con la lectura del revisor.
        # La cita sigue verificada, pero el valor nunca es verde.
        motivos.append("texto_libre")
        if not ev.propia:
            motivos.append("generico_sin_cita_propia")
        elif not texto_en_cita(valor, ev.cita or ""):
            motivos.append("texto_no_en_cita")
    elif tipo == "numero" and bloque.hoja == "Tarifas":
        # el mínimo y el máximo de una sección salen de la tabla entera: verde solo si el
        # recálculo de una tabla CIIU válida coincide (`motivos_tarifa`)
        motivos.extend(motivos_tarifa(campo, valor, tabla))
    elif tipo == "numero":
        if valor in ("no_aplica",) or valor == "0" or not re.fullmatch(r"-?\d+(\.\d+)?", valor):
            motivos.append("numero_sin_valor")
        elif not numero_en_cita(valor, ev.cita or "",
                                bool(campo and campo.unidad == "por_mil")):
            motivos.append("numero_no_en_cita")
        if not NUMEROS_VERDES:
            motivos.append("numero_sin_medir")
    elif tipo == "si_no":
        alts = concepto_de(campo, bloque)
        if alts is None:
            motivos.append("sin_concepto")
        elif valor == "si" and campo is not None and _sufijo(campo.key) in CAMPOS_SI_CON_CRITERIO:
            motivos.append("si_requiere_criterio")
        elif valor == "si":
            if campo is not None and ctx is not None:
                m_art = motivo_articulo(ctx, bloque, campo)
                if m_art:
                    motivos.append(m_art)
            texto = texto_busqueda(ev.cita or "") + " " + (ctx.region if ctx else "")
            negacion = campo is not None and bloque.hoja not in HOJAS_SIN_NEGACION
            estado = concepto_afirmado(alts, texto, negacion)
            if estado == "no":
                motivos.append("sin_soporte")
            elif estado == "negado":
                motivos.append("si_negado")
        elif valor == "no":
            if campo is None:
                motivos.append("presencia_no")
            else:
                folio = concepto_en_ica(concepto_ausencia(campo), doc, bloque.hoja)
                if folio is not None:
                    motivos.append(f"concepto_en_documento:{folio}")
        else:  # no_aplica
            motivos.append("no_aplica")
    return Decision(AMARILLO if motivos else VERDE, motivos, pag_enc)


def nombra_ica(ctx: Contexto) -> bool:
    """True si el encabezado más cercano que decide (título del artículo, capítulos...) nombra
    el ICA."""
    from motor.semaforo_estricto import _ICA, OTROS_TRIBUTOS

    for texto in [ctx.titulo_articulo, *ctx.titulos_superiores]:
        if re.search(_ICA, texto):
            return True
        if sum(bool(re.search(p, texto)) for p in OTROS_TRIBUTOS.values()) == 1:
            return False
    return False


# Campos cuyo `si` depende de una condición que las palabras clave no comprueban (el criterio
# del catálogo pide más que nombrar el concepto); su `si` nunca es verde. Cada uno salió de un
# verde errado de ajuste (ver el informe).
CAMPOS_SI_CON_CRITERIO = {
    # "reglas especiales" de base para la industria: un artículo de base gravable industrial
    # puede ser la regla general
    "industriales",
    # regla para distribuidores de productos con impuesto al consumo, no cualquier mención
    "impuesto_al_consumo",
    # exige que los destinatarios NO sean usuarios finales
    "energia_electrica_de_empresas_no_generadoras",
    # que el período se componga de varios períodos, no la fracción de año
    "condiciones_de_periodicidad_si_son_mas_de_un_periodo",
    # R04: inicio y fin de actividades frente a primer ingreso
    "faccion_del_ano_inicio_fin",
    # que los ingresos del POS no estén sujetos, no que no formen parte de la base
    "ips_y_eps_por_los_ingresos_del_pos",
}

# ---- el artículo citado es el del elemento (R01) ----

# Palabras que el título del artículo citado debe nombrar para que un `si` sea del elemento del
# bloque. Por defecto, el concepto de presencia del bloque (`CONCEPTOS_PRESENCIA`).
TITULOS_BLOQUE: dict[str, list[list[str]]] = {
    "hecho_generador": [["hecho", "genera"], ["hecho", "imponi"], ["hecho", "gravad"],
                        ["materia", "imponi"]],
    "actividades_no_sujetas": [["no$", "sujeta"], ["no$", "sujec"], ["no$", "grava"],
                               ["no$", "causan"], ["prohib"], ["exclu"]],
    # el criterio pide reglas de base gravable ESPECIAL: el título (o el encabezado que lo
    # agrupa) debe decirlo
    "base_gravable_especial": [["especia"]],
}
_TITULO_EXENCION = re.compile(r"\bexen|\bexent|\bexoner")


# Hito 2, paso 6: muchos acuerdos reúnen los elementos del ICA en un artículo «paraguas»
# («ELEMENTOS DEL IMPUESTO DE INDUSTRIA Y COMERCIO», «AUTORIZACIÓN LEGAL»…) que define a la vez
# el hecho generador, el sujeto pasivo, la causación y el período. Una cita de ese artículo es
# del elemento aunque el título no lo nombre. Solo en los bloques de abajo (en `ajuste`: 53
# correctos según el oro, 0 distintos, 24 sin oro: los 24 correctos en revisión ciega); nunca en
# base gravable especial, cuyo criterio exige que el
# título diga «especial». Después siguen todas las comprobaciones (concepto en la cita,
# otro tributo, ICA). Encendido en la v5: en `nuevos` y `nuevos2`, 106/106
# verdes nuevos correctos (docs/informes/verde-v5.md).
ARTICULO_PARAGUAS = True
_TITULO_PARAGUAS = re.compile(
    r"^elementos (del tributo|del impuesto|tributarios)\b|^autorizacion legal\b|"
    r"^el impuesto de industria y comercio (esta )?autorizado por")
BLOQUES_PARAGUAS = {"hecho_generador", "sujeto_pasivos", "causacion_del_ingreso_para_el_ica",
                    "periodo_gravable"}


def es_titulo_paraguas(titulo: str) -> bool:
    """True si el título (normalizado) es de un artículo que reúne los elementos del ICA y no
    nombra otro tributo."""
    from motor.semaforo_estricto import OTROS_TRIBUTOS

    return (_TITULO_PARAGUAS.search(titulo) is not None
            and not any(re.search(pat, titulo) for pat in OTROS_TRIBUTOS.values()))


# Hito 2, paso 7a: un artículo titulado «BASE GRAVABLE PARA/DE <sujeto>» fija la base de ese
# sujeto: es una base especial aunque el título no diga «especial». Vale solo si el título
# empieza así y nombra el sujeto del campo (`SUJETO_BASE`); «base gravable y cumplimiento de las
# obligaciones de…» o una base de otro sujeto siguen amarillas. Fuera: patrimonios autónomos (un
# artículo «base gravable … de los patrimonios autónomos» se juzgó no especial, W010),
# industriales e impuesto al consumo (`CAMPOS_SI_CON_CRITERIO`) y temporales/aseo y vigilancia
# (el criterio pide la base del AIU; los acuerdos dicen «ingresos menos salarios»: convención
# sin cerrar en criterios-oro.md). Encendido en la v6 (en `ajuste`: 30 verdes nuevos, 0
# errados).
BASE_ESPECIAL_POR_TITULO = True
_TITULO_BASE_DE = re.compile(r"^bases? gravables? (especial(es)? )?(para|de|del|en)\b")
_COMBUSTIBLES = r"petrol|combustib"
SUJETO_BASE: dict[str, str] = {
    "cooperativas_de_trabajo_asociado": r"cooperativ",
    "margen_bruto_de_comercializacion_de_los_combustibles_distribuidor_mayorista": _COMBUSTIBLES,
    "margen_bruto_de_comercializacion_de_los_combustibles_distribuidor_minorista": _COMBUSTIBLES,
    "distribuido_de_gas_propano": r"gas propano|" + _COMBUSTIBLES,
    "intermediacion_agencias_de_publicidad_administradoras_y_corredoras_de_bienes_inmuebles_y_"
    "corredores_de_seguros": r"publicidad|corredor|inmueble",
    "distribucion_de_ingresos_transporte_terrestre_entre_empresa_y_propietario": r"transporte",
    "ips_eps_arl_y_ars": r"\beps\b|\bips\b|\barl\b|\bars\b|salud|seguridad social",
    "mercancias_en_consignacion": r"consignac",
}

# Hito 2, paso 7b: las reglas de causación de los servicios públicos (generación de energía,
# subestaciones, gas, compraventa de energía) suelen estar dentro del artículo de base gravable,
# de bases especiales o de territorialidad. Una cita de esos artículos es del elemento; la
# comprobación del concepto en la cita (las palabras de cada regla) sigue. Encendido en la v6
# (en `ajuste`: 43 verdes nuevos, 0 errados).
CAUSACION_SP_POR_TITULO = True
_TITULO_SP = re.compile(r"base gravable|bases gravables|territorialidad|causacion|"
                        r"servicios publicos")


def _nombra_otro_tributo(titulo: str) -> bool:
    from motor.semaforo_estricto import OTROS_TRIBUTOS

    return any(re.search(pat, titulo) for pat in OTROS_TRIBUTOS.values())


def es_titulo_base_del_sujeto(titulo: str, sufijo_campo: str) -> bool:
    """True si el título (normalizado) es «base gravable para/de …» y nombra el sujeto del
    campo de base especial."""
    sujeto = SUJETO_BASE.get(sufijo_campo)
    return bool(sujeto and _TITULO_BASE_DE.search(titulo) and re.search(sujeto, titulo)
                and not _nombra_otro_tributo(titulo))


def es_titulo_servicios_publicos(titulo: str) -> bool:
    """True si el título (normalizado) es de base gravable, territorialidad, causación o
    servicios públicos, y no de otro tributo."""
    return _TITULO_SP.search(titulo) is not None and not _nombra_otro_tributo(titulo)


def motivo_articulo(ctx: Contexto, bloque: Bloque,
                    campo: Campo | None = None) -> str | None:
    """Motivo si el artículo citado no es el que regula el elemento del bloque; None si lo es.

    - Sin título de artículo identificado (texto suelto, parágrafo sin su artículo): no se sabe
      qué artículo es, `articulo_no_identificado`.
    - No sujetas citadas de un artículo de exenciones: una exención no es una no sujeción,
      `articulo_de_exenciones`.
    - El título no nombra el elemento del bloque: `articulo_de_otro_elemento`.
    En base gravable especial cuenta también el encabezado más cercano («BASES GRAVABLES
    ESPECIALES» sobre varios artículos)."""
    sufijo = _sufijo(bloque.key)
    alts = TITULOS_BLOQUE.get(sufijo) or CONCEPTOS_PRESENCIA.get(sufijo)
    if not alts:
        return None
    titulo = ctx.titulo_articulo
    if not titulo:
        return "articulo_no_identificado"
    textos = [titulo]
    if sufijo == "base_gravable_especial" and ctx.titulos_superiores:
        textos.append(ctx.titulos_superiores[0])
    if any(apariciones(alts, tokens(t), 8) for t in textos):
        return None
    if ARTICULO_PARAGUAS and sufijo in BLOQUES_PARAGUAS and es_titulo_paraguas(titulo):
        return None
    if (BASE_ESPECIAL_POR_TITULO and sufijo == "base_gravable_especial" and campo is not None
            and es_titulo_base_del_sujeto(titulo, _sufijo(campo.key))):
        return None
    if (CAUSACION_SP_POR_TITULO
            and sufijo == "causacion_de_los_servicios_publicos_domiciliarios_para_el_ica"
            and es_titulo_servicios_publicos(titulo)):
        return None
    if sufijo == "actividades_no_sujetas" and _TITULO_EXENCION.search(titulo):
        return "articulo_de_exenciones"
    return "articulo_de_otro_elemento"


# ---- remisión genérica en no sujetas ----

BLOQUE_NO_SUJETAS = "actividades_no_sujetas.actividades_no_sujetas"
_LEY_NO_SUJETAS = re.compile(r"\bley 14 de 1983\b|\bley 14 83\b|\barticulo 39\b|\bart 39\b|"
                             r"\b1333 de 1986\b|\bdecreto 1333\b|\barticulo 259\b")
_REMISION = re.compile(r"\b(determinad|establecid|senalad|contemplad|previst|consagrad|"
                       r"definid|indicad)\w*\s+(por|en)\s+(el|la|los|las)?\s*"
                       r"(articulo|art|ley|decreto|norma|estatuto)")
# Si el artículo enumera menos conceptos que esto, no enumera: solo remite.
MIN_CONCEPTOS_ENUMERACION = 3


def remision_generica(ctx: Contexto, bloque: Bloque) -> bool:
    """True si el artículo de no sujetas remite a la ley en vez de enumerar.

    Remite si nombra la Ley 14 de 1983 (art. 39), el Decreto 1333 de 1986 (art. 259) o una
    fórmula de remisión («las determinadas por el artículo…»), y además o usa la fórmula de
    remisión o enumera menos de `MIN_CONCEPTOS_ENUMERACION` conceptos de los campos del bloque.
    En ese caso un `no` puede ser un `si` por remisión y un `si` no tiene enumeración propia."""
    region = ctx.region
    if not _LEY_NO_SUJETAS.search(region):
        return False
    if _REMISION.search(region):
        return True
    palabras = tokens(region)
    n = sum(1 for c in bloque.campos if c.tipo == "si_no" and not es_generico(c)
            and (alts := concepto_de(c, bloque)) and apariciones(alts, palabras, 8))
    return n < MIN_CONCEPTOS_ENUMERACION


_VACIAS_TEXTO = {"de", "del", "la", "las", "el", "los", "y", "e", "o", "u", "a", "al", "en",
                 "con", "por", "para", "que", "se", "su", "sus", "un", "una"}


def texto_en_cita(valor: str, cita: str) -> bool:
    """Todas las palabras con contenido del texto libre aparecen en la cita."""
    palabras = [p for p in texto_busqueda(valor).split() if p not in _VACIAS_TEXTO]
    cita_p = set(texto_busqueda(cita).split())
    return bool(palabras) and all(p in cita_p for p in palabras)


def resumen_bloque(colores: list[str], encontrado: bool) -> str:
    if not encontrado:
        return SIN_EXTRACCION
    return TODO_VERDE if colores and all(c == VERDE for c in colores) else PARCIAL


# ---- recálculo sobre CSV de extracción existentes (una cita por bloque) ----

COLUMNAS_VALOR = ["cita_valor", "pagina_valor", "fuente_cita", "pagina_valor_encontrada",
                  "semaforo_valor", "motivo_valor", "resumen_bloque"]


def recalcular_csv(origen: Path, destino: Path, cat: Catalogo,
                   paginas_de: Callable[[str], dict[int, str | None]],
                   grupo: str | None = None,
                   tablas_de: Callable[[str, list[int]], Tabla] | None = None) -> dict[str, int]:
    """Escribe en `destino` las filas de `origen` (del `grupo`, si se da) con el semáforo por
    valor. Una fila sin `cita_valor` toma la cita y el folio del bloque (`fuente_cita` =
    `bloque`): así se miden las extracciones viejas. Devuelve cuentas por color de valor."""
    with open(origen, newline="", encoding="utf-8-sig") as fh:
        lector = csv.DictReader(fh)
        columnas = list(lector.fieldnames or [])
        filas = [f for f in lector if grupo is None or f.get("grupo") == grupo]
    columnas += [c for c in COLUMNAS_VALOR if c not in columnas]
    bloques = {b.key: b for b in cat.bloques}
    por_bloque: dict[tuple[str, str], list[dict]] = {}
    for f in filas:
        por_bloque.setdefault((f["sha256"], f["bloque_key"]), []).append(f)
    cuentas: dict[str, int] = {}
    cache: tuple[str, dict[int, str | None]] | None = None
    for (sha, bkey), fs in sorted(por_bloque.items()):
        encontrado = fs[0].get("estado") == "ENCONTRADO"
        bloque = bloques.get(bkey)
        colores = []
        tabla = None
        if tablas_de is not None and encontrado and bkey == BLOQUE_TARIFAS:
            pags = sorted({int(float(p)) for f in fs
                           if re.fullmatch(r"\d+(\.0+)?", p := (f.get("pagina") or "").strip())})
            tabla = tablas_de(sha, pags)
        for f in fs:
            fuente = (f.get("fuente_cita") or "").strip()
            propia = (fuente == "propia") if fuente else bool((f.get("cita_valor") or "").strip())
            if not (f.get("cita_valor") or "").strip():
                f["cita_valor"], f["pagina_valor"] = f.get("cita", ""), f.get("pagina", "")
            f["fuente_cita"] = "propia" if propia else "bloque"
            if not encontrado or bloque is None:
                f["semaforo_valor"], f["motivo_valor"] = SIN_EXTRACCION, ""
                f["pagina_valor_encontrada"] = ""
                continue
            if cache is None or cache[0] != sha:
                cache = (sha, paginas_de(sha))
            campo = next((c for c in bloque.campos if c.key == f["campo_key"]), None)
            if campo is None and f.get("rol") != "presencia" and f["campo_key"] != bloque.presencia_key:
                f["semaforo_valor"], f["motivo_valor"] = AMARILLO, "campo_desconocido"
                f["pagina_valor_encontrada"] = ""
                colores.append(AMARILLO)
                continue
            pag = (f.get("pagina_valor") or "").strip()
            pag = str(int(float(pag))) if re.fullmatch(r"\d+(\.0+)?", pag) else pag
            pag_b = (f.get("pagina") or "").strip()
            pag_b = str(int(float(pag_b))) if re.fullmatch(r"\d+(\.0+)?", pag_b) else pag_b
            d = decidir(campo, bloque, Evidencia(f.get("valor") or None, f["cita_valor"], pag,
                                                 propia, f.get("no_regulado") == "1",
                                                 f.get("cita") or None, pag_b),
                        cache[1], tabla)
            f["semaforo_valor"], f["motivo_valor"] = d.semaforo, d.motivo
            f["pagina_valor_encontrada"] = "" if d.pagina_encontrada is None else d.pagina_encontrada
            colores.append(d.semaforo)
        res = resumen_bloque(colores, encontrado and bloque is not None)
        for f in fs:
            f["resumen_bloque"] = res
            cuentas[f["semaforo_valor"]] = cuentas.get(f["semaforo_valor"], 0) + 1
    destino.parent.mkdir(parents=True, exist_ok=True)
    with open(destino, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=columnas)
        w.writeheader()
        w.writerows(filas)
    return cuentas
