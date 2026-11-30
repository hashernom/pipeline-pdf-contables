"""Correcciones auditables al set de oro: un archivo aparte (overlay) que no toca el original.

Cada fila de `motor/catalogo/oro_correcciones.csv` cambia el valor de UNA celda del oro. La fila
trae el valor original (debe coincidir con el vigente, si no falla), el corregido, la regla de
`docs/informes/criterios-oro.md` que lo justifica y, salvo cuando el concepto no está en el
documento, la evidencia literal, que se verifica en su página con el verificador de citas.
"""

import csv
import re
from collections.abc import Callable
from dataclasses import dataclass, replace
from functools import lru_cache
from pathlib import Path

from motor import config, corpus
from motor.muestras import Clave, Referencia
from motor.normalizar import valor_canonico
from motor.verificacion import verificar_cita

COLUMNAS = ["sha256", "bloque", "campo", "oro_original", "oro_corregido", "regla", "pagina",
            "evidencia", "revisor_nota"]
_REGLA = re.compile(r"R\d{2}")
_ENCABEZADO_REGLA = re.compile(r"^###\s+(R\d{2})\.", re.M)
# la evidencia se acepta solo si aparece en el folio indicado (o en uno de los anotados)
_ESTADOS_OK = ("pasa", "pagina_ambigua")
PaginasDe = Callable[[str], dict[int, str | None]]


class CorreccionInvalida(ValueError):
    """Una fila del overlay no cuadra con el oro, o su evidencia no está en el documento."""


@dataclass(frozen=True)
class Correccion:
    sha256: str
    bloque: str
    campo: str
    oro_original: str
    oro_corregido: str
    regla: str
    pagina: str
    evidencia: str
    revisor_nota: str

    @property
    def clave_campo(self) -> tuple[str, str, str]:
        return (self.sha256, self.bloque, self.campo)


def reglas_de_criterios(path: Path | None = None) -> set[str]:
    """Ids de regla (R01...) definidos como encabezados `### Rnn.` en criterios-oro.md."""
    path = path or config.CRITERIOS_ORO
    return set(_ENCABEZADO_REGLA.findall(path.read_text(encoding="utf-8")))


def validar(c: Correccion, donde: str, reglas: set[str] | None = None) -> None:
    """Reglas de forma de una corrección (sin tocar el oro ni el documento)."""
    if not (c.sha256 and c.bloque and c.campo):
        raise CorreccionInvalida(f"{donde}: faltan sha256, bloque o campo")
    if not _REGLA.fullmatch(c.regla) or (reglas is not None and c.regla not in reglas):
        raise CorreccionInvalida(f"{donde}: la regla «{c.regla}» no está en criterios-oro.md")
    if c.oro_original == c.oro_corregido:
        raise CorreccionInvalida(f"{donde}: oro_corregido es igual al original")
    if not c.evidencia and valor_canonico(c.oro_corregido) != "no":
        raise CorreccionInvalida(
            f"{donde}: sin evidencia solo se corrige a «no» (concepto ausente)")


def cargar(path: Path, reglas: set[str] | None = None) -> list[Correccion]:
    """Lee el overlay. Falla fuerte con columnas, reglas o filas repetidas inválidas."""
    with open(path, newline="", encoding="utf-8-sig") as fh:
        lector = csv.DictReader(fh)
        if lector.fieldnames != COLUMNAS:
            raise CorreccionInvalida(f"{path.name}: columnas {lector.fieldnames}, se esperaba {COLUMNAS}")
        filas = list(lector)
    salida: list[Correccion] = []
    vistas: set[tuple[str, str, str]] = set()
    for n, f in enumerate(filas, start=2):
        c = Correccion(**{k: (f[k] or "").strip() for k in COLUMNAS})
        donde = f"{path.name} fila {n}"
        validar(c, donde, reglas)
        if c.clave_campo in vistas:
            raise CorreccionInvalida(f"{donde}: la celda {c.campo} está corregida dos veces")
        vistas.add(c.clave_campo)
        salida.append(c)
    return salida


@lru_cache(maxsize=6)
def _paginas(sha: str) -> dict[int, str | None]:
    return corpus.paginas_con_texto(sha)


_verificadas: set[tuple[str, str, str]] = set()


def verificar_evidencia(c: Correccion, paginas_de: PaginasDe | None = None) -> None:
    """La evidencia debe aparecer literal en el folio `pagina` del documento."""
    if not c.evidencia:
        return
    marca = (c.sha256, c.pagina, c.evidencia)
    if paginas_de is None and marca in _verificadas:
        return
    res = verificar_cita(c.evidencia, c.pagina, (paginas_de or _paginas)(c.sha256))
    if res.estado not in _ESTADOS_OK:
        raise CorreccionInvalida(
            f"{c.sha256[:12]} {c.campo}: la evidencia no aparece en el folio «{c.pagina}» "
            f"({res.estado}, {res.check['detalle']})")
    if paginas_de is None:
        _verificadas.add(marca)


def aplicar(refs: dict[Clave, Referencia], correcciones: list[Correccion],
            paginas_de: PaginasDe | None = None
            ) -> tuple[dict[Clave, Referencia], dict[Clave, Correccion]]:
    """Referencias con el overlay aplicado y las correcciones por clave (sha, hoja, campo).

    Cada fila debe corresponder a una celda del oro cuyo valor vigente sea `oro_original`;
    si no, falla. No modifica `refs`.
    """
    por_celda = {(r.sha256, r.bloque_key, r.campo_key): k for k, r in refs.items()}
    nuevas = dict(refs)
    aplicadas: dict[Clave, Correccion] = {}
    for c in correcciones:
        clave = por_celda.get(c.clave_campo)
        if clave is None:
            raise CorreccionInvalida(
                f"{c.sha256[:12]} {c.campo}: no hay una celda de oro evaluable con esa clave")
        actual = refs[clave].valor
        if (actual or "").strip() != c.oro_original:
            raise CorreccionInvalida(
                f"{c.sha256[:12]} {c.campo}: el oro vigente es «{actual}» y la corrección "
                f"dice que el original es «{c.oro_original}»")
        verificar_evidencia(c, paginas_de)
        nuevas[clave] = replace(refs[clave], valor=c.oro_corregido)
        aplicadas[clave] = c
    return nuevas, aplicadas


def contar_por_regla(correcciones: list[Correccion],
                     shas: set[str] | None = None) -> dict[str, int]:
    """Cantidad de correcciones por regla (opcionalmente solo de los documentos `shas`)."""
    cuenta: dict[str, int] = {}
    for c in correcciones:
        if shas is None or c.sha256 in shas:
            cuenta[c.regla] = cuenta.get(c.regla, 0) + 1
    return dict(sorted(cuenta.items()))
