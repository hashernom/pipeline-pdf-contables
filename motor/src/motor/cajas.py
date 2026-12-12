"""Ubicación de cajas en PDF (respetando rotación), menciones sospechosas y textos de motivo."""

from __future__ import annotations

import math
import re
from collections import Counter
from decimal import Decimal, InvalidOperation

import pymupdf

from motor import verde_verificado as vv
from motor.catalogo import Campo
from motor.esquemas_app import Caja, MencionSospechosa
from motor.normalizar import texto_busqueda

_MAX_TOKENS_CITA = 25
_MARGEN_VENTANA = 6
_UMBRAL_VENTANA = 0.80
_TOL_BANDA_Y = 22.0
_PATRON_CODIGO_FILA = re.compile(r"^\d{3,5}[A-Za-z]?$")

_MOTIVOS_FIJOS: dict[str, str] = {
    "sin_valor": "El modelo no extrajo un valor para este campo.",
    "sin_cita": "Falta la cita literal del documento.",
    "cita_corta_insuficiente": "La cita es demasiado corta para comprobarse de forma automática.",
    "cita_corta_no_encontrada": "No se encontró la cita corta en el folio indicado.",
    "cita_entre_folios": "La cita quedó repartida entre dos folios; confirmar cuál folio aplica.",
    "sin_ubicacion": "No se pudo ubicar la cita dentro de su artículo en el folio.",
    "ica_no_nombrado": "El encabezado del artículo no nombra explícitamente el ICA.",
    "remision_generica": "El artículo remite de forma genérica a la ley sin enumerar actividades.",
    "generico_no_verificable": "Campo abierto (otra/otros) que requiere verificación humana.",
    "texto_libre": "Texto libre que requiere confirmación frente al acuerdo.",
    "generico_sin_cita_propia": "No trae una cita propia sino la cita general del bloque.",
    "texto_no_en_cita": "Las palabras del valor no aparecen completas en la cita.",
    "tarifa_sin_recalculo": "Las tarifas requieren revisión contra la tabla del acuerdo.",
    "tarifa_seccion_insegura": "La sección tiene filas dudosas en la tabla de tarifas.",
    "tarifa_seccion_sin_filas": "No se encontraron filas CIIU para esta sección en la tabla.",
    "tabla_invalida": "La tabla de tarifas no pasó la validación automática.",
    "fila_dudosa": "Alguna fila de la tabla presenta dudas.",
    "numero_sin_valor": "El campo numérico quedó vacío o en cero.",
    "numero_no_en_cita": "El número extraído no aparece con claridad en la cita.",
    "numero_sin_medir": "Valor numérico pendiente de confirmación humana.",
    "sin_concepto": "No hay regla automática de palabras clave para este campo.",
    "si_requiere_criterio": "El valor «sí» depende de una condición del criterio que debe revisar un humano.",
    "articulo_no_identificado": "No se identificó el encabezado del artículo citado.",
    "articulo_de_exenciones": "La cita viene de un artículo de exenciones y no de actividades no sujetas.",
    "articulo_de_otro_elemento": "El título del artículo citado corresponde a otro elemento del tributo.",
    "sin_soporte": "La cita no nombra los términos necesarios para respaldar el «sí».",
    "si_negado": "El término aparece en la cita dentro de una frase que lo niega o excluye.",
    "presencia_no": "El modelo indicó que el bloque no aparece; confirmar en el acuerdo.",
    "no_aplica": "El modelo marcó «no aplica»; confirmar si corresponde.",
    "campo_desconocido": "Campo no reconocido en el catálogo.",
    # Tabla de tarifas
    "fila_sin_codigo": "Fila sin código CIIU o de actividad.",
    "fila_no_aplica": "La tarifa está marcada como «no aplica».",
    "fila_sin_tarifa": "No se pudo leer la tarifa de esta fila.",
    "fila_varias_tarifas": "La fila tiene más de una tarifa posible; elegir la correcta.",
    "fila_sin_unidad": "La tabla no especifica la unidad de la tarifa (por mil o %); confirmar por lote.",
    "fila_tarifa_ilegible": "La tarifa leída está fuera de rango o no es numérica.",
    "fila_tarifa_cero": "La tarifa leída es cero.",
    "fila_codigo_repetido": "El código aparece repetido con tarifas distintas en la tabla.",
    "fila_orden_distinto": "La lectura de texto plano del folio no coincide con la tarifa leída en la fila.",
    "fila_unidad_no_por_mil": "La tarifa parece estar en unidad fija (UVT, salarios, pesos o tiempo) y no por mil.",
    "fila_sin_actividad": "No se pudo extraer la descripción de la actividad.",
    "fila_actividad_distinta": "La descripción extraída difiere del texto plano entre códigos.",
    "fila_actividad_incompleta": "La descripción parece cortada al final o continúa en la página siguiente.",
    "sin_paginas": "No se encontraron páginas candidatas para tabla de tarifas.",
    "sin_tabla": "No se detectó una tabla de tarifas con estructura legible.",
    "tabla_no_digital": "Parte de la tabla está en páginas escaneadas o sin texto digital.",
    "requiere_ocr": "El documento no tiene texto digital legible y requiere OCR previo.",
}

_ESTADOS_CITA: dict[str, str] = {
    "no_encontrada": "no encontrada en el documento",
    "pagina_desplazada": "aparece en otro folio distinto al citado",
    "pagina_ambigua": "el folio citado es ambiguo",
    "sin_texto": "el folio citado no tiene texto digital",
    "no_verificable": "demasiado corta para verificarse",
    "pagina_invalida": "el folio citado no existe en el documento",
}


def _rect_a_caja(page: pymupdf.Page, rect: pymupdf.Rect) -> Caja:
    """Convierte un `Rect` de coordenadas sin rotar al espacio rotado visible (PDF.js scale=1)."""
    r = rect * page.rotation_matrix if page.rotation else rect
    r = r.normalize()
    return Caja(
        x=round(r.x0, 2),
        y=round(r.y0, 2),
        w=round(r.width, 2),
        h=round(r.height, 2),
    )


def _unir_rects(rects: list[pymupdf.Rect]) -> pymupdf.Rect:
    union = pymupdf.Rect(rects[0])
    for rect in rects[1:]:
        union |= rect
    return union


def _palabras_normalizadas(page: pymupdf.Page) -> list[tuple[str, pymupdf.Rect]]:
    """Lista plana `(token, rect)` desde `page.get_text("words")`, uniendo guiones de fin de línea."""
    words = page.get_text("words")
    salida: list[tuple[str, pymupdf.Rect]] = []
    i = 0
    while i < len(words):
        w = words[i]
        palabra = w[4]
        rect = pymupdf.Rect(w[:4])
        if (
            palabra.endswith("-")
            and len(palabra) >= 2
            and palabra[-2].isalpha()
            and i + 1 < len(words)
        ):
            nw = words[i + 1]
            if nw[5:7] != w[5:7] and nw[4][:1].isalpha():
                combinada = palabra[:-1] + nw[4]
                rect_comb = rect | pymupdf.Rect(nw[:4])
                for tok in texto_busqueda(combinada).split():
                    salida.append((tok, rect_comb))
                i += 2
                continue
        for tok in texto_busqueda(palabra).split():
            salida.append((tok, rect))
        i += 1
    return salida


def _lcs_tabla(objetivo: list[str], ventana: list[str]) -> list[list[int]]:
    m, k = len(objetivo), len(ventana)
    dp = [[0] * (k + 1) for _ in range(m + 1)]
    for i in range(m):
        oi = objetivo[i]
        fila_prev = dp[i]
        fila_act = dp[i + 1]
        for j in range(k):
            if oi == ventana[j]:
                fila_act[j + 1] = fila_prev[j] + 1
            else:
                fila_act[j + 1] = max(fila_prev[j + 1], fila_act[j])
    return dp


def _lcs_indices(objetivo: list[str], ventana: list[str]) -> list[int]:
    """Índices emparejados en `ventana` siguiendo el orden de `objetivo`."""
    dp = _lcs_tabla(objetivo, ventana)
    i, j = len(objetivo), len(ventana)
    indices: list[int] = []
    while i > 0 and j > 0:
        if objetivo[i - 1] == ventana[j - 1]:
            indices.append(j - 1)
            i -= 1
            j -= 1
        elif dp[i - 1][j] >= dp[i][j - 1]:
            i -= 1
        else:
            j -= 1
    indices.reverse()
    return indices


def caja_cita(page: pymupdf.Page, texto: str) -> Caja | None:
    """Ubica `texto` en `page` y devuelve su caja en coordenadas rotadas visibles."""
    objetivo = texto_busqueda(texto or "").split()[:_MAX_TOKENS_CITA]
    if not objetivo:
        return None
    palabras_pag = _palabras_normalizadas(page)
    if not palabras_pag:
        return None

    pag_toks = [t for t, _ in palabras_pag]
    n = len(objetivo)
    if len(pag_toks) >= n:
        for i in range(len(pag_toks) - n + 1):
            if pag_toks[i : i + n] == objetivo:
                rects = [r for _, r in palabras_pag[i : i + n]]
                return _rect_a_caja(page, _unir_rects(rects))

    win_len = min(n + _MARGEN_VENTANA, len(palabras_pag))
    obj_counts = Counter(objetivo)
    min_hits = math.ceil(_UMBRAL_VENTANA * n)
    win_counts = Counter(pag_toks[:win_len])

    mejor_clave: tuple[float, int] | None = None
    mejor_indices: list[int] | None = None

    for start in range(len(palabras_pag) - win_len + 1):
        if start > 0:
            saliente = pag_toks[start - 1]
            entrante = pag_toks[start + win_len - 1]
            win_counts[saliente] -= 1
            win_counts[entrante] += 1
        bolsa = sum(min(c, win_counts[t]) for t, c in obj_counts.items())
        if bolsa < min_hits:
            continue
        ventana_toks = pag_toks[start : start + win_len]
        dp = _lcs_tabla(objetivo, ventana_toks)
        lcs = dp[n][win_len]
        frac = lcs / n
        if frac < _UMBRAL_VENTANA:
            continue
        # Recorta bordes de la ventana para obtener el tramo más ajustado con igual LCS
        l_idx, r_idx = 0, win_len - 1
        while l_idx < r_idx and _lcs_tabla(objetivo, ventana_toks[l_idx + 1 : r_idx + 1])[n][r_idx - l_idx] == lcs:
            l_idx += 1
        while r_idx > l_idx and _lcs_tabla(objetivo, ventana_toks[l_idx:r_idx])[n][r_idx - l_idx] == lcs:
            r_idx -= 1
        span = r_idx - l_idx
        clave = (frac, -span)
        if mejor_clave is None or clave > mejor_clave:
            mejor_clave = clave
            locales = _lcs_indices(objetivo, ventana_toks[l_idx : r_idx + 1])
            mejor_indices = [start + l_idx + k for k in locales]

    if not mejor_indices:
        return None
    rects = [palabras_pag[idx][1] for idx in mejor_indices]
    return _rect_a_caja(page, _unir_rects(rects))


def _limpio_token(t: str) -> str:
    return t.strip("().;:,")


def _decimal_opcional(texto: str) -> Decimal | None:
    try:
        return Decimal(texto.replace(",", "."))
    except (InvalidOperation, AttributeError):
        return None


def _coincide_tarifa(palabra: str, tar_limpia: str, tar_tokens: set[str]) -> bool:
    if not tar_limpia:
        return False
    p_norm = _limpio_token(palabra).rstrip("%‰").replace(",", ".")
    t_norm = tar_limpia.replace(",", ".")
    if p_norm == t_norm:
        return True
    dp, dt = _decimal_opcional(p_norm), _decimal_opcional(t_norm)
    if dp is not None and dt is not None and dp == dt:
        return True
    return bool(tar_tokens and set(texto_busqueda(palabra).split()) & tar_tokens)


def _y_centro(w: tuple) -> float:
    return (w[1] + w[3]) / 2


def caja_fila_tarifa(
    page: pymupdf.Page, codigo: str, actividad: str, tarifa: str
) -> Caja | None:
    """Ubica la banda horizontal de una fila de tabla de tarifas por código, actividad y tarifa."""
    cod_limpio = (codigo or "").strip()
    if not cod_limpio:
        return caja_cita(page, actividad) if (actividad or "").strip() else None

    words = page.get_text("words")
    if not words:
        return None

    cands = [i for i, w in enumerate(words) if _limpio_token(w[4]) == cod_limpio]
    if not cands:
        return None

    act_tokens = set(texto_busqueda(actividad or "").split())
    act_fuertes = {t for t in act_tokens if len(t) >= 3} or act_tokens
    tar_limpia = (tarifa or "").strip()
    tar_tokens = set(texto_busqueda(tar_limpia).split())

    if len(cands) == 1:
        idx_cod = cands[0]
    else:
        mejor_puntaje = -1
        idx_cod = cands[0]
        for idx in cands:
            y_c = _y_centro(words[idx])
            puntaje = 0
            for w in words:
                if abs(_y_centro(w) - y_c) <= _TOL_BANDA_Y:
                    w_toks = set(texto_busqueda(w[4]).split())
                    puntaje += len(w_toks & act_fuertes)
                    if _coincide_tarifa(w[4], tar_limpia, tar_tokens):
                        puntaje += 2
            if puntaje > mejor_puntaje:
                mejor_puntaje = puntaje
                idx_cod = idx

    w_cod = words[idx_cod]
    y_cod = _y_centro(w_cod)
    h_cod = max(w_cod[3] - w_cod[1], 8.0)
    x_cod = w_cod[0]
    tol_linea = max(4.0, 0.5 * h_cod)

    # Agrupar palabras dentro de ±22pt por línea visual para no invadir filas vecinas
    cercanas = [w for w in words if abs(_y_centro(w) - y_cod) <= _TOL_BANDA_Y]
    cercanas.sort(key=lambda w: (_y_centro(w), w[0]))
    lineas_vis: list[list[tuple]] = []
    for w in cercanas:
        yc = _y_centro(w)
        if lineas_vis and abs(yc - _y_centro(lineas_vis[-1][0])) <= tol_linea:
            lineas_vis[-1].append(w)
        else:
            lineas_vis.append([w])

    # Índice de la línea visual del código
    pos_cod = min(
        range(len(lineas_vis)),
        key=lambda k: min(abs(_y_centro(w) - y_cod) for w in lineas_vis[k]),
    )
    seleccionadas: list[pymupdf.Rect] = [pymupdf.Rect(w_cod[:4])]
    for w in lineas_vis[pos_cod]:
        if w[0] >= x_cod - 10:
            seleccionadas.append(pymupdf.Rect(w[:4]))

    def _tiene_otro_codigo(linea: list[tuple]) -> bool:
        for w in linea:
            if abs(w[0] - x_cod) <= 12 and _PATRON_CODIGO_FILA.match(_limpio_token(w[4])):
                if _limpio_token(w[4]) != cod_limpio or abs(_y_centro(w) - y_cod) > tol_linea:
                    return True
        return False

    def _coincide_fila(linea: list[tuple]) -> bool:
        for w in linea:
            if _coincide_tarifa(w[4], tar_limpia, tar_tokens):
                return True
            if set(texto_busqueda(w[4]).split()) & act_fuertes:
                return True
        return False

    # Caminar hasta 2 líneas contiguas hacia abajo y 1 hacia arriba sin cruzar otro código
    for paso, tope in ((1, 2), (-1, 1)):
        contiguas = 0
        k = pos_cod + paso
        while 0 <= k < len(lineas_vis) and contiguas < tope:
            linea = lineas_vis[k]
            if _tiene_otro_codigo(linea):
                break
            if not _coincide_fila(linea):
                break
            for w in linea:
                if w[0] >= x_cod - 10:
                    seleccionadas.append(pymupdf.Rect(w[:4]))
            contiguas += 1
            k += paso

    return _rect_a_caja(page, _unir_rects(seleccionadas))


def mencion_sospechosa(
    doc_vv: vv.Documento,
    campo: Campo,
    hoja: str,
    pdf: pymupdf.Document,
) -> MencionSospechosa | None:
    """Primera mención válida del concepto en artículos del ICA (mismos filtros que `concepto_en_ica`)."""
    filtrar = hoja not in vv.HOJAS_SIN_NEGACION
    alternativas = vv.concepto_ausencia(campo)
    for i in vv.apariciones(alternativas, doc_vv.palabras, vv.VENTANA_AUSENCIA, doc_vv.posiciones):
        li = doc_vv.linea_de_palabra[i]
        if doc_vv.tributo_de_linea[li] is not None:
            continue
        if filtrar and vv.NEGACION_EN_AUSENCIA and vv._negada(doc_vv.palabras, i):
            continue
        if (
            filtrar
            and vv.EXCLUSION_EN_AUSENCIA
            and vv._TITULO_EXCLUSION.search(doc_vv.titulo_de_linea[li])
        ):
            continue
        if vv.TRAMITE_EN_AUSENCIA and vv.es_titulo_tramite(doc_vv.titulo_de_linea[li]):
            continue
        folio = doc_vv.lineas[li].pagina
        partes = [
            doc_vv.lineas[j].crudo.strip()
            for j in range(max(0, li - 1), min(len(doc_vv.lineas), li + 2))
            if doc_vv.lineas[j].pagina == folio and doc_vv.lineas[j].crudo.strip()
        ]
        extracto = " ".join(partes)
        caja = (
            caja_cita(pdf[folio - 1], doc_vv.lineas[li].crudo)
            if 1 <= folio <= pdf.page_count
            else None
        )
        return MencionSospechosa(folio=folio, extracto=extracto, caja=caja)
    return None


def _traducir_uno(codigo: str) -> str:
    if ":" in codigo:
        base, param = codigo.split(":", 1)
        param = param.strip()
        if base == "concepto_en_documento":
            return f"El término aparece en el folio {param}; revisar si aplica."
        if base == "otro_tributo":
            return f"La cita pertenece a otro tributo ({param.replace('_', ' ')})."
        if base == "fila_otro_tributo":
            return f"La fila está ubicada en un artículo de otro tributo ({param.replace('_', ' ')})."
        if base == "cita_no_verificada":
            estado = _ESTADOS_CITA.get(param, param.replace("_", " "))
            return f"La cita no se pudo verificar ({estado})."
        if base == "tarifa_recalculo_distinto":
            return f"La tarifa recalculada desde la tabla ({param} por mil) no coincide con el valor extraído."
        return f"{base.replace('_', ' ').capitalize()} ({param.replace('_', ' ')})."
    if codigo in _MOTIVOS_FIJOS:
        return _MOTIVOS_FIJOS[codigo]
    return codigo.replace("_", " ").capitalize() + "."


def explicar_motivo(motivo_codigo: str) -> str:
    """Traduce uno o varios códigos de motivo separados por `;` a español claro."""
    if not motivo_codigo or not motivo_codigo.strip():
        return ""
    partes = [p.strip() for p in motivo_codigo.split(";") if p.strip()]
    return " · ".join(_traducir_uno(p) for p in partes)
