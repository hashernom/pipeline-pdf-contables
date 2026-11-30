"""Rojos (bloques NO_ENCONTRADO) clasificados por causa y consolidados por acuerdo.

Solo es reporte: no toca la extracción. Un rojo puede ser un fallo del motor o puede ser
correcto o inevitable (el documento no se pudo leer, el archivo es una modificación o una parte
de un acuerdo partido que trae el elemento en otra parte). La validación manual del 29 nov 2026
(docs/informes/validacion-elementos-no-sujetas.md, parte C) mostró que la mayoría de los rojos
son de este tipo.
"""
from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from pathlib import Path

# Un documento tiene texto útil si al menos esta fracción de sus páginas es digital o tiene capa
# OCR. En el corpus no hay casos entre 0,16 (una modificación de 19 páginas) y 0,29; el umbral
# separa los PDF escaneados (0 a 5 % de las páginas con texto) del resto.
UMBRAL_TEXTO_UTIL = 0.25
CAUSAS = ("sin_texto_util", "modificacion", "parte_de_acuerdo_partido", "documento_normal")
ETIQUETAS = {
    "sin_texto_util": "Documento sin texto útil",
    "modificacion": "Archivo de modificación",
    "parte_de_acuerdo_partido": "Parte de un acuerdo partido",
    "documento_normal": "Documento normal",
}
_PARTE = re.compile(r"_Parte\d+\.pdf$", re.IGNORECASE)
COLUMNAS_CSV = ["sha256", "archivo", "acuerdo", "hoja", "bloque_key", "causa",
                "encontrado_en_otra_parte", "rojo_consolidado", "causa_consolidada"]


@dataclass(frozen=True)
class Documento:
    sha256: str
    archivo: str
    acuerdo: tuple[str, str, str, bool]  # (dane, número, año, es_modificacion)
    paginas: int
    con_texto: int  # páginas digitales o con capa OCR
    es_modificacion: bool
    es_parte: bool = False  # parte de un acuerdo partido (se fija al agrupar)

    @property
    def sin_texto_util(self) -> bool:
        return self.paginas <= 0 or self.con_texto / self.paginas < UMBRAL_TEXTO_UTIL

    @property
    def causa(self) -> str:
        if self.sin_texto_util:
            return "sin_texto_util"
        if self.es_modificacion:
            return "modificacion"
        return "parte_de_acuerdo_partido" if self.es_parte else "documento_normal"


def _leer(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def cargar_documentos(corpus_csv: Path) -> dict[str, Documento]:
    """Documentos del corpus; `es_parte` es verdadero en todos los archivos (incluido el primero,
    sin sufijo) de un acuerdo que tiene al menos un archivo `_ParteN`."""
    por_acuerdo: dict[tuple, list[dict]] = {}
    for r in _leer(corpus_csv):
        mod = (r.get("es_modificacion") or "").strip().lower() == "true"
        por_acuerdo.setdefault((r["dane"], r["numero"], r["anio"], mod), []).append(r)
    docs: dict[str, Documento] = {}
    for clave, miembros in por_acuerdo.items():
        partido = len(miembros) > 1 and any(
            _PARTE.search(m.get("archivo_estandar") or m["archivo_corpus"]) for m in miembros)
        for r in miembros:
            docs[r["sha256"]] = Documento(
                sha256=r["sha256"], archivo=r.get("archivo_estandar") or r["archivo_corpus"],
                acuerdo=clave, paginas=int(r.get("paginas") or 0),
                con_texto=int(r.get("digital") or 0) + int(r.get("capa_ocr") or 0),
                es_modificacion=clave[3], es_parte=partido and not clave[3])
    return docs


@dataclass
class ReporteRojos:
    filas: list[dict] = field(default_factory=list)  # un rojo por archivo y bloque
    bloques_total: int = 0
    bloques_rojos: int = 0
    # archivo-bloque rojos por causa y por hoja
    por_causa: dict[str, int] = field(default_factory=dict)
    por_causa_hoja: dict[tuple[str, str], int] = field(default_factory=dict)
    # rojos de un archivo que SÍ aparecen en otra parte del mismo acuerdo
    recuperados: int = 0
    # unidades acuerdo-bloque tras consolidar
    unidades_total: int = 0
    unidades_rojas: int = 0
    por_causa_consolidada: dict[str, int] = field(default_factory=dict)
    documentos: int = 0
    acuerdos: int = 0
    acuerdos_partidos: int = 0


def _causa_consolidada(causas: list[str]) -> str:
    """Causa de un acuerdo rojo en todas sus partes: sin texto útil solo si ninguna parte pudo
    leerse; si no, la de la parte que sí se leyó (modificación, parte o normal)."""
    legibles = [c for c in causas if c != "sin_texto_util"]
    if not legibles:
        return "sin_texto_util"
    return next(c for c in CAUSAS[1:] if c in legibles)


def clasificar(extracciones_csv: Path, corpus_csv: Path) -> ReporteRojos:
    docs = cargar_documentos(corpus_csv)
    estado: dict[tuple[str, str, str], bool] = {}  # (sha, hoja, bloque) -> encontrado
    for f in _leer(extracciones_csv):
        estado[(f["sha256"], f["hoja"], f["bloque_key"])] = f["estado"] == "ENCONTRADO"
    shas = {s for s, _, _ in estado}
    unidades: dict[tuple, list[tuple[str, bool]]] = {}
    for (sha, hoja, bloque), ok in sorted(estado.items()):
        unidades.setdefault((docs[sha].acuerdo, hoja, bloque), []).append((sha, ok))
    rep = ReporteRojos(documentos=len(shas), bloques_total=len(estado))
    rep.acuerdos = len({docs[s].acuerdo for s in shas})
    rep.acuerdos_partidos = len({docs[s].acuerdo for s in shas if docs[s].es_parte})
    for (acuerdo, hoja, bloque), miembros in sorted(unidades.items()):
        hay_en_alguna = any(ok for _, ok in miembros)
        rep.unidades_total += 1
        causa_cons = ""
        if not hay_en_alguna:
            rep.unidades_rojas += 1
            causa_cons = _causa_consolidada([docs[s].causa for s, _ in miembros])
            rep.por_causa_consolidada[causa_cons] = rep.por_causa_consolidada.get(causa_cons, 0) + 1
        for sha, ok in miembros:
            if ok:
                continue
            d = docs[sha]
            rep.bloques_rojos += 1
            rep.por_causa[d.causa] = rep.por_causa.get(d.causa, 0) + 1
            rep.por_causa_hoja[(hoja, d.causa)] = rep.por_causa_hoja.get((hoja, d.causa), 0) + 1
            rep.recuperados += hay_en_alguna
            rep.filas.append({
                "sha256": sha, "archivo": d.archivo, "acuerdo": "-".join(acuerdo[:3]),
                "hoja": hoja, "bloque_key": bloque, "causa": d.causa,
                "encontrado_en_otra_parte": int(hay_en_alguna),
                "rojo_consolidado": int(not hay_en_alguna), "causa_consolidada": causa_cons})
    rep.filas.sort(key=lambda r: (r["archivo"], r["hoja"], r["bloque_key"]))
    return rep


def escribir_csv(rep: ReporteRojos, destino: Path) -> Path:
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    with open(destino, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNAS_CSV)
        w.writeheader()
        w.writerows(rep.filas)
    return destino


def _pct(a: int, b: int) -> str:
    return f"{a / b * 100:.1f} %" if b else "n/d"


def lineas_informe(rep: ReporteRojos, nombre: str) -> list[str]:
    """Sección del informe en Markdown (determinista)."""
    L = [f"## Rojos de la corrida {nombre}, por causa", "",
         f"Bloques `NO_ENCONTRADO`: {rep.bloques_rojos} de {rep.bloques_total} bloques de "
         f"{rep.documentos} archivos ({_pct(rep.bloques_rojos, rep.bloques_total)}). Un rojo no "
         "siempre es un fallo del motor: se separan los de documentos sin texto útil (menos del "
         f"{UMBRAL_TEXTO_UTIL * 100:.0f} % de las páginas es digital o tiene capa OCR), los de "
         "archivos de modificación o partes de un acuerdo partido, y los de documentos normales. "
         "Solo los últimos son candidatos a mejora del motor.", "",
         "| Causa | Rojos (archivo-bloque) | % de los rojos |", "|---|---|---|"]
    for c in CAUSAS:
        n = rep.por_causa.get(c, 0)
        L.append(f"| {ETIQUETAS[c]} | {n} | {_pct(n, rep.bloques_rojos)} |")
    hojas = sorted({h for h, _ in rep.por_causa_hoja})
    L += ["", "Por hoja:", "", "| Hoja | " + " | ".join(ETIQUETAS[c] for c in CAUSAS) + " |",
          "|---|" + "---|" * len(CAUSAS)]
    for h in hojas:
        L.append(f"| {h} | " + " | ".join(str(rep.por_causa_hoja.get((h, c), 0)) for c in CAUSAS) + " |")
    L += ["", "### Consolidado por acuerdo", "",
          f"De {rep.acuerdos} acuerdos, {rep.acuerdos_partidos} "
          f"{'viene partido' if rep.acuerdos_partidos == 1 else 'vienen partidos'} en varios "
          "archivos (`_ParteN`). Un bloque se da por encontrado si aparece en al menos una de las "
          f"partes: {rep.recuperados} rojos de archivo se recuperan así. Tras consolidar quedan "
          f"{rep.unidades_rojas} rojos de {rep.unidades_total} bloques por acuerdo "
          f"({_pct(rep.unidades_rojas, rep.unidades_total)}).", "",
          "| Causa (acuerdo-bloque) | Rojos | % de los rojos |", "|---|---|---|"]
    for c in CAUSAS:
        n = rep.por_causa_consolidada.get(c, 0)
        L.append(f"| {ETIQUETAS[c]} | {n} | {_pct(n, rep.unidades_rojas)} |")
    L.append("")
    return L
