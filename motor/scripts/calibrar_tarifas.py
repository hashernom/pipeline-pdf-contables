"""Calibración del recálculo de tarifas CIIU (Hito 2, paso 3, Task 4).

Enciende `TARIFAS_VERDES` solo en esta corrida, escribe los valores en un CSV aparte
(`valores_<grupo>_completa_tarifas.csv`, no toca el oficial) y compara con el oro corregido:

- cada tarifa verde con su valor de oro (un solo verde errado = la regla no entra);
- cada discrepancia programa-modelo (`tarifa_recalculo_distinto`) con quién coincide con el oro.

Uso (desde motor/): uv run python scripts/calibrar_tarifas.py --grupo ajuste
Solo para `ajuste` (calibración) o un holdout; nunca `prueba`.
"""
from __future__ import annotations

import argparse
import collections
import csv
import sys
from decimal import Decimal, InvalidOperation

from motor import catalogo, config, corpus, evaluacion, oro_correcciones, tarifas_ciiu
from motor import verde_verificado as vv


def _num(v: str) -> Decimal | None:
    try:
        return Decimal(v)
    except (InvalidOperation, TypeError):
        return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--grupo", default="ajuste")
    args = ap.parse_args()
    if args.grupo == "prueba":
        print("No: `prueba` se mide una sola vez con la regla congelada.", file=sys.stderr)
        return 2
    cat = catalogo.cargar_yaml(config.CATALOGO)
    ciiu = tarifas_ciiu.cargar_ciiu(config.CIIU)
    origen = config.EXTRACCION / f"extracciones_{args.grupo}_completa.csv"
    destino = config.EXTRACCION / f"valores_{args.grupo}_completa_tarifas.csv"
    vv.TARIFAS_VERDES = True
    cuentas = vv.recalcular_csv(
        origen, destino, cat, corpus.paginas_con_texto, grupo=args.grupo,
        tablas_de=lambda sha, pags: tarifas_ciiu.leer_tabla(corpus.ruta_pdf(sha), pags, ciiu,
                                                            corpus.paginas_digitales(sha)))
    print(f"{destino.name}: {dict(sorted(cuentas.items()))}")

    corr = (oro_correcciones.cargar(config.CORRECCIONES_ORO, oro_correcciones.reglas_de_criterios())
            if config.CORRECCIONES_ORO.exists() else [])
    registro: list[dict] = []
    evaluacion.evaluar(destino, config.ORO / "set_de_oro.csv", args.grupo, cat, corr,
                       registro=registro)
    oro = {(r["sha256"], r["campo"]): r for r in registro}
    with open(destino, newline="", encoding="utf-8-sig") as fh:
        filas = [f for f in csv.DictReader(fh) if f.get("grupo") == args.grupo
                 and f["bloque_key"] == vv.BLOQUE_TARIFAS]

    verdes, distintos = [], []
    motivos = collections.Counter()
    for f in filas:
        r = oro.get((f["sha256"], f["campo_key"]))
        m = f.get("motivo_valor") or ""
        motivos.update({x.split(":")[0] for x in m.split(";") if x.startswith("tarifa_")})
        if f["semaforo_valor"] == vv.VERDE:
            verdes.append((f, r))
        elif "tarifa_recalculo_distinto" in m:
            prog = m.split("tarifa_recalculo_distinto:")[1].split(";")[0]
            distintos.append((f, r, prog))

    print(f"\nMotivos de tarifa: {dict(motivos.most_common())}")
    errados = [(f, r) for f, r in verdes if r is not None and not r["ok"]]
    sin_oro = [f for f, r in verdes if r is None]
    print(f"\nTarifas verdes: {len(verdes)} (con oro {len(verdes) - len(sin_oro)}, "
          f"errados {len(errados)})")
    for f, r in verdes:
        estado = "SIN ORO" if r is None else ("ok" if r["ok"] else "ERRADO")
        print(f"  {estado:7} {f['sha256'][:8]} {f['campo_key'].rsplit('.', 1)[-1]} "
              f"modelo={f['valor']} oro={'' if r is None else r['oro']}")

    print(f"\nDiscrepancias programa-modelo: {len(distintos)}")
    quien = collections.Counter()
    for f, r, prog in distintos:
        o = None if r is None else _num(r["oro"])
        p_ok, m_ok = (o is not None and _num(prog) == o), (r is not None and r["ok"])
        quien["programa" if p_ok and not m_ok else "modelo" if m_ok and not p_ok
              else "ambos" if p_ok and m_ok else "ninguno" if r is not None else "sin_oro"] += 1
        print(f"  {f['sha256'][:8]} {f['campo_key'].rsplit('.', 1)[-1]} modelo={f['valor']} "
              f"programa={prog} oro={'' if r is None else r['oro']}")
    print(f"Quién coincide con el oro: {dict(quien)}")
    return 1 if errados else 0


if __name__ == "__main__":
    sys.exit(main())
