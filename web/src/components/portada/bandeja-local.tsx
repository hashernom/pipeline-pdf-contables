"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  Check,
  Clock,
  Download,
  OctagonX,
  RefreshCw,
  Trash2,
  TriangleAlert,
} from "lucide-react";
import { ErrorApi, eliminarDocumento, listarDocumentos, urlExportar } from "@/lib/data";
import { DIAGNOSTICO } from "@/lib/etapas";
import { formatEntero, formatFecha } from "@/lib/format";
import type { ResumenDocumento } from "@/lib/types";
import { Boton, BotonLink, Hoja, TituloSeccion, Vacio, cx } from "@/components/ui/base";

function InsigniaDiagnostico({ doc }: { doc: ResumenDocumento }) {
  if (doc.estado_proceso === "procesando") {
    return (
      <span className="inline-flex items-center gap-1 rounded-sm bg-panel px-1.5 py-0.5 text-2xs font-semibold text-ink-2">
        <Clock className="size-3 shrink-0" aria-hidden />
        En proceso
      </span>
    );
  }
  if (doc.estado_proceso === "error") {
    return (
      <span className="inline-flex items-center gap-1 rounded-sm bg-rojo-bg px-1.5 py-0.5 text-2xs font-semibold text-rojo">
        <OctagonX className="size-3 shrink-0" aria-hidden />
        Error
      </span>
    );
  }
  if (!doc.diagnostico) {
    return (
      <span className="inline-flex items-center gap-1 rounded-sm bg-verde-bg px-1.5 py-0.5 text-2xs font-semibold text-verde">
        <Check className="size-3 shrink-0" aria-hidden />
        Listo
      </span>
    );
  }

  const estado = doc.diagnostico.estado;
  const info = DIAGNOSTICO[estado];
  if (estado === "apto") {
    return (
      <span
        className="inline-flex items-center gap-1 rounded-sm bg-verde-bg px-1.5 py-0.5 text-2xs font-semibold text-verde"
        title={info.descripcion}
      >
        <Check className="size-3 shrink-0" aria-hidden />
        {info.nombre}
      </span>
    );
  }
  if (estado === "parcial") {
    return (
      <span
        className="inline-flex items-center gap-1 rounded-sm bg-ambar-bg px-1.5 py-0.5 text-2xs font-semibold text-ambar"
        title={info.descripcion}
      >
        <TriangleAlert className="size-3 shrink-0" aria-hidden />
        {info.nombre}
      </span>
    );
  }
  return (
    <span
      className="inline-flex items-center gap-1 rounded-sm bg-rojo-bg px-1.5 py-0.5 text-2xs font-semibold text-rojo"
      title={info.descripcion}
    >
      <OctagonX className="size-3 shrink-0" aria-hidden />
      {info.nombre}
    </span>
  );
}

function CeldaFicha({ doc }: { doc: ResumenDocumento }) {
  if (doc.estado_proceso !== "listo" || doc.diagnostico?.estado === "requiere_ocr") {
    return <span className="text-xs text-ink-3">—</span>;
  }
  return (
    <div className="text-xs">
      <p className="cifra font-semibold text-ink">
        {formatEntero(doc.ficha_verdes)} verificados
      </p>
      <p className="cifra text-ink-3">
        {formatEntero(doc.ficha_revisados)} revisados de {formatEntero(doc.ficha_total)}
      </p>
    </div>
  );
}

function CeldaTarifas({ doc }: { doc: ResumenDocumento }) {
  if (doc.estado_proceso !== "listo" || doc.diagnostico?.estado === "requiere_ocr") {
    return <span className="text-xs text-ink-3">—</span>;
  }
  if (doc.tarifas_total === 0) {
    return <span className="text-xs text-ink-3">Sin filas detectadas</span>;
  }
  return (
    <div className="text-xs">
      <p className="cifra font-semibold text-ink">
        {formatEntero(doc.tarifas_verdes)} de {formatEntero(doc.tarifas_total)}
      </p>
      {doc.tarifas_sin_unidad > 0 ? (
        doc.unidad_confirmada ? (
          <p className="inline-flex items-center gap-1 text-verde">
            <Check className="size-3 shrink-0" aria-hidden />
            Unidad por mil confirmada
          </p>
        ) : (
          <p className="cifra inline-flex items-center gap-1 text-ambar">
            <TriangleAlert className="size-3 shrink-0" aria-hidden />
            {formatEntero(doc.tarifas_sin_unidad)} sin unidad pendiente
          </p>
        )
      ) : (
        <p className="text-ink-3">Unidad verificada</p>
      )}
    </div>
  );
}

export function BandejaLocal() {
  const [documentos, setDocumentos] = useState<ResumenDocumento[]>([]);
  const [cargando, setCargando] = useState(true);
  const [actualizando, setActualizando] = useState(false);
  const [errorCarga, setErrorCarga] = useState<string | null>(null);
  const [errorAccion, setErrorAccion] = useState<string | null>(null);
  const [confirmandoId, setConfirmandoId] = useState<string | null>(null);
  const [eliminandoId, setEliminandoId] = useState<string | null>(null);

  const cargar = useCallback(async (silencioso = false) => {
    if (!silencioso) setActualizando(true);
    try {
      const lista = await listarDocumentos();
      setDocumentos(lista);
      setErrorCarga(null);
    } catch (err) {
      setErrorCarga(
        err instanceof ErrorApi
          ? err.message
          : "No se pudo consultar la bandeja local porque el motor está desconectado.",
      );
    } finally {
      setCargando(false);
      setActualizando(false);
    }
  }, []);

  useEffect(() => {
    let activo = true;
    listarDocumentos()
      .then((lista) => {
        if (!activo) return;
        setDocumentos(lista);
        setErrorCarga(null);
        setCargando(false);
      })
      .catch((err) => {
        if (!activo) return;
        setErrorCarga(
          err instanceof ErrorApi
            ? err.message
            : "No se pudo consultar la bandeja local porque el motor está desconectado.",
        );
        setCargando(false);
      });

    const alReconectar = () => {
      void cargar(true);
    };
    window.addEventListener("folio:motor-conectado", alReconectar);
    return () => {
      activo = false;
      window.removeEventListener("folio:motor-conectado", alReconectar);
    };
  }, [cargar]);

  const hayEnProceso = documentos.some((d) => d.estado_proceso === "procesando");
  useEffect(() => {
    if (!hayEnProceso) return;
    const id = window.setInterval(() => {
      void cargar(true);
    }, 4000);
    return () => window.clearInterval(id);
  }, [hayEnProceso, cargar]);

  const confirmarEliminacion = async (docId: string) => {
    setEliminandoId(docId);
    setErrorAccion(null);
    try {
      await eliminarDocumento(docId);
      setDocumentos((prev) => prev.filter((d) => d.id !== docId));
      setConfirmandoId(null);
    } catch (err) {
      setErrorAccion(
        err instanceof ErrorApi
          ? err.message
          : "No fue posible eliminar el acuerdo en este momento.",
      );
    } finally {
      setEliminandoId(null);
    }
  };

  return (
    <section>
      <TituloSeccion
        extra={
          <div className="flex items-center gap-3">
            {documentos.length > 0 && (
              <span className="cifra">
                {formatEntero(documentos.length)}{" "}
                {documentos.length === 1 ? "acuerdo" : "acuerdos"}
              </span>
            )}
            <Boton
              variante="fantasma"
              tamano="sm"
              onClick={() => void cargar(false)}
              disabled={actualizando || cargando}
            >
              <RefreshCw
                className={cx("size-3.5", actualizando && "animate-spin")}
                aria-hidden
              />
              Actualizar
            </Boton>
          </div>
        }
      >
        Acuerdos en esta máquina
      </TituloSeccion>

      {errorAccion && (
        <div
          role="alert"
          className="mb-3 flex items-center justify-between gap-3 rounded-md border border-rojo-line bg-rojo-bg px-4 py-2.5 text-[0.8125rem] text-rojo"
        >
          <span className="flex items-center gap-2">
            <OctagonX className="size-4 shrink-0" aria-hidden />
            {errorAccion}
          </span>
          <Boton tamano="sm" variante="fantasma" onClick={() => setErrorAccion(null)}>
            Cerrar
          </Boton>
        </div>
      )}

      <Hoja className="overflow-x-auto">
        {cargando ? (
          <div className="divide-y divide-line" aria-busy="true" aria-label="Cargando acuerdos locales">
            {[0, 1, 2].map((i) => (
              <div key={i} className="flex items-center justify-between gap-4 px-4 py-3.5">
                <div className="space-y-1.5">
                  <div className="h-3.5 w-56 animate-pulse rounded-sm bg-panel" />
                  <div className="h-3 w-36 animate-pulse rounded-sm bg-panel" />
                </div>
                <div className="h-7 w-28 animate-pulse rounded-md bg-panel" />
              </div>
            ))}
          </div>
        ) : errorCarga ? (
          <Vacio
            titulo="No pudimos cargar los acuerdos locales."
            accion={
              <Boton variante="secundario" tamano="sm" onClick={() => void cargar(false)}>
                <RefreshCw className="size-3.5" aria-hidden />
                Reintentar
              </Boton>
            }
          >
            {errorCarga}
          </Vacio>
        ) : documentos.length === 0 ? (
          <Vacio titulo="Todavía no has subido acuerdos en este equipo.">
            Suelta un PDF arriba para empezar.
          </Vacio>
        ) : (
          <table className="w-full min-w-[760px] text-[0.8125rem]">
            <thead>
              <tr className="border-b border-line">
                <th className="th py-2.5 pl-4">Acuerdo</th>
                <th className="th py-2.5 pl-4">Fecha</th>
                <th className="th py-2.5 pl-4">Diagnóstico</th>
                <th className="th py-2.5 pl-4">Ficha ICA</th>
                <th className="th py-2.5 pl-4">Tabla de tarifas</th>
                <th className="th py-2.5 pl-4 pr-4 text-right">Acciones</th>
              </tr>
            </thead>
            <tbody>
              {documentos.map((d) => {
                const puedeExportar =
                  d.estado_proceso === "listo" && d.diagnostico?.estado !== "requiere_ocr";
                const confirmando = confirmandoId === d.id;
                const eliminando = eliminandoId === d.id;

                return (
                  <tr
                    key={d.id}
                    className="border-b border-line last:border-b-0 hover:bg-paper/70"
                  >
                    <td className="max-w-[280px] py-3 pl-4 align-top">
                      <Link
                        href={`/documentos/${d.id}`}
                        className="block truncate font-semibold text-ink hover:text-rail hover:underline"
                        title={d.archivo}
                      >
                        {d.archivo || d.id}
                      </Link>
                      {d.diagnostico && (
                        <span className="cifra mt-0.5 block text-xs text-ink-3">
                          {formatEntero(d.diagnostico.paginas_total)}{" "}
                          {d.diagnostico.paginas_total === 1 ? "página" : "páginas"}
                          {!d.diagnostico.parece_ica && d.diagnostico.estado !== "requiere_ocr" && (
                            <> · Pocas menciones de ICA</>
                          )}
                        </span>
                      )}
                    </td>

                    <td className="cifra whitespace-nowrap py-3 pl-4 align-top text-xs text-ink-2">
                      {formatFecha(d.creado_en)}
                    </td>

                    <td className="whitespace-nowrap py-3 pl-4 align-top">
                      <InsigniaDiagnostico doc={d} />
                    </td>

                    <td className="whitespace-nowrap py-3 pl-4 align-top">
                      <CeldaFicha doc={d} />
                    </td>

                    <td className="whitespace-nowrap py-3 pl-4 align-top">
                      <CeldaTarifas doc={d} />
                    </td>

                    <td className="py-3 pl-4 pr-4 text-right align-top">
                      <div className="inline-flex flex-wrap items-center justify-end gap-1.5">
                        <BotonLink
                          href={`/documentos/${d.id}`}
                          variante="secundario"
                          tamano="sm"
                        >
                          Abrir revisión
                        </BotonLink>

                        {puedeExportar && (
                          <a
                            href={urlExportar(d.id, "xlsx")}
                            download
                            className="inline-flex h-7 select-none items-center justify-center gap-1.5 rounded-md border border-transparent px-2.5 text-xs font-semibold whitespace-nowrap text-ink-2 transition-colors duration-150 hover:bg-panel hover:text-ink"
                          >
                            <Download className="size-3.5" aria-hidden />
                            Exportar .xlsx
                          </a>
                        )}

                        {confirmando ? (
                          <span className="inline-flex items-center gap-1 rounded-md border border-rojo-line bg-rojo-bg/60 p-0.5">
                            <Boton
                              variante="peligro"
                              tamano="sm"
                              onClick={() => void confirmarEliminacion(d.id)}
                              disabled={eliminando}
                            >
                              {eliminando ? "Eliminando…" : "Confirmar"}
                            </Boton>
                            <Boton
                              variante="fantasma"
                              tamano="sm"
                              onClick={() => setConfirmandoId(null)}
                              disabled={eliminando}
                            >
                              Cancelar
                            </Boton>
                          </span>
                        ) : (
                          <Boton
                            variante="fantasma"
                            tamano="sm"
                            onClick={() => setConfirmandoId(d.id)}
                            disabled={d.estado_proceso === "procesando"}
                            title={
                              d.estado_proceso === "procesando"
                                ? "Espera a que termine el procesamiento"
                                : "Eliminar acuerdo de este equipo"
                            }
                            aria-label={`Eliminar ${d.archivo || d.id}`}
                          >
                            <Trash2 className="size-3.5 text-ink-3" aria-hidden />
                            Eliminar
                          </Boton>
                        )}
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </Hoja>
    </section>
  );
}
