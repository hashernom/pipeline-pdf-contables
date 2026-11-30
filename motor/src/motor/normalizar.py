"""Normalización de texto y valores de celdas."""

import re
import unicodedata

_NO_APLICA = {"no aplica", "na", "n a", "ng"}
_NUMERO = re.compile(r"-?\d+(?:[.,]\d+)?")
# Texto libre: "no aplique" es la errata que trae la matriz; vacío y "no aplica" son lo mismo.
_NO_APLICA_TEXTO = _NO_APLICA | {"no aplique", "no aplican", "no_aplica", "no se aplica"}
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
    ("%" y "por ciento" dan "porciento"; "x mil", "por mil" y "x 1000" dan "pormil").
    """
    if es_vacio(v):
        return ""
    s = str(v).strip().lower()
    s = re.sub(r"(\d+)\s*(?:x|por)\s*(?:mil|1000)\b", r"\1 pormil ", s)
    s = re.sub(r"\b(?:x|por)\s*mil\b", " pormil ", s)
    s = re.sub(r"%|\bpor\s+ciento\b|\bporcentaje\b", " porciento ", s)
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
