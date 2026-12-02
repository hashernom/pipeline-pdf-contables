"""Revisión ciega de valores verdes (holdout sin oro) y precisión del verde con su intervalo.

`armar` toma al azar (semilla fija) N valores verdes de un CSV de valores (`valores_<grupo>_*.csv`)
y escribe una lista para el revisor que NO trae el valor del modelo, su cita ni su folio: solo
el documento, el campo y su criterio. El revisor decide el valor correcto mirando el PDF
(`scripts/revisar_item.py <item> --grupo <grupo>`). El valor del modelo y su cita quedan en una
clave aparte, en `datos/extraccion` (fuera del repo).

`armar_delta` es la muestra para medir un cambio de regla: compara el semáforo de la regla
congelada (base) con el de la regla nueva y toma solo los valores que pasaron a verde (o que
siguen verdes con otro valor), hasta N por estrato. El estrato es el motivo por el que la base
los dejaba en amarillo: así una clase nueva y chica entra en la muestra con el mismo peso que una
grande. El estrato va solo en la clave, porque el motivo sugiere el valor.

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
                  "cita", "pagina", "estrato"]
DECISIONES = ("valor", "duda")
SEMILLA_VERDES = 20261202
PREFIJO = "N"
PREFIJO_DELTA = "D"
VALOR_CAMBIADO = "valor_cambiado"
SIN_BASE = "sin_base"
Z95 = 1.959963984540054


def ruta_lista(grupo: str, directorio: Path | None = None, delta: bool = False) -> Path:
    nombre = f"revision_{grupo}_{'delta' if delta else 'verdes'}.csv"
    return Path(directorio or config.RAIZ / "motor/catalogo") / nombre


def ruta_clave(grupo: str, delta: bool = False) -> Path:
    return config.EXTRACCION / f"revision_{grupo}_{'delta' if delta else 'verdes'}_clave.csv"


def _leer(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def _escribir(path: Path, columnas: list[str], filas: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=columnas, extrasaction="ignore")
        w.writeheader()
        w.writerows(filas)


def _escribir_items(elegidos: list[dict], cat: Catalogo, lista: Path, clave: Path,
                    docs: dict[str, str] | None, prefijo: str) -> int:
    campos = {c.key: c for b in cat.bloques for c in b.campos}
    presencias = {b.presencia_key: b for b in cat.bloques if b.presencia_key}
    filas_lista, filas_clave = [], []
    for i, f in enumerate(elegidos, 1):
        item = f"{prefijo}{i:03d}"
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
            "pagina": f.get("pagina_valor_encontrada", ""), "estrato": f.get("estrato", "")})
    _escribir(lista, COLUMNAS_LISTA, filas_lista)
    _escribir(clave, COLUMNAS_CLAVE, filas_clave)
    return len(filas_lista)


def _verdes(valores_csv: Path, grupo: str) -> list[dict]:
    return sorted((f for f in _leer(valores_csv)
                   if f.get("grupo") == grupo and f.get("semaforo_valor") == VERDE),
                  key=lambda f: (f["sha256"], f["campo_key"]))


def armar(valores_csv: Path, grupo: str, n: int, cat: Catalogo, lista: Path, clave: Path,
          docs: dict[str, str] | None = None, semilla: int = SEMILLA_VERDES) -> int:
    """Escribe la lista ciega y la clave; devuelve cuántos ítems salieron."""
    verdes = _verdes(valores_csv, grupo)
    elegidos = random.Random(semilla).sample(verdes, min(n, len(verdes)))
    return _escribir_items(elegidos, cat, lista, clave, docs, PREFIJO)


def _estrato(base: dict | None) -> str:
    if base is None:
        return SIN_BASE
    motivos = sorted({m.split(":")[0] for m in (base.get("motivo_valor") or "").split(";") if m})
    return "+".join(motivos) or (base.get("semaforo_valor") or SIN_BASE)


def delta(base_csv: Path, nuevo_csv: Path, grupo: str) -> list[dict]:
    """Valores verdes con la regla nueva que no lo eran con la base, o que siguen verdes con
    otro valor. Cada fila lleva `estrato`: el motivo de amarillo de la base (sin el detalle tras
    ":"), `valor_cambiado` o `sin_base`."""
    base = {(f["sha256"], f["campo_key"]): f for f in _leer(base_csv) if f.get("grupo") == grupo}
    salida = []
    for f in _verdes(nuevo_csv, grupo):
        b = base.get((f["sha256"], f["campo_key"]))
        if b is not None and b.get("semaforo_valor") == VERDE:
            if (b.get("valor") or "") == (f.get("valor") or ""):
                continue
            estrato = VALOR_CAMBIADO
        else:
            estrato = _estrato(b)
        salida.append({**f, "estrato": estrato})
    return salida


def armar_delta(base_csv: Path, nuevo_csv: Path, grupo: str, n_por_estrato: int, cat: Catalogo,
                lista: Path, clave: Path, docs: dict[str, str] | None = None,
                semilla: int = SEMILLA_VERDES) -> int:
    """Lista ciega del delta: hasta `n_por_estrato` valores al azar de cada estrato (los
    estratos chicos entran enteros), en un orden al azar que no agrupa por estrato."""
    rng = random.Random(semilla)
    por_estrato: dict[str, list[dict]] = {}
    for f in delta(base_csv, nuevo_csv, grupo):
        por_estrato.setdefault(f["estrato"], []).append(f)
    elegidos = []
    for e in sorted(por_estrato):
        filas = por_estrato[e]
        elegidos += rng.sample(filas, min(n_por_estrato, len(filas)))
    rng.shuffle(elegidos)
    return _escribir_items(elegidos, cat, lista, clave, docs, PREFIJO_DELTA)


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
    # con dos revisores: ítems en que no coinciden (se adjudican aparte) y acuerdo entre ellos
    desacuerdos: list[dict] = field(default_factory=list)
    acuerdo: tuple[int, int] | None = None
    # estrato -> [aciertos, decididos]
    por_estrato: dict[str, list[int]] = field(default_factory=dict)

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


def _lectura(d: dict) -> tuple[str, str]:
    """("duda", "") | ("valor", valor_correcto) | ("invalido", "")."""
    decision = (d.get("decision") or "valor").strip()
    if decision == "duda":
        return "duda", ""
    correcto = (d.get("valor_correcto") or "").strip()
    if decision not in DECISIONES or not correcto:
        return "invalido", ""
    return "valor", correcto


def _contar(m: Medicion, k: dict, correcto: str, nota: str = "") -> None:
    from motor.evaluacion import _igual

    m.n += 1
    estrato = m.por_estrato.setdefault(k.get("estrato") or "", [0, 0])
    estrato[1] += 1
    if _igual(k["tipo"], correcto, k["valor_modelo"]):
        m.aciertos += 1
        estrato[0] += 1
    else:
        m.errores.append({**k, "valor_correcto": correcto, "revisor_nota": nota})


def medir(archivos: list[Path], clave: Path) -> Medicion:
    dec = _decisiones(archivos)
    m = Medicion()
    for k in _leer(clave):
        d = dec.get(k["item_id"])
        if d is None:
            m.pendientes.append(k["item_id"])
            continue
        tipo, correcto = _lectura(d)
        if tipo == "duda":
            m.dudas += 1
        elif tipo == "invalido":
            m.invalidos.append(k["item_id"])
        else:
            _contar(m, k, correcto, d.get("revisor_nota", ""))
    return m


def medir_doble(archivos_a: list[Path], archivos_b: list[Path], clave: Path,
                adjudicacion: list[Path] | None = None) -> Medicion:
    """Dos revisores independientes sobre la misma lista. Un ítem cuenta solo si los dos dan
    el mismo valor (o si se adjudicó): ese valor se compara con el del modelo. Si discrepan, o
    uno duda y el otro no, el ítem va a `desacuerdos` y no cuenta hasta adjudicarlo."""
    from motor.evaluacion import _igual

    da, db = _decisiones(archivos_a), _decisiones(archivos_b)
    adj = _decisiones(adjudicacion or [])
    m = Medicion()
    iguales = ambos = 0
    for k in _leer(clave):
        item = k["item_id"]
        if item in adj:
            tipo, correcto = _lectura(adj[item])
            if tipo == "duda":
                m.dudas += 1
            elif tipo == "invalido":
                m.invalidos.append(item)
            else:
                _contar(m, k, correcto, adj[item].get("revisor_nota", ""))
            continue
        if item not in da or item not in db:
            m.pendientes.append(item)
            continue
        (ta, va), (tb, vb) = _lectura(da[item]), _lectura(db[item])
        if "invalido" in (ta, tb):
            m.invalidos.append(item)
        elif ta == tb == "duda":
            m.dudas += 1
        elif ta == tb == "valor" and _igual(k["tipo"], va, vb):
            ambos += 1
            iguales += 1
            _contar(m, k, va)
        else:
            ambos += ta == tb == "valor"
            m.desacuerdos.append({"item_id": item, "campo": k["campo"], "a": va or "duda",
                                  "b": vb or "duda"})
    m.acuerdo = (iguales, ambos)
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
    if m.acuerdo is not None:
        iguales, ambos = m.acuerdo
        if ambos:
            L.append(f"Acuerdo entre revisores: {100 * iguales / ambos:.1f} % ({iguales}/{ambos})")
    if m.desacuerdos:
        L.append(f"Desacuerdos sin adjudicar: {len(m.desacuerdos)}. Medición incompleta: "
                 "adjudícalos (--adjudicacion) antes de dar la cifra por buena.")
        for d in m.desacuerdos:
            L.append(f"  {d['item_id']} {d['campo']}: A {d['a']!r}, B {d['b']!r}")
    if len(m.por_estrato) > 1 or any(m.por_estrato):
        L.append("Por estrato:")
        for e, (k, n) in sorted(m.por_estrato.items()):
            lo, _ = wilson(k, n)
            L.append(f"  {e or '(sin estrato)'}: {k}/{n}; Wilson 95 % ≥ {100 * lo:.1f} %")
    if m.errores:
        L.append("Errores:")
        for e in m.errores:
            L.append(f"  {e['item_id']} {e['sha256'][:8]} {e['campo']}: modelo "
                     f"{e['valor_modelo']!r}, correcto {e['valor_correcto']!r}, folio "
                     f"{e['pagina']}, cita {e['cita'][:120]!r}")
    return "\n".join(L)
