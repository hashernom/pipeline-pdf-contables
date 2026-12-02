"""Paso 0 del Hito 2: de dónde sale el amarillo con la regla vigente.

Cuenta, por grupo y sobre el CSV de valores (`valores_<grupo>_<estrategia>.csv`), la cobertura
verde por hoja y por clase de campo, los motivos de amarillo (único y cualquiera) y los verdes
numéricos por campo. No necesita oro; si se pasan los aciertos de `eval_valor` (grupos con oro),
agrega cuántos de cada motivo único estaban bien. Así se prioriza con la población real (un
holdout como `nuevos`) y no solo con `ajuste`.
"""
from __future__ import annotations

import csv
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from motor.catalogo import Catalogo
from motor.verde_verificado import AMARILLO, SIN_EXTRACCION, VERDE

COLORES = (VERDE, AMARILLO, SIN_EXTRACCION)
CLASES = ("presencia", "si_no", "numero", "tarifa", "texto_libre", "otro")
HOJA_TARIFAS = "Tarifas"


def clase(campo_key: str, hoja: str, cat: Catalogo) -> str:
    """presencia | si_no | numero (fuera de tarifas) | tarifa | texto_libre | otro."""
    for b in cat.bloques:
        if campo_key == b.presencia_key:
            return "presencia"
        for c in b.campos:
            if c.key == campo_key:
                if c.tipo == "numero":
                    return "tarifa" if hoja == HOJA_TARIFAS or b.hoja == HOJA_TARIFAS else "numero"
                return c.tipo if c.tipo in CLASES else "otro"
    return "otro"


def _motivos(f: dict) -> set[str]:
    return {m.split(":")[0] for m in (f.get("motivo_valor") or "").split(";") if m}


@dataclass
class Diagnostico:
    total: int = 0
    colores: Counter = field(default_factory=Counter)
    por_hoja: dict[str, Counter] = field(default_factory=dict)
    por_clase: dict[str, Counter] = field(default_factory=dict)
    motivo_unico: dict[str, int] = field(default_factory=dict)
    motivo_cualquiera: Counter = field(default_factory=Counter)
    # motivo único -> [correctos, evaluados con oro]
    motivo_unico_ok: dict[str, list[int]] = field(default_factory=dict)
    verdes_numericos: dict[str, int] = field(default_factory=dict)

    def cobertura(self, hoja: str | None = None, clase_: str | None = None) -> float | None:
        c = (self.por_hoja.get(hoja, Counter()) if hoja else
             self.por_clase.get(clase_, Counter()) if clase_ else self.colores)
        n = sum(c.values())
        return c[VERDE] / n if n else None


def resumir(valores_csv: Path, grupo: str, cat: Catalogo,
            ok_por_valor: dict[tuple[str, str], bool] | None = None) -> Diagnostico:
    d = Diagnostico()
    with open(valores_csv, newline="", encoding="utf-8-sig") as fh:
        filas = [f for f in csv.DictReader(fh) if f.get("grupo") == grupo]
    for f in filas:
        color = f.get("semaforo_valor") or SIN_EXTRACCION
        hoja = f.get("hoja", "")
        cl = clase(f["campo_key"], hoja, cat)
        d.total += 1
        d.colores[color] += 1
        d.por_hoja.setdefault(hoja, Counter())[color] += 1
        d.por_clase.setdefault(cl, Counter())[color] += 1
        if color == VERDE and cl in ("numero", "tarifa"):
            d.verdes_numericos[f["campo_key"]] = d.verdes_numericos.get(f["campo_key"], 0) + 1
        if color != AMARILLO:
            continue
        motivos = _motivos(f)
        d.motivo_cualquiera.update(motivos)
        if len(motivos) == 1:
            (m,) = motivos
            d.motivo_unico[m] = d.motivo_unico.get(m, 0) + 1
            ok = (ok_por_valor or {}).get((f["sha256"], f["campo_key"]))
            if ok is not None:
                c = d.motivo_unico_ok.setdefault(m, [0, 0])
                c[0] += ok
                c[1] += 1
    return d


def _pct(k: int, n: int) -> str:
    return "—" if not n else f"{100 * k / n:.1f} %"


def informe(diags: dict[str, Diagnostico]) -> str:
    L = ["# Diagnóstico de amarillos (paso 0 del Hito 2)", ""]
    for grupo, d in diags.items():
        L += [f"## {grupo}", "",
              f"{d.total} valores; verde {d.colores[VERDE]}, amarillo {d.colores[AMARILLO]}, "
              f"sin extracción {d.colores[SIN_EXTRACCION]}. "
              f"Cobertura verde: **{_pct(d.colores[VERDE], d.total)}**.", "",
              "| Clase de campo | Valores | Verde | Amarillo | Sin extracción | Cobertura |",
              "|---|---|---|---|---|---|"]
        for cl in CLASES:
            c = d.por_clase.get(cl)
            if c:
                n = sum(c.values())
                L.append(f"| {cl} | {n} | {c[VERDE]} | {c[AMARILLO]} | {c[SIN_EXTRACCION]} | "
                         f"{_pct(c[VERDE], n)} |")
        L += ["", "| Hoja | Valores | Cobertura |", "|---|---|---|"]
        for h, c in sorted(d.por_hoja.items()):
            L.append(f"| {h} | {sum(c.values())} | {_pct(c[VERDE], sum(c.values()))} |")
        con_oro = bool(d.motivo_unico_ok)
        L += ["", "| Motivo de amarillo | Único | En cualquier posición |"
              + (" Correctos (único, con oro) |" if con_oro else ""),
              "|---|---|---|" + ("---|" if con_oro else "")]
        for m, k in sorted(d.motivo_cualquiera.items(), key=lambda x: (-d.motivo_unico.get(x[0], 0), -x[1])):
            fila = f"| `{m}` | {d.motivo_unico.get(m, 0)} | {k} |"
            if con_oro:
                ok, n = d.motivo_unico_ok.get(m, [0, 0])
                fila += f" {_pct(ok, n)} ({ok}/{n}) |"
            L.append(fila)
        L += ["", f"Verdes numéricos: {sum(d.verdes_numericos.values())}"
              + (" (por campo: " + ", ".join(f"`{k.rsplit('.', 1)[-1]}` {v}" for k, v in
                                             sorted(d.verdes_numericos.items(),
                                                    key=lambda x: -x[1])) + ")"
                 if d.verdes_numericos else "") + ".", ""]
    return "\n".join(L)
