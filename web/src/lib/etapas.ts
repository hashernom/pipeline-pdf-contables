import type { EstadoDiagnostico, Semaforo, SemaforoCampo } from "@/lib/types";

export const SEMAFORO_CAMPO: Record<
  SemaforoCampo,
  { nombre: string; accion: string; tono: "verde" | "ambar" | "neutro" }
> = {
  verde: {
    nombre: "Verificado",
    accion: "Comprobado por código",
    tono: "verde",
  },
  amarillo: {
    nombre: "Por revisar",
    accion: "Confirmar o corregir",
    tono: "ambar",
  },
  sin_extraccion: {
    nombre: "Sin extracción",
    accion: "Revisar si existe en el acuerdo",
    tono: "neutro",
  },
};

export const DIAGNOSTICO: Record<EstadoDiagnostico, { nombre: string; descripcion: string }> = {
  apto: {
    nombre: "Digital",
    descripcion: "PDF con texto digital legible para extracción y verificación.",
  },
  parcial: {
    nombre: "Parcial",
    descripcion: "Combina páginas digitales con páginas escaneadas o con capa OCR.",
  },
  requiere_ocr: {
    nombre: "Requiere OCR",
    descripcion: "Sin texto digital utilizable; requiere OCR previo antes de extraer.",
  },
};

export const HOJAS_ICA = ["Elementos del tributo", "Actividades No Sujetas"] as const;

/** Compatibilidad con `components/ui/marcas.tsx`. */
export const SEMAFORO: Record<Semaforo, { nombre: string; accion: string }> = {
  rojo: { nombre: "Rojo", accion: "Corrección manual" },
  amarillo: { nombre: "Amarillo", accion: "Revisión obligatoria" },
  verde: { nombre: "Verde", accion: "Confirmación rápida" },
};
