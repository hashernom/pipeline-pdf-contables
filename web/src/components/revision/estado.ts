"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  ErrorApi,
  confirmarUnidadTabla,
  guardarDecisionTarifa,
  guardarDecisiones,
} from "@/lib/data";
import type {
  Caja,
  CampoFicha,
  ConfirmacionUnidad,
  DecisionCampo,
  DecisionTarifa,
  FilaTarifa,
  RevisionGuardada,
} from "@/lib/types";

export type EstadoEfectivoTarifa =
  | "verde"
  | "amarillo"
  | "confirmado"
  | "confirmado_unidad"
  | "corregido"
  | "descartada";

export function obtenerEstadoEfectivoTarifa(
  fila: FilaTarifa,
  decision: DecisionTarifa | undefined,
  unidadConfirmada: boolean,
): EstadoEfectivoTarifa {
  if (decision) return decision.estado;
  if (unidadConfirmada && fila.motivo_codigo === "fila_sin_unidad") {
    return "confirmado_unidad";
  }
  return fila.semaforo;
}

export function esTarifaPendiente(estado: EstadoEfectivoTarifa): boolean {
  return estado === "amarillo";
}

export function esTarifaVerificada(estado: EstadoEfectivoTarifa): boolean {
  return (
    estado === "verde" ||
    estado === "confirmado" ||
    estado === "confirmado_unidad" ||
    estado === "corregido"
  );
}

export interface CorreccionInput {
  valor: string | null;
  folio: number;
  cita: string;
  caja: Caja | null;
  motivo?: string;
}

type AccionHistorial =
  | {
      id: number;
      tipo: "campos";
      previo: Record<string, DecisionCampo | null>;
      focoKey?: string;
    }
  | {
      id: number;
      tipo: "tarifa";
      filaId: string;
      previo: DecisionTarifa | null;
    }
  | {
      id: number;
      tipo: "unidad";
      previo: ConfirmacionUnidad;
    };

export interface ResultadoDeshacer {
  tipo: AccionHistorial["tipo"];
  focoKey?: string;
  filaId?: string;
}

function describirErrorGuardado(err: unknown): string {
  if (err instanceof ErrorApi) {
    if (err.status === 422) {
      return "El servidor rechazó la corrección: se exige folio válido (≥ 1) y cita literal no vacía.";
    }
    return err.message;
  }
  return "No se pudo guardar en el servidor local. Se revirtió el último cambio.";
}

function aplicarPatchCampos(
  rev: RevisionGuardada,
  patch: Record<string, DecisionCampo | null>,
): RevisionGuardada {
  const campos = { ...rev.campos };
  for (const [k, d] of Object.entries(patch)) {
    if (d === null) {
      delete campos[k];
    } else {
      campos[k] = d;
    }
  }
  return { ...rev, campos };
}

function aplicarDecisionTarifa(
  rev: RevisionGuardada,
  filaId: string,
  d: DecisionTarifa | null,
): RevisionGuardada {
  const tarifas = { ...rev.tarifas };
  if (d === null) {
    delete tarifas[filaId];
  } else {
    tarifas[filaId] = d;
  }
  return { ...rev, tarifas };
}

export function useRevisionIca(docId: string, revisionInicial: RevisionGuardada) {
  const [revision, setRevision] = useState<RevisionGuardada>(revisionInicial);
  const [prevSync, setPrevSync] = useState({ docId, revisionInicial });
  const [enVueloCount, setEnVueloCount] = useState(0);
  const [haGuardado, setHaGuardado] = useState(false);
  const [errorGuardado, setErrorGuardado] = useState<string | null>(null);
  const [puedeDeshacer, setPuedeDeshacer] = useState(false);

  if (prevSync.docId !== docId || prevSync.revisionInicial !== revisionInicial) {
    setPrevSync({ docId, revisionInicial });
    setRevision(revisionInicial);
    setErrorGuardado(null);
    if (prevSync.docId !== docId) {
      setPuedeDeshacer(false);
      setHaGuardado(false);
    }
  }

  // Referencias accedidas únicamente desde callbacks serializados y efectos.
  const colaRef = useRef<Promise<void>>(Promise.resolve());
  const servidorRef = useRef<RevisionGuardada>(revisionInicial);
  const historialRef = useRef<AccionHistorial[]>([]);
  const enVueloRef = useRef(0);
  const seqRef = useRef(0);

  useEffect(() => {
    servidorRef.current = revisionInicial;
  }, [docId, revisionInicial]);

  useEffect(() => {
    historialRef.current = [];
  }, [docId]);

  const limpiarErrorGuardado = useCallback(() => setErrorGuardado(null), []);

  const ejecutarPatchCamposEnCola = useCallback(
    async (
      patch: Record<string, DecisionCampo | null>,
      registrarHistorial: boolean,
      focoKey?: string,
    ): Promise<boolean> => {
      const previoServidor: Record<string, DecisionCampo | null> = {};
      for (const k of Object.keys(patch)) {
        previoServidor[k] = servidorRef.current.campos[k] ?? null;
      }

      try {
        const srv = await guardarDecisiones(docId, patch);
        servidorRef.current = srv;
        enVueloRef.current = Math.max(0, enVueloRef.current - 1);
        setEnVueloCount((n) => Math.max(0, n - 1));
        setHaGuardado(true);

        if (enVueloRef.current === 0) {
          setRevision(srv);
        } else {
          const parcial: Record<string, DecisionCampo | null> = {};
          for (const k of Object.keys(patch)) {
            parcial[k] = srv.campos[k] ?? null;
          }
          setRevision((prev) => aplicarPatchCampos(prev, parcial));
        }

        if (registrarHistorial) {
          seqRef.current += 1;
          const item: AccionHistorial = {
            id: seqRef.current,
            tipo: "campos",
            previo: previoServidor,
            focoKey,
          };
          historialRef.current = [...historialRef.current.slice(-49), item];
          setPuedeDeshacer(true);
        }
        return true;
      } catch (err) {
        enVueloRef.current = Math.max(0, enVueloRef.current - 1);
        setEnVueloCount((n) => Math.max(0, n - 1));
        setRevision((prev) => aplicarPatchCampos(prev, previoServidor));
        setErrorGuardado(describirErrorGuardado(err));
        return false;
      }
    },
    [docId],
  );

  const ejecutarUnidadEnCola = useCallback(
    async (
      optimista: ConfirmacionUnidad,
      registrarHistorial: boolean,
    ): Promise<boolean> => {
      const previoUnidad = servidorRef.current.unidad_tarifas;
      try {
        const srv = await confirmarUnidadTabla(docId, optimista);
        servidorRef.current = srv;
        enVueloRef.current = Math.max(0, enVueloRef.current - 1);
        setEnVueloCount((n) => Math.max(0, n - 1));
        setHaGuardado(true);

        if (enVueloRef.current === 0) {
          setRevision(srv);
        } else {
          setRevision((prev) => ({ ...prev, unidad_tarifas: srv.unidad_tarifas }));
        }

        if (registrarHistorial) {
          seqRef.current += 1;
          const item: AccionHistorial = {
            id: seqRef.current,
            tipo: "unidad",
            previo: previoUnidad ?? {
              confirmada: false,
              folio_encabezado: optimista.folio_encabezado ?? null,
            },
          };
          historialRef.current = [...historialRef.current.slice(-49), item];
          setPuedeDeshacer(true);
        }
        return true;
      } catch (err) {
        enVueloRef.current = Math.max(0, enVueloRef.current - 1);
        setEnVueloCount((n) => Math.max(0, n - 1));
        setRevision((prev) => ({ ...prev, unidad_tarifas: previoUnidad }));
        setErrorGuardado(describirErrorGuardado(err));
        return false;
      }
    },
    [docId],
  );

  const ejecutarTarifaEnCola = useCallback(
    async (
      filaId: string,
      d: DecisionTarifa | null,
      registrarHistorial: boolean,
    ): Promise<boolean> => {
      const previo = servidorRef.current.tarifas[filaId] ?? null;
      try {
        const srv = await guardarDecisionTarifa(docId, filaId, d);
        servidorRef.current = srv;
        enVueloRef.current = Math.max(0, enVueloRef.current - 1);
        setEnVueloCount((n) => Math.max(0, n - 1));
        setHaGuardado(true);

        if (enVueloRef.current === 0) {
          setRevision(srv);
        } else {
          setRevision((prev) =>
            aplicarDecisionTarifa(prev, filaId, srv.tarifas[filaId] ?? null),
          );
        }

        if (registrarHistorial) {
          seqRef.current += 1;
          const item: AccionHistorial = {
            id: seqRef.current,
            tipo: "tarifa",
            filaId,
            previo,
          };
          historialRef.current = [...historialRef.current.slice(-49), item];
          setPuedeDeshacer(true);
        }
        return true;
      } catch (err) {
        enVueloRef.current = Math.max(0, enVueloRef.current - 1);
        setEnVueloCount((n) => Math.max(0, n - 1));
        setRevision((prev) => aplicarDecisionTarifa(prev, filaId, previo));
        setErrorGuardado(describirErrorGuardado(err));
        return false;
      }
    },
    [docId],
  );

  const enviarPatchCampos = useCallback(
    (
      patch: Record<string, DecisionCampo | null>,
      opciones?: { registrarHistorial?: boolean; focoKey?: string },
    ): Promise<boolean> => {
      if (Object.keys(patch).length === 0) return Promise.resolve(true);

      const registrar = opciones?.registrarHistorial ?? true;
      setErrorGuardado(null);
      setRevision((prev) => aplicarPatchCampos(prev, patch));

      enVueloRef.current += 1;
      setEnVueloCount((n) => n + 1);

      const tarea = colaRef.current.then(() =>
        ejecutarPatchCamposEnCola(patch, registrar, opciones?.focoKey),
      );

      colaRef.current = tarea.then(
        () => undefined,
        () => undefined,
      );
      return tarea;
    },
    [ejecutarPatchCamposEnCola],
  );

  const confirmarCampo = useCallback(
    (c: CampoFicha) => {
      const decision: DecisionCampo = {
        estado: "confirmado",
        valor: c.valor,
        folio: c.folio,
        cita: c.cita,
        caja: c.caja,
        motivo: "",
      };
      return enviarPatchCampos({ [c.key]: decision }, { focoKey: c.key });
    },
    [enviarPatchCampos],
  );

  const confirmarVerdes = useCallback(
    (cs: CampoFicha[]) => {
      if (cs.length === 0) return Promise.resolve(true);
      const patch: Record<string, DecisionCampo> = {};
      for (const c of cs) {
        patch[c.key] = {
          estado: "confirmado",
          valor: c.valor,
          folio: c.folio,
          cita: c.cita,
          caja: c.caja,
          motivo: "",
        };
      }
      return enviarPatchCampos(patch, { focoKey: cs[0]?.key });
    },
    [enviarPatchCampos],
  );

  const corregirCampo = useCallback(
    (key: string, d: CorreccionInput) => {
      const decision: DecisionCampo = {
        estado: "corregido",
        valor: d.valor,
        folio: d.folio,
        cita: d.cita,
        caja: d.caja,
        motivo: d.motivo ?? "",
      };
      return enviarPatchCampos({ [key]: decision }, { focoKey: key });
    },
    [enviarPatchCampos],
  );

  const marcarNoEncontrado = useCallback(
    (key: string, motivo: string) => {
      const decision: DecisionCampo = {
        estado: "no_encontrado",
        valor: null,
        folio: null,
        cita: null,
        caja: null,
        motivo,
      };
      return enviarPatchCampos({ [key]: decision }, { focoKey: key });
    },
    [enviarPatchCampos],
  );

  const deshacerCampo = useCallback(
    (key: string) => {
      return enviarPatchCampos({ [key]: null }, { focoKey: key });
    },
    [enviarPatchCampos],
  );

  const confirmarUnidad = useCallback(
    (
      confirmada: boolean,
      folioEncabezado: number | null,
      registrarHistorial = true,
    ): Promise<boolean> => {
      setErrorGuardado(null);
      const optimista: ConfirmacionUnidad = {
        confirmada,
        folio_encabezado: folioEncabezado,
      };
      setRevision((prev) => ({ ...prev, unidad_tarifas: optimista }));

      enVueloRef.current += 1;
      setEnVueloCount((n) => n + 1);

      const tarea = colaRef.current.then(() =>
        ejecutarUnidadEnCola(optimista, registrarHistorial),
      );

      colaRef.current = tarea.then(
        () => undefined,
        () => undefined,
      );
      return tarea;
    },
    [ejecutarUnidadEnCola],
  );

  const decidirFilaTarifa = useCallback(
    (
      filaId: string,
      d: DecisionTarifa | null,
      registrarHistorial = true,
    ): Promise<boolean> => {
      setErrorGuardado(null);
      setRevision((prev) => aplicarDecisionTarifa(prev, filaId, d));

      enVueloRef.current += 1;
      setEnVueloCount((n) => n + 1);

      const tarea = colaRef.current.then(() =>
        ejecutarTarifaEnCola(filaId, d, registrarHistorial),
      );

      colaRef.current = tarea.then(
        () => undefined,
        () => undefined,
      );
      return tarea;
    },
    [ejecutarTarifaEnCola],
  );

  const deshacerUltima = useCallback((): Promise<ResultadoDeshacer | null> => {
    setErrorGuardado(null);

    const tarea = colaRef.current.then(async (): Promise<ResultadoDeshacer | null> => {
      const pila = historialRef.current;
      const ultima = pila[pila.length - 1];
      if (!ultima) {
        setPuedeDeshacer(false);
        return null;
      }

      enVueloRef.current += 1;
      setEnVueloCount((n) => n + 1);

      let ok = false;
      if (ultima.tipo === "campos") {
        setRevision((prev) => aplicarPatchCampos(prev, ultima.previo));
        ok = await ejecutarPatchCamposEnCola(ultima.previo, false);
      } else if (ultima.tipo === "tarifa") {
        setRevision((prev) =>
          aplicarDecisionTarifa(prev, ultima.filaId, ultima.previo),
        );
        ok = await ejecutarTarifaEnCola(ultima.filaId, ultima.previo, false);
      } else {
        setRevision((prev) => ({ ...prev, unidad_tarifas: ultima.previo }));
        ok = await ejecutarUnidadEnCola(ultima.previo, false);
      }

      if (!ok) {
        // Conserva la entrada intacta en la pila si el servidor rechazó o falló la red.
        return null;
      }

      const restante = historialRef.current.slice(0, -1);
      historialRef.current = restante;
      setPuedeDeshacer(restante.length > 0);

      if (ultima.tipo === "campos") {
        return { tipo: "campos", focoKey: ultima.focoKey };
      }
      if (ultima.tipo === "tarifa") {
        return { tipo: "tarifa", filaId: ultima.filaId };
      }
      return { tipo: "unidad" };
    });

    colaRef.current = tarea.then(
      () => undefined,
      () => undefined,
    );
    return tarea;
  }, [ejecutarPatchCamposEnCola, ejecutarTarifaEnCola, ejecutarUnidadEnCola]);

  const resueltosFicha = useMemo(
    () => Object.keys(revision.campos).length,
    [revision.campos],
  );

  const tarifasRevisadas = useMemo(
    () => Object.keys(revision.tarifas).length,
    [revision.tarifas],
  );

  return {
    revision,
    guardando: enVueloCount > 0,
    haGuardado,
    errorGuardado,
    limpiarErrorGuardado,
    confirmarCampo,
    confirmarVerdes,
    corregirCampo,
    marcarNoEncontrado,
    deshacerCampo,
    confirmarUnidad,
    decidirFilaTarifa,
    deshacerUltima,
    puedeDeshacer,
    resueltosFicha,
    tarifasRevisadas,
  };
}
