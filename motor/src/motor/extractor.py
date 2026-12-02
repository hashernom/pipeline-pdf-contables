"""Extractor de un bloque: pedido al modelo, verificación de la cita y semáforo."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Literal

from pydantic import BaseModel, ConfigDict, ValidationError, model_validator

from motor import config, llm
from motor.catalogo import Bloque, Campo
from motor.localizar import ESTRATEGIAS
from motor.muestras import Ejemplo
from motor.normalizar import valor_canonico
from motor.semaforo_estricto import motivos_bloque
from motor.verde_verificado import SIN_EXTRACCION, Evidencia, decidir, resumen_bloque
from motor.verificacion import verificar_cita, verificar_valor_en_pagina

SIN_RESPUESTA = "El modelo no devolvió una respuesta válida"
SIN_TEXTO = "El documento no tiene páginas con texto"
MODELO_NO_ENCONTRO = "El modelo no encontró el bloque"
_SI_NO = ["si", "no", "no_aplica"]
MAX_PALABRAS_SEGUNDO_INTENTO = 12
# Estados en que la cita sí se encontró en el documento (con página hallada).
_ENCONTRADA = {"pasa", "pagina_ambigua", "pagina_desplazada"}

# Prompt de una cita por bloque (extracciones hasta el Hito 1). Se conserva para leer y comparar
# las corridas viejas; el extractor usa `SISTEMA` (cita por valor).
SISTEMA_BLOQUE = (
    "Eres un analista tributario colombiano que lee acuerdos municipales de impuestos. "
    "Respondes únicamente con lo que dice el texto entregado, sin suponer nada. "
    "La cita debe copiarse LITERAL del texto, sin resumir ni corregir. "
    "Si el bloque no aparece en el texto, responde NO_ENCONTRADO. "
    "Responde solo con un objeto JSON con esta forma exacta: "
    '{"estado": "ENCONTRADO" o "NO_ENCONTRADO", "articulo": "número del artículo", '
    '"pagina": número de la página (el n de === PÁGINA n ===) donde está la cita, '
    '"cita": "texto literal copiado del documento", '
    '"campos": {"clave_del_campo": "valor"}, '
    '"unidades": {"clave_del_campo_numerico": "por_mil" | "porcentaje" | "pesos"}}. '
    "Usa solo las claves de campo que se te listan. Los campos Sí/No valen "
    '"si", "no" o "no_aplica". Cada valor numérico es solo el número, sin el símbolo de unidad, y su unidad va en "unidades". '
    "Si un campo no se puede determinar, déjalo en null."
)

MAX_CHARS_CITA_VALOR = 300
SISTEMA = (
    "Eres un analista tributario colombiano que lee acuerdos municipales de impuestos. "
    "Respondes únicamente con lo que dice el texto entregado, sin suponer nada. "
    "Toda cita debe copiarse LITERAL del texto, sin resumir ni corregir: un programa la busca "
    "palabra por palabra en la página que indiques. "
    "Si el bloque no aparece en el texto, responde NO_ENCONTRADO. "
    "Responde solo con un objeto JSON con esta forma exacta: "
    '{"estado": "ENCONTRADO" o "NO_ENCONTRADO", "articulo": "número del artículo", '
    '"pagina": número de la página (el n de === PÁGINA n ===) donde está la cita, '
    '"cita": "texto literal del artículo que regula el bloque", '
    '"campos": {"clave_del_campo": {"valor": "valor", '
    '"unidad": "por_mil" | "porcentaje" | "pesos" | null, '
    '"cita": "texto literal corto que sostiene ESTE valor", "pagina": número de la página de '
    'esa cita, "no_regulado": false}}}. '
    "Usa solo las claves de campo que se te listan. Los campos Sí/No valen "
    '"si", "no" o "no_aplica". Cada valor numérico es solo el número, sin el símbolo de unidad, '
    'y su unidad va en "unidad". '
    f"Cada campo lleva su propia cita (máximo {MAX_CHARS_CITA_VALOR} caracteres): "
    'para "si", la frase que nombra el elemento; para un número, la frase que contiene ese '
    'número tal como está escrito; para "no", el encabezado del artículo que regula el '
    "elemento (por ejemplo «ARTÍCULO 25. SUJETOS PASIVOS») y, si el acuerdo no regula ese tema "
    'en ninguna parte, cita null y "no_regulado": true; para otra, otros o cuál, la frase que '
    "nombra el elemento adicional. No cites un artículo de otro impuesto (predial, "
    "sobretasas, estampillas, etc.). "
    "Si un campo no se puede determinar, déjalo en null."
)


class CampoModelo(BaseModel):
    """Valor de un campo con su propia evidencia (prompt de cita por valor)."""
    model_config = ConfigDict(coerce_numbers_to_str=True)

    valor: str | None = None
    unidad: str | None = None
    cita: str | None = None
    pagina: str | None = None
    no_regulado: bool = False


class RespuestaModelo(BaseModel):
    model_config = ConfigDict(coerce_numbers_to_str=True)

    estado: Literal["ENCONTRADO", "NO_ENCONTRADO"]
    articulo: str | None = None
    pagina: int | None = None
    cita: str | None = None
    # cada campo llega como valor suelto (formato viejo, una cita por bloque) o como objeto con
    # su propia evidencia (`CampoModelo`); se separan en `campos` (valor) y `evidencias`
    campos: dict[str, str | CampoModelo | None] | None = None
    unidades: dict[str, str] | None = None
    # citas por campo sueltas (formato intermedio): cuentan como cita propia del valor
    citas: dict[str, str | None] | None = None
    evidencias: dict[str, CampoModelo] | None = None

    @model_validator(mode="after")
    def _sin_nulos(self):
        self.unidades = dict(self.unidades or {})
        self.citas = {k: v for k, v in (self.citas or {}).items() if v}
        valores: dict[str, str | None] = {}
        evid: dict[str, CampoModelo] = dict(self.evidencias or {})
        for k, v in (self.campos or {}).items():
            if isinstance(v, CampoModelo):
                valores[k] = v.valor
                evid[k] = v
                if v.unidad:
                    self.unidades.setdefault(k, v.unidad)
                if v.cita:
                    self.citas.setdefault(k, v.cita)
            else:
                valores[k] = v
        self.campos = valores
        self.evidencias = evid
        return self


@dataclass
class ResultadoCampo:
    campo_key: str
    rol: str  # "presencia" | "campo"
    valor: str | None
    unidad: str | None
    check_valor: str  # pasa | alerta | falla | no_aplica
    # evidencia del valor y semáforo por valor (verde_verificado)
    cita: str | None = None
    pagina: str = ""
    propia: bool = False  # False: la cita es la del bloque (formato viejo)
    no_regulado: bool = False
    semaforo_valor: str = SIN_EXTRACCION
    motivo_valor: str = ""
    pagina_valor_encontrada: int | None = None


@dataclass
class Extraccion:
    sha256: str
    hoja: str
    bloque_key: str
    estado: str
    articulo: str | None
    pagina: int | None
    cita: str | None
    check_cita: str
    detalle_cita: str
    pagina_encontrada: int | None
    semaforo: str
    estrategia: str
    intentos: int
    paginas_contexto: list[int]
    campos: list[ResultadoCampo]
    uso: llm.Uso  # suma de los intentos, tal como se reportó (incluye respuestas de caché)
    uso_real: llm.Uso | None = None  # solo los intentos que fueron a la red (los que cuestan)
    segundo_intento: bool = False  # se hizo la re-pregunta de bloques no encontrados
    semaforo_base: str | None = None  # color con la regla base, antes del semáforo estricto
    motivo_semaforo: str = ""  # por qué el semáforo estricto bajó el verde (";" entre motivos)
    resumen_bloque: str = SIN_EXTRACCION  # todo_verde | parcial | sin_extraccion (por valor)


def _permitidos(c: Campo) -> list[str] | None:
    if c.valores_permitidos:
        return c.valores_permitidos
    return _SI_NO if c.tipo == "si_no" else None


_SEP_NOMBRE = " · "


def _secciones_tarifa(bloque: Bloque) -> dict[str, list[str]]:
    """Categoría -> nombres de las secciones del bloque (solo bloques de Tarifas por sección)."""
    if bloque.hoja != "Tarifas":
        return {}
    secciones: dict[str, str] = {}
    for c in bloque.campos:
        base = c.key.rsplit(".", 1)[-1]
        if base.endswith(("_minimo", "_maximo")):
            secciones.setdefault(base[:-7], c.nombre.rsplit(_SEP_NOMBRE, 1)[0])
    cats: dict[str, list[str]] = {k: [] for k in (*config.CATEGORIAS_TARIFA_SECCIONES, "servicios")}
    for base, nombre in secciones.items():
        if base.startswith(config.SECCIONES_TARIFA_SIN_CATEGORIA):
            continue
        cat = next((k for k, ini in config.CATEGORIAS_TARIFA_SECCIONES.items()
                    if base.startswith(ini)), "servicios")
        cats[cat].append(nombre)
    return {k: v for k, v in cats.items() if v}


def _instruccion_tarifa_unica(bloque: Bloque) -> str | None:
    """Instrucción de tarifa única por categoría; solo para bloques de Tarifas por sección."""
    cats = _secciones_tarifa(bloque)
    if not cats:
        return None
    L = ["TARIFA ÚNICA POR CATEGORÍA: si el acuerdo establece una sola tarifa para toda una "
         "categoría (industrial, comercial, de servicios o financiera) sin desglosar secciones, "
         "asigna ese valor (mínimo y máximo) a todas las secciones de esa categoría y cita el "
         "texto que la establece. Si una sección no tiene tarifa en el acuerdo, ni propia ni por "
         "categoría, déjala vacía. Secciones de cada categoría:"]
    L += [f"- {k}: {'; '.join(v)}" for k, v in cats.items()]
    L.append("Las secciones de agricultura, minas, electricidad y agua no pertenecen a estas "
             "categorías: dales tarifa solo si el acuerdo las nombra.")
    return "\n".join(L)


def _bloque_pregunta(bloque: Bloque, ejemplos: list[Ejemplo]) -> str:
    L = [f"BLOQUE: {bloque.nombre} (hoja {bloque.hoja})"]
    if bloque.presencia_key:
        L.append(f"- {bloque.presencia_key} [si_no, valores: si, no, no_aplica]: "
                 f"presencia del bloque. Criterio: {bloque.criterio_presencia}")
    for c in bloque.campos:
        perm = _permitidos(c)
        t = c.tipo + (f", unidad: {c.unidad}" if c.unidad else "")
        t += f", valores: {', '.join(perm)}" if perm else ""
        L.append(f"- {c.key} [{t}] {c.nombre}. Criterio: {c.criterio}")
    if ejemplos:
        L.append("EJEMPLOS DE OTROS DOCUMENTOS (cita y valores que puso el equipo):")
        for i, e in enumerate(ejemplos, 1):
            L.append(f"Ejemplo {i}: cita: {e.cita!r}; valores: "
                     f"{json.dumps(e.valores, ensure_ascii=False)}")
    unica = _instruccion_tarifa_unica(bloque)
    if unica:
        L.append(unica)
    L.append("Responde en JSON.")
    return "\n".join(L)


def _paginas_txt(paginas_ctx: dict[int, str]) -> str:
    return "\n\n".join(f"=== PÁGINA {n} ===\n{paginas_ctx[n]}" for n in sorted(paginas_ctx))


def armar_mensajes(bloque: Bloque, paginas_ctx: dict[int, str], ejemplos: list[Ejemplo],
                   estrategia: str, sistema_txt: str | None = None) -> list[dict]:
    """`sistema_txt` por defecto es `SISTEMA` (cita por valor); `SISTEMA_BLOQUE` rearma los
    mensajes de las corridas viejas."""
    pregunta = _bloque_pregunta(bloque, ejemplos)
    sistema = {"role": "system", "content": sistema_txt or SISTEMA}
    if estrategia == "completa":
        return [sistema,
                {"role": "user", "content": _paginas_txt(paginas_ctx)},
                {"role": "user", "content": pregunta}]
    return [sistema, {"role": "user",
                      "content": f"{pregunta}\n\nTEXTO DEL DOCUMENTO:\n{_paginas_txt(paginas_ctx)}"}]


_SUFIJO_UNIDAD = re.compile(r"\s*(%|‰|por\s+mil|x\s*mil|por\s+ciento)\s*$", re.IGNORECASE)


def a_por_mil(valor: str, unidad: str | None) -> str | None:
    valor = str(valor).strip()
    m = _SUFIJO_UNIDAD.search(valor)
    if m:
        valor = valor[:m.start()].strip()
        if unidad is None or unidad == "":
            unidad = "porcentaje" if m.group(0).strip() == "%" else "por_mil"
    if unidad not in (None, "por_mil", "porcentaje"):
        return None
    v = valor_canonico(valor)
    if v is None:
        return None
    try:
        d = Decimal(v)
    except InvalidOperation:
        return None
    if not d.is_finite():
        return None
    if unidad == "porcentaje":
        d *= 10
    s = format(d, "f")
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return "0" if s in ("", "-0") else s


def pedido_segundo_intento(bloque: Bloque) -> str:
    """Mensaje de la re-pregunta para un bloque que el modelo dio por no encontrado."""
    palabras = ", ".join(bloque.palabras_clave[:MAX_PALABRAS_SEGUNDO_INTENTO])
    adicional = f" Palabras del bloque: {palabras}." if palabras else ""
    return (
        "Respondiste NO_ENCONTRADO. Antes de darlo por ausente, vuelve a buscar el bloque en "
        "TODO el texto del documento, ahora también donde no es el artículo principal: "
        "parágrafos de los artículos de tarifas, artículos de matrícula, registro o declaración, "
        "artículos de autorización legal, disposiciones generales y transitorias. Amplía las "
        "palabras clave con sinónimos y otras formas de decirlo." + adicional + " Si encuentras "
        "el elemento, responde ENCONTRADO con la cita LITERAL del texto (se verifica igual que "
        "siempre); si de verdad no está en ninguna parte del documento, responde NO_ENCONTRADO. "
        "Responde en JSON.")


def _sumar(a: llm.Uso, b: llm.Uso) -> llm.Uso:
    return llm.Uso(a.entrada + b.entrada, a.cache + b.cache, a.salida + b.salida,
                   a.segundos + b.segundos)


def _interpretar(r: llm.Respuesta) -> RespuestaModelo | None:
    if r.finish_reason != "stop" or not r.texto.strip():
        return None
    try:
        return RespuestaModelo.model_validate_json(r.texto)
    except ValidationError:
        return None


def _claves(bloque: Bloque) -> list[tuple[str, str, Campo | None]]:
    cl: list[tuple[str, str, Campo | None]] = []
    if bloque.presencia_key:
        cl.append((bloque.presencia_key, "presencia", None))
    cl += [(c.key, "campo", c) for c in bloque.campos]
    return cl


def _campo(key: str, rol: str, c: Campo | None, resp: RespuestaModelo,
           pag_txt: str | None) -> ResultadoCampo:
    crudo = resp.campos.get(key)
    if crudo is None or not str(crudo).strip():
        return ResultadoCampo(key, rol, None, None, "no_aplica")
    canon = valor_canonico(str(crudo))
    tipo = c.tipo if c else "si_no"
    perm = _permitidos(c) if c else _SI_NO
    unidad_ini = resp.unidades.get(key) or (c.unidad if c else None)
    if perm is not None and canon not in perm:
        return ResultadoCampo(key, rol, None, None, "falla")
    if tipo != "numero":
        return ResultadoCampo(key, rol, canon, None, "pasa" if perm else "no_aplica")
    if canon == "no_aplica":
        return ResultadoCampo(key, rol, canon, None, "no_aplica")
    if a_por_mil(str(crudo), None) is None:  # no es un número
        return ResultadoCampo(key, rol, None, unidad_ini, "falla")
    check = verificar_valor_en_pagina(str(crudo), pag_txt)["resultado"]
    if c is not None and c.unidad == "por_mil":
        pm = a_por_mil(str(crudo), unidad_ini)
        if pm is None:  # pesos u otra unidad no comparable
            return ResultadoCampo(key, rol, None, unidad_ini, "alerta")
        return ResultadoCampo(key, rol, pm, "por_mil", check)
    return ResultadoCampo(key, rol, canon, unidad_ini, check)


def extraer_bloque(bloque: Bloque, paginas: dict[int, str | None], cliente: llm.Cliente,
                   ejemplos: list[Ejemplo], citas_ref: list[str],
                   estrategia: str = "localizada", sha256: str = "",
                   segundo_intento: bool = False) -> Extraccion:
    """`segundo_intento` solo vale para la estrategia `completa`: si el modelo responde
    NO_ENCONTRADO, se le re-pregunta con el documento ya en contexto (mensajes del primer
    intento intactos, así su caché no cambia) y la cita se verifica igual."""
    uso = llm.Uso(0, 0, 0, 0.0)
    uso_real = llm.Uso(0, 0, 0, 0.0)
    claves = _claves(bloque)
    segundo_intento = segundo_intento and estrategia == "completa"
    hizo_segundo = False

    def rojo(detalle: str, check: str, intentos: int, ctx: list[int],
             resp: RespuestaModelo | None = None, enc: int | None = None) -> Extraccion:
        return Extraccion(
            sha256, bloque.hoja, bloque.key, "NO_ENCONTRADO",
            resp.articulo if resp else None, resp.pagina if resp else None,
            resp.cita if resp else None, check, detalle, enc, "rojo", estrategia,
            intentos, ctx,
            [ResultadoCampo(k, rol, None, None, "no_aplica") for k, rol, _ in claves], uso,
            uso_real, hizo_segundo)

    if not any(t and t.strip() for t in paginas.values()):
        return rojo(SIN_TEXTO, "no_aplica", 0, [])
    nums = ESTRATEGIAS[estrategia](paginas, citas_ref, bloque.palabras_clave, bloque.key)
    ctx = {n: paginas[n] for n in nums if paginas.get(n)}
    mensajes = armar_mensajes(bloque, ctx, ejemplos, estrategia)

    intentos = 0
    resp: RespuestaModelo | None = None
    ver = None
    hallada = False
    limite = 2
    while intentos < limite and not hallada:
        intentos += 1
        r = cliente.completar(mensajes, max_tokens=config.MAX_TOKENS_EXTRACCION)
        uso = _sumar(uso, r.uso)
        if not r.desde_cache:
            uso_real = _sumar(uso_real, r.uso)
        resp = _interpretar(r)
        if resp is None:
            if intentos < limite:
                mensajes = mensajes + [{"role": "user", "content": (
                    "Tu respuesta no fue un JSON válido o quedó cortada. Responde de nuevo "
                    "con un JSON válido y más corto, solo con la cita necesaria.")}]
                continue
            return rojo(SIN_RESPUESTA, "falla", intentos, nums)
        if resp.estado == "NO_ENCONTRADO":
            if segundo_intento and not hizo_segundo:
                hizo_segundo = True
                limite = intentos + 2  # la re-pregunta y un reintento de cita
                mensajes = mensajes + [
                    {"role": "assistant", "content": r.texto},
                    {"role": "user", "content": pedido_segundo_intento(bloque)}]
                continue
            return rojo(MODELO_NO_ENCONTRO, "no_aplica", intentos, nums, resp)
        pag = "" if resp.pagina is None else str(resp.pagina)
        ver = verificar_cita(resp.cita, pag, paginas)
        hallada = ver.pagina_encontrada is not None and ver.estado in (
            _ENCONTRADA | {"pagina_invalida"})
        if not hallada and intentos < limite:
            mensajes = mensajes + [
                {"role": "assistant", "content": r.texto},
                {"role": "user", "content": f"La cita no aparece literal en la página {pag or 'indicada'}. "
                                            "Cópiala exactamente del texto o responde NO_ENCONTRADO."}]
    assert resp is not None and ver is not None
    if not hallada:
        return rojo(ver.check["detalle"], ver.check["resultado"], intentos, nums, resp,
                    ver.pagina_encontrada)

    base = ver.pagina_encontrada
    pag_txt = None
    if base is not None and (paginas.get(base) is not None or paginas.get(base + 1) is not None):
        pag_txt = (paginas.get(base) or "") + "\n" + (paginas.get(base + 1) or "")
    campos = [_campo(k, rol, c, resp, pag_txt) for k, rol, c in claves]
    for rc, (_, _, c) in zip(campos, claves):
        _semaforo_valor(rc, c, bloque, resp, paginas)
    alerta = any(c.check_valor in ("alerta", "falla") for c in campos)
    verde = ver.estado == "pasa" and not ver.entre_paginas and not alerta
    base = "verde" if verde else "amarillo"
    motivos: list[str] = []
    if verde:  # semáforo estricto: soporte de cada `si` y cita del ICA
        motivos = motivos_bloque(bloque, {c.campo_key: c.valor for c in campos}, resp.cita,
                                 ver.pagina_encontrada, paginas,
                                 citas_campo={k: v for k, v in resp.citas.items() if v})
    return Extraccion(
        sha256, bloque.hoja, bloque.key, "ENCONTRADO", resp.articulo, resp.pagina, resp.cita,
        ver.check["resultado"], ver.check["detalle"], ver.pagina_encontrada,
        "amarillo" if motivos else base, estrategia, intentos, nums, campos, uso, uso_real,
        hizo_segundo, base, ";".join(motivos),
        resumen_bloque([c.semaforo_valor for c in campos], True))


def _semaforo_valor(rc: ResultadoCampo, campo: Campo | None, bloque: Bloque,
                    resp: RespuestaModelo, paginas: dict[int, str | None]) -> None:
    """Evidencia y color del valor: su cita propia o, si no la trae, la del bloque."""
    ev = resp.evidencias.get(rc.campo_key)
    propia = resp.citas.get(rc.campo_key)
    if propia:
        pag = ev.pagina if ev is not None and ev.pagina else resp.pagina
        rc.cita, rc.pagina, rc.propia = propia, "" if pag is None else str(pag), True
    else:
        rc.cita = resp.cita
        rc.pagina = "" if resp.pagina is None else str(resp.pagina)
    rc.no_regulado = bool(ev and ev.no_regulado)
    d = decidir(campo, bloque, Evidencia(rc.valor, rc.cita, rc.pagina, rc.propia,
                                         rc.no_regulado, resp.cita,
                                         "" if resp.pagina is None else str(resp.pagina)),
                paginas)
    rc.semaforo_valor, rc.motivo_valor, rc.pagina_valor_encontrada = (
        d.semaforo, d.motivo, d.pagina_encontrada)
