import json

import pytest
from pydantic import ValidationError

from motor import catalogo, config
from motor.esquemas_app import (
    BloqueError,
    Caja,
    CampoFicha,
    ConfirmacionUnidad,
    DecisionCampo,
    DecisionTarifa,
    DiagnosticoPdf,
    EstadoSalud,
    EventoProgreso,
    FilaTarifa,
    MencionSospechosa,
    PaginaInfo,
    ResultadoFicha,
    ResumenDocumento,
    RevisionGuardada,
    TablaTarifasResumen,
)


def test_decision_campo_corregido_exige_cita_y_folio():
    with pytest.raises(ValidationError):
        DecisionCampo(estado="corregido", valor="si", folio=None, cita=None)
    with pytest.raises(ValidationError):
        DecisionCampo(estado="corregido", valor="si", folio=0, cita="Son sujetos pasivos...")
    with pytest.raises(ValidationError):
        DecisionCampo(estado="corregido", valor="si", folio=5, cita="   ")

    ok = DecisionCampo(estado="corregido", valor="si", folio=5, cita="Son sujetos pasivos...")
    assert ok.folio == 5
    assert ok.cita == "Son sujetos pasivos..."

    confirmado = DecisionCampo(estado="confirmado", valor="si")
    assert confirmado.estado == "confirmado"


def test_revision_guardada_roundtrip_json():
    vacia = RevisionGuardada()
    assert RevisionGuardada.model_validate_json(vacia.model_dump_json()) == vacia

    poblada = RevisionGuardada(
        campos={
            "elementos_del_tributo.sujeto_activo.presencia": DecisionCampo(
                estado="corregido",
                valor="si",
                folio=4,
                cita="El municipio es el sujeto activo.",
                caja=Caja(x=0.1, y=0.2, w=0.5, h=0.05),
                motivo="Ajuste manual",
                fecha="2026-12-12T10:00:00Z",
            )
        },
        tarifas={
            "t1": DecisionTarifa(
                estado="confirmado",
                tarifa_por_mil="7.0",
                actividad="Comercio al por menor",
                nota="",
                fecha="2026-12-12T10:05:00Z",
            )
        },
        unidad_tarifas=ConfirmacionUnidad(
            confirmada=True,
            folio_encabezado=12,
            fecha="2026-12-12T10:06:00Z",
        ),
    )
    raw = poblada.model_dump_json()
    assert RevisionGuardada.model_validate_json(raw) == poblada


def test_ejemplos_produccion_cubre_todos_los_bloques_de_ficha():
    assert config.EJEMPLOS_PRODUCCION.exists()
    data = json.loads(config.EJEMPLOS_PRODUCCION.read_text(encoding="utf-8"))
    cat = catalogo.cargar_yaml(config.CATALOGO)
    esperados = [b.key for b in cat.bloques if b.hoja in config.HOJAS_FICHA_APP]
    assert len(esperados) == 15
    assert set(esperados) <= set(data.keys())
    for k in esperados:
        assert isinstance(data[k], list)
        assert len(data[k]) > 0
        for ej in data[k]:
            assert {"sha256", "cita", "valores"} <= set(ej.keys())


def test_contrato_completo_roundtrip_json():
    diag = DiagnosticoPdf(
        estado="apto",
        paginas_total=10,
        digital=10,
        capa_ocr=0,
        texto_corrupto=0,
        escaneada=0,
        vacia=0,
        menciones_ica=15,
        parece_ica=True,
    )
    resultado = ResultadoFicha(
        id="abc123def456",
        sha256="abc123def456" + "0" * 52,
        archivo="acuerdo.pdf",
        creado_en="2026-12-12T10:00:00Z",
        diagnostico=diag,
        paginas=[PaginaInfo(n=1, tipo="digital", chars=1200)],
        campos=[
            CampoFicha(
                key="elementos_del_tributo.sujeto_activo.presencia",
                hoja="Elementos del tributo",
                bloque_key="elementos_del_tributo.sujeto_activo",
                bloque_nombre="Sujeto activo",
                nombre="Presencia",
                tipo="si_no",
                criterio="Indicar si el acuerdo menciona el sujeto activo.",
                valor="si",
                semaforo="verde",
                articulo="Art. 32",
                folio=3,
                cita="El municipio es el sujeto activo del ICA.",
                caja=Caja(x=0.1, y=0.2, w=0.6, h=0.04),
                mencion=MencionSospechosa(folio=3, extracto="sujeto activo"),
            )
        ],
        bloques_error=[
            BloqueError(
                bloque_key="elementos_del_tributo.anticipo",
                bloque_nombre="Anticipo",
                detalle="Tiempo de espera agotado",
            )
        ],
        tabla_tarifas=TablaTarifasResumen(
            paginas=[8, 9],
            filas=[
                FilaTarifa(
                    id="f1",
                    folio=8,
                    codigo="4711",
                    actividad="Comercio al por menor",
                    tarifa_por_mil="7.0",
                    semaforo="verde",
                    caja=Caja(x=0.1, y=0.3, w=0.8, h=0.02),
                )
            ],
            filas_sin_unidad=0,
            folio_encabezado=8,
        ),
    )
    assert resultado.version_verde == config.VERSION_VERDE
    assert resultado.version_tarifas == config.VERSION_TARIFAS
    assert ResultadoFicha.model_validate_json(resultado.model_dump_json()) == resultado

    evento = EventoProgreso(etapa="bloques", mensaje="Procesando", actual=1, total=15)
    assert EventoProgreso.model_validate_json(evento.model_dump_json()) == evento

    resumen = ResumenDocumento(
        id=resultado.id,
        sha256=resultado.sha256,
        archivo=resultado.archivo,
        creado_en=resultado.creado_en,
        estado_proceso="listo",
        diagnostico=diag,
    )
    assert ResumenDocumento.model_validate_json(resumen.model_dump_json()) == resumen

    salud = EstadoSalud(
        ok=True,
        proveedor="opencode_go",
        tiene_clave=True,
        version_verde=config.VERSION_VERDE,
        version_tarifas=config.VERSION_TARIFAS,
    )
    assert EstadoSalud.model_validate_json(salud.model_dump_json()) == salud
