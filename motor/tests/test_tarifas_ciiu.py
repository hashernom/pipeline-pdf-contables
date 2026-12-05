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


# ---- Task 2: validación todo-o-nada y recálculo ----
from decimal import Decimal  # noqa: E402

from motor.tarifas_ciiu import FilaCruda, Tabla, leer_tabla, validar  # noqa: E402


def fc(codigo, descripcion, tarifas, unidad="por_mil"):
    return FilaCruda(codigo, descripcion, tarifas, unidad, 1)


ALOJ = [fc("5511", "Alojamiento en hoteles", ["8"]), fc("5530", "Servicio de estancia por horas", ["9"]),
        fc("5611", "Expendio a la mesa de comidas preparadas", ["6,5"])]


def test_tabla_valida_calcula_min_max(ciiu):
    t = validar(ALOJ, ciiu, True)
    assert t.valida and t.motivo is None
    assert t.por_seccion == {"I": (Decimal("6.5"), Decimal("9"))}


def test_porcentaje_a_por_mil(ciiu):
    t = validar([fc("4711", "Comercio al por menor con surtido de alimentos", ["0,7"], "porcentaje")] + ALOJ,
                ciiu, True)
    assert t.por_seccion["G"] == (Decimal("7"), Decimal("7"))


def test_grupo_de_tres_cifras_y_sufijo(ciiu):
    t = validar([fc("471", "Comercio al por menor en establecimientos no especializados", ["4"]),
                 fc("9329A", "Otras actividades recreativas", ["7"]), fc("9329B", "Otras recreativas n.c.p.", ["10"])],
                ciiu, True)
    assert t.por_seccion == {"G": (Decimal("4"), Decimal("4")), "R": (Decimal("7"), Decimal("10"))}


def test_padre_sin_tarifa_con_hijos_con_sufijo_es_valido(ciiu):
    t = validar([fc("9329", "Otras actividades recreativas", [], None),
                 fc("9329A", "Otras actividades recreativas", ["7"]), fc("9329B", "Otras recreativas", ["10"])],
                ciiu, True)
    assert t.valida and t.por_seccion == {"R": (Decimal("7"), Decimal("10"))}


def test_mismo_codigo_misma_tarifa_no_es_duplicada(ciiu):
    assert validar(ALOJ + [fc("5511", "Alojamiento en hoteles", ["8"])], ciiu, True).valida


# ALOJ: sección I con tarifas 6,5 a 9. COM: sección G con 5 a 10.
COM = [fc("4711", "Comercio al por menor con surtido de alimentos", ["5"]),
       fc("4719", "Comercio al por menor no especializado", ["10"])]


@pytest.mark.parametrize("fila,motivo", [
    (fc("4711", "Comercio al por menor de alimentos", [], None), "fila_sin_tarifa"),
    (fc("4711", "Comercio al por menor de alimentos", ["5", "6"]), "varias_tarifas"),
    (fc("4711", "Comercio al por menor de alimentos", ["5"], None), "tarifa_sin_unidad"),
])
def test_fila_dudosa_con_seccion_conocida_solo_tumba_su_seccion(ciiu, fila, motivo):
    t = validar(ALOJ + COM + [fila], ciiu, True)
    assert t.valida and t.motivo == motivo
    assert t.inseguras == {"G"} and "G" not in t.por_seccion
    assert t.por_seccion["I"] == (Decimal("6.5"), Decimal("9"))


@pytest.mark.parametrize("fila,motivo", [
    (fc("", "Demás actividades", ["7"]), "fila_sin_codigo"),
    (fc("2204", "Venta de maderas", ["7"]), "codigo_no_ciiu"),
    (fc("4711", "Discotecas y bares", ["7"]), "descripcion_no_coincide"),
])
def test_fila_sin_seccion_solo_tumba_las_secciones_cuyo_rango_no_la_contiene(ciiu, fila, motivo):
    # tarifa 7: dentro de G (5–10), fuera de I (6,5–9 la contiene) → probamos con 12 abajo
    t = validar(ALOJ + COM + [fila], ciiu, True)
    assert t.valida and t.motivo == motivo and t.inseguras == set()
    fuera = FilaCruda(fila.codigo, fila.descripcion, ["12"], "por_mil", 1)
    t = validar(ALOJ + COM + [fuera], ciiu, True)
    assert t.inseguras == {"G", "I"} and t.por_seccion == {}


def test_tarifa_igual_a_un_extremo_no_mueve_el_rango(ciiu):
    t = validar(ALOJ + COM + [fc("2204", "Venta de maderas", ["10"])], ciiu, True)
    assert t.inseguras == {"I"} and t.por_seccion == {"G": (Decimal("5"), Decimal("10"))}


def test_fila_sin_seccion_y_sin_tarifa_legible_invalida_todo(ciiu):
    for fila in (fc("2204", "Venta de maderas", [], None), fc("2204", "Venta de maderas", ["7"], None)):
        t = validar(ALOJ + COM + [fila], ciiu, True)
        assert not t.valida and t.por_seccion == {}


def test_mismo_codigo_otra_tarifa_es_duplicada(ciiu):
    t = validar(ALOJ + [fc("5511", "Alojamiento en hoteles", ["10"])], ciiu, True)
    assert (t.valida, t.motivo, t.por_seccion) == (False, "tabla_duplicada", {})


def test_palabras_genericas_no_bastan_para_coincidir(ciiu):
    # 4711 oficial: «Comercio al por menor ... alimentos ...»; «comercio» sola no prueba nada
    t = validar(ALOJ + [fc("4711", "Comercio de vehículos", ["10"])], ciiu, True)
    assert t.motivo == "descripcion_no_coincide" and "G" not in t.por_seccion


def test_sin_mencion_ciiu_exige_diez_filas(ciiu):
    assert validar(ALOJ, ciiu, nombra_ciiu=False).motivo == "pocas_filas_sin_ciiu"
    diez = [fc(c, d, ["8"]) for c, d in [("5511", "Alojamiento en hoteles"), ("5512", "Alojamiento en apartahoteles"),
            ("5513", "Alojamiento en centros vacacionales"), ("5514", "Alojamiento rural"),
            ("5519", "Otros tipos de alojamientos para visitantes"), ("5520", "Actividades de zonas de camping"),
            ("5530", "Servicio de estancia por horas"), ("5590", "Otros tipos de alojamiento n.c.p."),
            ("5611", "Expendio a la mesa de comidas preparadas"), ("5612", "Expendio por autoservicio de comidas")]]
    assert validar(diez, ciiu, nombra_ciiu=False).valida


def test_detalle_cuenta_todos_los_problemas(ciiu):
    t = validar(ALOJ + [fc("2204", "Venta de maderas", ["7"]), fc("2205", "Venta de alimentos", ["5"])], ciiu, True)
    assert t.detalle.count("codigo_no_ciiu") == 2


def _pdf_tabla(tmp_path, paginas: list[list[tuple]], encabezado_en=(0,)) -> Path:
    doc = pymupdf.open()
    doc.new_page(width=612, height=1008).insert_text((60, 100), "ARTÍCULO 1. Generalidades.", fontsize=9)
    for n, filas in enumerate(paginas):
        pg = doc.new_page(width=612, height=1008)
        y = 80
        if n in encabezado_en:
            pg.insert_text((60, y), "CÓDIGO CIIU", fontsize=9)
            pg.insert_text((480, y), "TARIFA X MIL", fontsize=9)
            y += 24
        for cod, desc, tar in filas:
            pg.insert_text((60, y), cod, fontsize=9)
            pg.insert_text((130, y), desc, fontsize=9)
            pg.insert_text((480, y), tar, fontsize=9)
            y += 22
    ruta = tmp_path / "tabla.pdf"
    doc.save(ruta)
    return ruta


def test_leer_tabla_une_pagina_siguiente(tmp_path, ciiu):
    pdf = _pdf_tabla(tmp_path, [
        [("5511", "Alojamiento en hoteles", "8"), ("5530", "Servicio de estancia por horas", "9"),
         ("5611", "Expendio a la mesa de comidas preparadas", "6")],
        [("9602", "Peluquería y otros tratamientos de belleza", "10"), ("9603", "Pompas fúnebres", "10"),
         ("9609", "Otras actividades de servicios personales", "12")],
    ])
    t = leer_tabla(pdf, [2], ciiu)
    assert t.valida and t.paginas == [2, 3]
    assert t.por_seccion["S"] == (Decimal("10"), Decimal("12")) and t.por_seccion["I"] == (Decimal("6"), Decimal("9"))


def test_leer_tabla_sin_paginas(tmp_path, ciiu):
    pdf = _pdf_tabla(tmp_path, [[("5511", "Alojamiento en hoteles", "8")] * 3])
    assert leer_tabla(pdf, [], ciiu).motivo == "tabla_sin_paginas"


def test_leer_tabla_sin_filas(tmp_path, ciiu):
    pdf = _pdf_tabla(tmp_path, [[("5511", "Alojamiento en hoteles", "8")] * 3])
    assert leer_tabla(pdf, [1], ciiu).motivo == "tabla_no_ciiu"


def test_tarifa_huerfana_bajo_la_tabla_es_fila_sin_codigo(tmp_path):
    # fila genérica sin código al final de la tabla («Demás actividades ... 10»), lejos del último código
    pg = pagina_sintetica(tmp_path, [
        ("5511", ["Alojamiento en hoteles"], "8", 0),
        ("5530", ["Servicio de estancia por horas"], "9", 0),
        ("5611", ["Expendio a la mesa de comidas"], "6", 0),
    ], extra=[(X_DESC, 400, "Demás actividades no clasificadas"), (X_TAR, 400, "10")])
    filas = leer_filas(pg, 1)
    assert [(f.codigo, f.tarifas) for f in filas][-1] == ("", ["10"])


def test_texto_impreso_dos_veces_cuenta_una_vez(tmp_path):
    # negrita simulada: la misma palabra dos veces en el mismo sitio
    textos = [(480, 60, "TARIFA X MIL")]
    for k, (cod, desc) in enumerate([("4711", "Comercio de alimentos"), ("4719", "Comercio no especializado"),
                                     ("4721", "Comercio agrícola")]):
        y = 100 + 30 * k
        textos += [(60, y, cod), (200, y, desc), (480, y, "10"), (480.2, y, "10")]
    assert [f.tarifas for f in leer_filas(_pdf_libre(tmp_path, textos), 1)] == [["10"], ["10"], ["10"]]


def test_descripcion_para_comparar_incluye_palabras_ambiguas(tmp_path):
    # código centrado en celda de tres líneas: «delta» queda entre dos códigos; para comparar con la
    # descripción oficial sí cuenta (la tarifa no)
    textos = [(480, 60, "TARIFA X MIL")]
    for k, (cod, palabras) in enumerate([("9511", ("alfa", "beta", "gama")),
                                         ("9512", ("delta", "epsilon", "zeta")),
                                         ("9521", ("eta", "theta", "iota"))]):
        y0 = 100 + 40 * k
        for j, p in enumerate(palabras):
            textos.append((200, y0 + 12 * j, p))
        textos += [(60, y0 + 12, cod), (480, y0 + 12, "10")]
    f = leer_filas(_pdf_libre(tmp_path, textos), 1)[1]
    assert "delta" in f.descripcion_amplia.split() and "delta" not in f.descripcion.split()


def test_tabla_con_lineas_usa_las_celdas_para_las_filas(tmp_path):
    # como en Vegachí: celdas con bordes, la tarifa arriba de la celda y el código centrado; por
    # distancia la tarifa quedaría más cerca del código anterior
    doc = pymupdf.open()
    pg = doc.new_page(width=612, height=1008)
    filas = [("3311", "Mantenimiento de productos elaborados en metal", "10"),
             ("3312", "Mantenimiento de maquinaria y equipo", "10"),
             ("3313", "Mantenimiento de equipo electrónico y óptico", "12")]
    bordes_y = [60, 90] + [90 + 40 * (k + 1) for k in range(len(filas))]
    for x in (50, 120, 460, 520):
        pg.draw_line((x, bordes_y[0]), (x, bordes_y[-1]))
    for y in bordes_y:
        pg.draw_line((50, y), (520, y))
    pg.insert_text((60, 80), "CIIU", fontsize=9)
    pg.insert_text((470, 80), "X MIL", fontsize=9)
    for k, (cod, desc, tar) in enumerate(filas):
        y0 = bordes_y[k + 1]
        pg.insert_text((60, y0 + 26), cod, fontsize=9)
        pg.insert_text((130, y0 + 26), desc, fontsize=9)
        pg.insert_text((480, y0 + 11), tar, fontsize=9)
    doc.save(tmp_path / "lineas.pdf")
    out = leer_filas(pymupdf.open(tmp_path / "lineas.pdf")[0], 1, "por_mil")
    assert [(f.codigo, f.tarifas) for f in out] == [("3311", ["10"]), ("3312", ["10"]), ("3313", ["12"])]


def test_codigos_internacionales_o_viejos_no_son_ciiu_colombiana(ciiu):
    # la Rev. 4 A.C. divide 7110 en 7111/7112 y 8890 en 8891/8899; 6514 es de la CIIU 3
    assert seccion_de("7110", ciiu) is None and seccion_de("8890", ciiu) is None
    assert seccion_de("6514", ciiu) is None
    assert seccion_de("7111", ciiu) == "M"


def test_descripcion_coincide_por_raiz(ciiu):
    assert validar(ALOJ + [fc("7820", "Actividades de agencias de empleo temporal", ["10"])], ciiu, True).valida


def test_descripcion_oficial_solo_generica_se_compara_entera(ciiu):
    assert validar(ALOJ + [fc("4669", "Comercio al por mayor de otros productos n.c.p.", ["7"])], ciiu, True).valida
    assert validar(ALOJ + [fc("4669", "Comercio al por mayor", ["7"])], ciiu, True).motivo == "descripcion_no_coincide"


def test_tabla_con_columna_de_grupo_y_columna_de_clase(tmp_path):
    # grupo (3 cifras) en una columna y clase (4 cifras) en otra, con más grupos que clases: la
    # fila es la clase
    textos = [(480, 60, "TARIFA X MIL"),
              (40, 100, "072"), (130, 100, "Extracción de minerales metalíferos no ferrosos"),
              (80, 120, "0721"), (130, 120, "Extracción de minerales de uranio y de torio"), (480, 120, "7"),
              (40, 140, "081"), (130, 140, "Extracción de piedra, arena, arcillas"),
              (80, 160, "0811"), (130, 160, "Extracción de piedra, arena, arcillas comunes"), (480, 160, "7"),
              (40, 180, "089"), (130, 180, "Extracción de otros minerales no metálicos"),
              (80, 200, "0899"), (130, 200, "Extracción de otros minerales no metálicos n.c.p."), (480, 200, "8"),
              (40, 220, "099"), (130, 220, "Actividades de apoyo para otras actividades de explotación")]
    out = leer_filas(_pdf_libre(tmp_path, textos), 1)
    assert [(f.codigo, f.tarifas) for f in out] == [("0721", ["7"]), ("0811", ["7"]), ("0899", ["8"])]


def test_numero_mayor_que_cien_no_es_tarifa(tmp_path):
    pg = pagina_sintetica(tmp_path, [
        ("4711", ["Comercio al por menor de alimentos"], "7", 0),
        ("4719", ["Comercio no especializado"], "8", 0),
        ("4721", ["Comercio de productos agrícolas"], "8", 0),
    ], extra=[(X_TAR, 104 + 12 * 1, "2018")])
    assert leer_filas(pg, 1)[0].tarifas == ["7"]


def test_tabla_division_grupo_clase_ancla_en_la_columna_que_cubre_todas_las_tarifas(tmp_path):
    # el grupo se repite en cada fila; a dos filas les falta la clase: anclar en la clase dejaría
    # tarifas huérfanas, anclar en el grupo no
    textos = [(480, 60, "TARIFA POR MIL")]
    filas = [("951", "9511", "Mantenimiento y reparación de computadoras", "9.0"),
             ("951", "9512", "Mantenimiento y reparación de equipos de comunicación", "7.0"),
             ("952", "9521", "Mantenimiento y reparación de aparatos electrónicos", "7.0"),
             ("960", None, "Lavado y limpieza de productos textiles", "9.0"),
             ("960", None, "Peluquería y otros tratamientos de belleza", "7.0")]
    for k, (g, c, d, t) in enumerate(filas):
        y = 100 + 20 * k
        textos += [(40, y, g), (130, y, d), (480, y, t)] + ([(80, y, c)] if c else [])
    out = leer_filas(_pdf_libre(tmp_path, textos), 1)
    assert [(f.codigo, f.tarifas) for f in out] == [("951", ["9.0"]), ("951", ["7.0"]), ("952", ["7.0"]),
                                                    ("960", ["9.0"]), ("960", ["7.0"])]


def test_grupo_repetido_con_otra_descripcion_no_es_duplicado(ciiu):
    t = validar(ALOJ + [fc("951", "Mantenimiento y reparación de computadoras", ["9"]),
                        fc("951", "Mantenimiento y reparación de equipos de comunicación", ["7"])], ciiu, True)
    assert t.valida and t.por_seccion["S"] == (Decimal("7"), Decimal("9"))


def test_fila_de_grupo_se_compara_con_sus_clases(ciiu):
    # grupo 960 «Otras actividades de servicios personales»; la fila describe la clase 9601
    assert validar(ALOJ + [fc("960", "Lavado y limpieza de productos textiles", ["9"])], ciiu, True).valida


def test_eleccion_de_columna_cuenta_las_tarifas_huerfanas(tmp_path):
    # anclar en clases deja dos huérfanas (filas 960 sin clase); anclar en grupos, ninguna. Las dos
    # opciones tienen todas sus filas con una tarifa: decide la cuenta de huérfanas
    textos = [(480, 60, "TARIFA POR MIL")]
    filas = [("951", "9511", "Mantenimiento de computadoras", "9.0"), ("951", "9512", "Mantenimiento de equipos", "7.0"),
             ("952", "9521", "Mantenimiento de aparatos", "7.0"), ("952", "9522", "Reparación de aparatos", "7.0"),
             ("960", None, "Lavado y limpieza de productos textiles", "9.0"),
             ("960", None, "Peluquería y otros tratamientos de belleza", "7.0")]
    for k, (g, c, d, t) in enumerate(filas):
        y = 100 + 20 * k
        textos += [(40, y, g), (130, y, d), (480, y, t)] + ([(80, y, c)] if c else [])
    out = leer_filas(_pdf_libre(tmp_path, textos), 1)
    assert all(f.codigo for f in out) and len(out) == 6


def test_millaje_es_por_mil(tmp_path):
    pg = pagina_sintetica(tmp_path, [
        ("4711", ["Comercio al por menor de alimentos"], "7", 0),
        ("4719", ["Comercio no especializado"], "8", 0),
        ("4721", ["Comercio de productos agrícolas"], "8", 0),
    ], encabezado="TARIFA MILLAJE")
    assert {f.unidad for f in leer_filas(pg, 1)} == {"por_mil"}


def test_leer_tabla_solo_usa_paginas_digitales(tmp_path, ciiu):
    pdf = _pdf_tabla(tmp_path, [
        [("5511", "Alojamiento en hoteles", "8"), ("5530", "Servicio de estancia por horas", "9"),
         ("5611", "Expendio a la mesa de comidas preparadas", "6")],
        [("9602", "Peluquería y otros tratamientos de belleza", "10"), ("9603", "Pompas fúnebres", "10"),
         ("9609", "Otras actividades de servicios personales", "12")],
    ])
    # la tabla podría seguir en la página 3, que no es digital: no se ven sus filas
    t = leer_tabla(pdf, [2], ciiu, digitales={1, 2})
    assert (t.valida, t.motivo, t.por_seccion) == (False, "tabla_no_digital", {})
    assert leer_tabla(pdf, [3], ciiu, digitales={1, 2}).motivo == "tabla_no_digital"
    assert leer_tabla(pdf, [2], ciiu, digitales={1, 2, 3}).valida


def test_banda_mas_estrecha_y_sin_bandas_gigantes():
    from motor.tarifas_ciiu import _banda_de, _limpiar_bandas
    bandas = _limpiar_bandas([(119, 129), (129, 134), (134, 683), (154, 189), (189, 224), (224, 259)])
    assert (134, 683) not in bandas
    assert _banda_de(bandas, 160) == (154, 189)
    assert _banda_de([(100, 300), (150, 180)], 160) == (150, 180)
    assert _banda_de(bandas, 140) is None


def test_codigo_sin_cero_inicial_se_lee_por_su_descripcion(ciiu):
    t = validar(ALOJ + [fc("620", "Extracción de gas natural", ["6"]),
                        fc("510", "Extracción de hulla (carbón de piedra)", ["6"])], ciiu, True)
    assert t.motivo is None and t.por_seccion["B"] == (Decimal("6"), Decimal("6"))
    # el mismo número con la descripción del grupo 620 (informática) es la sección J
    t = validar(ALOJ + [fc("620", "Desarrollo de sistemas informáticos", ["10"])], ciiu, True)
    assert t.por_seccion["J"] == (Decimal("10"), Decimal("10"))


def test_tarifa_no_aplica_se_lee_y_no_es_duda(tmp_path, ciiu):
    pg = pagina_sintetica(tmp_path, [
        ("0141", ["Cría de ganado bovino y bufalino"], "N/A", 0),
        ("0149A", ["Cría y reproducción de animales domésticos"], "10", 0),
        ("0145", ["Cría de aves de corral"], "N/A", 0),
        ("5511", ["Alojamiento en hoteles"], "8", 0),
    ])
    filas = leer_filas(pg, 1)
    assert [f.tarifas for f in filas] == [["N/A"], ["10"], ["N/A"], ["8"]]
    t = validar(filas, ciiu, True)
    assert t.motivo is None and t.por_seccion["A"] == (Decimal("10"), Decimal("10"))


def test_hija_con_sufijo_hereda_la_clase_de_su_madre(ciiu):
    filas = ALOJ + [fc("4631", "Comercio al por mayor de productos alimenticios", [], None),
                    fc("4631A", "Distribución de productos lácteos", ["2"]),
                    fc("4631B", "Los demás", ["5"])]
    t = validar(filas, ciiu, True)
    assert t.motivo is None and t.por_seccion["G"] == (Decimal("2"), Decimal("5"))
    # sin la madre en la tabla, la hija se compara con la descripción oficial
    t = validar(ALOJ + [fc("4631A", "Distribución de productos lácteos", ["2"])], ciiu, True)
    assert t.motivo == "descripcion_no_coincide"


def test_tarifa_cero_vuelve_insegura_su_seccion(ciiu):
    # «0 por mil» para sindicatos: si cuenta como mínimo no lo decide aún criterios-oro
    t = validar(ALOJ + COM + [fc("9420", "Actividades de sindicatos de empleados", ["0"]),
                              fc("9602", "Peluquería y otros tratamientos de belleza", ["5"])], ciiu, True)
    assert t.inseguras == {"S"} and "S" not in t.por_seccion and t.motivo == "tarifa_cero"
    assert t.por_seccion["G"] == (Decimal("5"), Decimal("10"))


def test_columna_de_agrupacion_repetida_no_es_la_de_codigos(tmp_path):
    # Mutatá: CÓDIGO | DESCRIPCIÓN | AGRUPACIÓN | TARIFA, con bordes; las filas de título («Pesca»)
    # no tienen código pero sí agrupación y tarifa. La columna de agrupación («105» en casi todas
    # las filas) arma filas sin dudas, pero un código que se repite en casi toda la tabla no es un
    # código de actividad.
    doc = pymupdf.open()
    pg = doc.new_page(width=612, height=1008)
    filas = [("210", "Silvicultura", "105", "7"), ("", "Pesca", "105", "7"),
             ("311", "Pesca marítima", "105", "7"), ("312", "Pesca de agua dulce", "105", "7"),
             ("", "Acuicultura", "105", "7"), ("321", "Acuicultura marítima", "104", "5"),
             ("322", "Acuicultura de agua dulce", "104", "5")]
    bordes_y = [60, 90] + [90 + 24 * (k + 1) for k in range(len(filas))]
    for x in (50, 120, 400, 460, 520):
        pg.draw_line((x, bordes_y[0]), (x, bordes_y[-1]))
    for y in bordes_y:
        pg.draw_line((50, y), (520, y))
    pg.insert_text((470, 80), "X MIL", fontsize=9)
    for k, (cod, desc, grupo, tar) in enumerate(filas):
        y0 = bordes_y[k + 1] + 16
        if cod:
            pg.insert_text((60, y0), cod, fontsize=9)
        pg.insert_text((130, y0), desc, fontsize=9)
        pg.insert_text((410, y0), grupo, fontsize=9)
        pg.insert_text((480, y0), tar, fontsize=9)
    doc.save(tmp_path / "grupo.pdf")
    out = leer_filas(pymupdf.open(tmp_path / "grupo.pdf")[0], 1, "por_mil")
    con_codigo = [(f.codigo, f.tarifas) for f in out if f.codigo]
    assert con_codigo == [("210", ["7"]), ("311", ["7"]), ("312", ["7"]), ("321", ["5"]),
                          ("322", ["5"])]
    assert [f.agrupacion for f in out if f.codigo] == [("105",), ("105",), ("105",), ("104",), ("104",)]


def test_columna_repetida_sin_otra_columna_de_codigos_se_queda(tmp_path):
    # Guateque: los códigos son grupos de tarifa («202» en varias filas) y no hay otra columna de
    # códigos; la tabla se sigue leyendo como antes (las filas quedan amarillas por código repetido)
    textos = [(480, 60, "TARIFA X MIL")]
    for k, (cod, desc, tar) in enumerate([("201", "Expendio de carnes", "7"), ("202", "Venta de maderas", "6"),
                                          ("202", "Venta de insumos agrícolas", "7"),
                                          ("202", "Ventas en supermercados", "7"),
                                          ("202", "Venta de textos escolares", "6"),
                                          ("202", "Venta de misceláneas", "7"),
                                          ("203", "Venta de drogas", "7")]):
        y = 100 + 24 * k
        textos += [(60, y, cod), (130, y, desc), (480, y, tar)]
    filas = leer_filas(_pdf_libre(tmp_path, textos), 1)
    assert [f.codigo for f in filas] == ["201", "202", "202", "202", "202", "202", "203"]
    assert all(f.agrupacion == () for f in filas)


def _filas_cinco(tmp_path, extra=()):
    # San Antonio, El Santuario: códigos CIIU de 5 cifras («18201») entre los de 4, en la misma columna
    textos = [(480, 60, "TARIFA X MIL")] + list(extra)
    for k, (cod, desc, tar) in enumerate([("1810", "Fabricación de prendas de vestir", "5"),
                                          ("18201", "Fabricación de prendas de piel", "6"),
                                          ("17501", "Fabricación de tejidos de punto", "7"),
                                          ("1921", "Fabricación de calzado de cuero", "8")]):
        y = 100 + 24 * k
        textos += [(60, y, cod), (130, y, desc), (480, y, tar)]
    return _pdf_libre(tmp_path, textos)


def test_codigo_de_cinco_cifras_en_la_columna_de_codigos(tmp_path):
    filas = leer_filas(_filas_cinco(tmp_path), 1, cinco_cifras=True)
    assert [(f.codigo, f.tarifas) for f in filas] == [
        ("1810", ["5"]), ("18201", ["6"]), ("17501", ["7"]), ("1921", ["8"])]
    assert filas[1].descripcion == "Fabricación de prendas de piel"


def test_codigo_de_cinco_cifras_solo_si_se_pide(tmp_path):
    # el paso 3 (rango por sección) no cambia: sin la opción, el de 5 cifras no es código
    filas = leer_filas(_filas_cinco(tmp_path), 1)
    assert "18201" not in [f.codigo for f in filas]


def test_numero_de_cinco_cifras_fuera_de_la_columna_no_es_codigo(tmp_path):
    # un valor en pesos o un número de ley en otra columna no se vuelve código
    filas = leer_filas(_filas_cinco(tmp_path, [(300, 100, "50000"), (130, 112, "18201")]), 1,
                       cinco_cifras=True)
    assert [f.codigo for f in filas] == ["1810", "18201", "17501", "1921"]
