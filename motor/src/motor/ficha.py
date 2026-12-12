"""Orquestador de procesamiento de un único PDF hacia `ResultadoFicha`."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

import pymupdf

from motor import config, inventario, localizar, tabla_tarifas
from motor import verde_verificado as vv
from motor.cajas import caja_cita, caja_fila_tarifa, explicar_motivo, mencion_sospechosa
from motor.catalogo import Bloque, Campo, Catalogo, cargar_yaml
from motor.esquemas_app import (
    BloqueError,
    CampoFicha,
    DiagnosticoPdf,
    EventoProgreso,
    FilaTarifa,
    PaginaInfo,
    ResultadoFicha,
    TablaTarifasResumen,
)
from motor.extractor import extraer_bloque
from motor.llm import Cliente
from motor.muestras import Ejemplo
from motor.normalizar import texto_busqueda

_SIN_CLAVE_MSG = "No hay clave API configurada (OPENCODE_GO_API_KEY o DEEPSEEK_API_KEY)."


def cargar_ejemplos_produccion(
    ruta: Path = config.EJEMPLOS_PRODUCCION,
) -> dict[str, list[Ejemplo]]:
    """Carga los ejemplos congelados de producción desde JSON."""
    raw = json.loads(Path(ruta).read_text(encoding="utf-8"))
    return {
        bloque_key: [
            Ejemplo(
                sha256=item["sha256"],
                cita=item["cita"],
                valores=dict(item["valores"]),
            )
            for item in lista
        ]
        for bloque_key, lista in raw.items()
    }


def diagnosticar_pdf(
    pdf_path: Path,
) -> tuple[DiagnosticoPdf, list[PaginaInfo], dict[int, str | None]]:
    """Compuerta de entrada: clasifica páginas, extrae texto útil y detecta menciones de ICA."""
    conteos = {
        "digital": 0,
        "capa_ocr": 0,
        "texto_corrupto": 0,
        "escaneada": 0,
        "vacia": 0,
    }
    paginas_info: list[PaginaInfo] = []
    paginas: dict[int, str | None] = {}

    with pymupdf.open(pdf_path) as doc:
        total = doc.page_count
        for i in range(total):
            page = doc[i]
            n = i + 1
            tipo, chars, _, _, _ = inventario.tipo_pagina(page)
            conteos[tipo] += 1
            paginas_info.append(PaginaInfo(n=n, tipo=tipo, chars=chars))
            paginas[n] = page.get_text() if tipo in ("digital", "capa_ocr") else None

    texto_util = " ".join(texto_busqueda(t) for t in paginas.values() if t)
    menciones_ica = len(re.findall(r"\bindustria (?:y|e) comercio\b", texto_util))
    parece_ica = menciones_ica >= 3

    con_contenido = (
        conteos["digital"]
        + conteos["capa_ocr"]
        + conteos["texto_corrupto"]
        + conteos["escaneada"]
    )
    if conteos["digital"] + conteos["capa_ocr"] == 0:
        estado = "requiere_ocr"
    elif (
        conteos["escaneada"] == 0
        and conteos["texto_corrupto"] == 0
        and conteos["capa_ocr"] == 0
    ) or (
        con_contenido > 0
        and conteos["digital"] / con_contenido >= 0.90
        and conteos["escaneada"] == 0
    ):
        estado = "apto"
    else:
        estado = "parcial"

    diag = DiagnosticoPdf(
        estado=estado,
        paginas_total=total,
        digital=conteos["digital"],
        capa_ocr=conteos["capa_ocr"],
        texto_corrupto=conteos["texto_corrupto"],
        escaneada=conteos["escaneada"],
        vacia=conteos["vacia"],
        menciones_ica=menciones_ica,
        parece_ica=parece_ica,
    )
    return diag, paginas_info, paginas


def localizar_paginas_tarifas(
    paginas: dict[int, str | None], digitales: set[int]
) -> list[int]:
    """Identifica folios digitales candidatos a contener la tabla de tarifas de ICA."""
    doc_vv = vv.documento(paginas)
    lineas_por_pag: dict[int, list[int]] = {}
    for li, linea in enumerate(doc_vv.lineas):
        lineas_por_pag.setdefault(linea.pagina, []).append(li)

    paginas_ajenas = {
        p
        for p, lis in lineas_por_pag.items()
        if lis and all(doc_vv.tributo_de_linea[li] is not None for li in lis)
    }

    candidatas = [
        p
        for p in sorted(digitales)
        if p not in paginas_ajenas and localizar.parece_tabla_tarifas(paginas.get(p))
    ]
    if candidatas:
        return candidatas

    respaldo: list[int] = []
    for p in sorted(digitales):
        if p in paginas_ajenas:
            continue
        t_norm = texto_busqueda(paginas.get(p) or "")
        if "tarifa" in t_norm and (
            re.search(r"\bica\b", t_norm) is not None
            or "industria y comercio" in t_norm
            or "industria e comercio" in t_norm
        ):
            respaldo.append(p)
    return respaldo


def _entero(valor: str | int | None) -> int | None:
    if valor is None:
        return None
    if isinstance(valor, int):
        return valor if valor >= 1 else None
    m = re.search(r"\d+", str(valor))
    if not m:
        return None
    n = int(m.group(0))
    return n if n >= 1 else None


def _extraer_campos_bloque(
    bloque: Bloque,
    paginas: dict[int, str | None],
    cliente: Cliente,
    ejemplos_bloque: list[Ejemplo],
    sha256: str,
) -> list[tuple[CampoFicha, Campo | None]]:
    ext = extraer_bloque(
        bloque,
        paginas,
        cliente,
        ejemplos_bloque,
        [],
        estrategia="completa",
        sha256=sha256,
    )
    campos_por_key = {c.key: c for c in bloque.campos}
    salida: list[tuple[CampoFicha, Campo | None]] = []
    for rc in ext.campos:
        campo_obj = campos_por_key.get(rc.campo_key)
        folio = rc.pagina_valor_encontrada or _entero(rc.pagina)
        cf = CampoFicha(
            key=rc.campo_key,
            hoja=bloque.hoja,
            bloque_key=bloque.key,
            bloque_nombre=bloque.nombre,
            nombre=(
                campo_obj.nombre
                if campo_obj is not None
                else f"Presencia de {bloque.nombre}"
            ),
            tipo=campo_obj.tipo if campo_obj is not None else "si_no",
            criterio=(
                campo_obj.criterio
                if campo_obj is not None
                else bloque.criterio_presencia
            ),
            valor=rc.valor,
            semaforo=rc.semaforo_valor,  # type: ignore[arg-type]
            motivo_codigo=rc.motivo_valor,
            motivo_texto=explicar_motivo(rc.motivo_valor),
            articulo=ext.articulo,
            folio=folio,
            cita=rc.cita,
        )
        salida.append((cf, campo_obj))
    return salida


def procesar_pdf(
    pdf_path: Path,
    archivo: str,
    doc_id: str,
    sha256: str,
    cliente: Cliente | None = None,
    on_progreso: Callable[[EventoProgreso], None] | None = None,
    solo_bloques: set[str] | None = None,
    previo: ResultadoFicha | None = None,
    catalogo_obj: Catalogo | None = None,
    ejemplos_prod: dict[str, list[Ejemplo]] | None = None,
) -> ResultadoFicha:
    """Procesa un PDF de acuerdo municipal: compuerta, bloques ICA, tabla de tarifas y cajas."""

    def emitir(
        etapa: str,
        mensaje: str,
        actual: int = 0,
        total: int = 0,
        estado: str = "en_curso",
    ) -> None:
        if on_progreso is not None:
            on_progreso(
                EventoProgreso(
                    etapa=etapa,
                    mensaje=mensaje,
                    actual=actual,
                    total=total,
                    estado=estado,  # type: ignore[arg-type]
                )
            )

    creado_en = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    cat = catalogo_obj or cargar_yaml(config.CATALOGO)
    ejemplos = (
        ejemplos_prod if ejemplos_prod is not None else cargar_ejemplos_produccion()
    )

    emitir("diagnostico", "Analizando calidad de texto del PDF...", actual=0, total=1)
    diag, paginas_info, paginas = diagnosticar_pdf(pdf_path)

    if diag.estado == "requiere_ocr":
        emitir("listo", "El documento requiere OCR previo.", actual=1, total=1, estado="listo")
        return ResultadoFicha(
            id=doc_id,
            sha256=sha256,
            archivo=archivo,
            creado_en=creado_en,
            diagnostico=diag,
            paginas=paginas_info,
            campos=[],
            bloques_error=[],
            tabla_tarifas=TablaTarifasResumen(motivo="requiere_ocr"),
        )

    bloques_objetivo = [b for b in cat.bloques if b.hoja in config.HOJAS_FICHA_APP]
    bloques_a_correr = [
        b
        for b in bloques_objetivo
        if solo_bloques is None or b.key in solo_bloques
    ]

    campos_previos: list[CampoFicha] = []
    errores_previos: list[BloqueError] = []
    if previo is not None and solo_bloques is not None:
        campos_previos = [
            c for c in previo.campos if c.bloque_key not in solo_bloques
        ]
        errores_previos = [
            e for e in previo.bloques_error if e.bloque_key not in solo_bloques
        ]

    nuevos_campos: list[tuple[CampoFicha, Campo | None]] = []
    nuevos_errores: list[BloqueError] = []
    total_bloques = len(bloques_a_correr)

    if cliente is None:
        emitir(
            "bloques",
            "Sin clave API: no se ejecutó la extracción de bloques LLM.",
            actual=0,
            total=total_bloques,
        )
        for bloque in bloques_a_correr:
            nuevos_errores.append(
                BloqueError(
                    bloque_key=bloque.key,
                    bloque_nombre=bloque.nombre,
                    detalle=_SIN_CLAVE_MSG,
                )
            )
    else:
        emitir(
            "bloques",
            f"Extrayendo bloques de la ficha (0/{total_bloques})...",
            actual=0,
            total=total_bloques,
        )
        for idx, bloque in enumerate(bloques_a_correr, 1):
            try:
                nuevos_campos.extend(
                    _extraer_campos_bloque(
                        bloque,
                        paginas,
                        cliente,
                        ejemplos.get(bloque.key, []),
                        sha256,
                    )
                )
            except Exception as exc:  # noqa: BLE001 — un bloque fallido no aborta el resto
                nuevos_errores.append(
                    BloqueError(
                        bloque_key=bloque.key,
                        bloque_nombre=bloque.nombre,
                        detalle=str(exc) or type(exc).__name__,
                    )
                )
            emitir(
                "bloques",
                f"Bloque {bloque.nombre} ({idx}/{total_bloques})",
                actual=idx,
                total=total_bloques,
            )

    emitir("tarifas", "Localizando y verificando tabla de tarifas...", actual=0, total=1)
    reusar_tabla = (
        previo is not None
        and solo_bloques is not None
        and (
            bool(previo.tabla_tarifas.paginas)
            or bool(previo.tabla_tarifas.filas)
            or bool(previo.tabla_tarifas.motivo)
        )
    )
    if reusar_tabla:
        assert previo is not None
        tabla_resumen = previo.tabla_tarifas
        filas_tarifa_nuevas = False
    else:
        digitales = {p.n for p in paginas_info if p.tipo == "digital"}
        paginas_tarifas = localizar_paginas_tarifas(paginas, digitales)
        textos = {k: v or "" for k, v in paginas.items()}
        tabla = tabla_tarifas.tabla_verificada(
            pdf_path, paginas_tarifas, digitales, textos
        )
        filas_tarifa = [
            FilaTarifa(
                id=f"f{f.folio}-{idx}",
                folio=f.folio,
                codigo=f.codigo,
                actividad=f.actividad,
                tarifa_por_mil=f.tarifa_por_mil,
                semaforo=f.semaforo,  # type: ignore[arg-type]
                motivo_codigo=f.motivo,
                motivo_texto=explicar_motivo(f.motivo),
            )
            for idx, f in enumerate(tabla.filas)
        ]
        tabla_resumen = TablaTarifasResumen(
            paginas=list(tabla.paginas),
            motivo=tabla.motivo,
            filas=filas_tarifa,
            filas_sin_unidad=sum(
                1 for f in tabla.filas if f.motivo == "fila_sin_unidad"
            ),
            folio_encabezado=tabla.paginas[0] if tabla.paginas else None,
        )
        filas_tarifa_nuevas = bool(tabla_resumen.filas)

    emitir("cajas", "Calculando cajas y menciones en el PDF...", actual=0, total=1)
    if nuevos_campos or filas_tarifa_nuevas:
        doc_vv: vv.Documento | None = None
        with pymupdf.open(pdf_path) as pdf:
            for cf, campo_obj in nuevos_campos:
                if cf.cita and cf.folio is not None and 1 <= cf.folio <= pdf.page_count:
                    cf.caja = caja_cita(pdf[cf.folio - 1], cf.cita)
                if (
                    campo_obj is not None
                    and "concepto_en_documento" in cf.motivo_codigo
                ):
                    if doc_vv is None:
                        doc_vv = vv.documento(paginas)
                    cf.mencion = mencion_sospechosa(doc_vv, campo_obj, cf.hoja, pdf)
            if filas_tarifa_nuevas:
                for fila in tabla_resumen.filas:
                    if 1 <= fila.folio <= pdf.page_count:
                        fila.caja = caja_fila_tarifa(
                            pdf[fila.folio - 1],
                            fila.codigo,
                            fila.actividad,
                            fila.tarifa_por_mil,
                        )

    orden_bloques = {b.key: i for i, b in enumerate(bloques_objetivo)}
    orden_campos: dict[str, int] = {}
    for b in bloques_objetivo:
        idx_c = 0
        if b.presencia_key:
            orden_campos[b.presencia_key] = idx_c
            idx_c += 1
        for c in b.campos:
            orden_campos[c.key] = idx_c
            idx_c += 1

    todos_campos = campos_previos + [cf for cf, _ in nuevos_campos]
    todos_campos.sort(
        key=lambda c: (
            orden_bloques.get(c.bloque_key, 999),
            orden_campos.get(c.key, 999),
        )
    )
    todos_errores = errores_previos + nuevos_errores
    todos_errores.sort(key=lambda e: orden_bloques.get(e.bloque_key, 999))

    emitir("listo", "Procesamiento finalizado.", actual=1, total=1, estado="listo")
    return ResultadoFicha(
        id=doc_id,
        sha256=sha256,
        archivo=archivo,
        creado_en=creado_en,
        diagnostico=diag,
        paginas=paginas_info,
        campos=todos_campos,
        bloques_error=todos_errores,
        tabla_tarifas=tabla_resumen,
    )
