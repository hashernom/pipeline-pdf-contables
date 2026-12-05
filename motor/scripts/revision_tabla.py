"""Revisión ciega de la tabla de tarifas verificada (Hito 3, camino B).

armar: muestra de filas verdes de `tabla_tarifas_<grupo>.csv` (hasta --por-doc por documento),
       lista ciega `catalogo/revision_tabla_<nombre>.csv` (documento, folio, código) y clave aparte
       en `datos/extraccion/revision_tabla_<nombre>_clave.csv` (actividad y tarifa del motor).
medir: compara las decisiones de los revisores A y B con la clave. Una fila es correcta si la
       tarifa coincide y la actividad es la misma (empieza igual y comparte la mayoría de las
       palabras). Lo que no coincide se lista para adjudicar a mano.

Uso (desde motor/):
  uv run python scripts/revision_tabla.py armar --grupos nuevos nuevos2 --nombre holdout --por-doc 3
  uv run python scripts/revision_tabla.py armar --grupos nuevos2 --nombre unidad --por-doc 30 --base v1
  uv run python scripts/revision_tabla.py medir --nombre holdout --a A1.csv A2.csv --b B1.csv B2.csv
      [--adjudicacion adj.csv]
"""
from __future__ import annotations

import argparse
import csv
import math
import random
import sys
from decimal import Decimal, InvalidOperation

from motor import config
from motor.normalizar import texto_busqueda

SEMILLA = 20261204


def _leer(ruta) -> list[dict]:
    with open(ruta, newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def _escribir(ruta, filas: list[dict], columnas: list[str]) -> None:
    with open(ruta, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=columnas)
        w.writeheader()
        w.writerows(filas)


def _clave_fila(f: dict) -> tuple:
    return (f["sha256"], f["folio"], f["codigo"], f["actividad"][:30])


def armar(grupos: list[str], nombre: str, por_doc: int, base: str = "") -> int:
    """Con `base` (sufijo de una versión anterior, p. ej. «v1»), solo las filas que pasaron a
    verde respecto de `tabla_tarifas_<grupo>_<base>.csv`."""
    rnd = random.Random(SEMILLA)
    lista, clave = [], []
    for g in grupos:
        antes = set()
        if base:
            antes = {_clave_fila(f) for f in _leer(config.EXTRACCION / f"tabla_tarifas_{g}_{base}.csv")
                     if f["semaforo"] == "verde"}
        por_sha: dict[str, list[dict]] = {}
        for f in _leer(config.EXTRACCION / f"tabla_tarifas_{g}.csv"):
            if f["semaforo"] == "verde" and _clave_fila(f) not in antes:
                por_sha.setdefault(f["sha256"], []).append(f)
        for sha in sorted(por_sha):
            for f in rnd.sample(por_sha[sha], min(por_doc, len(por_sha[sha]))):
                i = f"T{len(lista) + 1:03d}"
                lista.append({"item_id": i, "grupo": g, "sha256": sha, "archivo": f["archivo"],
                              "folio": f["folio"], "codigo": f["codigo"], "actividad": "",
                              "tarifa_por_mil": "", "decision": "", "nota": ""})
                clave.append({"item_id": i, "grupo": g, "sha256": sha, "folio": f["folio"],
                              "codigo": f["codigo"], "actividad": f["actividad"],
                              "tarifa_por_mil": f["tarifa_por_mil"]})
    rl = config.RAIZ / "motor" / "catalogo" / f"revision_tabla_{nombre}.csv"
    rc = config.EXTRACCION / f"revision_tabla_{nombre}_clave.csv"
    if rl.exists():
        print(f"Ya existe {rl}; no se rehace.", file=sys.stderr)
        return 2
    _escribir(rl, lista, list(lista[0]))
    _escribir(rc, clave, list(clave[0]))
    print(f"{len(lista)} ítems -> {rl} (clave aparte: {rc})")
    return 0


def _num(v: str) -> Decimal | None:
    try:
        return Decimal(str(v).replace(",", ".").strip())
    except (InvalidOperation, ValueError):
        return None


def _palabras(t: str) -> list[str]:
    return [w for w in texto_busqueda(t or "").split() if len(w) >= 3 and w.isalpha()]


def misma_actividad(motor: str, revisor: str) -> bool:
    """Empiezan con la misma palabra y comparten al menos la mitad de las palabras de la más corta
    (el revisor puede transcribir solo el comienzo)."""
    a, b = _palabras(motor), _palabras(revisor)
    if not a or not b or a[0] != b[0]:
        return False
    corta = min(len(set(a)), len(set(b)))
    return len(set(a) & set(b)) >= max(1, math.ceil(corta / 2))


def _correcta(clave: dict, d: dict) -> bool:
    return (d.get("decision") == "valor"
            and _num(d.get("tarifa_por_mil", "")) == _num(clave["tarifa_por_mil"])
            and misma_actividad(clave["actividad"], d.get("actividad", "")))


def _wilson_inf(k: int, n: int, z: float = 1.96) -> float:
    if n == 0:
        return 0.0
    p = k / n
    c = p + z * z / (2 * n)
    r = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - r) / (1 + z * z / n)


def medir(nombre: str, a: list[str], b: list[str], adj: list[str]) -> int:
    clave = {f["item_id"]: f for f in _leer(config.EXTRACCION / f"revision_tabla_{nombre}_clave.csv")}
    da = {f["item_id"]: f for r in a for f in _leer(r)}
    db = {f["item_id"]: f for r in b for f in _leer(r)}
    dj = {f["item_id"]: f for r in adj for f in _leer(r)}
    faltan = [i for i in clave if i not in da or i not in db]
    if faltan:
        print(f"Faltan decisiones de A o B: {', '.join(faltan[:10])}…", file=sys.stderr)
        return 2
    ok, errores, pendientes = 0, [], []
    for i, c in clave.items():
        ca, cb = _correcta(c, da[i]), _correcta(c, db[i])
        if ca and cb:
            ok += 1
        elif i in dj:
            if dj[i].get("correcta") == "si":
                ok += 1
            else:
                errores.append(i)
        else:
            pendientes.append(i)
    n = len(clave)
    print(f"Filas verdes correctas: {ok}/{n - len(pendientes)} adjudicadas; "
          f"confirmadas por A y B: {n - len(pendientes) - len(dj)}; pendientes: {len(pendientes)}")
    if not pendientes:
        print(f"Precisión: {ok / n:.1%} ({ok}/{n}); Wilson 95 % ≥ {_wilson_inf(ok, n):.1%}")
    for i in pendientes + errores:
        c = clave[i]
        print(f"  {'PENDIENTE' if i in pendientes else 'ERROR'} {i} {c['sha256'][:8]} f{c['folio']} "
              f"{c['codigo']}: motor «{c['actividad'][:60]}» {c['tarifa_por_mil']} | "
              f"A {da[i].get('decision')} «{da[i].get('actividad', '')[:50]}» {da[i].get('tarifa_por_mil')} | "
              f"B {db[i].get('decision')} «{db[i].get('actividad', '')[:50]}» {db[i].get('tarifa_por_mil')}")
    return 1 if errores or pendientes else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("armar")
    p.add_argument("--grupos", nargs="+", required=True)
    p.add_argument("--nombre", required=True)
    p.add_argument("--por-doc", type=int, default=3)
    p.add_argument("--base", default="", help="sufijo de la versión anterior: solo verdes nuevos")
    m = sub.add_parser("medir")
    m.add_argument("--nombre", required=True)
    m.add_argument("--a", nargs="+", required=True)
    m.add_argument("--b", nargs="+", required=True)
    m.add_argument("--adjudicacion", nargs="*", default=[])
    args = ap.parse_args()
    if any(g == "prueba" for g in getattr(args, "grupos", [])):
        print("No: `prueba` no se usa.", file=sys.stderr)
        return 2
    if args.cmd == "armar":
        return armar(args.grupos, args.nombre, args.por_doc, args.base)
    return medir(args.nombre, args.a, args.b, args.adjudicacion)


if __name__ == "__main__":
    sys.exit(main())
