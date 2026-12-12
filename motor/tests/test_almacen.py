import csv
import hashlib
import io

import openpyxl

from motor import config
from motor.almacen import Almacen, exportar_csv, exportar_excel
from motor.esquemas_app import (
    CampoFicha,
    ConfirmacionUnidad,
    DecisionCampo,
    DecisionTarifa,
    DiagnosticoPdf,
    FilaTarifa,
    PaginaInfo,
    ResultadoFicha,
    RevisionGuardada,
    TablaTarifasResumen,
)


def _diagnostico_demo() -> DiagnosticoPdf:
    return DiagnosticoPdf(
        estado="apto",
        paginas_total=4,
        digital=4,
        capa_ocr=0,
        texto_corrupto=0,
        escaneada=0,
        vacia=0,
        menciones_ica=8,
        parece_ica=True,
    )


def _resultado_demo(doc_id: str, sha256: str, archivo: str, creado_en: str) -> ResultadoFicha:
    return ResultadoFicha(
        id=doc_id,
        sha256=sha256,
        archivo=archivo,
        creado_en=creado_en,
        diagnostico=_diagnostico_demo(),
        paginas=[PaginaInfo(n=1, tipo="digital", chars=900)],
        campos=[
            CampoFicha(
                key="elementos_del_tributo.sujeto_activo.presencia_ausencia",
                hoja="Elementos del tributo",
                bloque_key="elementos_del_tributo.sujeto_activo",
                bloque_nombre="Sujeto activo",
                nombre="Presencia",
                tipo="si_no",
                criterio="Menciona sujeto activo.",
                valor="si",
                semaforo="verde",
                articulo="Art. 5",
                folio=1,
                cita="El municipio es el sujeto activo del ICA.",
            ),
            CampoFicha(
                key="elementos_del_tributo.base_gravable.ingresos_netos",
                hoja="Elementos del tributo",
                bloque_key="elementos_del_tributo.base_gravable",
                bloque_nombre="Base gravable",
                nombre="Ingresos netos",
                tipo="si_no",
                criterio="Grava ingresos netos.",
                valor="no",
                semaforo="amarillo",
                motivo_codigo="concepto_en_documento:2",
                motivo_texto="El término aparece en el folio 2; revisar si aplica.",
                articulo="Art. 7",
                folio=2,
                cita="Texto preliminar del modelo.",
            ),
            CampoFicha(
                key="elementos_del_tributo.sujeto_pasivo.fiducias",
                hoja="Elementos del tributo",
                bloque_key="elementos_del_tributo.sujeto_pasivo",
                bloque_nombre="Sujeto pasivo",
                nombre="Fiducias",
                tipo="si_no",
                criterio="Incluye fiducias.",
                valor="no",
                semaforo="amarillo",
                motivo_codigo="sin_soporte",
                motivo_texto="Falta soporte.",
                articulo="Art. 8",
                folio=2,
                cita="Los contribuyentes declararán.",
            ),
            CampoFicha(
                key="elementos_del_tributo.anticipo.aplica",
                hoja="Elementos del tributo",
                bloque_key="elementos_del_tributo.anticipo",
                bloque_nombre="Anticipo",
                nombre="Aplica anticipo",
                tipo="si_no",
                criterio="Establece anticipo.",
                valor="si",
                semaforo="amarillo",
                motivo_codigo="si_requiere_criterio",
                motivo_texto="Revisar criterio.",
                articulo="Art. 15",
                folio=3,
                cita="Se podrá cobrar anticipo.",
            ),
            CampoFicha(
                key="actividades_no_sujetas.primarias.agricultura",
                hoja="Actividades No Sujetas",
                bloque_key="actividades_no_sujetas.primarias",
                bloque_nombre="Actividades primarias",
                nombre="Agricultura",
                tipo="si_no",
                criterio="Excluye agricultura.",
                valor=None,
                semaforo="sin_extraccion",
                motivo_codigo="sin_valor",
                motivo_texto="El modelo no extrajo un valor para este campo.",
            ),
        ],
        tabla_tarifas=TablaTarifasResumen(
            paginas=[4],
            filas=[
                FilaTarifa(
                    id="f4-0",
                    folio=4,
                    codigo="1011",
                    actividad="Elaboración de carne",
                    tarifa_por_mil="5",
                    semaforo="verde",
                ),
                FilaTarifa(
                    id="f4-1",
                    folio=4,
                    codigo="1020",
                    actividad="Pescados frescos",
                    tarifa_por_mil="7",
                    semaforo="amarillo",
                    motivo_codigo="fila_sin_unidad",
                    motivo_texto="La tabla no especifica la unidad de la tarifa.",
                ),
                FilaTarifa(
                    id="f4-2",
                    folio=4,
                    codigo="1030",
                    actividad="Frutas procesadas",
                    tarifa_por_mil="6",
                    semaforo="amarillo",
                    motivo_codigo="fila_sin_unidad",
                    motivo_texto="La tabla no especifica la unidad de la tarifa.",
                ),
                FilaTarifa(
                    id="f4-3",
                    folio=4,
                    codigo="1040",
                    actividad="Aceites vegetales",
                    tarifa_por_mil="",
                    semaforo="amarillo",
                    motivo_codigo="fila_sin_tarifa",
                    motivo_texto="No se pudo leer la tarifa de esta fila.",
                ),
                FilaTarifa(
                    id="f4-4",
                    folio=4,
                    codigo="9999",
                    actividad="Línea pie de página",
                    tarifa_por_mil="1",
                    semaforo="amarillo",
                    motivo_codigo="fila_sin_codigo",
                    motivo_texto="Sin código.",
                ),
                FilaTarifa(
                    id="f4-5",
                    folio=4,
                    codigo="4711",
                    actividad="Comercio al por menor",
                    tarifa_por_mil="8",
                    semaforo="amarillo",
                    motivo_codigo="fila_codigo_repetido",
                    motivo_texto="Código repetido.",
                ),
            ],
            filas_sin_unidad=2,
            folio_encabezado=4,
        ),
    )


def _revision_demo() -> RevisionGuardada:
    return RevisionGuardada(
        campos={
            "elementos_del_tributo.base_gravable.ingresos_netos": DecisionCampo(
                estado="corregido",
                valor="si",
                folio=2,
                cita="La base gravable serán los ingresos netos del periodo.",
                motivo="Corregido según artículo 7",
                fecha="2026-12-12T10:10:00Z",
            ),
            "elementos_del_tributo.sujeto_pasivo.fiducias": DecisionCampo(
                estado="no_encontrado",
                motivo="No aparece en el articulado",
                fecha="2026-12-12T10:11:00Z",
            ),
            "elementos_del_tributo.anticipo.aplica": DecisionCampo(
                estado="confirmado",
                valor="si",
                motivo="Confirmado por revisor",
                fecha="2026-12-12T10:12:00Z",
            ),
        },
        tarifas={
            "f4-2": DecisionTarifa(
                estado="corregido",
                tarifa_por_mil="6.5",
                actividad="Frutas y legumbres procesadas",
                nota="Ajuste decimal",
                fecha="2026-12-12T10:13:00Z",
            ),
            "f4-4": DecisionTarifa(
                estado="descartada",
                nota="No es actividad económica",
                fecha="2026-12-12T10:14:00Z",
            ),
            "f4-5": DecisionTarifa(
                estado="confirmado",
                nota="Tarifa válida para comercio general",
                fecha="2026-12-12T10:15:00Z",
            ),
        },
        unidad_tarifas=ConfirmacionUnidad(
            confirmada=True,
            folio_encabezado=4,
            fecha="2026-12-12T10:16:00Z",
        ),
    )


def test_guardar_y_leer_resultado_y_revision_atomica(tmp_path):
    almacen = Almacen(tmp_path)
    pdf_bytes = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"
    sha_esp = hashlib.sha256(pdf_bytes).hexdigest()

    doc_id, sha256, ruta_pdf, ya_existia = almacen.guardar_pdf(pdf_bytes, "ruta/falsa/acuerdo_1.pdf")
    assert doc_id == sha_esp[:12]
    assert sha256 == sha_esp
    assert ya_existia is False
    assert ruta_pdf.exists()
    assert ruta_pdf.read_bytes() == pdf_bytes
    assert almacen.ruta_pdf(doc_id) == ruta_pdf

    meta = almacen.leer_meta(doc_id)
    assert meta is not None
    assert meta["id"] == doc_id
    assert meta["sha256"] == sha_esp
    assert meta["archivo"] == "acuerdo_1.pdf"
    assert "creado_en" in meta

    # Segundo guardado del mismo PDF no duplica ni pisa
    doc_id2, sha2, ruta2, ya_existia2 = almacen.guardar_pdf(pdf_bytes, "otro_nombre.pdf")
    assert (doc_id2, sha2, ruta2, ya_existia2) == (doc_id, sha_esp, ruta_pdf, True)
    assert almacen.leer_meta(doc_id)["archivo"] == "acuerdo_1.pdf"

    assert almacen.leer_resultado(doc_id) is None
    assert almacen.leer_revision(doc_id) == RevisionGuardada()

    res = _resultado_demo(doc_id, sha256, "acuerdo_1.pdf", "2026-12-12T08:00:00Z")
    almacen.guardar_resultado(doc_id, res)
    assert almacen.leer_resultado(doc_id) == res

    json_original = (tmp_path / doc_id / "resultado.json").read_bytes()
    rev = _revision_demo()
    almacen.guardar_revision(doc_id, rev)
    assert almacen.leer_revision(doc_id) == rev

    # Ni original.pdf ni resultado.json se sobreescriben con decisiones humanas
    assert ruta_pdf.read_bytes() == pdf_bytes
    assert (tmp_path / doc_id / "resultado.json").read_bytes() == json_original
    assert not list((tmp_path / doc_id).glob("*.tmp"))

    # Segundo documento más reciente para verificar ordenamiento y conteos en listar()
    pdf_bytes2 = b"%PDF-1.4\n% segundo documento\n%%EOF\n"
    doc_b, sha_b, _, _ = almacen.guardar_pdf(pdf_bytes2, "acuerdo_2.pdf")
    meta_b = almacen.leer_meta(doc_b)
    assert meta_b is not None
    res_b = _resultado_demo(doc_b, sha_b, "acuerdo_2.pdf", "2026-12-12T12:00:00Z")
    almacen.guardar_resultado(doc_b, res_b)

    listado = almacen.listar()
    assert [d.id for d in listado] == [doc_b, doc_id]
    resumen_a = listado[1]
    assert resumen_a.estado_proceso == "listo"
    assert resumen_a.ficha_total == 5
    assert resumen_a.ficha_verdes == 1
    assert resumen_a.ficha_revisados == 3
    assert resumen_a.tarifas_total == 6
    assert resumen_a.tarifas_verdes == 1
    assert resumen_a.tarifas_sin_unidad == 2
    assert resumen_a.unidad_confirmada is True

    # Protección contra path traversal y eliminación segura
    assert almacen.eliminar("../escape") is False
    assert almacen.eliminar("noexiste1234") is False
    assert almacen.eliminar(doc_id) is True
    assert not (tmp_path / doc_id).exists()
    assert almacen.eliminar(doc_id) is False


def test_exportar_excel_tres_hojas_y_prioridad_humana():
    res = _resultado_demo("abc123def456", "a" * 64, "acuerdo_prueba.pdf", "2026-12-12T09:30:00Z")
    rev = _revision_demo()

    contenido = exportar_excel(res, rev)
    wb = openpyxl.load_workbook(io.BytesIO(contenido))
    assert wb.sheetnames == ["Resumen", "Ficha ICA", "Tabla de tarifas"]

    # Hoja Resumen
    ws_resumen = wb["Resumen"]
    texto_resumen = "\n".join(
        " ".join(str(c) for c in fila if c is not None)
        for fila in ws_resumen.iter_rows(values_only=True)
    )
    assert "acuerdo_prueba.pdf" in texto_resumen
    assert "abc123def456" in texto_resumen
    assert "a" * 64 in texto_resumen
    assert config.VERSION_VERDE in texto_resumen
    assert config.VERSION_TARIFAS in texto_resumen

    # Hoja Ficha ICA
    ws_ficha = wb["Ficha ICA"]
    filas_ficha = list(ws_ficha.iter_rows(values_only=True))
    assert list(filas_ficha[0]) == [
        "hoja",
        "bloque",
        "campo",
        "key",
        "valor_final",
        "origen",
        "semaforo_original",
        "folio",
        "articulo",
        "cita",
        "motivo",
    ]
    por_key = {row[3]: row for row in filas_ficha[1:]}
    assert por_key["elementos_del_tributo.sujeto_activo.presencia_ausencia"][4:6] == ("si", "motor_verde")
    # Corregido: toma valor_final, folio y cita humanos
    fila_corr = por_key["elementos_del_tributo.base_gravable.ingresos_netos"]
    assert fila_corr[4] == "si"
    assert fila_corr[5] == "corregido"
    assert fila_corr[7] == 2
    assert fila_corr[9] == "La base gravable serán los ingresos netos del periodo."
    # No encontrado
    assert por_key["elementos_del_tributo.sujeto_pasivo.fiducias"][5] == "no_encontrado"
    # Confirmado
    assert por_key["elementos_del_tributo.anticipo.aplica"][4:6] == ("si", "confirmado")
    # Pendiente (sin_extraccion)
    assert por_key["actividades_no_sujetas.primarias.agricultura"][5] == "pendiente"

    # Hoja Tabla de tarifas
    ws_tar = wb["Tabla de tarifas"]
    filas_tar = list(ws_tar.iter_rows(values_only=True))
    assert list(filas_tar[0]) == [
        "id",
        "folio",
        "codigo",
        "actividad",
        "tarifa_por_mil",
        "estado_final",
        "semaforo_original",
        "motivo_original",
        "nota",
    ]
    tar_por_id = {row[0]: row for row in filas_tar[1:]}
    assert tar_por_id["f4-0"][5] == "verde"
    assert tar_por_id["f4-1"][5] == "confirmado_unidad"
    assert tar_por_id["f4-2"][3:6] == ("Frutas y legumbres procesadas", "6.5", "corregido")
    assert tar_por_id["f4-3"][5] == "pendiente"  # fila_sin_tarifa NO pasa a confirmado_unidad
    assert tar_por_id["f4-4"][5] == "descartada"
    assert tar_por_id["f4-5"][5] == "confirmado"


def test_exportar_csv_ficha_y_tarifas():
    res = _resultado_demo("abc123def456", "a" * 64, "acuerdo_prueba.pdf", "2026-12-12T09:30:00Z")
    rev = _revision_demo()

    csv_ficha = exportar_csv(res, rev, "ficha")
    assert csv_ficha.startswith("\ufeff")
    reader_f = csv.DictReader(io.StringIO(csv_ficha.lstrip("\ufeff")))
    assert reader_f.fieldnames == [
        "hoja",
        "bloque",
        "campo",
        "key",
        "valor_final",
        "origen",
        "semaforo_original",
        "folio",
        "articulo",
        "cita",
        "motivo",
    ]
    filas_f = {r["key"]: r for r in reader_f}
    assert filas_f["elementos_del_tributo.sujeto_activo.presencia_ausencia"]["origen"] == "motor_verde"
    assert filas_f["elementos_del_tributo.base_gravable.ingresos_netos"]["valor_final"] == "si"
    assert filas_f["elementos_del_tributo.base_gravable.ingresos_netos"]["origen"] == "corregido"
    assert filas_f["elementos_del_tributo.base_gravable.ingresos_netos"]["cita"] == (
        "La base gravable serán los ingresos netos del periodo."
    )
    assert filas_f["elementos_del_tributo.sujeto_pasivo.fiducias"]["origen"] == "no_encontrado"
    assert filas_f["elementos_del_tributo.anticipo.aplica"]["origen"] == "confirmado"
    assert filas_f["actividades_no_sujetas.primarias.agricultura"]["origen"] == "pendiente"

    csv_tar = exportar_csv(res, rev, "tarifas")
    assert csv_tar.startswith("\ufeff")
    reader_t = csv.DictReader(io.StringIO(csv_tar.lstrip("\ufeff")))
    assert reader_t.fieldnames == [
        "id",
        "folio",
        "codigo",
        "actividad",
        "tarifa_por_mil",
        "estado_final",
        "semaforo_original",
        "motivo_original",
        "nota",
    ]
    filas_t = {r["id"]: r for r in reader_t}
    assert filas_t["f4-0"]["estado_final"] == "verde"
    assert filas_t["f4-1"]["estado_final"] == "confirmado_unidad"
    assert filas_t["f4-2"]["estado_final"] == "corregido"
    assert filas_t["f4-2"]["tarifa_por_mil"] == "6.5"
    assert filas_t["f4-3"]["estado_final"] == "pendiente"
    assert filas_t["f4-4"]["estado_final"] == "descartada"
    assert filas_t["f4-5"]["estado_final"] == "confirmado"
