"use client";

import { Check, Loader2, OctagonX, RotateCcw } from "lucide-react";
import type { EventoProgreso } from "@/lib/types";
import { Avance, Boton, BotonLink, Encabezado, Hoja, cx } from "@/components/ui/base";

interface ProgresoExtraccionProps {
  archivo: string;
  evento: EventoProgreso | null;
  error: string | null;
  onReintentar: () => void;
  reintentando?: boolean;
}

interface EtapaVisual {
  id: string;
  titulo: string;
  detalle?: string;
}

function indiceEtapaActiva(evento: EventoProgreso | null): number {
  if (!evento) return 0;
  if (evento.estado === "listo" || evento.etapa === "listo") return 5;
  switch (evento.etapa) {
    case "diagnostico":
      return 0;
    case "bloques":
      if (evento.total > 0 && evento.actual >= evento.total) return 2;
      return 1;
    case "verificacion":
      return 2;
    case "tarifas":
      return 3;
    case "cajas":
      return 4;
    default:
      return 0;
  }
}

function calcularPorcentaje(evento: EventoProgreso): number {
  if (evento.estado === "listo" || evento.etapa === "listo") return 100;
  switch (evento.etapa) {
    case "diagnostico":
      return 8;
    case "bloques": {
      if (evento.total <= 0) return 15;
      const fraccion = Math.min(1, Math.max(0, evento.actual / evento.total));
      return 15 + Math.round(fraccion * 55);
    }
    case "verificacion":
      return 74;
    case "tarifas":
      return 82;
    case "cajas":
      return 92;
    default:
      return 0;
  }
}

function construirEtapas(evento: EventoProgreso | null, activa: number): EtapaVisual[] {
  const bloqueLabel = (() => {
    if (evento?.etapa === "bloques") {
      if (evento.total > 0) {
        return `Extracción de bloques (${evento.actual}/${evento.total})`;
      }
      return "Extracción de bloques (sin clave API)";
    }
    if (activa > 1) return "Extracción de bloques";
    return "Extracción de bloques (0/15)";
  })();

  return [
    { id: "diagnostico", titulo: "Diagnóstico de páginas" },
    { id: "bloques", titulo: bloqueLabel },
    { id: "verificacion", titulo: "Verificación verde-v7" },
    { id: "tarifas", titulo: "Tabla de tarifas v6" },
    { id: "cajas", titulo: "Ubicación de citas en PDF" },
  ];
}

export function ProgresoExtraccion({
  archivo,
  evento,
  error,
  onReintentar,
  reintentando = false,
}: ProgresoExtraccionProps) {
  const mensajeError = error ?? (evento?.estado === "error" ? evento.mensaje : null);
  const activa = indiceEtapaActiva(evento);
  const etapas = construirEtapas(evento, activa);
  const mostrarBarra = Boolean(evento && evento.total > 0 && !mensajeError);
  const porcentaje = evento ? calcularPorcentaje(evento) : 0;

  return (
    <div className="grid grid-cols-1 gap-6">
      <Encabezado
        titulo={archivo || "Procesando acuerdo"}
        descripcion={
          mensajeError
            ? "El procesamiento se detuvo antes de completar la ficha."
            : "El motor analiza las páginas, extrae los bloques del ICA y comprueba cada cita contra el PDF."
        }
        acciones={
          <BotonLink href="/" variante="fantasma" tamano="sm">
            Volver a portada
          </BotonLink>
        }
      />

      <Hoja className="p-5 sm:p-6">
        <div className="space-y-6">
          <ol className="grid grid-cols-1 gap-2 sm:grid-cols-5" aria-label="Etapas de procesamiento">
            {etapas.map((etapa, idx) => {
              const completada = !mensajeError && idx < activa;
              const enCurso = !mensajeError && idx === activa;
              const fallida = Boolean(mensajeError && idx === activa);

              return (
                <li
                  key={etapa.id}
                  className={cx(
                    "flex items-start gap-2.5 rounded-md border px-3 py-2.5 text-xs transition-colors",
                    completada && "border-verde-line bg-verde-bg/60 text-verde",
                    enCurso && "border-rail bg-paper text-ink",
                    fallida && "border-rojo-line bg-rojo-bg text-rojo",
                    !completada && !enCurso && !fallida && "border-line bg-sheet text-ink-3",
                  )}
                >
                  <span className="mt-0.5 shrink-0" aria-hidden>
                    {completada ? (
                      <Check className="size-3.5 text-verde" strokeWidth={2.5} />
                    ) : enCurso ? (
                      <Loader2 className="size-3.5 animate-spin text-rail" />
                    ) : fallida ? (
                      <OctagonX className="size-3.5 text-rojo" />
                    ) : (
                      <span className="cifra inline-flex size-3.5 items-center justify-center rounded-full border border-line-strong text-[0.625rem] font-semibold">
                        {idx + 1}
                      </span>
                    )}
                  </span>
                  <span className="min-w-0">
                    <span className="block font-semibold leading-snug">{etapa.titulo}</span>
                    <span className="mt-0.5 block text-2xs opacity-85">
                      {completada ? "Completada" : enCurso ? "En curso" : fallida ? "Detenida" : "Pendiente"}
                    </span>
                  </span>
                </li>
              );
            })}
          </ol>

          {mostrarBarra && (
            <div className="space-y-2 border-t border-line pt-4">
              <div className="flex items-baseline justify-between gap-4">
                <p className="text-[0.8125rem] font-medium text-ink">
                  {evento?.mensaje || "Procesando documento…"}
                </p>
                <span className="cifra shrink-0 text-xs font-semibold text-ink">
                  {porcentaje} %
                </span>
              </div>
              <Avance valor={porcentaje} total={100} tono={porcentaje === 100 ? "verde" : "rail"} />
              {evento?.etapa === "bloques" && evento.total > 0 && (
                <p className="cifra text-xs text-ink-3">
                  Bloques procesados: {evento.actual} de {evento.total} (
                  {Math.round((evento.actual / evento.total) * 100)} %)
                </p>
              )}
            </div>
          )}

          {!mostrarBarra && !mensajeError && (
            <div role="status" className="flex items-center gap-2.5 border-t border-line pt-4 text-[0.8125rem] text-ink-2">
              <Loader2 className="size-4 shrink-0 animate-spin text-rail" aria-hidden />
              <span>{evento?.mensaje || "Conectando con el progreso del motor…"}</span>
            </div>
          )}

          {mensajeError && (
            <div
              role="alert"
              className="flex flex-wrap items-start justify-between gap-4 rounded-md border border-rojo-line bg-rojo-bg p-4 text-[0.8125rem]"
            >
              <div className="flex min-w-0 flex-1 items-start gap-2.5">
                <OctagonX className="mt-0.5 size-4 shrink-0 text-rojo" aria-hidden />
                <div className="min-w-0">
                  <p className="font-semibold text-rojo">No se pudo completar la extracción</p>
                  <p className="mt-1 max-w-[68ch] text-ink">{mensajeError}</p>
                </div>
              </div>
              <Boton variante="primario" onClick={onReintentar} disabled={reintentando}>
                <RotateCcw className={cx("size-3.5", reintentando && "animate-spin")} aria-hidden />
                {reintentando ? "Reintentando…" : "Reintentar"}
              </Boton>
            </div>
          )}
        </div>
      </Hoja>
    </div>
  );
}
