"""Cliente DeepSeek (API compatible con OpenAI) con caché de respuestas en disco."""
from __future__ import annotations

import hashlib
import json
import math
import os
import tempfile
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from motor import config

Transporte = Callable[[dict], dict]

_FORMATO = {"type": "json_object"}
_PENSAR = {"thinking": {"type": "disabled"}}


@dataclass
class Uso:
    entrada: int  # solo tokens que fallan la caché
    cache: int
    salida: int
    segundos: float

    def costo_usd(self) -> float:
        p = config.PRECIO_USD_MTOK
        return (self.entrada * p["entrada"] + self.cache * p["cache"]
                + self.salida * p["salida"]) / 1_000_000


@dataclass
class Respuesta:
    texto: str
    finish_reason: str
    uso: Uso
    desde_cache: bool


def estimar_tokens(texto: str) -> int:
    """Estimación conservadora para español."""
    return math.ceil(len(texto) / 3)


def sesion(req: dict) -> str:
    """ID de sesión estable por documento: el mismo prefijo de mensajes da la misma sesión."""
    base = "".join(str(m.get("content", ""))[:4000] for m in req["messages"][:2])
    return "motor-" + hashlib.sha256(base.encode("utf-8")).hexdigest()[:24]


def _uso_de(u) -> dict:
    """Tokens de la respuesta en el formato de DeepSeek o en el de OpenAI (cached_tokens)."""
    extra = getattr(u, "model_extra", None) or {}
    miss = getattr(u, "prompt_cache_miss_tokens", extra.get("prompt_cache_miss_tokens"))
    hit = getattr(u, "prompt_cache_hit_tokens", extra.get("prompt_cache_hit_tokens"))
    if miss is None:
        det = getattr(u, "prompt_tokens_details", None)
        hit = (getattr(det, "cached_tokens", None) if det is not None else None) or 0
        miss = (u.prompt_tokens or 0) - hit
    return {"entrada": miss or 0, "cache": hit or 0, "salida": u.completion_tokens or 0}


def _esperar_tope_go(clave: str) -> bool:
    """Si OpenCode Go reporta un tope agotado, duerme hasta que se libere. True si esperó."""
    import datetime as dt
    import urllib.request

    pedido = urllib.request.Request(config.OPENCODE_GO_USO_URL, headers={
        "Authorization": f"Bearer {clave}", "User-Agent": config.USER_AGENT})
    try:
        with urllib.request.urlopen(pedido, timeout=30) as r:
            uso = json.loads(r.read().decode("utf-8")).get("usage", {})
    except (OSError, ValueError):
        return False
    resets = [m.get("resetsAt") for m in uso.values()
              if isinstance(m, dict) and m.get("status") == "rate-limited"]
    if not resets:
        return False
    hasta = max(dt.datetime.fromisoformat(s.replace("Z", "+00:00")) for s in resets if s)
    espera = max(60.0, (hasta - dt.datetime.now(dt.timezone.utc)).total_seconds() + 30)
    print(f"OpenCode Go: tope de uso agotado; se reanuda a las {hasta.isoformat()} "
          f"({espera / 60:.0f} min).", flush=True)
    time.sleep(espera)
    return True


def _transporte_real() -> Transporte:
    import openai

    nombre = config.proveedor()
    prov = config.PROVEEDORES[nombre]
    clave = os.environ[prov["clave"]]
    go = nombre == "opencode_go"
    cli = openai.OpenAI(api_key=clave, base_url=prov["base_url"], timeout=120.0, max_retries=4,
                        default_headers={"User-Agent": config.USER_AGENT} if go else None)

    def enviar(req: dict) -> dict:
        pedido = {**req, "model": prov["modelo"]}
        if go:
            pedido["extra_headers"] = {"x-opencode-session": sesion(req)}
        for intento in range(6):
            try:
                r = cli.chat.completions.create(**pedido)
                break
            except openai.RateLimitError:
                if not go or intento == 5:
                    raise
                if not _esperar_tope_go(clave):
                    time.sleep(60 * (intento + 1))
        return {"texto": r.choices[0].message.content or "",
                "finish_reason": r.choices[0].finish_reason,
                "uso": _uso_de(r.usage)}

    return enviar


def _leer_cache(ruta: Path) -> dict | None:
    """Entrada de caché válida o None (archivo ausente, corrupto o incompleto)."""
    try:
        d = json.loads(ruta.read_text(encoding="utf-8"))
        Uso(**d["uso"])
        d["texto"], d["finish_reason"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return d


def _guardar_cache(ruta: Path, datos: dict) -> None:
    """Escritura atómica con un temporal único por llamada (varios hilos escriben a la vez)."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=ruta.parent, suffix=".tmp",
                                     delete=False) as fh:
        tmp = Path(fh.name)
        json.dump(datos, fh, ensure_ascii=False)
    try:
        os.replace(tmp, ruta)
    except OSError:  # en Windows falla si otro hilo la está leyendo; ya hay una entrada igual
        tmp.unlink(missing_ok=True)


class Cliente:
    def __init__(self, cache_dir: Path, transporte: Transporte | None = None):
        self.cache_dir = Path(cache_dir)
        self._transporte = transporte
        self._candado = threading.Lock()
        self.gastado_usd = 0.0  # USD pagados por este cliente (las respuestas de caché no suman)

    def _enviar(self, req: dict) -> dict:
        if self._transporte is None:
            self._transporte = _transporte_real()
        return self._transporte(req)

    @staticmethod
    def _clave(req: dict) -> str:
        base = {"modelo": req["model"], "mensajes": req["messages"],
                "max_tokens": req["max_tokens"], "temperature": req["temperature"],
                "response_format": req["response_format"],
                "thinking": req["extra_body"]["thinking"]}
        canon = json.dumps(base, sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(canon.encode("utf-8")).hexdigest()

    @staticmethod
    def _pedido(mensajes: list[dict], max_tokens: int) -> dict:
        return {"model": config.DEEPSEEK_MODELO, "messages": mensajes,
                "max_tokens": max_tokens, "temperature": 0,
                "response_format": _FORMATO, "extra_body": _PENSAR}

    def _ruta(self, req: dict) -> Path:
        clave = self._clave(req)
        return self.cache_dir / clave[:2] / f"{clave}.json"

    def en_cache(self, mensajes: list[dict], max_tokens: int = 4000) -> bool:
        """True si `completar` con estos argumentos se resolvería desde la caché en disco."""
        return _leer_cache(self._ruta(self._pedido(mensajes, max_tokens))) is not None

    def completar(self, mensajes: list[dict], max_tokens: int = 4000) -> Respuesta:
        req = self._pedido(mensajes, max_tokens)
        ruta = self._ruta(req)
        d = _leer_cache(ruta)
        if d is not None:
            return Respuesta(d["texto"], d["finish_reason"],
                             Uso(**d["uso"]), desde_cache=True)
        t0 = time.monotonic()
        d = self._enviar(req)
        u = d["uso"]
        uso = Uso(u["entrada"], u["cache"], u["salida"], time.monotonic() - t0)
        resp = Respuesta(d["texto"], d["finish_reason"], uso, desde_cache=False)
        with self._candado:
            self.gastado_usd += uso.costo_usd()
        if resp.finish_reason == "stop":
            _guardar_cache(ruta, {
                "texto": resp.texto, "finish_reason": resp.finish_reason,
                "uso": {"entrada": uso.entrada, "cache": uso.cache,
                        "salida": uso.salida, "segundos": uso.segundos}})
        return resp
