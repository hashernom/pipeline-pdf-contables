"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { FileUp, Loader2, OctagonX, Upload } from "lucide-react";
import { ErrorApi, subirDocumento } from "@/lib/data";
import { formatEntero } from "@/lib/format";
import { Boton, Hoja, cx } from "@/components/ui/base";

function formatTamano(bytes: number): string {
  if (bytes < 1024) return `${formatEntero(bytes)} B`;
  const kb = bytes / 1024;
  if (kb < 1024) return `${Math.round(kb)} KB`;
  const mb = kb / 1024;
  return `${mb.toFixed(1).replace(".", ",")} MB`;
}

function esPdf(archivo: File): boolean {
  return archivo.name.toLowerCase().endsWith(".pdf");
}

export function SubidaPdf() {
  const router = useRouter();
  const inputRef = useRef<HTMLInputElement>(null);
  const arrastreProfundidad = useRef(0);

  const [arrastrando, setArrastrando] = useState(false);
  const [subiendo, setSubiendo] = useState(false);
  const [archivoActual, setArchivoActual] = useState<{ nombre: string; tamano: number } | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Con cacheComponents activo en Next, navegar fuera oculta la ruta en <Activity> sin desmontarla;
  // limpiar el estado al salir garantiza que la zona vuelva habilitada al regresar a portada.
  useEffect(() => {
    return () => {
      setSubiendo(false);
      setArrastrando(false);
      arrastreProfundidad.current = 0;
    };
  }, []);

  const enviarArchivo = async (archivo: File) => {
    if (subiendo) return;

    setError(null);
    if (!esPdf(archivo)) {
      setArchivoActual({ nombre: archivo.name, tamano: archivo.size });
      setError("Solo se aceptan archivos con extensión .pdf. Elige un acuerdo municipal en formato PDF.");
      return;
    }

    if (archivo.size === 0) {
      setArchivoActual({ nombre: archivo.name, tamano: archivo.size });
      setError("El archivo seleccionado está vacío.");
      return;
    }

    setArchivoActual({ nombre: archivo.name, tamano: archivo.size });
    setSubiendo(true);

    try {
      const res = await subirDocumento(archivo);
      router.push(`/documentos/${res.id}`);
    } catch (err) {
      if (err instanceof ErrorApi) {
        setError(err.message);
      } else {
        setError(
          "No se pudo conectar con el motor local para subir el PDF. Verifica que esté encendido e intenta de nuevo.",
        );
      }
    } finally {
      setSubiendo(false);
    }
  };

  const alCambiarInput = (e: React.ChangeEvent<HTMLInputElement>) => {
    const archivo = e.target.files?.[0];
    e.target.value = "";
    if (!archivo) return;
    void enviarArchivo(archivo);
  };

  const alEntrarArrastre = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    arrastreProfundidad.current += 1;
    if (!subiendo) setArrastrando(true);
  };

  const alSalirArrastre = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    arrastreProfundidad.current = Math.max(0, arrastreProfundidad.current - 1);
    if (arrastreProfundidad.current === 0) {
      setArrastrando(false);
    }
  };

  const alSobreArrastre = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    if (!subiendo && e.dataTransfer) {
      e.dataTransfer.dropEffect = "copy";
    }
  };

  const alSoltar = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    arrastreProfundidad.current = 0;
    setArrastrando(false);
    if (subiendo) return;

    const archivos = Array.from(e.dataTransfer.files);
    if (archivos.length === 0) return;
    if (archivos.length > 1) {
      setError("Suelta un archivo PDF a la vez.");
      return;
    }
    void enviarArchivo(archivos[0]);
  };

  const abrirSelector = () => {
    if (subiendo) return;
    inputRef.current?.click();
  };

  return (
    <Hoja className="p-4 sm:p-5">
      <input
        ref={inputRef}
        type="file"
        accept="application/pdf,.pdf"
        onChange={alCambiarInput}
        className="sr-only"
        aria-label="Seleccionar acuerdo municipal en PDF"
        disabled={subiendo}
      />

      <div
        onDragEnter={alEntrarArrastre}
        onDragLeave={alSalirArrastre}
        onDragOver={alSobreArrastre}
        onDrop={alSoltar}
        onClick={(e) => {
          if ((e.target as HTMLElement).closest("button")) return;
          abrirSelector();
        }}
        className={cx(
          "flex flex-col items-start justify-between gap-5 rounded-md border border-dashed px-6 py-7 transition-colors sm:flex-row sm:items-center",
          subiendo
            ? "cursor-wait border-line-strong bg-panel/60"
            : arrastrando
              ? "cursor-copy border-rail bg-rail/6"
              : "cursor-pointer border-line-strong bg-paper/65 hover:border-rail hover:bg-paper",
        )}
      >
        <div className="flex min-w-0 items-start gap-4">
          <div className="flex size-10 shrink-0 items-center justify-center rounded-md border border-line bg-sheet text-rail">
            {subiendo ? <Loader2 className="size-5 animate-spin" aria-hidden /> : <FileUp className="size-5" aria-hidden />}
          </div>
          <div className="min-w-0">
            <h2 className="text-[0.9375rem] font-bold text-ink">
              {subiendo ? "Subiendo acuerdo al motor…" : "Subir acuerdo municipal en PDF"}
            </h2>
            <p className="mt-1 max-w-[62ch] text-[0.8125rem] text-ink-2">
              {subiendo
                ? "Verificando el archivo y preparando el espacio de extracción en vivo."
                : "Arrastra un PDF aquí o elígelo desde tu equipo. El motor extrae la ficha del ICA y la tabla de tarifas con su cita y su folio."}
            </p>
            {archivoActual && (
              <p className="mt-2 inline-flex max-w-full items-center gap-2 rounded-sm border border-line bg-sheet px-2.5 py-1 text-xs text-ink">
                <span className="truncate font-medium">{archivoActual.nombre}</span>
                <span className="cifra shrink-0 text-ink-3">{formatTamano(archivoActual.tamano)}</span>
              </p>
            )}
          </div>
        </div>

        <div className="shrink-0">
          <Boton variante="primario" onClick={abrirSelector} disabled={subiendo}>
            {subiendo ? (
              <>
                <Loader2 className="size-4 animate-spin" aria-hidden />
                Enviando PDF…
              </>
            ) : (
              <>
                <Upload className="size-4" aria-hidden />
                Elegir PDF
              </>
            )}
          </Boton>
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="mt-3 flex items-start gap-2 rounded-md border border-rojo-line bg-rojo-bg px-3.5 py-2.5 text-[0.8125rem] text-rojo"
        >
          <OctagonX className="mt-0.5 size-4 shrink-0" aria-hidden />
          <p className="min-w-0 flex-1 font-medium">{error}</p>
        </div>
      )}
    </Hoja>
  );
}
