"""Calibración de la regla v4 (Hito 2, pasos 2 y 4).

Enciende `CITA_FOLIO_VECINO` (paso 2) y `TRAMITE_EN_AUSENCIA` (paso 4) solo en esta corrida,
recalcula el semáforo sin API y escribe `valores_<grupo>_completa_v4.csv` (no toca el oficial).
Compara con el CSV de la regla v3 (`valores_<grupo>_completa.csv`) y lista:

- cada verde nuevo, con el paso que lo abrió y su estado frente al oro corregido
  (ok / DISTINTO / sin oro: celda `dudosa` u otra no comparable);
- cada verde que se pierde (debe ser cero).

Uso (desde motor/): uv run python scripts/calibrar_v4.py --grupo ajuste [--solo paso2|paso4]
Solo `ajuste` (calibración) o un holdout; nunca `prueba`. Devuelve 1 si hay verdes distintos del
oro o verdes perdidos: cada uno se revisa contra el PDF antes de congelar.
"""
from __future__ import annotations

import argparse
import collections
import csv
import sys

from motor import catalogo, config, corpus, evaluacion, oro_correcciones
from motor import verde_verificado as vv


def _paso(motivo_v3: str) -> str:
    if "concepto_en_documento" in motivo_v3:
        return "paso4"
    if "cita_no_verificada:pagina_desplazada" in motivo_v3:
        return "paso2"
    return "otro"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--grupo", default="ajuste")
    ap.add_argument("--solo", choices=["paso2", "paso4"])
    args = ap.parse_args()
    if args.grupo == "prueba":
        print("No: `prueba` se mide una sola vez con la regla congelada.", file=sys.stderr)
        return 2
    cat = catalogo.cargar_yaml(config.CATALOGO)
    origen = config.EXTRACCION / f"extracciones_{args.grupo}_completa.csv"
    base = config.EXTRACCION / f"valores_{args.grupo}_completa.csv"
    destino = config.EXTRACCION / f"valores_{args.grupo}_completa_v4.csv"
    vv.CITA_FOLIO_VECINO = args.solo in (None, "paso2")
    vv.TRAMITE_EN_AUSENCIA = args.solo in (None, "paso4")
    cuentas = vv.recalcular_csv(origen, destino, cat, corpus.paginas_con_texto, grupo=args.grupo)
    print(f"{destino.name}: {dict(sorted(cuentas.items()))}")

    corr = (oro_correcciones.cargar(config.CORRECCIONES_ORO, oro_correcciones.reglas_de_criterios())
            if config.CORRECCIONES_ORO.exists() else [])
    registro: list[dict] = []
    evaluacion.evaluar(destino, config.ORO / "set_de_oro.csv", args.grupo, cat, corr,
                       registro=registro)
    oro = {(r["sha256"], r["campo"]): r for r in registro}
    with open(base, newline="", encoding="utf-8-sig") as fh:
        previo = {(f["sha256"], f["campo_key"]): f for f in csv.DictReader(fh)
                  if f.get("grupo") == args.grupo}

    resumen: collections.Counter = collections.Counter()
    distintos, perdidos = [], []
    with open(destino, newline="", encoding="utf-8-sig") as fh:
        for f in csv.DictReader(fh):
            if f.get("grupo") != args.grupo:
                continue
            p = previo.get((f["sha256"], f["campo_key"]))
            if p is None:
                continue
            if p["semaforo_valor"] == vv.VERDE and f["semaforo_valor"] != vv.VERDE:
                perdidos.append(f)
                continue
            if f["semaforo_valor"] != vv.VERDE or p["semaforo_valor"] == vv.VERDE:
                continue
            r = oro.get((f["sha256"], f["campo_key"]))
            estado = "sin_oro" if r is None else ("ok" if r["ok"] else "DISTINTO")
            paso = _paso(p.get("motivo_valor") or "")
            resumen[(paso, estado)] += 1
            if estado == "DISTINTO":
                distintos.append((f, r))
            print(f"  {paso} {estado:8} {f['sha256'][:8]} {f['campo_key']} "
                  f"modelo={f['valor']} oro={'' if r is None else r['oro']} "
                  f"v3={p.get('motivo_valor')}")

    print(f"\nVerdes nuevos por paso y estado: {dict(sorted(resumen.items()))}")
    print(f"Distintos del oro: {len(distintos)}; verdes perdidos: {len(perdidos)}")
    for f in perdidos:
        print(f"  PERDIDO {f['sha256'][:8]} {f['campo_key']} motivo={f['motivo_valor']}")
    return 1 if distintos or perdidos else 0


if __name__ == "__main__":
    sys.exit(main())
