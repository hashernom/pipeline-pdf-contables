import json

import pytest

from motor.catalogo import Bloque, Campo
from motor.extractor import (SISTEMA, SISTEMA_BLOQUE, RespuestaModelo, a_por_mil, armar_mensajes,
                             extraer_bloque)
from motor.llm import Cliente

SP = "elementos_del_tributo.sujeto_pasivos.persona_natural"
bloque_sp = Bloque(
    key="sujeto_pasivos", nombre="Sujeto pasivo", hoja="Elementos",
    columnas={"art": "A", "pag": "B", "cita": "C", "presencia": "D"},
    palabras_clave=["sujetos pasivos"], presencia_key="elementos_del_tributo.sujeto_pasivos.presencia",
    criterio_presencia="si el acuerdo define sujetos pasivos",
    campos=[Campo(key=SP, nombre="Persona natural", columna="E", tipo="si_no",
                  valores_permitidos=["si", "no", "no_aplica"], criterio="si nombra personas naturales")])
bloque_tarifa = Bloque(
    key="tarifas", nombre="Tarifas", hoja="Tarifas",
    columnas={"art": "A", "pag": "B", "cita": "C"}, palabras_clave=[], presencia_key=None,
    campos=[Campo(key="t.comercio", nombre="Comercio", columna="E", tipo="numero",
                  unidad="por_mil", criterio="tarifa de comercio")])

P = {1: "portada",
     2: "ARTICULO 5. Son sujetos pasivos del impuesto de industria y comercio las personas naturales y juridicas",
     3: None}
CITA_OK = "Son sujetos pasivos del impuesto de industria y comercio las personas naturales"


def ok_json(pagina=2, cita=CITA_OK, campos=None, estado="ENCONTRADO", **extra):
    d = {"estado": estado, "articulo": "5", "pagina": pagina, "cita": cita,
         "campos": campos if campos is not None else {SP: "si"}}
    d.update(extra)
    return json.dumps(d)


def cli(tmp_path, texto, repetir=False, finish="stop"):
    llamadas = []

    def t(req):
        llamadas.append(req)
        return {"texto": texto, "finish_reason": finish,
                "uso": {"entrada": 10, "cache": 2, "salida": 5}}
    c = Cliente(tmp_path, transporte=t)
    c.llamadas = llamadas
    return c


def test_cita_real_queda_verde(tmp_path):
    e = extraer_bloque(bloque_sp, P, cli(tmp_path, ok_json()), [], [])
    assert e.estado == "ENCONTRADO" and e.semaforo == "verde" and e.intentos == 1
    assert {c.campo_key: c.valor for c in e.campos}[SP] == "si"
    assert e.uso.salida == 5


def test_cita_inventada_reintenta_y_queda_no_encontrado(tmp_path):
    c = cli(tmp_path, ok_json(cita="El municipio exonera a todas las plataformas digitales del pago"))
    e = extraer_bloque(bloque_sp, P, c, [], [])
    assert e.estado == "NO_ENCONTRADO" and e.semaforo == "rojo" and e.intentos == 2
    assert all(c.valor is None for c in e.campos)
    assert e.uso.salida == 10 and len(c.llamadas) == 2
    assert c.llamadas[1]["messages"][-1]["content"].startswith("La cita no aparece literal en la página 2")
    assert c.llamadas[1]["messages"][-2]["role"] == "assistant"


@pytest.mark.parametrize("texto,finish", [("   ", "stop"), ("no es json", "stop"),
                                            ('{"estado": "ENCON', "length")])
def test_json_invalido_o_cortado_no_revienta(tmp_path, texto, finish):
    e = extraer_bloque(bloque_sp, P, cli(tmp_path, texto, finish=finish), [], [])
    assert e.estado == "NO_ENCONTRADO" and e.semaforo == "rojo"
    assert e.detalle_cita == "El modelo no devolvió una respuesta válida"
    assert e.intentos == 2


def test_pagina_fuera_de_rango(tmp_path):
    e = extraer_bloque(bloque_sp, P, cli(tmp_path, ok_json(pagina=99)), [], [])
    assert e.estado == "ENCONTRADO" and e.semaforo == "amarillo"
    assert e.pagina_encontrada == 2 and e.intentos == 1


def test_pagina_fuera_de_rango_sin_hallazgo(tmp_path):
    e = extraer_bloque(bloque_sp, P, cli(tmp_path, ok_json(pagina=99, cita="texto totalmente ajeno al documento entregado aqui")), [], [])
    assert e.estado == "NO_ENCONTRADO" and e.intentos == 2


def test_clave_desconocida_se_descarta(tmp_path):
    e = extraer_bloque(bloque_sp, P, cli(tmp_path, ok_json(campos={SP: "si", "inventada": "si"})), [], [])
    assert "inventada" not in {c.campo_key for c in e.campos}


def test_valor_fuera_de_permitidos(tmp_path):
    e = extraer_bloque(bloque_sp, P, cli(tmp_path, ok_json(campos={SP: "quizas"})), [], [])
    c = next(c for c in e.campos if c.campo_key == SP)
    assert c.valor is None and c.check_valor == "falla" and e.semaforo == "amarillo"


def test_presencia_es_un_campo_mas(tmp_path):
    pk = bloque_sp.presencia_key
    e = extraer_bloque(bloque_sp, P, cli(tmp_path, ok_json(campos={SP: "si", pk: "Sí"})), [], [])
    c = next(c for c in e.campos if c.campo_key == pk)
    assert c.rol == "presencia" and c.valor == "si"


def test_documento_sin_texto_no_llama(tmp_path):
    def t(req):
        raise AssertionError("no debe llamar")
    e = extraer_bloque(bloque_sp, {1: None, 2: "  "}, Cliente(tmp_path, transporte=t), [], [])
    assert e.estado == "NO_ENCONTRADO" and e.intentos == 0 and e.semaforo == "rojo"


def test_tarifa_porcentaje_a_por_mil():
    assert a_por_mil("0.5", "porcentaje") == "5" and a_por_mil("4,5", "por_mil") == "4.5"
    assert a_por_mil("100000", "pesos") is None and a_por_mil("7", None) == "7"


def test_tarifa_se_verifica_en_pagina_y_siguiente(tmp_path):
    pag = {1: "ARTICULO 9. Tarifas del impuesto de industria y comercio segun la actividad economica", 2: "comercio 0,5 por ciento"}
    cita = "Tarifas del impuesto de industria y comercio segun la actividad economica"
    txt = json.dumps({"estado": "ENCONTRADO", "pagina": 1, "cita": cita, "articulo": "9",
                      "campos": {"t.comercio": "0,5", "otra": "1"}, "unidades": {"t.comercio": "porcentaje"}})
    e = extraer_bloque(bloque_tarifa, pag, cli(tmp_path, txt), [], [])
    c = e.campos[0]
    assert c.valor == "5" and c.check_valor == "pasa" and e.semaforo == "verde"


def test_tarifa_ausente_en_pagina_es_amarillo(tmp_path):
    pag = {1: "ARTICULO 9. Tarifas del impuesto de industria y comercio segun la actividad economica"}
    cita = "Tarifas del impuesto de industria y comercio segun la actividad economica"
    txt = json.dumps({"estado": "ENCONTRADO", "pagina": 1, "cita": cita,
                      "campos": {"t.comercio": "8"}, "unidades": {"t.comercio": "por_mil"}})
    e = extraer_bloque(bloque_tarifa, pag, cli(tmp_path, txt), [], [])
    assert e.campos[0].check_valor == "alerta" and e.semaforo == "amarillo"


def test_completa_pone_paginas_primero():
    m = armar_mensajes(bloque_sp, {2: "x"}, [], "completa")
    assert "=== PÁGINA 2 ===" in m[1]["content"] and bloque_sp.nombre in m[2]["content"]
    assert "JSON" in m[0]["content"]


def test_localizada_un_solo_mensaje_usuario():
    m = armar_mensajes(bloque_sp, {2: "x"}, [], "localizada")
    assert len(m) == 2 and "=== PÁGINA 2 ===" in m[1]["content"] and SP in m[1]["content"]


def test_numeros_sin_comillas_se_aceptan(tmp_path):
    txt = ('{"estado": "ENCONTRADO", "articulo": 5, "pagina": 2, "cita": "%s", '
           '"campos": {"%s": "si"}}' % (CITA_OK, SP))
    e = extraer_bloque(bloque_sp, P, cli(tmp_path, txt), [], [])
    assert e.estado == "ENCONTRADO" and e.articulo == "5"
    r = RespuestaModelo.model_validate_json(
        '{"estado":"ENCONTRADO","campos":{"t.comercio":5},"unidades":{"t.comercio":1}}')
    assert r.campos["t.comercio"] == "5"


@pytest.mark.parametrize("v,u,esperado", [("0,5%", None, "5"), ("5 por mil", None, "5"),
                                          ("4,5 ‰", None, "4.5"), ("0,5 %", "porcentaje", "5")])
def test_a_por_mil_con_simbolo(v, u, esperado):
    assert a_por_mil(v, u) == esperado


def test_recupera_en_el_reintento(tmp_path):
    malo = ok_json(cita="El municipio exonera a todas las plataformas digitales del pago")
    textos = [malo, ok_json()]
    llamadas = []

    def t(req):
        llamadas.append(req)
        return {"texto": textos[len(llamadas) - 1], "finish_reason": "stop",
                "uso": {"entrada": 1, "cache": 0, "salida": 1}}
    e = extraer_bloque(bloque_sp, P, Cliente(tmp_path, transporte=t), [], [])
    assert e.estado == "ENCONTRADO" and e.semaforo == "verde" and e.intentos == 2


def test_reintento_sin_pagina_dice_indicada(tmp_path):
    c = cli(tmp_path, ok_json(pagina=None, cita="texto totalmente ajeno al documento entregado aqui"))
    extraer_bloque(bloque_sp, P, c, [], [])
    assert "en la página indicada." in c.llamadas[1]["messages"][-1]["content"]


def test_uso_real_excluye_respuestas_de_cache(tmp_path):
    c = cli(tmp_path, ok_json())
    e1 = extraer_bloque(bloque_sp, P, c, [], [])
    e2 = extraer_bloque(bloque_sp, P, c, [], [])
    assert e1.uso_real.salida == 5 and e2.uso.salida == 5 and e2.uso_real.salida == 0


def test_extraer_bloque_pasa_la_clave_del_bloque_a_la_estrategia(monkeypatch):
    from motor import extractor
    vistos = []

    def falsa(paginas, citas, claves, bloque_key=None):
        vistos.append(bloque_key)
        return [1]
    monkeypatch.setitem(extractor.ESTRATEGIAS, "localizada", falsa)
    bloque = Bloque(key="b.k", nombre="B", hoja="H", columnas={}, palabras_clave=[],
                    presencia_key="b.k.p", criterio_presencia="c", campos=[])

    class Nada:
        def completar(self, m, max_tokens=4000):
            raise RuntimeError("fin")
    with pytest.raises(RuntimeError):
        extractor.extraer_bloque(bloque, {1: "texto"}, Nada(), [], [], "localizada", "s")
    assert vistos == ["b.k"]


def test_campos_y_unidades_nulos_no_rompen(tmp_path):
    texto = json.dumps({"estado": "ENCONTRADO", "articulo": "5", "pagina": 2, "cita": CITA_OK,
                        "campos": None, "unidades": None})
    e = extraer_bloque(bloque_sp, P, cli(tmp_path, texto), [], [])
    assert e.estado == "ENCONTRADO" and e.intentos == 1
    assert all(c.valor is None for c in e.campos)


# --- pedido de Tarifas: tarifa única por categoría ------------------------------------------
import hashlib  # noqa: E402

from motor import config  # noqa: E402
from motor.muestras import Ejemplo  # noqa: E402


def _bloque_secciones():
    def c(base, nombre):
        return [Campo(key=f"t.{base}_{s}", nombre=f"{nombre} · {n}", columna="E", tipo="numero",
                      unidad="por_mil", criterio="la tarifa") for s, n in
                (("minimo", "Mínimo"), ("maximo", "Máximo"))]
    campos = (c("industrias_manufactureras", "Industrias manufactureras")
              + c("comercio_al_por_mayor_y_menor", "Comercio al por mayor y menor")
              + c("actividades_financieras_y_de_seguros", "Actividades financieras y de seguros")
              + c("educacion", "Educación") + c("construccion", "Construcción")
              + c("explotacion_de_minas_y_canteras", "Explotación de minas y canteras"))
    return Bloque(key="t", nombre="Tarifas", hoja="Tarifas",
                  columnas={"art": "A", "pag": "B", "cita": "C"}, campos=campos)


def test_pedido_de_tarifas_incluye_tarifa_unica_por_categoria():
    m = armar_mensajes(_bloque_secciones(), {1: "x"}, [], "completa")
    pedido = m[-1]["content"]
    assert "TARIFA ÚNICA POR CATEGORÍA" in pedido
    assert "- industrial: Industrias manufactureras" in pedido
    assert "- servicios: Educación; Construcción" in pedido
    assert "Explotación de minas y canteras;" not in pedido  # sin categoría
    assert pedido.endswith("Responde en JSON.")
    assert m[0]["content"] == armar_mensajes(bloque_sp, {1: "x"}, [], "completa")[0]["content"]


def test_pedido_de_otras_hojas_y_de_tarifas_sin_secciones_no_cambia():
    # bloque_tarifa no tiene campos _minimo/_maximo: nada de la instrucción
    assert "TARIFA ÚNICA" not in armar_mensajes(bloque_tarifa, {1: "x"}, [], "completa")[-1]["content"]
    assert "TARIFA ÚNICA" not in armar_mensajes(bloque_sp, {1: "x"}, [], "localizada")[-1]["content"]


# --- segundo intento para bloques que el modelo dio por no encontrados ---
NO_ENC = json.dumps({"estado": "NO_ENCONTRADO"})


def cli_seq(tmp_path, textos):
    llamadas, it = [], iter(textos)

    def t(req):
        llamadas.append(req)
        return {"texto": next(it), "finish_reason": "stop",
                "uso": {"entrada": 10, "cache": 2, "salida": 5}}
    c = Cliente(tmp_path, transporte=t)
    c.llamadas = llamadas
    return c


def test_segundo_intento_apagado_por_defecto_no_cambia_nada(tmp_path):
    c = cli_seq(tmp_path, [NO_ENC])
    e = extraer_bloque(bloque_sp, P, c, [], [], "completa")
    assert e.estado == "NO_ENCONTRADO" and e.intentos == 1 and not e.segundo_intento
    assert len(c.llamadas) == 1


def test_segundo_intento_no_altera_los_mensajes_del_primero(tmp_path):
    a, b = cli_seq(tmp_path / "a", [NO_ENC]), cli_seq(tmp_path / "b", [NO_ENC, NO_ENC])
    extraer_bloque(bloque_sp, P, a, [], [], "completa")
    extraer_bloque(bloque_sp, P, b, [], [], "completa", segundo_intento=True)
    assert a.llamadas[0]["messages"] == b.llamadas[0]["messages"]
    assert Cliente._clave(a.llamadas[0]) == Cliente._clave(b.llamadas[0])  # misma caché


def test_segundo_intento_encuentra_y_suma_el_uso(tmp_path):
    c = cli_seq(tmp_path, [NO_ENC, ok_json()])
    e = extraer_bloque(bloque_sp, P, c, [], [], "completa", segundo_intento=True)
    assert e.estado == "ENCONTRADO" and e.semaforo == "verde"
    assert e.intentos == 2 and e.segundo_intento and len(c.llamadas) == 2
    assert e.uso.salida == 10 and e.uso_real.salida == 10  # el costo cuenta las dos llamadas
    m1, m2 = c.llamadas[0]["messages"], c.llamadas[1]["messages"]
    assert m2[:len(m1)] == m1
    assert m2[-2] == {"role": "assistant", "content": NO_ENC}
    assert m2[-1]["role"] == "user" and "parágrafos de los artículos de tarifas" in m2[-1]["content"]
    assert "sujetos pasivos" in m2[-1]["content"]  # palabras clave del bloque


def test_segundo_intento_sigue_verificando_la_cita(tmp_path):
    inventada = ok_json(cita="El municipio exonera a todas las plataformas digitales del pago")
    c = cli_seq(tmp_path, [NO_ENC, inventada, inventada])
    e = extraer_bloque(bloque_sp, P, c, [], [], "completa", segundo_intento=True)
    assert e.estado == "NO_ENCONTRADO" and e.semaforo == "rojo" and e.segundo_intento
    assert e.intentos == 3 and len(c.llamadas) == 3
    assert c.llamadas[2]["messages"][-1]["content"].startswith("La cita no aparece literal")
    # una cita inventada no se acepta aunque venga del segundo intento
    assert all(x.valor is None for x in e.campos)


def test_segundo_intento_que_vuelve_a_no_encontrar_queda_rojo(tmp_path):
    c = cli_seq(tmp_path, [NO_ENC, NO_ENC])
    e = extraer_bloque(bloque_sp, P, c, [], [], "completa", segundo_intento=True)
    assert e.estado == "NO_ENCONTRADO" and e.intentos == 2 and e.segundo_intento
    assert e.detalle_cita == "El modelo no encontró el bloque" and len(c.llamadas) == 2


def test_segundo_intento_solo_en_completa_y_con_texto(tmp_path):
    c = cli_seq(tmp_path, [NO_ENC])
    e = extraer_bloque(bloque_sp, P, c, [], [], "localizada", segundo_intento=True)
    assert e.intentos == 1 and not e.segundo_intento and len(c.llamadas) == 1

    def t(req):
        raise AssertionError("no debe llamar")
    e = extraer_bloque(bloque_sp, {1: None}, Cliente(tmp_path / "x", transporte=t), [], [],
                       "completa", segundo_intento=True)
    assert e.intentos == 0 and not e.segundo_intento


# Huella por bloque de los mensajes de los bloques que NO son de Tarifas, calculada con el código
# anterior al cambio: si cambia, la caché en disco de ese bloque se invalida y se paga de nuevo.
# Estos bloques deben seguir idénticos.
HUELLAS_BLOQUES_SIN_CAMBIO = {
    "elementos_del_tributo.sujeto_activo":
        "88ed1f017ad7aa05383f07d0d8eb519ee9c46fe643727c5293cf8f518e5562b5",
    "elementos_del_tributo.hecho_imponible":
        "0acbb0456a8c4324504c3e0864ef73d5cce4fa8ee957baca4a4ca56614a8061a",
    "elementos_del_tributo.periodo_gravable":
        "aaaa0c2f13c066f5292c8b21637969e33d0afa63431e36a5205dee2bdae17ba2",
    "elementos_del_tributo.evidencia_de_la_disminucion_de_la_base_gravable":
        "1d74c9f15198f33575117132129e1e4db9033c5710484f57f657bcfbd04bde22",
    # base_gravable se revirtió a su estado anterior por evidencia de `ajuste`
    "elementos_del_tributo.base_gravable":
        "0af3ac497552cade8a2fe0f94cb54e37273d4ca54acd073376e4d01b47a6789d",
    "elementos_del_tributo.actividades_ocasionales":
        "97c17e8fcf837a609fa821a29719858f1eee57a24fabed7f444be7c437128c50",
    "actividades_no_sujetas.contribuyentes_que_realicen_actividades_no_sujetas_estan_obligados_a":
        "2bdd8a2818392eeb5f4b9bf5dcc28429cad56abb8aad5960687ec4a09998c5f3",
}
# Bloques cuyos criterios cambiaron A PROPÓSITO el 29 nov 2026 (desambiguación de criterios y
# tipos según docs/informes/validacion-elementos-no-sujetas.md): su caché se paga de nuevo.
BLOQUES_CAMBIADOS_A_PROPOSITO = {
    "elementos_del_tributo.sujeto_pasivos",
    "elementos_del_tributo.hecho_generador",
    "elementos_del_tributo.causacion_del_ingreso_para_el_ica",
    "elementos_del_tributo.causacion_de_los_servicios_publicos_domiciliarios_para_el_ica",
    "elementos_del_tributo.base_gravable_especial",
    "elementos_del_tributo.base_presunta_minima",
    "elementos_del_tributo.anticipo",
    "actividades_no_sujetas.actividades_no_sujetas",
}
HUELLA_ECOMMERCE = "3dc5a26d190fd9bd106b14b6c47330ee548a10ae92ff075c041935755579576c"


def _huella_bloque(b, estrategias=("completa", "localizada")) -> str:
    h = hashlib.sha256()
    for est in estrategias:
        e = [Ejemplo("s", "cita x", {b.campos[0].key: "si"})] if b.campos else []
        m = armar_mensajes(b, {1: "pagina uno", 2: "dos"}, e, est, SISTEMA_BLOQUE)
        h.update(json.dumps(m, ensure_ascii=False, sort_keys=True).encode())
    return h.hexdigest()


def test_mensajes_de_otros_bloques_no_cambian_con_el_catalogo_real():
    from motor.catalogo import cargar_yaml
    cat = cargar_yaml(config.CATALOGO)
    no_tarifas = {b.key: b for b in cat.bloques if b.hoja != "Tarifas"}
    # todo bloque que no es de Tarifas está en una de las dos listas (un bloque nuevo obliga a decidir)
    assert set(no_tarifas) == set(HUELLAS_BLOQUES_SIN_CAMBIO) | BLOQUES_CAMBIADOS_A_PROPOSITO
    for key, huella in HUELLAS_BLOQUES_SIN_CAMBIO.items():
        assert _huella_bloque(no_tarifas[key]) == huella, key
    h2 = hashlib.sha256()
    for est in ("completa", "localizada"):
        b = next(b for b in cat.bloques if b.key == config.BLOQUES_TABLA[1])
        m = armar_mensajes(b, {1: "p"}, [], est, SISTEMA_BLOQUE)
        h2.update(json.dumps(m, ensure_ascii=False, sort_keys=True).encode())
    assert h2.hexdigest() == HUELLA_ECOMMERCE


# ---- cita por valor (Hito 1) ----

P_VALOR = {1: "portada",
           2: "IMPUESTO DE INDUSTRIA Y COMERCIO\nARTICULO 5. SUJETOS PASIVOS. Son sujetos pasivos "
              "del impuesto de industria y comercio las personas naturales y juridicas"}
SP_BLOQUE = "elementos_del_tributo.sujeto_pasivos.presencia"


def test_el_prompt_pide_cita_por_valor_y_el_viejo_se_conserva():
    m = armar_mensajes(bloque_sp, {2: "x"}, [], "completa")
    assert m[0]["content"] == SISTEMA and "no_regulado" in SISTEMA
    assert "no_regulado" not in SISTEMA_BLOQUE
    assert armar_mensajes(bloque_sp, {2: "x"}, [], "completa", SISTEMA_BLOQUE)[0]["content"] \
        == SISTEMA_BLOQUE


def test_respuesta_con_evidencia_por_campo():
    r = RespuestaModelo.model_validate_json(json.dumps({
        "estado": "ENCONTRADO", "cita": "c", "pagina": 2,
        "campos": {SP: {"valor": "si", "cita": "las personas naturales", "pagina": 2},
                   "t.x": {"valor": 7, "unidad": "por_mil", "cita": "7 por mil"},
                   "o.y": {"valor": "no", "cita": None, "no_regulado": True},
                   "viejo": "no"}}))
    assert r.campos == {SP: "si", "t.x": "7", "o.y": "no", "viejo": "no"}
    assert r.unidades == {"t.x": "por_mil"}
    assert r.citas == {SP: "las personas naturales", "t.x": "7 por mil"}
    assert r.evidencias["o.y"].no_regulado and r.evidencias[SP].pagina == "2"


def test_extractor_semaforo_por_valor_con_cita_propia(tmp_path):
    texto = json.dumps({"estado": "ENCONTRADO", "articulo": "5", "pagina": 2,
                        "cita": "Son sujetos pasivos del impuesto de industria y comercio",
                        "campos": {SP: {"valor": "si", "pagina": 2,
                                        "cita": "Son sujetos pasivos del impuesto de industria y "
                                                "comercio las personas naturales"},
                                   SP_BLOQUE: {"valor": "si", "pagina": 2,
                                               "cita": "Son sujetos pasivos del impuesto"}}})
    e = extraer_bloque(bloque_sp, P_VALOR, cli(tmp_path, texto), [], [])
    por = {c.campo_key: c for c in e.campos}
    assert por[SP].semaforo_valor == "verde" and por[SP].propia
    assert por[SP].pagina_valor_encontrada == 2
    assert por[SP_BLOQUE].semaforo_valor == "verde"
    assert e.resumen_bloque == "todo_verde"


def test_extractor_formato_viejo_presta_la_cita_del_bloque(tmp_path):
    cita = "Son sujetos pasivos del impuesto de industria y comercio las personas naturales"
    e = extraer_bloque(bloque_sp, P_VALOR, cli(tmp_path, ok_json(cita=cita)), [], [])
    sp = {c.campo_key: c for c in e.campos}[SP]
    assert not sp.propia and sp.cita == cita and sp.semaforo_valor == "verde"
    # la presencia no vino en la respuesta: sin valor, amarillo; el bloque queda parcial
    assert {c.campo_key: c for c in e.campos}[SP_BLOQUE].motivo_valor == "sin_valor"
    assert e.resumen_bloque == "parcial"


def test_extractor_valor_con_cita_inventada_es_amarillo(tmp_path):
    texto = json.dumps({"estado": "ENCONTRADO", "articulo": "5", "pagina": 2,
                        "cita": "Son sujetos pasivos del impuesto de industria y comercio",
                        "campos": {SP: {"valor": "si", "pagina": 2,
                                        "cita": "las personas naturales pagan doble tarifa"}}})
    e = extraer_bloque(bloque_sp, P_VALOR, cli(tmp_path, texto), [], [])
    sp = {c.campo_key: c for c in e.campos}[SP]
    assert sp.semaforo_valor == "amarillo" and sp.motivo_valor.startswith("cita_no_verificada")
    assert e.intentos == 1  # la cita del valor no provoca reintento (no cuesta llamadas)


def test_bloque_no_encontrado_queda_sin_extraccion(tmp_path):
    e = extraer_bloque(bloque_sp, P_VALOR, cli(tmp_path, ok_json(estado="NO_ENCONTRADO")), [], [])
    assert e.resumen_bloque == "sin_extraccion"
    assert all(c.semaforo_valor == "sin_extraccion" for c in e.campos)
