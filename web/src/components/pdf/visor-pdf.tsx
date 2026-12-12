"use client";

import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import type { PDFDocumentProxy, PDFPageProxy } from "pdfjs-dist";
import {
  Check,
  ChevronLeft,
  ChevronRight,
  Crosshair,
  Eye,
  EyeOff,
  Info,
  Minus,
  Plus,
  ScanText,
  TriangleAlert,
} from "lucide-react";
import type { Caja, PaginaInfo, TipoPagina } from "@/lib/types";
import { cx, Kbd } from "@/components/ui/base";

export interface Resaltado {
  folio: number;
  caja: Caja;
  etiqueta: string;
  /** "cita" (respaldo de la ficha o fila de tarifa) o "mencion" (hallazgo sospechoso a revisar). */
  tipo?: "cita" | "mencion";
  /** Cambia cuando el usuario pide volver a enfocar la misma cita. */
  pulso?: number;
}

export interface Marca {
  folio: number;
  caja: Caja;
  texto: string;
}

export interface MarcaDocumento {
  id: string;
  folio: number;
  caja: Caja;
  estado: "verde" | "amarillo";
  origen: "campo" | "mencion" | "tarifa";
  etiqueta: string;
  detalle?: string;
  activa?: boolean;
}

interface Props {
  url: string;
  folio: number;
  onFolio: (n: number) => void;
  paginas: PaginaInfo[];
  resaltado: Resaltado | null;
  avisoSinCaja?: string | null;
  marcas?: MarcaDocumento[];
  onSeleccionarMarca?: (marca: MarcaDocumento) => void;
  /** Modo de marcado: arrastrar un rectángulo para fijar una cita nueva. */
  marcando?: boolean;
  onMarca?: (m: Marca) => void;
}

const ZOOMS = [0.75, 0.9, 1, 1.15, 1.35, 1.6, 2];

const ETIQUETA_TIPO_PAGINA: Partial<
  Record<TipoPagina, { texto: string; clase: string; tipoIcono: "ocr" | "alerta" | "vacia" }>
> = {
  escaneada: {
    texto: "Escaneada (sin texto)",
    clase: "border-ambar-line bg-ambar-bg text-ambar",
    tipoIcono: "ocr",
  },
  texto_corrupto: {
    texto: "Texto ilegible",
    clase: "border-ambar-line bg-ambar-bg text-ambar",
    tipoIcono: "alerta",
  },
  capa_ocr: {
    texto: "Capa OCR",
    clase: "border-line bg-sheet text-ink-2",
    tipoIcono: "ocr",
  },
  vacia: {
    texto: "Página vacía",
    clase: "border-line bg-sheet text-ink-3",
    tipoIcono: "vacia",
  },
};

let pdfjsPromise: Promise<typeof import("pdfjs-dist")> | null = null;
function cargarPdfjs() {
  pdfjsPromise ??= import("pdfjs-dist").then((m) => {
    m.GlobalWorkerOptions.workerSrc = "/pdf.worker.min.mjs";
    return m;
  });
  return pdfjsPromise;
}

export function VisorPdf({
  url,
  folio,
  onFolio,
  paginas,
  resaltado,
  avisoSinCaja,
  marcas,
  onSeleccionarMarca,
  marcando = false,
  onMarca,
}: Props) {
  const [doc, setDoc] = useState<PDFDocumentProxy | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [zoomIdx, setZoomIdx] = useState(2);
  const [ancho, setAncho] = useState(0);
  const [tamPagina, setTamPagina] = useState<{ w: number; h: number } | null>(null);
  const [mostrarTodas, setMostrarTodas] = useState(true);
  // Clave del último render terminado; mientras no coincida con la vista pedida, está renderizando.
  const [renderListo, setRenderListo] = useState<string | null>(null);
  const marcoRef = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const paginaRef = useRef<PDFPageProxy | null>(null);

  // Carga del documento.
  useEffect(() => {
    let vivo = true;
    let tarea: { destroy: () => Promise<void> } | null = null;
    cargarPdfjs()
      .then((pdfjs) => {
        const t = pdfjs.getDocument({ url });
        tarea = t;
        return t.promise;
      })
      .then((d) => {
        if (!vivo) return;
        setError(null);
        setDoc(d);
      })
      .catch(() => {
        if (!vivo) return;
        setError("No se pudo abrir el PDF. Revise que el motor local esté activo y vuelva a intentarlo.");
      });
    return () => {
      vivo = false;
      void tarea?.destroy();
    };
  }, [url]);

  // Ancho disponible.
  useLayoutEffect(() => {
    const el = scrollRef.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setAncho(e.contentRect.width));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const total = Math.max(1, doc?.numPages ?? paginas.length);
  // Ancho cuantizado: evita re-renderizar por cambios mínimos (p. ej. al aparecer la barra de scroll).
  const anchoQ = Math.round(ancho / 16) * 16;
  const claveRender = `${folio}|${zoomIdx}|${anchoQ}`;
  const renderizando = renderListo !== claveRender;
  const escalaBase = tamPagina && anchoQ ? Math.max(0.4, (anchoQ - 48) / tamPagina.w) : 1;
  const escala = escalaBase * ZOOMS[zoomIdx];

  // Render de la página actual. Los renders se encadenan: PDF.js no admite dos
  // render() simultáneos sobre el mismo canvas, ni siquiera mientras uno se cancela.
  const colaRender = useRef<Promise<void>>(Promise.resolve());
  useEffect(() => {
    if (!doc || !anchoQ) return;
    let cancelado = false;
    let tarea: ReturnType<PDFPageProxy["render"]> | null = null;
    const clave = `${folio}|${zoomIdx}|${anchoQ}`;
    const anterior = colaRender.current;
    const actual = (async () => {
      await anterior;
      if (cancelado) return;
      const page = await doc.getPage(Math.min(Math.max(folio, 1), doc.numPages));
      if (cancelado) return;
      paginaRef.current = page;
      const v1 = page.getViewport({ scale: 1 });
      setTamPagina({ w: v1.width, h: v1.height });
      const vp = page.getViewport({ scale: Math.max(0.4, (anchoQ - 48) / v1.width) * ZOOMS[zoomIdx] });
      const canvas = canvasRef.current;
      if (!canvas) return;
      const dpr = window.devicePixelRatio || 1;
      canvas.width = Math.floor(vp.width * dpr);
      canvas.height = Math.floor(vp.height * dpr);
      canvas.style.width = `${vp.width}px`;
      canvas.style.height = `${vp.height}px`;
      tarea = page.render({ canvas, viewport: vp, transform: dpr !== 1 ? [dpr, 0, 0, dpr, 0, 0] : undefined });
      await tarea.promise;
      if (!cancelado) setRenderListo(clave);
    })().catch(() => {
      /* render cancelado o fallido: el siguiente lo reemplaza */
    });
    colaRender.current = actual;
    return () => {
      cancelado = true;
      tarea?.cancel();
    };
  }, [doc, folio, anchoQ, zoomIdx]);

  // Llevar la cita o mención a la vista.
  useEffect(() => {
    if (!resaltado || resaltado.folio !== folio || renderizando) return;
    const el = marcoRef.current;
    const sc = scrollRef.current;
    if (!el || !sc) return;
    const top = el.offsetTop - sc.clientHeight * 0.3;
    sc.scrollTo({ top: Math.max(0, top), behavior: "smooth" });
  }, [resaltado, folio, renderizando]);

  // Atajos del visor.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement)?.closest("input, textarea, select, [contenteditable]")) return;
      if (e.metaKey || e.ctrlKey || e.altKey) return;
      if (e.key === "[") onFolio(Math.max(1, folio - 1));
      else if (e.key === "]") onFolio(Math.min(total, folio + 1));
      else if (e.key === "+" || e.key === "=") setZoomIdx((z) => Math.min(ZOOMS.length - 1, z + 1));
      else if (e.key === "-") setZoomIdx((z) => Math.max(0, z - 1));
      else return;
      e.preventDefault();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [folio, total, onFolio]);

  // Marcado de una cita nueva arrastrando sobre la página.
  const [arrastre, setArrastre] = useState<{ x0: number; y0: number; x1: number; y1: number } | null>(null);
  const superficieRef = useRef<HTMLDivElement>(null);

  const puntoLocal = (e: React.PointerEvent) => {
    const r = superficieRef.current!.getBoundingClientRect();
    return { x: e.clientX - r.left, y: e.clientY - r.top };
  };

  const terminarMarca = useCallback(async () => {
    if (!arrastre || !paginaRef.current || !onMarca) return setArrastre(null);
    const x = Math.min(arrastre.x0, arrastre.x1) / escala;
    const y = Math.min(arrastre.y0, arrastre.y1) / escala;
    const w = Math.abs(arrastre.x1 - arrastre.x0) / escala;
    const h = Math.abs(arrastre.y1 - arrastre.y0) / escala;
    setArrastre(null);
    if (w < 6 || h < 4) return;
    const page = paginaRef.current;
    const vp1 = page.getViewport({ scale: 1 });
    const contenido = await page.getTextContent();
    const palabras: string[] = [];
    for (const it of contenido.items) {
      if (!("str" in it) || !it.str.trim()) continue;
      const ih = it.height || Math.abs(it.transform[3]) || 8;
      const iw = it.width || 0;
      const p0 = vp1.convertToViewportPoint(it.transform[4], it.transform[5]) as [number, number];
      const p1 = vp1.convertToViewportPoint(it.transform[4] + iw, it.transform[5] + ih) as [number, number];
      const ix = Math.min(p0[0], p1[0]);
      const iy = Math.min(p0[1], p1[1]);
      const ir = Math.max(p0[0], p1[0]);
      const ib = Math.max(p0[1], p1[1]);
      const solapa = ix < x + w && ir > x && iy < y + h && ib > y;
      if (solapa) palabras.push(it.str.trim());
    }
    onMarca({
      folio,
      caja: {
        x: Math.round(x * 100) / 100,
        y: Math.round(y * 100) / 100,
        w: Math.round(w * 100) / 100,
        h: Math.round(h * 100) / 100,
      },
      texto: palabras.join(" "),
    });
  }, [arrastre, escala, folio, onMarca]);

  const pagina = paginas.find((p) => p.n === folio);
  const infoTipoPagina = pagina ? ETIQUETA_TIPO_PAGINA[pagina.tipo] : undefined;
  const esMencion = resaltado?.tipo === "mencion";

  // Orden descendente por área para que las cajas grandes no tapen clics sobre las pequeñas.
  const marcasDelFolio = useMemo(
    () =>
      (marcas ?? [])
        .filter((m) => m.folio === folio)
        .sort((a, b) => b.caja.w * b.caja.h - a.caja.w * a.caja.h),
    [marcas, folio],
  );
  const verdesFolio = useMemo(
    () => marcasDelFolio.filter((m) => m.estado === "verde").length,
    [marcasDelFolio],
  );
  const amarillosFolio = marcasDelFolio.length - verdesFolio;

  const rect =
    marcando && arrastre
      ? {
          left: Math.min(arrastre.x0, arrastre.x1),
          top: Math.min(arrastre.y0, arrastre.y1),
          width: Math.abs(arrastre.x1 - arrastre.x0),
          height: Math.abs(arrastre.y1 - arrastre.y0),
        }
      : null;

  return (
    <div className="flex h-full min-h-0 flex-col bg-[#dfe4e0]">
      {/* Barra del visor */}
      <div className="flex h-11 shrink-0 items-center gap-1.5 border-b border-line bg-panel px-2.5">
        <button
          type="button"
          onClick={() => onFolio(Math.max(1, folio - 1))}
          disabled={folio <= 1}
          className="flex size-7 items-center justify-center rounded-md text-ink-2 hover:bg-sheet disabled:opacity-35"
          aria-label="Folio anterior"
          title="Folio anterior  ["
        >
          <ChevronLeft className="size-4" />
        </button>
        <label className="flex items-center gap-1.5 text-xs text-ink-2">
          <span className="sr-only">Ir al folio</span>
          <span className="font-semibold text-sello">f.</span>
          <input
            key={folio}
            defaultValue={folio}
            inputMode="numeric"
            onKeyDown={(e) => {
              if (e.key === "Enter") {
                const n = Number((e.target as HTMLInputElement).value);
                if (Number.isInteger(n) && n >= 1 && n <= total) onFolio(n);
              }
            }}
            onBlur={(e) => {
              const n = Number(e.target.value);
              if (Number.isInteger(n) && n >= 1 && n <= total && n !== folio) {
                onFolio(n);
              }
            }}
            className="cifra h-7 w-11 rounded-md border border-line-strong bg-sheet text-center text-xs font-semibold text-ink"
          />
          <span className="cifra">de {total}</span>
        </label>
        <button
          type="button"
          onClick={() => onFolio(Math.min(total, folio + 1))}
          disabled={folio >= total}
          className="flex size-7 items-center justify-center rounded-md text-ink-2 hover:bg-sheet disabled:opacity-35"
          aria-label="Folio siguiente"
          title="Folio siguiente  ]"
        >
          <ChevronRight className="size-4" />
        </button>

        {infoTipoPagina && (
          <span
            className={cx(
              "ml-1 inline-flex items-center gap-1 rounded-sm border px-1.5 py-0.5 text-2xs font-semibold",
              infoTipoPagina.clase,
            )}
          >
            {infoTipoPagina.tipoIcono === "ocr" && <ScanText className="size-3 shrink-0" aria-hidden />}
            {infoTipoPagina.tipoIcono === "alerta" && <TriangleAlert className="size-3 shrink-0" aria-hidden />}
            {infoTipoPagina.texto}
          </span>
        )}

        <div className="ml-auto flex items-center gap-2">
          {(marcas?.length ?? 0) > 0 && (
            <button
              type="button"
              aria-pressed={mostrarTodas}
              onClick={() => setMostrarTodas((v) => !v)}
              title={
                mostrarTodas
                  ? `Ocultar marcas sobre el PDF (${verdesFolio} verdes, ${amarillosFolio} por revisar en este folio)`
                  : `Mostrar todas las marcas sobre el PDF (${verdesFolio} verdes, ${amarillosFolio} por revisar en este folio)`
              }
              aria-label={`${mostrarTodas ? "Ocultar" : "Mostrar"} marcas en el PDF (${marcasDelFolio.length} en este folio: ${verdesFolio} verdes, ${amarillosFolio} por revisar)`}
              className={cx(
                "inline-flex h-7 shrink-0 items-center gap-1.5 rounded-md border px-2 text-xs font-medium transition-colors",
                mostrarTodas
                  ? "border-line-strong bg-sheet text-ink"
                  : "border-transparent text-ink-3 hover:border-line hover:bg-sheet/70 hover:text-ink-2",
              )}
            >
              {mostrarTodas ? (
                <Eye className="size-3.5 shrink-0 text-ink-2" aria-hidden />
              ) : (
                <EyeOff className="size-3.5 shrink-0 text-ink-3" aria-hidden />
              )}
              <span>
                Marcas: <span className="cifra font-semibold">{marcasDelFolio.length}</span>
              </span>
              {marcasDelFolio.length > 0 && (
                <span className="inline-flex items-center gap-1.5 border-l border-line pl-1.5 text-2xs font-semibold">
                  <span
                    className={cx(
                      "cifra inline-flex items-center gap-0.5 text-verde",
                      verdesFolio === 0 && "opacity-35",
                    )}
                  >
                    <Check className="size-3 shrink-0" aria-hidden strokeWidth={2.25} />
                    {verdesFolio}
                  </span>
                  <span
                    className={cx(
                      "cifra inline-flex items-center gap-0.5 text-ambar",
                      amarillosFolio === 0 && "opacity-35",
                    )}
                  >
                    <TriangleAlert className="size-3 shrink-0" aria-hidden strokeWidth={2.25} />
                    {amarillosFolio}
                  </span>
                </span>
              )}
            </button>
          )}

          <div className="flex items-center gap-0.5">
            <button
              type="button"
              onClick={() => setZoomIdx((z) => Math.max(0, z - 1))}
              disabled={zoomIdx <= 0}
              className="flex size-7 items-center justify-center rounded-md text-ink-2 hover:bg-sheet disabled:opacity-35"
              aria-label="Alejar"
              title="Alejar  −"
            >
              <Minus className="size-3.5" />
            </button>
            <span className="cifra w-11 text-center text-xs text-ink-2">{Math.round(ZOOMS[zoomIdx] * 100)} %</span>
            <button
              type="button"
              onClick={() => setZoomIdx((z) => Math.min(ZOOMS.length - 1, z + 1))}
              disabled={zoomIdx >= ZOOMS.length - 1}
              className="flex size-7 items-center justify-center rounded-md text-ink-2 hover:bg-sheet disabled:opacity-35"
              aria-label="Acercar"
              title="Acercar  +"
            >
              <Plus className="size-3.5" />
            </button>
          </div>
        </div>
      </div>

      {/* Nota discreta cuando la cita o fila tiene folio pero no rectángulo exacto */}
      {avisoSinCaja && (
        <div
          role="status"
          className="flex shrink-0 items-center gap-2 border-b border-line bg-sheet/85 px-3 py-1.5 text-xs text-ink-2"
        >
          <Info className="size-3.5 shrink-0 text-sello" aria-hidden />
          <span className="truncate">{avisoSinCaja}</span>
        </div>
      )}

      {/* Página */}
      <div ref={scrollRef} className="relative min-h-0 flex-1 overflow-auto">
        {error ? (
          <div className="p-8 text-sm text-rojo">{error}</div>
        ) : (
          <div className="flex min-h-full justify-center p-6">
            <div
              ref={superficieRef}
              className={cx("relative shrink-0 bg-white shadow-sheet", marcando && "cursor-crosshair select-none")}
              style={tamPagina ? { width: tamPagina.w * escala, height: tamPagina.h * escala } : { width: 600, height: 776 }}
              onPointerDown={(e) => {
                if (!marcando) return;
                try {
                  (e.target as HTMLElement).setPointerCapture(e.pointerId);
                } catch {
                  /* puntero sin captura (p. ej. eventos sintéticos): el arrastre sigue funcionando */
                }
                const p = puntoLocal(e);
                setArrastre({ x0: p.x, y0: p.y, x1: p.x, y1: p.y });
              }}
              onPointerMove={(e) => {
                if (!marcando || !arrastre) return;
                const p = puntoLocal(e);
                setArrastre({ ...arrastre, x1: p.x, y1: p.y });
              }}
              onPointerUp={() => marcando && void terminarMarca()}
              onPointerCancel={() => setArrastre(null)}
            >
              <canvas ref={canvasRef} className={cx("block transition-opacity duration-200", renderizando && "opacity-60")} />
              {!doc && (
                <div className="absolute inset-0 animate-pulse bg-[repeating-linear-gradient(180deg,transparent_0_22px,#eef1ee_22px_30px)]" />
              )}

              {!renderizando &&
                mostrarTodas &&
                marcasDelFolio.map((m) => {
                  if (m.activa && resaltado && resaltado.folio === folio) {
                    return null;
                  }
                  const left = m.caja.x * escala;
                  const top = m.caja.y * escala;
                  const width = Math.max(8, m.caja.w * escala);
                  const height = Math.max(8, m.caja.h * escala);
                  const esVerde = m.estado === "verde";
                  const descripcion = `${m.etiqueta}${m.detalle ? ` — ${m.detalle}` : ""}`;
                  const cercaArriba = top < 20;
                  const haciaDerecha = Boolean(tamPagina && left > tamPagina.w * escala * 0.6);
                  const claseMarca = cx(
                    "group absolute z-[5] rounded-[2px] border-[1.5px] transition-colors",
                    esVerde
                      ? "border-[rgba(35,112,74,0.65)] bg-[rgba(35,112,74,0.13)] hover:z-10 hover:border-verde hover:bg-[rgba(35,112,74,0.24)] focus-visible:z-10"
                      : cx(
                          "border-[rgba(134,88,0,0.72)] bg-[rgba(216,152,26,0.16)] hover:z-10 hover:border-ambar hover:bg-[rgba(216,152,26,0.28)] focus-visible:z-10",
                          m.origen === "mencion" && "border-dashed",
                        ),
                    !marcando && onSeleccionarMarca ? "cursor-pointer" : "pointer-events-none",
                  );
                  const contenidoEtiqueta = (
                    <span
                      aria-hidden
                      className={cx(
                        "pointer-events-none absolute inline-flex max-w-[260px] items-center gap-1 truncate rounded-sm px-1.5 py-0.5 text-[0.625rem] font-semibold leading-none whitespace-nowrap text-white opacity-0 shadow-sm transition-opacity group-hover:opacity-100 group-focus-visible:opacity-100",
                        esVerde ? "bg-verde" : "bg-ambar",
                        cercaArriba ? "top-full mt-0.5" : "bottom-full mb-0.5",
                        haciaDerecha ? "right-0" : "left-0",
                      )}
                    >
                      {esVerde ? (
                        <Check className="size-2.5 shrink-0" strokeWidth={2.5} />
                      ) : (
                        <TriangleAlert className="size-2.5 shrink-0" strokeWidth={2.5} />
                      )}
                      <span className="truncate">{m.etiqueta}</span>
                    </span>
                  );

                  if (!marcando && onSeleccionarMarca) {
                    return (
                      <button
                        key={m.id}
                        type="button"
                        onClick={() => onSeleccionarMarca(m)}
                        title={descripcion}
                        aria-label={descripcion}
                        className={claseMarca}
                        style={{ left, top, width, height }}
                      >
                        {contenidoEtiqueta}
                      </button>
                    );
                  }

                  return (
                    <div
                      key={m.id}
                      aria-hidden="true"
                      className={claseMarca}
                      style={{ left, top, width, height }}
                    />
                  );
                })}

              {resaltado && resaltado.folio === folio && !renderizando && (
                <div
                  key={`${resaltado.tipo ?? "cita"}-${resaltado.etiqueta}-${resaltado.folio}-${resaltado.pulso ?? 0}`}
                  className="pointer-events-none"
                >
                  {esMencion ? (
                    <>
                      <div
                        ref={marcoRef}
                        className="aparece absolute z-20 rounded-[2px] border-2 border-dashed border-ambar-mark bg-ambar-mark/15"
                        title={resaltado.etiqueta}
                        style={{
                          left: resaltado.caja.x * escala,
                          top: resaltado.caja.y * escala,
                          width: resaltado.caja.w * escala,
                          height: resaltado.caja.h * escala,
                        }}
                      />
                      <span
                        className="llamada-folio absolute z-20 -translate-y-full rounded-sm bg-ambar px-1.5 py-0.5 text-[0.625rem] font-bold leading-none whitespace-nowrap text-white shadow-sm"
                        style={{
                          left: Math.max(4, resaltado.caja.x * escala),
                          top: Math.max(18, resaltado.caja.y * escala - 3),
                        }}
                      >
                        Mención · f. {resaltado.folio}
                      </span>
                    </>
                  ) : (
                    <>
                      <div
                        ref={marcoRef}
                        className="marco-cita absolute z-20"
                        title={resaltado.etiqueta}
                        style={{
                          left: resaltado.caja.x * escala,
                          top: resaltado.caja.y * escala,
                          width: resaltado.caja.w * escala,
                          height: resaltado.caja.h * escala,
                        }}
                      />
                      <span
                        className="llamada-folio absolute z-20 -translate-x-full -translate-y-1/2 rounded-sm bg-sello px-1 py-0.5 text-[0.625rem] font-bold leading-none whitespace-nowrap text-white"
                        style={{
                          left: resaltado.caja.x * escala - 6,
                          top: (resaltado.caja.y + resaltado.caja.h / 2) * escala,
                        }}
                      >
                        f. {resaltado.folio}
                      </span>
                    </>
                  )}
                </div>
              )}

              {marcando && rect && (
                <div
                  className="pointer-events-none absolute z-30 border-[1.5px] border-dashed border-sello bg-sello/10"
                  style={rect}
                />
              )}
            </div>
          </div>
        )}

        {marcando && (
          <div className="pointer-events-none sticky bottom-3 flex justify-center">
            <span className="inline-flex items-center gap-2 rounded-md bg-sello px-3 py-1.5 text-xs font-semibold text-white shadow-pop">
              <Crosshair className="size-3.5" aria-hidden />
              Arrastre sobre la página para marcar la cita
              <Kbd oscuro>Esc</Kbd>
            </span>
          </div>
        )}
      </div>
    </div>
  );
}
