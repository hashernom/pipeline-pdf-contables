"use client";

import { useEffect, useEffectEvent, useMemo, useRef, useState } from "react";
import Link from "next/link";
import {
  ArrowLeft,
  Check,
  CheckCheck,
  CircleSlash,
  Keyboard,
  Loader2,
  OctagonX,
  PenLine,
  RotateCcw,
  SearchX,
  TriangleAlert,
  X,
} from "lucide-react";
import { ErrorApi, reintentarDocumento, urlPdf } from "@/lib/data";
import { DIAGNOSTICO, HOJAS_ICA, SEMAFORO_CAMPO } from "@/lib/etapas";
import { formatEntero, formatPorMil, formatValorCampo } from "@/lib/format";
import type {
  CampoFicha,
  DetalleDocumento,
  FilaTarifa,
  SemaforoCampo,
} from "@/lib/types";
import { Boton, BotonLink, Kbd, cx } from "@/components/ui/base";
import {
  VisorPdf,
  type Marca,
  type MarcaDocumento,
  type Resaltado,
} from "@/components/pdf/visor-pdf";
import {
  esTarifaPendiente,
  esTarifaVerificada,
  obtenerEstadoEfectivoTarifa,
  useRevisionIca,
} from "./estado";
import { FilaVariable } from "./fila-variable";
import { EditorCorreccion } from "./editor-correccion";
import { PanelAtajos } from "./panel-atajos";
import { TablaTarifasPanel } from "./tabla-tarifas-panel";
import { MenuExportar } from "./menu-exportar";

type Pestana = "ficha" | "tarifas";
type FiltroFicha = "pendientes" | SemaforoCampo | "todas";
type FiltroHoja = "todas" | (typeof HOJAS_ICA)[number];

const FILTROS_FICHA: { key: FiltroFicha; label: string }[] = [
  { key: "pendientes", label: "Pendientes" },
  { key: "sin_extraccion", label: "Sin extracción" },
  { key: "amarillo", label: "Por revisar" },
  { key: "verde", label: "Verificados" },
  { key: "todas", label: "Todas" },
];

function IconoFiltroFicha({ s }: { s: SemaforoCampo }) {
  if (s === "verde") return <Check className="size-3 text-verde" aria-hidden strokeWidth={2.25} />;
  if (s === "amarillo") {
    return <TriangleAlert className="size-3 text-ambar" aria-hidden strokeWidth={2.25} />;
  }
  return <CircleSlash className="size-3 text-ink-2" aria-hidden strokeWidth={2.25} />;
}

export function EspacioRevision({
  detalle,
  onRecargar,
}: {
  detalle: DetalleDocumento;
  onRecargar: () => Promise<void> | void;
}) {
  const resultado = detalle.resultado;
  const rev = useRevisionIca(detalle.id, detalle.revision);

  const [pestana, setPestana] = useState<Pestana>("ficha");
  const [filtroFicha, setFiltroFicha] = useState<FiltroFicha>("pendientes");
  const [filtroHoja, setFiltroHoja] = useState<FiltroHoja>("todas");
  const [activaElegida, setActivaElegida] = useState<string | null>(null);
  const [editandoKey, setEditandoKey] = useState<string | null>(null);
  const [viendoMencion, setViendoMencion] = useState(false);
  const [marcando, setMarcando] = useState(false);
  const [marca, setMarca] = useState<Marca | null>(null);
  const [folioElegido, setFolioElegido] = useState<number | null>(null);
  const [pulso, setPulso] = useState(0);
  const [atajos, setAtajos] = useState(false);

  const [filaTarifaActivaId, setFilaTarifaActivaId] = useState<string | null>(null);
  const [reintentandoBloques, setReintentandoBloques] = useState(false);
  const [errorBloques, setErrorBloques] = useState<string | null>(null);

  const filaActivaRef = useRef<HTMLLIElement>(null);

  const campos = useMemo(() => resultado?.campos ?? [], [resultado]);
  const filasTarifas = useMemo(
    () => resultado?.tabla_tarifas.filas ?? [],
    [resultado],
  );

  const campoPorKey = useMemo(
    () => new Map(campos.map((c) => [c.key, c])),
    [campos],
  );
  const filaTarifaPorId = useMemo(
    () => new Map(filasTarifas.map((f) => [f.id, f])),
    [filasTarifas],
  );

  const camposEnHoja = useMemo(
    () =>
      filtroHoja === "todas"
        ? campos
        : campos.filter((c) => c.hoja === filtroHoja),
    [campos, filtroHoja],
  );

  const conteosFicha = useMemo(() => {
    const c = {
      pendientes: 0,
      sin_extraccion: 0,
      amarillo: 0,
      verde: 0,
      todas: camposEnHoja.length,
    };
    for (const campo of camposEnHoja) {
      c[campo.semaforo] += 1;
      if (!rev.revision.campos[campo.key]) {
        c.pendientes += 1;
      }
    }
    return c;
  }, [camposEnHoja, rev.revision.campos]);

  const verdesPendientes = useMemo(
    () =>
      camposEnHoja.filter(
        (c) => c.semaforo === "verde" && !rev.revision.campos[c.key],
      ),
    [camposEnHoja, rev.revision.campos],
  );

  // Agrupación de Ficha ICA: "Pendientes" ordena por atención (sin_extraccion → amarillo → verde);
  // mantiene visible el campo en edición mientras se guarda para no perder lo escrito si falla.
  const gruposFicha = useMemo(() => {
    if (filtroFicha === "pendientes") {
      return (["sin_extraccion", "amarillo", "verde"] as const)
        .map((s) => ({
          key: `sem:${s}`,
          nombre: `${SEMAFORO_CAMPO[s].nombre} · ${SEMAFORO_CAMPO[s].accion.toLowerCase()}`,
          items: camposEnHoja.filter(
            (c) =>
              c.semaforo === s &&
              (!rev.revision.campos[c.key] || editandoKey === c.key),
          ),
        }))
        .filter((g) => g.items.length > 0);
    }

    const pasa = (c: CampoFicha) =>
      filtroFicha === "todas" || c.semaforo === filtroFicha;

    const porBloque = new Map<string, { key: string; nombre: string; items: CampoFicha[] }>();
    for (const c of camposEnHoja) {
      if (!pasa(c)) continue;
      let grupo = porBloque.get(c.bloque_key);
      if (!grupo) {
        const sufijoHoja = filtroHoja === "todas" ? ` · ${c.hoja}` : "";
        grupo = {
          key: c.bloque_key,
          nombre: `${c.bloque_nombre}${sufijoHoja}`,
          items: [],
        };
        porBloque.set(c.bloque_key, grupo);
      }
      grupo.items.push(c);
    }
    return Array.from(porBloque.values());
  }, [camposEnHoja, editandoKey, filtroFicha, filtroHoja, rev.revision.campos]);

  const visiblesFicha = useMemo(
    () => gruposFicha.flatMap((g) => g.items.map((c) => c.key)),
    [gruposFicha],
  );

  const activaKey =
    activaElegida && visiblesFicha.includes(activaElegida)
      ? activaElegida
      : (visiblesFicha[0] ?? null);

  useEffect(() => {
    if (pestana !== "ficha" || !activaElegida) return;
    filaActivaRef.current?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [pestana, activaElegida]);

  const campoActivo = activaKey ? campoPorKey.get(activaKey) : undefined;
  const decActiva = activaKey ? rev.revision.campos[activaKey] : undefined;

  const folioCampoActivo = (() => {
    if (!campoActivo) return null;
    if (viendoMencion && campoActivo.mencion) return campoActivo.mencion.folio;
    if (decActiva?.estado === "no_encontrado") return null;
    if (decActiva?.estado === "corregido") return decActiva.folio ?? null;
    if (decActiva?.estado === "confirmado") return decActiva.folio ?? campoActivo.folio;
    return campoActivo.folio;
  })();

  const filaTarifaActiva = filaTarifaActivaId
    ? filaTarifaPorId.get(filaTarifaActivaId)
    : undefined;

  const folio =
    folioElegido ??
    (pestana === "tarifas" ? filaTarifaActiva?.folio : folioCampoActivo) ??
    1;

  // Contadores globales de la barra superior (sin doble conteo).
  const resumenFicha = useMemo(() => {
    let cubiertos = 0;
    let pendientesExportar = 0;
    for (const c of campos) {
      const tieneDecision = Boolean(rev.revision.campos[c.key]);
      if (c.semaforo === "verde" || tieneDecision) {
        cubiertos += 1;
      }
      if (c.semaforo !== "verde" && !tieneDecision) {
        pendientesExportar += 1;
      }
    }
    return { cubiertos, pendientesExportar };
  }, [campos, rev.revision.campos]);

  const resumenTarifas = useMemo(() => {
    const unidadConfirmada = Boolean(rev.revision.unidad_tarifas?.confirmada);
    let verificadas = 0;
    let pendientes = 0;
    for (const f of filasTarifas) {
      const est = obtenerEstadoEfectivoTarifa(
        f,
        rev.revision.tarifas[f.id],
        unidadConfirmada,
      );
      if (esTarifaVerificada(est)) verificadas += 1;
      else if (esTarifaPendiente(est)) pendientes += 1;
    }
    return { verificadas, pendientes };
  }, [filasTarifas, rev.revision.tarifas, rev.revision.unidad_tarifas]);

  const seleccionarCampo = (key: string, irAFolio = true) => {
    setActivaElegida(key);
    setEditandoKey(null);
    setViendoMencion(false);
    setMarcando(false);
    setMarca(null);
    if (irAFolio) {
      const d = rev.revision.campos[key];
      const c = campoPorKey.get(key);
      const f =
        d?.estado === "no_encontrado"
          ? null
          : d
            ? (d.folio ?? c?.folio ?? null)
            : (c?.folio ?? null);
      if (f && f >= 1) setFolioElegido(f);
    }
  };

  const mover = (delta: number) => {
    if (!visiblesFicha.length) return;
    const i = activaKey ? visiblesFicha.indexOf(activaKey) : -1;
    const n = Math.min(visiblesFicha.length - 1, Math.max(0, i + delta));
    seleccionarCampo(visiblesFicha[n]);
  };

  const siguientePendiente = (desdeKey: string) => {
    const orden = visiblesFicha.length ? visiblesFicha : campos.map((c) => c.key);
    const i = orden.indexOf(desdeKey);
    const resto = [...orden.slice(i + 1), ...orden.slice(0, i)];
    const sig = resto.find((k) => !rev.revision.campos[k] && k !== desdeKey);
    if (sig) {
      seleccionarCampo(sig);
    } else {
      setEditandoKey(null);
    }
  };

  const confirmar = (c: CampoFicha) => {
    void rev.confirmarCampo(c);
    siguientePendiente(c.key);
  };

  const marcarNoEncontrado = (c: CampoFicha) => {
    const motivo = c.mencion
      ? `Mención revisada (f. ${c.mencion.folio}); el acuerdo no regula este dato`
      : "El acuerdo no regula o no reporta este dato";
    void rev.marcarNoEncontrado(c.key, motivo);
    siguientePendiente(c.key);
  };

  const empezarCorreccion = (key: string) => {
    setActivaElegida(key);
    setEditandoKey(key);
    setViendoMencion(false);
    setMarca(null);
    setMarcando(false);
  };

  const enfocarMencion = (c: CampoFicha) => {
    if (!c.mencion) return;
    setActivaElegida(c.key);
    setEditandoKey(null);
    setMarcando(false);
    setMarca(null);
    setViendoMencion(true);
    setFolioElegido(c.mencion.folio);
    setPulso((p) => p + 1);
  };

  const enfocarCita = (c: CampoFicha) => {
    setActivaElegida(c.key);
    setViendoMencion(false);
    const d = rev.revision.campos[c.key];
    const f =
      d?.estado === "no_encontrado"
        ? null
        : d
          ? (d.folio ?? c.folio)
          : c.folio;
    if (f && f >= 1) setFolioElegido(f);
    setPulso((p) => p + 1);
  };

  const manejarDeshacerGlobal = async () => {
    const res = await rev.deshacerUltima();
    if (!res) return;
    if (res.tipo === "campos" && res.focoKey) {
      setPestana("ficha");
      seleccionarCampo(res.focoKey);
    } else if (res.tipo === "tarifa" && res.filaId) {
      setPestana("tarifas");
      setFilaTarifaActivaId(res.filaId);
    } else if (res.tipo === "unidad") {
      setPestana("tarifas");
    }
  };

  const manejarReintentarBloques = async () => {
    setReintentandoBloques(true);
    setErrorBloques(null);
    try {
      await reintentarDocumento(detalle.id, false);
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

  // Atajos de teclado de la revisión ICA.
  const onKey = useEffectEvent((ev: KeyboardEvent) => {
    const enCampo = (ev.target as HTMLElement)?.closest(
      "input, textarea, select, [contenteditable]",
    );

    if (ev.key === "Escape") {
      if (marcando) {
        setMarcando(false);
        ev.preventDefault();
      } else if (atajos) {
        setAtajos(false);
        ev.preventDefault();
      } else if (editandoKey && !enCampo) {
        setEditandoKey(null);
        setMarcando(false);
        setMarca(null);
        ev.preventDefault();
      }
      return;
    }

    if (editandoKey !== null) {
      if (enCampo || ev.metaKey || ev.ctrlKey || ev.altKey) return;
      if (ev.key === "m") {
        ev.preventDefault();
        setMarcando((m) => !m);
      }
      return;
    }

    if ((ev.ctrlKey || ev.metaKey) && !ev.altKey && ev.key.toLowerCase() === "z") {
      if (enCampo) return;
      ev.preventDefault();
      void manejarDeshacerGlobal();
      return;
    }

    if (enCampo || ev.metaKey || ev.ctrlKey || ev.altKey) return;

    if (ev.key === "1") {
      ev.preventDefault();
      setPestana("ficha");
      setMarcando(false);
      return;
    }
    if (ev.key === "2") {
      ev.preventDefault();
      setPestana("tarifas");
      setMarcando(false);
      setEditandoKey(null);
      return;
    }
    if (ev.key === "?") {
      ev.preventDefault();
      setAtajos((a) => !a);
      return;
    }

    if (pestana !== "ficha") return;

    switch (ev.key) {
      case "j":
      case "ArrowDown":
        mover(1);
        break;
      case "k":
      case "ArrowUp":
        mover(-1);
        break;
      case "Enter":
        if (!campoActivo || decActiva) return;
        if (campoActivo.semaforo === "sin_extraccion") {
          empezarCorreccion(campoActivo.key);
        } else {
          confirmar(campoActivo);
        }
        break;
      case "e":
        if (campoActivo) empezarCorreccion(campoActivo.key);
        break;
      case "n":
        if (campoActivo && !decActiva) {
          marcarNoEncontrado(campoActivo);
        }
        break;
      case "u":
        if (campoActivo && decActiva) {
          void rev.deshacerCampo(campoActivo.key);
        }
        break;
      case "f":
        if (campoActivo) {
          if (viendoMencion && campoActivo.mencion) enfocarMencion(campoActivo);
          else enfocarCita(campoActivo);
        }
        break;
      default:
        return;
    }
    ev.preventDefault();
  });

  useEffect(() => {
    const h = (ev: KeyboardEvent) => onKey(ev);
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, []);

  // Resaltado y aviso cuando un folio enfocado no tiene rectángulo exacto.
  const { resaltado, avisoSinCaja } = useMemo<{
    resaltado: Resaltado | null;
    avisoSinCaja: string | null;
  }>(() => {
    if (pestana === "ficha") {
      if (editandoKey && marca) {
        return {
          resaltado: {
            folio: marca.folio,
            caja: marca.caja,
            etiqueta: "Cita marcada",
            tipo: "cita",
            pulso,
          },
          avisoSinCaja: null,
        };
      }

      if (!campoActivo) {
        return { resaltado: null, avisoSinCaja: null };
      }

      if (viendoMencion && campoActivo.mencion) {
        if (campoActivo.mencion.caja) {
          return {
            resaltado: {
              folio: campoActivo.mencion.folio,
              caja: campoActivo.mencion.caja,
              etiqueta: `Mención · ${campoActivo.nombre}`,
              tipo: "mencion",
              pulso,
            },
            avisoSinCaja: null,
          };
        }
        return {
          resaltado: null,
          avisoSinCaja: `Enfocado folio ${campoActivo.mencion.folio} · no se pudo enmarcar la mención exacta`,
        };
      }

      if (decActiva?.estado === "no_encontrado") {
        return { resaltado: null, avisoSinCaja: null };
      }

      const folioObjetivo =
        decActiva?.estado === "corregido"
          ? (decActiva.folio ?? null)
          : decActiva?.estado === "confirmado"
            ? (decActiva.folio ?? campoActivo.folio)
            : campoActivo.folio;

      const cajaObjetivo =
        decActiva?.estado === "corregido"
          ? (decActiva.caja ?? null)
          : decActiva?.estado === "confirmado"
            ? (decActiva.caja ?? campoActivo.caja)
            : campoActivo.caja;

      if (folioObjetivo && folioObjetivo >= 1) {
        if (cajaObjetivo) {
          return {
            resaltado: {
              folio: folioObjetivo,
              caja: cajaObjetivo,
              etiqueta: campoActivo.nombre,
              tipo: "cita",
              pulso,
            },
            avisoSinCaja: null,
          };
        }
        return {
          resaltado: null,
          avisoSinCaja: `Enfocado folio ${folioObjetivo} · no se pudo enmarcar el texto exacto`,
        };
      }

      return { resaltado: null, avisoSinCaja: null };
    }

    // Pestaña tabla de tarifas
    if (!filaTarifaActiva) {
      return { resaltado: null, avisoSinCaja: null };
    }
    if (filaTarifaActiva.caja) {
      return {
        resaltado: {
          folio: filaTarifaActiva.folio,
          caja: filaTarifaActiva.caja,
          etiqueta: `${filaTarifaActiva.codigo ? `${filaTarifaActiva.codigo} · ` : ""}${filaTarifaActiva.actividad}`,
          tipo: "cita",
          pulso,
        },
        avisoSinCaja: null,
      };
    }
    return {
      resaltado: null,
      avisoSinCaja: `Enfocado folio ${filaTarifaActiva.folio} · no se pudo enmarcar la fila exacta`,
    };
  }, [
    pestana,
    editandoKey,
    marca,
    campoActivo,
    decActiva,
    viendoMencion,
    filaTarifaActiva,
    pulso,
  ]);

  // Todas las marcas verdes y amarillas del documento (Ficha ICA + Tabla de tarifas),
  // independientes de la pestaña o filtros activos.
  const marcasPdf = useMemo<MarcaDocumento[]>(() => {
    const lista: MarcaDocumento[] = [];

    for (const c of campos) {
      const d = rev.revision.campos[c.key];
      const esActivaCita = pestana === "ficha" && activaKey === c.key && !viendoMencion;
      const esActivaMencion = pestana === "ficha" && activaKey === c.key && viendoMencion;

      if (d) {
        if (d.estado === "no_encontrado") continue;
        const folioMarca = d.estado === "corregido" ? (d.folio ?? null) : (d.folio ?? c.folio);
        const cajaMarca = d.estado === "corregido" ? (d.caja ?? null) : (d.caja ?? c.caja);
        if (cajaMarca && folioMarca && folioMarca >= 1) {
          lista.push({
            id: `campo:${c.key}`,
            folio: folioMarca,
            caja: cajaMarca,
            estado: "verde",
            origen: "campo",
            etiqueta: `${c.nombre} · ${formatValorCampo(d.valor ?? c.valor, c.tipo)}`,
            detalle: d.cita ?? c.cita ?? undefined,
            activa: esActivaCita,
          });
        }
        continue;
      }

      if (
        c.caja &&
        c.folio &&
        c.folio >= 1 &&
        (c.semaforo === "verde" || c.semaforo === "amarillo")
      ) {
        lista.push({
          id: `campo:${c.key}`,
          folio: c.folio,
          caja: c.caja,
          estado: c.semaforo,
          origen: "campo",
          etiqueta: `${c.nombre} · ${formatValorCampo(c.valor, c.tipo)}`,
          detalle: c.motivo_texto || c.cita || undefined,
          activa: esActivaCita,
        });
      }

      if (c.mencion?.caja && c.mencion.folio >= 1) {
        lista.push({
          id: `mencion:${c.key}`,
          folio: c.mencion.folio,
          caja: c.mencion.caja,
          estado: "amarillo",
          origen: "mencion",
          etiqueta: `Mención · ${c.nombre}`,
          detalle: c.mencion.extracto,
          activa: esActivaMencion,
        });
      }
    }

    const unidadConfirmada = Boolean(rev.revision.unidad_tarifas?.confirmada);
    for (const f of filasTarifas) {
      if (!f.caja || f.folio < 1) continue;
      const dec = rev.revision.tarifas[f.id];
      const est = obtenerEstadoEfectivoTarifa(f, dec, unidadConfirmada);
      if (est === "descartada") continue;
      lista.push({
        id: `tarifa:${f.id}`,
        folio: f.folio,
        caja: f.caja,
        estado: esTarifaVerificada(est) ? "verde" : "amarillo",
        origen: "tarifa",
        etiqueta: `${f.codigo || "Tarifa"} · ${formatPorMil(dec?.tarifa_por_mil ?? f.tarifa_por_mil)}`,
        detalle: dec?.actividad ?? f.actividad,
        activa: pestana === "tarifas" && filaTarifaActivaId === f.id,
      });
    }

    return lista;
  }, [
    campos,
    filasTarifas,
    rev.revision.campos,
    rev.revision.tarifas,
    rev.revision.unidad_tarifas?.confirmada,
    pestana,
    activaKey,
    viendoMencion,
    filaTarifaActivaId,
  ]);

  const manejarSeleccionMarca = (m: MarcaDocumento) => {
    setMarcando(false);
    setEditandoKey(null);
    setMarca(null);

    if (m.origen === "tarifa") {
      const id = m.id.slice("tarifa:".length);
      setPestana("tarifas");
      setFilaTarifaActivaId(id);
      setFolioElegido(m.folio);
      setPulso((p) => p + 1);
      return;
    }

    const key = m.id.slice(m.origen.length + 1);
    const campo = campoPorKey.get(key);
    const dec = rev.revision.campos[key];
    const visibleEnHoja = !campo || filtroHoja === "todas" || campo.hoja === filtroHoja;
    const visibleEnFiltro =
      !campo ||
      filtroFicha === "todas" ||
      (filtroFicha === "pendientes" ? !dec : campo.semaforo === filtroFicha);

    setPestana("ficha");
    if (!visibleEnHoja || !visibleEnFiltro) {
      setFiltroFicha("todas");
      setFiltroHoja("todas");
    }
    setActivaElegida(key);
    setViendoMencion(m.origen === "mencion");
    setFolioElegido(m.folio);
    setPulso((p) => p + 1);
  };

  if (!resultado) {
    return (
      <div className="flex min-h-dvh items-center justify-center bg-paper p-6">
        <div className="max-w-md rounded-md border border-line bg-sheet p-6">
          <p className="text-sm font-semibold text-ink">Resultado no disponible todavía.</p>
          <p className="mt-1 text-[0.8125rem] text-ink-2">
            El acuerdo figura como procesado, pero no entregó los datos completos de revisión.
          </p>
          <div className="mt-4 flex gap-2">
            <Boton variante="secundario" tamano="sm" onClick={() => void onRecargar()}>
              Recargar
            </Boton>
            <BotonLink href="/" variante="fantasma" tamano="sm">
              Volver a acuerdos
            </BotonLink>
          </div>
        </div>
      </div>
    );
  }

  const diag = resultado.diagnostico;
  const infoDiag = DIAGNOSTICO[diag.estado];
  const paginasNoDigitales = diag.escaneada + diag.texto_corrupto;
  const faltaClaveApi = resultado.bloques_error.some((b) =>
    b.detalle.toLowerCase().includes("clave api"),
  );

  const manejarSeleccionFilaTarifa = (fila: FilaTarifa) => {
    setFilaTarifaActivaId(fila.id);
    setFolioElegido(fila.folio);
    setPulso((p) => p + 1);
  };

  return (
    <div className="flex min-h-dvh flex-col bg-paper text-ink lg:h-dvh lg:overflow-hidden">
      {/* Barra superior única */}
      <header className="flex shrink-0 flex-wrap items-center gap-x-4 gap-y-2 border-b border-line bg-sheet px-4 py-2">
        <Link
          href="/"
          className="inline-flex shrink-0 items-center gap-1.5 rounded-md px-2 py-1 text-xs font-semibold text-ink-2 transition-colors hover:bg-panel hover:text-ink"
        >
          <ArrowLeft className="size-3.5" aria-hidden />
          Acuerdos
        </Link>

        <div className="flex min-w-0 flex-1 items-center gap-2.5">
          <h1
            className="truncate text-[0.9375rem] font-bold text-ink"
            title={detalle.archivo || resultado.archivo}
          >
            {detalle.archivo || resultado.archivo}
          </h1>

          <span
            className={cx(
              "inline-flex shrink-0 items-center gap-1 rounded-sm px-1.5 py-0.5 text-2xs font-semibold",
              diag.estado === "apto"
                ? "bg-verde-bg text-verde"
                : diag.estado === "parcial"
                  ? "bg-ambar-bg text-ambar"
                  : "bg-rojo-bg text-rojo",
            )}
            title={infoDiag.descripcion}
          >
            {diag.estado === "apto" ? (
              <Check className="size-3 shrink-0" aria-hidden />
            ) : diag.estado === "parcial" ? (
              <TriangleAlert className="size-3 shrink-0" aria-hidden />
            ) : (
              <OctagonX className="size-3 shrink-0" aria-hidden />
            )}
            {infoDiag.nombre}
          </span>

          <span className="cifra hidden shrink-0 text-xs text-ink-3 sm:inline">
            {formatEntero(diag.paginas_total)} p.
          </span>
        </div>

        {/* Contadores separados: Ficha ICA y Tabla de tarifas */}
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs">
          <div
            className="flex items-center gap-1.5"
            title="Campos verificados por código más campos revisados manualmente"
          >
            <span className="text-ink-3">Ficha ICA</span>
            <span className="cifra font-semibold text-ink">
              {formatEntero(resumenFicha.cubiertos)} / {formatEntero(campos.length)}
            </span>
          </div>

          <div
            className="flex items-center gap-1.5"
            title="Filas de tarifas verificadas por código o confirmadas manualmente"
          >
            <span className="text-ink-3">Tarifas</span>
            <span className="cifra font-semibold text-ink">
              {filasTarifas.length > 0
                ? `${formatEntero(resumenTarifas.verificadas)} / ${formatEntero(filasTarifas.length)}`
                : "0 filas"}
            </span>
          </div>

          {/* Indicador sutil de guardado */}
          {rev.guardando ? (
            <span className="inline-flex items-center gap-1.5 text-ink-2" role="status">
              <Loader2 className="size-3.5 animate-spin text-rail" aria-hidden />
              Guardando…
            </span>
          ) : rev.haGuardado ? (
            <span className="inline-flex items-center gap-1 text-verde" role="status">
              <Check className="size-3.5" aria-hidden />
              Guardado
            </span>
          ) : null}
        </div>

        <div className="flex shrink-0 items-center gap-2">
          <Boton
            tamano="sm"
            variante="fantasma"
            onClick={() => setAtajos(true)}
            aria-label="Atajos de teclado"
          >
            <Keyboard className="size-3.5" aria-hidden />
            <Kbd>?</Kbd>
          </Boton>

          <MenuExportar
            docId={detalle.id}
            pendientesFicha={resumenFicha.pendientesExportar}
            pendientesTarifas={resumenTarifas.pendientes}
          />
        </div>
      </header>

      {/* Banners contextuales discretos */}
      {(rev.errorGuardado ||
        diag.estado === "parcial" ||
        !diag.parece_ica ||
        resultado.bloques_error.length > 0) && (
        <div className="shrink-0 divide-y divide-line border-b border-line bg-paper">
          {rev.errorGuardado && (
            <div
              role="alert"
              className="flex items-center justify-between gap-3 bg-rojo-bg px-4 py-2 text-xs text-rojo"
            >
              <span className="flex items-center gap-2 font-medium">
                <OctagonX className="size-3.5 shrink-0" aria-hidden />
                {rev.errorGuardado}
              </span>
              <button
                type="button"
                onClick={rev.limpiarErrorGuardado}
                className="rounded p-0.5 text-rojo hover:bg-sheet/70"
                aria-label="Cerrar alerta de guardado"
              >
                <X className="size-3.5" />
              </button>
            </div>
          )}

          {diag.estado === "parcial" && (
            <div
              role="status"
              className="flex items-center gap-2 bg-ambar-bg/55 px-4 py-1.5 text-xs text-ink"
            >
              <TriangleAlert className="size-3.5 shrink-0 text-ambar" aria-hidden />
              <span>
                Documento parcial:{" "}
                <strong className="cifra font-semibold">
                  {formatEntero(paginasNoDigitales)}
                </strong>{" "}
                de{" "}
                <span className="cifra">{formatEntero(diag.paginas_total)}</span>{" "}
                páginas son escaneadas o tienen texto corrupto y no se leyeron automáticamente sin OCR.
              </span>
            </div>
          )}

          {!diag.parece_ica && (
            <div
              role="status"
              className="flex items-center gap-2 bg-ambar-bg/55 px-4 py-1.5 text-xs text-ink"
            >
              <TriangleAlert className="size-3.5 shrink-0 text-ambar" aria-hidden />
              <span>
                Este archivo casi no menciona «Industria y Comercio» (
                <span className="cifra font-semibold">
                  {formatEntero(diag.menciones_ica)}
                </span>{" "}
                {diag.menciones_ica === 1 ? "mención" : "menciones"}). Confirma que corresponda a un acuerdo del ICA.
              </span>
            </div>
          )}

          {resultado.bloques_error.length > 0 && (
            <div
              role="alert"
              className="flex flex-wrap items-center justify-between gap-3 bg-ambar-bg/70 px-4 py-2 text-xs text-ink"
            >
              <div className="flex min-w-0 flex-1 items-start gap-2">
                <TriangleAlert className="mt-0.5 size-3.5 shrink-0 text-ambar" aria-hidden />
                <div className="min-w-0">
                  <span className="font-semibold text-ambar">
                    {formatEntero(resultado.bloques_error.length)}{" "}
                    {resultado.bloques_error.length === 1
                      ? "bloque no se extrajo"
                      : "bloques no se extrajeron"}
                    {faltaClaveApi ? " (falta clave API en el servidor)" : ""}:
                  </span>{" "}
                  <span className="text-ink-2">
                    {resultado.bloques_error.map((b) => b.bloque_nombre).join(", ")}.
                  </span>
                  {errorBloques && (
                    <span className="ml-2 font-semibold text-rojo">{errorBloques}</span>
                  )}
                </div>
              </div>
              <Boton
                tamano="sm"
                variante="secundario"
                disabled={reintentandoBloques}
                onClick={() => void manejarReintentarBloques()}
              >
                <RotateCcw
                  className={cx("size-3.5", reintentandoBloques && "animate-spin")}
                  aria-hidden
                />
                {reintentandoBloques ? "Reintentando…" : "Reintentar bloques faltantes"}
              </Boton>
            </div>
          )}
        </div>
      )}

      {/* Split-pane: izquierda (~48 %) Ficha ICA + Tabla de tarifas | derecha (~52 %) Visor PDF */}
      <div className="grid min-h-0 flex-1 grid-cols-1 lg:grid-cols-[minmax(420px,48fr)_minmax(0,52fr)]">
        {/* Panel izquierdo */}
        <section
          aria-label="Revisión de ficha ICA y tabla de tarifas"
          className="flex min-h-0 flex-col border-r border-line bg-sheet"
        >
          {/* Pestañas Ficha ICA / Tabla de tarifas */}
          <div
            className="flex shrink-0 items-center justify-between gap-2 border-b border-line bg-sheet px-3 pt-2"
            role="tablist"
            aria-label="Secciones de revisión"
          >
            <div className="flex items-center gap-1">
              <button
                type="button"
                role="tab"
                aria-selected={pestana === "ficha"}
                onClick={() => {
                  setPestana("ficha");
                  setMarcando(false);
                }}
                className={cx(
                  "inline-flex items-center gap-2 border-b-2 px-3 py-2 text-xs font-semibold transition-colors",
                  pestana === "ficha"
                    ? "border-rail text-ink"
                    : "border-transparent text-ink-2 hover:text-ink",
                )}
              >
                Ficha ICA
                <span className="cifra rounded-sm bg-panel px-1.5 py-0.5 text-2xs text-ink-2">
                  {formatEntero(campos.length)}
                </span>
                <Kbd>1</Kbd>
              </button>

              <button
                type="button"
                role="tab"
                aria-selected={pestana === "tarifas"}
                onClick={() => {
                  setPestana("tarifas");
                  setMarcando(false);
                  setEditandoKey(null);
                }}
                className={cx(
                  "inline-flex items-center gap-2 border-b-2 px-3 py-2 text-xs font-semibold transition-colors",
                  pestana === "tarifas"
                    ? "border-rail text-ink"
                    : "border-transparent text-ink-2 hover:text-ink",
                )}
              >
                Tabla de tarifas
                <span className="cifra rounded-sm bg-panel px-1.5 py-0.5 text-2xs text-ink-2">
                  {formatEntero(filasTarifas.length)}
                </span>
                <Kbd>2</Kbd>
              </button>
            </div>
          </div>

          {pestana === "ficha" ? (
            <>
              {/* Barra de filtros de Ficha ICA */}
              <div className="flex shrink-0 flex-wrap items-center gap-1.5 border-b border-line bg-panel px-2.5 py-2">
                <div
                  className="flex flex-wrap items-center gap-1"
                  role="tablist"
                  aria-label="Filtrar campos de la ficha"
                >
                  {FILTROS_FICHA.map((f) => {
                    const on = filtroFicha === f.key;
                    return (
                      <button
                        key={f.key}
                        type="button"
                        role="tab"
                        aria-selected={on}
                        onClick={() => setFiltroFicha(f.key)}
                        className={cx(
                          "flex h-7 shrink-0 items-center gap-1.5 rounded-md px-2 text-xs font-semibold transition-colors",
                          on
                            ? "bg-sheet text-ink shadow-[0_1px_2px_rgb(24_33_30/0.12)]"
                            : "text-ink-2 hover:text-ink",
                        )}
                      >
                        {f.key !== "pendientes" && f.key !== "todas" && (
                          <IconoFiltroFicha s={f.key} />
                        )}
                        {f.label}
                        <span className={cx("cifra text-2xs", on ? "text-ink-2" : "text-ink-3")}>
                          {formatEntero(conteosFicha[f.key])}
                        </span>
                      </button>
                    );
                  })}
                </div>

                <div className="ml-auto flex flex-wrap items-center gap-1.5">
                  <select
                    aria-label="Filtrar por hoja de la ficha"
                    value={filtroHoja}
                    onChange={(e) => setFiltroHoja(e.target.value as FiltroHoja)}
                    className="h-7 rounded-md border border-line-strong bg-sheet px-2 text-xs text-ink"
                  >
                    <option value="todas">Todas las hojas</option>
                    {HOJAS_ICA.map((h) => (
                      <option key={h} value={h}>
                        {h}
                      </option>
                    ))}
                  </select>

                  {verdesPendientes.length > 0 && (
                    <Boton
                      tamano="sm"
                      variante="secundario"
                      disabled={rev.guardando}
                      onClick={() => void rev.confirmarVerdes(verdesPendientes)}
                      title="Confirmar en lote todos los campos verificados por código que siguen pendientes"
                    >
                      <CheckCheck className="size-3.5 text-verde" aria-hidden />
                      Confirmar {formatEntero(verdesPendientes.length)} verificados
                    </Boton>
                  )}
                </div>
              </div>

              {/* Lista de variables de Ficha ICA */}
              <div className="min-h-0 flex-1 overflow-y-auto">
                {campos.length === 0 ? (
                  <div className="px-6 py-12">
                    <p className="text-sm font-semibold text-ink">
                      No hay campos extraídos en la Ficha ICA.
                    </p>
                    <p className="mt-1 max-w-[56ch] text-[0.8125rem] text-ink-2">
                      {resultado.bloques_error.length > 0
                        ? "Los bloques de extracción fallaron o faltó la clave API. Reintenta los bloques arriba o revisa la pestaña «Tabla de tarifas»."
                        : "Puedes inspeccionar las páginas del acuerdo manualmente en el visor derecho."}
                    </p>
                  </div>
                ) : gruposFicha.length === 0 ? (
                  <div className="px-6 py-12">
                    <p className="text-sm font-semibold text-ink">
                      {filtroFicha === "pendientes"
                        ? "No quedan campos pendientes en este filtro."
                        : "Ningún campo coincide con el filtro actual."}
                    </p>
                    <p className="mt-1 max-w-[54ch] text-[0.8125rem] text-ink-2">
                      {filtroFicha === "pendientes"
                        ? "Revisa la pestaña «Tabla de tarifas» o descarga el Excel completo desde «Exportar»."
                        : "Cambia el filtro de estado o de hoja para ver el resto de las variables."}
                    </p>
                  </div>
                ) : (
                  gruposFicha.map((g) => (
                    <div key={g.key}>
                      <h2 className="sticky top-0 z-10 flex items-baseline justify-between border-b border-line bg-sheet/95 py-1.5 pr-3 pl-4 text-2xs font-bold text-ink-2 backdrop-blur-[2px]">
                        <span className="truncate">{g.nombre}</span>
                        <span className="cifra ml-2 shrink-0 font-semibold text-ink-3">
                          {formatEntero(g.items.length)}
                        </span>
                      </h2>
                      <ul>
                        {g.items.map((c) => (
                          <FilaVariable
                            key={c.key}
                            ref={activaKey === c.key ? filaActivaRef : undefined}
                            campo={c}
                            decision={rev.revision.campos[c.key]}
                            activa={activaKey === c.key}
                            mostrarBloque={filtroFicha === "pendientes"}
                            viendoMencion={activaKey === c.key && viendoMencion}
                            onSeleccionar={() => seleccionarCampo(c.key)}
                            onFolio={() => enfocarCita(c)}
                            onVerMencion={() => enfocarMencion(c)}
                            onConfirmar={() => confirmar(c)}
                            onCorregir={() => empezarCorreccion(c.key)}
                            onNoEncontrado={() => marcarNoEncontrado(c)}
                            onDeshacer={() => void rev.deshacerCampo(c.key)}
                            editor={
                              editandoKey === c.key ? (
                                <EditorCorreccion
                                  key={c.key}
                                  campo={c}
                                  decisionPrevia={rev.revision.campos[c.key]}
                                  marca={marca}
                                  marcando={marcando}
                                  guardando={rev.guardando}
                                  onMarcar={() => setMarcando((m) => !m)}
                                  onCancelar={() => {
                                    setEditandoKey(null);
                                    setMarcando(false);
                                    setMarca(null);
                                  }}
                                  onGuardar={(corr) => {
                                    void rev.corregirCampo(c.key, corr).then((ok) => {
                                      if (ok) {
                                        setEditandoKey(null);
                                        setMarcando(false);
                                        setMarca(null);
                                        siguientePendiente(c.key);
                                      }
                                    });
                                  }}
                                />
                              ) : undefined
                            }
                          />
                        ))}
                      </ul>
                    </div>
                  ))
                )}
              </div>

              {/* Leyenda fija */}
              <p className="flex shrink-0 flex-wrap items-center gap-x-3 gap-y-1 border-t border-line bg-sheet px-4 py-1.5 text-2xs text-ink-3">
                <span className="inline-flex items-center gap-1">
                  <CheckCheck className="size-3 text-verde" aria-hidden /> Confirmado
                </span>
                <span className="inline-flex items-center gap-1">
                  <PenLine className="size-3 text-sello" aria-hidden /> Corregido
                </span>
                <span className="inline-flex items-center gap-1">
                  <SearchX className="size-3 text-ink-2" aria-hidden /> No encontrado
                </span>
                <span className="ml-auto inline-flex items-center gap-1">
                  <span className="cifra font-bold text-sello">f. N</span> folio de la cita
                </span>
              </p>
            </>
          ) : (
            <TablaTarifasPanel
              tabla={resultado.tabla_tarifas}
              decisiones={rev.revision.tarifas}
              unidad={rev.revision.unidad_tarifas}
              filaActivaId={filaTarifaActivaId}
              guardando={rev.guardando}
              onSeleccionarFila={manejarSeleccionFilaTarifa}
              onVerFolio={(n) => {
                setFilaTarifaActivaId(null);
                setFolioElegido(n);
                setPulso((p) => p + 1);
              }}
              onConfirmarUnidad={(confirmada, folioEnc) =>
                void rev.confirmarUnidad(confirmada, folioEnc)
              }
              onDecidirFila={(filaId, d) => rev.decidirFilaTarifa(filaId, d)}
            />
          )}
        </section>

        {/* Panel derecho: Visor PDF */}
        <div className="min-h-0 max-lg:h-[70dvh] lg:h-full">
          <VisorPdf
            url={urlPdf(detalle.id)}
            folio={folio}
            onFolio={setFolioElegido}
            paginas={resultado.paginas}
            resaltado={resaltado}
            avisoSinCaja={avisoSinCaja}
            marcas={marcasPdf}
            onSeleccionarMarca={manejarSeleccionMarca}
            marcando={marcando}
            onMarca={(m) => {
              setMarca(m);
              setMarcando(false);
            }}
          />
        </div>
      </div>

      {atajos && <PanelAtajos onCerrar={() => setAtajos(false)} />}
    </div>
  );
}
