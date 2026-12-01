import csv
import json

from motor.catalogo import Bloque, Campo, Catalogo
from motor.extractor import extraer_bloque
from motor.llm import Cliente
from motor.semaforo_estricto import (concepto_presente, conceptos, motivos_bloque,
                                     recalcular_csv, tributo_ajeno, ubicar)

PRE = "elementos_del_tributo.sujeto_pasivos"


def _c(sufijo, nombre, tipo="si_no"):
    return Campo(key=f"{PRE}.{sufijo}", nombre=nombre, columna="X", tipo=tipo)


BLOQUE = Bloque(
    key=PRE, nombre="Sujeto pasivo", hoja="Elementos del tributo",
    columnas={"art": "A", "pag": "B", "cita": "C", "presencia": "D"},
    presencia_key=f"{PRE}.presencia",
    campos=[_c("persona_natural", "Persona Natural"), _c("consorcios", "Consorcios"),
            _c("sociedad_de_hecho", "Sociedad de Hecho"), _c("otros", "Otros"),
            _c("cual", "¿Cuál?", "texto_libre")])
K = {s: f"{PRE}.{s}" for s in ("persona_natural", "consorcios", "sociedad_de_hecho", "otros",
                               "cual", "presencia")}

ICA = {
    1: "CAPÍTULO I\nIMPUESTO PREDIAL UNIFICADO\nARTÍCULO 3. SUJETO PASIVO. Son sujetos pasivos "
       "del impuesto predial las personas naturales, los consorcios y las sociedades de hecho.",
    2: "CAPÍTULO II\nIMPUESTO DE INDUSTRIA Y COMERCIO\n"
       "ARTÍCULO 10. SUJETO PASIVO. Son sujetos pasivos del impuesto de industria y comercio\n"
       "las personas naturales y juridicas y los consorcios que realicen el hecho generador.\n"
       "ARTÍCULO 11. HECHO GENERADOR. El hecho generador es la realización de actividades.",
    3: "ARTÍCULO 12. BASE GRAVABLE. La base gravable son los ingresos brutos del periodo.",
}
CITA_ICA = "Son sujetos pasivos del impuesto de industria y comercio"
CITA_PREDIAL = "Son sujetos pasivos del impuesto predial las personas naturales"


# ---- concepto por campo ----

def test_concepto_por_proximidad():
    alts = conceptos(BLOQUE.campos[0])  # Persona Natural
    assert concepto_presente(alts, "son sujetos las personas naturales y juridicas")
    assert not concepto_presente(alts, "la persona " + "x " * 20 + "natural")


def test_campos_genericos_no_tienen_concepto():
    assert conceptos(BLOQUE.campos[3]) is None


def test_concepto_automatico_desde_el_nombre():
    c = Campo(key="a.b.cosa_rara_nueva", nombre="Cosas raras nuevas", columna="X", tipo="si_no")
    assert concepto_presente(conceptos(c), "las cosas raras nuevas del municipio")


# ---- ubicación de la cita ----

def test_ubicar_toma_el_articulo_de_la_cita_y_sus_encabezados():
    ctx = ubicar(CITA_ICA, 2, ICA)
    assert "consorcios" in ctx.region and "hecho generador es" not in ctx.region
    assert ctx.titulo_articulo == "sujeto pasivo"
    # el más cercano primero: la línea del tributo y luego el capítulo que la contiene
    assert ctx.titulos_superiores[:2] == ["impuesto de industria y comercio",
                                          "capitulo ii impuesto de industria y comercio"]


def test_ubicar_cita_ausente_devuelve_none():
    assert ubicar("texto que no esta en ninguna parte del documento", 2, ICA) is None


# ---- otro tributo ----

def test_cita_del_ica_no_es_de_otro_tributo():
    assert tributo_ajeno(ubicar(CITA_ICA, 2, ICA)) is None


def test_cita_del_predial_es_de_otro_tributo():
    assert tributo_ajeno(ubicar(CITA_PREDIAL, 1, ICA)) == "predial"


def test_decide_el_encabezado_mas_cercano_con_un_tributo():
    pags = {1: "CAPITULO I\nIMPUESTO PREDIAL UNIFICADO\nARTÍCULO 1. TARIFA. Uno por mil.",
            2: "CAPÍTULO II\nIMPUESTO DE INDUSTRIA Y COMERCIO\nARTÍCULO 2. CAUSACION. El impuesto "
               "se causa desde la fecha de iniciacion de las actividades gravadas."}
    assert tributo_ajeno(ubicar("El impuesto se causa desde la fecha de iniciacion", 2, pags)) is None


def test_encabezado_que_enumera_varios_tributos_no_decide():
    pags = {1: "TITULO II\nIMPUESTOS, TASAS, SOBRETASAS Y ESTAMPILLAS\nARTÍCULO 2. CAUSACION. "
               "El impuesto se causa desde la fecha de iniciacion de las actividades gravadas."}
    assert tributo_ajeno(ubicar("El impuesto se causa desde la fecha de iniciacion", 1, pags)) is None


def test_linea_suelta_en_mayusculas_cuenta_como_encabezado():
    pags = {1: "CAPITULO II\nSOBRETASA AMBIENTAL\nARTÍCULO 1. TARIFA. Uno por mil.\n"
               "2. IMPUESTO DE INDUSTRIA Y COMERCIO\nARTÍCULO 2. CAUSACION. El impuesto se causa "
               "desde la fecha de iniciacion de las actividades gravadas."}
    assert tributo_ajeno(ubicar("El impuesto se causa desde la fecha de iniciacion", 1, pags)) is None


def test_tilde_combinante_en_el_encabezado():
    pags = {1: "CAPÍTULO III\nIMPUESTO DE INDUSTRIA Y COMERCIO\n"
               "CAPÍTULO IV\nIMPUESTO DE ALUMBRADO PUBLICO\nARTÍCULO 9. SUJETOS. Son sujetos "
               "del impuesto de alumbrado los usuarios del servicio de energia."}
    assert tributo_ajeno(ubicar("Son sujetos del impuesto de alumbrado los usuarios", 1, pags)) \
        == "alumbrado"


# ---- motivos del bloque ----

def test_si_sostenido_sigue_verde():
    vals = {K["persona_natural"]: "si", K["consorcios"]: "si", K["presencia"]: "si"}
    assert motivos_bloque(BLOQUE, vals, CITA_ICA, 2, ICA) == []


def test_si_sin_soporte_baja_a_amarillo():
    vals = {K["persona_natural"]: "si", K["sociedad_de_hecho"]: "si"}
    assert motivos_bloque(BLOQUE, vals, CITA_ICA, 2, ICA) == ["sin_soporte:sociedad_de_hecho"]


def test_no_y_genericos_no_se_juzgan():
    vals = {K["sociedad_de_hecho"]: "no", K["otros"]: "si", K["cual"]: "algo"}
    assert motivos_bloque(BLOQUE, vals, CITA_ICA, 2, ICA) == []


def test_cita_propia_del_campo_lo_sostiene():
    vals = {K["sociedad_de_hecho"]: "si"}
    citas = {K["sociedad_de_hecho"]: "los consorcios y las sociedades de hecho"}
    assert motivos_bloque(BLOQUE, vals, CITA_ICA, 2, ICA, citas_campo=citas) == []


def test_cita_propia_inventada_no_sostiene():
    vals = {K["sociedad_de_hecho"]: "si"}
    citas = {K["sociedad_de_hecho"]: "las sociedades de hecho son sujetos pasivos del impuesto"}
    assert motivos_bloque(BLOQUE, vals, CITA_ICA, 2, ICA, citas_campo=citas) == [
        "sin_soporte:sociedad_de_hecho"]


def test_cita_de_otro_tributo_baja_aunque_todo_tenga_soporte():
    vals = {K["persona_natural"]: "si", K["consorcios"]: "si"}
    assert motivos_bloque(BLOQUE, vals, CITA_PREDIAL, 1, ICA) == ["otro_tributo:predial"]


def test_sin_pagina_no_puede_ser_verde():
    assert motivos_bloque(BLOQUE, {}, CITA_ICA, None, ICA) == ["sin_ubicacion"]


# ---- integración con el extractor ----

def _cliente(tmp_path, cita, pagina, campos):
    texto = json.dumps({"estado": "ENCONTRADO", "articulo": "10", "pagina": pagina,
                        "cita": cita, "campos": campos})

    def t(req):
        return {"texto": texto, "finish_reason": "stop", "uso": {"entrada": 1, "cache": 0,
                                                                 "salida": 1}}
    return Cliente(tmp_path, transporte=t)


def test_extractor_aplica_el_semaforo_estricto(tmp_path):
    e = extraer_bloque(BLOQUE, ICA, _cliente(tmp_path, CITA_ICA, 2,
                                             {K["sociedad_de_hecho"]: "si"}), [], [])
    assert e.semaforo_base == "verde" and e.semaforo == "amarillo"
    assert e.motivo_semaforo == "sin_soporte:sociedad_de_hecho"


def test_extractor_verde_sostenido(tmp_path):
    e = extraer_bloque(BLOQUE, ICA, _cliente(tmp_path, CITA_ICA, 2,
                                             {K["persona_natural"]: "si"}), [], [])
    assert e.semaforo == "verde" and e.semaforo_base == "verde" and e.motivo_semaforo == ""


# ---- recálculo de un CSV existente ----

def _csv(path, filas):
    cols = ["sha256", "bloque_key", "campo_key", "valor", "cita", "pagina_encontrada", "semaforo"]
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows(filas)


def test_recalcular_csv_es_idempotente_y_guarda_la_base(tmp_path):
    ruta = tmp_path / "extracciones_ajuste_completa.csv"
    fila = {"sha256": "s1", "bloque_key": PRE, "cita": CITA_ICA, "pagina_encontrada": "2",
            "semaforo": "verde"}
    _csv(ruta, [dict(fila, campo_key=K["persona_natural"], valor="si"),
                dict(fila, campo_key=K["sociedad_de_hecho"], valor="si"),
                dict(fila, sha256="s2", campo_key=K["persona_natural"], valor="si"),
                dict(fila, sha256="s3", semaforo="amarillo", campo_key=K["persona_natural"],
                     valor="si")])
    cat = Catalogo(version="1", fuente="t", bloques=[BLOQUE])
    llamadas = []

    def paginas_de(sha):
        llamadas.append(sha)
        return ICA

    for _ in range(2):
        cuentas = recalcular_csv(ruta, cat, paginas_de)
        assert cuentas == {"amarillo": 2, "verde": 1}
    with open(ruta, encoding="utf-8-sig") as fh:
        filas = list(csv.DictReader(fh))
    s1 = [f for f in filas if f["sha256"] == "s1"]
    assert {f["semaforo"] for f in s1} == {"amarillo"}
    assert {f["semaforo_base"] for f in s1} == {"verde"}
    assert s1[0]["motivo_semaforo"] == "sin_soporte:sociedad_de_hecho"
    assert "s3" not in llamadas  # un amarillo de base no se mira
