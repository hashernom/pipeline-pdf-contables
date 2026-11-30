"""Lista de revisión del oro, simétrica: desacuerdos y una muestra pareada de acuerdos.

El revisor decide el valor correcto sin ver la respuesta del modelo, así que la lista no
distingue de qué tipo es cada ítem. Para no sesgar la medición hacia el modelo, por cada
desacuerdo se revisa también un acuerdo del mismo campo (si faltan, del mismo bloque, y si
faltan, de cualquier otro bloque de la misma hoja).
"""

import random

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
