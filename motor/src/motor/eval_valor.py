"""Evaluación del semáforo por valor contra el oro corregido.

Reusa `evaluacion.evaluar` (mismas referencias, exclusiones y overlay del oro) y cambia solo la
unidad del color: el de cada valor (`semaforo_valor`), no el del bloque.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path

from motor import evaluacion
from motor.catalogo import Catalogo
from motor.oro_correcciones import Correccion, PaginasDe
from motor.verde_verificado import AMARILLO, SIN_EXTRACCION, VERDE

COLORES_VALOR = (VERDE, AMARILLO, SIN_EXTRACCION)


@dataclass
class Cuenta:
    ok: int = 0
    n: int = 0

    @property
    def tasa(self) -> float | None:
        return self.ok / self.n if self.n else None


@dataclass
class ResultadoValor:
    # (color, hoja | None) -> aciertos / evaluados
    por_color: dict[tuple[str, str | None], Cuenta] = field(default_factory=dict)
    # hoja | None -> evaluados en total (denominador de la cobertura)
    total: dict[str | None, int] = field(default_factory=dict)
    verdes_errados: list[dict] = field(default_factory=list)
    # (color, clase del valor: si | no | numero | otro) -> aciertos / evaluados
    por_clase: dict[tuple[str, str], Cuenta] = field(default_factory=dict)
    # motivo (primera parte, sin el detalle tras ":") -> valores amarillos con ese motivo
    motivos_amarillo: dict[str, Cuenta] = field(default_factory=dict)
    # (sha256, campo) -> el valor del modelo coincide con el oro corregido
    ok_por_valor: dict[tuple[str, str], bool] = field(default_factory=dict)

    def cobertura(self, hoja: str | None = None) -> float | None:
        n = self.total.get(hoja, 0)
        return self.por_color.get((VERDE, hoja), Cuenta()).n / n if n else None


def evaluar_valores(valores_csv: Path, set_csv: Path, grupo: str, cat: Catalogo,
                    correcciones: list[Correccion] | None = None,
                    paginas_de: PaginasDe | None = None) -> ResultadoValor:
    registro: list[dict] = []
    evaluacion.evaluar(valores_csv, set_csv, grupo, cat, correcciones, paginas_de,
                       registro=registro)
    with open(valores_csv, newline="", encoding="utf-8-sig") as fh:
        filas = {(f["sha256"], f["campo_key"]): f for f in csv.DictReader(fh)
                 if f.get("grupo") == grupo}
    res = ResultadoValor()
    for r in registro:
        f = filas.get((r["sha256"], r["campo"]), {})
        res.ok_por_valor[(r["sha256"], r["campo"])] = bool(r["ok"])
        color = f.get("semaforo_valor") or SIN_EXTRACCION
        for hoja in (None, r["hoja"]):
            c = res.por_color.setdefault((color, hoja), Cuenta())
            c.n += 1
            c.ok += bool(r["ok"])
            res.total[hoja] = res.total.get(hoja, 0) + 1
        clase = (r["modelo"] if r["modelo"] in ("si", "no")
                 else "numero" if r["tipo"] == "numero" else "otro")
        c = res.por_clase.setdefault((color, clase), Cuenta())
        c.n += 1
        c.ok += bool(r["ok"])
        if color == AMARILLO:
            for m in {m.split(":")[0] for m in (f.get("motivo_valor") or "").split(";") if m}:
                c = res.motivos_amarillo.setdefault(m, Cuenta())
                c.n += 1
                c.ok += bool(r["ok"])
        if color == VERDE and not r["ok"]:
            res.verdes_errados.append({
                "sha256": r["sha256"], "hoja": r["hoja"], "campo": r["campo"],
                "valor": r["modelo"], "oro": r["oro"], "fuente_cita": f.get("fuente_cita", ""),
                "pagina": f.get("pagina_valor_encontrada", ""), "cita": f.get("cita_valor", "")})
    return res


def escribir_verdes_errados(res: ResultadoValor, destino: Path) -> None:
    cols = ["sha256", "hoja", "campo", "valor", "oro", "fuente_cita", "pagina", "cita"]
    destino.parent.mkdir(parents=True, exist_ok=True)
    with open(destino, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows(res.verdes_errados)


def _pct(c: Cuenta) -> str:
    return "—" if c.tasa is None else f"{100 * c.tasa:.1f} % ({c.ok}/{c.n})"


def resumen_texto(res: ResultadoValor) -> str:
    hojas = sorted(h for h in res.total if h is not None)
    L = ["| Hoja | Precisión verde | Precisión amarillo | Sin extracción | Cobertura verde |",
         "|---|---|---|---|---|"]
    for h in [None, *hojas]:
        g = lambda col: res.por_color.get((col, h), Cuenta())  # noqa: E731
        cob = res.cobertura(h)
        L.append(f"| {h or 'Total'} | {_pct(g(VERDE))} | {_pct(g(AMARILLO))} | "
                 f"{_pct(g(SIN_EXTRACCION))} | "
                 f"{'—' if cob is None else f'{100 * cob:.1f} %'} "
                 f"({g(VERDE).n}/{res.total.get(h, 0)}) |")
    return "\n".join(L)
