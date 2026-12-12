"""Rutas y constantes del motor.

RAIZ es la raíz del repo: motor/src/motor/config.py -> parents[3].
"""

from pathlib import Path

RAIZ: Path = Path(__file__).resolve().parents[3]

FUENTE: Path = RAIZ / "datos/fuente"
INVENTARIO: Path = RAIZ / "datos/inventario"
CORPUS: Path = RAIZ / "datos/corpus"
ORO: Path = RAIZ / "datos/oro"

MATRIZ: Path = RAIZ / "datos/matriz/Matriz ICA Distribución Curación_verificacion.xlsx"
DIVIPOLA: Path = RAIZ / "referencias/DIVIPOLA-_Códigos_municipios_20260726.xlsx"
POSIBLES_BORRADORES: Path = (
    FUENTE / "Acuerdos municipale s/Revisión/Posibles proyectos de acuerdo.xlsx"
)
INFORMES: Path = RAIZ / "docs/informes"
CATALOGO: Path = RAIZ / "motor/catalogo/variables.yaml"
CORRECCIONES_ORO: Path = RAIZ / "motor/catalogo/oro_correcciones.csv"
CRITERIOS_ORO: Path = RAIZ / "docs/informes/criterios-oro.md"
CIIU: Path = RAIZ / "motor/catalogo/ciiu_rev4ac.csv"
EJEMPLOS_PRODUCCION: Path = RAIZ / "motor/catalogo/ejemplos_produccion.json"
APP_DATOS: Path = RAIZ / "datos/app"

HOJAS_ALCANCE: tuple[str, ...] = (
    "Elementos del tributo",
    "Actividades No Sujetas",
    "Tarifas",
)
HOJAS_FICHA_APP: tuple[str, ...] = (
    "Elementos del tributo",
    "Actividades No Sujetas",
)
HOJA_IDENTIDAD: str = "Principios"
VERSION_VERDE: str = "verde-congelado-v7"
VERSION_TARIFAS: str = "tabla-tarifas-v6"

UMBRAL_CITA: float = 90.0
MIN_CHARS_CITA: int = 30
MIN_CHARS_CITA_PAR: int = 120  # largo mínimo de la cita para aceptar coincidencia repartida entre dos folios

# Motor de extracción (hito 1)
EXTRACCION: Path = RAIZ / "datos/extraccion"
DEEPSEEK_MODELO: str = "deepseek-flash"  # nombre del pedido y de la clave de caché (ambos proveedores)
DEEPSEEK_BASE_URL: str = "https://api.deepseek.com"
# Proveedores del mismo modelo (DeepSeek V4.1 Flash). La caché se comparte porque el pedido
# siempre lleva DEEPSEEK_MODELO; el transporte lo traduce al id del proveedor.
PROVEEDORES: dict[str, dict] = {
    "deepseek": {"base_url": DEEPSEEK_BASE_URL, "modelo": DEEPSEEK_MODELO,
                 "clave": "DEEPSEEK_API_KEY", "tope_usd": True},
    "opencode_go": {"base_url": "https://opencode.ai/inference/go/v1",
                    "modelo": "deepseek-v4.1-flash", "clave": "OPENCODE_GO_API_KEY",
                    "tope_usd": False},  # suscripción con topes de uso, no se paga por token
}
OPENCODE_GO_USO_URL: str = "https://opencode.ai/inference/go/v1/usage"
USER_AGENT: str = "pipeline-pdf-contables/1.0"


def proveedor() -> str:
    """MOTOR_PROVEEDOR si está definido; si no, OpenCode Go cuando hay su clave; si no, DeepSeek."""
    import os

    elegido = os.environ.get("MOTOR_PROVEEDOR", "").strip()
    if elegido:
        if elegido not in PROVEEDORES:
            raise ValueError(f"MOTOR_PROVEEDOR={elegido!r}; use {' o '.join(PROVEEDORES)}")
        return elegido
    return "opencode_go" if os.environ.get("OPENCODE_GO_API_KEY") else "deepseek"
# USD por millón de tokens; tarifa de hora pico (la más cara) para estimar del lado seguro.
PRECIO_USD_MTOK: dict[str, float] = {"entrada": 0.30, "cache": 0.014, "salida": 1.20}
TOPE_USD_CORRIDA: float = 10.0
# Tope de salida de una extracción: con cita por valor un bloque de Tarifas (38 campos con su
# cita) pasa de los 4000 tokens. DeepSeek admite hasta 384K (api-docs, `max_tokens`).
MAX_TOKENS_EXTRACCION: int = 12000
N_AJUSTE: int = 30
SEMILLA: int = 20261126
MAX_PAGINAS_CONTEXTO: int = 6
# Bloques cuya tabla ocupa muchas páginas: la estrategia localizada las sigue hacia adelante.
MAX_PAGINAS_CONTEXTO_TABLA: int = 24
BLOQUES_TABLA: tuple[str, ...] = (
    "tarifas.tarifas_actividades_economicas",
    "tarifas.tarifas_de_ica_e_commerce",
)
BLOQUE_ECOMMERCE: str = BLOQUES_TABLA[1]
# Tarifas por sección: categorías del acuerdo y secciones del catálogo (por el inicio del nombre del
# campo, sin el sufijo _minimo/_maximo). `servicios` es el resto, salvo las secciones sin categoría.
CATEGORIAS_TARIFA_SECCIONES: dict[str, tuple[str, ...]] = {
    "industrial": ("industrias_manufactureras",),
    "comercial": ("comercio_al_por_mayor",),
    "financiera": ("actividades_financieras",),
}
SECCIONES_TARIFA_SIN_CATEGORIA: tuple[str, ...] = (
    "agricultura_", "explotacion_de_minas", "suministro_de_electricidad", "distribucion_de_agua",
)
N_EJEMPLOS: int = 3
CONCURRENCIA: int = 8
# Estrategia elegida por `motor evaluar` en el grupo de ajuste: citas reales 100 % en ambas y
# mayor acierto (73,1 % contra 70,5 % de `localizada`).
ESTRATEGIA_ELEGIDA: str = "completa"
