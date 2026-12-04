"""Calibración de una regla nueva del verde (apagada) contra la regla vigente.

Enciende la bandera `--bandera` de `verde_verificado` solo en esta corrida, recalcula el
semáforo sin API y escribe `valores_<grupo>_completa_<bandera>.csv` (no toca el oficial).
Compara con el CSV oficial (`valores_<grupo>_completa.csv`, regla vigente) y lista cada verde
nuevo con su estado frente al oro corregido (ok / DISTINTO / sin_oro) y cada verde perdido.

Uso (desde motor/): uv run python scripts/calibrar_regla.py --bandera ARTICULO_PARAGUAS
Nunca con `prueba`. Devuelve 1 si hay verdes distintos del oro o verdes perdidos.
"""
from __future__ import annotations

import argparse
import collections
import csv
import sys

from motor import catalogo, config, corpus, evaluacion, oro_correcciones
from motor import verde_verificado as vv


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bandera", required=True)
    ap.add_argument("--grupo", default="ajuste")
    args = ap.parse_args()
    if args.grupo == "prueba":
        print("No: `prueba` se mide una sola vez con la regla congelada.", file=sys.stderr)
        return 2
    if getattr(vv, args.bandera, None) is not False:
        print(f"{args.bandera} no es una bandera apagada de verde_verificado.", file=sys.stderr)
        return 2
    cat = catalogo.cargar_yaml(config.CATALOGO)
    origen = config.EXTRACCION / f"extracciones_{args.grupo}_completa.csv"
    base = config.EXTRACCION / f"valores_{args.grupo}_completa.csv"
    destino = config.EXTRACCION / f"valores_{args.grupo}_completa_{args.bandera.lower()}.csv"
    setattr(vv, args.bandera, True)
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
    distintos, perdidos = 0, []
    with open(destino, newline="", encoding="utf-8-sig") as fh:
        for f in csv.DictReader(fh):
            p = previo.get((f["sha256"], f["campo_key"]))
            if p is None or f.get("grupo") != args.grupo:
                continue
            if p["semaforo_valor"] == vv.VERDE and f["semaforo_valor"] != vv.VERDE:
                perdidos.append(f)
                continue
            if f["semaforo_valor"] != vv.VERDE or p["semaforo_valor"] == vv.VERDE:
                continue
            r = oro.get((f["sha256"], f["campo_key"]))
            estado = "sin_oro" if r is None else ("ok" if r["ok"] else "DISTINTO")
            resumen[estado] += 1
            distintos += estado == "DISTINTO"
            print(f"  {estado:8} {f['sha256'][:8]} {f['campo_key']} modelo={f['valor']} "
                  f"oro={'' if r is None else r['oro']} antes={p.get('motivo_valor')}")
    print(f"\nVerdes nuevos por estado: {dict(sorted(resumen.items()))}")
    print(f"Distintos del oro: {distintos}; verdes perdidos: {len(perdidos)}")
    for f in perdidos:
        print(f"  PERDIDO {f['sha256'][:8]} {f['campo_key']} motivo={f['motivo_valor']}")
    return 1 if distintos or perdidos else 0


if __name__ == "__main__":
    sys.exit(main())
