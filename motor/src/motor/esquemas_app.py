"""Contrato compartido JSON (Pydantic v2, snake_case) para la app de producción."""

from __future__ import annotations

from typing import Literal, Self

from pydantic import BaseModel, Field, model_validator

from motor import config


class Caja(BaseModel):
    """Rectángulo en puntos PDF con origen arriba-izquierda a escala 1 (`page.rect`)."""

    x: float
    y: float
    w: float
    h: float


class MencionSospechosa(BaseModel):
    """Mención candidata detectada en el PDF para guiar la revisión humana."""

    folio: int
    extracto: str
    caja: Caja | None = None


class PaginaInfo(BaseModel):
    """Clasificación y conteo de texto por página del PDF."""

    n: int
    tipo: Literal["digital", "capa_ocr", "texto_corrupto", "escaneada", "vacia"]
    chars: int = 0


class DiagnosticoPdf(BaseModel):
    """Resultado de la compuerta de entrada sobre la calidad de texto e ICA del PDF."""

    estado: Literal["apto", "parcial", "requiere_ocr"]
    paginas_total: int
    digital: int
    capa_ocr: int
    texto_corrupto: int
    escaneada: int
    vacia: int
    menciones_ica: int
    parece_ica: bool


class CampoFicha(BaseModel):
    """Valor extraído y verificado de una variable de la ficha."""

    key: str
    hoja: str
    bloque_key: str
    bloque_nombre: str
    nombre: str
    tipo: Literal["si_no", "numero", "texto_libre"]
    criterio: str
    valor: str | None = None
    semaforo: Literal["verde", "amarillo", "sin_extraccion"] = "sin_extraccion"
    motivo_codigo: str = ""
    motivo_texto: str = ""
    articulo: str | None = None
    folio: int | None = None
    cita: str | None = None
    caja: Caja | None = None
    mencion: MencionSospechosa | None = None


class BloqueError(BaseModel):
    """Error de extracción de un bloque específico sin abortar el resto de la ficha."""

    bloque_key: str
    bloque_nombre: str
    detalle: str


class FilaTarifa(BaseModel):
    """Fila extraída y verificada de la tabla de tarifas de ICA."""

    id: str
    folio: int
    codigo: str
    actividad: str
    tarifa_por_mil: str
    semaforo: Literal["verde", "amarillo"]
    motivo_codigo: str = ""
    motivo_texto: str = ""
    caja: Caja | None = None


class TablaTarifasResumen(BaseModel):
    """Resumen de la tabla de tarifas extraída de un acuerdo."""

    paginas: list[int] = Field(default_factory=list)
    motivo: str = ""
    filas: list[FilaTarifa] = Field(default_factory=list)
    filas_sin_unidad: int = 0
    folio_encabezado: int | None = None


class ResultadoFicha(BaseModel):
    """Resultado completo del procesamiento de un PDF en la aplicación."""

    id: str
    sha256: str
    archivo: str
    creado_en: str
    version_verde: str = config.VERSION_VERDE
    version_tarifas: str = config.VERSION_TARIFAS
    diagnostico: DiagnosticoPdf
    paginas: list[PaginaInfo] = Field(default_factory=list)
    campos: list[CampoFicha] = Field(default_factory=list)
    bloques_error: list[BloqueError] = Field(default_factory=list)
    tabla_tarifas: TablaTarifasResumen = Field(default_factory=TablaTarifasResumen)


class DecisionCampo(BaseModel):
    """Decisión de revisión humana sobre un campo de la ficha."""

    estado: Literal["confirmado", "corregido", "no_encontrado"]
    valor: str | None = None
    folio: int | None = None
    cita: str | None = None
    caja: Caja | None = None
    motivo: str = ""
    fecha: str = ""

    @model_validator(mode="after")
    def _validar_correccion_con_evidencia(self) -> Self:
        """Exige folio >= 1 y cita literal no vacía cuando el estado es corregido."""
        if self.estado == "corregido":
            if self.folio is None or self.folio < 1 or not (self.cita or "").strip():
                raise ValueError(
                    "Una corrección (estado='corregido') exige folio >= 1 y una cita literal no vacía."
                )
        return self


class DecisionTarifa(BaseModel):
    """Decisión de revisión humana sobre una fila de la tabla de tarifas."""

    estado: Literal["confirmado", "corregido", "descartada"]
    tarifa_por_mil: str | None = None
    actividad: str | None = None
    nota: str = ""
    fecha: str = ""


class ConfirmacionUnidad(BaseModel):
    """Confirmación explícita de la unidad (por mil) de la tabla de tarifas."""

    confirmada: bool
    folio_encabezado: int | None = None
    fecha: str = ""


class RevisionGuardada(BaseModel):
    """Estado persistido de las decisiones de revisión para un documento."""

    campos: dict[str, DecisionCampo] = Field(default_factory=dict)
    tarifas: dict[str, DecisionTarifa] = Field(default_factory=dict)
    unidad_tarifas: ConfirmacionUnidad | None = None


class EventoProgreso(BaseModel):
    """Evento SSE emitido durante el procesamiento de un PDF."""

    etapa: str
    mensaje: str
    actual: int = 0
    total: int = 0
    estado: Literal["en_curso", "listo", "error"] = "en_curso"


class ResumenDocumento(BaseModel):
    """Resumen de un documento almacenado para el listado principal."""

    id: str
    sha256: str
    archivo: str
    creado_en: str
    estado_proceso: Literal["procesando", "listo", "error"]
    diagnostico: DiagnosticoPdf | None = None
    ficha_total: int = 0
    ficha_verdes: int = 0
    ficha_revisados: int = 0
    tarifas_total: int = 0
    tarifas_verdes: int = 0
    tarifas_sin_unidad: int = 0
    unidad_confirmada: bool = False


class EstadoSalud(BaseModel):
    """Estado de salud del servicio backend y configuración del motor."""

    ok: bool
    proveedor: str
    tiene_clave: bool
    version_verde: str
    version_tarifas: str
