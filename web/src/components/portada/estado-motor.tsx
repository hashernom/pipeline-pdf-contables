"use client";

import { useEffect, useState } from "react";
import { Check, Copy, OctagonX, RefreshCw, TriangleAlert } from "lucide-react";
import { obtenerSalud } from "@/lib/data";
import type { EstadoSalud } from "@/lib/types";
import { Boton } from "@/components/ui/base";

type EstadoCarga =
  | { tipo: "cargando" }
  | { tipo: "conectado"; salud: EstadoSalud }
  | { tipo: "desconectado"; detalle: string };

const COMANDO_SERVIDOR = "uv run --directory motor motor servir";

function nombreProveedor(proveedor: string): string {
  if (proveedor === "opencode_go") return "OpenCode Go";
  if (proveedor === "deepseek") return "DeepSeek";
  return proveedor;
}

export function EstadoMotor() {
  const [estado, setEstado] = useState<EstadoCarga>({ tipo: "cargando" });
  const [reintentando, setReintentando] = useState(false);
  const [copiado, setCopiado] = useState(false);

  useEffect(() => {
    let activo = true;
    obtenerSalud()
      .then((salud) => {
        if (!activo) return;
        if (!salud.ok) {
          setEstado({
            tipo: "desconectado",
            detalle: "El servicio local respondió con un estado no disponible.",
          });
          return;
        }
        setEstado({ tipo: "conectado", salud });
      })
      .catch(() => {
        if (!activo) return;
        setEstado({
          tipo: "desconectado",
          detalle: "No hay respuesta del motor local en este equipo.",
        });
      });

    return () => {
      activo = false;
    };
  }, []);

  const reintentar = async () => {
    setReintentando(true);
    try {
      const salud = await obtenerSalud();
      if (!salud.ok) {
        setEstado({
          tipo: "desconectado",
          detalle: "El servicio local respondió con un estado no disponible.",
        });
        return;
      }
      setEstado({ tipo: "conectado", salud });
      window.dispatchEvent(new CustomEvent("folio:motor-conectado"));
    } catch {
      setEstado({
        tipo: "desconectado",
        detalle: "No hay respuesta del motor local en este equipo.",
      });
    } finally {
      setReintentando(false);
    }
  };

  const copiarComando = async () => {
    try {
      await navigator.clipboard.writeText(COMANDO_SERVIDOR);
      setCopiado(true);
      window.setTimeout(() => setCopiado(false), 1800);
    } catch {
      // El navegador puede negar acceso al portapapeles; el comando sigue visible y seleccionable.
    }
  };

  if (estado.tipo === "cargando") {
    return (
      <div
        role="status"
        className="flex items-center justify-between gap-4 rounded-md border border-line bg-sheet px-4 py-2.5 text-xs text-ink-3"
      >
        <span className="inline-flex items-center gap-2">
          <span className="size-2 animate-pulse rounded-full bg-line-strong" aria-hidden />
          Comprobando conexión con el motor local…
        </span>
      </div>
    );
  }

  if (estado.tipo === "desconectado") {
    return (
      <div
        role="alert"
        className="rounded-md border border-rojo-line bg-rojo-bg px-4 py-3 text-[0.8125rem] text-ink"
      >
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="flex min-w-0 flex-1 items-start gap-2.5">
            <OctagonX className="mt-0.5 size-4 shrink-0 text-rojo" aria-hidden />
            <div className="min-w-0">
              <p className="font-semibold text-rojo">Motor desconectado</p>
              <p className="mt-0.5 max-w-[68ch] text-ink-2">
                {estado.detalle} Enciéndelo en una terminal desde la carpeta del proyecto para subir o revisar acuerdos:
              </p>
              <div className="mt-2 flex flex-wrap items-center gap-2">
                <code className="select-all rounded-sm border border-rojo-line bg-sheet px-2.5 py-1 font-mono text-xs text-ink">
                  {COMANDO_SERVIDOR}
                </code>
                <Boton tamano="sm" variante="secundario" onClick={copiarComando}>
                  {copiado ? (
                    <>
                      <Check className="size-3.5 text-verde" aria-hidden />
                      Copiado
                    </>
                  ) : (
                    <>
                      <Copy className="size-3.5" aria-hidden />
                      Copiar comando
                    </>
                  )}
                </Boton>
              </div>
            </div>
          </div>
          <Boton variante="peligro" tamano="sm" onClick={reintentar} disabled={reintentando}>
            <RefreshCw className={reintentando ? "size-3.5 animate-spin" : "size-3.5"} aria-hidden />
            {reintentando ? "Comprobando…" : "Reintentar conexión"}
          </Boton>
        </div>
      </div>
    );
  }

  const { salud } = estado;

  if (!salud.tiene_clave) {
    return (
      <div
        role="status"
        className="rounded-md border border-ambar-line bg-ambar-bg px-4 py-3 text-[0.8125rem] text-ink"
      >
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="flex min-w-0 flex-1 items-start gap-2.5">
            <TriangleAlert className="mt-0.5 size-4 shrink-0 text-ambar" aria-hidden />
            <div className="min-w-0">
              <p className="font-semibold text-ambar">Motor conectado sin clave de modelo</p>
              <p className="mt-0.5 max-w-[70ch] text-ink-2">
                Falta configurar <code className="rounded-sm bg-sheet/80 px-1 py-0.5 font-mono text-xs text-ink">OPENCODE_GO_API_KEY</code> (o{" "}
                <code className="rounded-sm bg-sheet/80 px-1 py-0.5 font-mono text-xs text-ink">DEEPSEEK_API_KEY</code>) en la terminal del servidor.
                Igual puedes revisar acuerdos ya procesados o extraer la tabla de tarifas sin modelo.
              </p>
            </div>
          </div>
          <span className="cifra text-2xs font-semibold text-ambar">
            {salud.version_verde} · {salud.version_tarifas}
          </span>
        </div>
      </div>
    );
  }

  return (
    <div
      role="status"
      className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 rounded-md border border-line bg-sheet px-4 py-2.5 text-xs"
    >
      <span className="inline-flex items-center gap-2 text-ink">
        <span className="size-2 shrink-0 rounded-full bg-verde" aria-hidden />
        <Check className="size-3.5 shrink-0 text-verde" aria-hidden strokeWidth={2.25} />
        <span className="font-semibold text-verde">Conectado</span>
        <span className="text-ink-3" aria-hidden>
          ·
        </span>
        <span className="font-medium text-ink">{nombreProveedor(salud.proveedor)}</span>
      </span>
      <span className="cifra text-2xs text-ink-3">
        {salud.version_verde} · {salud.version_tarifas}
      </span>
    </div>
  );
}
