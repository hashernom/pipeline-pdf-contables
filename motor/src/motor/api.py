"""API HTTP local (FastAPI + SSE) para carga, procesamiento, revisión y exportación."""

from __future__ import annotations

import hashlib
import os
import re
import threading
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import pymupdf
from fastapi import Body, Depends, FastAPI, File, HTTPException, Query, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.sse import EventSourceResponse, ServerSentEvent
from pydantic import BaseModel

from motor import config, llm
from motor.almacen import Almacen, ahora_iso, exportar_csv, exportar_excel
from motor.esquemas_app import (
    ConfirmacionUnidad,
    DecisionCampo,
    DecisionTarifa,
    EstadoSalud,
    EventoProgreso,
    ResultadoFicha,
    ResumenDocumento,
    RevisionGuardada,
)
from motor.ficha import procesar_pdf


class CuerpoDecisiones(BaseModel):
    """Cuerpo de actualización parcial o deshacer de decisiones de la ficha."""

    campos: dict[str, DecisionCampo | None]


class DetalleDocumento(BaseModel):
    """Respuesta coherente de detalle de documento en cualquier etapa del ciclo."""

    id: str
    archivo: str
    estado_proceso: Literal["procesando", "listo", "error"]
    error: str | None = None
    resultado: ResultadoFicha | None = None
    revision: RevisionGuardada


@dataclass
class _EstadoTrabajo:
    estado: Literal["procesando", "listo", "error"] = "procesando"
    eventos: list[EventoProgreso] = field(default_factory=list)
    error: str | None = None
    condicion: threading.Condition = field(default_factory=threading.Condition)


def _estado_proveedor() -> tuple[str, bool]:
    try:
        nombre_prov = config.proveedor()
    except ValueError:
        return "sin_clave", False
    clave_env = config.PROVEEDORES[nombre_prov]["clave"]
    if not os.environ.get(clave_env, "").strip():
        return "sin_clave", False
    return nombre_prov, True


def _nombre_descarga_seguro(archivo: str, doc_id: str) -> str:
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(archivo).stem).strip("._")
    return stem or doc_id


def crear_app(
    raiz_datos: Path | None = None,
    cliente_factory: Callable[[], llm.Cliente | None] | None = None,
) -> FastAPI:
    """Construye la aplicación FastAPI conectada al almacén en `raiz_datos`."""
    almacen = Almacen(raiz_datos or config.APP_DATOS)
    executor = ThreadPoolExecutor(max_workers=2)
    trabajos: dict[str, _EstadoTrabajo] = {}
    trabajos_lock = threading.Lock()

    def _crear_cliente() -> llm.Cliente | None:
        if cliente_factory is not None:
            return cliente_factory()
        _, tiene_clave = _estado_proveedor()
        if not tiene_clave:
            return None
        cache_dir = config.EXTRACCION / "cache" if raiz_datos is None else almacen.raiz / "_cache"
        return llm.Cliente(cache_dir)

    def _correr_trabajo(
        doc_id: str,
        sha256: str,
        ruta_pdf: Path,
        archivo: str,
        trabajo: _EstadoTrabajo,
        *,
        solo_bloques: set[str] | None = None,
        previo: ResultadoFicha | None = None,
    ) -> None:
        ultimo_listo: list[EventoProgreso] = []

        def on_progreso(ev: EventoProgreso) -> None:
            if ev.estado == "listo":
                ultimo_listo.append(ev)
                return
            with trabajo.condicion:
                trabajo.eventos.append(ev)
                trabajo.condicion.notify_all()

        try:
            cliente = _crear_cliente()
            res = procesar_pdf(
                ruta_pdf,
                archivo=archivo,
                doc_id=doc_id,
                sha256=sha256,
                cliente=cliente,
                on_progreso=on_progreso,
                solo_bloques=solo_bloques,
                previo=previo,
            )
            almacen.guardar_resultado(doc_id, res)
            ev_final = (
                ultimo_listo[-1]
                if ultimo_listo
                else EventoProgreso(
                    etapa="listo",
                    mensaje="Procesamiento finalizado.",
                    actual=1,
                    total=1,
                    estado="listo",
                )
            )
            with trabajo.condicion:
                trabajo.estado = "listo"
                trabajo.eventos.append(ev_final)
                trabajo.condicion.notify_all()
        except Exception as exc:  # noqa: BLE001 — propaga el fallo al stream SSE y estado del documento
            detalle = str(exc) or type(exc).__name__
            with trabajo.condicion:
                trabajo.error = detalle
                trabajo.estado = "error"
                trabajo.eventos.append(
                    EventoProgreso(
                        etapa="error",
                        mensaje=detalle,
                        actual=0,
                        total=0,
                        estado="error",
                    )
                )
                trabajo.condicion.notify_all()

    def _lanzar_trabajo(
        doc_id: str,
        sha256: str,
        ruta_pdf: Path,
        archivo: str,
        *,
        solo_bloques: set[str] | None = None,
        previo: ResultadoFicha | None = None,
    ) -> None:
        trabajo = _EstadoTrabajo()
        trabajos[doc_id] = trabajo
        executor.submit(
            _correr_trabajo,
            doc_id,
            sha256,
            ruta_pdf,
            archivo,
            trabajo,
            solo_bloques=solo_bloques,
            previo=previo,
        )

    def _existe_en_disco(doc_id: str) -> bool:
        return (
            almacen.leer_meta(doc_id) is not None
            or almacen.leer_resultado(doc_id) is not None
            or almacen.ruta_pdf(doc_id) is not None
        )

    def _exigir_documento_existente(doc_id: str) -> None:
        with trabajos_lock:
            en_memoria = doc_id in trabajos
        if not en_memoria and not _existe_en_disco(doc_id):
            raise HTTPException(status_code=404, detail="Documento no encontrado.")

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        try:
            yield
        finally:
            executor.shutdown(wait=True)

    app = FastAPI(title="Motor ICA — Producción", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/salud", response_model=EstadoSalud)
    def salud() -> EstadoSalud:
        proveedor, tiene_clave = _estado_proveedor()
        return EstadoSalud(
            ok=True,
            proveedor=proveedor,
            tiene_clave=tiene_clave,
            version_verde=config.VERSION_VERDE,
            version_tarifas=config.VERSION_TARIFAS,
        )

    @app.get("/api/documentos", response_model=list[ResumenDocumento])
    def listar_documentos() -> list[ResumenDocumento]:
        with trabajos_lock:
            estados_activos = {doc_id: t.estado for doc_id, t in trabajos.items()}
        return almacen.listar(estados_activos=estados_activos)

    @app.post("/api/documentos")
    async def subir_documento(
        archivo: UploadFile = File(...),
        reprocesar: bool = Query(default=False),
    ) -> JSONResponse:
        data = await archivo.read()
        if not data:
            raise HTTPException(status_code=400, detail="El archivo está vacío.")

        try:
            with pymupdf.open(stream=data, filetype="pdf") as pdf:
                if pdf.needs_pass:
                    raise HTTPException(
                        status_code=400,
                        detail="El PDF está cifrado con contraseña y no se puede abrir.",
                    )
                if pdf.page_count < 1:
                    raise HTTPException(
                        status_code=400,
                        detail="El PDF no contiene páginas.",
                    )
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(
                status_code=400,
                detail="El archivo no es un PDF válido o está dañado.",
            ) from exc

        sha256 = hashlib.sha256(data).hexdigest()
        doc_id = sha256[:12]

        with trabajos_lock:
            trabajo_actual = trabajos.get(doc_id)
            en_curso = trabajo_actual is not None and trabajo_actual.estado == "procesando"
            res_existente = almacen.leer_resultado(doc_id)

            if (en_curso or res_existente is not None) and not reprocesar:
                estado_resp = "procesando" if en_curso else "listo"
                return JSONResponse(
                    status_code=202,
                    content={"id": doc_id, "estado": estado_resp, "ya_existia": True},
                )

            if en_curso and reprocesar:
                raise HTTPException(
                    status_code=409,
                    detail="El documento ya se encuentra en procesamiento.",
                )

            _, _, ruta_pdf, _ = almacen.guardar_pdf(
                data, archivo.filename or "documento.pdf"
            )
            meta = almacen.leer_meta(doc_id)
            nombre_doc = (meta or {}).get("archivo") or (archivo.filename or "documento.pdf")
            _lanzar_trabajo(doc_id, sha256, ruta_pdf, nombre_doc)

        return JSONResponse(
            status_code=202,
            content={"id": doc_id, "estado": "procesando", "ya_existia": False},
        )

    @app.get(
        "/api/documentos/{doc_id}/progreso",
        response_class=EventSourceResponse,
        dependencies=[Depends(_exigir_documento_existente)],
    )
    def progreso_documento(doc_id: str) -> Iterator[ServerSentEvent]:
        with trabajos_lock:
            trabajo = trabajos.get(doc_id)

        if trabajo is None:
            if almacen.leer_resultado(doc_id) is not None:
                yield ServerSentEvent(
                    data=EventoProgreso(
                        etapa="listo",
                        mensaje="Procesamiento completado.",
                        actual=1,
                        total=1,
                        estado="listo",
                    ),
                    event="progreso",
                )
            else:
                yield ServerSentEvent(
                    data=EventoProgreso(
                        etapa="error",
                        mensaje="El procesamiento previo no finalizó.",
                        actual=0,
                        total=0,
                        estado="error",
                    ),
                    event="progreso",
                )
            return

        idx = 0
        while True:
            with trabajo.condicion:
                pendientes = trabajo.eventos[idx:]
                idx += len(pendientes)
                estado_actual = trabajo.estado
                error_actual = trabajo.error
                if not pendientes and estado_actual == "procesando":
                    trabajo.condicion.wait(timeout=0.5)
                    continue

            for ev in pendientes:
                yield ServerSentEvent(data=ev, event="progreso")
                if ev.estado in ("listo", "error"):
                    return

            if estado_actual == "listo":
                yield ServerSentEvent(
                    data=EventoProgreso(
                        etapa="listo",
                        mensaje="Procesamiento completado.",
                        actual=1,
                        total=1,
                        estado="listo",
                    ),
                    event="progreso",
                )
                return
            if estado_actual == "error":
                yield ServerSentEvent(
                    data=EventoProgreso(
                        etapa="error",
                        mensaje=error_actual or "Error durante el procesamiento.",
                        actual=0,
                        total=0,
                        estado="error",
                    ),
                    event="progreso",
                )
                return

    @app.get("/api/documentos/{doc_id}", response_model=DetalleDocumento)
    def obtener_documento(doc_id: str) -> DetalleDocumento:
        with trabajos_lock:
            trabajo = trabajos.get(doc_id)

        meta = almacen.leer_meta(doc_id)
        res = almacen.leer_resultado(doc_id)
        if trabajo is None and meta is None and res is None:
            raise HTTPException(status_code=404, detail="Documento no encontrado.")

        rev = almacen.leer_revision(doc_id)
        archivo = (meta or {}).get("archivo") or (res.archivo if res else "")

        if trabajo is not None and trabajo.estado == "procesando":
            estado_proceso: Literal["procesando", "listo", "error"] = "procesando"
            error = None
        elif trabajo is not None and trabajo.estado == "error":
            estado_proceso = "error"
            error = trabajo.error
        elif res is not None:
            estado_proceso = "listo"
            error = None
        else:
            estado_proceso = "error"
            error = "El procesamiento previo no finalizó."

        return DetalleDocumento(
            id=doc_id,
            archivo=archivo,
            estado_proceso=estado_proceso,
            error=error,
            resultado=res,
            revision=rev,
        )

    @app.get("/api/documentos/{doc_id}/pdf")
    def obtener_pdf(doc_id: str) -> FileResponse:
        ruta = almacen.ruta_pdf(doc_id)
        if ruta is None:
            raise HTTPException(status_code=404, detail="PDF no encontrado.")
        return FileResponse(ruta, media_type="application/pdf")

    @app.post("/api/documentos/{doc_id}/reintentar")
    def reintentar_documento(
        doc_id: str,
        completo: bool = Query(default=False),
    ) -> JSONResponse:
        ruta_pdf = almacen.ruta_pdf(doc_id)
        if ruta_pdf is None:
            raise HTTPException(status_code=404, detail="Documento no encontrado.")

        with trabajos_lock:
            trabajo_actual = trabajos.get(doc_id)
            if trabajo_actual is not None and trabajo_actual.estado == "procesando":
                raise HTTPException(
                    status_code=409,
                    detail="El documento ya se encuentra en procesamiento.",
                )

            meta = almacen.leer_meta(doc_id)
            res = almacen.leer_resultado(doc_id)
            archivo = (meta or {}).get("archivo") or (res.archivo if res else "documento.pdf")
            sha256 = (meta or {}).get("sha256") or (res.sha256 if res else "")
            if not sha256:
                sha256 = hashlib.sha256(ruta_pdf.read_bytes()).hexdigest()

            if not completo and res is not None:
                solo_bloques = {e.bloque_key for e in res.bloques_error}
                previo = res
            else:
                solo_bloques = None
                previo = None

            _lanzar_trabajo(
                doc_id,
                sha256,
                ruta_pdf,
                archivo,
                solo_bloques=solo_bloques,
                previo=previo,
            )

        return JSONResponse(
            status_code=202,
            content={"id": doc_id, "estado": "procesando"},
        )

    @app.put("/api/documentos/{doc_id}/decisiones", response_model=RevisionGuardada)
    def actualizar_decisiones(
        doc_id: str,
        cuerpo: CuerpoDecisiones,
    ) -> RevisionGuardada:
        _exigir_documento_existente(doc_id)
        fecha_actual = ahora_iso()

        def _mutar(rev: RevisionGuardada) -> RevisionGuardada:
            campos = dict(rev.campos)
            for key, decision in cuerpo.campos.items():
                if decision is None:
                    campos.pop(key, None)
                else:
                    campos[key] = (
                        decision
                        if decision.fecha.strip()
                        else decision.model_copy(update={"fecha": fecha_actual})
                    )
            return rev.model_copy(update={"campos": campos})

        return almacen.actualizar_revision(doc_id, _mutar)

    @app.put(
        "/api/documentos/{doc_id}/tarifas/confirmar-unidad",
        response_model=RevisionGuardada,
    )
    def confirmar_unidad_tarifas(
        doc_id: str,
        confirmacion: ConfirmacionUnidad,
    ) -> RevisionGuardada:
        _exigir_documento_existente(doc_id)
        conf_final = (
            confirmacion
            if confirmacion.fecha.strip()
            else confirmacion.model_copy(update={"fecha": ahora_iso()})
        )
        return almacen.actualizar_revision(
            doc_id,
            lambda rev: rev.model_copy(update={"unidad_tarifas": conf_final}),
        )

    @app.put(
        "/api/documentos/{doc_id}/tarifas/{fila_id}",
        response_model=RevisionGuardada,
    )
    def actualizar_decision_tarifa(
        doc_id: str,
        fila_id: str,
        decision: DecisionTarifa | None = Body(default=None),
    ) -> RevisionGuardada:
        _exigir_documento_existente(doc_id)
        fecha_actual = ahora_iso()

        def _mutar(rev: RevisionGuardada) -> RevisionGuardada:
            tarifas = dict(rev.tarifas)
            if decision is None:
                tarifas.pop(fila_id, None)
            else:
                tarifas[fila_id] = (
                    decision
                    if decision.fecha.strip()
                    else decision.model_copy(update={"fecha": fecha_actual})
                )
            return rev.model_copy(update={"tarifas": tarifas})

        return almacen.actualizar_revision(doc_id, _mutar)

    @app.get("/api/documentos/{doc_id}/exportar")
    def exportar_documento(
        doc_id: str,
        formato: Literal["xlsx", "csv"] = Query(default="xlsx"),
        parte: Literal["ficha", "tarifas"] = Query(default="ficha"),
    ) -> Response:
        _exigir_documento_existente(doc_id)
        res = almacen.leer_resultado(doc_id)
        if res is None:
            raise HTTPException(
                status_code=409,
                detail="El documento aún no tiene un resultado listo para exportar.",
            )
        rev = almacen.leer_revision(doc_id)
        base = _nombre_descarga_seguro(res.archivo, res.id)

        if formato == "xlsx":
            contenido = exportar_excel(res, rev)
            return Response(
                content=contenido,
                media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                headers={
                    "Content-Disposition": f'attachment; filename="{base}_{res.id}.xlsx"'
                },
            )

        texto_csv = exportar_csv(res, rev, parte=parte)
        return Response(
            content=texto_csv.encode("utf-8"),
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="{base}_{res.id}_{parte}.csv"'
            },
        )

    @app.delete("/api/documentos/{doc_id}")
    def eliminar_documento(doc_id: str) -> dict[str, bool]:
        with trabajos_lock:
            trabajo_actual = trabajos.get(doc_id)
            if trabajo_actual is not None and trabajo_actual.estado == "procesando":
                raise HTTPException(
                    status_code=409,
                    detail="No se puede eliminar un documento mientras está en procesamiento.",
                )
            eliminado = almacen.eliminar(doc_id)
            if not eliminado:
                raise HTTPException(status_code=404, detail="Documento no encontrado.")
            trabajos.pop(doc_id, None)
        return {"eliminado": True}

    return app
