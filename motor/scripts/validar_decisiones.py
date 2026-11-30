"""Valida un CSV de decisiones de un revisor ciego antes de volcarlo a la lista de prueba.

Uso (desde motor/):
  uv run python scripts/validar_decisiones.py <decisiones.csv> <hoja> [--mitad A|B]

<hoja> es el slug del archivo revision_prueba_<hoja>.csv (actividades_no_sujetas,
elementos_del_tributo, tarifas). --mitad parte los documentos (sha256 ordenados) en dos.
Revisa formato, decisiones, reglas, evidencia literal en su folio y cobertura. No lee la clave.
"""

import argparse
import csv
import sys
from pathlib import Path

from motor import config, revision_ciega
from motor.oro_correcciones import (Correccion, CorreccionInvalida, reglas_de_criterios,
                                    validar, verificar_evidencia)

COLS = ["item_id", "decision", "oro_corregido", "regla", "pagina", "evidencia", "revisor_nota"]


def items_asignados(hoja: str, mitad: str | None) -> dict[str, dict]:
    path = config.RAIZ / f"motor/catalogo/revision_prueba_{hoja}.csv"
    with open(path, encoding="utf-8-sig", newline="") as fh:
        filas = list(csv.DictReader(fh))
    if mitad:
        shas = sorted({f["sha256"] for f in filas})
        corte = len(shas) // 2
        elegidos = set(shas[:corte] if mitad == "A" else shas[corte:])
        filas = [f for f in filas if f["sha256"] in elegidos]
    return {f["item_id"]: f for f in filas}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("decisiones")
    ap.add_argument("hoja")
    ap.add_argument("--mitad", choices=["A", "B"])
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    asignados = items_asignados(args.hoja, args.mitad)
    reglas = reglas_de_criterios()
    with open(args.decisiones, encoding="utf-8-sig", newline="") as fh:
        lector = csv.DictReader(fh)
        if lector.fieldnames != COLS:
            print(f"columnas {lector.fieldnames}, se esperaba {COLS}")
            return 1
        filas = list(lector)
    errores, vistos = [], set()
    conteo = {d: 0 for d in revision_ciega.DECISIONES}
    for n, f in enumerate(filas, start=2):
        donde = f"fila {n} ({f['item_id']})"
        item = asignados.get(f["item_id"])
        if item is None or f["item_id"] in vistos:
            errores.append(f"{donde}: ítem no asignado o repetido")
            continue
        vistos.add(f["item_id"])
        d = (f["decision"] or "").strip()
        if d not in revision_ciega.DECISIONES:
            errores.append(f"{donde}: decisión «{d}»")
            continue
        conteo[d] += 1
        if d != "corregir":
            if (f["oro_corregido"] or "").strip():
                errores.append(f"{donde}: oro_corregido lleno con decisión {d}")
            if d == "duda" and not (f["revisor_nota"] or "").strip():
                errores.append(f"{donde}: duda sin revisor_nota")
            continue
        c = Correccion(item["sha256"], item["bloque"], item["campo"], item["oro_original"].strip(),
                       f["oro_corregido"].strip(), f["regla"].strip(), f["pagina"].strip(),
                       f["evidencia"].strip(), f["revisor_nota"].strip())
        try:
            validar(c, donde, reglas)
            verificar_evidencia(c)
        except CorreccionInvalida as exc:
            errores.append(f"{donde}: {exc}")
    faltan = sorted(set(asignados) - vistos)
    print(f"asignados {len(asignados)}, decididos {len(vistos)}, faltan {len(faltan)}; {conteo}")
    if faltan:
        print("faltan:", ", ".join(faltan[:40]) + (" ..." if len(faltan) > 40 else ""))
    for e in errores:
        print("ERROR", e)
    return 1 if errores or faltan else 0


if __name__ == "__main__":
    raise SystemExit(main())
