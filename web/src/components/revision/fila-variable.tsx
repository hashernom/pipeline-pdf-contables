"use client";

import { forwardRef } from "react";
import {
  Check,
  CheckCheck,
  CircleSlash,
  Eye,
  Info,
  PenLine,
  SearchX,
  TriangleAlert,
  Undo2,
} from "lucide-react";
import type { CampoFicha, DecisionCampo, SemaforoCampo } from "@/lib/types";
import { SEMAFORO_CAMPO } from "@/lib/etapas";
import { formatValorCampo } from "@/lib/format";
import { Boton, Kbd, cx } from "@/components/ui/base";

/** Llamada de folio: la firma del producto. Lleva al folio y enmarca la cita. */
export function LlamadaFolio({
  folio,
  onClick,
  activa,
}: {
  folio: number | null;
  onClick?: () => void;
  activa?: boolean;
}) {
  if (!folio || folio < 1) {
    return <span className="w-11 shrink-0 text-right text-2xs font-semibold text-ink-3">sin f.</span>;
  }
  return (
    <button
      type="button"
      onClick={(e) => {
        e.stopPropagation();
        onClick?.();
      }}
      className={cx(
        "cifra w-11 shrink-0 rounded-sm px-1 py-0.5 text-right text-2xs font-bold transition-colors",
        activa ? "bg-sello text-white" : "text-sello hover:bg-sello-bg",
      )}
      title={`Ver la cita en el folio ${folio}`}
    >
      f. {folio}
    </button>
  );
}

const SEMAFORO_ESTILO: Record<
  SemaforoCampo,
  { icon: typeof Check; claseFondo: string }
> = {
  verde: { icon: Check, claseFondo: "bg-verde-bg text-verde" },
  amarillo: { icon: TriangleAlert, claseFondo: "bg-ambar-bg text-ambar" },
  sin_extraccion: { icon: CircleSlash, claseFondo: "bg-panel text-ink-2" },
};

const DECISION_ESTILO: Record<
  DecisionCampo["estado"],
  { label: string; icon: typeof CheckCheck; claseFondo: string; claseTexto: string }
> = {
  confirmado: {
    label: "Confirmado",
    icon: CheckCheck,
    claseFondo: "bg-verde-bg text-verde",
    claseTexto: "text-verde",
  },
  corregido: {
    label: "Corregido",
    icon: PenLine,
    claseFondo: "bg-sello-bg text-sello-ink",
    claseTexto: "text-sello-ink",
  },
  no_encontrado: {
    label: "No encontrado",
    icon: SearchX,
    claseFondo: "bg-panel text-ink-2",
    claseTexto: "text-ink-2",
  },
};

function MarcaEstadoCampo({
  semaforo,
  decision,
}: {
  semaforo: SemaforoCampo;
  decision?: DecisionCampo;
}) {
  if (decision) {
    const est = DECISION_ESTILO[decision.estado];
    const Icon = est.icon;
    return (
      <span
        className={cx(
          "inline-flex shrink-0 items-center gap-1 rounded-sm px-1.5 py-0.5 text-2xs font-semibold",
          est.claseFondo,
        )}
      >
        <Icon className="size-3 shrink-0" aria-hidden strokeWidth={2.25} />
        {est.label}
      </span>
    );
  }
  const info = SEMAFORO_CAMPO[semaforo];
  const est = SEMAFORO_ESTILO[semaforo];
  const Icon = est.icon;
  return (
    <span
      className={cx(
        "inline-flex shrink-0 items-center gap-1 rounded-sm px-1.5 py-0.5 text-2xs font-semibold",
        est.claseFondo,
      )}
    >
      <Icon className="size-3 shrink-0" aria-hidden strokeWidth={2.25} />
      {info.nombre}
    </span>
  );
}

interface Props {
  campo: CampoFicha;
  decision?: DecisionCampo;
  activa: boolean;
  mostrarBloque?: boolean;
  viendoMencion?: boolean;
  onSeleccionar: () => void;
  onFolio: () => void;
  onVerMencion?: () => void;
  onConfirmar: () => void;
  onCorregir: () => void;
  onNoEncontrado: () => void;
  onDeshacer: () => void;
  editor?: React.ReactNode;
}

export const FilaVariable = forwardRef<HTMLLIElement, Props>(function FilaVariable(
  {
    campo,
    decision,
    activa,
    mostrarBloque = false,
    viendoMencion = false,
    onSeleccionar,
    onFolio,
    onVerMencion,
    onConfirmar,
    onCorregir,
    onNoEncontrado,
    onDeshacer,
    editor,
  },
  ref,
) {
  const esNoEncontrado = decision?.estado === "no_encontrado";
  const valorEfectivo = decision
    ? decision.estado === "no_encontrado"
      ? null
      : (decision.valor ?? campo.valor)
    : campo.valor;
  const folioEfectivo = decision
    ? decision.estado === "no_encontrado"
      ? null
      : (decision.folio ?? campo.folio)
    : campo.folio;
  const citaEfectiva = decision
    ? decision.estado === "no_encontrado"
      ? null
      : (decision.cita ?? campo.cita)
    : campo.cita;

  const valorTexto = esNoEncontrado
    ? "No encontrado"
    : formatValorCampo(valorEfectivo, campo.tipo);
  const sinValor = esNoEncontrado || valorEfectivo === null || !valorEfectivo.trim();
  const estDecision = decision ? DECISION_ESTILO[decision.estado] : null;
  const esSinExtraccion = campo.semaforo === "sin_extraccion";

  return (
    <li
      ref={ref}
      aria-current={activa ? "true" : undefined}
      className={cx(
        "group relative scroll-mt-10 border-b border-line last:border-b-0",
        activa ? "bg-sheet" : decision ? "bg-paper/60" : "bg-sheet",
      )}
    >
      {activa && <span aria-hidden className="absolute inset-y-0 left-0 w-0.5 bg-sello" />}

      <div
        onClick={onSeleccionar}
        className={cx(
          "flex w-full cursor-pointer items-start justify-between gap-3 py-2.5 pr-3 pl-4 text-left",
          !activa && "hover:bg-paper",
        )}
      >
        <div className="min-w-0 flex-1">
          <button
            type="button"
            onClick={(ev) => {
              ev.stopPropagation();
              onSeleccionar();
            }}
            className={cx(
              "block w-full text-left text-[0.8125rem] leading-snug",
              activa ? "font-semibold text-ink" : decision ? "text-ink-2" : "font-medium text-ink",
            )}
          >
            {campo.nombre}
          </button>
          {mostrarBloque && (
            <span className="mt-0.5 block truncate text-2xs text-ink-3">
              {campo.bloque_nombre}
            </span>
          )}
        </div>

        <div className="flex shrink-0 items-center gap-2 pt-0.5">
          <span
            className={cx(
              "max-w-[140px] truncate text-[0.8125rem]",
              campo.tipo === "numero" && "cifra text-right",
              decision?.estado === "corregido"
                ? "font-semibold text-sello-ink"
                : sinValor
                  ? "text-ink-3"
                  : "font-semibold text-ink",
            )}
            title={valorTexto}
          >
            {valorTexto}
          </span>
          <LlamadaFolio folio={folioEfectivo} onClick={onFolio} activa={activa && !!folioEfectivo && !viendoMencion} />
          <MarcaEstadoCampo semaforo={campo.semaforo} decision={decision} />
        </div>
      </div>

      {activa && (
        <div className="aparece space-y-2.5 pr-3 pb-3.5 pl-4">
          {campo.criterio && (
            <p className="max-w-[68ch] text-xs text-ink-3">{campo.criterio}</p>
          )}

          {citaEfectiva ? (
            <figure className="rounded-sm border border-sello-line bg-sello-bg/50 px-2.5 py-2">
              <blockquote className="text-[0.8125rem] leading-snug text-ink">
                «{citaEfectiva}»
              </blockquote>
              <figcaption className="mt-1 text-2xs font-semibold text-sello-ink">
                Cita literal · folio {folioEfectivo ?? "—"}
                {campo.articulo && decision?.estado !== "corregido" && ` · ${campo.articulo}`}
                {decision?.estado === "corregido" && " · marcada por usted"}
              </figcaption>
            </figure>
          ) : (
            <p className="rounded-sm border border-dashed border-line-strong bg-paper/75 px-2.5 py-2 text-xs text-ink-2">
              {decision?.estado === "no_encontrado"
                ? `Confirmó que el acuerdo no reporta este dato.${decision.motivo ? ` (${decision.motivo})` : ""}`
                : "No hay cita extraída para este campo. Búsquelo en el PDF y márquelo con «Corregir», o confírmelo como «No encontrado»."}
            </p>
          )}

          {campo.motivo_texto && !decision && (
            <div
              className={cx(
                "flex items-start gap-2 rounded-sm border px-2.5 py-1.5 text-xs",
                campo.semaforo === "amarillo"
                  ? "border-ambar-line bg-ambar-bg/45 text-ink"
                  : campo.semaforo === "verde"
                    ? "border-verde-line bg-verde-bg/45 text-verde"
                    : "border-line bg-paper text-ink-2",
              )}
            >
              {campo.semaforo === "amarillo" ? (
                <TriangleAlert className="mt-0.5 size-3.5 shrink-0 text-ambar" aria-hidden />
              ) : campo.semaforo === "verde" ? (
                <Check className="mt-0.5 size-3.5 shrink-0 text-verde" aria-hidden />
              ) : (
                <Info className="mt-0.5 size-3.5 shrink-0 text-ink-3" aria-hidden />
              )}
              <span>{campo.motivo_texto}</span>
            </div>
          )}

          {campo.mencion && (
            <div
              className={cx(
                "rounded-sm border px-3 py-2",
                viendoMencion
                  ? "border-ambar-mark bg-ambar-bg/85"
                  : "border-ambar-line bg-ambar-bg/50",
              )}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1.5 text-2xs font-semibold text-ambar">
                  <TriangleAlert className="size-3.5 shrink-0" aria-hidden />
                  Mención encontrada en folio {campo.mencion.folio}
                </span>
                <Boton
                  tamano="sm"
                  variante="secundario"
                  onClick={(e) => {
                    e.stopPropagation();
                    onVerMencion?.();
                  }}
                >
                  <Eye className="size-3.5 text-ambar" aria-hidden />
                  {viendoMencion
                    ? `Enfocada en f. ${campo.mencion.folio}`
                    : `Ver mención en f. ${campo.mencion.folio}`}
                </Boton>
              </div>
              <blockquote className="mt-1.5 text-xs leading-snug text-ink">
                «{campo.mencion.extracto}»
              </blockquote>
            </div>
          )}

          {editor ??
            (decision ? (
              <div className="flex flex-wrap items-center gap-2 pt-0.5">
                <span className={cx("text-xs font-semibold", estDecision?.claseTexto)}>
                  {estDecision?.label}
                </span>
                {decision.motivo && (
                  <span className="text-xs text-ink-3">· {decision.motivo}</span>
                )}
                <Boton tamano="sm" variante="fantasma" className="ml-auto" onClick={onDeshacer}>
                  <Undo2 className="size-3.5" aria-hidden />
                  Deshacer <Kbd>U</Kbd>
                </Boton>
              </div>
            ) : (
              <div className="flex flex-wrap items-center gap-2 pt-0.5">
                {!esSinExtraccion && (
                  <Boton tamano="sm" variante="primario" onClick={onConfirmar}>
                    <CheckCheck className="size-3.5" aria-hidden />
                    Confirmar <Kbd oscuro>↵</Kbd>
                  </Boton>
                )}
                <Boton
                  tamano="sm"
                  variante={esSinExtraccion ? "primario" : "secundario"}
                  onClick={onCorregir}
                >
                  <PenLine className="size-3.5" aria-hidden />
                  {esSinExtraccion ? "Ubicar en el PDF" : "Corregir"}
                  <Kbd oscuro={esSinExtraccion}>{esSinExtraccion ? "↵" : "E"}</Kbd>
                </Boton>
                <Boton tamano="sm" variante={esSinExtraccion ? "secundario" : "fantasma"} onClick={onNoEncontrado}>
                  <SearchX className="size-3.5" aria-hidden />
                  No encontrado <Kbd>N</Kbd>
                </Boton>
              </div>
            ))}
        </div>
      )}
    </li>
  );
});
