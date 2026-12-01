import csv

import pytest

from motor.catalogo import Bloque, Campo, Catalogo
from motor.verde_verificado import (AMARILLO, PARCIAL, SIN_EXTRACCION, TODO_VERDE, VERDE,
                                    Evidencia, decidir, numero_en_cita, recalcular_csv,
                                    resumen_bloque)

PRE = "elementos_del_tributo.sujeto_pasivos"


def _c(sufijo, nombre, tipo="si_no", unidad=None, pre=PRE):
    return Campo(key=f"{pre}.{sufijo}", nombre=nombre, columna="X", tipo=tipo, unidad=unidad)


BLOQUE = Bloque(
    key=PRE, nombre="Sujeto pasivo", hoja="Elementos del tributo",
    columnas={"art": "A", "pag": "B", "cita": "C", "presencia": "D"},
    presencia_key=f"{PRE}.presencia_ausencia",
    campos=[_c("persona_natural", "Persona Natural"), _c("consorcios", "Consorcios"),
            _c("sociedad_de_hecho", "Sociedad de Hecho"),
            _c("uniones_temporales", "Uniones temporales"),
            _c("sucesiones_iliquidas", "Sucesiones ilíquidas"), _c("otros", "Otros"),
            _c("cual", "¿Cuál?", "texto_libre")])
C = {c.key.rsplit(".", 1)[-1]: c for c in BLOQUE.campos}
TPRE = "tarifas.tarifas_actividades_economicas"
TARIFAS = Bloque(
    key=TPRE, nombre="Tarifas", hoja="Tarifas", columnas={"art": "A", "pag": "B", "cita": "C"},
    campos=[_c("comercio_al_por_mayor_minimo", "Comercio al por mayor · mínimo", "numero",
               "por_mil", TPRE),
            _c("actividades_financieras_minimo", "Actividades financieras · mínimo", "numero",
               "por_mil", TPRE)])
TC = TARIFAS.campos[0]

DOC = {
    1: "CAPÍTULO I\nIMPUESTO PREDIAL UNIFICADO\nARTÍCULO 3. SUJETO PASIVO. Son sujetos pasivos "
       "del impuesto predial las personas naturales, las sucesiones ilíquidas y las sociedades de hecho.",
    2: "CAPÍTULO II\nIMPUESTO DE INDUSTRIA Y COMERCIO\n"
       "ARTÍCULO 10. SUJETO PASIVO. Son sujetos pasivos del impuesto de industria y comercio\n"
       "las personas naturales y juridicas y los consorcios que realicen el hecho generador.\n"
       "PARÁGRAFO. No son sujetos pasivos las uniones temporales del municipio.\n"
       "ARTÍCULO 11. TARIFAS. Las actividades comerciales pagarán el 0,7 % y las industriales\n"
       "pagarán 4 por mil sobre la base gravable del periodo.",
    3: "ARTÍCULO 12. DECLARACIÓN. Los consorcios declaran cada año ante la tesorería.",
}
CITA_ICA = "Son sujetos pasivos del impuesto de industria y comercio"
CITA_PREDIAL = "Son sujetos pasivos del impuesto predial las personas naturales"
CITA_TARIFA = "Las actividades comerciales pagarán el 0,7 % y las industriales"


def ev(valor, cita=CITA_ICA, pagina="2", propia=True):
    return Evidencia(valor, cita, pagina, propia)


# ---- a / b: cita y tributo ----

def test_si_con_cita_y_concepto_en_el_articulo_es_verde():
    d = decidir(C["persona_natural"], BLOQUE, ev("si"), DOC)
    assert d.semaforo == VERDE and d.motivos == [] and d.pagina_encontrada == 2


def test_cita_inventada_no_es_verde():
    d = decidir(C["persona_natural"], BLOQUE, ev("si", "las personas naturales pagan doble"), DOC)
    assert d.semaforo == AMARILLO and d.motivos[0].startswith("cita_no_verificada")


def test_cita_en_otro_folio_no_es_verde():
    d = decidir(C["persona_natural"], BLOQUE, ev("si", pagina="3"), DOC)
    assert d.semaforo == AMARILLO and "cita_no_verificada:pagina_desplazada" in d.motivos


def test_cita_del_predial_no_es_verde():
    d = decidir(C["persona_natural"], BLOQUE, ev("si", CITA_PREDIAL, "1"), DOC)
    assert d.semaforo == AMARILLO and "otro_tributo:predial" in d.motivos


def test_sin_cita_no_es_verde():
    d = decidir(C["persona_natural"], BLOQUE, ev("si", cita=None), DOC)
    assert d.semaforo == AMARILLO and "sin_cita" in d.motivos


def test_sin_valor_es_amarillo():
    assert decidir(C["persona_natural"], BLOQUE, ev(None), DOC).motivos == ["sin_valor"]


# ---- d: `si` ----

def test_si_sin_concepto_en_cita_ni_articulo_es_amarillo():
    d = decidir(C["sociedad_de_hecho"], BLOQUE, ev("si"), DOC)  # solo en el artículo del predial
    assert d.semaforo == AMARILLO and d.motivos == ["sin_soporte"]


def test_si_negado_es_amarillo():
    d = decidir(C["uniones_temporales"], BLOQUE, ev("si"), DOC)
    assert d.semaforo == AMARILLO and d.motivos == ["si_negado"]


def test_negacion_no_anula_en_actividades_no_sujetas():
    pre = "actividades_no_sujetas.actividades_no_sujetas"
    campo = Campo(key=f"{pre}.exportaciones", nombre="Exportaciones", columna="X", tipo="si_no")
    b = Bloque(key=pre, nombre="No sujetas", hoja="Actividades No Sujetas",
               columnas={"art": "A", "pag": "B", "cita": "C"}, campos=[campo])
    doc = {1: "IMPUESTO DE INDUSTRIA Y COMERCIO\nARTÍCULO 20. ACTIVIDADES NO SUJETAS. "
              "No se gravan con el impuesto de industria y comercio las exportaciones."}
    d = decidir(campo, b, Evidencia("si", "No se gravan con el impuesto de industria", "1", True),
                doc)
    assert d.semaforo == VERDE


# ---- e: `no` ----

def test_no_ausente_de_todo_el_documento_es_verde():
    d = decidir(C["sociedad_de_hecho"], BLOQUE, ev("no"), {2: DOC[2], 3: DOC[3]})
    assert d.semaforo == VERDE


def test_no_con_concepto_en_un_articulo_del_ica_es_amarillo():
    d = decidir(C["consorcios"], BLOQUE, ev("no"), DOC)
    assert d.semaforo == AMARILLO and d.motivos == ["concepto_en_documento:2"]


def test_no_con_concepto_solo_en_otro_tributo_es_verde():
    # las sucesiones ilíquidas solo aparecen en el artículo del predial
    d = decidir(C["sucesiones_iliquidas"], BLOQUE, ev("no"), DOC)
    assert d.semaforo == VERDE


def test_no_mencionado_solo_negado_igual_es_amarillo():
    # la búsqueda de ausencia no perdona negaciones: ante la duda, amarillo
    d = decidir(C["uniones_temporales"], BLOQUE, ev("no"), DOC)
    assert d.semaforo == AMARILLO


def test_no_usa_sinonimos_de_ausencia():
    doc = {1: "IMPUESTO DE INDUSTRIA Y COMERCIO\nARTÍCULO 1. SUJETOS. Son sujetos pasivos "
              "del impuesto de industria y comercio las personas que actúen en forma temporal."}
    d = decidir(C["uniones_temporales"], BLOQUE,
                Evidencia("no", "Son sujetos pasivos del impuesto de industria", "1", True), doc)
    assert d.semaforo == AMARILLO


# ---- c: números ----

@pytest.mark.parametrize("valor,cita,por_mil,ok", [
    ("7", "pagarán el 0,7 % sobre", True, True),
    ("7", "pagarán el 7 % sobre", True, False),
    ("7", "pagarán 7 por mil", True, True),
    ("4.5", "tarifa 4,5 x 1000", True, True),
    ("4", "tarifa 4.5 x 1000", True, False),
    ("1000000", "un valor de $1.000.000 pesos", False, True),
    ("10", "artículo 210 del estatuto", False, False),
])
def test_numero_en_cita(valor, cita, por_mil, ok):
    assert numero_en_cita(valor, cita, por_mil) is ok


def test_tarifa_en_la_cita_es_verde():
    d = decidir(TC, TARIFAS, ev("7", CITA_TARIFA), DOC)
    assert d.semaforo == VERDE


def test_tarifa_ausente_de_la_cita_es_amarillo():
    d = decidir(TC, TARIFAS, ev("5", CITA_TARIFA), DOC)
    assert d.motivos == ["numero_no_en_cita"]


def test_tarifa_vacia_o_cero_es_amarillo():
    assert decidir(TC, TARIFAS, ev("0", CITA_TARIFA), DOC).motivos == ["numero_sin_valor"]
    assert decidir(TC, TARIFAS, ev("no_aplica", CITA_TARIFA), DOC).motivos == ["numero_sin_valor"]


# ---- genéricos y presencia ----

def test_generico_si_con_cita_propia_del_ica_es_verde():
    assert decidir(C["otros"], BLOQUE, ev("si"), DOC).semaforo == VERDE


def test_generico_con_cita_prestada_del_bloque_es_amarillo():
    d = decidir(C["otros"], BLOQUE, ev("si", propia=False), DOC)
    assert d.motivos == ["generico_sin_cita_propia"]


def test_generico_no_nunca_es_verde():
    assert decidir(C["otros"], BLOQUE, ev("no"), DOC).motivos == ["generico_no"]


def test_texto_libre_con_cita_propia_es_verde():
    assert decidir(C["cual"], BLOQUE, ev("las cooperativas"), DOC).semaforo == VERDE


def test_presencia_si_con_concepto_es_verde_y_no_es_amarillo():
    assert decidir(None, BLOQUE, ev("si"), DOC).semaforo == VERDE
    assert decidir(None, BLOQUE, ev("no"), DOC).motivos == ["presencia_no"]


def test_resumen_de_bloque():
    assert resumen_bloque([VERDE, VERDE], True) == TODO_VERDE
    assert resumen_bloque([VERDE, AMARILLO], True) == PARCIAL
    assert resumen_bloque([], False) == SIN_EXTRACCION


# ---- recálculo de un CSV viejo (una cita por bloque) ----

def test_recalcular_csv_presta_la_cita_del_bloque(tmp_path):
    origen, destino = tmp_path / "ext.csv", tmp_path / "val.csv"
    cols = ["sha256", "grupo", "bloque_key", "campo_key", "rol", "estado", "valor", "cita",
            "pagina"]
    base = {"sha256": "s1", "grupo": "ajuste", "bloque_key": PRE, "estado": "ENCONTRADO",
            "cita": CITA_ICA, "pagina": "2", "rol": "campo"}
    filas = [dict(base, campo_key=C["persona_natural"].key, valor="si"),
             dict(base, campo_key=C["consorcios"].key, valor="no"),
             dict(base, campo_key=f"{PRE}.presencia_ausencia", valor="si", rol="presencia"),
             dict(base, sha256="s2", estado="NO_ENCONTRADO", campo_key=C["persona_natural"].key,
                  valor=""),
             dict(base, sha256="s3", grupo="prueba", campo_key=C["persona_natural"].key,
                  valor="si")]
    with open(origen, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows(filas)
    cat = Catalogo(version="1", fuente="t", bloques=[BLOQUE])
    cuentas = recalcular_csv(origen, destino, cat, lambda sha: DOC, grupo="ajuste")
    with open(destino, newline="", encoding="utf-8-sig") as fh:
        out = {(f["sha256"], f["campo_key"]): f for f in csv.DictReader(fh)}
    assert len(out) == 4  # la fila de prueba no se toca
    pn = out[("s1", C["persona_natural"].key)]
    assert pn["semaforo_valor"] == VERDE and pn["fuente_cita"] == "bloque"
    assert pn["cita_valor"] == CITA_ICA and pn["resumen_bloque"] == PARCIAL
    assert out[("s1", C["consorcios"].key)]["motivo_valor"] == "concepto_en_documento:2"
    assert out[("s1", f"{PRE}.presencia_ausencia")]["semaforo_valor"] == VERDE
    assert out[("s2", C["persona_natural"].key)]["semaforo_valor"] == SIN_EXTRACCION
    assert out[("s2", C["persona_natural"].key)]["resumen_bloque"] == SIN_EXTRACCION
    assert cuentas == {VERDE: 2, AMARILLO: 1, SIN_EXTRACCION: 1}


# ---- reglas estrictas calibradas en ajuste ----

@pytest.mark.parametrize("valor,cita,ok", [
    ("8", "ACTIVIDADES INDUSTRIALES (del 2 al 8 por mil) TARIFA X MIL 101 Producción 5.0", False),
    ("5", "ACTIVIDADES INDUSTRIALES (del 2 al 8 por mil) TARIFA X MIL 101 Producción 5.0", True),
    ("8", "modificado por el artículo 8 del acuerdo 020", False),
    ("20", "modificado por el artículo 8 del acuerdo 020", False),
    ("30", "acuerdo del 30 de noviembre de 2022", False),
    ("7", "una tarifa de 7 por mil", True),
])
def test_numero_excluye_rangos_referencias_y_fechas(valor, cita, ok):
    assert numero_en_cita(valor, cita, True) is ok


def test_tarifa_de_otra_seccion_es_amarillo():
    fin = TARIFAS.campos[1]
    d = decidir(fin, TARIFAS, ev("7", CITA_TARIFA), DOC)
    assert d.motivos == ["seccion_no_en_cita"]


def test_industria_y_comercio_no_sostiene_industriales():
    pre = "elementos_del_tributo.base_gravable_especial"
    campo = Campo(key=f"{pre}.industriales", nombre="Industriales", columna="X", tipo="si_no")
    b = Bloque(key=pre, nombre="Base especial", hoja="Elementos del tributo",
               columnas={"art": "A", "pag": "B", "cita": "C"}, campos=[campo])
    doc = {1: "IMPUESTO DE INDUSTRIA Y COMERCIO\nARTÍCULO 30. BASES ESPECIALES. Las agencias "
              "de publicidad pagarán el impuesto de industria y comercio sobre sus comisiones."}
    d = decidir(campo, b, Evidencia("si", "Las agencias de publicidad pagarán el impuesto", "1",
                                    True), doc)
    assert d.motivos == ["sin_soporte"]


def test_palabra_exacta_nacion_no_acepta_nacional():
    campo = C["persona_natural"].model_copy(update={"key": f"{PRE}.nacion", "nombre": "Nación"})
    doc = {1: "IMPUESTO DE INDUSTRIA Y COMERCIO\nARTÍCULO 2. SUJETOS PASIVOS. Son sujetos pasivos "
              "del impuesto de industria y comercio según el Estatuto Tributario Nacional."}
    d = decidir(campo, BLOQUE, Evidencia("si", "Son sujetos pasivos del impuesto de industria",
                                         "1", True), doc)
    assert d.motivos == ["sin_soporte"]


def test_ciiu_no_sostiene_industriales():
    pre = "elementos_del_tributo.base_gravable_especial"
    campo = Campo(key=f"{pre}.industriales", nombre="Industriales", columna="X", tipo="si_no")
    b = Bloque(key=pre, nombre="Base especial", hoja="Elementos del tributo",
               columnas={"art": "A", "pag": "B", "cita": "C"}, campos=[campo])
    doc = {1: "IMPUESTO DE INDUSTRIA Y COMERCIO\nARTÍCULO 30. BASES ESPECIALES. Las agencias "
              "de publicidad homologan sus actividades a la clasificación industrial internacional."}
    d = decidir(campo, b, Evidencia("si", "Las agencias de publicidad homologan", "1", True), doc)
    assert d.motivos == ["sin_soporte"]


def test_articulo_general_sin_encabezado_del_ica_no_es_verde():
    doc = {1: "TÍTULO I\nDISPOSICIONES GENERALES\nARTÍCULO 19. SUJETOS PASIVOS. Son sujetos "
              "pasivos de los tributos municipales las personas naturales y los consorcios."}
    d = decidir(C["persona_natural"], BLOQUE,
                Evidencia("si", "Son sujetos pasivos de los tributos municipales", "1", True), doc)
    assert d.motivos == ["ica_no_nombrado"]
