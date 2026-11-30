"""Evaluación de las extracciones contra el set de oro (spec §2, §6.7 y §6.8)."""

import csv
import re
from dataclasses import dataclass, field
from pathlib import Path

from rapidfuzz import fuzz

from motor import config
from motor.catalogo import HOJA_TARIFAS, Catalogo, Campo, cargar_yaml
from motor.extractor import MODELO_NO_ENCONTRO, SIN_RESPUESTA, SIN_TEXTO
from motor.muestras import Clave, Referencia, referencias
from motor.oro_correcciones import Correccion, PaginasDe, aplicar
from motor.normalizar import (numeros_canonicos, texto_busqueda, texto_libre_canonico,
                              texto_libre_dice_no_aplica, texto_libre_es_no_aplica, valor_canonico)

TOLERANCIA = 1e-6
UMBRAL_TEXTO_LIBRE = 90.0
MAX_DESACUERDOS = 5
# Color de un bloque sin extracción (el motor no lo encontró): no tiene semáforo propio.
SIN_EXTRACCION = "sin extracción"
COLORES = ("verde", "amarillo", "rojo", SIN_EXTRACCION)
_PAGINA = re.compile(r"\d+(?:\.0+)?")
# Tarifas: mínimo de secciones con valor para juzgar si la referencia de un documento es plana.
MIN_SECCIONES_TARIFA_PLANA = 3
_SUFIJOS_TARIFA = ("_minimo", "_maximo")
# Campos "otra/otros/cuál" no se miran contra su cita: su nombre es una palabra común.
_CAMPOS_GENERICOS = ("otra", "otros", "cual", "cual_2", "cual_3", "cuales")
MIN_PALABRAS_NOMBRE_EN_CITA = 2
# Negación cerca del nombre del campo en la cita: la cita dice que ese elemento NO es sujeto,
# así que `no` es una respuesta legítima y la referencia no se excluye.
VENTANA_NEGACION = 8
_NEGACIONES = {"no", "ni", "excepto", "salvo", "exceptuan", "exceptua", "exceptuados", "exceptuadas"}


@dataclass
class Metricas:
    bloques_ref: int = 0
    bloques_encontrados: int = 0
    # de los bloques de referencia confiables, cuántos dejó ENCONTRADO el motor (cobertura)
    bloques_ref_encontrados: int = 0
    citas_verdes: int = 0
    citas_amarillas: int = 0
    citas_rojas: int = 0
    # bloques en rojo cuyo modelo sí devolvió una cita y el verificador la rechazó
    citas_rechazadas: int = 0
    pagina_correcta: int = 0
    pagina_comparable: int = 0
    valores_ok: int = 0
    valores_comparables: int = 0
    texto_libre_ok: int = 0
    texto_libre_comparables: int = 0
    # señal secundaria: referencias `revisar`, que no entran al acierto
    revisar_ok: int = 0
    revisar_comparables: int = 0
    hallazgos_sin_referencia: int = 0
    claves_excluidas: int = 0
    # referencias de Tarifas no informativas que salieron del denominador de `acierto`
    valores_excluidos_tarifas: int = 0
    # referencias `no` de campos Sí/No cuya propia cita nombra el campo (la matriz se contradice)
    valores_excluidos_cita_contradice: int = 0
    # solo en las claves "color:*" (precisión por color): bloques, los que tienen al menos un
    # valor evaluable (el mismo denominador de `acierto`) y los que lo tienen todo correcto
    bloques: int = 0
    bloques_con_valor: int = 0
    bloques_todo_ok: int = 0
    # (sha256, bloque_key, campo_key, esperado, extraído, cita); solo en "total"
    desacuerdos: list[tuple[str, str, str, str, str, str]] = field(default_factory=list)
    # solo en "total" y con oro corregido: valores corregidos que se evaluaron, por
    # (regla, "desacuerdo" | "acuerdo"): si el modelo discrepaba o coincidía con el oro ORIGINAL
    correcciones: dict[tuple[str, str], int] = field(default_factory=dict)

    @staticmethod
    def _razon(a: int, b: int) -> float | None:
        return a / b if b else None

    @property
    def citas_reales(self) -> float | None:
        return self._razon(self.citas_verdes + self.citas_amarillas, self.bloques_encontrados)

    @property
    def tasa_citas_rechazadas(self) -> float | None:
        """Citas que el modelo dio y el verificador descartó, sobre todas las que dio."""
        return self._razon(self.citas_rechazadas,
                           self.bloques_encontrados + self.citas_rechazadas)

    @property
    def citas_verdes_tasa(self) -> float | None:
        return self._razon(self.citas_verdes, self.bloques_encontrados)

    @property
    def cobertura(self) -> float | None:
        """Bloques de referencia que el motor encontró; los hallazgos sin referencia no suman."""
        return self._razon(self.bloques_ref_encontrados, self.bloques_ref)

    @property
    def acierto(self) -> float | None:
        return self._razon(self.valores_ok, self.valores_comparables)


def _leer(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def _entero(texto: str | None) -> int | None:
    t = (texto or "").strip()
    return int(float(t)) if _PAGINA.fullmatch(t) else None


def _pagina_ref(refs: list[Referencia]) -> int | None:
    """Página única de la referencia: la del verificador o, si falta, `pag`."""
    for r in refs:
        if r.pagina_encontrada is not None:
            return r.pagina_encontrada
        p = _entero(r.pag)
        if p is not None:
            return p
    return None


def _a_float(v: str | None) -> float | None:
    try:
        return float(v)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None


def _cero_es_no_aplica(v: str | None) -> str | None:
    n = _a_float(v)
    return "no_aplica" if n is not None and n == 0 else v


def _seccion_y_extremo(campo_key: str) -> tuple[str, str] | None:
    """("<bloque>.<seccion>", "minimo" | "maximo") si el campo es una tarifa de sección."""
    for suf in _SUFIJOS_TARIFA:
        if campo_key.endswith(suf):
            return campo_key[:-len(suf)], suf[1:]
    return None


def claves_tarifa_no_informativas(refs: dict[Clave, Referencia]) -> set[Clave]:
    """Referencias de Tarifas (bloque de secciones) que no sirven para medir al motor.

    La validación manual del grupo de ajuste mostró que la matriz suele repetir un valor
    plano en todas las secciones (informe `docs/informes/validacion-tarifas.md`). Se miran solo
    referencias `confiable` con valor numérico (el 0 cuenta como valor), por documento
    (sha256). Se excluyen todas las tarifas del documento si hay al menos
    `MIN_SECCIONES_TARIFA_PLANA` secciones con valor y todos son iguales (referencia plana).
    Un documento con 5 en unas secciones y 0 en otras (p. ej. Chinavita) no es plano: su matriz
    se validó como correcta. Tampoco se excluye el documento con todos los valores en 0, porque
    el 0 se trata como "no aplica" en la comparación y de todos modos no se compara.

    No se excluyen los rangos con mínimo = máximo en todas las secciones: un acuerdo que fija
    una tarifa única por actividad los tiene legítimamente y no se verificó contra el PDF.
    """
    por_doc: dict[str, dict[str, dict[str, float]]] = {}
    for (sha, hoja, campo), r in refs.items():
        if (hoja != HOJA_TARIFAS or r.bloque_key != config.BLOQUES_TABLA[0]
                or r.veredicto != "confiable"):
            continue
        se = _seccion_y_extremo(campo)
        v = _a_float(valor_canonico(r.valor))
        if se is None or v is None:
            continue
        por_doc.setdefault(sha, {}).setdefault(se[0], {})[se[1]] = v
    excluidas: set[Clave] = set()
    for sha, secciones in por_doc.items():
        valores = {v for ext in secciones.values() for v in ext.values()}
        if not (len(secciones) >= MIN_SECCIONES_TARIFA_PLANA
                and max(valores) - min(valores) <= TOLERANCIA and max(valores) != 0):
            continue
        for seccion, ext in secciones.items():
            excluidas |= {(sha, HOJA_TARIFAS, f"{seccion}_{e}") for e in ext}
    return excluidas


def _nombrado_sin_negacion(nombre: str, cita: str) -> bool:
    """True si `nombre` aparece en la cita (ya normalizada) y NINGUNA aparición tiene una
    negación en las `VENTANA_NEGACION` palabras de antes o de después ("no son sujeto pasivo",
    "salvo ..."). Una sola aparición negada basta para no excluir (criterio conservador)."""
    palabras, np = cita.split(), nombre.split()
    apariciones = [i for i in range(len(palabras) - len(np) + 1) if palabras[i:i + len(np)] == np]
    for i in apariciones:
        cerca = palabras[max(0, i - VENTANA_NEGACION):i] + palabras[i + len(np):
                                                                    i + len(np) + VENTANA_NEGACION]
        if _NEGACIONES.intersection(cerca):
            return False
    return bool(apariciones)


def claves_referencia_contradictoria(refs: dict[Clave, Referencia],
                                     campos: dict[str, Campo]) -> set[Clave]:
    """Referencias `no` de campos Sí/No que contradicen su propia cita (sin respuesta única).

    Regla determinista: la referencia es `confiable` y vale `no`, el campo es `si_no` y no es
    genérico (otra, otros, cuál), y el nombre del campo, de al menos dos palabras, aparece
    completo y literal en la cita de la propia referencia, sin una negación cerca ("no son", "salvo") (por ejemplo "Uniones Temporales" en
    una cita que enumera "consorcios, uniones temporales y patrimonios autónomos"). Si el
    elemento está nombrado en la cita que la matriz da como evidencia, `no` no es una
    respuesta que el motor deba reproducir. La regla se calibró con el grupo de ajuste; no
    atrapa variantes de plural o redacción ("sociedades de hecho" para "Sociedad de Hecho").
    No corrige ni cambia ningún valor del set de oro: solo saca el par del denominador.
    """
    salida: set[Clave] = set()
    for clave, r in refs.items():
        campo = campos.get(r.campo_key)
        if (campo is None or campo.tipo != "si_no" or r.veredicto != "confiable"
                or valor_canonico(r.valor) != "no"
                or r.campo_key.rsplit(".", 1)[-1] in _CAMPOS_GENERICOS):
            continue
        nombre = texto_busqueda(campo.nombre)
        if len(nombre.split()) < MIN_PALABRAS_NOMBRE_EN_CITA:
            continue
        if _nombrado_sin_negacion(nombre, texto_busqueda(r.cita or "")):
            salida.add(clave)
    return salida


def _texto_libre_igual(esperado: object, extraido: object) -> bool:
    """Texto libre normalizado: similitud alta Y las mismas cifras ("30 %" no es "40 %").

    Si ambos textos tienen números, su multiconjunto debe coincidir; el umbral de similitud solo
    no basta porque `partial_ratio` perdona una cifra distinta dentro de una frase larga.
    "No aplica" solo coincide con "no aplica" (ver `_texto_libre_comparable`).
    """
    a, b = texto_libre_canonico(esperado), texto_libre_canonico(extraido)
    if not a and not b:
        return True
    if not (a and b):
        return False
    na, nb = numeros_canonicos(a), numeros_canonicos(b)
    if na and nb and na != nb:
        return False
    return fuzz.partial_ratio(a, b) >= UMBRAL_TEXTO_LIBRE


def _texto_libre_comparable(esperado: object, extraido: object, encontrado: bool) -> bool:
    """False si el par no dice nada del motor y no se cuenta (ni acierto ni error).

    Criterio conservador: una referencia "no aplica" o vacía solo es comparable si el motor
    encontró el bloque y respondió "no aplica" de forma explícita, o dio un valor (error). Un
    bloque rojo o un valor vacío frente a "no aplica" coinciden por ausencia de respuesta, no
    porque el motor haya acertado, y regalarían aciertos: el par sale del denominador.
    """
    if not texto_libre_es_no_aplica(esperado):
        return True
    return encontrado and (texto_libre_dice_no_aplica(extraido)
                           or not texto_libre_es_no_aplica(extraido))


def _presencia_tarifa(extraido: str) -> str:
    """e-commerce (R09): "si" si el motor devolvió una tarifa distinta de 0, si no "no"."""
    mot = valor_canonico(extraido)
    if mot in ("si", "no"):
        return mot
    n = _a_float(mot)
    return "si" if n is not None and n != 0 else "no"


def _igual(tipo: str, esperado: str, extraido: str, por_presencia: bool = False) -> bool:
    ref = valor_canonico(esperado)
    mot = valor_canonico(extraido)
    if por_presencia:  # R09: el oro del e-commerce es si/no y el motor devuelve la tarifa
        return ref == _presencia_tarifa(extraido)
    if tipo == "texto_libre":
        return _texto_libre_igual(esperado, extraido)
    ref, mot = _cero_es_no_aplica(ref), _cero_es_no_aplica(mot)
    if tipo == "numero":
        a, b = _a_float(ref), _a_float(mot)
        if a is not None and b is not None:
            return abs(a - b) <= TOLERANCIA
    return ref == mot


def evaluar(extracciones_csv: Path, set_csv: Path, solo_grupo: str | None,
            cat: Catalogo | None = None, correcciones: list[Correccion] | None = None,
            paginas_de: PaginasDe | None = None,
            registro: list[dict] | None = None) -> dict[str, Metricas]:
    """Métricas "total", "hoja:<h>", "bloque:<b>" y "campo:<c>" de un CSV de extracción.

    `correcciones` es el overlay del oro (`oro_correcciones.py`): sustituye el valor de las
    celdas indicadas antes de evaluar; el original nunca se edita. `registro`, si se pasa,
    recibe un dict por cada valor evaluado del acierto principal (para armar listas de revisión).
    """
    cat = cat or cargar_yaml(config.CATALOGO)
    tipos = {c.key: c.tipo for b in cat.bloques for c in b.campos}
    campos = {c.key: c for b in cat.bloques for c in b.campos}
    refs, excluidas = referencias(set_csv)
    corregidas: dict[Clave, Correccion] = {}
    if correcciones:
        refs, corregidas = aplicar(refs, correcciones, paginas_de)
    no_informativas = claves_tarifa_no_informativas(refs)
    # una celda corregida por el revisor no se excluye por contradecir la cita original
    contradictorias = claves_referencia_contradictoria(refs, campos) - set(corregidas)
    refs_bloque: dict[tuple[str, str, str], list[Referencia]] = {}
    for clave in sorted(refs):
        r = refs[clave]
        refs_bloque.setdefault((r.sha256, r.hoja, r.bloque_key), []).append(r)

    bloques: dict[tuple[str, str, str], list[dict]] = {}
    for f in _leer(extracciones_csv):
        if solo_grupo is None or f["grupo"] == solo_grupo:
            bloques.setdefault((f["sha256"], f["hoja"], f["bloque_key"]), []).append(f)

    res: dict[str, Metricas] = {"total": Metricas(claves_excluidas=excluidas)}

    def acum(*claves: str) -> list[Metricas]:
        return [res.setdefault(k, Metricas()) for k in claves]

    for (sha, hoja, bloque) in sorted(bloques):
        filas = sorted(bloques[(sha, hoja, bloque)], key=lambda f: f["campo_key"])
        encontrado = filas[0]["estado"] == "ENCONTRADO"
        brs = refs_bloque.get((sha, hoja, bloque), [])
        conf = [r for r in brs if r.veredicto == "confiable"]
        nivel = acum("total", f"hoja:{hoja}", f"bloque:{bloque}")
        if conf:
            for m in nivel:
                m.bloques_ref += 1
                m.bloques_ref_encontrados += encontrado
        if not encontrado and (filas[0].get("cita") or "").strip() and                 filas[0].get("detalle_cita") not in (MODELO_NO_ENCONTRO, SIN_RESPUESTA, SIN_TEXTO):
            for m in nivel:
                m.citas_rechazadas += 1
        if encontrado:
            semaforo = filas[0]["semaforo"]
            pag_motor = (_entero(filas[0]["pagina_encontrada"])
                         if _entero(filas[0]["pagina_encontrada"]) is not None
                         else _entero(filas[0]["pagina"]))
            pag_ref = _pagina_ref(conf)
            for m in nivel:
                m.bloques_encontrados += 1
                if semaforo == "verde":
                    m.citas_verdes += 1
                elif semaforo == "amarillo":
                    m.citas_amarillas += 1
                else:
                    m.citas_rojas += 1
                if not brs:
                    m.hallazgos_sin_referencia += 1
                if pag_ref is not None and pag_motor is not None:
                    m.pagina_comparable += 1
                    m.pagina_correcta += abs(pag_motor - pag_ref) <= 1
        color = (filas[0]["semaforo"] if encontrado else SIN_EXTRACCION)
        nivel_color = acum(f"color:{color}", f"colorhoja:{color}:{hoja}")
        ev_bloque = ok_bloque = 0
        for m in nivel_color:
            m.bloques += 1
        for f in filas:
            ref = refs.get((sha, hoja, f["campo_key"]))
            if ref is None or ref.veredicto not in ("confiable", "revisar"):
                continue
            tipo = tipos.get(f["campo_key"], "si_no")
            # §6.5: el 0 de la matriz es "no aplica" y no sirve de dato de referencia
            if tipo == "numero" and _a_float(valor_canonico(ref.valor)) == 0:
                continue
            # referencia plana de Tarifas: no mide al motor (ver la función)
            if ref.veredicto == "confiable" and (sha, hoja, f["campo_key"]) in no_informativas:
                for m in nivel + acum(f"campo:{f['campo_key']}"):
                    m.valores_excluidos_tarifas += 1
                continue
            # la referencia `no` contradice su propia cita: no hay respuesta única
            if (sha, hoja, f["campo_key"]) in contradictorias:
                for m in nivel + acum(f"campo:{f['campo_key']}"):
                    m.valores_excluidos_cita_contradice += 1
                continue
            # §6.8.3: un bloque de presencia que el motor no encontró cuenta como "no"
            extraido = "no" if f["rol"] == "presencia" and not encontrado else f["valor"]
            if tipo == "texto_libre" and not _texto_libre_comparable(ref.valor, extraido,
                                                                       encontrado):
                continue
            presencia = (f["bloque_key"] == config.BLOQUE_ECOMMERCE and tipo == "numero"
                         and valor_canonico(ref.valor) in ("si", "no"))
            ok = _igual(tipo, ref.valor, extraido, presencia)
            for m in nivel + acum(f"campo:{f['campo_key']}"):
                if ref.veredicto == "revisar":
                    m.revisar_comparables += 1
                    m.revisar_ok += ok
                elif tipo == "texto_libre":
                    m.texto_libre_comparables += 1
                    m.texto_libre_ok += ok
                else:
                    m.valores_comparables += 1
                    m.valores_ok += ok
            if ref.veredicto == "confiable" and tipo != "texto_libre":
                corr = corregidas.get((sha, hoja, f["campo_key"]))
                if corr is not None:
                    previo = _igual(tipo, corr.oro_original, extraido, presencia)
                    k = (corr.regla, "acuerdo" if previo else "desacuerdo")
                    res["total"].correcciones[k] = res["total"].correcciones.get(k, 0) + 1
                if registro is not None:
                    registro.append({"sha256": sha, "hoja": hoja, "bloque": f["bloque_key"],
                                     "campo": f["campo_key"], "tipo": tipo, "oro": ref.valor,
                                     "modelo": extraido, "ok": ok, "color": color})
                ev_bloque += 1
                ok_bloque += ok
                for m in nivel_color:
                    m.valores_comparables += 1
                    m.valores_ok += ok
            total = res["total"]
            if (not ok and ref.veredicto == "confiable"
                    and len(total.desacuerdos) < MAX_DESACUERDOS):
                total.desacuerdos.append((sha, f["bloque_key"], f["campo_key"], ref.valor,
                                          extraido, f["cita"]))
        if ev_bloque:
            for m in nivel_color:
                m.bloques_con_valor += 1
                m.bloques_todo_ok += ok_bloque == ev_bloque
    return res


def precision_por_color(res: dict[str, Metricas]) -> list[tuple[str, str | None, Metricas]]:
    """(color, hoja | None, métricas) por color del semáforo y por color y hoja.

    El color es el semáforo del bloque extraído; un bloque que el motor no encontró va en
    `SIN_EXTRACCION`. Los valores son los del acierto principal (referencias `confiable`, sin
    texto libre, mismas exclusiones), así que la suma por color es el total.
    """
    salida: list[tuple[str, str | None, Metricas]] = []
    for color in COLORES:
        if f"color:{color}" in res:
            salida.append((color, None, res[f"color:{color}"]))
            pref = f"colorhoja:{color}:"
            salida += [(color, k[len(pref):], res[k]) for k in sorted(res) if k.startswith(pref)]
    return salida


def _clave_orden(m: Metricas) -> tuple[float, float]:
    return (m.citas_reales if m.citas_reales is not None else -1.0,
            m.acierto if m.acierto is not None else -1.0)


def comparar_estrategias(a: dict[str, Metricas], b: dict[str, Metricas]) -> str:
    """`a` es `localizada` y `b` es `completa`. Gana la de mejores citas reales y,
    a igualdad, la de mejor acierto; si empatan, `localizada`."""
    return "completa" if _clave_orden(b["total"]) > _clave_orden(a["total"]) else "localizada"
