"use client";

import { ArrowLeft, Eye, OctagonX } from "lucide-react";
import type { DiagnosticoPdf } from "@/lib/types";
import { DIAGNOSTICO } from "@/lib/etapas";
import { formatEntero } from "@/lib/format";
import { Boton, BotonLink, Encabezado, Hoja } from "@/components/ui/base";

interface AvisoOcrProps {
  archivo: string;
  diagnostico: DiagnosticoPdf;
  onAbrirManual: () => void;
}

export function AvisoOcr({ archivo, diagnostico, onAbrirManual }: AvisoOcrProps) {
  const ilegibles = diagnostico.escaneada + diagnostico.texto_corrupto + diagnostico.vacia;

  return (
    <div className="grid grid-cols-1 gap-6">
      <Encabezado
        titulo={archivo || "Documento sin texto legible"}
        descripcion="Compuerta de entrada del motor · diagnóstico previo del PDF"
        acciones={
          <BotonLink href="/" variante="secundario">
            <ArrowLeft className="size-3.5" aria-hidden />
            Volver a portada
          </BotonLink>
        }
      />

      <Hoja className="p-5 sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-4 border-b border-line pb-4">
          <div className="flex min-w-0 flex-1 items-start gap-3">
            <span className="inline-flex items-center gap-1 rounded-sm bg-rojo-bg px-2 py-0.5 text-2xs font-semibold text-rojo">
              <OctagonX className="size-3 shrink-0" aria-hidden />
              {DIAGNOSTICO.requiere_ocr.nombre}
            </span>
            <div className="min-w-0">
              <h2 className="text-[0.9375rem] font-bold text-ink">
                Este PDF no tiene texto digital utilizable para extracción automática
              </h2>
              <p className="mt-1 max-w-[68ch] text-[0.8125rem] text-ink-2">
                De las <span className="cifra font-semibold text-ink">{formatEntero(diagnostico.paginas_total)}</span>{" "}
                páginas del archivo,{" "}
                <span className="cifra font-semibold text-ink">{formatEntero(ilegibles)}</span> no tienen texto
                copiable ni legible.
              </p>
            </div>
          </div>
        </div>

        <div className="mt-5 grid grid-cols-1 gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,340px)]">
          <div className="space-y-3 text-[0.8125rem] text-ink-2">
            <h3 className="text-xs font-semibold text-ink">¿Por qué el motor no hace OCR automático?</h3>
            <p className="max-w-[65ch]">
              Cada dato verificado en Folio exige comprobar palabra por palabra una cita literal y su folio en el PDF
              original. Cuando un acuerdo está escaneado como imagen o tiene texto corrupto, el reconocimiento óptico
              (OCR) puede confundir cifras, porcentajes por mil o artículos.
            </p>
            <p className="max-w-[65ch]">
              Para no inventar citas ni marcar como verificada una lectura dudosa, el motor detiene la extracción
              automática. Puedes pasar primero el PDF por una herramienta externa de OCR o abrir el visor para revisar
              las páginas manualmente.
            </p>
          </div>

          <div className="rounded-md border border-line bg-paper/60 p-4">
            <h3 className="text-xs font-semibold text-ink">Desglose de páginas</h3>
            <dl className="mt-3 divide-y divide-line text-[0.8125rem]">
              <div className="flex items-baseline justify-between py-2">
                <dt className="text-ink-2">Escaneadas (solo imagen)</dt>
                <dd className="cifra text-right font-semibold text-ink">
                  {formatEntero(diagnostico.escaneada)}
                </dd>
              </div>
              <div className="flex items-baseline justify-between py-2">
                <dt className="text-ink-2">Con texto corrupto</dt>
                <dd className="cifra text-right font-semibold text-ink">
                  {formatEntero(diagnostico.texto_corrupto)}
                </dd>
              </div>
              <div className="flex items-baseline justify-between py-2">
                <dt className="text-ink-2">Vacías</dt>
                <dd className="cifra text-right font-semibold text-ink">
                  {formatEntero(diagnostico.vacia)}
                </dd>
              </div>
              <div className="flex items-baseline justify-between py-2">
                <dt className="text-ink-2">Digitales o con capa OCR</dt>
                <dd className="cifra text-right font-semibold text-ink">
                  {formatEntero(diagnostico.digital + diagnostico.capa_ocr)}
                </dd>
              </div>
              <div className="regla-simple flex items-baseline justify-between pt-2.5">
                <dt className="font-bold text-ink">Total de páginas</dt>
                <dd className="cifra doble-regla text-right font-bold text-ink">
                  {formatEntero(diagnostico.paginas_total)}
                </dd>
              </div>
            </dl>
          </div>
        </div>

        <div className="mt-6 flex flex-wrap items-center justify-end gap-2.5 border-t border-line pt-4">
          <BotonLink href="/" variante="secundario">
            Volver a portada
          </BotonLink>
          <Boton variante="primario" onClick={onAbrirManual}>
            <Eye className="size-4" aria-hidden />
            Abrir visor en modo manual
          </Boton>
        </div>
      </Hoja>
    </div>
  );
}
