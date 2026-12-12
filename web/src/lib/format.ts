import type { CampoFicha } from "@/lib/types";

const MESES_CORTOS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];

export function formatEntero(n: number): string {
  return n.toLocaleString("es-CO");
}

/** Formatea una fecha ISO en formato corto es-CO estable entre servidor y cliente (ej. "12 dic 2026"). */
export function formatFecha(iso: string | null | undefined): string {
  if (!iso) return "—";
  const m = iso.match(/^(\d{4})-(\d{2})-(\d{2})/);
  if (!m) return iso;
  const [, y, mes, d] = m;
  const mesNombre = MESES_CORTOS[Number(mes) - 1];
  if (!mesNombre) return iso;
  return `${Number(d)} ${mesNombre} ${y}`;
}

export function formatPorMil(v: string | null | undefined): string {
  if (v === null || v === undefined) return "—";
  const limpio = v.trim();
  if (!limpio) return "—";
  return limpio.endsWith("‰") ? limpio : `${limpio} ‰`;
}

export function formatValorCampo(
  v: string | null | undefined,
  tipo?: CampoFicha["tipo"],
): string {
  if (v === null || v === undefined) return "Sin dato";
  const limpio = v.trim();
  if (!limpio) return "Sin dato";

  if (!tipo || tipo === "si_no") {
    const norm = limpio.toLowerCase();
    if (norm === "si" || norm === "sí") return "Sí";
    if (norm === "no") return "No";
    if (norm === "no_aplica") return "No aplica";
  }

  return limpio;
}
