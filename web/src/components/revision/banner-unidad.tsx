"use client";

import { CheckCheck, Eye, TriangleAlert, Undo2 } from "lucide-react";
import type { ConfirmacionUnidad } from "@/lib/types";
import { formatEntero } from "@/lib/format";
import { Boton, cx } from "@/components/ui/base";

interface BannerUnidadProps {
  filasSinUnidad: number;
  folioEncabezado: number | null;
  confirmacion: ConfirmacionUnidad | null;
  guardando?: boolean;
  onVerEncabezado: (folio: number) => void;
  onConfirmarUnidad: (confirmada: boolean, folioEncabezado: number | null) => void;
}

export function BannerUnidad({
  filasSinUnidad,
  folioEncabezado,
  confirmacion,
  guardando = false,
  onVerEncabezado,
  onConfirmarUnidad,
}: BannerUnidadProps) {
  if (filasSinUnidad <= 0) return null;

  const confirmada = Boolean(confirmacion?.confirmada);
  const folioRef = confirmacion?.folio_encabezado ?? folioEncabezado;

  return (
    <div
      role="status"
      className={cx(
        "border-b px-3.5 py-3 text-xs",
        confirmada
          ? "border-verde-line bg-verde-bg/55 text-ink"
          : "border-ambar-line bg-ambar-bg/65 text-ink",
      )}
    >
      <div className="flex items-start gap-2.5">
        {confirmada ? (
          <CheckCheck className="mt-0.5 size-4 shrink-0 text-verde" aria-hidden />
        ) : (
          <TriangleAlert className="mt-0.5 size-4 shrink-0 text-ambar" aria-hidden />
        )}
        <div className="min-w-0 flex-1">
          {confirmada ? (
            <>
              <p className="font-semibold text-verde">
                Unidad en por mil confirmada para{" "}
                <span className="cifra">{formatEntero(filasSinUnidad)}</span>{" "}
                {filasSinUnidad === 1 ? "fila" : "filas"}
              </p>
              <p className="mt-0.5 text-ink-2">
                Las filas que tenían código, actividad y número verificados sin unidad explícita quedan aprobadas en por mil (‰).
              </p>
            </>
          ) : (
            <>
              <p className="font-semibold text-ambar">
                <span className="cifra">{formatEntero(filasSinUnidad)}</span>{" "}
                {filasSinUnidad === 1
                  ? "fila sin unidad explícita en el encabezado"
                  : "filas sin unidad explícita en el encabezado"}
              </p>
              <p className="mt-0.5 text-ink-2">
                Tienen código, actividad y número verificados, pero la tabla no declara si está en por mil (‰) o porcentaje. Comprueba el encabezado antes de confirmar el lote.
              </p>
            </>
          )}

          <div className="mt-2.5 flex flex-wrap items-center gap-2">
            {folioRef !== null && folioRef >= 1 && (
              <Boton
                tamano="sm"
                variante="secundario"
                onClick={() => onVerEncabezado(folioRef)}
              >
                <Eye className="size-3.5 text-sello" aria-hidden />
                Ver encabezado en f. {folioRef}
              </Boton>
            )}
            {confirmada ? (
              <Boton
                tamano="sm"
                variante="fantasma"
                disabled={guardando}
                onClick={() => onConfirmarUnidad(false, folioRef)}
              >
                <Undo2 className="size-3.5" aria-hidden />
                Deshacer confirmación
              </Boton>
            ) : (
              <Boton
                tamano="sm"
                variante="primario"
                disabled={guardando}
                onClick={() => onConfirmarUnidad(true, folioRef)}
              >
                <CheckCheck className="size-3.5" aria-hidden />
                Confirmar {formatEntero(filasSinUnidad)}{" "}
                {filasSinUnidad === 1 ? "fila" : "filas"} en por mil
              </Boton>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
