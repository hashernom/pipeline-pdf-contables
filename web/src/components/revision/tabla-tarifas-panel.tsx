"use client";

import { useMemo, useState } from "react";
import {
  Check,
  CheckCheck,
  CircleSlash,
  PenLine,
  Search,
  Table2,
  TriangleAlert,
  Undo2,
  X,
} from "lucide-react";
import type {
  ConfirmacionUnidad,
  DecisionTarifa,
  FilaTarifa,
  TablaTarifasResumen,
} from "@/lib/types";
import { formatEntero, formatPorMil } from "@/lib/format";
import { Boton, Vacio, cx } from "@/components/ui/base";
import { BannerUnidad } from "./banner-unidad";
import {
  type EstadoEfectivoTarifa,
  esTarifaPendiente,
  esTarifaVerificada,
  obtenerEstadoEfectivoTarifa,
} from "./estado";
import { LlamadaFolio } from "./fila-variable";

type FiltroTarifas = "todas" | "por_revisar" | "verificadas";

const FILTROS_TARIFAS: { key: FiltroTarifas; label: string }[] = [
  { key: "todas", label: "Todas" },
  { key: "por_revisar", label: "Por revisar" },
  { key: "verificadas", label: "Verificadas" },
];

const UMBRAL_PAGINADO = 100;
const BLOQUE_PAGINADO = 80;

const MOTIVOS_TABLA_VACIA: Record<string, string> = {
  sin_paginas: "No se encontraron folios candidatos a contener una tabla de tarifas de ICA en este acuerdo.",
  sin_tabla: "Se inspeccionaron posibles folios, pero no se detectó una tabla de tarifas con estructura digital legible.",
  tabla_no_digital: "Las páginas donde parece estar la tabla de tarifas son escaneadas o no tienen texto digital copiable.",
  requiere_ocr: "El documento no tiene texto digital legible; requiere OCR previo para leer la tabla de tarifas.",
};

function explicarMotivoVacio(motivo: string): string {
  const limpio = (motivo || "").trim();
  if (!limpio) {
    return "No se detectó una tabla de tarifas digital verificable en este acuerdo.";
  }
  return MOTIVOS_TABLA_VACIA[limpio] ?? limpio;
}

const BADGE_ESTADO_TARIFA: Record<
  EstadoEfectivoTarifa,
  { label: string; icon: typeof Check; clase: string }
> = {
  verde: { label: "Verificada", icon: Check, clase: "bg-verde-bg text-verde" },
  confirmado_unidad: { label: "En por mil", icon: CheckCheck, clase: "bg-verde-bg text-verde" },
  confirmado: { label: "Confirmada", icon: CheckCheck, clase: "bg-verde-bg text-verde" },
  corregido: { label: "Corregida", icon: PenLine, clase: "bg-sello-bg text-sello-ink" },
  descartada: { label: "Descartada", icon: CircleSlash, clase: "bg-panel text-ink-3" },
  amarillo: { label: "Por revisar", icon: TriangleAlert, clase: "bg-ambar-bg text-ambar" },
};

function EditorFilaTarifa({
  fila,
  decision,
  guardando,
  onGuardar,
  onConfirmar,
  onDescartar,
  onDeshacer,
  onCancelar,
}: {
  fila: FilaTarifa;
  decision?: DecisionTarifa;
  guardando: boolean;
  onGuardar: (tarifa: string, actividad: string, nota: string) => void;
  onConfirmar: (nota: string) => void;
  onDescartar: (nota: string) => void;
  onDeshacer: () => void;
  onCancelar: () => void;
}) {
  const [tarifa, setTarifa] = useState(decision?.tarifa_por_mil ?? fila.tarifa_por_mil);
  const [actividad, setActividad] = useState(decision?.actividad ?? fila.actividad);
  const [nota, setNota] = useState(decision?.nota ?? "");

  const claseInput =
    "w-full rounded-md border border-line-strong bg-sheet px-2.5 text-xs text-ink placeholder:text-ink-3";

  const puedeGuardar = tarifa.trim().length > 0 && actividad.trim().length > 0 && !guardando;

  return (
    <div
      className="aparece mt-2 grid gap-2.5 rounded-md border border-line bg-paper p-3"
      onClick={(e) => e.stopPropagation()}
      onKeyDown={(e) => {
        if (e.key === "Escape") {
          e.preventDefault();
          e.stopPropagation();
          onCancelar();
        }
      }}
    >
      <div className="grid gap-2.5 sm:grid-cols-[120px_1fr]">
        <label className="grid content-start gap-1">
          <span className="text-2xs font-semibold text-ink-2">Tarifa (‰)</span>
          <input
            type="text"
            inputMode="decimal"
            value={tarifa}
            onChange={(e) => setTarifa(e.target.value)}
            placeholder="Ej. 7.5"
            className={cx(claseInput, "cifra h-8 text-right font-semibold")}
          />
        </label>
        <label className="grid content-start gap-1">
          <span className="text-2xs font-semibold text-ink-2">Actividad</span>
          <input
            type="text"
            value={actividad}
            onChange={(e) => setActividad(e.target.value)}
            placeholder="Descripción de la actividad gravada"
            className={cx(claseInput, "h-8")}
          />
        </label>
      </div>

      <label className="grid gap-1">
        <span className="text-2xs font-semibold text-ink-2">Nota (opcional)</span>
        <input
          type="text"
          value={nota}
          onChange={(e) => setNota(e.target.value)}
          placeholder="Observación de auditoría o ajuste"
          className={cx(claseInput, "h-8")}
        />
      </label>

      <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
        <Boton
          tamano="sm"
          variante="primario"
          disabled={!puedeGuardar}
          onClick={() => onGuardar(tarifa.trim(), actividad.trim(), nota.trim())}
        >
          {guardando ? "Guardando…" : "Guardar"}
        </Boton>
        <Boton
          tamano="sm"
          variante="secundario"
          disabled={guardando}
          onClick={() => onConfirmar(nota.trim())}
        >
          <CheckCheck className="size-3.5" aria-hidden />
          Confirmar
        </Boton>
        <Boton
          tamano="sm"
          variante="peligro"
          disabled={guardando}
          onClick={() => onDescartar(nota.trim())}
        >
          <CircleSlash className="size-3.5" aria-hidden />
          Descartar fila
        </Boton>
        {decision && (
          <Boton
            tamano="sm"
            variante="fantasma"
            disabled={guardando}
            onClick={onDeshacer}
          >
            <Undo2 className="size-3.5" aria-hidden />
            Deshacer
          </Boton>
        )}
        <Boton
          tamano="sm"
          variante="fantasma"
          className="ml-auto"
          disabled={guardando}
          onClick={onCancelar}
        >
          Cancelar
        </Boton>
      </div>
    </div>
  );
}

export function TablaTarifasPanel({
  tabla,
  decisiones,
  unidad,
  filaActivaId,
  guardando = false,
  onSeleccionarFila,
  onVerFolio,
  onConfirmarUnidad,
  onDecidirFila,
}: {
  tabla: TablaTarifasResumen;
  decisiones: Record<string, DecisionTarifa>;
  unidad: ConfirmacionUnidad | null;
  filaActivaId: string | null;
  guardando?: boolean;
  onSeleccionarFila: (fila: FilaTarifa) => void;
  onVerFolio: (folio: number) => void;
  onConfirmarUnidad: (confirmada: boolean, folioEncabezado: number | null) => void;
  onDecidirFila: (filaId: string, d: DecisionTarifa | null) => Promise<boolean>;
}) {
  const [filtro, setFiltro] = useState<FiltroTarifas>("todas");
  const [busqueda, setBusqueda] = useState("");
  const [editandoId, setEditandoId] = useState<string | null>(null);
  const [guardandoFilaId, setGuardandoFilaId] = useState<string | null>(null);
  const [paginado, setPaginado] = useState<{ clave: string; limite: number }>({
    clave: "todas|",
    limite: BLOQUE_PAGINADO,
  });

  const manejarDecisionFila = async (filaId: string, d: DecisionTarifa | null) => {
    setGuardandoFilaId(filaId);
    try {
      const ok = await onDecidirFila(filaId, d);
      if (ok) {
        setEditandoId((cur) => (cur === filaId ? null : cur));
      }
    } finally {
      setGuardandoFilaId((cur) => (cur === filaId ? null : cur));
    }
  };

  const unidadConfirmada = Boolean(unidad?.confirmada);

  const filasConEstado = useMemo(
    () =>
      tabla.filas.map((fila) => {
        const decision = decisiones[fila.id];
        const estado = obtenerEstadoEfectivoTarifa(fila, decision, unidadConfirmada);
        return { fila, decision, estado };
      }),
    [tabla.filas, decisiones, unidadConfirmada],
  );

  const conteos = useMemo(() => {
    let porRevisar = 0;
    let verificadas = 0;
    for (const item of filasConEstado) {
      if (esTarifaPendiente(item.estado)) porRevisar += 1;
      else if (esTarifaVerificada(item.estado)) verificadas += 1;
    }
    return {
      todas: filasConEstado.length,
      por_revisar: porRevisar,
      verificadas,
    };
  }, [filasConEstado]);

  const filtradas = useMemo(() => {
    const q = busqueda.trim().toLowerCase();
    return filasConEstado.filter(({ fila, decision, estado }) => {
      if (filtro === "por_revisar" && !esTarifaPendiente(estado)) return false;
      if (filtro === "verificadas" && !esTarifaVerificada(estado)) return false;
      if (!q) return true;
      const act = (decision?.actividad ?? fila.actividad).toLowerCase();
      const cod = fila.codigo.toLowerCase();
      const tar = (decision?.tarifa_por_mil ?? fila.tarifa_por_mil).toLowerCase();
      return cod.includes(q) || act.includes(q) || tar.includes(q);
    });
  }, [filasConEstado, filtro, busqueda]);

  const clavePaginado = `${filtro}|${busqueda}`;
  const limiteActual =
    paginado.clave === clavePaginado ? paginado.limite : BLOQUE_PAGINADO;
  const usaPaginado = filtradas.length > UMBRAL_PAGINADO;
  const visibles = usaPaginado ? filtradas.slice(0, limiteActual) : filtradas;
  const restantes = Math.max(0, filtradas.length - visibles.length);

  if (tabla.filas.length === 0) {
    return (
      <div className="min-h-0 flex-1 overflow-y-auto p-2">
        <Vacio
          titulo="Sin tabla de tarifas extraída"
          accion={
            tabla.paginas.length > 0 ? (
              <Boton
                tamano="sm"
                variante="secundario"
                onClick={() => onVerFolio(tabla.paginas[0])}
              >
                Ver folio candidato f. {tabla.paginas[0]}
              </Boton>
            ) : undefined
          }
        >
          <p>{explicarMotivoVacio(tabla.motivo)}</p>
          {tabla.paginas.length > 0 && (
            <p className="mt-1.5 text-xs text-ink-3">
              Folios revisados como candidatos:{" "}
              <span className="cifra font-semibold text-ink-2">
                {tabla.paginas.map((p) => `f. ${p}`).join(", ")}
              </span>
              .
            </p>
          )}
        </Vacio>
      </div>
    );
  }

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <BannerUnidad
        filasSinUnidad={tabla.filas_sin_unidad}
        folioEncabezado={tabla.folio_encabezado}
        confirmacion={unidad}
        guardando={guardando}
        onVerEncabezado={onVerFolio}
        onConfirmarUnidad={onConfirmarUnidad}
      />

      {/* Filtros y búsqueda */}
      <div className="flex flex-wrap items-center gap-2 border-b border-line bg-panel px-3 py-2">
        <div className="flex items-center gap-1" role="tablist" aria-label="Filtrar filas de tarifas">
          {FILTROS_TARIFAS.map((f) => {
            const on = filtro === f.key;
            return (
              <button
                key={f.key}
                type="button"
                role="tab"
                aria-selected={on}
                onClick={() => setFiltro(f.key)}
                className={cx(
                  "flex h-7 items-center gap-1.5 rounded-md px-2.5 text-xs font-semibold transition-colors",
                  on
                    ? "bg-sheet text-ink shadow-[0_1px_2px_rgb(24_33_30/0.12)]"
                    : "text-ink-2 hover:text-ink",
                )}
              >
                {f.label}
                <span className={cx("cifra text-2xs", on ? "text-ink-2" : "text-ink-3")}>
                  {formatEntero(conteos[f.key])}
                </span>
              </button>
            );
          })}
        </div>

        <div className="relative ml-auto min-w-[180px] flex-1 sm:max-w-[240px]">
          <Search
            className="pointer-events-none absolute top-1/2 left-2.5 size-3.5 -translate-y-1/2 text-ink-3"
            aria-hidden
          />
          <input
            type="search"
            value={busqueda}
            onChange={(e) => setBusqueda(e.target.value)}
            placeholder="Buscar código o actividad…"
            aria-label="Buscar por código CIIU o actividad"
            className="h-7 w-full rounded-md border border-line-strong bg-sheet pr-7 pl-8 text-xs text-ink placeholder:text-ink-3"
          />
          {busqueda && (
            <button
              type="button"
              onClick={() => setBusqueda("")}
              className="absolute top-1/2 right-1.5 -translate-y-1/2 rounded p-0.5 text-ink-3 hover:text-ink"
              aria-label="Limpiar búsqueda"
            >
              <X className="size-3" />
            </button>
          )}
        </div>
      </div>

      {/* Lista de filas */}
      <div className="min-h-0 flex-1 overflow-y-auto">
        {filtradas.length === 0 ? (
          <div className="px-5 py-10 text-xs text-ink-2">
            <p className="font-semibold text-ink">
              Ninguna fila coincide con el filtro o la búsqueda actual.
            </p>
            <p className="mt-1">Prueba cambiando el filtro a «Todas» o limpiando la búsqueda.</p>
          </div>
        ) : (
          <>
            <ul className="divide-y divide-line">
              {visibles.map(({ fila, decision, estado }) => {
                const activa = filaActivaId === fila.id;
                const editando = editandoId === fila.id;
                const badge = BADGE_ESTADO_TARIFA[estado];
                const IconBadge = badge.icon;
                const actividadEfectiva = decision?.actividad ?? fila.actividad;
                const tarifaEfectiva = decision?.tarifa_por_mil ?? fila.tarifa_por_mil;
                const descartada = estado === "descartada";

                return (
                  <li
                    key={fila.id}
                    aria-current={activa ? "true" : undefined}
                    onClick={() => onSeleccionarFila(fila)}
                    className={cx(
                      "relative cursor-pointer px-3.5 py-2.5 transition-colors",
                      activa
                        ? "bg-sheet"
                        : decision || estado === "confirmado_unidad"
                          ? "bg-paper/60 hover:bg-paper"
                          : "bg-sheet hover:bg-paper",
                    )}
                  >
                    {activa && <span aria-hidden className="absolute inset-y-0 left-0 w-0.5 bg-sello" />}

                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0 flex-1">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="cifra inline-flex items-center gap-1 rounded-sm border border-line bg-paper px-1.5 py-0.5 text-2xs font-bold text-ink">
                            <Table2 className="size-3 text-ink-3" aria-hidden />
                            {fila.codigo || "Sin código"}
                          </span>
                          <span
                            className={cx(
                              "inline-flex items-center gap-1 rounded-sm px-1.5 py-0.5 text-2xs font-semibold",
                              badge.clase,
                            )}
                          >
                            <IconBadge className="size-3 shrink-0" aria-hidden strokeWidth={2.25} />
                            {badge.label}
                          </span>
                        </div>
                        <p
                          className={cx(
                            "mt-1 text-[0.8125rem] leading-snug",
                            descartada ? "text-ink-3 line-through" : "text-ink",
                          )}
                        >
                          {actividadEfectiva || "Sin descripción"}
                        </p>
                      </div>

                      <div className="flex shrink-0 flex-col items-end gap-1">
                        <div className="flex items-center gap-1.5">
                          <span
                            className={cx(
                              "cifra text-right text-[0.8125rem] font-semibold",
                              descartada
                                ? "text-ink-3 line-through"
                                : decision?.estado === "corregido"
                                  ? "text-sello-ink"
                                  : "text-ink",
                            )}
                          >
                            {formatPorMil(tarifaEfectiva)}
                          </span>
                          <LlamadaFolio
                            folio={fila.folio}
                            onClick={() => onSeleccionarFila(fila)}
                            activa={activa}
                          />
                        </div>

                        <Boton
                          tamano="sm"
                          variante="fantasma"
                          onClick={(e) => {
                            e.stopPropagation();
                            onSeleccionarFila(fila);
                            setEditandoId((cur) => (cur === fila.id ? null : fila.id));
                          }}
                        >
                          <PenLine className="size-3" aria-hidden />
                          {editando ? "Cerrar" : "Editar"}
                        </Boton>
                      </div>
                    </div>

                    {(estado === "amarillo" || activa) && fila.motivo_texto && !decision && (
                      <p className="mt-1.5 text-xs text-ink-2">{fila.motivo_texto}</p>
                    )}

                    {decision?.nota && (
                      <p className="mt-1 text-2xs text-ink-3">Nota: {decision.nota}</p>
                    )}

                    {editando && (
                      <EditorFilaTarifa
                        key={fila.id}
                        fila={fila}
                        decision={decision}
                        guardando={guardando || guardandoFilaId === fila.id}
                        onGuardar={(tarifaNueva, actividadNueva, nota) => {
                          void manejarDecisionFila(fila.id, {
                            estado: "corregido",
                            tarifa_por_mil: tarifaNueva,
                            actividad: actividadNueva,
                            nota,
                          });
                        }}
                        onConfirmar={(nota) => {
                          void manejarDecisionFila(fila.id, {
                            estado: "confirmado",
                            nota,
                          });
                        }}
                        onDescartar={(nota) => {
                          void manejarDecisionFila(fila.id, {
                            estado: "descartada",
                            nota,
                          });
                        }}
                        onDeshacer={() => {
                          void manejarDecisionFila(fila.id, null);
                        }}
                        onCancelar={() => setEditandoId(null)}
                      />
                    )}
                  </li>
                );
              })}
            </ul>

            {restantes > 0 && (
              <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line bg-paper px-4 py-3 text-xs">
                <span className="cifra text-ink-2">
                  Mostrando {formatEntero(visibles.length)} de {formatEntero(filtradas.length)} filas
                </span>
                <div className="flex items-center gap-2">
                  <Boton
                    tamano="sm"
                    variante="secundario"
                    onClick={() =>
                      setPaginado({
                        clave: clavePaginado,
                        limite: limiteActual + BLOQUE_PAGINADO,
                      })
                    }
                  >
                    Mostrar {formatEntero(Math.min(BLOQUE_PAGINADO, restantes))} más
                  </Boton>
                  <Boton
                    tamano="sm"
                    variante="fantasma"
                    onClick={() =>
                      setPaginado({
                        clave: clavePaginado,
                        limite: filtradas.length,
                      })
                    }
                  >
                    Mostrar todas ({formatEntero(filtradas.length)})
                  </Boton>
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}
