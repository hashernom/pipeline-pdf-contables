"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowLeft,
  Check,
  Download,
  Info,
  Minus,
  OctagonX,
  RefreshCw,
  RotateCcw,
  TriangleAlert,
} from "lucide-react";
import {
  ErrorApi,
  obtenerDocumento,
  reintentarDocumento,
  suscribirProgreso,
  urlExportar,
} from "@/lib/data";
import { DIAGNOSTICO } from "@/lib/etapas";
import { formatEntero } from "@/lib/format";
import type { DetalleDocumento, EventoProgreso } from "@/lib/types";
import { Boton, BotonLink, Encabezado, Hoja, Pagina, TituloSeccion, cx } from "@/components/ui/base";
import { AvisoOcr } from "./aviso-ocr";
import { ProgresoExtraccion } from "./progreso-extraccion";

function ResumenTemporalRevision({
  documento,
  onRecargar,
}: {
  documento: DetalleDocumento;
  onRecargar: () => Promise<void>;
}) {
  const [actualizando, setActualizando] = useState(false);
  const [reintentandoBloques, setReintentandoBloques] = useState(false);
  const [errorBloques, setErrorBloques] = useState<string | null>(null);

  const res = documento.resultado;
  if (!res) {
    return (
      <Hoja className="p-6">
        <p className="text-sm font-semibold text-ink">Resultado no disponible todavía.</p>
        <p className="mt-1 text-[0.8125rem] text-ink-2">
          El documento figura como terminado, pero no devolvió la ficha completa.
        </p>
        <div className="mt-4 flex gap-2">
          <Boton variante="secundario" tamano="sm" onClick={() => void onRecargar()}>
            Recargar
          </Boton>
          <BotonLink href="/" variante="fantasma" tamano="sm">
            Volver a portada
          </BotonLink>
        </div>
      </Hoja>
    );
  }

  const verdesFicha = res.campos.filter((c) => c.semaforo === "verde").length;
  const amarillosFicha = res.campos.filter((c) => c.semaforo === "amarillo").length;
  const sinExtraccion = res.campos.filter((c) => c.semaforo === "sin_extraccion").length;
  const revisadosFicha = Object.keys(documento.revision.campos).length;

  const verdesTarifas = res.tabla_tarifas.filas.filter((f) => f.semaforo === "verde").length;
  const amarillosTarifas = res.tabla_tarifas.filas.filter((f) => f.semaforo === "amarillo").length;
  const unidadConfirmada = Boolean(documento.revision.unidad_tarifas?.confirmada);

  const infoDiag = DIAGNOSTICO[res.diagnostico.estado];

  const manejarRecargar = async () => {
    setActualizando(true);
    try {
      await onRecargar();
    } finally {
      setActualizando(false);
    }
  };

  const manejarReintentarBloques = async () => {
    setReintentandoBloques(true);
    setErrorBloques(null);
    try {
      await reintentarDocumento(documento.id);
      await onRecargar();
    } catch (err) {
      setErrorBloques(
        err instanceof ErrorApi
          ? err.message
          : "No se pudieron reintentar los bloques con error.",
      );
    } finally {
      setReintentandoBloques(false);
    }
  };

  return (
    <div className="grid grid-cols-1 gap-6">
      <Encabezado
        migas={
          <Link href="/" className="inline-flex items-center gap-1 text-ink-2 hover:text-ink hover:underline">
            <ArrowLeft className="size-3" aria-hidden />
            Portada
          </Link>
        }
        titulo={documento.archivo || res.archivo}
        descripcion={
          <span className="inline-flex flex-wrap items-center gap-x-2.5 gap-y-1">
            <span>{infoDiag.nombre}</span>
            <span aria-hidden>·</span>
            <span className="cifra">{formatEntero(res.diagnostico.paginas_total)} páginas</span>
            <span aria-hidden>·</span>
            <span className="cifra text-ink-3">
              {res.version_verde} · {res.version_tarifas}
            </span>
          </span>
        }
        acciones={
          <>
            <Boton
              variante="secundario"
              tamano="sm"
              onClick={() => void manejarRecargar()}
              disabled={actualizando}
            >
              <RefreshCw className={cx("size-3.5", actualizando && "animate-spin")} aria-hidden />
              Actualizar
            </Boton>
            <a
              href={urlExportar(documento.id, "xlsx")}
              download
              className="inline-flex h-8.5 select-none items-center justify-center gap-2 rounded-md border border-rail bg-rail px-3.5 text-[0.8125rem] font-semibold whitespace-nowrap text-rail-ink transition-colors duration-150 hover:bg-rail-2"
            >
              <Download className="size-4" aria-hidden />
              Descargar .xlsx
            </a>
          </>
        }
      />

      <div
        role="status"
        className="flex items-start gap-2.5 rounded-md border border-line bg-panel px-4 py-3 text-[0.8125rem] text-ink"
      >
        <Info className="mt-0.5 size-4 shrink-0 text-rail" aria-hidden />
        <div>
          <p className="font-semibold">Espacio de revisión en conexión — Task 6</p>
          <p className="mt-0.5 text-ink-2">
            La extracción finalizó y ya puedes descargar el Excel completo. El visor PDF con revisión campo por campo y
            tabla de tarifas interactiva se conecta en el siguiente paso.
          </p>
        </div>
      </div>

      {res.bloques_error.length > 0 && (
        <div
          role="alert"
          className="flex flex-wrap items-start justify-between gap-3 rounded-md border border-ambar-line bg-ambar-bg px-4 py-3 text-[0.8125rem]"
        >
          <div className="flex min-w-0 flex-1 items-start gap-2.5">
            <TriangleAlert className="mt-0.5 size-4 shrink-0 text-ambar" aria-hidden />
            <div>
              <p className="font-semibold text-ambar">
                {formatEntero(res.bloques_error.length)}{" "}
                {res.bloques_error.length === 1 ? "bloque no se pudo extraer" : "bloques no se pudieron extraer"}
              </p>
              <p className="mt-0.5 text-ink-2">
                {res.bloques_error.map((b) => b.bloque_nombre).join(", ")}.
              </p>
              {errorBloques && <p className="mt-1 font-medium text-rojo">{errorBloques}</p>}
            </div>
          </div>
          <Boton
            variante="secundario"
            tamano="sm"
            onClick={() => void manejarReintentarBloques()}
            disabled={reintentandoBloques}
          >
            <RotateCcw className={cx("size-3.5", reintentandoBloques && "animate-spin")} aria-hidden />
            {reintentandoBloques ? "Reintentando…" : "Reintentar bloques"}
          </Boton>
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <section>
          <TituloSeccion extra={`${formatEntero(res.campos.length)} variables`}>Ficha ICA</TituloSeccion>
          <Hoja className="p-4">
            <dl className="divide-y divide-line text-[0.8125rem]">
              <div className="flex items-center justify-between py-2">
                <dt className="inline-flex items-center gap-1.5 text-verde font-medium">
                  <Check className="size-3.5" aria-hidden />
                  Verificados por código
                </dt>
                <dd className="cifra text-right font-semibold text-ink">{formatEntero(verdesFicha)}</dd>
              </div>
              <div className="flex items-center justify-between py-2">
                <dt className="inline-flex items-center gap-1.5 text-ambar font-medium">
                  <TriangleAlert className="size-3.5" aria-hidden />
                  Por revisar
                </dt>
                <dd className="cifra text-right font-semibold text-ink">{formatEntero(amarillosFicha)}</dd>
              </div>
              <div className="flex items-center justify-between py-2">
                <dt className="inline-flex items-center gap-1.5 text-ink-2">
                  <Minus className="size-3.5 text-ink-3" aria-hidden />
                  Sin extracción
                </dt>
                <dd className="cifra text-right font-semibold text-ink">{formatEntero(sinExtraccion)}</dd>
              </div>
              <div className="regla-simple flex items-center justify-between pt-2.5">
                <dt className="font-bold text-ink">Decisiones guardadas</dt>
                <dd className="cifra doble-regla text-right font-bold text-ink">
                  {formatEntero(revisadosFicha)} de {formatEntero(res.campos.length)}
                </dd>
              </div>
            </dl>
          </Hoja>
        </section>

        <section>
          <TituloSeccion extra={`${formatEntero(res.tabla_tarifas.filas.length)} filas`}>
            Tabla de tarifas
          </TituloSeccion>
          <Hoja className="p-4">
            <dl className="divide-y divide-line text-[0.8125rem]">
              <div className="flex items-center justify-between py-2">
                <dt className="inline-flex items-center gap-1.5 text-verde font-medium">
                  <Check className="size-3.5" aria-hidden />
                  Filas verificadas
                </dt>
                <dd className="cifra text-right font-semibold text-ink">{formatEntero(verdesTarifas)}</dd>
              </div>
              <div className="flex items-center justify-between py-2">
                <dt className="inline-flex items-center gap-1.5 text-ambar font-medium">
                  <TriangleAlert className="size-3.5" aria-hidden />
                  Filas por revisar
                </dt>
                <dd className="cifra text-right font-semibold text-ink">{formatEntero(amarillosTarifas)}</dd>
              </div>
              <div className="flex items-center justify-between py-2">
                <dt className="text-ink-2">Filas sin unidad explícita</dt>
                <dd className="cifra text-right font-semibold text-ink">
                  {formatEntero(res.tabla_tarifas.filas_sin_unidad)}
                  {res.tabla_tarifas.filas_sin_unidad > 0 && (
                    <span className={cx("ml-2 text-2xs font-semibold", unidadConfirmada ? "text-verde" : "text-ambar")}>
                      {unidadConfirmada ? "(confirmada)" : "(pendiente)"}
                    </span>
                  )}
                </dd>
              </div>
              <div className="regla-simple flex items-center justify-between pt-2.5">
                <dt className="font-bold text-ink">Folios detectados</dt>
                <dd className="cifra text-right font-semibold text-ink">
                  {res.tabla_tarifas.paginas.length > 0 ? res.tabla_tarifas.paginas.join(", ") : "Ninguno"}
                </dd>
              </div>
            </dl>
          </Hoja>
        </section>
      </div>
    </div>
  );
}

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
            // Task 6 reemplaza ResumenTemporalRevision por <EspacioRevision documento={detalle} onRecargar={recargar} />
            <ResumenTemporalRevision documento={detalle} onRecargar={recargar} />
          )}
        </Pagina>
      </main>
    </div>
  );
}
