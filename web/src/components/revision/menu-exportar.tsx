"use client";

import { useEffect, useRef, useState } from "react";
import { ChevronDown, Download, FileSpreadsheet, FileText, TriangleAlert } from "lucide-react";
import { urlExportar } from "@/lib/data";
import { formatEntero } from "@/lib/format";
import { Boton, cx } from "@/components/ui/base";

export function MenuExportar({
  docId,
  pendientesFicha,
  pendientesTarifas,
}: {
  docId: string;
  pendientesFicha: number;
  pendientesTarifas: number;
}) {
  const [abierto, setAbierto] = useState(false);
  const contRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!abierto) return;
    const onPointerDown = (e: PointerEvent) => {
      if (contRef.current && !contRef.current.contains(e.target as Node)) {
        setAbierto(false);
      }
    };
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setAbierto(false);
      }
    };
    window.addEventListener("pointerdown", onPointerDown);
    window.addEventListener("keydown", onKeyDown);
    return () => {
      window.removeEventListener("pointerdown", onPointerDown);
      window.removeEventListener("keydown", onKeyDown);
    };
  }, [abierto]);

  const totalPendientes = pendientesFicha + pendientesTarifas;

  return (
    <div ref={contRef} className="relative">
      <Boton
        tamano="sm"
        variante="primario"
        aria-expanded={abierto}
        aria-haspopup="menu"
        onClick={() => setAbierto((v) => !v)}
      >
        <Download className="size-3.5" aria-hidden />
        Exportar
        <ChevronDown
          className={cx("size-3.5 transition-transform duration-150", abierto && "rotate-180")}
          aria-hidden
        />
      </Boton>

      {abierto && (
        <div
          role="menu"
          aria-label="Opciones de exportación"
          className="aparece absolute right-0 top-full z-40 mt-1.5 w-76 rounded-md border border-line bg-sheet p-1.5 text-ink shadow-pop"
        >
          {totalPendientes > 0 && (
            <div className="mb-1.5 flex items-start gap-2 rounded-sm border border-ambar-line bg-ambar-bg/65 px-2.5 py-2 text-2xs text-ambar">
              <TriangleAlert className="mt-0.5 size-3.5 shrink-0" aria-hidden />
              <span className="leading-snug text-ink-2">
                Aún hay{" "}
                <span className="cifra font-semibold text-ink">
                  {formatEntero(pendientesFicha)}
                </span>{" "}
                campos de ficha y{" "}
                <span className="cifra font-semibold text-ink">
                  {formatEntero(pendientesTarifas)}
                </span>{" "}
                tarifas sin revisar. Igual puedes descargar el avance actual.
              </span>
            </div>
          )}

          <a
            role="menuitem"
            href={urlExportar(docId, "xlsx")}
            download
            onClick={() => setAbierto(false)}
            className="flex items-start gap-2.5 rounded-sm px-2.5 py-2 text-left transition-colors hover:bg-paper"
          >
            <FileSpreadsheet className="mt-0.5 size-4 shrink-0 text-rail" aria-hidden />
            <span className="min-w-0">
              <span className="block text-xs font-semibold text-ink">
                Excel completo (.xlsx)
              </span>
              <span className="block text-2xs text-ink-3">
                3 hojas: Resumen, Ficha ICA y Tabla de tarifas
              </span>
            </span>
          </a>

          <a
            role="menuitem"
            href={urlExportar(docId, "csv", "ficha")}
            download
            onClick={() => setAbierto(false)}
            className="flex items-start gap-2.5 rounded-sm px-2.5 py-2 text-left transition-colors hover:bg-paper"
          >
            <FileText className="mt-0.5 size-4 shrink-0 text-ink-2" aria-hidden />
            <span className="min-w-0">
              <span className="block text-xs font-semibold text-ink">
                CSV · Ficha ICA
              </span>
              <span className="block text-2xs text-ink-3">
                Variables con decisión final, cita y folio
              </span>
            </span>
          </a>

          <a
            role="menuitem"
            href={urlExportar(docId, "csv", "tarifas")}
            download
            onClick={() => setAbierto(false)}
            className="flex items-start gap-2.5 rounded-sm px-2.5 py-2 text-left transition-colors hover:bg-paper"
          >
            <FileText className="mt-0.5 size-4 shrink-0 text-ink-2" aria-hidden />
            <span className="min-w-0">
              <span className="block text-xs font-semibold text-ink">
                CSV · Tabla de tarifas
              </span>
              <span className="block text-2xs text-ink-3">
                Códigos, actividades y tarifas por mil verificadas
              </span>
            </span>
          </a>
        </div>
      )}
    </div>
  );
}
