import json
from pathlib import Path

import pymupdf

from motor import config, llm
from motor.esquemas_app import EventoProgreso
from motor.ficha import (
    cargar_ejemplos_produccion,
    diagnosticar_pdf,
    localizar_paginas_tarifas,
    procesar_pdf,
)


def _insertar_pagina_escaneada(doc: pymupdf.Document) -> None:
    page = doc.new_page(width=612, height=792)
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 64, 64), False)
    pix.clear_with(245)
    page.insert_image(page.rect, pixmap=pix)


def _pdf_digital_simple(
    tmp_path: Path,
    nombre: str,
    paginas_lineas: list[list[str | tuple[str, str, str]] | None],
) -> Path:
    doc = pymupdf.open()
    for contenido in paginas_lineas:
        if contenido is None:
            _insertar_pagina_escaneada(doc)
            continue
        page = doc.new_page(width=612, height=792)
        y = 70
        for item in contenido:
            if isinstance(item, str):
                page.insert_text((60, y), item, fontsize=10)
            else:
                cod, act, tar = item
                page.insert_text((60, y), cod, fontsize=10)
                page.insert_text((130, y), act, fontsize=10)
                page.insert_text((480, y), tar, fontsize=10)
            y += 22
    ruta = tmp_path / nombre
    doc.save(ruta)
    return ruta


TEXTO_BASE_NO_ICA = [
    "ACUERDO MUNICIPAL 005 DE 2024 DEL CONCEJO MUNICIPAL.",
    "Por medio del cual se adopta el estatuto de rentas del municipio",
    "de prueba conforme a la ley vigente y sus disposiciones.",
]

TEXTO_ICA_3 = [
    "ACUERDO MUNICIPAL 012 DE 2024 DEL CONCEJO MUNICIPAL.",
    "IMPUESTO DE INDUSTRIA Y COMERCIO DEL MUNICIPIO.",
    "ARTÍCULO 5. SUJETO ACTIVO. El municipio es el sujeto activo del",
    "impuesto de industria y comercio que se cause en su jurisdicción.",
    "El impuesto de industria y comercio grava todas las actividades.",
]


def test_diagnosticar_pdf_apto_parcial_y_requiere_ocr(tmp_path):
    pdf_apto = _pdf_digital_simple(tmp_path, "apto.pdf", [TEXTO_ICA_3])
    diag_apto, pags_apto, textos_apto = diagnosticar_pdf(pdf_apto)
    assert diag_apto.estado == "apto"
    assert diag_apto.digital == 1 and diag_apto.escaneada == 0
    assert diag_apto.menciones_ica >= 3 and diag_apto.parece_ica is True
    assert len(pags_apto) == 1 and pags_apto[0].tipo == "digital"
    assert textos_apto[1] is not None

    pdf_no_ica = _pdf_digital_simple(tmp_path, "no_ica.pdf", [TEXTO_BASE_NO_ICA])
    diag_no_ica, _, _ = diagnosticar_pdf(pdf_no_ica)
    assert diag_no_ica.estado == "apto"
    assert diag_no_ica.menciones_ica < 3 and diag_no_ica.parece_ica is False

    pdf_parcial = _pdf_digital_simple(tmp_path, "parcial.pdf", [TEXTO_ICA_3, None])
    diag_parcial, pags_parcial, textos_parcial = diagnosticar_pdf(pdf_parcial)
    assert diag_parcial.estado == "parcial"
    assert diag_parcial.digital == 1 and diag_parcial.escaneada == 1
    assert [p.tipo for p in pags_parcial] == ["digital", "escaneada"]
    assert textos_parcial[1] is not None and textos_parcial[2] is None

    pdf_ocr = _pdf_digital_simple(tmp_path, "ocr.pdf", [None, None])
    diag_ocr, _, textos_ocr = diagnosticar_pdf(pdf_ocr)
    assert diag_ocr.estado == "requiere_ocr"
    assert diag_ocr.digital == 0 and diag_ocr.escaneada == 2
    assert textos_ocr == {1: None, 2: None}


def test_procesar_pdf_requiere_ocr_no_llama_llm(tmp_path):
    pdf_ocr = _pdf_digital_simple(tmp_path, "escaneado.pdf", [None])

    def falla_si_llama(_req):
        raise AssertionError("No debe invocar el cliente LLM cuando requiere_ocr")

    cliente = llm.Cliente(tmp_path / "cache", transporte=falla_si_llama)
    eventos: list[EventoProgreso] = []
    res = procesar_pdf(
        pdf_ocr,
        archivo="escaneado.pdf",
        doc_id="doc_ocr_1",
        sha256="a" * 64,
        cliente=cliente,
        on_progreso=eventos.append,
    )
    assert res.diagnostico.estado == "requiere_ocr"
    assert res.campos == []
    assert res.bloques_error == []
    assert res.tabla_tarifas.filas == []
    assert res.tabla_tarifas.motivo == "requiere_ocr"
    assert eventos[-1].etapa == "listo"
    assert eventos[-1].estado == "listo"


def test_procesar_sin_clave_ejecuta_tabla_tarifas(tmp_path):
    pdf_path = _pdf_digital_simple(
        tmp_path,
        "sin_clave.pdf",
        [
            TEXTO_ICA_3
            + [
                "ARTÍCULO 40. TARIFAS DEL IMPUESTO DE INDUSTRIA Y COMERCIO.",
                "CÓDIGO ACTIVIDAD TARIFA X MIL",
                ("1011", "Producción de alimentos", "5"),
                ("2010", "Venta de víveres", "7"),
                ("3012", "Cafeterías y restaurantes", "8"),
            ]
        ],
    )
    res = procesar_pdf(
        pdf_path,
        archivo="sin_clave.pdf",
        doc_id="doc_sin_clave",
        sha256="b" * 64,
        cliente=None,
    )
    assert res.diagnostico.estado == "apto"
    assert res.campos == []
    assert len(res.bloques_error) == 15
    assert all("clave API" in err.detalle for err in res.bloques_error)
    assert len(res.tabla_tarifas.filas) == 3
    assert res.tabla_tarifas.filas_sin_unidad == 0
    assert all(f.semaforo == "verde" for f in res.tabla_tarifas.filas)
    assert res.tabla_tarifas.folio_encabezado == 1
    assert all(f.caja is not None for f in res.tabla_tarifas.filas)


def test_procesar_pdf_completo_y_reporta_progreso(tmp_path):
    cita_sa = (
        "El municipio es el sujeto activo del impuesto de industria y comercio "
        "que se cause en su jurisdicción."
    )
    pdf_path = _pdf_digital_simple(
        tmp_path,
        "completo.pdf",
        [
            TEXTO_ICA_3,
            [
                "IMPUESTO DE INDUSTRIA Y COMERCIO",
                "ARTÍCULO 40. TARIFAS.",
                "CÓDIGO ACTIVIDAD TARIFA",
                ("1011", "Elaboración de carne", "5"),
                ("1020", "Pescados frescos", "7"),
                ("1030", "Frutas procesadas", "6"),
            ],
        ],
    )

    def transporte(req):
        prompt = req["messages"][-1]["content"]
        if "elementos_del_tributo.sujeto_activo" in prompt:
            payload = {
                "estado": "ENCONTRADO",
                "articulo": "5",
                "pagina": 1,
                "cita": cita_sa,
                "campos": {
                    "elementos_del_tributo.sujeto_activo.presencia_ausencia": {
                        "valor": "si",
                        "cita": cita_sa,
                        "pagina": "1",
                    }
                },
            }
        else:
            payload = {"estado": "NO_ENCONTRADO"}
        return {
            "texto": json.dumps(payload),
            "finish_reason": "stop",
            "uso": {"entrada": 10, "cache": 0, "salida": 10},
        }

    cliente = llm.Cliente(tmp_path / "cache", transporte=transporte)
    eventos: list[EventoProgreso] = []
    ejemplos = cargar_ejemplos_produccion()
    assert len(ejemplos) >= 15

    res = procesar_pdf(
        pdf_path,
        archivo="completo.pdf",
        doc_id="doc_completo",
        sha256="c" * 64,
        cliente=cliente,
        on_progreso=eventos.append,
        ejemplos_prod=ejemplos,
    )

    etapas_unicas = []
    for ev in eventos:
        if not etapas_unicas or etapas_unicas[-1] != ev.etapa:
            etapas_unicas.append(ev.etapa)
    assert etapas_unicas == ["diagnostico", "bloques", "tarifas", "cajas", "listo"]
    assert eventos[-1].estado == "listo"

    assert res.bloques_error == []
    campo_sa = next(
        c for c in res.campos if c.key == "elementos_del_tributo.sujeto_activo.presencia_ausencia"
    )
    assert campo_sa.valor == "si"
    assert campo_sa.semaforo == "verde"
    assert campo_sa.folio == 1
    assert campo_sa.caja is not None

    # Los demás bloques quedan sin extracción
    otros = [c for c in res.campos if c.bloque_key != "elementos_del_tributo.sujeto_activo"]
    assert len(otros) > 0
    assert all(c.semaforo == "sin_extraccion" for c in otros)

    # Tabla de tarifas sin unidad en encabezado -> filas_sin_unidad = 3, folio_encabezado = 2
    assert res.tabla_tarifas.paginas == [2]
    assert res.tabla_tarifas.folio_encabezado == 2
    assert res.tabla_tarifas.filas_sin_unidad == 3
    assert all(f.motivo_codigo == "fila_sin_unidad" for f in res.tabla_tarifas.filas)
    assert all(f.motivo_texto and "_" not in f.motivo_texto for f in res.tabla_tarifas.filas)
    assert all(f.caja is not None for f in res.tabla_tarifas.filas)


def test_procesar_pdf_fallo_en_un_bloque_no_aborta_el_resto(tmp_path):
    cita_sa = (
        "El municipio es el sujeto activo del impuesto de industria y comercio "
        "que se cause en su jurisdicción."
    )
    pdf_path = _pdf_digital_simple(tmp_path, "parcial_err.pdf", [TEXTO_ICA_3])

    def transporte(req):
        prompt = req["messages"][-1]["content"]
        if "elementos_del_tributo.anticipo" in prompt:
            raise RuntimeError("cuota agotada en prueba")
        if "elementos_del_tributo.sujeto_activo" in prompt:
            payload = {
                "estado": "ENCONTRADO",
                "articulo": "5",
                "pagina": 1,
                "cita": cita_sa,
                "campos": {
                    "elementos_del_tributo.sujeto_activo.presencia_ausencia": {
                        "valor": "si",
                        "cita": cita_sa,
                        "pagina": "1",
                    }
                },
            }
        else:
            payload = {"estado": "NO_ENCONTRADO"}
        return {
            "texto": json.dumps(payload),
            "finish_reason": "stop",
            "uso": {"entrada": 5, "cache": 0, "salida": 5},
        }

    cliente = llm.Cliente(tmp_path / "cache", transporte=transporte)
    res = procesar_pdf(
        pdf_path,
        archivo="parcial_err.pdf",
        doc_id="doc_err",
        sha256="d" * 64,
        cliente=cliente,
    )
    assert len(res.bloques_error) == 1
    assert res.bloques_error[0].bloque_key == "elementos_del_tributo.anticipo"
    assert "cuota agotada" in res.bloques_error[0].detalle
    assert any(
        c.key == "elementos_del_tributo.sujeto_activo.presencia_ausencia" and c.semaforo == "verde"
        for c in res.campos
    )
    assert not any(c.bloque_key == "elementos_del_tributo.anticipo" for c in res.campos)


def test_localizar_paginas_tarifas_filtra_tributo_ajeno_y_usa_respaldo():
    paginas = {
        1: "IMPUESTO PREDIAL UNIFICADO\nARTÍCULO 10. TARIFAS DEL PREDIAL.\n101 Residencial 5.5\n102 Comercial 8.5\n103 Rural 4.0\n104 Industrial 9.0",
        2: "IMPUESTO DE INDUSTRIA Y COMERCIO\nARTÍCULO 30. La tarifa del ICA será fijada aquí.",
    }
    assert localizar_paginas_tarifas(paginas, {1, 2}) == [2]


def test_procesar_pdf_reintento_solo_bloques_y_mencion_sospechosa(tmp_path):
    cita_sp = (
        "Son sujetos pasivos del impuesto de industria y comercio las personas "
        "naturales y los patrimonios autónomos en fideicomiso mercantil."
    )
    pdf_path = _pdf_digital_simple(
        tmp_path,
        "reintento.pdf",
        [
            TEXTO_ICA_3
            + [
                "ARTÍCULO 8. SUJETOS PASIVOS DEL ICA.",
                "Son sujetos pasivos del impuesto de industria y comercio las personas",
                "naturales y los patrimonios autónomos en fideicomiso mercantil.",
            ]
        ],
    )

    falla_anticipo = True

    def transporte(req):
        prompt = req["messages"][-1]["content"]
        if "elementos_del_tributo.anticipo" in prompt:
            if falla_anticipo:
                raise RuntimeError("error temporal")
            payload = {"estado": "NO_ENCONTRADO"}
        elif "elementos_del_tributo.sujeto_pasivos" in prompt:
            payload = {
                "estado": "ENCONTRADO",
                "articulo": "8",
                "pagina": 1,
                "cita": cita_sp,
                "campos": {
                    "elementos_del_tributo.sujeto_pasivos.presencia_ausencia": {
                        "valor": "si",
                        "cita": cita_sp,
                        "pagina": "1",
                    },
                    "elementos_del_tributo.sujeto_pasivos.fiducias": {
                        "valor": "no",
                        "cita": cita_sp,
                        "pagina": "1",
                    },
                },
            }
        else:
            payload = {"estado": "NO_ENCONTRADO"}
        return {
            "texto": json.dumps(payload),
            "finish_reason": "stop",
            "uso": {"entrada": 5, "cache": 0, "salida": 5},
        }

    cliente = llm.Cliente(tmp_path / "cache", transporte=transporte)
    res1 = procesar_pdf(
        pdf_path,
        archivo="reintento.pdf",
        doc_id="doc_re",
        sha256="e" * 64,
        cliente=cliente,
    )
    assert [e.bloque_key for e in res1.bloques_error] == ["elementos_del_tributo.anticipo"]
    fiducias = next(
        c for c in res1.campos if c.key == "elementos_del_tributo.sujeto_pasivos.fiducias"
    )
    assert fiducias.semaforo == "amarillo"
    assert "concepto_en_documento:1" in fiducias.motivo_codigo
    assert fiducias.mencion is not None
    assert fiducias.mencion.folio == 1
    assert "fideicomiso" in fiducias.mencion.extracto.lower()
    assert fiducias.mencion.caja is not None

    # Reintentar solo el bloque fallido preserva sujeto_pasivos y resuelve el error
    falla_anticipo = False
    res2 = procesar_pdf(
        pdf_path,
        archivo="reintento.pdf",
        doc_id="doc_re",
        sha256="e" * 64,
        cliente=cliente,
        solo_bloques={"elementos_del_tributo.anticipo"},
        previo=res1,
    )
    assert res2.bloques_error == []
    assert any(c.bloque_key == "elementos_del_tributo.anticipo" for c in res2.campos)
    fiducias2 = next(
        c for c in res2.campos if c.key == "elementos_del_tributo.sujeto_pasivos.fiducias"
    )
    assert fiducias2.mencion is not None

