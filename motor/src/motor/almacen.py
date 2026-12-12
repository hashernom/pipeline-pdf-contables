"""Persistencia atómica por documento y exportación a Excel y CSV."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import re
import shutil
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

import openpyxl
from openpyxl.styles import Font

from motor import config
from motor.esquemas_app import (
    CampoFicha,
    DecisionCampo,
    DecisionTarifa,
    FilaTarifa,
    ResultadoFicha,
    ResumenDocumento,
    RevisionGuardada,
)

_PATRON_DOC_ID = re.compile(r"^[0-9a-fA-F]{1,64}$")

COLUMNAS_FICHA: tuple[str, ...] = (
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
)

COLUMNAS_TARIFAS: tuple[str, ...] = (
    "id",
    "folio",
    "codigo",
    "actividad",
    "tarifa_por_mil",
    "estado_final",
    "semaforo_original",
    "motivo_original",
    "nota",
)


def ahora_iso() -> str:
    """Devuelve la marca temporal UTC actual en formato ISO-8601 con sufijo Z."""
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def es_doc_id_valido(doc_id: str) -> bool:
    """Valida que `doc_id` sea exclusivamente hexadecimal para prevenir path traversal."""
    return bool(doc_id and _PATRON_DOC_ID.fullmatch(doc_id))


def _escribir_atomico(ruta: Path, payload: bytes | str) -> None:
    """Escribe `payload` en un archivo temporal del mismo directorio y reemplaza atómicamente."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    es_texto = isinstance(payload, str)
    kwargs: dict[str, Any] = {
        "mode": "w" if es_texto else "wb",
        "dir": ruta.parent,
        "prefix": f".{ruta.stem}.",
        "suffix": ".tmp",
        "delete": False,
    }
    if es_texto:
        kwargs["encoding"] = "utf-8"

    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(**kwargs) as fh:
            tmp_path = Path(fh.name)
            fh.write(payload)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, ruta)
    except Exception:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)
        raise


class Almacen:
    """Repositorio en disco organizado por `doc_id` (`sha256[:12]`) con locks y escrituras atómicas."""

    def __init__(self, raiz: Path = config.APP_DATOS) -> None:
        self.raiz = Path(raiz)
        self._locks_guard = threading.Lock()
        self._locks: dict[str, threading.Lock] = {}

    def _lock(self, doc_id: str) -> threading.Lock:
        with self._locks_guard:
            lock = self._locks.get(doc_id)
            if lock is None:
                lock = threading.Lock()
                self._locks[doc_id] = lock
            return lock

    def _carpeta(self, doc_id: str, *, exigir_valido: bool = False) -> Path | None:
        if not es_doc_id_valido(doc_id):
            if exigir_valido:
                raise ValueError(f"Identificador de documento inválido: {doc_id!r}")
            return None
        raiz_res = self.raiz.resolve()
        carpeta = (raiz_res / doc_id).resolve()
        if carpeta.parent != raiz_res:
            if exigir_valido:
                raise ValueError(f"Ruta fuera de la raíz del almacén: {doc_id!r}")
            return None
        return carpeta

    def guardar_pdf(self, data: bytes, nombre: str) -> tuple[str, str, Path, bool]:
        """Persiste `original.pdf` y `meta.json` si no existían, devolviendo `(doc_id, sha256, ruta_pdf, ya_existia)`."""
        sha256 = hashlib.sha256(data).hexdigest()
        doc_id = sha256[:12]
        carpeta = self._carpeta(doc_id, exigir_valido=True)
        assert carpeta is not None
        ruta_pdf = carpeta / "original.pdf"
        ruta_meta = carpeta / "meta.json"
        nombre_limpio = Path(nombre or "documento.pdf").name or "documento.pdf"

        with self._lock(doc_id):
            ya_existia = ruta_pdf.is_file()
            if not ya_existia:
                _escribir_atomico(ruta_pdf, data)
            if not ruta_meta.is_file():
                meta = {
                    "id": doc_id,
                    "sha256": sha256,
                    "archivo": nombre_limpio,
                    "creado_en": ahora_iso(),
                }
                _escribir_atomico(
                    ruta_meta,
                    json.dumps(meta, indent=2, ensure_ascii=False) + "\n",
                )
        return doc_id, sha256, ruta_pdf, ya_existia

    def guardar_resultado(self, doc_id: str, res: ResultadoFicha) -> None:
        """Guarda `resultado.json` atómicamente sin modificar `original.pdf` ni `revision.json`."""
        carpeta = self._carpeta(doc_id, exigir_valido=True)
        assert carpeta is not None
        with self._lock(doc_id):
            _escribir_atomico(carpeta / "resultado.json", res.model_dump_json(indent=2) + "\n")

    def leer_resultado(self, doc_id: str) -> ResultadoFicha | None:
        """Lee `resultado.json` si existe; en caso contrario retorna `None`."""
        carpeta = self._carpeta(doc_id)
        if carpeta is None:
            return None
        ruta = carpeta / "resultado.json"
        with self._lock(doc_id):
            if not ruta.is_file():
                return None
            return ResultadoFicha.model_validate_json(ruta.read_text(encoding="utf-8"))

    def leer_meta(self, doc_id: str) -> dict[str, Any] | None:
        """Lee `meta.json` si existe; en caso contrario retorna `None`."""
        carpeta = self._carpeta(doc_id)
        if carpeta is None:
            return None
        ruta = carpeta / "meta.json"
        with self._lock(doc_id):
            if not ruta.is_file():
                return None
            return json.loads(ruta.read_text(encoding="utf-8"))

    def leer_revision(self, doc_id: str) -> RevisionGuardada:
        """Lee `revision.json` si existe, o devuelve `RevisionGuardada()` vacío."""
        carpeta = self._carpeta(doc_id)
        if carpeta is None:
            return RevisionGuardada()
        ruta = carpeta / "revision.json"
        with self._lock(doc_id):
            if not ruta.is_file():
                return RevisionGuardada()
            return RevisionGuardada.model_validate_json(ruta.read_text(encoding="utf-8"))

    def guardar_revision(self, doc_id: str, rev: RevisionGuardada) -> None:
        """Guarda `revision.json` atómicamente sin alterar `resultado.json`."""
        carpeta = self._carpeta(doc_id, exigir_valido=True)
        assert carpeta is not None
        with self._lock(doc_id):
            _escribir_atomico(carpeta / "revision.json", rev.model_dump_json(indent=2) + "\n")

    def actualizar_revision(
        self,
        doc_id: str,
        mutador: Any,
    ) -> RevisionGuardada:
        """Aplica `mutador(rev)` y persiste `revision.json` bajo el mismo lock por `doc_id`."""
        carpeta = self._carpeta(doc_id, exigir_valido=True)
        assert carpeta is not None
        ruta = carpeta / "revision.json"
        with self._lock(doc_id):
            rev = (
                RevisionGuardada.model_validate_json(ruta.read_text(encoding="utf-8"))
                if ruta.is_file()
                else RevisionGuardada()
            )
            rev_nueva = mutador(rev)
            _escribir_atomico(ruta, rev_nueva.model_dump_json(indent=2) + "\n")
            return rev_nueva

    def ruta_pdf(self, doc_id: str) -> Path | None:
        """Devuelve la ruta a `original.pdf` si existe, o `None`."""
        carpeta = self._carpeta(doc_id)
        if carpeta is None:
            return None
        ruta = carpeta / "original.pdf"
        return ruta if ruta.is_file() else None

    def listar(self, estados_activos: dict[str, str] | None = None) -> list[ResumenDocumento]:
        """Lista todos los documentos ordenados del más reciente al más antiguo por `creado_en`."""
        if not self.raiz.exists():
            return []

        activos = estados_activos or {}
        resumenes: list[ResumenDocumento] = []
        for entry in self.raiz.iterdir():
            if not entry.is_dir() or not es_doc_id_valido(entry.name):
                continue
            doc_id = entry.name
            meta = self.leer_meta(doc_id)
            res = self.leer_resultado(doc_id)
            if meta is None and res is None:
                continue

            rev = self.leer_revision(doc_id)
            sha256 = (meta or {}).get("sha256") or (res.sha256 if res else "")
            archivo = (meta or {}).get("archivo") or (res.archivo if res else "")
            creado_en = (meta or {}).get("creado_en") or (res.creado_en if res else "")

            estado_activo = activos.get(doc_id)
            if estado_activo in ("procesando", "listo", "error"):
                estado_proceso: Literal["procesando", "listo", "error"] = estado_activo  # type: ignore[assignment]
            elif res is not None:
                estado_proceso = "listo"
            else:
                estado_proceso = "error"

            resumenes.append(
                ResumenDocumento(
                    id=doc_id,
                    sha256=sha256,
                    archivo=archivo,
                    creado_en=creado_en,
                    estado_proceso=estado_proceso,
                    diagnostico=res.diagnostico if res else None,
                    ficha_total=len(res.campos) if res else 0,
                    ficha_verdes=(
                        sum(1 for c in res.campos if c.semaforo == "verde") if res else 0
                    ),
                    ficha_revisados=(
                        sum(1 for c in res.campos if c.key in rev.campos) if res else 0
                    ),
                    tarifas_total=len(res.tabla_tarifas.filas) if res else 0,
                    tarifas_verdes=(
                        sum(1 for f in res.tabla_tarifas.filas if f.semaforo == "verde")
                        if res
                        else 0
                    ),
                    tarifas_sin_unidad=(
                        res.tabla_tarifas.filas_sin_unidad if res else 0
                    ),
                    unidad_confirmada=bool(
                        rev.unidad_tarifas and rev.unidad_tarifas.confirmada
                    ),
                )
            )

        resumenes.sort(key=lambda r: (r.creado_en, r.id), reverse=True)
        return resumenes

    def eliminar(self, doc_id: str) -> bool:
        """Elimina la carpeta `raiz / doc_id` de forma segura validando `doc_id` hexadecimal."""
        carpeta = self._carpeta(doc_id)
        if carpeta is None:
            return False
        with self._lock(doc_id):
            if not carpeta.exists():
                return False
            shutil.rmtree(carpeta)
            return True


def _resolver_campo(
    campo: CampoFicha,
    decision: DecisionCampo | None,
) -> list[Any]:
    if decision is not None:
        if decision.estado == "corregido":
            origen = "corregido"
            valor_final = decision.valor if decision.valor is not None else ""
            folio = decision.folio
            cita = decision.cita or ""
            motivo = decision.motivo or campo.motivo_texto
        elif decision.estado == "no_encontrado":
            origen = "no_encontrado"
            valor_final = ""
            folio = decision.folio
            cita = decision.cita or ""
            motivo = decision.motivo or campo.motivo_texto
        else:
            origen = "confirmado"
            valor_final = (
                decision.valor if decision.valor is not None else (campo.valor or "")
            )
            folio = decision.folio if decision.folio is not None else campo.folio
            cita = decision.cita if decision.cita is not None else (campo.cita or "")
            motivo = decision.motivo or campo.motivo_texto
    elif campo.semaforo == "verde":
        origen = "motor_verde"
        valor_final = campo.valor or ""
        folio = campo.folio
        cita = campo.cita or ""
        motivo = campo.motivo_texto
    else:
        origen = "pendiente"
        valor_final = campo.valor or ""
        folio = campo.folio
        cita = campo.cita or ""
        motivo = campo.motivo_texto

    return [
        campo.hoja,
        campo.bloque_nombre,
        campo.nombre,
        campo.key,
        valor_final,
        origen,
        campo.semaforo,
        folio,
        campo.articulo or "",
        cita,
        motivo,
    ]


def _resolver_fila_tarifa(
    fila: FilaTarifa,
    decision: DecisionTarifa | None,
    unidad_confirmada: bool,
) -> list[Any]:
    if decision is not None:
        if decision.estado == "corregido":
            estado_final = "corregido"
        elif decision.estado == "descartada":
            estado_final = "descartada"
        else:
            estado_final = "confirmado"
        actividad = (
            decision.actividad if decision.actividad is not None else fila.actividad
        )
        tarifa = (
            decision.tarifa_por_mil
            if decision.tarifa_por_mil is not None
            else fila.tarifa_por_mil
        )
        nota = decision.nota
    else:
        if unidad_confirmada and fila.motivo_codigo == "fila_sin_unidad":
            estado_final = "confirmado_unidad"
        elif fila.semaforo == "verde":
            estado_final = "verde"
        else:
            estado_final = "pendiente"
        actividad = fila.actividad
        tarifa = fila.tarifa_por_mil
        nota = ""

    return [
        fila.id,
        fila.folio,
        fila.codigo,
        actividad,
        tarifa,
        estado_final,
        fila.semaforo,
        fila.motivo_texto or fila.motivo_codigo,
        nota,
    ]


def _filas_ficha(res: ResultadoFicha, rev: RevisionGuardada) -> list[list[Any]]:
    return [_resolver_campo(c, rev.campos.get(c.key)) for c in res.campos]


def _filas_tarifas(res: ResultadoFicha, rev: RevisionGuardada) -> list[list[Any]]:
    unidad_confirmada = bool(rev.unidad_tarifas and rev.unidad_tarifas.confirmada)
    return [
        _resolver_fila_tarifa(f, rev.tarifas.get(f.id), unidad_confirmada)
        for f in res.tabla_tarifas.filas
    ]


def exportar_excel(res: ResultadoFicha, rev: RevisionGuardada) -> bytes:
    """Genera un libro Excel (.xlsx) en memoria con las hojas `Resumen`, `Ficha ICA` y `Tabla de tarifas`."""
    wb = openpyxl.Workbook()
    ws_resumen = wb.active
    assert ws_resumen is not None
    ws_resumen.title = "Resumen"

    negrita = Font(bold=True)
    ws_resumen.append(["Concepto", "Valor"])
    for celda in ws_resumen[1]:
        celda.font = negrita

    unidad_confirmada = bool(rev.unidad_tarifas and rev.unidad_tarifas.confirmada)
    filas_resumen = [
        ("Archivo", res.archivo),
        ("ID", res.id),
        ("SHA-256", res.sha256),
        ("Fecha", res.creado_en),
        ("Estado diagnóstico", res.diagnostico.estado),
        ("Páginas totales", res.diagnostico.paginas_total),
        ("Páginas digitales", res.diagnostico.digital),
        ("Páginas con capa OCR", res.diagnostico.capa_ocr),
        ("Páginas con texto corrupto", res.diagnostico.texto_corrupto),
        ("Páginas escaneadas", res.diagnostico.escaneada),
        ("Páginas vacías", res.diagnostico.vacia),
        ("Menciones ICA", res.diagnostico.menciones_ica),
        ("Parece ICA", "Sí" if res.diagnostico.parece_ica else "No"),
        ("Versión regla verde", res.version_verde),
        ("Versión tabla de tarifas", res.version_tarifas),
        ("Campos totales en ficha", len(res.campos)),
        ("Campos verdes (motor)", sum(1 for c in res.campos if c.semaforo == "verde")),
        ("Campos revisados", sum(1 for c in res.campos if c.key in rev.campos)),
        ("Bloques con error", len(res.bloques_error)),
        ("Filas de tarifas", len(res.tabla_tarifas.filas)),
        (
            "Tarifas verdes (motor)",
            sum(1 for f in res.tabla_tarifas.filas if f.semaforo == "verde"),
        ),
        ("Tarifas sin unidad", res.tabla_tarifas.filas_sin_unidad),
        ("Unidad de tarifas confirmada", "Sí" if unidad_confirmada else "No"),
    ]
    for concepto, valor in filas_resumen:
        ws_resumen.append([concepto, valor])

    ws_ficha = wb.create_sheet("Ficha ICA")
    ws_ficha.append(list(COLUMNAS_FICHA))
    for celda in ws_ficha[1]:
        celda.font = negrita
    for fila in _filas_ficha(res, rev):
        ws_ficha.append(fila)

    ws_tarifas = wb.create_sheet("Tabla de tarifas")
    ws_tarifas.append(list(COLUMNAS_TARIFAS))
    for celda in ws_tarifas[1]:
        celda.font = negrita
    for fila in _filas_tarifas(res, rev):
        ws_tarifas.append(fila)

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def exportar_csv(
    res: ResultadoFicha,
    rev: RevisionGuardada,
    parte: Literal["ficha", "tarifas"],
) -> str:
    """Genera un CSV UTF-8 con BOM (`\\ufeff`) para `ficha` o `tarifas` respetando prioridades humanas."""
    if parte == "ficha":
        cabeceras = COLUMNAS_FICHA
        filas = _filas_ficha(res, rev)
    elif parte == "tarifas":
        cabeceras = COLUMNAS_TARIFAS
        filas = _filas_tarifas(res, rev)
    else:
        raise ValueError(f"Parte de exportación desconocida: {parte!r}")

    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(cabeceras)
    for fila in filas:
        writer.writerow(["" if v is None else v for v in fila])
    return "\ufeff" + buf.getvalue()
