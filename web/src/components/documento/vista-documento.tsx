"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowLeft,
  OctagonX,
  RefreshCw,
} from "lucide-react";
import {
  ErrorApi,
  obtenerDocumento,
  reintentarDocumento,
  suscribirProgreso,
} from "@/lib/data";
import type { DetalleDocumento, EventoProgreso } from "@/lib/types";
import { Boton, BotonLink, Hoja, Pagina } from "@/components/ui/base";
import { EspacioRevision } from "@/components/revision/espacio-revision";
import { AvisoOcr } from "./aviso-ocr";
import { ProgresoExtraccion } from "./progreso-extraccion";

export function VistaDocumento({ docId }: { docId: string }) {
  const [detalle, setDetalle] = useState<DetalleDocumento | null>(null);
  const [cargando, setCargando] = useState(true);
  const [errorCarga, setErrorCarga] = useState<string | null>(null);
  const [evento, setEvento] = useState<EventoProgreso | null>(null);
  const [errorProceso, setErrorProceso] = useState<string | null>(null);
  const [reintentando, setReintentando] = useState(false);
  const [forzarManual, setForzarManual] = useState(false);
  const [intentoStream, setIntentoStream] = useState(0);

  const recargar = useCallback(async () => {
    try {
      const dato = await obtenerDocumento(docId);
      setDetalle(dato);
      setErrorCarga(null);
      if (dato.estado_proceso === "procesando") {
        setErrorProceso(null);
        setEvento(null);
      }
    } catch (err) {
      setErrorCarga(
        err instanceof ErrorApi
          ? err.message
          : "No se pudo conectar con el motor local para leer este acuerdo.",
      );
    } finally {
      setCargando(false);
    }
  }, [docId]);

  useEffect(() => {
    let activo = true;
    obtenerDocumento(docId)
      .then((dato) => {
        if (!activo) return;
        setDetalle(dato);
        setErrorCarga(null);
        setCargando(false);
      })
      .catch((err) => {
        if (!activo) return;
        setErrorCarga(
          err instanceof ErrorApi
            ? err.message
            : "No se pudo conectar con el motor local para leer este acuerdo.",
        );
        setCargando(false);
      });

    return () => {
      activo = false;
    };
  }, [docId]);

  const estadoProceso = detalle?.estado_proceso;

  useEffect(() => {
    if (estadoProceso !== "procesando") return;
    let activo = true;

    const cerrar = suscribirProgreso(
      docId,
      (ev) => {
        if (!activo) return;
        setEvento(ev);
        if (ev.estado === "listo") {
          void obtenerDocumento(docId)
            .then((dato) => {
              if (!activo) return;
              setDetalle(dato);
              setErrorProceso(null);
            })
            .catch((err) => {
              if (!activo) return;
              setErrorProceso(
                err instanceof ErrorApi
                  ? err.message
                  : "El procesamiento terminó, pero no se pudo cargar el resultado.",
              );
            });
        } else if (ev.estado === "error") {
          setErrorProceso(ev.mensaje || "Error durante el procesamiento.");
        }
      },
      () => {
        if (!activo) return;
        void obtenerDocumento(docId)
          .then((dato) => {
            if (!activo) return;
            if (dato.estado_proceso === "listo") {
              setDetalle(dato);
              setErrorProceso(null);
              cerrar();
            } else if (dato.estado_proceso === "error") {
              setDetalle(dato);
              setErrorProceso(dato.error || "El procesamiento falló.");
              cerrar();
            }
          })
          .catch(() => {
            if (!activo) return;
            setErrorProceso("Se perdió la conexión con el motor local durante el procesamiento.");
            cerrar();
          });
      },
    );

    return () => {
      activo = false;
      cerrar();
    };
  }, [docId, estadoProceso, intentoStream]);

  const reintentar = async () => {
    setReintentando(true);
    setErrorProceso(null);
    setEvento(null);
    try {
      await reintentarDocumento(docId);
      await recargar();
      setIntentoStream((n) => n + 1);
    } catch (err) {
      setErrorProceso(
        err instanceof ErrorApi
          ? err.message
          : "No se pudo reiniciar el procesamiento del acuerdo.",
      );
    } finally {
      setReintentando(false);
    }
  };

  const mostrarEspacioRevision = Boolean(
    !cargando &&
      !errorCarga &&
      detalle &&
      detalle.estado_proceso === "listo" &&
      detalle.resultado !== null &&
      !errorProceso &&
      !(detalle.resultado?.diagnostico.estado === "requiere_ocr" && !forzarManual),
  );

  if (mostrarEspacioRevision && detalle) {
    return <EspacioRevision detalle={detalle} onRecargar={recargar} />;
  }

  return (
    <div className="min-h-dvh bg-paper text-ink">
      <header className="border-b border-rail-2 bg-rail text-rail-ink">
        <div className="mx-auto flex w-full max-w-[1240px] items-center justify-between gap-4 px-6 py-3 lg:px-8">
          <div className="flex min-w-0 items-center gap-3">
            <Link
              href="/"
              className="text-sm font-extrabold tracking-[-0.02em] text-white hover:text-rail-ink"
            >
              Folio
            </Link>
            <span className="text-rail-muted" aria-hidden>
              /
            </span>
            <span className="truncate text-xs text-rail-muted">
              {detalle?.archivo || docId}
            </span>
          </div>
          <Link
            href="/"
            className="inline-flex shrink-0 items-center gap-1.5 text-xs font-semibold text-rail-ink hover:text-white hover:underline"
          >
            <ArrowLeft className="size-3.5" aria-hidden />
            Portada
          </Link>
        </div>
      </header>

      <main>
        <Pagina>
          {cargando ? (
            <Hoja className="p-6" aria-busy="true">
              <div className="space-y-3" aria-label="Cargando documento">
                <div className="h-5 w-64 animate-pulse rounded-sm bg-panel" />
                <div className="h-3.5 w-96 animate-pulse rounded-sm bg-panel" />
                <div className="mt-4 h-24 w-full animate-pulse rounded-md bg-paper" />
              </div>
            </Hoja>
          ) : errorCarga ? (
            <Hoja className="p-6">
              <div className="flex items-start gap-3">
                <OctagonX className="mt-0.5 size-5 shrink-0 text-rojo" aria-hidden />
                <div>
                  <h1 className="text-[1.125rem] font-bold text-ink">No se pudo abrir el documento</h1>
                  <p className="mt-1 max-w-[60ch] text-[0.8125rem] text-ink-2">{errorCarga}</p>
                  <div className="mt-4 flex flex-wrap gap-2">
                    <Boton
                      variante="secundario"
                      tamano="sm"
                      onClick={() => {
                        setCargando(true);
                        void recargar();
                      }}
                    >
                      <RefreshCw className="size-3.5" aria-hidden />
                      Reintentar
                    </Boton>
                    <BotonLink href="/" variante="fantasma" tamano="sm">
                      Volver a portada
                    </BotonLink>
                  </div>
                </div>
              </div>
            </Hoja>
          ) : !detalle ? null : detalle.estado_proceso === "procesando" ||
            detalle.estado_proceso === "error" ||
            errorProceso ? (
            <ProgresoExtraccion
              archivo={detalle.archivo || docId}
              evento={evento}
              error={errorProceso ?? detalle.error}
              onReintentar={() => void reintentar()}
              reintentando={reintentando}
            />
          ) : detalle.resultado?.diagnostico.estado === "requiere_ocr" && !forzarManual ? (
            <AvisoOcr
              archivo={detalle.archivo || detalle.resultado.archivo}
              diagnostico={detalle.resultado.diagnostico}
              onAbrirManual={() => setForzarManual(true)}
            />
          ) : (
            <Hoja className="p-6">
              <p className="text-sm font-semibold text-ink">Resultado no disponible todavía.</p>
              <p className="mt-1 text-[0.8125rem] text-ink-2">
                El documento figura como terminado, pero no devolvió la ficha completa.
              </p>
              <div className="mt-4 flex gap-2">
                <Boton variante="secundario" tamano="sm" onClick={() => void recargar()}>
                  Recargar
                </Boton>
                <BotonLink href="/" variante="fantasma" tamano="sm">
                  Volver a portada
                </BotonLink>
              </div>
            </Hoja>
          )}
        </Pagina>
      </main>
    </div>
  );
}
