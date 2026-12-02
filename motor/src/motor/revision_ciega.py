"""Revisión ciega del oro del grupo de prueba: lista sin respuestas del modelo y fusión.

`armar` construye la lista como la del grupo de ajuste (`revision_oro.armar_lista`: todos los
desacuerdos y una muestra pareada de acuerdos, barajados) y escribe, por hoja, un CSV que NO trae
el valor del modelo, su cita, el semáforo ni si el ítem es acuerdo o desacuerdo. Esa etiqueta
queda en una clave privada (`datos/extraccion/revision_prueba_clave.csv`, fuera del repo) que
solo `fusionar` lee, después de que el revisor decidió todo.

`fusionar` valida los CSV llenados (reglas de criterios-oro.md, oro original, evidencia literal
verificada en su folio) y agrega las correcciones a `oro_correcciones.csv` y el registro de la
revisión a `oro_revision_<grupo>.csv`, con la etiqueta acuerdo/desacuerdo tomada de la clave.
"""

import csv
import re
import unicodedata
from pathlib import Path

from motor import config, evaluacion, localizar
from motor.catalogo import Campo, Catalogo
from motor.muestras import Referencia, referencias
from motor.normalizar import texto_busqueda
from motor.oro_correcciones import (COLUMNAS, Correccion, CorreccionInvalida, PaginasDe,
                                    cargar, validar, verificar_evidencia)
from motor.revision_oro import SEMILLA_REVISION, armar_lista

VACIAS = ["decision", "oro_corregido", "regla", "pagina", "evidencia", "revisor_nota"]
COLUMNAS_CIEGO = ["item_id", "sha256", "doc", "hoja", "bloque", "campo", "tipo", "oro_original",
                  "criterio", "oro_cita", "oro_pagina"] + VACIAS
COLUMNAS_CLAVE = ["item_id", "sha256", "hoja", "bloque", "campo", "tipo_item"]
COLUMNAS_LOG = ["id", "doc", "sha256", "hoja", "bloque", "campo", "oro_original", "tipo_item",
                "decision", "oro_corregido", "regla", "nota"]
DECISIONES = ("sin_cambio", "corregir", "duda")
GRUPO_REVISION = "prueba"


def slug_hoja(hoja: str) -> str:
    s = unicodedata.normalize("NFKD", hoja).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")


def ruta_hoja(directorio: Path, hoja: str, grupo: str = GRUPO_REVISION) -> Path:
    return Path(directorio) / f"revision_{grupo}_{slug_hoja(hoja)}.csv"


def ruta_clave(grupo: str = GRUPO_REVISION) -> Path:
    return config.EXTRACCION / f"revision_{grupo}_clave.csv"


def _leer(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def _escribir(path: Path, columnas: list[str], filas: list[dict]) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=columnas, restval="")
        w.writeheader()
        w.writerows(filas)


def nombres_documentos(set_csv: Path, corpus_csv: Path | None = None) -> dict[str, str]:
    """sha256 -> "<dane> <número>/<año> <municipio>" (como en los registros de revisión)."""
    muni = {}
    for r in _leer(set_csv):
        muni.setdefault(r["sha256"], (r.get("dane", ""), r.get("municipio", "")))
    corp = {}
    if corpus_csv is not None and Path(corpus_csv).exists():
        corp = {r["sha256"]: r for r in _leer(corpus_csv)}
    salida = {}
    for sha, (dane, nombre) in muni.items():
        c = corp.get(sha)
        num = f" {c['numero']}/{c['anio']}" if c else ""
        salida[sha] = f"{dane}{num} {nombre}".strip()
    return salida


def armar(extracciones_csv: Path, set_csv: Path, grupo: str, cat: Catalogo,
          destino_dir: Path, clave_path: Path, docs: dict[str, str] | None = None,
          semilla: int = SEMILLA_REVISION) -> dict[str, int]:
    """Escribe un CSV ciego por hoja y la clave privada. Devuelve ítems por hoja."""
    registro: list[dict] = []
    evaluacion.evaluar(extracciones_csv, set_csv, grupo, cat, registro=registro)
    refs, _ = referencias(set_csv)
    campos: dict[str, Campo] = {c.key: c for b in cat.bloques for c in b.campos}
    docs = docs if docs is not None else nombres_documentos(set_csv, config.CORPUS / "corpus.csv")
    lista = armar_lista(registro, semilla)
    filas: dict[str, list[dict]] = {}
    clave: list[dict] = []
    for i, it in enumerate(lista, start=1):
        item_id = f"P{i:04d}"
        ref: Referencia = refs[(it["sha256"], it["hoja"], it["campo"])]
        campo = campos.get(it["campo"])
        filas.setdefault(it["hoja"], []).append({
            "item_id": item_id, "sha256": it["sha256"], "doc": docs.get(it["sha256"], ""),
            "hoja": it["hoja"], "bloque": it["bloque"], "campo": it["campo"], "tipo": it["tipo"],
            "oro_original": ref.valor, "criterio": campo.criterio if campo else "",
            "oro_cita": ref.cita, "oro_pagina": ref.pag})
        clave.append({"item_id": item_id, "sha256": it["sha256"], "hoja": it["hoja"],
                      "bloque": it["bloque"], "campo": it["campo"], "tipo_item": it["tipo_item"]})
    for hoja, fs in filas.items():
        _escribir(ruta_hoja(destino_dir, hoja, grupo), COLUMNAS_CIEGO, fs)
    _escribir(clave_path, COLUMNAS_CLAVE, clave)
    return {h: len(fs) for h, fs in sorted(filas.items())}


def fusionar(archivos: list[Path], clave_path: Path, set_csv: Path, correcciones_path: Path,
             log_path: Path, reglas: set[str], paginas_de: PaginasDe | None = None
             ) -> tuple[int, int]:
    """Valida los CSV llenados y los agrega al overlay y al registro. (correcciones, filas).

    Falla con todos los problemas juntos y sin escribir nada si alguna fila no es válida.
    """
    clave = {r["item_id"]: r for r in _leer(clave_path)}
    refs, _ = referencias(set_csv)
    por_celda = {(r.sha256, r.bloque_key, r.campo_key): r for r in refs.values()}
    existentes = ({c.clave_campo for c in cargar(correcciones_path, reglas)}
                  if Path(correcciones_path).exists() else set())
    ya_en_log = ({r["id"] for r in _leer(log_path)} if Path(log_path).exists() else set())
    errores: list[str] = []
    nuevas: list[Correccion] = []
    log: list[dict] = []
    vistos: set[str] = set()
    for archivo in archivos:
        filas = _leer(archivo)
        if filas and list(filas[0]) != COLUMNAS_CIEGO:
            raise CorreccionInvalida(f"{Path(archivo).name}: columnas distintas de las de la lista")
        for n, f in enumerate(filas, start=2):
            donde = f"{Path(archivo).name} fila {n} ({f['item_id']})"
            item = clave.get(f["item_id"])
            if item is None or f["item_id"] in vistos:
                errores.append(f"{donde}: ítem desconocido o repetido")
                continue
            vistos.add(f["item_id"])
            if f["item_id"] in ya_en_log:
                errores.append(f"{donde}: ya está en el registro de revisión")
                continue
            if (f["sha256"], f["hoja"], f["bloque"], f["campo"]) != (
                    item["sha256"], item["hoja"], item["bloque"], item["campo"]):
                errores.append(f"{donde}: no coincide con la clave")
                continue
            decision = (f["decision"] or "").strip()
            if decision not in DECISIONES:
                errores.append(f"{donde}: decisión «{decision}» (use {'|'.join(DECISIONES)})")
                continue
            ref = por_celda.get((f["sha256"], f["bloque"], f["campo"]))
            if ref is None or (ref.valor or "").strip() != f["oro_original"].strip():
                errores.append(f"{donde}: oro_original no coincide con el oro vigente")
                continue
            if decision == "corregir":
                c = Correccion(f["sha256"], f["bloque"], f["campo"], f["oro_original"].strip(),
                               f["oro_corregido"].strip(), f["regla"].strip(),
                               f["pagina"].strip(), f["evidencia"].strip(),
                               f["revisor_nota"].strip())
                try:
                    validar(c, donde, reglas)
                    verificar_evidencia(c, paginas_de)
                    if c.clave_campo in existentes:
                        raise CorreccionInvalida(f"{donde}: la celda ya tiene una corrección")
                except CorreccionInvalida as exc:
                    errores.append(str(exc))
                    continue
                existentes.add(c.clave_campo)
                nuevas.append(c)
            log.append({"id": f["item_id"], "doc": f["doc"], "sha256": f["sha256"],
                        "hoja": f["hoja"], "bloque": f["bloque"], "campo": f["campo"],
                        "oro_original": f["oro_original"], "tipo_item": item["tipo_item"],
                        "decision": "corregido" if decision == "corregir" else decision,
                        "oro_corregido": f["oro_corregido"] if decision == "corregir" else "",
                        "regla": f["regla"] if decision == "corregir" else "",
                        "nota": f["revisor_nota"]})
    if errores:
        resto = f"\n... y {len(errores) - 50} más" if len(errores) > 50 else ""
        raise CorreccionInvalida("Revisión inválida, no se escribió nada:\n"
                                 + "\n".join(errores[:50]) + resto)
    _agregar(correcciones_path, COLUMNAS, [{k: getattr(c, k) for k in COLUMNAS} for c in nuevas])
    _agregar(log_path, COLUMNAS_LOG, log)
    return len(nuevas), len(log)


def _agregar(path: Path, columnas: list[str], filas: list[dict]) -> None:
    path = Path(path)
    nuevo = not path.exists()
    with open(path, "a", newline="", encoding="utf-8-sig" if nuevo else "utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=columnas, restval="")
        if nuevo:
            w.writeheader()
        w.writerows(filas)


# ---- herramienta del revisor ------------------------------------------------------------------

def buscar_item(item_id: str, directorio: Path, grupo: str = GRUPO_REVISION) -> dict:
    for p in sorted(Path(directorio).glob(f"revision_{grupo}_*.csv")):
        if p.name.endswith("_clave.csv"):
            continue
        for f in _leer(p):
            if f["item_id"] == item_id:
                return f
    raise KeyError(f"ítem {item_id} no está en {directorio}")


def paginas_del_campo(paginas: dict[int, str | None], cat: Catalogo, bloque_key: str,
                      campo_key: str) -> list[int]:
    """Folios relevantes: puntaje por palabras clave del bloque y del nombre del campo."""
    bloque = next(b for b in cat.bloques if b.key == bloque_key)
    campo = next((c for c in bloque.campos if c.key == campo_key), None)
    claves = list(bloque.palabras_clave)
    if campo is not None:
        claves += [t for t in texto_busqueda(campo.nombre).split()
                   if len(t) >= 4 and t not in claves]
    return localizar.paginas_localizadas(paginas, [], claves, bloque_key=bloque_key)


def contexto(item: dict, cat: Catalogo, paginas: dict[int, str | None],
             folios: list[int] | None = None) -> str:
    """Texto para el revisor: campo, criterio, oro y páginas. Nada del modelo."""
    bloque = next(b for b in cat.bloques if b.key == item["bloque"])
    campo = next((c for c in bloque.campos if c.key == item["campo"]), None)
    nums = folios or paginas_del_campo(paginas, cat, item["bloque"], item["campo"])
    pag_oro = (item.get("oro_pagina") or "").strip()
    if not folios and pag_oro.isdigit():  # el folio que cita el oro, con sus vecinos
        nums = sorted(set(nums) | {p for p in (int(pag_oro) - 1, int(pag_oro), int(pag_oro) + 1)
                                   if p in paginas})
    L = [f"Ítem {item['item_id']} - {item['doc']}", f"Hoja: {item['hoja']}",
         f"Bloque: {bloque.nombre} ({item['bloque']})",
         f"Campo: {campo.nombre if campo else item['campo']} ({item['campo']}), tipo {item['tipo']}"]
    if campo is not None and campo.valores_permitidos:
        L.append(f"Valores permitidos: {', '.join(campo.valores_permitidos)}")
    L.append(f"Criterio: {item['criterio']}")
    if "oro_original" in item:  # la lista de verdes del holdout no trae oro
        L.append(f"Oro original: {item['oro_original']}")
    if item.get("oro_cita") or item.get("oro_pagina"):
        L += [f"Oro, página: {item.get('oro_pagina', '')}", f"Oro, cita: {item.get('oro_cita', '')}"]
    L.append("")
    for n in nums:
        L += [f"===== folio {n} =====", (paginas.get(n) or "(sin texto)").strip(), ""]
    return "\n".join(L)
