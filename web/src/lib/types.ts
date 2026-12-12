// Contrato TypeScript del frontend contra la API FastAPI
// (`motor/src/motor/esquemas_app.py` y `motor/src/motor/api.py`, snake_case 1:1).

export type SemaforoCampo = "verde" | "amarillo" | "sin_extraccion";

export type SemaforoTarifa = "verde" | "amarillo";

export type EstadoDiagnostico = "apto" | "parcial" | "requiere_ocr";

export type TipoPagina = "digital" | "capa_ocr" | "texto_corrupto" | "escaneada" | "vacia";

export type EstadoProceso = "procesando" | "listo" | "error";

/** Compatibilidad con componentes UI compartidos (`ui/marcas.tsx`). */
export type Semaforo = "verde" | "amarillo" | "rojo";
export type ResultadoCheck = "pasa" | "alerta" | "falla" | "no_aplica";

/** Rectángulo en puntos PDF con origen arriba-izquierda a escala 1 (`page.rect`). */
export interface Caja {
  x: number;
  y: number;
  w: number;
  h: number;
}

export interface MencionSospechosa {
  folio: number;
  extracto: string;
  caja: Caja | null;
}

export interface PaginaInfo {
  n: number;
  tipo: TipoPagina;
  chars: number;
}

export interface DiagnosticoPdf {
  estado: EstadoDiagnostico;
  paginas_total: number;
  digital: number;
  capa_ocr: number;
  texto_corrupto: number;
  escaneada: number;
  vacia: number;
  menciones_ica: number;
  parece_ica: boolean;
}

export interface CampoFicha {
  key: string;
  hoja: string;
  bloque_key: string;
  bloque_nombre: string;
  nombre: string;
  tipo: "si_no" | "numero" | "texto_libre";
  criterio: string;
  valor: string | null;
  semaforo: SemaforoCampo;
  motivo_codigo: string;
  motivo_texto: string;
  articulo: string | null;
  folio: number | null;
  cita: string | null;
  caja: Caja | null;
  mencion: MencionSospechosa | null;
}

export interface BloqueError {
  bloque_key: string;
  bloque_nombre: string;
  detalle: string;
}

export interface FilaTarifa {
  id: string;
  folio: number;
  codigo: string;
  actividad: string;
  tarifa_por_mil: string;
  semaforo: SemaforoTarifa;
  motivo_codigo: string;
  motivo_texto: string;
  caja: Caja | null;
}

export interface TablaTarifasResumen {
  paginas: number[];
  motivo: string;
  filas: FilaTarifa[];
  filas_sin_unidad: number;
  folio_encabezado: number | null;
}

export interface ResultadoFicha {
  id: string;
  sha256: string;
  archivo: string;
  creado_en: string;
  version_verde: string;
  version_tarifas: string;
  diagnostico: DiagnosticoPdf;
  paginas: PaginaInfo[];
  campos: CampoFicha[];
  bloques_error: BloqueError[];
  tabla_tarifas: TablaTarifasResumen;
}

export interface DecisionCampo {
  estado: "confirmado" | "corregido" | "no_encontrado";
  valor?: string | null;
  folio?: number | null;
  cita?: string | null;
  caja?: Caja | null;
  motivo?: string;
  fecha?: string;
}

export interface DecisionTarifa {
  estado: "confirmado" | "corregido" | "descartada";
  tarifa_por_mil?: string | null;
  actividad?: string | null;
  nota?: string;
  fecha?: string;
}

export interface ConfirmacionUnidad {
  confirmada: boolean;
  folio_encabezado?: number | null;
  fecha?: string;
}

export interface RevisionGuardada {
  campos: Record<string, DecisionCampo>;
  tarifas: Record<string, DecisionTarifa>;
  unidad_tarifas: ConfirmacionUnidad | null;
}

export interface EventoProgreso {
  etapa: string;
  mensaje: string;
  actual: number;
  total: number;
  estado: "en_curso" | "listo" | "error";
}

export interface ResumenDocumento {
  id: string;
  sha256: string;
  archivo: string;
  creado_en: string;
  estado_proceso: EstadoProceso;
  diagnostico: DiagnosticoPdf | null;
  ficha_total: number;
  ficha_verdes: number;
  ficha_revisados: number;
  tarifas_total: number;
  tarifas_verdes: number;
  tarifas_sin_unidad: number;
  unidad_confirmada: boolean;
}

export interface EstadoSalud {
  ok: boolean;
  proveedor: string;
  tiene_clave: boolean;
  version_verde: string;
  version_tarifas: string;
}

export interface DetalleDocumento {
  id: string;
  archivo: string;
  estado_proceso: EstadoProceso;
  error: string | null;
  resultado: ResultadoFicha | null;
  revision: RevisionGuardada;
}

export interface RespuestaSubida {
  id: string;
  estado: "procesando" | "listo";
  ya_existia: boolean;
}
