from pathlib import Path

import pymupdf

from motor.tabla_tarifas import (AMARILLO, VERDE, comprobar, cortar_pie, limpiar_actividad,
                                 lineas_de_pie, pie_de_pagina, sigue_en_la_pagina_siguiente,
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


def fc(codigo, desc, tarifas, unidad="por_mil", pagina=1, agrupacion=()):
    return FilaCruda(codigo, desc, tarifas, unidad, pagina, agrupacion=tuple(agrupacion))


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
    # el 7 aparece dos veces entre los códigos: cualquiera que sea el de la fila, vale 7
    assert tarifa_en_orden(texto, "201", "301", "7", "por_mil")
    # dos números distintos entre los códigos: no se sabe cuál es el de la fila
    assert not tarifa_en_orden(texto.replace("decreto 7", "decreto 8"), "201", "301", "7", "por_mil")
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


# ---- columnas vecinas (tipo de actividad y código de agrupación) ----

SANTA_ROSA = ("Comercial\n201\n4711\nComercio al por menor de\nestablecimientos no\n"
              "especializados.\n6\nComercial\n201\n4721\nComercio al por menor de\n"
              "productos agrícolas.\n6\nComercial\n203\n4724\nComercio al por menor de\n"
              "bebidas y tabaco.\n8\nServicios\n304\n9602\nPeluquería y otros\ntratamientos\n7\n")


def test_tipo_y_agrupacion_a_la_izquierda_se_quitan():
    # Santa Rosa de Osos: «Comercial 201» son las columnas de tipo y agrupación, delante del código
    filas = [fc("4711", "Comercial 201 Comercio al por menor de", ["6"], agrupacion=["201"]),
             fc("4721", "Comercial 201 Comercio al por menor de", ["6"], agrupacion=["201"]),
             fc("4724", "Comercio al por menor de Comercial 203", ["8"], agrupacion=["203"]),
             fc("9602", "Servicios 304 Peluquería y otros", ["7"], agrupacion=["304"])]
    r = {f.codigo: f for f in comprobar(filas, {1: SANTA_ROSA})}
    assert all(f.semaforo == VERDE for f in r.values()), [(f.codigo, f.motivo) for f in r.values()]
    assert r["4711"].actividad == "Comercio al por menor de establecimientos no especializados."
    assert r["4724"].actividad == "Comercio al por menor de bebidas y tabaco."
    assert r["9602"].actividad == "Peluquería y otros tratamientos"


MUTATA = ("111\nCultivo de cereales\n105\n7\n112\nCultivo de arroz\n105\n7\n"
          "113\nCultivo de hortalizas\n105\n7\n114\nCultivo de tabaco\n105\n7\n")


def test_agrupacion_a_la_derecha_se_quita():
    # Mutatá: «105» es la columna de agrupación, entre la descripción y la tarifa
    filas = [fc(c, d, ["7"], agrupacion=["105"]) for c, d in [
        ("111", "Cultivo de cereales 105"), ("112", "Cultivo de arroz 105"),
        ("113", "Cultivo de hortalizas 105"), ("114", "Cultivo de tabaco 105")]]
    r = comprobar(filas, {1: MUTATA})
    assert [(f.actividad, f.semaforo) for f in r] == [
        ("Cultivo de cereales", VERDE), ("Cultivo de arroz", VERDE),
        ("Cultivo de hortalizas", VERDE), ("Cultivo de tabaco", VERDE)]


def test_agrupacion_en_medio_de_la_actividad_se_quita():
    # Miraflores: la celda está centrada y el «302» queda entre las líneas de la descripción
    filas = [fc("5630", "Expendio de bebidas dentro del 302 establecimiento", ["6"], agrupacion=["302"]),
             fc("5819", "Otros trabajos de edición", ["5"], agrupacion=["105"])]
    texto = "5630\nExpendio de bebidas dentro del\n302\nestablecimiento\n6\n5819\nOtros trabajos de edición\n105\n5\n"
    assert [(f.actividad, f.semaforo) for f in comprobar(filas, {1: texto})] == [
        ("Expendio de bebidas dentro del establecimiento", VERDE), ("Otros trabajos de edición", VERDE)]


def test_numero_que_no_es_de_la_agrupacion_se_queda():
    filas = [fc("111", "Actividades de la Ley 1559", ["7"]), fc("112", "Cultivo de arroz", ["7"])]
    texto = "111\nActividades de la Ley 1559\n7\n112\nCultivo de arroz\n7\n"
    assert comprobar(filas, {1: texto})[0].actividad == "Actividades de la Ley 1559"


def test_servicios_sin_columna_de_tipo_se_queda():
    # «servicios 304» en una sola fila no hace una columna de tipo: solo se quita el número
    filas = [fc("8010", "Otras actividades de Servicios 304", ["7"], agrupacion=["304"]),
             fc("8020", "Servicios de seguridad", ["7"], agrupacion=["304"])]
    texto = "8010\nOtras actividades de Servicios\n304\n7\n8020\nServicios de seguridad\n304\n7\n"
    assert [f.actividad for f in comprobar(filas, {1: texto})] == [
        "Otras actividades de Servicios", "Servicios de seguridad"]


def test_servicios_al_inicio_sin_agrupacion_se_queda():
    # «Servicios» es la primera palabra de la actividad si no lo sigue un código de agrupación
    filas = [fc("8010", "Servicios de vigilancia privada", ["7"]),
             fc("8020", "Servicios de sistemas de seguridad", ["7"]),
             fc("8030", "Servicios de detectives", ["7"])]
    texto = ("8010\nServicios de vigilancia privada\n7\n8020\nServicios de sistemas de seguridad\n7\n"
             "8030\nServicios de detectives\n7\n")
    assert [f.actividad for f in comprobar(filas, {1: texto})] == [
        "Servicios de vigilancia privada", "Servicios de sistemas de seguridad",
        "Servicios de detectives"]


def test_sigla_entre_parentesis_al_final_no_es_titulo():
    r = comprobar([fc("6531", "Régimen de prima media con prestación definida (RPM) 402", ["10"],
                      agrupacion=["402"])],
                  {1: "6531\nRégimen de prima media con prestación definida (RPM)\n402\n10\n"})
    assert r[0].actividad == "Régimen de prima media con prestación definida (RPM)"


def test_numero_de_division_despues_de_la_tarifa_no_es_tarifa():
    # Támesis: el título de la división siguiente queda entre la tarifa y el código siguiente
    texto = ("0520 Extracción de carbón lignito. 7 División 06. Extracción de petróleo crudo.\n"
             "0610 Extracción de petróleo crudo. 7")
    assert tarifa_en_orden(texto, "0520", "0610", "7", "por_mil")
    texto = "0520 Extracción. 7 Grupo 061 Petróleo\n0610 Extracción. 7"
    assert tarifa_en_orden(texto, "0520", "0610", "7", "por_mil")


def test_multiplicador_por_mil_no_es_tarifa():
    # Chinú: «7 X 1.000» (el 1.000 se lee como 1)
    texto = "101 Alimentos y Bebidas: 7 X 1.000 Productos lácteos\n102 Cerámicas 7 X 1.000"
    assert tarifa_en_orden(texto, "101", "102", "7", "por_mil")
    texto = "101 Alimentos 7 por 1.000\n102 Cerámicas 7"
    assert tarifa_en_orden(texto, "101", "102", "7", "por_mil")
    # «por 2 años» no es el multiplicador
    assert not tarifa_en_orden("101 Alimentos 7 por 2 años\n102 B 7", "101", "102", "7", "por_mil")


def test_prefijo_del_codigo_siguiente_despues_de_la_tarifa_no_es_tarifa():
    # Fusagasugá: «52» es el título del grupo del código siguiente (520)
    texto = "510 Extracción de hulla. 7 52 Extracción de carbón lignito.\n520 Extracción. 7"
    assert tarifa_en_orden(texto, "510", "520", "7", "por_mil")
    # antes de la tarifa no cuenta: no se sabe cuál es la tarifa de la fila
    assert not tarifa_en_orden("510 Hulla 52 Carbón 7\n520 B 7", "510", "520", "7", "por_mil")
    # un número que no es el comienzo del código siguiente sigue siendo ambiguo
    assert not tarifa_en_orden("510 Hulla 7 53 Carbón\n520 B 7", "510", "520", "7", "por_mil")
    # la tarifa misma no se toma por prefijo («10» y el código siguiente 1011)
    assert tarifa_en_orden("0990 Apoyo 10 División 10. Alimentos\n1011 Carne 10", "0990", "1011",
                           "10", "por_mil")


def test_titulo_de_grupo_con_la_misma_tarifa_no_es_ambiguo():
    # Mutatá: entre 240 y 311 queda el título del grupo («Pesca 105 7»), sin código y con la
    # misma tarifa; el lector no arma fila para él
    texto = "240 Servicios de apoyo 105 7\nPesca y acuicultura Pesca 105 7\n311 Pesca marítima 105 7"
    assert tarifa_en_orden(texto, "240", "311", "7", "por_mil")
    filas = [fc("240", "Servicios de apoyo", ["7"]), fc("311", "Pesca marítima", ["7"])]
    assert [f.semaforo for f in comprobar(filas, {1: texto})] == [VERDE, VERDE]
    # si el título trae otra tarifa, ya no se sabe cuál es la de la fila
    texto = texto.replace("Pesca 105 7", "Pesca 105 9")
    assert not tarifa_en_orden(texto, "240", "311", "7", "por_mil")
    # sin ningún número con forma de tarifa tampoco
    assert not tarifa_en_orden("240 Servicios 105\n311 Pesca 7", "240", "311", "7", "por_mil")


def _paginas(cuerpo: dict[int, str], arriba: str = "", abajo: str = "", n: int = 4) -> dict[int, str]:
    """Páginas 1..n con membrete y pie (`{p}` se cambia por el número de la página)."""
    return {p: "\n".join(x for x in (arriba.format(p=p), cuerpo.get(p, "Texto del acuerdo"),
                                     abajo.format(p=p)) if x)
            for p in range(1, n + 1)}


def test_pie_de_pagina_se_quita_de_la_tabla():
    # Silvania: «Página 18 de 64» al pie; el lector arma una fila sin código con «64»
    textos = _paginas({2: "101 Producción de alimentos 5\n201 Venta de víveres 7"},
                      arriba="CONCEJO MUNICIPAL DE SILVANIA", abajo="Página {p} de 64")
    es_pie = pie_de_pagina(textos)
    assert es_pie(2, "Página 2 de", ["64"])
    assert es_pie(2, "Página de 64", ["2"])
    filas = [fc("101", "Producción de alimentos", ["5"], pagina=2),
             fc("201", "Venta de víveres", ["7"], pagina=2),
             fc("", "Página 2 de", ["64"], pagina=2)]
    r = comprobar(filas, textos, es_pie=es_pie)
    assert [f.codigo for f in r] == ["101", "201"]
    assert r[0].semaforo == VERDE
    # sin `es_pie` la fila del pie sigue saliendo, amarilla
    assert [f.motivo for f in comprobar(filas, textos)][-1] == "fila_sin_codigo"


def test_membrete_largo_tambien_cuenta():
    # Guateque: el pie de la tabla va en la octava línea por el membrete
    arriba = "SECRETARIA\nGESTION\nREGISTRO\nCONCEJO\nSISTEMA\nVERSION\nFECHA\nACUERDO No. 22 DE 2017 página {p}"
    es_pie = pie_de_pagina(_paginas({}, arriba=arriba))
    assert es_pie(3, "ACUERDO No. 22 DE 2017 página", ["3"])


def test_fila_sin_codigo_que_no_es_pie_se_queda():
    textos = _paginas({2: "Demás actividades 10\nOtra cosa"}, abajo="Página {p} de 64")
    es_pie = pie_de_pagina(textos)
    assert not es_pie(2, "Demás actividades", ["10"])
    r = comprobar([fc("", "Demás actividades", ["10"], pagina=2)], textos, es_pie=es_pie)
    assert [f.motivo for f in r] == ["fila_sin_codigo"]


def test_linea_repetida_en_dos_paginas_no_es_pie():
    # una tabla copiada dos veces en el acuerdo no es un pie
    textos = _paginas({1: "Agremiaciones 10 por mil", 2: "Agremiaciones 10 por mil"})
    assert not pie_de_pagina(textos)(1, "Agremiaciones por mil", ["10"])


def test_celda_de_tarifa_repetida_no_es_pie():
    # Páez y Mutatá: «7 X 1000» o «7» sueltos al borde de varias páginas son celdas de la tabla
    textos = _paginas({}, abajo="7 X 1000")
    assert not pie_de_pagina(textos)(2, "X 1000", ["7"])
    textos = _paginas({}, abajo="7")
    assert not pie_de_pagina(textos)(2, "", ["7"])


def test_numero_de_pagina_suelto_solo_si_sigue_la_numeracion():
    # Santa Rosa de Osos: «37», «38», «39» al pie de las páginas seguidas
    textos = _paginas({}, abajo="{p}")
    assert pie_de_pagina(textos)(2, "", ["2"])
    # Mutatá: «7» y «8» al pie de dos páginas seguidas son tarifas, no numeración
    textos = {36: "Texto\n7", 37: "Texto\n7", 38: "Texto\n8", 39: "Texto\n8"}
    assert not pie_de_pagina(textos)(37, "", ["7"])
    assert not pie_de_pagina(textos)(38, "", ["8"])
    # Santa Bárbara: tarifas 4, 5, 6 al pie de tres páginas seguidas imitan una numeración
    textos = {25: "Texto\n4", 26: "Texto\n5", 27: "Texto\n6"}
    assert not pie_de_pagina(textos)(26, "", ["5"])


PIE = "Calle 10 No. 9-51 Telefax: (057-4) 849 49 21\nEmail: concejo@tamesis.gov.co"


def test_lineas_de_pie_repetidas():
    lineas = lineas_de_pie(_paginas({}, abajo=PIE))
    assert ("calle", "#", "no", "# #", "telefax", "# #", "#", "#", "#") in lineas
    # una línea que no se repite en tres páginas no es pie
    assert not lineas_de_pie({1: "Texto\n" + PIE, 2: "Texto\n" + PIE})
    # Medellín: una línea de la tabla repetida en 3 de 30 páginas no es pie
    textos = {p: "Texto" for p in range(1, 31)}
    for p in (5, 9, 14):
        textos[p] = "Actividades complementarias al transporte\nTexto"
    assert not lineas_de_pie(textos)
    # una palabra larga que no es dirección web no es pie
    assert ("industriales",) not in lineas_de_pie(_paginas({}, abajo="industriales"))


def test_pie_pegado_a_la_actividad_se_corta():
    # Támesis: la última fila de la página se lleva el pie
    lineas = lineas_de_pie(_paginas({}, abajo=PIE))
    act = "Fabricación de motocicletas. Calle 10 No. 9-51 Telefax: (057-4) 849 49 21 Email: concejo@tamesis.gov.co"
    assert cortar_pie(act, lineas, 3) == "Fabricación de motocicletas."
    # con raya de relleno y el número de página antes del pie (Vegachí, Mutatá)
    assert cortar_pie("Recolección de desechos ________ Calle 10 No. 9-51 Telefax:", lineas, 3) == \
        "Recolección de desechos"
    assert cortar_pie("Extracción de minerales 3 Calle 10 No. 9-51 Telefax: (057-4) 849 49 21", lineas, 3) == \
        "Extracción de minerales"
    # el comienzo del pie corta solo si son tres palabras o más
    assert cortar_pie("Extracción de minerales Calle 10 No.", lineas, 3) == "Extracción de minerales"
    assert cortar_pie("Extracción de minerales Calle 10", lineas, 3) == \
        "Extracción de minerales Calle 10"
    # una sola palabra del pie no basta para cortar
    assert cortar_pie("Venta en la Calle principal", lineas, 3) == "Venta en la Calle principal"
    # sin pie no cambia
    assert cortar_pie("Venta de víveres", lineas, 3) == "Venta de víveres"


def test_direccion_web_sola_es_pie():
    lineas = lineas_de_pie(_paginas({}, abajo="www.pueblorico-risaralda.gov.co"))
    assert cortar_pie("Fabricación de armas. www.pueblorico-risaralda.gov.co", lineas, 2) == \
        "Fabricación de armas."


def test_actividad_con_pie_es_verde_si_el_texto_la_respalda():
    textos = _paginas({2: "101 Producción de alimentos 5\n201 Fabricación de motocicletas. 7"},
                      arriba=PIE)
    filas = [fc("101", "Producción de alimentos", ["5"], pagina=2),
             fc("201", "Fabricación de motocicletas. Calle 10 No. 9-51 Telefax: (057-4) 849 49 21",
                ["7"], pagina=2)]
    r = comprobar(filas, textos, lineas_pie=lineas_de_pie(textos))
    assert [(f.actividad, f.semaforo) for f in r] == [
        ("Producción de alimentos", VERDE), ("Fabricación de motocicletas.", VERDE)]


def test_actividad_cortada_que_queda_incompleta_es_amarilla():
    # Támesis: «… y otros productos de» + pie: la actividad sigue en otra parte
    textos = _paginas({2: "101 Producción de alimentos 5\n201 Fabricación de formas de caucho y otros productos de 7"},
                      arriba=PIE)
    filas = [fc("101", "Producción de alimentos", ["5"], pagina=2),
             fc("201", "Fabricación de formas de caucho y otros productos de Calle 10 No. 9-51", ["7"],
                pagina=2)]
    r = comprobar(filas, textos, lineas_pie=lineas_de_pie(textos))
    assert (r[1].semaforo, r[1].motivo) == (AMARILLO, "fila_actividad_incompleta")


def test_membrete_al_comienzo_se_quita_y_la_actividad_queda():
    # Sucre: la primera fila de la página se lleva el membrete
    lineas = lineas_de_pie(_paginas({}, arriba="MUNICIPIO DE SUCRE\nCONCEJO MUNICIPAL\nNIT 823-002.269.9"))
    act = "MUNICIPIO DE SUCRE CONCEJO MUNICIPAL NIT 823-002.269.9 Confección de prendas de vestir"
    assert cortar_pie(act, lineas, 2) == "Confección de prendas de vestir"


def test_actividad_que_sigue_en_la_pagina_siguiente():
    lineas = lineas_de_pie(_paginas({}, arriba="MUNICIPIO DE MARSELLA", abajo=PIE))
    # Marsella: «… bolsos de mano y artículos» sigue arriba de la página siguiente
    siguiente = "MUNICIPIO DE MARSELLA\nsimilares elaborados en otros materiales\n1940 Fabricación de calzado 7"
    assert sigue_en_la_pagina_siguiente(siguiente, "1940", lineas)
    # títulos en mayúsculas y encabezado de la tabla no son continuación
    siguiente = "MUNICIPIO DE MARSELLA\nCÓDIGO Actividad Tarifa\nSECCIÓN C INDUSTRIAS\n1940 Fabricación 7"
    assert not sigue_en_la_pagina_siguiente(siguiente, "1940", lineas)
    # sin código en la página siguiente, cualquier texto cuenta
    assert sigue_en_la_pagina_siguiente("Parágrafo. Los contribuyentes", None, lineas)


def test_actividad_cortada_que_sigue_es_amarilla():
    textos = _paginas({2: "101 Producción de alimentos 5\n201 Fabricación de motocicletas. 7",
                       3: "y bicicletas\n301 Venta de víveres 7"}, arriba=PIE)
    filas = [fc("101", "Producción de alimentos", ["5"], pagina=2),
             fc("201", "Fabricación de motocicletas. Calle 10 No. 9-51 Telefax: (057-4) 849 49 21",
                ["7"], pagina=2),
             fc("301", "Venta de víveres", ["7"], pagina=3)]
    r = comprobar(filas, textos, lineas_pie=lineas_de_pie(textos))
    assert (r[1].semaforo, r[1].motivo) == (AMARILLO, "fila_actividad_incompleta")


def test_actividad_terminada_en_coma_o_no_es_incompleta():
    from motor.tabla_tarifas import incompleta
    assert incompleta("Consultoría Profesional, Asesoría, Interventoría,")
    assert incompleta("Todas las demás actividades comerciales no")
    assert not incompleta("Venta de víveres")
    # Pueblo Rico: «… (Se corrige por el Art. 273 del Dec» + pie
    assert incompleta("Administración de justicia. (Se corrige por el Art. 273 del Dec")
    assert not incompleta("Administración de justicia. (Se corrige por el Art. 273)")


def test_fila_que_ya_estaba_respaldada_no_pasa_por_la_proteccion():
    # el pie se cortó pero la actividad ya estaba respaldada sin el corte (el texto plano trae el
    # pie en el tramo): la fila sigue como antes, aunque la página siguiente empiece con texto
    textos = _paginas({2: "101 Producción de alimentos 5\n201 Fabricación de motocicletas. 7 Calle 10 No. 9-51 Telefax: (057-4) 849 49 21",
                       3: "y otras cosas\n301 Venta 7"}, arriba=PIE)
    filas = [fc("101", "Producción de alimentos", ["5"], pagina=2),
             fc("201", "Fabricación de motocicletas. Calle 10 No. 9-51 Telefax: (057-4) 849 49 21",
                ["7"], pagina=2)]
    r = comprobar(filas, textos, lineas_pie=lineas_de_pie(textos))
    assert r[1].motivo != "fila_actividad_incompleta"
