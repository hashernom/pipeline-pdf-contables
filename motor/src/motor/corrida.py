"""Corrida de extracción: procesa documentos, estima y suma costos y escribe el CSV."""
from __future__ import annotations

import csv
import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from motor import config, corpus, llm, muestras
from motor.catalogo import Catalogo, cargar_yaml
from motor.extractor import (MODELO_NO_ENCONTRO, Extraccion, armar_mensajes, extraer_bloque,
                             pedido_segundo_intento)
from motor.localizar import ESTRATEGIAS
from motor.verde_verificado import COLUMNAS_VALOR

COLUMNAS_EXTRACCION = [
    "sha256", "archivo", "grupo", "hoja", "bloque_key", "campo_key", "rol", "estado",
    "articulo", "pagina", "cita", "valor", "unidad", "check_cita", "detalle_cita",
    "pagina_encontrada", "check_valor", "semaforo", "estrategia", "intentos",
    "paginas_contexto", "tokens_entrada", "tokens_cache", "tokens_salida", "segundo_intento",
    "semaforo_base", "motivo_semaforo",
    # semáforo por valor (verde_verificado)
    "no_regulado", *COLUMNAS_VALOR,
]
# con cita por valor la salida casi se triplica (~530 tokens por bloque con una cita por bloque)
SALIDA_ESTIMADA_TOKENS = 3000


def _leer(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def documentos_objetivo(grupo: str, part: dict[str, str]) -> list[str]:
    if es_holdout(grupo):
        return nuevos(grupo=grupo)
    if grupo != "todos":
        return sorted(s for s, g in part.items() if g == grupo)
    shas = set(part)
    shas |= {r["sha256"] for r in _leer(config.CORPUS / "corpus.csv")
             if int(r.get("digital") or 0) > 0}
    return sorted(shas)


GRUPO_NUEVOS = "nuevos"
# Menciones mínimas de «industria y comercio» para dar un documento por acuerdo del ICA.
MIN_MENCIONES_ICA = 3


def menciona_ica(sha: str) -> bool:
    from motor.normalizar import texto_busqueda

    texto = " ".join(texto_busqueda(t) for t in corpus.paginas_con_texto(sha).values() if t)
    return len(re.findall(r"\bindustria (?:y|e) comercio\b", texto)) >= MIN_MENCIONES_ICA


_HOLDOUT = re.compile(rf"{GRUPO_NUEVOS}(\d*)")


def es_holdout(grupo: str) -> bool:
    """`nuevos`, `nuevos2`, `nuevos3`…: holdouts sin oro."""
    return _HOLDOUT.fullmatch(grupo) is not None


def numero_holdout(grupo: str) -> int:
    m = _HOLDOUT.fullmatch(grupo)
    if m is None:
        raise ValueError(f"{grupo!r} no es un holdout")
    return int(m.group(1) or 0)


def nuevos(ruta: Path | None = None, grupo: str = GRUPO_NUEVOS) -> list[str]:
    """Holdout sin oro (`nuevos`, `nuevos2`…): se elige una vez y queda fijo en `<grupo>.csv`.

    Cada holdout nuevo excluye el set de oro, la partición y los documentos y municipios de los
    holdouts que ya existen junto a él, y usa su propia semilla (`SEMILLA + número`), así que
    nunca repite un documento ya medido."""
    ruta = ruta or config.EXTRACCION / f"{grupo}.csv"
    if ruta.exists():
        return sorted(muestras.leer_particion(ruta))
    excluir = {r["sha256"] for r in _leer(config.ORO / "set_de_oro.csv")} | set(particion())
    usados: set[str] = set()
    for otro in sorted(ruta.parent.glob(f"{GRUPO_NUEVOS}*.csv")):
        if otro != ruta and es_holdout(otro.stem):
            usados |= set(muestras.leer_particion(otro))
    filas = _leer(config.CORPUS / "corpus.csv")
    kw = {}
    if usados:
        kw["excluir_danes"] = {r.get("dane", "") for r in filas if r["sha256"] in usados}
    if numero_holdout(grupo):
        kw["semilla"] = config.SEMILLA + numero_holdout(grupo)
    shas = muestras.seleccionar_nuevos(filas, excluir | usados, menciona_ica=menciona_ica, **kw)
    muestras.escribir_particion({s: grupo for s in shas}, ruta)
    return shas


def particion() -> dict[str, str]:
    ruta = config.EXTRACCION / "particion.csv"
    if ruta.exists():
        return muestras.leer_particion(ruta)
    part = muestras.particion(config.ORO / "set_de_oro.csv")
    muestras.escribir_particion(part, ruta)
    return part


def ejemplos_y_citas(refs, part, bloque_key: str, sha: str):
    excluir = sha if part.get(sha) == "ajuste" else None
    return (muestras.ejemplos(refs, part, bloque_key, excluir=excluir),
            muestras.citas_referencia(refs, part, bloque_key, excluir=excluir))


@dataclass
class Estimacion:
    costo_usd: float  # solo lo que no está en la caché
    bloques: int
    bloques_cache: int
    documentos: int
    documentos_cache: int  # documentos cuyos bloques salen todos de la caché


def estimar_detalle(shas: list[str], cat: Catalogo, estrategia: str,
                    cliente: llm.Cliente | None = None) -> Estimacion:
    """Estima con los mismos mensajes que mandaría `extraer_bloque` en su primer pedido.

    Un bloque cuyo primer pedido ya está en la caché en disco cuesta 0 (el reintento de
    citas manda otros mensajes y no se mira). Los bloques que sí se pagan siguen contando
    el documento como caché desde el segundo bloque en la estrategia `completa`.
    """
    cliente = cliente or llm.Cliente(config.EXTRACCION / "cache")
    p = config.PRECIO_USD_MTOK
    part = particion()
    refs, _ = muestras.referencias(config.ORO / "set_de_oro.csv")
    est = Estimacion(0.0, 0, 0, len(shas), 0)
    for sha in shas:
        paginas = corpus.paginas_con_texto(sha)
        todos_cache = True
        for i, b in enumerate(cat.bloques):
            est.bloques += 1
            if not any(t and t.strip() for t in paginas.values()):
                est.bloques_cache += 1  # sin texto no se llama al modelo
                continue
            ejemplos, citas = ejemplos_y_citas(refs, part, b.key, sha)
            nums = ESTRATEGIAS[estrategia](paginas, citas, b.palabras_clave, b.key)
            ctx = {n: paginas[n] for n in nums if paginas.get(n)}
            msgs = armar_mensajes(b, ctx, ejemplos, estrategia)
            if cliente.en_cache(msgs, config.MAX_TOKENS_EXTRACCION):
                est.bloques_cache += 1
                continue
            todos_cache = False
            tokens = [llm.estimar_tokens(m["content"]) for m in msgs]
            if estrategia == "completa":
                doc, resto = tokens[1], tokens[0] + tokens[2]
                est.costo_usd += (doc * (p["cache"] if i else p["entrada"])
                                  + resto * p["entrada"]) / 1e6
            else:
                est.costo_usd += sum(tokens) * p["entrada"] / 1e6
            est.costo_usd += SALIDA_ESTIMADA_TOKENS * p["salida"] / 1e6
        est.documentos_cache += todos_cache
    return est


# Por cada bloque rojo, el segundo intento hace como máximo la re-pregunta y un reintento de cita.
LLAMADAS_SEGUNDO_INTENTO = 2


def estimar_segundo_intento(shas: list[str], cat: Catalogo, estrategia: str,
                            previo_csv: Path) -> tuple[int, float]:
    """(llamadas extra, USD) del segundo intento para rojos, estimados con la corrida anterior.

    No se sabe de antemano qué bloques darán NO_ENCONTRADO: se usan los que el modelo dio por no
    encontrados en `previo_csv` (la extracción vigente del mismo grupo y estrategia). Es un
    techo: cada llamada se cobra con el documento a precio sin caché, el mensaje de la
    re-pregunta y una salida típica, y se cuentan
    2 llamadas por bloque (la re-pregunta y un reintento de cita). Sin CSV previo o con la estrategia `localizada` da 0.
    """
    if estrategia != "completa" or not Path(previo_csv).exists():
        return 0, 0.0
    rojos = {(f["sha256"], f["bloque_key"]) for f in _leer(previo_csv)
             if f["estado"] == "NO_ENCONTRADO" and f["detalle_cita"] == MODELO_NO_ENCONTRO}
    p = config.PRECIO_USD_MTOK
    part = particion()
    refs, _ = muestras.referencias(config.ORO / "set_de_oro.csv")
    llamadas, costo = 0, 0.0
    for sha in shas:
        bloques = [b for b in cat.bloques if (sha, b.key) in rojos]
        if not bloques:
            continue
        paginas = corpus.paginas_con_texto(sha)
        for b in bloques:
            ejemplos, citas = ejemplos_y_citas(refs, part, b.key, sha)
            nums = ESTRATEGIAS[estrategia](paginas, citas, b.palabras_clave, b.key)
            ctx = {n: paginas[n] for n in nums if paginas.get(n)}
            msgs = armar_mensajes(b, ctx, ejemplos, estrategia)
            tokens = sum(llm.estimar_tokens(m["content"]) for m in msgs)
            tokens += llm.estimar_tokens(pedido_segundo_intento(b)) + 20
            # techo de 2 llamadas por bloque: la re-pregunta y un reintento de cita
            llamadas += LLAMADAS_SEGUNDO_INTENTO
            costo += LLAMADAS_SEGUNDO_INTENTO * (
                tokens * p["entrada"] + SALIDA_ESTIMADA_TOKENS * p["salida"]) / 1e6
    return llamadas, costo


def estimar_costo(shas: list[str], cat: Catalogo, estrategia: str,
                  cliente: llm.Cliente | None = None) -> float:
    """USD estimados de lo que realmente se pagaría (lo que está en caché cuesta 0)."""
    return estimar_detalle(shas, cat, estrategia, cliente).costo_usd


def _filas(e: Extraccion, archivo: str, grupo: str) -> list[dict]:
    filas = []
    for i, c in enumerate(e.campos):
        filas.append({
            "sha256": e.sha256, "archivo": archivo, "grupo": grupo, "hoja": e.hoja,
            "bloque_key": e.bloque_key, "campo_key": c.campo_key, "rol": c.rol,
            "estado": e.estado, "articulo": e.articulo or "",
            "pagina": "" if e.pagina is None else e.pagina, "cita": e.cita or "",
            "valor": "" if c.valor is None else c.valor, "unidad": c.unidad or "",
            "check_cita": e.check_cita, "detalle_cita": e.detalle_cita,
            "pagina_encontrada": "" if e.pagina_encontrada is None else e.pagina_encontrada,
            "check_valor": c.check_valor, "semaforo": e.semaforo, "estrategia": e.estrategia,
            "intentos": e.intentos, "paginas_contexto": ";".join(map(str, e.paginas_contexto)),
            # los tokens van solo en la primera fila del bloque para no contarlos dos veces
            "tokens_entrada": e.uso.entrada if i == 0 else "",
            "tokens_cache": e.uso.cache if i == 0 else "",
            "tokens_salida": e.uso.salida if i == 0 else "",
            "segundo_intento": int(e.segundo_intento),
            "semaforo_base": e.semaforo_base or e.semaforo,
            "motivo_semaforo": e.motivo_semaforo,
            "no_regulado": int(c.no_regulado), "cita_valor": c.cita or "",
            "pagina_valor": c.pagina, "fuente_cita": "propia" if c.propia else "bloque",
            "pagina_valor_encontrada": ("" if c.pagina_valor_encontrada is None
                                        else c.pagina_valor_encontrada),
            "semaforo_valor": c.semaforo_valor, "motivo_valor": c.motivo_valor,
            "resumen_bloque": e.resumen_bloque,
        })
    return filas


class CorridaFallida(RuntimeError):
    """Todos los documentos de la corrida fallaron."""


def _describir_error(exc: Exception) -> str:
    """Tipo y mensaje corto de la excepción (sin headers ni el pedido)."""
    msg = " ".join(str(getattr(exc, "message", None) or exc).split())
    for var in ("DEEPSEEK_API_KEY", "OPENCODE_GO_API_KEY"):
        clave = os.environ.get(var)
        if clave:
            msg = msg.replace(clave, "[clave]")
    msg = re.sub(r"(?:oc_)?sk[-_][A-Za-z0-9_]{8,}", "[clave]", msg)
    msg = re.sub(r"\s*\(request_id: [^)]*\)", "", msg)  # distinto en cada error: no agrupa causas
    return f"{type(exc).__name__}: {msg[:200]}"


def correr(grupo: str, estrategia: str, limite: int | None, cliente: llm.Cliente,
           destino: Path, segundo_intento: bool = False) -> Path:
    cat = cargar_yaml(config.CATALOGO)
    part = particion()
    refs, _ = muestras.referencias(config.ORO / "set_de_oro.csv")
    shas = documentos_objetivo(grupo, part)
    if limite is not None:
        shas = shas[:limite]
    archivos = {r["sha256"]: r["archivo_estandar"] for r in _leer(config.CORPUS / "corpus.csv")}

    gasto_inicial = cliente.gastado_usd  # lo pagado cuenta aunque un documento falle a medias

    def procesar(sha: str):
        t0 = time.monotonic()
        paginas = corpus.paginas_con_texto(sha)
        gr = part.get(sha, grupo if es_holdout(grupo) else "corpus")
        filas, piloto, seg_piloto = [], 0.0, 0.0
        for b in cat.bloques:
            ejemplos, citas = ejemplos_y_citas(refs, part, b.key, sha)
            e = extraer_bloque(b, paginas, cliente, ejemplos, citas, estrategia, sha,
                               **({"segundo_intento": True} if segundo_intento else {}))
            piloto += e.uso.costo_usd()
            seg_piloto += e.uso.segundos
            filas += _filas(e, archivos.get(sha, ""), gr)
        return sha, filas, piloto, seg_piloto, time.monotonic() - t0

    def seguro(sha: str):
        try:
            return procesar(sha)
        except Exception as exc:  # un documento fallido no detiene la corrida
            return sha, exc

    filas, costo, segundos, seg_piloto = [], 0.0, 0.0, 0.0
    fallidos: list[dict] = []
    terminados = 0
    with ThreadPoolExecutor(config.CONCURRENCIA) as pool:
        for res in pool.map(seguro, shas):
            if len(res) == 2:
                sha, exc = res
                fallidos.append({"sha256": sha, "error": _describir_error(exc)})
                print(f"{sha[:12]}: FALLÓ ({fallidos[-1]['error']})")
                continue
            sha, fs, c, sp, seg = res
            filas += fs
            costo += c
            seg_piloto += sp
            segundos += seg
            terminados += 1
            print(f"{sha[:12]}: {seg:.1f} s")
    fallidos.sort(key=lambda f: f["sha256"])
    if fallidos:
        causas = sorted({f["error"] for f in fallidos})
        print(f"{len(fallidos)} documento(s) fallaron y se omitieron. Causa: {'; '.join(causas)}")
    if shas and not terminados:
        raise CorridaFallida(f"Fallaron los {len(shas)} documentos. Causa: "
                             f"{'; '.join(sorted({f['error'] for f in fallidos}))}")
    filas.sort(key=lambda f: (f["sha256"], f["hoja"], f["bloque_key"], f["campo_key"]))
    destino = Path(destino)
    destino.mkdir(parents=True, exist_ok=True)
    ruta = destino / f"extracciones_{grupo}_{estrategia}.csv"
    with open(ruta, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNAS_EXTRACCION)
        w.writeheader()
        w.writerows(filas)
    real = cliente.gastado_usd - gasto_inicial
    resumen = {"documentos": terminados, "segundo_intento_rojos": segundo_intento, "documentos_fallidos": fallidos,
               # costo de ESTA corrida: lo servido desde la caché no suma
               "costo_usd_real": round(real, 6),
               # costo y tiempo originales de los documentos terminados (la caché los
               # conserva), estables entre corridas: son los que usa el informe
               "costo_usd_piloto": round(costo, 6), "segundos_piloto": round(seg_piloto, 1),
               "segundos_total": round(segundos, 1)}
    (destino / f"resumen_{grupo}_{estrategia}.json").write_text(
        json.dumps(resumen, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"costo real: {real:.4f} USD (de esta corrida); costo del piloto: {costo:.4f} USD "
          f"({terminados} documentos) -> {ruta}")
    return ruta
