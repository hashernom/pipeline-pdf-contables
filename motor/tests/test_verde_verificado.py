import csv

import pytest

from motor.catalogo import Bloque, Campo, Catalogo
from motor.verde_verificado import (AMARILLO, PARCIAL, SIN_EXTRACCION, TODO_VERDE, VERDE,
                                    Evidencia, decidir, numero_en_cita, recalcular_csv,
                                    resumen_bloque, tokens)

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
CITA_CONS = "las personas naturales y juridicas y los consorcios que realicen"


def ev(valor, cita=CITA_ICA, pagina="2", propia=True):
    return Evidencia(valor, cita, pagina, propia)


# ---- a / b: cita y tributo ----

def test_si_con_cita_y_concepto_en_el_articulo_es_verde():
    d = decidir(C["persona_natural"], BLOQUE, ev("si"), DOC)
    assert d.semaforo == VERDE and d.motivos == [] and d.pagina_encontrada == 2


def test_cita_inventada_no_es_verde():
    d = decidir(C["persona_natural"], BLOQUE, ev("si", "las personas naturales pagan doble"), DOC)
    assert d.semaforo == AMARILLO and d.motivos[0].startswith("cita_no_verificada")


def test_cita_en_otro_folio_no_es_verde(monkeypatch):
    monkeypatch.setattr(verde_verificado, "CITA_FOLIO_VECINO", False)  # con la v4: ver paso 2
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


def test_tarifa_nunca_es_verde_sin_recalculo():
    # aunque el número esté en la cita: el mínimo/máximo de la sección sale de la tabla entera
    for v in ("7", "5", "0", "no_aplica"):
        assert decidir(TC, TARIFAS, ev(v, CITA_TARIFA), DOC).motivos == ["tarifa_sin_recalculo"]


def test_numero_fuera_de_tarifas_se_busca_en_la_cita():
    pre = "elementos_del_tributo.base_presunta_minima"
    campo = Campo(key=f"{pre}.valor", nombre="Valor", columna="X", tipo="numero")
    b = Bloque(key=pre, nombre="Base presunta", hoja="Elementos del tributo",
               columnas={"art": "A", "pag": "B", "cita": "C"}, campos=[campo])
    doc = {1: "IMPUESTO DE INDUSTRIA Y COMERCIO\nARTÍCULO 40. BASE PRESUNTA MÍNIMA. La base "
              "presunta mínima será de 350 UVT por año para cada contribuyente."}
    cita = "La base presunta mínima será de 350 UVT por año"
    # el número que está en la cita pasa la comprobación, pero no es verde mientras los
    # números no tengan una medición propia (`numero_sin_medir`)
    assert decidir(campo, b, Evidencia("350", cita, "1", True), doc).motivos == ["numero_sin_medir"]
    assert decidir(campo, b, Evidencia("300", cita, "1", True), doc).motivos == [
        "numero_no_en_cita", "numero_sin_medir"]


def test_numero_vuelve_a_verde_solo_con_la_bandera(monkeypatch):
    from motor import verde_verificado
    pre = "elementos_del_tributo.base_presunta_minima"
    campo = Campo(key=f"{pre}.valor", nombre="Valor", columna="X", tipo="numero")
    b = Bloque(key=pre, nombre="Base presunta", hoja="Elementos del tributo",
               columnas={"art": "A", "pag": "B", "cita": "C"}, campos=[campo])
    doc = {1: "IMPUESTO DE INDUSTRIA Y COMERCIO\nARTÍCULO 40. BASE PRESUNTA MÍNIMA. La base "
              "presunta mínima será de 350 UVT por año para cada contribuyente."}
    cita = "La base presunta mínima será de 350 UVT por año"
    assert verde_verificado.NUMEROS_VERDES is False
    monkeypatch.setattr(verde_verificado, "NUMEROS_VERDES", True)
    assert decidir(campo, b, Evidencia("350", cita, "1", True), doc).semaforo == VERDE


# ---- genéricos y presencia ----

def test_generico_si_no_nunca_es_verde():
    for v, propia in (("si", True), ("si", False), ("no", True)):
        d = decidir(C["otros"], BLOQUE, ev(v, propia=propia), DOC)
        assert d.motivos == ["generico_no_verificable"]


def test_texto_libre_nunca_es_verde():
    assert decidir(C["cual"], BLOQUE, ev("los consorcios", CITA_CONS), DOC).motivos == \
        ["texto_libre"]
    assert decidir(C["cual"], BLOQUE, ev("las cooperativas", CITA_CONS), DOC).motivos == \
        ["texto_libre", "texto_no_en_cita"]
    assert decidir(C["cual"], BLOQUE, ev("los consorcios", CITA_CONS, propia=False),
                   DOC).motivos == ["texto_libre", "generico_sin_cita_propia"]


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


def test_industria_y_comercio_se_colapsa():
    assert tokens("impuesto de industria y comercio de los industriales") == \
        ["impuesto", "de", "ica", "de", "los", "industriales"]


def test_palabra_exacta_nacion_no_acepta_nacional():
    campo = C["persona_natural"].model_copy(update={"key": f"{PRE}.nacion", "nombre": "Nación"})
    doc = {1: "IMPUESTO DE INDUSTRIA Y COMERCIO\nARTÍCULO 2. SUJETOS PASIVOS. Son sujetos pasivos "
              "del impuesto de industria y comercio según el Estatuto Tributario Nacional."}
    d = decidir(campo, BLOQUE, Evidencia("si", "Son sujetos pasivos del impuesto de industria",
                                         "1", True), doc)
    assert d.motivos == ["sin_soporte"]


def test_articulo_general_sin_encabezado_del_ica_no_es_verde():
    doc = {1: "TÍTULO I\nDISPOSICIONES GENERALES\nARTÍCULO 19. SUJETOS PASIVOS. Son sujetos "
              "pasivos de los tributos municipales las personas naturales y los consorcios."}
    d = decidir(C["persona_natural"], BLOQUE,
                Evidencia("si", "Son sujetos pasivos de los tributos municipales", "1", True), doc)
    assert d.motivos == ["ica_no_nombrado"]


# ---- endurecimiento tras la corrida con cita por valor ----

def test_si_de_campo_con_criterio_nunca_es_verde():
    pre = "elementos_del_tributo.causacion_del_ingreso_para_el_ica"
    campo = Campo(key=f"{pre}.faccion_del_ano_inicio_fin", nombre="Facción", columna="X",
                  tipo="si_no")
    b = Bloque(key=pre, nombre="Causación", hoja="Elementos del tributo",
               columnas={"art": "A", "pag": "B", "cita": "C"}, campos=[campo])
    doc = {1: "IMPUESTO DE INDUSTRIA Y COMERCIO\nARTÍCULO 5. CAUSACIÓN. El impuesto se causa "
              "desde la iniciación de las actividades hasta su terminación."}
    d = decidir(campo, b, Evidencia("si", "El impuesto se causa desde la iniciación", "1", True),
                doc)
    assert d.motivos == ["si_requiere_criterio"]


@pytest.mark.parametrize("sufijo,pre,texto", [
    ("la_explotacion_de_canteras_y_minas_diferentes_a_las_de_sal_esmeraldas_y_metales_preciosos",
     "actividades_no_sujetas.actividades_no_sujetas",
     "5. La explotación de canteras y minas diferentes de sal, esmeraldas y metales preciosos."),
    ("fecha_de_generacion_del_primer_ingreso_gravable",
     "elementos_del_tributo.causacion_del_ingreso_para_el_ica",
     "El impuesto se causa a partir del primer ingreso gravable del contribuyente."),
])
def test_no_detecta_sinonimos_de_la_muestra(sufijo, pre, texto):
    campo = Campo(key=f"{pre}.{sufijo}", nombre=sufijo, columna="X", tipo="si_no")
    b = Bloque(key=pre, nombre="b", hoja="Actividades No Sujetas",
               columnas={"art": "A", "pag": "B", "cita": "C"}, campos=[campo])
    doc = {1: "IMPUESTO DE INDUSTRIA Y COMERCIO\nARTÍCULO 51. DISPOSICIONES. Se aplica lo "
              "siguiente en el impuesto de industria y comercio.\n" + texto}
    d = decidir(campo, b, Evidencia("no", "ARTÍCULO 51. DISPOSICIONES. Se aplica lo siguiente",
                                    "1", True), doc)
    assert d.semaforo == AMARILLO and d.motivos[-1] == "concepto_en_documento:1"


# ---- cita propia corta ----

def evc(valor, cita, pagina="2", cita_bloque=CITA_ICA, pagina_bloque="2"):
    return Evidencia(valor, cita, pagina, True, False, cita_bloque, pagina_bloque)


def test_cita_corta_dentro_del_articulo_del_bloque_es_verde():
    d = decidir(C["persona_natural"], BLOQUE, evc("si", "las personas naturales", pagina=""), DOC)
    assert d.semaforo == VERDE and d.pagina_encontrada == 2


def test_cita_corta_unica_en_su_folio_es_verde():
    d = decidir(C["persona_natural"], BLOQUE,
                evc("si", "las personas naturales y juridicas", cita_bloque=None), DOC)
    assert d.semaforo == VERDE


def test_cita_corta_de_una_palabra_comun_no_se_acepta():
    d = decidir(C["consorcios"], BLOQUE, evc("si", "los consorcios"), DOC)
    assert d.motivos[0] == "cita_corta_insuficiente"


def test_cita_corta_ausente_no_se_acepta():
    d = decidir(C["persona_natural"], BLOQUE, evc("si", "personas naturales residentes"), DOC)
    assert d.motivos[0] == "cita_corta_no_encontrada"


def test_cita_corta_en_articulo_de_otro_tributo_no_es_verde():
    d = decidir(C["sucesiones_iliquidas"], BLOQUE,
                evc("si", "las sucesiones ilíquidas", pagina="1", cita_bloque=CITA_PREDIAL,
                    pagina_bloque="1"), DOC)
    assert "otro_tributo:predial" in d.motivos


def test_cita_corta_repetida_en_el_folio_sin_ancla_no_se_acepta():
    doc = {1: "IMPUESTO DE INDUSTRIA Y COMERCIO\nARTÍCULO 1. SUJETOS PASIVOS. Las personas "
              "naturales pagan.\nARTÍCULO 2. DECLARACIÓN. Las personas naturales declaran."}
    d = decidir(C["persona_natural"], BLOQUE,
                evc("si", "personas naturales", pagina="1", cita_bloque=None), doc)
    assert d.motivos[0] == "cita_corta_no_encontrada"


# ---- regla v2: artículo del elemento, exenciones, remisión genérica ----

NS = "actividades_no_sujetas.actividades_no_sujetas"


def _ns_bloque():
    sufs = ["exportaciones", "sindicatos", "partidos_politicos", "actividades_de_beneficencia",
            "entidades_deportivas"]
    return Bloque(key=NS, nombre="No sujetas", hoja="Actividades No Sujetas",
                  columnas={"art": "A", "pag": "B", "cita": "C"},
                  campos=[Campo(key=f"{NS}.{s}", nombre=s, columna="X", tipo="si_no")
                          for s in sufs])


def test_no_sujeta_citada_de_un_articulo_de_exenciones_es_amarillo():
    b = _ns_bloque()
    doc = {1: "IMPUESTO DE INDUSTRIA Y COMERCIO\nARTÍCULO 50. EXENCIONES. Se encuentran exentas "
              "las siguientes: b) La de gravar los artículos destinados a la exportación."}
    d = decidir(b.campos[0], b, Evidencia("si", "La de gravar los artículos destinados a la "
                                          "exportación", "1", True), doc)
    assert "articulo_de_exenciones" in d.motivos


def test_si_en_texto_sin_articulo_identificado_es_amarillo():
    pre = "elementos_del_tributo.hecho_generador"
    campo = Campo(key=f"{pre}.a_traves_del_uso_de_las_tic", nombre="TIC", columna="X",
                  tipo="si_no")
    b = Bloque(key=pre, nombre="Hecho generador", hoja="Elementos del tributo",
               columnas={"art": "A", "pag": "B", "cita": "C"}, campos=[campo])
    doc = {1: "CAPÍTULO IV DISPOSICIONES GENERALES DE INDUSTRIA Y COMERCIO\nEl desarrollo de "
              "actividades con el uso de las tecnologías de la información y las comunicaciones "
              "TIC también serán gravadas con el impuesto."}
    d = decidir(campo, b, Evidencia("si", "actividades con el uso de las tecnologías de la "
                                          "información", "1", True), doc)
    assert "articulo_no_identificado" in d.motivos


def test_si_citado_de_un_articulo_de_otro_elemento_es_amarillo():
    d = decidir(C["consorcios"], BLOQUE,
                ev("si", "Los consorcios declaran cada año ante la tesorería", "3"), DOC)
    assert "articulo_de_otro_elemento" in d.motivos


def test_base_especial_exige_que_el_titulo_o_su_encabezado_digan_especial():
    pre = "elementos_del_tributo.base_gravable_especial"
    campo = Campo(key=f"{pre}.patrimonios_autonomos", nombre="Patrimonios autónomos",
                  columna="X", tipo="si_no")
    b = Bloque(key=pre, nombre="Base especial", hoja="Elementos del tributo",
               columnas={"art": "A", "pag": "B", "cita": "C"}, campos=[campo])
    cita = "En el caso de los patrimonios autónomos se tomará el ingreso"
    sin = {1: "IMPUESTO DE INDUSTRIA Y COMERCIO\nARTÍCULO 59. BASE GRAVABLE DE LOS PATRIMONIOS "
              "AUTÓNOMOS. En el caso de los patrimonios autónomos se tomará el ingreso."}
    con = {1: "IMPUESTO DE INDUSTRIA Y COMERCIO\nCAPÍTULO V BASES GRAVABLES ESPECIALES\n"
              "ARTÍCULO 59. PATRIMONIOS AUTÓNOMOS. En el caso de los patrimonios autónomos se "
              "tomará el ingreso."}
    assert "articulo_de_otro_elemento" in decidir(campo, b, Evidencia("si", cita, "1", True),
                                                   sin).motivos
    assert decidir(campo, b, Evidencia("si", cita, "1", True), con).semaforo == VERDE


@pytest.mark.parametrize("texto,remite", [
    ("Son actividades no sujetas al impuesto de industria y comercio las determinadas por el "
     "artículo 39 de la Ley 14 de 1983.", True),
    ("De conformidad con la Ley 14 de 1983 no se gravan las siguientes actividades: los "
     "sindicatos, los partidos políticos, la exportación, las entidades deportivas.", False),
    ("No se gravan las siguientes actividades: los sindicatos.", False),
])
def test_remision_generica_en_no_sujetas(texto, remite):
    b = _ns_bloque()
    doc = {1: "IMPUESTO DE INDUSTRIA Y COMERCIO\nARTÍCULO 69. ACTIVIDADES NO SUJETAS. " + texto}
    d = decidir(b.campos[1], b, Evidencia("no", "ARTÍCULO 69. ACTIVIDADES NO SUJETAS.", "1",
                                          True), doc)
    assert ("remision_generica" in d.motivos) is remite


def test_gremiales_sin_animo_de_lucro_exige_la_frase():
    campo = Campo(key=f"{NS}.asociaciones_gremiales_sin_lucro", nombre="Gremiales",
                  columna="X", tipo="si_no")
    b = Bloque(key=NS, nombre="No sujetas", hoja="Actividades No Sujetas",
               columnas={"art": "A", "pag": "B", "cita": "C"}, campos=[campo])
    base = "IMPUESTO DE INDUSTRIA Y COMERCIO\nARTÍCULO 98. ACTIVIDADES NO SUJETAS. No se gravan "
    cita = "No se gravan las asociaciones de profesionales gremiales"
    d = decidir(campo, b, Evidencia("si", cita, "1", True),
                {1: base + "las asociaciones de profesionales gremiales."})
    assert "sin_soporte" in d.motivos
    d = decidir(campo, b, Evidencia("si", cita, "1", True),
                {1: base + "las asociaciones de profesionales gremiales sin ánimo de lucro."})
    assert d.semaforo == VERDE


# ---- tarifas con recálculo CIIU (Hito 2, paso 3) ----
from decimal import Decimal  # noqa: E402

from motor import verde_verificado  # noqa: E402
from motor.tarifas_ciiu import Tabla  # noqa: E402
from motor.verde_verificado import motivos_tarifa  # noqa: E402

G = "comercio_al_por_mayor_y_al_por_menor_reparacion_de_vehiculos_automotores_y_motocicletas"
G_MIN = _c(f"{G}_minimo", "Comercio · mínimo", "numero", "por_mil", TPRE)
G_MAX = _c(f"{G}_maximo", "Comercio · máximo", "numero", "por_mil", TPRE)
A_MIN = _c("agricultura_ganaderia_caza_silvicultura_y_pesca_minimo", "Agricultura · mínimo", "numero",
           "por_mil", TPRE)
ECOM = _c("publicidad_online", "Publicidad online", "numero", "por_mil", "tarifas.tarifas_de_ica_e_commerce")
TABLA_G = Tabla(True, None, {"G": (Decimal("5"), Decimal("10"))}, [2])


@pytest.fixture
def tarifas_verdes(monkeypatch):
    monkeypatch.setattr(verde_verificado, "TARIFAS_VERDES", True)


def test_tarifa_coincide_sin_motivo_de_tarifa(tarifas_verdes):
    assert motivos_tarifa(G_MIN, "5", TABLA_G) == []
    assert motivos_tarifa(G_MAX, "10", TABLA_G) == []


def test_tarifa_7_0_igual_a_7(tarifas_verdes):
    assert motivos_tarifa(G_MAX, "7.0", Tabla(True, None, {"G": (Decimal("7"), Decimal("7"))}, [2])) == []


def test_tarifa_distinta(tarifas_verdes):
    assert motivos_tarifa(G_MIN, "6", TABLA_G) == ["tarifa_recalculo_distinto:5"]
    assert motivos_tarifa(G_MAX, "6.5", TABLA_G) == ["tarifa_recalculo_distinto:10"]


def test_no_aplica_con_filas(tarifas_verdes):
    assert motivos_tarifa(G_MIN, "no_aplica", TABLA_G) == ["tarifa_recalculo_distinto:5"]


def test_seccion_sin_filas(tarifas_verdes):
    assert motivos_tarifa(A_MIN, "5", TABLA_G) == ["tarifa_seccion_sin_filas"]


def test_tabla_invalida(tarifas_verdes):
    assert motivos_tarifa(G_MIN, "5", Tabla(False, "codigo_no_ciiu", {}, [2])) == [
        "tarifa_sin_recalculo", "codigo_no_ciiu"]


def test_sin_tabla_o_interruptor_apagado_es_v3(monkeypatch):
    monkeypatch.setattr(verde_verificado, "TARIFAS_VERDES", False)
    assert motivos_tarifa(G_MIN, "5", TABLA_G) == ["tarifa_sin_recalculo"]
    monkeypatch.setattr(verde_verificado, "TARIFAS_VERDES", True)
    assert motivos_tarifa(G_MIN, "5", None) == ["tarifa_sin_recalculo"]


def test_ecommerce_sigue_sin_recalculo(tarifas_verdes):
    assert motivos_tarifa(ECOM, "5", TABLA_G) == ["tarifa_sin_recalculo"]


TARIFAS_G = Bloque(key=TPRE, nombre="Tarifas", hoja="Tarifas", columnas={"art": "A", "pag": "B", "cita": "C"},
                   campos=[G_MIN, G_MAX])


def test_decidir_tarifa_igual_al_recalculo_es_verde(tarifas_verdes):
    d = decidir(G_MIN, TARIFAS_G, ev("5", CITA_TARIFA), DOC, TABLA_G)
    assert (d.semaforo, d.motivos) == (VERDE, [])


def test_decidir_tarifa_verde_exige_cita_del_ica(tarifas_verdes):
    d = decidir(G_MIN, TARIFAS_G, ev("5", CITA_PREDIAL, "1"), DOC, TABLA_G)
    assert d.semaforo == AMARILLO and any(m.startswith("otro_tributo") for m in d.motivos)


def test_recalcular_csv_lee_la_tabla_una_vez_por_documento(tmp_path, tarifas_verdes):
    origen, destino = tmp_path / "ext.csv", tmp_path / "val.csv"
    cols = ["sha256", "grupo", "bloque_key", "campo_key", "rol", "estado", "valor", "cita", "pagina"]
    base = {"sha256": "s1", "grupo": "ajuste", "bloque_key": TPRE, "estado": "ENCONTRADO",
            "cita": CITA_TARIFA, "pagina": "2", "rol": "campo"}
    with open(origen, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows([dict(base, campo_key=G_MIN.key, valor="5"), dict(base, campo_key=G_MAX.key, valor="9")])
    llamadas = []

    def tablas_de(sha, paginas):
        llamadas.append((sha, paginas))
        return TABLA_G

    cat = Catalogo(version="1", fuente="t", bloques=[TARIFAS_G])
    recalcular_csv(origen, destino, cat, lambda sha: DOC, grupo="ajuste", tablas_de=tablas_de)
    with open(destino, newline="", encoding="utf-8-sig") as fh:
        out = {f["campo_key"]: f for f in csv.DictReader(fh)}
    assert llamadas == [("s1", [2])]
    assert out[G_MIN.key]["semaforo_valor"] == VERDE
    assert out[G_MAX.key]["motivo_valor"] == "tarifa_recalculo_distinto:10"


def test_seccion_insegura(tarifas_verdes):
    t = Tabla(True, "fila_sin_tarifa", {}, [2], ["fila_sin_tarifa"], {"G"})
    assert motivos_tarifa(G_MIN, "5", t) == ["tarifa_seccion_insegura", "fila_sin_tarifa"]


# ---- Hito 2, paso 4: el `no` no cuenta apariciones en artículos de trámite ----

DOC_TRAMITE = {1: "IMPUESTO DE INDUSTRIA Y COMERCIO\n"
                  "ARTÍCULO 10. SUJETO PASIVO. Son sujetos pasivos del impuesto de industria y "
                  "comercio las personas naturales.\n"
                  "ARTÍCULO 50. SANCIÓN POR NO DECLARAR. Los consorcios que no declaren a "
                  "tiempo pagarán una multa."}


def test_no_solo_en_articulo_de_tramite_es_verde_solo_con_la_bandera(monkeypatch):
    assert verde_verificado.TRAMITE_EN_AUSENCIA is True  # v4
    monkeypatch.setattr(verde_verificado, "TRAMITE_EN_AUSENCIA", False)
    d = decidir(C["consorcios"], BLOQUE, ev("no", pagina="1"), DOC_TRAMITE)
    assert d.motivos == ["concepto_en_documento:1"]
    monkeypatch.setattr(verde_verificado, "TRAMITE_EN_AUSENCIA", True)
    assert decidir(C["consorcios"], BLOQUE, ev("no", pagina="1"), DOC_TRAMITE).semaforo == VERDE


def test_no_con_concepto_en_articulo_de_otro_tema_sigue_amarillo(monkeypatch):
    monkeypatch.setattr(verde_verificado, "TRAMITE_EN_AUSENCIA", True)
    doc = {1: DOC_TRAMITE[1] + "\nARTÍCULO 60. TARIFAS. Los consorcios pagarán 5 por mil."}
    d = decidir(C["consorcios"], BLOQUE, ev("no", pagina="1"), doc)
    assert d.motivos == ["concepto_en_documento:1"]


def test_no_con_concepto_antes_del_primer_articulo_sigue_amarillo(monkeypatch):
    monkeypatch.setattr(verde_verificado, "TRAMITE_EN_AUSENCIA", True)
    doc = {1: "IMPUESTO DE INDUSTRIA Y COMERCIO\nLos consorcios también pagan.\n"
              + DOC_TRAMITE[1].split("\n", 1)[1]}
    d = decidir(C["consorcios"], BLOQUE, ev("no", pagina="1"), doc)
    assert d.motivos == ["concepto_en_documento:1"]


@pytest.mark.parametrize("titulo,tramite", [
    ("sancion por no declarar", True),
    ("notificacion electronica", True),
    ("agentes de retencion del impuesto de industria y comercio", True),
    ("facilidades para el pago", True),
    ("responsabilidad solidaria de los socios", True),
    ("", False),                                   # texto antes del primer artículo
    ("sancion " + "por no declarar " * 8, False),  # cuerpo del artículo tomado como título
    ("tarifas", False),
    ("base gravable", False),
    ("sujeto pasivo", False),
    ("territorialidad del impuesto de industria y comercio", False),
    ("contenido de las liquidaciones oficiales", False),
    # un título que nombra un elemento del ICA nunca es de trámite, aunque tenga una palabra
    # de trámite: puede regular el elemento
    ("pago anticipado del impuesto", False),
    ("periodo de declaracion y pago", False),
    ("periodo fiscal retencion de industria y comercio", False),
    ("sucesiones iliquidas", False),
    ("tecnologias de la informacion y las comunicaciones", False),
    ("sancion a contribuyentes del regimen simplificado", False),
    ("entidades de interes publico", False),
])
def test_es_titulo_tramite(titulo, tramite):
    assert verde_verificado.es_titulo_tramite(titulo) is tramite


# ---- Hito 2, paso 2: cita literal en el folio contiguo al anotado ----

def test_cita_en_folio_vecino_es_verde_solo_con_la_bandera(monkeypatch):
    assert verde_verificado.CITA_FOLIO_VECINO is True  # v4
    monkeypatch.setattr(verde_verificado, "CITA_FOLIO_VECINO", False)
    assert decidir(C["persona_natural"], BLOQUE, ev("si", pagina="3"), DOC).semaforo == AMARILLO
    monkeypatch.setattr(verde_verificado, "CITA_FOLIO_VECINO", True)
    for pag in ("3", "1"):  # folio siguiente y anterior al de la cita (2)
        d = decidir(C["persona_natural"], BLOQUE, ev("si", pagina=pag), DOC)
        assert d.semaforo == VERDE and d.pagina_encontrada == 2


def test_cita_a_dos_folios_sigue_amarilla(monkeypatch):
    monkeypatch.setattr(verde_verificado, "CITA_FOLIO_VECINO", True)
    doc = {**DOC, 4: "ARTÍCULO 13. VIGENCIA. Rige desde su publicación."}
    d = decidir(C["persona_natural"], BLOQUE, ev("si", pagina="4"), doc)
    assert "cita_no_verificada:pagina_desplazada" in d.motivos


def test_cita_repetida_en_dos_folios_sigue_amarilla(monkeypatch):
    # si la cita está en dos folios no se sabe de qué artículo es
    monkeypatch.setattr(verde_verificado, "CITA_FOLIO_VECINO", True)
    doc = {**DOC, 4: DOC[2]}
    d = decidir(C["persona_natural"], BLOQUE, ev("si", pagina="3"), doc)
    assert "cita_no_verificada:pagina_desplazada" in d.motivos


def test_cita_repartida_entre_folios_no_cuenta_como_vecina():
    from motor.verificacion import ResultadoCita
    r = ResultadoCita("pagina_desplazada", 3, 2, 95.0, {}, entre_paginas=True)
    assert verde_verificado.cita_en_folio_vecino(r, CITA_ICA, DOC) is False
    r = ResultadoCita("pagina_desplazada", 3, 2, 100.0, {})
    assert verde_verificado.cita_en_folio_vecino(r, CITA_ICA, DOC) is True
    r = ResultadoCita("pagina_desplazada", None, 2, 100.0, {})  # sin folio anotado
    assert verde_verificado.cita_en_folio_vecino(r, CITA_ICA, DOC) is False


# ---- Hito 2, paso 6: artículo «paraguas» de los elementos del ICA ----

DOC_PARAGUAS = {1: "IMPUESTO DE INDUSTRIA Y COMERCIO\n"
                   "ARTÍCULO 30. ELEMENTOS DEL IMPUESTO DE INDUSTRIA Y COMERCIO. Los elementos "
                   "del impuesto son: sujeto pasivo: las personas naturales, jurídicas, los "
                   "consorcios y uniones temporales que realicen actividades gravadas."}
CITA_PARAGUAS = "las personas naturales, jurídicas, los consorcios y uniones temporales"


def test_si_de_articulo_paraguas_es_verde_solo_con_la_bandera(monkeypatch):
    assert verde_verificado.ARTICULO_PARAGUAS is True  # v5
    monkeypatch.setattr(verde_verificado, "ARTICULO_PARAGUAS", False)
    d = decidir(C["consorcios"], BLOQUE, ev("si", CITA_PARAGUAS, "1"), DOC_PARAGUAS)
    assert d.motivos == ["articulo_de_otro_elemento"]
    monkeypatch.setattr(verde_verificado, "ARTICULO_PARAGUAS", True)
    d = decidir(C["consorcios"], BLOQUE, ev("si", CITA_PARAGUAS, "1"), DOC_PARAGUAS)
    assert d.semaforo == VERDE


def test_paraguas_sigue_exigiendo_el_concepto_en_la_cita(monkeypatch):
    monkeypatch.setattr(verde_verificado, "ARTICULO_PARAGUAS", True)
    d = decidir(C["sucesiones_iliquidas"], BLOQUE, ev("si", CITA_PARAGUAS, "1"), DOC_PARAGUAS)
    assert d.semaforo == AMARILLO and "sin_soporte" in d.motivos


def test_paraguas_no_vale_para_base_gravable_especial(monkeypatch):
    monkeypatch.setattr(verde_verificado, "ARTICULO_PARAGUAS", True)
    pre = "elementos_del_tributo.base_gravable_especial"
    campo = Campo(key=f"{pre}.patrimonios_autonomos", nombre="Patrimonios autónomos",
                  columna="X", tipo="si_no")
    b = Bloque(key=pre, nombre="Base especial", hoja="Elementos del tributo",
               columnas={"art": "A", "pag": "B", "cita": "C"}, campos=[campo])
    doc = {1: "IMPUESTO DE INDUSTRIA Y COMERCIO\nARTÍCULO 30. ELEMENTOS DEL TRIBUTO. En el caso "
              "de los patrimonios autónomos se tomará el ingreso."}
    d = decidir(campo, b, Evidencia("si", "En el caso de los patrimonios autónomos se tomará",
                                    "1", True), doc)
    assert "articulo_de_otro_elemento" in d.motivos


@pytest.mark.parametrize("titulo, paraguas", [
    ("elementos del impuesto de industria y comercio", True),
    ("elementos del tributo", True),
    ("elementos tributarios 1 hecho generador", True),
    ("autorizacion legal", True),
    ("autorizacion legal del impuesto de industria y comercio el impuesto de industria y", True),
    ("el impuesto de industria y comercio autorizado por el articulo 32 de la ley 14 de 1983", True),
    ("elementos del impuesto predial unificado", False),
    ("declaracion", False),
    ("base gravable", False),
    ("", False),
])
def test_es_titulo_paraguas(titulo, paraguas):
    assert verde_verificado.es_titulo_paraguas(titulo) is paraguas


# ---- Hito 2, paso 7: base especial por título «base gravable para <sujeto>» ----

PRE_BE = "elementos_del_tributo.base_gravable_especial"


def _be(sufijo, nombre):
    campo = Campo(key=f"{PRE_BE}.{sufijo}", nombre=nombre, columna="X", tipo="si_no")
    b = Bloque(key=PRE_BE, nombre="Base especial", hoja="Elementos del tributo",
               columnas={"art": "A", "pag": "B", "cita": "C"}, campos=[campo])
    return campo, b


DOC_COOP = {1: "IMPUESTO DE INDUSTRIA Y COMERCIO\nARTÍCULO 60. BASE GRAVABLE DE LAS COOPERATIVAS "
               "DE TRABAJO ASOCIADO. Las cooperativas de trabajo asociado tomarán como base el "
               "ingreso descontadas las compensaciones de los asociados."}
CITA_COOP = "Las cooperativas de trabajo asociado tomarán como base el ingreso descontadas"


def test_base_para_el_sujeto_del_campo_es_verde_solo_con_la_bandera(monkeypatch):
    assert verde_verificado.BASE_ESPECIAL_POR_TITULO is True  # v6
    monkeypatch.setattr(verde_verificado, "BASE_ESPECIAL_POR_TITULO", False)
    campo, b = _be("cooperativas_de_trabajo_asociado", "Cooperativas de trabajo asociado")
    d = decidir(campo, b, Evidencia("si", CITA_COOP, "1", True), DOC_COOP)
    assert d.motivos == ["articulo_de_otro_elemento"]
    monkeypatch.setattr(verde_verificado, "BASE_ESPECIAL_POR_TITULO", True)
    assert decidir(campo, b, Evidencia("si", CITA_COOP, "1", True), DOC_COOP).semaforo == VERDE


def test_base_de_otro_sujeto_sigue_amarilla(monkeypatch):
    monkeypatch.setattr(verde_verificado, "BASE_ESPECIAL_POR_TITULO", True)
    campo, b = _be("cooperativas_de_trabajo_asociado", "Cooperativas de trabajo asociado")
    doc = {1: "IMPUESTO DE INDUSTRIA Y COMERCIO\nARTÍCULO 61. BASE GRAVABLE DE LAS ACTIVIDADES "
              "INDUSTRIALES. Las cooperativas de trabajo asociado tomarán como base el ingreso "
              "descontadas las compensaciones."}
    d = decidir(campo, b, Evidencia("si", CITA_COOP, "1", True), doc)
    assert "articulo_de_otro_elemento" in d.motivos


def test_base_y_otra_cosa_o_campo_excluido_sigue_amarilla(monkeypatch):
    monkeypatch.setattr(verde_verificado, "BASE_ESPECIAL_POR_TITULO", True)
    campo, b = _be("patrimonios_autonomos", "Patrimonios autónomos")
    doc = {1: "IMPUESTO DE INDUSTRIA Y COMERCIO\nARTÍCULO 59. BASE GRAVABLE DE LOS PATRIMONIOS "
              "AUTÓNOMOS. En el caso de los patrimonios autónomos se tomará el ingreso."}
    d = decidir(campo, b, Evidencia("si", "En el caso de los patrimonios autónomos se tomará",
                                    "1", True), doc)
    assert "articulo_de_otro_elemento" in d.motivos


@pytest.mark.parametrize("titulo, sufijo, ok", [
    ("base gravable de las cooperativas de trabajo asociado", "cooperativas_de_trabajo_asociado", True),
    ("base gravable para los distribuidores de derivados del petroleo",
     "margen_bruto_de_comercializacion_de_los_combustibles_distribuidor_mayorista", True),
    ("base gravable para las empresas de servicios temporales", "temporales_y_aseo_y_vigilancia", False),
    ("base gravable para agencias de publicidad administradores y corredores",
     "intermediacion_agencias_de_publicidad_administradoras_y_corredoras_de_bienes_inmuebles_y_corredores_de_seguros", True),
    ("base gravable para el transporte terrestre",
     "distribucion_de_ingresos_transporte_terrestre_entre_empresa_y_propietario", True),
    ("base gravable de las entidades integrantes del sistema general de seguridad social en salud",
     "ips_eps_arl_y_ars", True),
    ("base gravable de las mercancias en consignacion", "mercancias_en_consignacion", True),
    ("base gravable de las actividades industriales", "cooperativas_de_trabajo_asociado", False),
    ("base gravable para", "intermediacion_agencias_de_publicidad_administradoras_y_corredoras_de_bienes_inmuebles_y_corredores_de_seguros", False),
    ("base gravable", "cooperativas_de_trabajo_asociado", False),
    ("base gravable y cumplimiento de las obligaciones de las cooperativas", "cooperativas_de_trabajo_asociado", False),
    ("base gravable de los patrimonios autonomos", "patrimonios_autonomos", False),
    ("declaracion de las cooperativas de trabajo asociado", "cooperativas_de_trabajo_asociado", False),
])
def test_es_titulo_de_base_del_sujeto(titulo, sufijo, ok):
    assert verde_verificado.es_titulo_base_del_sujeto(titulo, sufijo) is ok


# ---- Hito 2, paso 7: causación de servicios públicos citada de un artículo de base ----

PRE_SP = "elementos_del_tributo.causacion_de_los_servicios_publicos_domiciliarios_para_el_ica"


@pytest.mark.parametrize("titulo, ok", [
    ("base gravable", True),
    ("bases gravables especiales para algunos contribuyentes", True),
    ("base gravable para las empresas de servicios publicos", True),
    ("normas especiales de territorialidad del ingreso", True),
    ("causacion del impuesto", True),
    ("deduccion o exclusion de ingresos por actividades no sujetas", False),
    ("base gravable del impuesto predial", False),
    ("declaracion", False),
])
def test_es_titulo_de_servicios_publicos(titulo, ok):
    assert verde_verificado.es_titulo_servicios_publicos(titulo) is ok


def test_causacion_sp_desde_base_gravable_es_verde_solo_con_la_bandera(monkeypatch):
    assert verde_verificado.CAUSACION_SP_POR_TITULO is True  # v6
    monkeypatch.setattr(verde_verificado, "CAUSACION_SP_POR_TITULO", False)
    campo = Campo(key=f"{PRE_SP}.transporte_de_gas_combustible",
                  nombre="Transporte de gas combustible", columna="X", tipo="si_no")
    b = Bloque(key=PRE_SP, nombre="Causación servicios públicos", hoja="Elementos del tributo",
               columnas={"art": "A", "pag": "B", "cita": "C"}, campos=[campo])
    doc = {1: "IMPUESTO DE INDUSTRIA Y COMERCIO\nARTÍCULO 40. BASE GRAVABLE. En las actividades "
              "de transporte de gas combustible, el impuesto se causará sobre los ingresos "
              "promedio obtenidos por esa actividad, si la puerta de ciudad está en el municipio."}
    cita = "de transporte de gas combustible, el impuesto se causará sobre los ingresos"
    d = decidir(campo, b, Evidencia("si", cita, "1", True), doc)
    assert d.motivos == ["articulo_de_otro_elemento"]
    monkeypatch.setattr(verde_verificado, "CAUSACION_SP_POR_TITULO", True)
    assert decidir(campo, b, Evidencia("si", cita, "1", True), doc).semaforo == VERDE


def test_transporte_de_gas_sin_puerta_de_ciudad_no_es_verde(monkeypatch):
    monkeypatch.setattr(verde_verificado, "CAUSACION_SP_POR_TITULO", True)
    campo = Campo(key=f"{PRE_SP}.transporte_de_gas_combustible",
                  nombre="Transporte de gas combustible", columna="X", tipo="si_no")
    b = Bloque(key=PRE_SP, nombre="Causación servicios públicos", hoja="Elementos del tributo",
               columnas={"art": "A", "pag": "B", "cita": "C"}, campos=[campo])
    doc = {1: "IMPUESTO DE INDUSTRIA Y COMERCIO\nARTÍCULO 40. BASE GRAVABLE. Las empresas de "
              "transporte de gas combustible pagarán sobre sus ingresos brutos."}
    cita = "Las empresas de transporte de gas combustible pagarán sobre sus ingresos brutos"
    d = decidir(campo, b, Evidencia("si", cita, "1", True), doc)
    assert d.semaforo == AMARILLO and "sin_soporte" in d.motivos


# ---- v7: periodicidad compuesta con declaración bimestral (holdout prueba, D006) ----

PPRE = "elementos_del_tributo.periodo_gravable"
PERIODO = Bloque(
    key=PPRE, nombre="Periodo gravable", hoja="Elementos del tributo",
    columnas={"art": "A", "pag": "B", "cita": "C"},
    campos=[_c("condiciones_de_periodicidad_si_son_mas_de_un_periodo",
               "Condiciones de periodicidad si son más de un periodo", pre=PPRE)])
DOC_BIMESTRAL = {
    1: "IMPUESTO DE INDUSTRIA Y COMERCIO\n"
       "ARTÍCULO 64. PERIODO GRAVABLE DEL IMPUESTO DE INDUSTRIA Y COMERCIO. El período gravable "
       "del impuesto de industria y comercio es igual al año inmediatamente anterior.\n"
       "ARTÍCULO 65. PAGO VOLUNTARIO. Los responsables podrán presentar de forma voluntaria la "
       "declaración de industria y comercio de manera bimestral.",
}


def test_no_de_periodicidad_con_declaracion_bimestral_es_amarillo():
    d = decidir(PERIODO.campos[0], PERIODO,
                Evidencia("no", "El período gravable del impuesto de industria y comercio es "
                                "igual al año inmediatamente anterior", "1", True), DOC_BIMESTRAL)
    assert d.semaforo == AMARILLO
    assert any(m.startswith("concepto_en_documento") for m in d.motivos)
