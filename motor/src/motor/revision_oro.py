"""Lista de revisión del oro, simétrica: desacuerdos y una muestra pareada de acuerdos.

El revisor decide el valor correcto sin ver la respuesta del modelo, así que la lista no
distingue de qué tipo es cada ítem. Para no sesgar la medición hacia el modelo, por cada
desacuerdo se revisa también un acuerdo del mismo campo (si faltan, del mismo bloque, y si
faltan, de cualquier otro bloque de la misma hoja).
"""

import csv
import math
import random
from dataclasses import dataclass
from pathlib import Path

SEMILLA_REVISION = 20261130


def _clave(r: dict) -> tuple[str, str, str]:
    return (r["sha256"], r["hoja"], r["campo"])


def armar_lista(registro: list[dict], semilla: int = SEMILLA_REVISION) -> list[dict]:
    """Ítems a revisar, barajados, cada uno con `tipo` ("desacuerdo" | "acuerdo")."""
    rng = random.Random(semilla)
    registro = sorted(registro, key=_clave)
    desacuerdos = [r for r in registro if not r["ok"]]
    acuerdos = [r for r in registro if r["ok"]]
    usados: set = set()
    elegidos: list[dict] = []
    for d in sorted(desacuerdos, key=_clave):
        for nivel in ("campo", "bloque", "hoja"):
            pool = [a for a in acuerdos if a[nivel] == d[nivel] and _clave(a) not in usados]
            if pool:
                a = rng.choice(pool)
                usados.add(_clave(a))
                elegidos.append(a)
                break
    lista = [{**r, "tipo_item": "desacuerdo"} for r in desacuerdos]
    lista += [{**r, "tipo_item": "acuerdo"} for r in elegidos]
    rng.shuffle(lista)
    return lista


# ---- acierto corregido ajustado ------------------------------------------------------------
# Todos los desacuerdos se revisaron pero solo una muestra de los acuerdos. Los acuerdos sin
# revisar tienen, por lo bajo, la misma tasa de error del oro que los de la muestra, y esos
# errores convertirían aciertos en fallos: la cifra corregida sin ajustar sobrestima.

Z95 = 1.96
_DECISIONES_CORREGIDO = ("corregido", "corregir")


def cargar_revision(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def claves_revisadas(filas: list[dict]) -> set[tuple[str, str, str]]:
    """(sha256, hoja, campo) de cada valor de la lista de revisión."""
    return {(f["sha256"], f["hoja"], f["campo"]) for f in filas}


def tasa_acuerdo(filas: list[dict]) -> tuple[int, int]:
    """(acuerdos cuyo oro resultó erróneo, acuerdos revisados)."""
    acuerdos = [f for f in filas if f["tipo_item"] == "acuerdo"]
    return sum(f["decision"] in _DECISIONES_CORREGIDO for f in acuerdos), len(acuerdos)


def intervalo_wilson(k: int, n: int, z: float = Z95) -> tuple[float, float]:
    """Intervalo de Wilson para una proporción k/n."""
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    den = 1 + z * z / n
    centro = (p + z * z / (2 * n)) / den
    mitad = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, centro - mitad), min(1.0, centro + mitad))


@dataclass(frozen=True)
class Ajuste:
    ok: int            # aciertos con el oro corregido
    n: int             # valores evaluables
    no_revisados: int  # aciertos que no entraron a la revisión
    p: float           # tasa de error del oro en los acuerdos revisados
    ajustado: float    # (ok - p * no_revisados) / n
    lo: float          # con la cota alta de p (Wilson 95 %)
    hi: float          # con la cota baja de p

    @property
    def acierto(self) -> float | None:
        return self.ok / self.n if self.n else None


def ajustar(registro: list[dict], revisadas: set[tuple[str, str, str]], k: int,
            n_muestra: int) -> dict[str, Ajuste] | None:
    """Acierto corregido ajustado: total, por hoja (`hoja:<h>`) y por color (`color:<c>`).

    `registro` son los valores evaluados con el oro corregido; `k/n_muestra` la tasa de error del
    oro en la muestra de acuerdos revisados. None si el ajuste no aplica: no hay muestra, o hay
    fallos sin revisar (la revisión se armó con otra corrida y no cubre todos sus desacuerdos).
    """
    if n_muestra == 0 or not registro:
        return None
    sin_revisar = [r for r in registro if (r["sha256"], r["hoja"], r["campo"]) not in revisadas]
    if any(not r["ok"] for r in sin_revisar):
        return None
    p = k / n_muestra
    p_lo, p_hi = intervalo_wilson(k, n_muestra)
    cortes: dict[str, list[dict]] = {"total": registro}
    for r in registro:
        cortes.setdefault(f"hoja:{r['hoja']}", []).append(r)
        cortes.setdefault(f"color:{r['color']}", []).append(r)
    salida: dict[str, Ajuste] = {}
    for nombre, rs in sorted(cortes.items(), key=lambda kv: (kv[0] != "total", kv[0].startswith("color:"), kv[0])):
        ok = sum(bool(r["ok"]) for r in rs)
        nr = sum(1 for r in rs if (r["sha256"], r["hoja"], r["campo"]) not in revisadas)
        n = len(rs)
        salida[nombre] = Ajuste(ok, n, nr, p, (ok - p * nr) / n,
                                (ok - p_hi * nr) / n, (ok - p_lo * nr) / n)
    return salida
