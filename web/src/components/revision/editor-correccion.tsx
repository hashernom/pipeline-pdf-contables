"use client";

import { useEffect, useRef, useState } from "react";
import { Crosshair, TriangleAlert } from "lucide-react";
import type { Caja, CampoFicha, DecisionCampo } from "@/lib/types";
import type { Marca } from "@/components/pdf/visor-pdf";
import { Boton, Kbd, cx } from "@/components/ui/base";

const OPCIONES_SI_NO: { value: "si" | "no" | "no_aplica"; label: string }[] = [
  { value: "si", label: "Sí" },
  { value: "no", label: "No" },
  { value: "no_aplica", label: "No aplica" },
];

const MOTIVOS_ICA = [
  "Corregido tras revisar el acuerdo",
  "El dato estaba en otro artículo o folio",
  "El modelo omitió una excepción o condición",
  "La mención detectada sí o no aplica al campo",
  "Otro",
];

function normalizarSiNoInicial(v: string | null | undefined): string {
  const limpio = (v ?? "").trim().toLowerCase();
  if (limpio === "si" || limpio === "sí") return "si";
  if (limpio === "no") return "no";
  if (limpio === "no_aplica" || limpio === "no aplica") return "no_aplica";
  return "";
}

export interface CorreccionIca {
  valor: string | null;
  folio: number;
  cita: string;
  caja: Caja | null;
  motivo: string;
}

export function EditorCorreccion({
  campo,
  decisionPrevia,
  marca,
  marcando,
  guardando = false,
  onMarcar,
  onGuardar,
  onCancelar,
}: {
  campo: CampoFicha;
  decisionPrevia?: DecisionCampo;
  /** Última marca hecha en el PDF mientras el editor está abierto. */
  marca: Marca | null;
  marcando: boolean;
  guardando?: boolean;
  onMarcar: () => void;
  onGuardar: (c: CorreccionIca) => void;
  onCancelar: () => void;
}) {
  const valorInicial = (() => {
    const base =
      decisionPrevia && decisionPrevia.estado !== "no_encontrado"
        ? decisionPrevia.valor
        : campo.valor;
    if (campo.tipo === "si_no") return normalizarSiNoInicial(base);
    return base ?? "";
  })();

  const folioInicial =
    decisionPrevia && decisionPrevia.estado !== "no_encontrado"
      ? (decisionPrevia.folio ?? campo.folio)
      : campo.folio;

  const citaInicial =
    decisionPrevia && decisionPrevia.estado !== "no_encontrado"
      ? (decisionPrevia.cita ?? campo.cita ?? "")
      : (campo.cita ?? "");

  const cajaInicial =
    decisionPrevia && decisionPrevia.estado !== "no_encontrado"
      ? (decisionPrevia.caja ?? campo.caja)
      : campo.caja;

  const [valor, setValor] = useState<string>(valorInicial);
  const [tocado, setTocado] = useState(false);
  const [folio, setFolio] = useState<number | null>(folioInicial);
  const [cita, setCita] = useState<string>(citaInicial);
  const [caja, setCaja] = useState<Caja | null>(cajaInicial);
  const [motivo, setMotivo] = useState<string>(MOTIVOS_ICA[0]);
  const [otroMotivo, setOtroMotivo] = useState<string>("");
  const [error, setError] = useState<string | null>(null);

  const primerControlRef = useRef<HTMLInputElement & HTMLTextAreaElement & HTMLButtonElement>(null);

  useEffect(() => {
    primerControlRef.current?.focus();
  }, []);

  // Sincroniza una nueva marca trazada por arrastre en VisorPdf (patrón derivado de props).
  const [marcaVista, setMarcaVista] = useState<Marca | null>(null);
  if (marca && marca !== marcaVista) {
    setMarcaVista(marca);
    setCita(marca.texto);
    setFolio(marca.folio);
    setCaja(marca.caja);
    setError(null);
    if (!tocado && campo.tipo === "numero") {
      const numeros = marca.texto.match(/\d+(?:[.,]\d+)?/g);
      if (numeros?.length) setValor(numeros[numeros.length - 1]);
    }
  }

  const valorLimpio = valor.trim();
  const valorValido = (() => {
    if (campo.tipo === "si_no") {
      return valorLimpio === "si" || valorLimpio === "no" || valorLimpio === "no_aplica";
    }
    if (campo.tipo === "numero") {
      return /^-?\d+(?:[.,]\d+)?$/.test(valorLimpio);
    }
    return valorLimpio.length > 0;
  })();

  const folioValido = folio !== null && Number.isInteger(folio) && folio >= 1;
  const citaValida = cita.trim().length > 0;
  const puedeGuardar = valorValido && folioValido && citaValida && !guardando;

  const intentarGuardar = () => {
    if (!valorValido) {
      setError(
        campo.tipo === "si_no"
          ? "Seleccione Sí, No o No aplica."
          : campo.tipo === "numero"
            ? "Ingrese un valor numérico válido (ej. 10 o 7.5)."
            : `Escriba un valor para «${campo.nombre}».`,
      );
      return;
    }
    if (!folioValido || !citaValida) {
      setError("Se exige un folio (≥ 1) y la cita literal del acuerdo para guardar la corrección.");
      return;
    }
    setError(null);
    onGuardar({
      valor: campo.tipo === "numero" ? valorLimpio.replace(",", ".") : valorLimpio,
      folio,
      cita: cita.trim(),
      caja,
      motivo: motivo === "Otro" ? otroMotivo.trim() || "Otro" : motivo,
    });
  };

  const onKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
      e.preventDefault();
      intentarGuardar();
    } else if (e.key === "Escape" && !marcando) {
      e.preventDefault();
      e.stopPropagation();
      onCancelar();
    }
  };

  const claseCampo =
    "w-full rounded-md border border-line-strong bg-sheet px-2.5 text-[0.8125rem] text-ink placeholder:text-ink-3";

  return (
    <div
      className="aparece mt-2 grid gap-3 rounded-md border border-line bg-paper p-3"
      onClick={(e) => e.stopPropagation()}
      onKeyDown={onKeyDown}
    >
      <div className="grid gap-3 sm:grid-cols-[1fr_auto]">
        <div className="grid gap-1">
          <span className="text-2xs font-semibold text-ink-2">Valor corregido</span>
          {campo.tipo === "si_no" ? (
            <div className="inline-flex flex-wrap gap-1.5" role="radiogroup" aria-label="Valor corregido">
              {OPCIONES_SI_NO.map((op, i) => {
                const activo = valor === op.value;
                return (
                  <button
                    key={op.value}
                    ref={i === 0 ? primerControlRef : undefined}
                    type="button"
                    role="radio"
                    aria-checked={activo}
                    onClick={() => {
                      setValor(op.value);
                      setTocado(true);
                      setError(null);
                    }}
                    className={cx(
                      "h-8 rounded-md border px-3 text-xs font-semibold transition-colors",
                      activo
                        ? "border-rail bg-rail text-rail-ink"
                        : "border-line-strong bg-sheet text-ink hover:bg-panel",
                    )}
                  >
                    {op.label}
                  </button>
                );
              })}
            </div>
          ) : campo.tipo === "numero" ? (
            <input
              ref={primerControlRef}
              type="text"
              inputMode="decimal"
              value={valor}
              onChange={(e) => {
                setValor(e.target.value);
                setTocado(true);
                setError(null);
              }}
              placeholder="Ej. 7 o 4.5"
              className={cx(claseCampo, "cifra h-8 text-right font-semibold")}
            />
          ) : (
            <textarea
              ref={primerControlRef}
              rows={2}
              value={valor}
              onChange={(e) => {
                setValor(e.target.value);
                setTocado(true);
                setError(null);
              }}
              placeholder="Texto exacto según el acuerdo"
              className={cx(claseCampo, "resize-y py-1.5")}
            />
          )}
        </div>

        <label className="grid content-start gap-1">
          <span className="text-2xs font-semibold text-ink-2">Folio *</span>
          <input
            type="number"
            min={1}
            inputMode="numeric"
            value={folio ?? ""}
            onChange={(e) => {
              const val = e.target.value.trim();
              const num = val ? Number(val) : null;
              const valido = num !== null && Number.isInteger(num) && num >= 1 ? num : null;
              if (valido !== folio) setCaja(null);
              setFolio(valido);
              setError(null);
            }}
            className={cx(claseCampo, "cifra h-8 w-20 text-center font-semibold")}
          />
        </label>
      </div>

      <div className="grid gap-1.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-2xs font-semibold text-ink-2">Cita literal del acuerdo *</span>
          <div className="flex flex-wrap items-center gap-1.5">
            {campo.mencion && !cita.trim() && (
              <Boton
                tamano="sm"
                variante="fantasma"
                onClick={() => {
                  if (!campo.mencion) return;
                  setCita(campo.mencion.extracto);
                  setFolio(campo.mencion.folio);
                  setCaja(campo.mencion.caja);
                  setError(null);
                }}
              >
                Usar mención f. {campo.mencion.folio}
              </Boton>
            )}
            <Boton tamano="sm" variante={marcando ? "primario" : "secundario"} onClick={onMarcar}>
              <Crosshair className="size-3.5" aria-hidden />
              {marcando ? "Marcando en el PDF…" : "Marcar cita en el PDF"}
              <Kbd oscuro={marcando}>M</Kbd>
            </Boton>
          </div>
        </div>
        <textarea
          value={cita}
          onChange={(e) => {
            setCita(e.target.value);
            setError(null);
          }}
          rows={2}
          placeholder="Arrastre un rectángulo en el visor PDF o copie el fragmento literal aquí"
          className="w-full resize-y rounded-md border border-sello-line bg-sheet px-2.5 py-1.5 text-[0.8125rem] text-ink placeholder:text-ink-3"
        />
        {(!folioValido || !citaValida) && (
          <p className="text-2xs text-ink-3">
            Principio Folio: indique un folio (≥ 1) y la cita literal para habilitar el guardado.
          </p>
        )}
      </div>

      <label className="grid gap-1">
        <span className="text-2xs font-semibold text-ink-2">Motivo (opcional)</span>
        <div className="flex flex-wrap gap-2">
          <select
            value={motivo}
            onChange={(e) => setMotivo(e.target.value)}
            className={cx(claseCampo, "h-8 flex-1")}
          >
            {MOTIVOS_ICA.map((m) => (
              <option key={m} value={m}>
                {m}
              </option>
            ))}
          </select>
          {motivo === "Otro" && (
            <input
              value={otroMotivo}
              onChange={(e) => setOtroMotivo(e.target.value)}
              placeholder="Describa brevemente el motivo"
              className={cx(claseCampo, "h-8 flex-1")}
            />
          )}
        </div>
      </label>

      {error && (
        <p role="alert" className="flex items-start gap-1.5 text-xs font-semibold text-rojo">
          <TriangleAlert className="mt-px size-3.5 shrink-0" aria-hidden />
          {error}
        </p>
      )}

      <div className="flex items-center justify-end gap-2">
        <Boton tamano="sm" variante="fantasma" onClick={onCancelar} disabled={guardando}>
          Cancelar <Kbd>Esc</Kbd>
        </Boton>
        <Boton
          tamano="sm"
          variante="primario"
          onClick={intentarGuardar}
          disabled={!puedeGuardar}
        >
          Guardar corrección <Kbd oscuro>Ctrl ↵</Kbd>
        </Boton>
      </div>
    </div>
  );
}
