from pathlib import Path

import pymupdf

from motor.tabla_tarifas import (AMARILLO, VERDE, comprobar, limpiar_actividad,
                                 tarifa_en_orden, tabla_verificada)
from motor.tarifas_ciiu import FilaCruda

X_COD, X_DESC, X_TAR = 60, 130, 480


def _pdf(tmp_path: Path, paginas: list[list[str] | None], nombre="t.pdf") -> Path:
    """Una página por elemento: lista de (código, descripción, tarifa) en texto de tabla, o None
    para una página de texto corrido sin tabla."""
    doc = pymupdf.open()
    for contenido in paginas:
        pg = doc.new_page(width=612, height=1008)
        y = 60
        if contenido is None:
            pg.insert_text((60, y), "ARTÍCULO 5. TEXTO CORRIDO SIN TABLA.", fontsize=9)
            continue
        for linea in contenido:
            if isinstance(linea, str):
                pg.insert_text((60, y), linea, fontsize=9)
            else:
                cod, desc, tar = linea
                pg.insert_text((X_COD, y), cod, fontsize=9)
                pg.insert_text((X_DESC, y), desc, fontsize=9)
                if tar is not None:
                    pg.insert_text((X_TAR, y), tar, fontsize=9)
            y += 22
    ruta = tmp_path / nombre
    doc.save(ruta)
    return ruta


ICA = ["IMPUESTO DE INDUSTRIA Y COMERCIO", "ARTÍCULO 40. TARIFAS. Las tarifas son:",
       "CÓDIGO ACTIVIDAD TARIFA X MIL"]


def _textos(ruta: Path) -> dict[int, str]:
    with pymupdf.open(ruta) as d:
        return {i + 1: p.get_text() for i, p in enumerate(d)}


def test_tabla_simple_es_verde(tmp_path):
    ruta = _pdf(tmp_path, [ICA + [("101", "Producción de alimentos", "5"),
                                  ("201", "Venta de víveres", "7"),
                                  ("301", "Cafeterías y restaurantes", "8")]])
    t = tabla_verificada(ruta, [1], None, _textos(ruta))
    assert [(f.codigo, f.tarifa_por_mil, f.semaforo) for f in t.filas] == [
        ("101", "5", VERDE), ("201", "7", VERDE), ("301", "8", VERDE)]
    assert t.filas[2].actividad == "Cafeterías y restaurantes"
    assert t.filas[0].folio == 1


def test_tabla_dos_folios_despues_de_la_cita(tmp_path):
    ruta = _pdf(tmp_path, [None, None, ICA + [("101", "Producción", "5"), ("201", "Venta", "7"),
                                              ("301", "Servicios", "8")]])
    t = tabla_verificada(ruta, [1], None, _textos(ruta))
    assert len(t.filas) == 3 and t.paginas == [3]


def test_tabla_lejos_de_la_cita_no_se_busca(tmp_path):
    ruta = _pdf(tmp_path, [None, None, None, None, None,
                           ICA + [("101", "A", "5"), ("201", "B", "7"), ("301", "C", "8")]])
    t = tabla_verificada(ruta, [1], None, _textos(ruta))
    assert t.filas == [] and t.motivo == "sin_tabla"


def test_pagina_vecina_escaneada_bloquea(tmp_path):
    ruta = _pdf(tmp_path, [ICA + [("101", "A", "5"), ("201", "B", "7"), ("301", "C", "8")], None])
    t = tabla_verificada(ruta, [1], {1}, _textos(ruta))
    assert t.filas == [] and t.motivo == "tabla_no_digital"


def test_tabla_de_otro_tributo_es_amarilla(tmp_path):
    ruta = _pdf(tmp_path, [["IMPUESTO DE AVISOS Y TABLEROS", "ARTÍCULO 70. TARIFAS DE AVISOS.",
                            "CÓDIGO ACTIVIDAD TARIFA X MIL",
                            ("101", "Avisos luminosos", "5"), ("201", "Vallas", "7"),
                            ("301", "Pasacalles", "8")]])
    t = tabla_verificada(ruta, [1], None, _textos(ruta))
    assert t.filas and all(f.semaforo == AMARILLO and f.motivo.startswith("fila_otro_tributo")
                           for f in t.filas)


def fc(codigo, desc, tarifas, unidad="por_mil", pagina=1):
    return FilaCruda(codigo, desc, tarifas, unidad, pagina)


TEXTO = "101 Producción de alimentos 5\n201 Venta de víveres 7\n301 Cafeterías 0,8 %\n401 Bancos 0\n"


def test_comprobar_motivos():
    filas = [fc("101", "Producción de alimentos", ["5"]),
             fc("201", "Venta de víveres", ["7", "9"]),
             fc("301", "Cafeterías", ["0,8"], "porcentaje"),
             fc("401", "Bancos", ["0"]),
             fc("501", "Sin unidad", ["6"], None),
             fc("", "Demás actividades", ["10"])]
    texto = TEXTO + "501 Sin unidad 6\nDemás actividades 10\n"
    r = {f.codigo: (f.semaforo, f.motivo, f.tarifa_por_mil) for f in comprobar(filas, {1: texto})}
    assert r["101"] == (VERDE, "", "5")
    assert r["201"][:2] == (AMARILLO, "fila_varias_tarifas")
    assert r["301"] == (VERDE, "", "8")
    assert r["401"][:2] == (AMARILLO, "fila_tarifa_cero")
    assert r["501"][:2] == (AMARILLO, "fila_sin_unidad")
    assert r[""][:2] == (AMARILLO, "fila_sin_codigo")


def test_codigo_repetido_con_otra_tarifa_es_amarillo():
    filas = [fc("101", "Producción", ["5"]), fc("101", "Producción", ["7"])]
    r = comprobar(filas, {1: "101 Producción 5\n101 Producción 7\n"})
    assert all(f.semaforo == AMARILLO and f.motivo == "fila_codigo_repetido" for f in r)


def test_tarifa_en_orden():
    texto = "101 Producción de alimentos 5\n201 Venta de víveres del decreto 7 de 2001 7\n301 Otra 8"
    assert tarifa_en_orden(texto, "101", "201", "5", "por_mil")
    # la tarifa de la fila es el 7, pero el 7 aparece dos veces entre los códigos: ambiguo
    assert not tarifa_en_orden(texto, "201", "301", "7", "por_mil")
    # el texto plano pone otra tarifa entre los códigos
    assert not tarifa_en_orden(texto, "101", "201", "8", "por_mil")
    # última fila: hasta el final del texto
    assert tarifa_en_orden(texto, "301", None, "8", "por_mil")
    # código ausente o repetido en el folio
    assert not tarifa_en_orden(texto, "999", None, "8", "por_mil")
    assert not tarifa_en_orden(texto + "\n301 Otra 8", "301", None, "8", "por_mil")
    # misma tarifa escrita de otra forma
    assert tarifa_en_orden("101 A 5.0 x 1000\n201 B", "101", "201", "5", "por_mil")
    assert tarifa_en_orden("101 A 0,5 %\n201 B", "101", "201", "0,5", "porcentaje")


def test_fila_con_orden_distinto_es_amarilla():
    filas = [fc("101", "Producción", ["5"]), fc("201", "Venta", ["7"])]
    r = comprobar(filas, {1: "101 Producción 7\n201 Venta 5\n"})
    assert all(f.semaforo == AMARILLO and f.motivo == "fila_orden_distinto" for f in r)


def test_limpiar_actividad():
    assert limpiar_actividad("Fabricación de artículos de piel mil INDUSTRIAL", "1420") == \
        "Fabricación de artículos de piel"
    assert limpiar_actividad("Comercialización de equipo óptico 1000", "218") == \
        "Comercialización de equipo óptico"
    assert limpiar_actividad("813 Actividades de paisajismo", "8130") == "Actividades de paisajismo"
    assert limpiar_actividad("Venta de víveres Carrera 20 Nº 20 – 37", "201",
                             pies=["Carrera 20 Nº 20 – 37"]) == "Venta de víveres"
    assert limpiar_actividad("Régimen de prima media con prestación mil SERVICIOS definida (RPM)",
                             "6531") == "Régimen de prima media con prestación definida (RPM)"


def test_tabla_sigue_en_pagina_con_pocas_filas(tmp_path):
    ruta = _pdf(tmp_path, [ICA + [("101", "A", "5"), ("201", "B", "7"), ("301", "C", "8")],
                           [("401", "Bancos", "9"), ("402", "Seguros", "6"),
                            ("403", "Fiducias", None)]])
    t = tabla_verificada(ruta, [1], None, _textos(ruta))
    assert t.paginas == [1, 2]
    assert [f.codigo for f in t.filas] == ["101", "201", "301", "401", "402", "403"]


def test_tarifa_por_mes_o_por_dia_no_es_por_mil():
    filas = [fc("501", "Vendedores ambulantes", ["1"]), fc("502", "Vendedores estacionarios", ["5"]),
             fc("503", "Casetas", ["2"])]
    texto = "501 Vendedores ambulantes 1 por día\n502 Vendedores estacionarios 5 por mes\n" \
            "503 Casetas 2 UVT\n"
    r = comprobar(filas, {1: texto})
    assert all(f.semaforo == AMARILLO and f.motivo == "fila_unidad_no_por_mil" for f in r)


def test_actividad_de_la_fila_vecina_es_amarilla():
    # el lector pegó a 302 la descripción de otra fila; en el texto 302 es «Restaurantes»
    filas = [fc("301", "Lavanderías", ["5"]), fc("302", "Lavanderías y teñido", ["5.5"])]
    texto = "301 Lavanderías 5\n302 Restaurantes y cafés 5.5\n"
    r = {f.codigo: f for f in comprobar(filas, {1: texto})}
    assert r["301"].semaforo == VERDE
    assert r["302"].semaforo == AMARILLO and r["302"].motivo == "fila_actividad_distinta"


def test_actividad_amplia_se_usa_si_el_texto_la_respalda():
    f = FilaCruda("5920", "de grabación de sonido", ["5"], "por_mil", 1,
                  descripcion_amplia="Actividades de grabación de sonido")
    r = comprobar([f], {1: "5920 Actividades de grabación de sonido 5\n"})
    assert r[0].semaforo == VERDE and r[0].actividad == "Actividades de grabación de sonido"


def test_actividad_vacia_es_amarilla():
    r = comprobar([fc("306", "", ["10"])], {1: "306 Moteles 10\n"})
    assert r[0].semaforo == AMARILLO and r[0].motivo == "fila_sin_actividad"


def test_limpiar_actividad_quita_numero_de_pagina():
    assert limpiar_actividad("Instalación de maquinaria Página 34 de 120", "3320") == \
        "Instalación de maquinaria"


def test_encabezado_pegado_a_la_primera_fila_se_quita():
    r = comprobar([fc("401", "CODIGO ACTIVIDADES TARIFA X Bancos y corporaciones", ["5"])],
                  {1: "CODIGO ACTIVIDADES TARIFA X MIL\n401 Bancos y corporaciones 5\n"})
    assert r[0].semaforo == VERDE and r[0].actividad == "Bancos y corporaciones"


def test_actividad_debe_empezar_como_el_texto_de_la_fila():
    # el tramo entre 302 y 303 es largo y contiene las palabras, pero la fila empieza por
    # «Restaurantes»: la actividad que empieza por «limpieza» viene de otra fila
    filas = [fc("302", "limpieza y teñido", ["5.5"]), fc("303", "Hoteles", ["6"])]
    texto = "302 Restaurantes y cafés, lavanderías, limpieza y teñido 5.5\n303 Hoteles 6\n"
    r = {f.codigo: f for f in comprobar(filas, {1: texto})}
    assert r["302"].semaforo == AMARILLO and r["302"].motivo == "fila_actividad_distinta"
    # actividad mutilada al inicio
    r = comprobar([fc("8030", "de detectives e investigadores", ["10"])],
                  {1: "8030 Actividades de detectives e investigadores 10\n"})
    assert r[0].semaforo == AMARILLO
    # la tarifa antes de la descripción no cuenta como primera palabra
    r = comprobar([fc("102", "Producción de cervezas", ["7"])], {1: "102 7,0 Producción de cervezas\n"})
    assert r[0].semaforo == VERDE


def test_actividad_se_corta_en_paragrafo():
    assert limpiar_actividad("Otros servicios y actividades análogas . PARAGRAFO 1. LAS VENTAS",
                             "314") == "Otros servicios y actividades análogas"
    assert limpiar_actividad("Demás Entidades Financieras. Parágrafo 1. Las actividades", "402") \
        == "Demás Entidades Financieras."


def test_actividad_completa_del_texto_plano():
    r = comprobar([fc("203", "Venta de madera y materiales para vidrierías", ["8"])],
                  {1: "203 Venta de madera y materiales para construcción, vidrierías 8\n"})
    assert r[0].semaforo == VERDE
    assert r[0].actividad == "Venta de madera y materiales para construcción, vidrierías"


def test_titulo_en_mayusculas_al_final_se_quita():
    r = comprobar([fc("208", "Demás actividades comerciales ACTIVIDADES DE", ["10"])],
                  {1: "208 Demás actividades comerciales 10 ACTIVIDADES DE SERVICIO\n"})
    assert r[0].semaforo == VERDE and r[0].actividad == "Demás actividades comerciales"


def test_palabra_suelta_repetida_no_es_pie():
    from motor.tabla_tarifas import _pies
    textos = {1: "Concejo Municipal de Sucre\nactividades\n9319 Otras actividades deportivas 3\n",
              2: "Concejo Municipal de Sucre\nactividades\n9321 Parques 10\n"}
    assert _pies(textos, [1, 2]) == ["Concejo Municipal de Sucre"]


def test_varias_tarifas_seguidas_en_el_texto_es_amarilla():
    # el texto plano junta las tarifas de varias filas: no se sabe cuál es la de 204
    filas = [fc("204", "Venta de textos", ["5.5"]), fc("205", "Venta de licores", ["10"])]
    r = comprobar(filas, {1: "204 Venta de textos 3.5 4.0 5.5 10.0\n205 Venta de licores 10\n"})
    assert r[0].semaforo == AMARILLO and r[0].motivo == "fila_orden_distinto"


def test_corte_solo_en_articulo_o_paragrafo_numerado():
    assert limpiar_actividad("Demás servicios no establecidas en este articulo.", "310") == \
        "Demás servicios no establecidas en este articulo."
    assert limpiar_actividad("Demás financieras ARTÍCULO 104º TARIFA", "404") == "Demás financieras"


# ---- unidad de la tabla (Hito 3, camino B, ronda 2: diseñada con `nuevos`) ----

SIN_UNIDAD = ["IMPUESTO DE INDUSTRIA Y COMERCIO", "ARTÍCULO 40. TARIFAS. Las tarifas son:",
              "CÓDIGO ACTIVIDAD TARIFA"]
FILAS3 = [("101", "Producción de alimentos", "5"), ("201", "Venta de víveres", "7"),
          ("301", "Cafeterías y restaurantes", "8")]


def _semaforos(ruta, citadas=(1,)):
    t = tabla_verificada(ruta, list(citadas), None, _textos(ruta))
    return [(f.codigo, f.tarifa_por_mil, f.semaforo, f.motivo) for f in t.filas]


def test_sin_unidad_en_ningun_lado_sigue_amarilla(tmp_path):
    ruta = _pdf(tmp_path, [SIN_UNIDAD + FILAS3])
    assert {m for *_, m in _semaforos(ruta)} == {"fila_sin_unidad"}


def test_unidad_en_la_celda_con_punto_final(tmp_path):
    # Pajarito: «12 por Mil.»
    ruta = _pdf(tmp_path, [SIN_UNIDAD + [(c, d, f"{t} por Mil.") for c, d, t in FILAS3]])
    assert [(c, t, s) for c, t, s, _ in _semaforos(ruta)] == [
        ("101", "5", VERDE), ("201", "7", VERDE), ("301", "8", VERDE)]


def test_unidad_en_la_celda_guardada_como_otra_linea(tmp_path):
    # Cucunubá: «4» y «x 1000» a la misma altura, pero el PDF los guarda como líneas distintas
    ruta = _pdf(tmp_path, [SIN_UNIDAD + FILAS3])
    doc = pymupdf.open(ruta)
    pg = doc[0]
    y = 60 + 22 * len(SIN_UNIDAD)
    for _ in FILAS3:
        pg.insert_text((X_TAR + 28, y), "x 1000", fontsize=9)
        y += 22
    ruta2 = tmp_path / "t2.pdf"
    doc.save(ruta2)
    assert {s for _, _, s, _ in _semaforos(ruta2)} == {VERDE}


def test_encabezado_partido_en_lineas(tmp_path):
    # Guatapé «TARIF / A POR / MIL», Pueblo Rico «MILAJ / E X / 1000»
    for partes in (["TARIF", "A POR", "MIL"], ["MILAJ", "E X", "1000"], ["Tarifa", "(x", "1.000)"]):
        ruta = _pdf(tmp_path, [SIN_UNIDAD[:2] + ["CÓDIGO ACTIVIDAD"] + partes + FILAS3])
        assert {s for _, _, s, _ in _semaforos(ruta)} == {VERDE}, partes


def test_encabezado_milaje(tmp_path):
    # Santa Rosa de Osos: columna «MILAJE»
    ruta = _pdf(tmp_path, [SIN_UNIDAD[:2] + ["CÓDIGO", "DESCRIPCIÓN ACTIVIDAD", "MILAJE"] + FILAS3])
    assert {s for _, _, s, _ in _semaforos(ruta)} == {VERDE}


def test_milaje_en_texto_corrido_no_es_encabezado(tmp_path):
    ruta = _pdf(tmp_path, [SIN_UNIDAD[:2] + ["el milaje lo fija la ley para cada caso", "CÓDIGO"]
                           + FILAS3])
    assert {m for *_, m in _semaforos(ruta)} == {"fila_sin_unidad"}


def test_encabezado_en_la_pagina_anterior(tmp_path):
    # Mutatá: el artículo y el encabezado «Tarifa (x 1.000)» al final de una página, las filas en
    # la siguiente
    ruta = _pdf(tmp_path, [["IMPUESTO DE INDUSTRIA Y COMERCIO", "ARTÍCULO 40. TARIFAS.",
                            "Clase Descripción Tarifa (x 1.000)"], FILAS3])
    assert [(c, s) for c, _, s, _ in _semaforos(ruta)] == [
        ("101", VERDE), ("201", VERDE), ("301", VERDE)]


def test_encabezado_de_otro_articulo_en_la_pagina_anterior_no_cuenta(tmp_path):
    ruta = _pdf(tmp_path, [["IMPUESTO DE INDUSTRIA Y COMERCIO", "ARTÍCULO 39. OTRA TABLA.",
                            "Clase Descripción Tarifa (x 1.000)",
                            "ARTÍCULO 40. TARIFAS. Las tarifas son las siguientes:"], FILAS3])
    assert {m for *_, m in _semaforos(ruta)} == {"fila_sin_unidad"}


def test_encabezado_en_la_pagina_anterior_sin_articulo_en_ella(tmp_path):
    # Pueblo Rico: el artículo empieza dos páginas antes; el encabezado queda al pie de la anterior
    ruta = _pdf(tmp_path, [None, ["IMPUESTO DE INDUSTRIA Y COMERCIO", "las siguientes tarifas:",
                                  "CÓDIGO DESCRIPCIÓN", "MILAJ", "E X", "1000"], FILAS3])
    assert {s for _, _, s, _ in _semaforos(ruta, (2,))} == {VERDE}


def test_articulo_nuevo_en_la_pagina_de_la_tabla_anula_la_pagina_anterior(tmp_path):
    ruta = _pdf(tmp_path, [["IMPUESTO DE INDUSTRIA Y COMERCIO", "Clase Descripción Tarifa (x 1.000)"],
                           ["ARTÍCULO 41. TARIFAS DE LA SOBRETASA. Son las siguientes:"] + FILAS3])
    assert {m for *_, m in _semaforos(ruta)} == {"fila_sin_unidad"}
