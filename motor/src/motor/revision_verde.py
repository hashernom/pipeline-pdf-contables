"""Revisión ciega de valores verdes (holdout sin oro) y precisión del verde con su intervalo.

`armar` toma al azar (semilla fija) N valores verdes de un CSV de valores (`valores_<grupo>_*.csv`)
y escribe una lista para el revisor que NO trae el valor del modelo, su cita ni su folio: solo
el documento, el campo y su criterio. El revisor decide el valor correcto mirando el PDF
(`scripts/revisar_item.py <item> --grupo <grupo>`). El valor del modelo y su cita quedan en una
clave aparte, en `datos/extraccion` (fuera del repo).

`medir` cruza las decisiones con la clave: precisión del verde, intervalo de Wilson al 95 %, la
regla de 3 (con 0 errores en n, el error es menor que 3/n con 95 %) y la lista de errores.
"""
from __future__ import annotations

import csv
import math
import random
from dataclasses import dataclass, field
from pathlib import Path

from motor import config
from motor.catalogo import Catalogo
from motor.verde_verificado import VERDE

COLUMNAS_LISTA = ["item_id", "sha256", "doc", "hoja", "bloque", "campo", "tipo",
                  "valores_permitidos", "criterio", "valor_correcto", "decision", "pagina",
                  "evidencia", "revisor_nota"]
COLUMNAS_CLAVE = ["item_id", "sha256", "hoja", "bloque", "campo", "tipo", "valor_modelo",
                  "cita", "pagina"]
DECISIONES = ("valor", "duda")
SEMILLA_VERDES = 20261202
PREFIJO = "N"
Z95 = 1.959963984540054


def ruta_lista(grupo: str, directorio: Path | None = None) -> Path:
    return Path(directorio or config.RAIZ / "motor/catalogo") / f"revision_{grupo}_verdes.csv"


def ruta_clave(grupo: str) -> Path:
    return config.EXTRACCION / f"revision_{grupo}_verdes_clave.csv"


def _leer(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def _escribir(path: Path, columnas: list[str], filas: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=columnas, extrasaction="ignore")
        w.writeheader()
        w.writerows(filas)


def armar(valores_csv: Path, grupo: str, n: int, cat: Catalogo, lista: Path, clave: Path,
          docs: dict[str, str] | None = None, semilla: int = SEMILLA_VERDES) -> int:
    """Escribe la lista ciega y la clave; devuelve cuántos ítems salieron."""
    campos = {c.key: c for b in cat.bloques for c in b.campos}
    presencias = {b.presencia_key: b for b in cat.bloques if b.presencia_key}
    verdes = sorted((f for f in _leer(valores_csv)
                     if f.get("grupo") == grupo and f.get("semaforo_valor") == VERDE),
                    key=lambda f: (f["sha256"], f["campo_key"]))
    elegidos = random.Random(semilla).sample(verdes, min(n, len(verdes)))
    filas_lista, filas_clave = [], []
    for i, f in enumerate(elegidos, 1):
        item = f"{PREFIJO}{i:03d}"
        c = campos.get(f["campo_key"])
        b = presencias.get(f["campo_key"])
        tipo = c.tipo if c else "si_no"
        criterio = c.criterio if c else (b.criterio_presencia if b else "")
        permitidos = (c.valores_permitidos if c and c.valores_permitidos
                      else ["si", "no", "no_aplica"] if tipo == "si_no" else [])
        filas_lista.append({
            "item_id": item, "sha256": f["sha256"], "doc": (docs or {}).get(f["sha256"], ""),
            "hoja": f.get("hoja", ""), "bloque": f["bloque_key"], "campo": f["campo_key"],
            "tipo": tipo, "valores_permitidos": ", ".join(permitidos), "criterio": criterio})
        filas_clave.append({
            "item_id": item, "sha256": f["sha256"], "hoja": f.get("hoja", ""),
            "bloque": f["bloque_key"], "campo": f["campo_key"], "tipo": tipo,
            "valor_modelo": f.get("valor", ""), "cita": f.get("cita_valor", ""),
            "pagina": f.get("pagina_valor_encontrada", "")})
    _escribir(lista, COLUMNAS_LISTA, filas_lista)
    _escribir(clave, COLUMNAS_CLAVE, filas_clave)
    return len(filas_lista)


def wilson(k: int, n: int, z: float = Z95) -> tuple[float, float]:
    """Intervalo de Wilson para una proporción k/n."""
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    den = 1 + z * z / n
    centro = (p + z * z / (2 * n)) / den
    medio = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, centro - medio), min(1.0, centro + medio))


@dataclass
class Medicion:
    n: int = 0  # ítems decididos (sin dudas)
    aciertos: int = 0
    dudas: int = 0
    pendientes: list[str] = field(default_factory=list)
    errores: list[dict] = field(default_factory=list)
    invalidos: list[str] = field(default_factory=list)

    @property
    def precision(self) -> float | None:
        return self.aciertos / self.n if self.n else None

    @property
    def wilson(self) -> tuple[float, float]:
        return wilson(self.aciertos, self.n)

    @property
    def regla_de_3(self) -> float | None:
        """Cota inferior de la precisión (95 %) cuando no hubo errores: 1 - 3/n."""
        return 1 - 3 / self.n if self.n and not self.errores else None

    @property
    def pesimista(self) -> tuple[int, int]:
        """Aciertos / total contando las dudas como errores."""
        return self.aciertos, self.n + self.dudas


def _decisiones(archivos: list[Path]) -> dict[str, dict]:
    salida: dict[str, dict] = {}
    for p in archivos:
        for f in _leer(p):
            if (f.get("decision") or "").strip() or (f.get("valor_correcto") or "").strip():
                salida[f["item_id"]] = f
    return salida


def medir(archivos: list[Path], clave: Path) -> Medicion:
    from motor.evaluacion import _igual

    dec = _decisiones(archivos)
    m = Medicion()
    for k in _leer(clave):
        d = dec.get(k["item_id"])
        if d is None:
            m.pendientes.append(k["item_id"])
            continue
        decision = (d.get("decision") or "valor").strip()
        if decision == "duda":
            m.dudas += 1
            continue
        correcto = (d.get("valor_correcto") or "").strip()
        if decision not in DECISIONES or not correcto:
            m.invalidos.append(k["item_id"])
            continue
        m.n += 1
        if _igual(k["tipo"], correcto, k["valor_modelo"]):
            m.aciertos += 1
        else:
            m.errores.append({**k, "valor_correcto": correcto,
                              "revisor_nota": d.get("revisor_nota", "")})
    return m


def informe(m: Medicion) -> str:
    L = []
    if m.n:
        lo, hi = m.wilson
        L.append(f"Precisión del verde: {100 * m.precision:.1f} % ({m.aciertos}/{m.n}); "
                 f"Wilson 95 %: {100 * lo:.1f}–{100 * hi:.1f} %")
        if m.regla_de_3 is not None:
            L.append(f"Regla de 3 (0 errores en {m.n}): precisión ≥ {100 * m.regla_de_3:.1f} % "
                     "con 95 % de confianza")
        k, n = m.pesimista
        L.append(f"Contando las {m.dudas} dudas como errores: {100 * k / n:.1f} % ({k}/{n})")
    else:
        L.append("Ningún ítem decidido.")
    if m.pendientes:
        L.append(f"Pendientes: {len(m.pendientes)} ({', '.join(m.pendientes[:10])}"
                 f"{'…' if len(m.pendientes) > 10 else ''})")
    if m.invalidos:
        L.append(f"Decisiones inválidas (falta valor_correcto o decision desconocida): "
                 f"{', '.join(m.invalidos)}")
    if m.errores:
        L.append("Errores:")
        for e in m.errores:
            L.append(f"  {e['item_id']} {e['sha256'][:8]} {e['campo']}: modelo "
                     f"{e['valor_modelo']!r}, correcto {e['valor_correcto']!r}, folio "
                     f"{e['pagina']}, cita {e['cita'][:120]!r}")
    return "\n".join(L)
