"""Normalización de texto y valores de celdas."""

import re
import unicodedata
from collections import Counter

_NO_APLICA = {"no aplica", "na", "n a", "ng"}
_NUMERO = re.compile(r"-?\d+(?:[.,]\d+)?")
# Texto libre: "no aplique" es la errata que trae la matriz; vacío y "no aplica" son lo mismo.
_NO_APLICA_TEXTO = _NO_APLICA | {"no aplique", "no aplican", "no_aplica", "no se aplica"}
# Numeral de lista al inicio de un texto o después de un punto: "8. Los proyectos..." (no es una cifra).
_NUMERAL_DE_LISTA = re.compile(r"(?:^|(?<=[.;:])|(?<=\n))[\s>]*\d{1,2}\s*[.)]\s+(?=[^\W\d_])")
_NUMEROS_EN_LETRAS = {
    "un": "1", "uno": "1", "una": "1", "dos": "2", "tres": "3", "cuatro": "4", "cinco": "5",
    "seis": "6", "siete": "7", "ocho": "8", "nueve": "9", "diez": "10", "once": "11",
    "doce": "12", "quince": "15", "veinte": "20", "treinta": "30", "cuarenta": "40",
    "cincuenta": "50", "sesenta": "60", "setenta": "70", "ochenta": "80", "noventa": "90",
    "cien": "100", "ciento": "100",
}


def es_vacio(v: object) -> bool:
    """True si la celda es None o texto sin contenido visible."""
    if v is None:
        return True
    return isinstance(v, str) and v.strip() == ""


def texto_busqueda(s: str) -> str:
    """Minúsculas sin tildes; guion+salto de línea unidos; resto no alfanumérico a espacio."""
    s = re.sub(r"-\s*\n", "", s)
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"[^a-z0-9]+", " ", s.lower())
    return s.strip()


def slug(s: str) -> str:
    """Identificador [a-z0-9_] derivado de texto_busqueda."""
    return re.sub(r"\s+", "_", texto_busqueda(s))


def valor_canonico(v: object) -> str | None:
    """Forma canónica de un valor de celda.

    Devuelve "si", "no", "no_aplica", un número con punto decimal, o el texto
    sin espacios en los bordes. None si la celda está vacía.
    """
    if es_vacio(v):
        return None
    if isinstance(v, bool):
        return "si" if v else "no"
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    if isinstance(v, (int, float)):
        return str(v)
    s = str(v).strip()
    clave = texto_busqueda(s)
    if clave == "si":
        return "si"
    if clave == "no":
        return "no"
    if clave in _NO_APLICA:
        return "no_aplica"
    if _NUMERO.fullmatch(s):
        return s.replace(",", ".")
    return s


def nombre_lugar(s: str) -> str:
    """Nombre de departamento o municipio para comparar: sin prefijos ni sufijos de capital."""
    t = texto_busqueda(s)
    for quitar in ("departamento de", "d c", "distrito capital"):
        t = re.sub(rf"\b{quitar}\b", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def texto_libre_canonico(v: object) -> str:
    """Forma comparable de un campo de texto libre; "" si equivale a "no aplica" o a vacío.

    Minúsculas sin tildes ni puntuación, "no aplica"/"n/a"/"no aplique" y vacío iguales, números
    en letras a dígitos ("una (1) UVT" y "1UVT" dan "1 uvt"; "(3,0)" da 3) y unidades canónicas
    ("%" y "por ciento" dan "pct", corto para no diluir la cifra al comparar; "x mil", "por mil" y "x 1000" dan "pormil").
    """
    if es_vacio(v):
        return ""
    s = str(v).strip().lower()
    s = _NUMERAL_DE_LISTA.sub(" ", s)
    s = re.sub(r"(\d+)\s*(?:x|por)\s*(?:mil|1000)\b", r"\1 pormil ", s)
    s = re.sub(r"\b(?:x|por)\s*mil\b", " pormil ", s)
    s = re.sub(r"%|\bpor\s+ciento\b|\bporcentaje\b", " pct ", s)
    s = re.sub(r"(\d+)[.,]0+(?!\d)", r"\1", s)
    s = re.sub(r"(\d)([a-zñ])", r"\1 \2", s)
    s = re.sub(r"([a-zñ])(\d)", r"\1 \2", s)
    t = texto_busqueda(s)
    if t in _NO_APLICA_TEXTO or t.replace(" ", "_") in _NO_APLICA_TEXTO:
        return ""
    palabras = [_NUMEROS_EN_LETRAS.get(w, w) for w in t.split()]
    # "una (1) UVT" queda "1 1 uvt": se colapsa el número repetido
    unico = [w for i, w in enumerate(palabras) if not (i and w == palabras[i - 1] and w.isdigit())]
    return " ".join(unico)


def numeros_canonicos(canonico: str) -> Counter:
    """Multiconjunto de los números de una forma canónica ("1,5" cuenta como "1" y "5")."""
    return Counter(w for w in canonico.split() if w.isdigit())


def texto_libre_es_no_aplica(v: object) -> bool:
    """True si el texto libre es vacío o dice "no aplica" (en cualquiera de sus variantes)."""
    return texto_libre_canonico(v) == ""


def texto_libre_dice_no_aplica(v: object) -> bool:
    """True solo si el texto libre dice "no aplica" de forma explícita (no basta con estar vacío)."""
    return not es_vacio(v) and texto_libre_canonico(v) == ""
