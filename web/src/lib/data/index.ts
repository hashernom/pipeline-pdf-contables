import type {
  ConfirmacionUnidad,
  DecisionCampo,
  DecisionTarifa,
  DetalleDocumento,
  EstadoSalud,
  EventoProgreso,
  RespuestaSubida,
  ResumenDocumento,
  RevisionGuardada,
} from "@/lib/types";

const API_BASE = (process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");

export class ErrorApi extends Error {
  status: number;

  constructor(status: number, mensaje: string) {
    super(mensaje);
    this.name = "ErrorApi";
    this.status = status;
  }
}

export function apiUrl(ruta: string): string {
  const path = ruta.startsWith("/") ? ruta : `/${ruta}`;
  return `${API_BASE}${path}`;
}

async function fetchJson<T>(ruta: string, init?: RequestInit): Promise<T> {
  const res = await fetch(apiUrl(ruta), {
    cache: "no-store",
    ...init,
  });
  if (!res.ok) {
    let mensaje = res.statusText || `Error HTTP ${res.status}`;
    try {
      const cuerpo = (await res.json()) as { detail?: unknown };
      if (typeof cuerpo?.detail === "string" && cuerpo.detail.trim()) {
        mensaje = cuerpo.detail;
      } else if (Array.isArray(cuerpo?.detail)) {
        const mensajes = cuerpo.detail
          .map((item) => {
            if (typeof item === "string") return item.trim();
            if (
              item &&
              typeof item === "object" &&
              "msg" in item &&
              typeof (item as { msg?: unknown }).msg === "string"
            ) {
              return (item as { msg: string }).msg.trim();
            }
            return "";
          })
          .filter(Boolean);
        if (mensajes.length > 0) {
          mensaje = mensajes.join("; ");
        }
      }
    } catch {
      // Respuesta sin JSON válido; se conserva el texto de estado HTTP.
    }
    throw new ErrorApi(res.status, mensaje);
  }
  return (await res.json()) as T;
}

export function obtenerSalud(): Promise<EstadoSalud> {
  return fetchJson<EstadoSalud>("/api/salud");
}

export function listarDocumentos(): Promise<ResumenDocumento[]> {
  return fetchJson<ResumenDocumento[]>("/api/documentos");
}

export function subirDocumento(archivo: File, reprocesar = false): Promise<RespuestaSubida> {
  const form = new FormData();
  form.append("archivo", archivo);
  const query = reprocesar ? "?reprocesar=true" : "";
  return fetchJson<RespuestaSubida>(`/api/documentos${query}`, {
    method: "POST",
    body: form,
  });
}

export function obtenerDocumento(id: string): Promise<DetalleDocumento> {
  return fetchJson<DetalleDocumento>(`/api/documentos/${encodeURIComponent(id)}`);
}

export function urlPdf(id: string): string {
  return apiUrl(`/api/documentos/${encodeURIComponent(id)}/pdf`);
}

export function suscribirProgreso(
  id: string,
  onEvento: (ev: EventoProgreso) => void,
  onError?: (err: Event) => void,
): () => void {
  const es = new EventSource(apiUrl(`/api/documentos/${encodeURIComponent(id)}/progreso`));
  let cerrado = false;

  const cerrar = () => {
    if (cerrado) return;
    cerrado = true;
    es.close();
  };

  es.addEventListener("progreso", (ev: MessageEvent) => {
    try {
      const dato = JSON.parse(ev.data) as EventoProgreso;
      onEvento(dato);
      if (dato.estado === "listo" || dato.estado === "error") {
        cerrar();
      }
    } catch {
      // Ignora tramas no JSON sin cortar la suscripción activa.
    }
  });

  es.onerror = (err) => {
    if (cerrado) return;
    onError?.(err);
  };

  return cerrar;
}

export function guardarDecisiones(
  id: string,
  campos: Record<string, DecisionCampo | null>,
): Promise<RevisionGuardada> {
  return fetchJson<RevisionGuardada>(`/api/documentos/${encodeURIComponent(id)}/decisiones`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ campos }),
  });
}

export function confirmarUnidadTabla(
  id: string,
  body: ConfirmacionUnidad,
): Promise<RevisionGuardada> {
  return fetchJson<RevisionGuardada>(
    `/api/documentos/${encodeURIComponent(id)}/tarifas/confirmar-unidad`,
    {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    },
  );
}

export function guardarDecisionTarifa(
  id: string,
  filaId: string,
  decision: DecisionTarifa | null,
): Promise<RevisionGuardada> {
  return fetchJson<RevisionGuardada>(
    `/api/documentos/${encodeURIComponent(id)}/tarifas/${encodeURIComponent(filaId)}`,
    {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(decision),
    },
  );
}

export function reintentarDocumento(
  id: string,
  completo = false,
): Promise<{ id: string; estado: string }> {
  const query = completo ? "?completo=true" : "";
  return fetchJson<{ id: string; estado: string }>(
    `/api/documentos/${encodeURIComponent(id)}/reintentar${query}`,
    {
      method: "POST",
    },
  );
}

export function urlExportar(
  id: string,
  formato: "xlsx" | "csv",
  parte: "ficha" | "tarifas" = "ficha",
): string {
  const params = new URLSearchParams({ formato, parte });
  return apiUrl(`/api/documentos/${encodeURIComponent(id)}/exportar?${params.toString()}`);
}

export function eliminarDocumento(id: string): Promise<{ eliminado: boolean }> {
  return fetchJson<{ eliminado: boolean }>(`/api/documentos/${encodeURIComponent(id)}`, {
    method: "DELETE",
  });
}
