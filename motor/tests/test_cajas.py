from pathlib import Path

import pymupdf

from motor import verde_verificado as vv
from motor.catalogo import Campo
from motor.cajas import (
    caja_cita,
    caja_fila_tarifa,
    explicar_motivo,
    mencion_sospechosa,
)


def test_caja_cita_encuentra_texto_con_tildes_y_salto_de_linea():
    doc = pymupdf.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((72, 100), "ARTÍCULO 12. SUJETOS PASIVOS DEL IMPUESTO.", fontsize=11)
    page.insert_text(
        (72, 120),
        "Son sujetos pasivos del impuesto de industria y comercio las personas",
        fontsize=11,
    )
    page.insert_text(
        (72, 136),
        "naturales, jurídicas y sociedades de hecho en la jurisdicción.",
        fontsize=11,
    )

    cita = (
        "Son sujetos pasivos del impuesto de industria y comercio las personas\n"
        "naturales, jurídicas y sociedades de hecho"
    )
    caja = caja_cita(page, cita)
    assert caja is not None
    assert caja.w > 0 and caja.h > 0
    assert caja.x >= page.rect.x0 and caja.y >= page.rect.y0
    assert caja.x + caja.w <= page.rect.x1 + 1
    assert caja.y + caja.h <= page.rect.y1 + 1
    assert caja.h >= 16  # abarca al menos las dos líneas


def test_caja_cita_en_pagina_rotada():
    doc = pymupdf.open()
    page = doc.new_page(width=612, height=792)
    texto = "Artículo 5. El municipio es el sujeto activo del impuesto."
    page.insert_text((60, 80), texto, fontsize=12)

    # Rectángulo sin rotar antes de rotar la página
    palabras_sin_rotar = page.get_text("words")
    rect_sin_rotar = pymupdf.Rect(palabras_sin_rotar[0][:4])
    for w in palabras_sin_rotar[1:]:
        rect_sin_rotar |= pymupdf.Rect(w[:4])

    page.set_rotation(90)
    caja = caja_cita(page, texto)
    assert caja is not None
    assert caja.w > 0 and caja.h > 0

    # Debe estar dentro de page.rect rotado (792 x 612)
    assert caja.x >= page.rect.x0 - 0.5
    assert caja.y >= page.rect.y0 - 0.5
    assert caja.x + caja.w <= page.rect.x1 + 0.5
    assert caja.y + caja.h <= page.rect.y1 + 0.5

    # Y coincidir con rotation_matrix, distinto del Rect sin rotar
    esperado = rect_sin_rotar * page.rotation_matrix
    assert abs(caja.x - round(esperado.x0, 2)) <= 0.02
    assert abs(caja.y - round(esperado.y0, 2)) <= 0.02
    assert abs(caja.w - round(esperado.width, 2)) <= 0.02
    assert abs(caja.h - round(esperado.height, 2)) <= 0.02
    assert (caja.x, caja.y) != (round(rect_sin_rotar.x0, 2), round(rect_sin_rotar.y0, 2))


def test_caja_fila_tarifa_ubica_fila_por_codigo_y_tarifa():
    doc = pymupdf.open()
    page = doc.new_page(width=612, height=792)
    filas = [
        ("1011", "Elaboración de carne", "5", 120),
        ("1020", "Pescados", "7", 142),
        ("1030", "Frutas", "6", 164),
    ]
    for cod, act, tar, y in filas:
        page.insert_text((60, y), cod, fontsize=10)
        page.insert_text((130, y), act, fontsize=10)
        page.insert_text((480, y), tar, fontsize=10)

    c1 = caja_fila_tarifa(page, "1011", "Elaboración de carne", "5")
    c2 = caja_fila_tarifa(page, "1020", "Pescados", "7")
    c3 = caja_fila_tarifa(page, "1030", "Frutas", "6")
    assert c1 is not None and c2 is not None and c3 is not None
    assert c1.y < c2.y < c3.y
    assert c1.w > 300  # cubre desde el código hasta la tarifa


def test_mencion_sospechosa_extrae_folio_extracto_y_caja():
    doc = pymupdf.open()
    p1 = doc.new_page(width=612, height=792)
    p1.insert_text((60, 80), "ACUERDO MUNICIPAL 010 DE 2024.", fontsize=11)
    p1.insert_text((60, 100), "IMPUESTO DE INDUSTRIA Y COMERCIO.", fontsize=11)

    p2 = doc.new_page(width=612, height=792)
    p2.insert_text((60, 80), "ARTÍCULO 15. SUJETOS PASIVOS.", fontsize=11)
    p2.insert_text(
        (60, 100),
        "También son contribuyentes del impuesto de industria y comercio los",
        fontsize=11,
    )
    p2.insert_text(
        (60, 116),
        "patrimonios autónomos constituidos en fideicomiso mercantil en el municipio.",
        fontsize=11,
    )

    paginas = {1: doc[0].get_text(), 2: doc[1].get_text()}
    doc_vv = vv.documento(paginas)
    campo = Campo(
        key="elementos_del_tributo.sujeto_pasivos.fiducias",
        nombre="Fiducias",
        columna="W",
        tipo="si_no",
        criterio="Si incluye fiducias o fideicomisos.",
    )
    mencion = mencion_sospechosa(doc_vv, campo, "Elementos del tributo", doc)
    assert mencion is not None
    assert mencion.folio == 2
    assert "fideicomiso" in mencion.extracto.lower()
    assert mencion.caja is not None
    assert mencion.caja.w > 0 and mencion.caja.h > 0


def test_explicar_motivo_traduce_codigos_conocidos_y_compuestos():
    m_doc = explicar_motivo("concepto_en_documento:18")
    assert "18" in m_doc
    assert "_" not in m_doc
    assert m_doc == "El término aparece en el folio 18; revisar si aplica."

    m_trib = explicar_motivo("otro_tributo:predial")
    assert "predial" in m_trib
    assert "_" not in m_trib
    assert m_trib == "La cita pertenece a otro tributo (predial)."

    for codigo in ("fila_sin_unidad", "sin_soporte", "tarifa_sin_recalculo"):
        res = explicar_motivo(codigo)
        assert res
        assert "_" not in res

    compuesto = explicar_motivo("sin_soporte;numero_sin_medir")
    assert " · " in compuesto
    assert "_" not in compuesto
    assert explicar_motivo("") == ""


def test_caja_cita_fuzzy_ventana_y_guion_fin_linea():
    doc = pymupdf.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((60, 80), "El impuesto de industria y comercio del muni-", fontsize=11)
    page.insert_text((60, 96), "cipio 1 grava las actividades comerciales locales.", fontsize=11)

    assert caja_cita(page, "") is None
    assert caja_cita(page, "   ---   ") is None
    assert caja_cita(page, "texto completamente inexistente en esta pagina") is None

    # Token extra "1" entre "municipio" y "grava" activa la ventana >= 0.80 y une el guion
    cita = "El impuesto de industria y comercio del municipio grava las actividades comerciales locales."
    caja = caja_cita(page, cita)
    assert caja is not None
    assert caja.w > 0 and caja.h >= 16


def test_caja_fila_tarifa_varias_ocurrencias_y_multilinea():
    doc = pymupdf.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((60, 70), "Nota: revisar código 1011 del anexo anterior.", fontsize=10)
    page.insert_text((60, 140), "1011", fontsize=10)
    page.insert_text((130, 140), "Elaboración de productos", fontsize=10)
    page.insert_text((130, 154), "cárnicos y embutidos", fontsize=10)
    page.insert_text((480, 140), "5", fontsize=10)
    page.insert_text((60, 180), "1020", fontsize=10)
    page.insert_text((130, 180), "Pescados frescos", fontsize=10)
    page.insert_text((480, 180), "7", fontsize=10)

    caja = caja_fila_tarifa(page, "1011", "Elaboración de productos cárnicos y embutidos", "5")
    assert caja is not None
    assert caja.y > 120  # eligió la fila de la tabla, no la nota superior (y=70)
    assert caja.h >= 18  # incluye ambas líneas de la descripción

    sin_cod = caja_fila_tarifa(page, "", "Pescados frescos", "7")
    assert sin_cod is not None and sin_cod.y > 160

