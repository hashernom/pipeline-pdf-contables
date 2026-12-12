import csv
import hashlib
import io
import json
import threading

import openpyxl
import pymupdf
from fastapi.testclient import TestClient

from motor import config, llm
from motor.api import crear_app
from motor.esquemas_app import EventoProgreso

TEXTO_ICA = [
    "ACUERDO MUNICIPAL 012 DE 2024 DEL CONCEJO MUNICIPAL.",
    "IMPUESTO DE INDUSTRIA Y COMERCIO DEL MUNICIPIO.",
    "ARTÍCULO 5. SUJETO ACTIVO. El municipio es el sujeto activo del",
    "impuesto de industria y comercio que se cause en su jurisdicción.",
    "El impuesto de industria y comercio grava todas las actividades.",
]

CITA_SA = (
    "El municipio es el sujeto activo del impuesto de industria y comercio "
    "que se cause en su jurisdicción."
)


def _pdf_bytes(paginas_lineas: list[list[str | tuple[str, str, str]]]) -> bytes:
    doc = pymupdf.open()
    for contenido in paginas_lineas:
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
    return doc.tobytes()


def _pdf_cifrado_bytes() -> bytes:
    doc = pymupdf.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((60, 70), "Contenido protegido", fontsize=10)
    return doc.tobytes(
        encryption=pymupdf.PDF_ENCRYPT_AES_256,
        user_pw="clave123",
        owner_pw="admin123",
    )


def _cliente_stub(
    cache_dir,
    *,
    contador: list[int] | None = None,
    fallar_anticipo: list[bool] | None = None,
    espera_evento: threading.Event | None = None,
    en_progreso_evento: threading.Event | None = None,
) -> llm.Cliente:
    def transporte(req):
        if contador is not None:
            contador[0] += 1
        if en_progreso_evento is not None:
            en_progreso_evento.set()
        if espera_evento is not None:
            espera_evento.wait(timeout=5.0)
        prompt = req["messages"][-1]["content"]
        if fallar_anticipo and fallar_anticipo[0] and "elementos_del_tributo.anticipo" in prompt:
            raise RuntimeError("fallo simulado de bloque")
        if "elementos_del_tributo.sujeto_activo" in prompt:
            payload = {
                "estado": "ENCONTRADO",
                "articulo": "5",
                "pagina": 1,
                "cita": CITA_SA,
                "campos": {
                    "elementos_del_tributo.sujeto_activo.presencia_ausencia": {
                        "valor": "si",
                        "cita": CITA_SA,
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

    return llm.Cliente(cache_dir, transporte=transporte)


def _parsear_sse(texto: str) -> list[EventoProgreso]:
    eventos: list[EventoProgreso] = []
    for bloque in texto.strip().split("\n\n"):
        if not bloque.strip():
            continue
        for linea in bloque.splitlines():
            if linea.startswith("data:"):
                raw = linea.removeprefix("data:").strip()
                eventos.append(EventoProgreso.model_validate_json(raw))
    return eventos


def test_salud_reporta_estado_y_versiones(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENCODE_GO_API_KEY", raising=False)
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.delenv("MOTOR_PROVEEDOR", raising=False)

    app = crear_app(raiz_datos=tmp_path)
    with TestClient(app) as client:
        r_sin = client.get("/api/salud", headers={"Origin": "http://localhost:3000"})
        assert r_sin.status_code == 200
        assert r_sin.headers.get("access-control-allow-origin") == "http://localhost:3000"
        datos_sin = r_sin.json()
        assert datos_sin == {
            "ok": True,
            "proveedor": "sin_clave",
            "tiene_clave": False,
            "version_verde": config.VERSION_VERDE,
            "version_tarifas": config.VERSION_TARIFAS,
        }

        monkeypatch.setenv("OPENCODE_GO_API_KEY", "clave-prueba")
        r_con = client.get("/api/salud")
        assert r_con.status_code == 200
        datos_con = r_con.json()
        assert datos_con["ok"] is True
        assert datos_con["proveedor"] == "opencode_go"
        assert datos_con["tiene_clave"] is True


def test_subir_archivo_no_pdf_devuelve_400(tmp_path):
    app = crear_app(raiz_datos=tmp_path)
    with TestClient(app) as client:
        r_vacio = client.post(
            "/api/documentos",
            files={"archivo": ("vacio.pdf", b"", "application/pdf")},
        )
        assert r_vacio.status_code == 400
        assert "vacío" in r_vacio.json()["detail"].lower()

        r_txt = client.post(
            "/api/documentos",
            files={"archivo": ("texto.txt", b"esto no es un pdf", "text/plain")},
        )
        assert r_txt.status_code == 400

        r_cifrado = client.post(
            "/api/documentos",
            files={"archivo": ("protegido.pdf", _pdf_cifrado_bytes(), "application/pdf")},
        )
        assert r_cifrado.status_code == 400
        assert "cifrado" in r_cifrado.json()["detail"].lower()

    assert list(tmp_path.iterdir()) == []


def test_flujo_completo_subida_progreso_ficha_pdf_y_export(tmp_path):
    pdf = _pdf_bytes(
        [
            TEXTO_ICA,
            [
                "IMPUESTO DE INDUSTRIA Y COMERCIO",
                "ARTÍCULO 40. TARIFAS POR MIL.",
                "CÓDIGO ACTIVIDAD TARIFA X MIL",
                ("1011", "Elaboración de carne", "5"),
                ("1020", "Pescados frescos", "7"),
                ("1030", "Frutas procesadas", "6"),
            ],
        ]
    )
    sha = hashlib.sha256(pdf).hexdigest()
    doc_id_esp = sha[:12]
    fallar_anticipo = [True]

    app = crear_app(
        raiz_datos=tmp_path,
        cliente_factory=lambda: _cliente_stub(
            tmp_path / "_cache_test",
            fallar_anticipo=fallar_anticipo,
        ),
    )
    with TestClient(app) as client:
        # 404 para documento inexistente
        assert client.get("/api/documentos/abcdef123456").status_code == 404
        assert client.get("/api/documentos/abcdef123456/progreso").status_code == 404
        assert client.get("/api/documentos/abcdef123456/pdf").status_code == 404

        r_sub = client.post(
            "/api/documentos",
            files={"archivo": ("acuerdo_demo.pdf", pdf, "application/pdf")},
        )
        assert r_sub.status_code == 202
        body_sub = r_sub.json()
        assert body_sub == {
            "id": doc_id_esp,
            "estado": "procesando",
            "ya_existia": False,
        }

        # Consumir SSE hasta el estado final
        r_sse = client.get(f"/api/documentos/{doc_id_esp}/progreso")
        assert r_sse.status_code == 200
        assert "text/event-stream" in r_sse.headers["content-type"]
        eventos = _parsear_sse(r_sse.text)
        assert len(eventos) >= 2
        assert eventos[-1].estado == "listo"

        # Listado incluye el documento procesado
        r_list = client.get("/api/documentos")
        assert r_list.status_code == 200
        lista = r_list.json()
        assert len(lista) == 1
        assert lista[0]["id"] == doc_id_esp
        assert lista[0]["estado_proceso"] == "listo"
        assert lista[0]["tarifas_total"] == 3

        # Detalle consistente
        r_det = client.get(f"/api/documentos/{doc_id_esp}")
        assert r_det.status_code == 200
        det = r_det.json()
        assert det["id"] == doc_id_esp
        assert det["archivo"] == "acuerdo_demo.pdf"
        assert det["estado_proceso"] == "listo"
        assert det["error"] is None
        assert len(det["resultado"]["bloques_error"]) == 1
        assert det["resultado"]["bloques_error"][0]["bloque_key"] == "elementos_del_tributo.anticipo"

        # Reintentar bloque fallido
        fallar_anticipo[0] = False
        r_rei = client.post(f"/api/documentos/{doc_id_esp}/reintentar")
        assert r_rei.status_code == 202
        assert r_rei.json() == {"id": doc_id_esp, "estado": "procesando"}
        eventos_rei = _parsear_sse(client.get(f"/api/documentos/{doc_id_esp}/progreso").text)
        assert eventos_rei[-1].estado == "listo"

        det2 = client.get(f"/api/documentos/{doc_id_esp}").json()
        assert det2["resultado"]["bloques_error"] == []

        # Descarga PDF original
        r_pdf = client.get(f"/api/documentos/{doc_id_esp}/pdf")
        assert r_pdf.status_code == 200
        assert r_pdf.headers["content-type"] == "application/pdf"
        assert r_pdf.content == pdf

        # Decisión sobre campo y deshacer con None
        campo_obj = next(
            c for c in det2["resultado"]["campos"] if c["semaforo"] != "verde"
        )
        r_dec = client.put(
            f"/api/documentos/{doc_id_esp}/decisiones",
            json={
                "campos": {
                    campo_obj["key"]: {
                        "estado": "corregido",
                        "valor": "si",
                        "folio": 1,
                        "cita": CITA_SA,
                        "motivo": "Validado manualmente",
                    }
                }
            },
        )
        assert r_dec.status_code == 200
        rev_actual = r_dec.json()
        assert campo_obj["key"] in rev_actual["campos"]
        assert rev_actual["campos"][campo_obj["key"]]["fecha"] != ""

        # Decisión sobre tarifa y deshacer con null
        fila_id = det2["resultado"]["tabla_tarifas"]["filas"][0]["id"]
        r_tar = client.put(
            f"/api/documentos/{doc_id_esp}/tarifas/{fila_id}",
            json={"estado": "corregido", "tarifa_por_mil": "5.5", "nota": "Ajuste"},
        )
        assert r_tar.status_code == 200
        assert r_tar.json()["tarifas"][fila_id]["tarifa_por_mil"] == "5.5"

        r_tar_undo = client.put(
            f"/api/documentos/{doc_id_esp}/tarifas/{fila_id}",
            content="null",
            headers={"content-type": "application/json"},
        )
        assert r_tar_undo.status_code == 200
        assert fila_id not in r_tar_undo.json()["tarifas"]

        # Exportación Excel
        r_xlsx = client.get(f"/api/documentos/{doc_id_esp}/exportar?formato=xlsx")
        assert r_xlsx.status_code == 200
        assert (
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            in r_xlsx.headers["content-type"]
        )
        assert "attachment;" in r_xlsx.headers["content-disposition"]
        wb = openpyxl.load_workbook(io.BytesIO(r_xlsx.content))
        assert wb.sheetnames == ["Resumen", "Ficha ICA", "Tabla de tarifas"]
        ws_f = list(wb["Ficha ICA"].iter_rows(values_only=True))
        fila_mod = next(r for r in ws_f[1:] if r[3] == campo_obj["key"])
        assert fila_mod[4] == "si"
        assert fila_mod[5] == "corregido"

        # Exportación CSV ficha y tarifas
        r_csv_f = client.get(f"/api/documentos/{doc_id_esp}/exportar?formato=csv&parte=ficha")
        assert r_csv_f.status_code == 200
        assert r_csv_f.text.startswith("\ufeff")
        rows_f = list(csv.DictReader(io.StringIO(r_csv_f.text.lstrip("\ufeff"))))
        assert any(r["key"] == campo_obj["key"] and r["origen"] == "corregido" for r in rows_f)

        r_csv_t = client.get(f"/api/documentos/{doc_id_esp}/exportar?formato=csv&parte=tarifas")
        assert r_csv_t.status_code == 200
        assert r_csv_t.text.startswith("\ufeff")
        rows_t = list(csv.DictReader(io.StringIO(r_csv_t.text.lstrip("\ufeff"))))
        assert len(rows_t) == 3

        # Deshacer decisión de campo con None
        r_undo = client.put(
            f"/api/documentos/{doc_id_esp}/decisiones",
            json={"campos": {campo_obj["key"]: None}},
        )
        assert r_undo.status_code == 200
        assert campo_obj["key"] not in r_undo.json()["campos"]

        # Eliminar documento
        r_del = client.delete(f"/api/documentos/{doc_id_esp}")
        assert r_del.status_code == 200
        assert r_del.json() == {"eliminado": True}
        assert client.get(f"/api/documentos/{doc_id_esp}").status_code == 404


def test_subir_mismo_pdf_reutiliza_resultado_sin_duplicar(tmp_path):
    pdf = _pdf_bytes([TEXTO_ICA])
    doc_id_esp = hashlib.sha256(pdf).hexdigest()[:12]
    llamadas = [0]
    factory_llamadas = [0]
    en_progreso = threading.Event()
    liberar = threading.Event()

    def fabricar_cliente():
        factory_llamadas[0] += 1
        return _cliente_stub(
            tmp_path / f"_cache_dup_{factory_llamadas[0]}",
            contador=llamadas,
            espera_evento=liberar,
            en_progreso_evento=en_progreso,
        )

    app = crear_app(
        raiz_datos=tmp_path,
        cliente_factory=fabricar_cliente,
    )
    with TestClient(app) as client:
        r1 = client.post(
            "/api/documentos",
            files={"archivo": ("acuerdo.pdf", pdf, "application/pdf")},
        )
        assert r1.status_code == 202
        assert r1.json() == {"id": doc_id_esp, "estado": "procesando", "ya_existia": False}
        assert en_progreso.wait(timeout=3.0)

        # Mientras aún está procesando, subir el mismo PDF no lanza trabajo paralelo
        r_mientras = client.post(
            "/api/documentos",
            files={"archivo": ("acuerdo.pdf", pdf, "application/pdf")},
        )
        assert r_mientras.status_code == 202
        assert r_mientras.json() == {
            "id": doc_id_esp,
            "estado": "procesando",
            "ya_existia": True,
        }

        # Intentar borrar mientras procesa devuelve 409
        assert client.delete(f"/api/documentos/{doc_id_esp}").status_code == 409

        liberar.set()
        eventos = _parsear_sse(client.get(f"/api/documentos/{doc_id_esp}/progreso").text)
        assert eventos[-1].estado == "listo"
        llamadas_primera = llamadas[0]
        assert llamadas_primera > 0
        assert factory_llamadas[0] == 1
        creado_1 = client.get(f"/api/documentos/{doc_id_esp}").json()["resultado"]["creado_en"]

        # Subir el mismo PDF ya terminado reutiliza resultado sin llamar al cliente LLM
        r2 = client.post(
            "/api/documentos",
            files={"archivo": ("acuerdo_copia.pdf", pdf, "application/pdf")},
        )
        assert r2.status_code == 202
        assert r2.json() == {"id": doc_id_esp, "estado": "listo", "ya_existia": True}
        assert llamadas[0] == llamadas_primera
        assert factory_llamadas[0] == 1

        # Con reprocesar=true sí vuelve a procesar
        r3 = client.post(
            "/api/documentos?reprocesar=true",
            files={"archivo": ("acuerdo.pdf", pdf, "application/pdf")},
        )
        assert r3.status_code == 202
        assert r3.json() == {"id": doc_id_esp, "estado": "procesando", "ya_existia": False}
        eventos3 = _parsear_sse(client.get(f"/api/documentos/{doc_id_esp}/progreso").text)
        assert eventos3[-1].estado == "listo"
        assert factory_llamadas[0] == 2
        assert llamadas[0] > llamadas_primera
        creado_2 = client.get(f"/api/documentos/{doc_id_esp}").json()["resultado"]["creado_en"]
        assert creado_2 >= creado_1


def test_decision_corregido_sin_cita_o_folio_falla_422(tmp_path):
    pdf = _pdf_bytes([TEXTO_ICA])
    doc_id_esp = hashlib.sha256(pdf).hexdigest()[:12]
    app = crear_app(
        raiz_datos=tmp_path,
        cliente_factory=lambda: _cliente_stub(tmp_path / "_cache_422"),
    )
    with TestClient(app) as client:
        client.post(
            "/api/documentos",
            files={"archivo": ("acuerdo.pdf", pdf, "application/pdf")},
        )
        eventos = _parsear_sse(client.get(f"/api/documentos/{doc_id_esp}/progreso").text)
        assert eventos[-1].estado == "listo"

        resultado_antes = (tmp_path / doc_id_esp / "resultado.json").read_bytes()
        key = "elementos_del_tributo.sujeto_activo.presencia_ausencia"

        # Sin cita
        r1 = client.put(
            f"/api/documentos/{doc_id_esp}/decisiones",
            json={"campos": {key: {"estado": "corregido", "valor": "si", "folio": 1, "cita": None}}},
        )
        assert r1.status_code == 422

        # Cita en blanco
        r2 = client.put(
            f"/api/documentos/{doc_id_esp}/decisiones",
            json={"campos": {key: {"estado": "corregido", "valor": "si", "folio": 1, "cita": "   "}}},
        )
        assert r2.status_code == 422

        # Sin folio o folio < 1
        r3 = client.put(
            f"/api/documentos/{doc_id_esp}/decisiones",
            json={"campos": {key: {"estado": "corregido", "valor": "si", "folio": None, "cita": CITA_SA}}},
        )
        assert r3.status_code == 422

        r4 = client.put(
            f"/api/documentos/{doc_id_esp}/decisiones",
            json={"campos": {key: {"estado": "corregido", "valor": "si", "folio": 0, "cita": CITA_SA}}},
        )
        assert r4.status_code == 422

        # Nada inválido persistido
        assert client.get(f"/api/documentos/{doc_id_esp}").json()["revision"]["campos"] == {}

        # Corrección válida sí persiste y deja intacto resultado.json
        r_ok = client.put(
            f"/api/documentos/{doc_id_esp}/decisiones",
            json={
                "campos": {
                    key: {
                        "estado": "corregido",
                        "valor": "si",
                        "folio": 1,
                        "cita": CITA_SA,
                    }
                }
            },
        )
        assert r_ok.status_code == 200
        assert key in r_ok.json()["campos"]
        assert (tmp_path / doc_id_esp / "resultado.json").read_bytes() == resultado_antes


def test_confirmar_unidad_solo_afecta_filas_sin_unidad_exclusivo(tmp_path):
    pdf = _pdf_bytes(
        [
            TEXTO_ICA,
            [
                "IMPUESTO DE INDUSTRIA Y COMERCIO",
                "ARTÍCULO 40. TARIFAS.",
                "CÓDIGO ACTIVIDAD TARIFA",
                ("1011", "Elaboración de carne", "5"),
                ("1020", "Pescados frescos", "7"),
                ("1030", "Aceites vegetales", "N/A"),
                ("1040", "Bebidas no alcohólicas", "5 y 7"),
            ],
        ]
    )
    doc_id_esp = hashlib.sha256(pdf).hexdigest()[:12]
    app = crear_app(
        raiz_datos=tmp_path,
        cliente_factory=lambda: _cliente_stub(tmp_path / "_cache_uni"),
    )
    with TestClient(app) as client:
        client.post(
            "/api/documentos",
            files={"archivo": ("tarifas.pdf", pdf, "application/pdf")},
        )
        eventos = _parsear_sse(client.get(f"/api/documentos/{doc_id_esp}/progreso").text)
        assert eventos[-1].estado == "listo"

        det = client.get(f"/api/documentos/{doc_id_esp}").json()
        filas = det["resultado"]["tabla_tarifas"]["filas"]
        motivos_por_cod = {f["codigo"]: f["motivo_codigo"] for f in filas}
        assert motivos_por_cod["1011"] == "fila_sin_unidad"
        assert motivos_por_cod["1020"] == "fila_sin_unidad"
        assert motivos_por_cod["1030"] == "fila_no_aplica"
        assert motivos_por_cod["1040"] == "fila_varias_tarifas"

        r_conf = client.put(
            f"/api/documentos/{doc_id_esp}/tarifas/confirmar-unidad",
            json={"confirmada": True, "folio_encabezado": 2},
        )
        assert r_conf.status_code == 200
        rev = r_conf.json()
        assert rev["unidad_tarifas"]["confirmada"] is True
        assert rev["unidad_tarifas"]["folio_encabezado"] == 2
        assert rev["unidad_tarifas"]["fecha"] != ""

        r_csv = client.get(f"/api/documentos/{doc_id_esp}/exportar?formato=csv&parte=tarifas")
        assert r_csv.status_code == 200
        por_cod = {
            r["codigo"]: r["estado_final"]
            for r in csv.DictReader(io.StringIO(r_csv.text.lstrip("\ufeff")))
        }
        assert por_cod["1011"] == "confirmado_unidad"
        assert por_cod["1020"] == "confirmado_unidad"
        assert por_cod["1030"] == "pendiente"
        assert por_cod["1040"] == "pendiente"

        # También en Excel
        r_xlsx = client.get(f"/api/documentos/{doc_id_esp}/exportar?formato=xlsx")
        wb = openpyxl.load_workbook(io.BytesIO(r_xlsx.content))
        ws_t = list(wb["Tabla de tarifas"].iter_rows(values_only=True))
        por_cod_xlsx = {row[2]: row[5] for row in ws_t[1:]}
        assert por_cod_xlsx["1011"] == "confirmado_unidad"
        assert por_cod_xlsx["1020"] == "confirmado_unidad"
        assert por_cod_xlsx["1030"] == "pendiente"
        assert por_cod_xlsx["1040"] == "pendiente"


def test_cache_llm_compartida_sin_raiz_datos_y_aislada_con_raiz_datos(tmp_path, monkeypatch):
    from motor import api as mod_api

    monkeypatch.setenv("OPENCODE_GO_API_KEY", "clave-prueba")
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.delenv("MOTOR_PROVEEDOR", raising=False)
    monkeypatch.setattr(config, "APP_DATOS", tmp_path / "app_prod")
    monkeypatch.setattr(config, "EXTRACCION", tmp_path / "extraccion")

    cache_dirs = []

    def _procesar_stub(*args, cliente=None, **kwargs):
        cache_dirs.append(cliente.cache_dir if cliente is not None else None)
        raise RuntimeError("fallo controlado")

    monkeypatch.setattr(mod_api, "procesar_pdf", _procesar_stub)

    pdf = _pdf_bytes([TEXTO_ICA])
    doc_id = hashlib.sha256(pdf).hexdigest()[:12]

    # Producción (raiz_datos is None) -> comparte config.EXTRACCION / "cache"
    with TestClient(crear_app()) as client_prod:
        r = client_prod.post(
            "/api/documentos",
            files={"archivo": ("prod.pdf", pdf, "application/pdf")},
        )
        assert r.status_code == 202
        eventos = _parsear_sse(client_prod.get(f"/api/documentos/{doc_id}/progreso").text)
        assert eventos[-1].estado == "error"
        assert eventos[-1].mensaje == "fallo controlado"
        det = client_prod.get(f"/api/documentos/{doc_id}").json()
        assert det["estado_proceso"] == "error"
        assert det["error"] == "fallo controlado"

    # Tests (raiz_datos is not None) -> aísla en raiz_datos / "_cache"
    raiz_test = tmp_path / "app_test"
    with TestClient(crear_app(raiz_datos=raiz_test)) as client_test:
        r = client_test.post(
            "/api/documentos",
            files={"archivo": ("test.pdf", pdf, "application/pdf")},
        )
        assert r.status_code == 202
        eventos = _parsear_sse(client_test.get(f"/api/documentos/{doc_id}/progreso").text)
        assert eventos[-1].estado == "error"
        assert eventos[-1].mensaje == "fallo controlado"

    assert cache_dirs == [
        tmp_path / "extraccion" / "cache",
        raiz_test / "_cache",
    ]
