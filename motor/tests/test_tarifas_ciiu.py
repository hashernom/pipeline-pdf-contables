from pathlib import Path

import pymupdf
import pytest

from motor import config
from motor.tarifas_ciiu import SECCION_CAMPO, cargar_ciiu, leer_filas, seccion_de

X_COD, X_DESC, X_TAR = 60, 130, 480


@pytest.fixture(scope="module")
def ciiu():
    return cargar_ciiu(config.CIIU)


def pagina_sintetica(tmp_path: Path, filas: list[tuple], encabezado: str | None = "TARIFA X MIL",
                     extra: list[tuple] = (), x_cod=X_COD, x_desc=X_DESC, x_tar=X_TAR,
                     nombre="p.pdf") -> pymupdf.Page:
    """filas: (codigo, [lineas de descripcion], tarifa | None, linea_de_la_tarifa).
    extra: (x, y, texto) sueltos (folios, pies de página)."""
    doc = pymupdf.open()
    pg = doc.new_page(width=612, height=1008)
    y = 80
    if encabezado:
        pg.insert_text((x_cod, y), "CÓDIGO CIIU", fontsize=9)
        pg.insert_text((x_desc, y), "DESCRIPCIÓN", fontsize=9)
        pg.insert_text((x_tar, y), encabezado, fontsize=9)
        y += 24
    for codigo, lineas, tarifa, linea_tar in filas:
        pg.insert_text((x_cod, y), codigo, fontsize=9)
        for i, l in enumerate(lineas):
            pg.insert_text((x_desc, y + 12 * i), l, fontsize=9)
        if tarifa is not None:
            pg.insert_text((x_tar, y + 12 * linea_tar), tarifa, fontsize=9)
        y += 12 * max(len(lineas), 1) + 10
    for x, yy, t in extra:
        pg.insert_text((x, yy), t, fontsize=9)
    ruta = tmp_path / nombre
    doc.save(ruta)
    return pymupdf.open(ruta)[0]


def test_seccion_de_clase_grupo_y_sufijo(ciiu):
    assert seccion_de("4711", ciiu) == "G"
    assert seccion_de("471", ciiu) == "G"
    assert seccion_de("9329A", ciiu) == "R"
    assert seccion_de("2204", ciiu) is None
    assert seccion_de("0090", ciiu) is None


def test_seccion_campo_cubre_a_s():
    assert sorted(SECCION_CAMPO) == list("ABCDEFGHIJKLMNOPQRS")
    assert SECCION_CAMPO["A"] == "agricultura_ganaderia_caza_silvicultura_y_pesca"
    assert SECCION_CAMPO["S"] == "otras_actividades_de_servicios"


def test_filas_de_tabla_sin_lineas(tmp_path):
    pg = pagina_sintetica(tmp_path, [
        ("9329A", ["Otras actividades recreativas y de", "esparcimiento que tengan", "normas técnicas"], "7", 1),
        ("9511", ["Mantenimiento y reparación de computadores"], "10", 0),
        ("9602", ["Peluquería y otros tratamientos de belleza"], "10", 0),
    ], extra=[(300, 980, "Página 41 de 142")])
    filas = leer_filas(pg, 41)
    assert [(f.codigo, f.tarifas) for f in filas] == [("9329A", ["7"]), ("9511", ["10"]), ("9602", ["10"])]
    assert all(f.unidad == "por_mil" and f.pagina == 41 for f in filas)
    assert "esparcimiento" in filas[0].descripcion


def test_codigo_a_la_derecha_y_tarifa_a_media_celda(tmp_path):
    pg = pagina_sintetica(tmp_path, [
        ("454", ["Comercio, mantenimiento y reparación de", "motocicletas y de sus partes", "accesorios."], "7", 1),
        ("471", ["Comercio al por menor en establecimientos", "no especializados."], "4", 1),
        ("492", ["Otras clases de transporte por vía terrestre"], "5", 0),
    ], x_cod=410, x_desc=60, x_tar=510)
    assert [(f.codigo, f.tarifas) for f in leer_filas(pg, 37)] == [("454", ["7"]), ("471", ["4"]), ("492", ["5"])]


def test_numero_dentro_de_descripcion_no_es_tarifa(tmp_path):
    pg = pagina_sintetica(tmp_path, [
        ("9329A", ["Otras actividades recreativas", "(Resolución 1236 de 2017 o la que", "la modifique)"], "7", 0),
        ("9511", ["Mantenimiento de computadores"], "10", 0),
        ("9602", ["Peluquería"], "10", 0),
    ])
    assert [f.tarifas for f in leer_filas(pg, 1)] == [["7"], ["10"], ["10"]]


def test_fila_con_dos_tarifas_queda_con_dos(tmp_path):
    pg = pagina_sintetica(tmp_path, [
        ("4711", ["Comercio al por menor", "con surtido de alimentos"], "5", 0),
        ("4719", ["Comercio al por menor", "no especializado"], "6", 0),
        ("4721", ["Comercio de productos agrícolas"], "6", 0),
    ], extra=[(X_TAR, 104 + 12, "6")])
    assert leer_filas(pg, 1)[0].tarifas == ["5", "6"]


def test_tarifa_en_porcentaje_y_en_celda(tmp_path):
    pg = pagina_sintetica(tmp_path, [
        ("4711", ["Comercio al por menor de alimentos"], "0,7 %", 0),
        ("4719", ["Comercio al por menor no especializado"], "10X1.000", 0),
        ("4721", ["Comercio de productos agrícolas"], "8 x 1000", 0),
    ], encabezado="TARIFA")
    assert [(f.tarifas, f.unidad) for f in leer_filas(pg, 1)] == [
        (["0,7"], "porcentaje"), (["10"], "por_mil"), (["8"], "por_mil")]


def test_sin_unidad_en_celda_ni_encabezado(tmp_path):
    pg = pagina_sintetica(tmp_path, [
        ("4711", ["Comercio al por menor de alimentos"], "7", 0),
        ("4719", ["Comercio no especializado"], "8", 0),
        ("4721", ["Comercio de productos agrícolas"], "8", 0),
    ], encabezado="TARIFA")
    assert {f.unidad for f in leer_filas(pg, 1)} == {None}
    assert {f.unidad for f in leer_filas(pg, 1, unidad_tabla="por_mil")} == {"por_mil"}


def test_codigo_sin_tarifa_queda_sin_tarifas(tmp_path):
    pg = pagina_sintetica(tmp_path, [
        ("9329", ["Otras actividades recreativas n.c.p."], None, 0),
        ("9329A", ["Con normas técnicas"], "7", 0),
        ("9329B", ["Las demás"], "10", 0),
    ])
    assert [(f.codigo, f.tarifas) for f in leer_filas(pg, 1)] == [("9329", []), ("9329A", ["7"]), ("9329B", ["10"])]


def test_pagina_sin_tabla(tmp_path):
    pg = pagina_sintetica(tmp_path, [], encabezado=None, extra=[(60, 100, "ARTÍCULO 5. El impuesto de 2017")])
    assert leer_filas(pg, 1) == []


def _pdf_libre(tmp_path, textos, nombre="libre.pdf"):
    doc = pymupdf.open()
    pg = doc.new_page(width=612, height=1008)
    for x, y, t, *fs in textos:
        pg.insert_text((x, y), t, fontsize=fs[0] if fs else 9)
    doc.save(tmp_path / nombre)
    return pymupdf.open(tmp_path / nombre)[0]


def test_columna_centrada_acepta_codigos_con_sufijo(tmp_path):
    # «9329A» es más ancho que «9511»: centrados, sus x0 difieren más de 4 puntos
    ancho4, ancho5 = pymupdf.get_text_length("9511", fontsize=16), pymupdf.get_text_length("9329A", fontsize=16)
    assert (ancho5 - ancho4) / 2 > 4
    xc = 130
    textos = [(xc - ancho5 / 2, 100, "9329A", 16), (200, 100, "Otras actividades recreativas"), (480, 100, "7"),
              (xc - ancho5 / 2, 130, "9329B", 16), (200, 130, "Las demás recreativas"), (480, 130, "10"),
              (xc - ancho4 / 2, 160, "9511", 16), (200, 160, "Mantenimiento de computadores"), (480, 160, "10"),
              (480, 60, "TARIFA X MIL")]
    filas = leer_filas(_pdf_libre(tmp_path, textos), 1)
    assert [(f.codigo, f.tarifas) for f in filas] == [("9329A", ["7"]), ("9329B", ["10"]), ("9511", ["10"])]


def test_codigo_centrado_en_celda_alta_no_mezcla_descripciones(tmp_path):
    # celdas de tres líneas con el código y la tarifa en la línea del medio
    textos = [(480, 60, "TARIFA X MIL")]
    for k, (cod, palabras) in enumerate([("9511", ("alfa", "beta", "gama")),
                                         ("9512", ("delta", "epsilon", "zeta")),
                                         ("9521", ("eta", "theta", "iota"))]):
        y0 = 100 + 40 * k
        for j, p in enumerate(palabras):
            textos.append((200, y0 + 12 * j, p))
        textos += [(60, y0 + 12, cod), (480, y0 + 12, "10")]
    filas = leer_filas(_pdf_libre(tmp_path, textos), 1)
    propias = [{"alfa", "beta", "gama"}, {"delta", "epsilon", "zeta"}, {"eta", "theta", "iota"}]
    # una palabra a media distancia entre dos códigos es ambigua y se descarta; nunca se mezcla
    for f, suyas, medio in zip(filas, propias, ("beta", "epsilon", "theta")):
        assert set(f.descripcion.split()) <= suyas and medio in f.descripcion.split()
    assert [f.tarifas for f in filas] == [["10"], ["10"], ["10"]]


def test_tarifa_en_ultima_linea_de_celda_alta_es_ambigua(tmp_path):
    pg = pagina_sintetica(tmp_path, [
        ("9329A", ["Otras actividades recreativas y de", "esparcimiento que tengan", "normas técnicas"], "7", 2),
        ("9511", ["Mantenimiento y reparación de computadores"], "10", 0),
        ("9602", ["Peluquería y otros tratamientos de belleza"], "10", 0),
    ])
    assert [f.tarifas for f in leer_filas(pg, 1)] == [["7"], ["7", "10"], ["10"]]


def test_tarifa_equidistante_va_a_las_dos_filas(tmp_path):
    # la tarifa del medio queda más cerca del código siguiente que del suyo: ambigua
    textos = [(480, 60, "TARIFA X MIL"),
              (60, 100, "4711"), (200, 100, "Comercio de alimentos"), (480, 100, "5"),
              (60, 130, "4719"), (200, 130, "Comercio no especializado"),
              (60, 160, "4721"), (200, 160, "Comercio agrícola"), (480, 152, "6"), (480, 160, "6")]
    filas = leer_filas(_pdf_libre(tmp_path, textos), 1)
    assert [f.tarifas for f in filas] == [["5"], ["6"], ["6", "6"]]
