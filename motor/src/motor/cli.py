"""Punto de entrada de la línea de comandos del motor.

Cada subcomando ejecuta un paso del pipeline; `todo` los encadena.
"""

import argparse
import sys

from motor import config

SUBCOMANDOS = {
    "inventario": "Construye el inventario de fuentes.",
    "corpus": "Extrae el corpus de texto de los PDF.",
    "matriz": "Procesa la matriz de investigación.",
    "identidad": "Resuelve la identidad de municipios y departamentos.",
    "catalogo": "Valida el catálogo de variables.",
    "extraer": "Extrae los bloques de la matriz con el modelo.",
    "localizar-eval": "Mide sin modelo si la localización incluye la página de oro (ajuste).",
    "evaluar": "Evalúa las extracciones contra el set de oro y escribe el informe.",
    "semaforo": "Recalcula el semáforo estricto sobre las extracciones existentes (sin modelo).",
    "verde-valor": "Semáforo por valor sobre una extracción existente (sin modelo).",
    "tabla-tarifas": "Tabla de tarifas verificada fila por fila desde el PDF (sin modelo).",
    "evaluar-valor": "Precisión y cobertura del semáforo por valor contra el oro corregido.",
    "revision-verdes-armar": "Lista ciega de verdes de un holdout (con --base: solo el delta, por estrato).",
    "revision-verdes-medir": "Precisión del verde (Wilson, regla de 3); con --a y --b, dos revisores.",
    "diagnostico": "Paso 0 del Hito 2: cobertura y motivos de amarillo por grupo (informe .md).",
    "revision-armar": "Arma la lista de revisión ciega del grupo de prueba (sin datos del modelo).",
    "revision-fusionar": "Valida y fusiona la revisión ciega llenada al overlay del oro.",
    "exportar-ejemplos": "Congela los ejemplos de producción desde el set de oro.",
    "verificar": "Verifica citas y valores contra la fuente.",
    "servir": "Inicia el servidor HTTP local de la aplicación web.",
    "todo": "Ejecuta el pipeline completo.",
}


def _inventario() -> None:
    from motor import inventario

    inventario.generar(config.FUENTE, config.INVENTARIO)


def _corpus() -> None:
    from motor import corpus

    corpus.construir(config.INVENTARIO / "pdfs.csv", config.CORPUS)


def _matriz() -> None:
    from motor import matriz

    matriz.escribir_larga(config.ORO)


def _identidad() -> None:
    from motor import identidad

    identidad.escribir_documentos(config.ORO)


def _catalogo(enriquecer: bool = False) -> None:
    import openpyxl

    from motor import catalogo, llm, muestras

    wb = openpyxl.load_workbook(config.MATRIZ, data_only=True)
    cat = catalogo.generar(wb, config.HOJAS_ALCANCE)
    if config.CATALOGO.exists():
        cat = catalogo.fusionar(cat, catalogo.cargar_yaml(config.CATALOGO))
    if enriquecer:
        csv_oro = config.ORO / "set_de_oro.csv"
        ruta_part = config.EXTRACCION / "particion.csv"
        if ruta_part.exists():
            part = muestras.leer_particion(ruta_part)
        else:
            part = muestras.particion(csv_oro)
            muestras.escribir_particion(part, ruta_part)
        refs, _ = muestras.referencias(csv_oro)
        cat = catalogo.enriquecer(cat, refs, part, llm.Cliente(config.EXTRACCION / "cache"))
    catalogo.guardar_yaml(cat, config.CATALOGO)
    catalogo.cargar_yaml(config.CATALOGO)
    catalogo.exportar_excel(cat, config.INFORMES / "catalogo-borrador.xlsx")


def _extraer(grupo: str, estrategia: str, limite: int | None, si: bool,
             segundo_intento: bool = False) -> int:
    import os
    import sys

    from motor import catalogo, corrida, llm, muestras

    try:
        nombre_prov = config.proveedor()
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 4
    prov = config.PROVEEDORES[nombre_prov]
    if not os.environ.get(prov["clave"]):
        print(f"Falta la variable de entorno {prov['clave']} (proveedor {nombre_prov}). "
              "Defínela antes de extraer; no se estimó ni se corrió nada.", file=sys.stderr)
        return 4
    print(f"Proveedor: {nombre_prov} ({prov['modelo']}).")
    ruta_part = config.EXTRACCION / "particion.csv"
    if not ruta_part.exists():
        muestras.escribir_particion(muestras.particion(config.ORO / "set_de_oro.csv"), ruta_part)
    part = muestras.leer_particion(ruta_part)
    shas = corrida.documentos_objetivo(grupo, part)
    if limite is not None:
        shas = shas[:limite]
    cliente = llm.Cliente(config.EXTRACCION / "cache")
    est = corrida.estimar_detalle(shas, catalogo.cargar_yaml(config.CATALOGO), estrategia, cliente)
    estimado = est.costo_usd
    print(f"Documentos: {est.documentos}. De caché: {est.documentos_cache} documentos "
          f"completos ({est.bloques_cache} de {est.bloques} bloques). "
          f"Costo estimado de lo nuevo: {estimado:.2f} USD.")
    if segundo_intento:
        if estrategia != "completa":
            print("El segundo intento para rojos solo aplica a la estrategia completa; "
                  "se ignora.")
            segundo_intento = False
        else:
            extra, usd = corrida.estimar_segundo_intento(
                shas, catalogo.cargar_yaml(config.CATALOGO), estrategia,
                config.EXTRACCION / f"extracciones_{grupo}_{estrategia}.csv")
            estimado += usd
            print(f"Segundo intento para rojos: hasta {extra} llamadas extra (2 por cada bloque que el "
                  f"modelo dio por no encontrado en la extracción vigente: la re-pregunta y un "
                  f"reintento de cita), techo de {usd:.2f} "
                  f"USD. Total estimado: {estimado:.2f} USD.")
    if prov["tope_usd"] and estimado > config.TOPE_USD_CORRIDA:
        print(f"El costo estimado ({estimado:.2f} USD) supera el tope de "
              f"{config.TOPE_USD_CORRIDA:.2f} USD por corrida. No se ejecutó nada.",
              file=sys.stderr)
        return 2
    if not si and input("¿Continuar? [s/N] ").strip().lower() not in ("s", "si", "sí"):
        print("Corrida cancelada.")
        return 1
    try:
        corrida.correr(grupo, estrategia, limite, cliente, config.EXTRACCION, segundo_intento)
    except corrida.CorridaFallida as exc:
        print(f"{exc} No se escribió el CSV.", file=sys.stderr)
        return 3
    return 0


def _evaluar() -> None:
    import json

    from motor import catalogo, evaluacion, informe_extraccion, muestras, oro_correcciones, revision_oro, rojos

    cat = catalogo.cargar_yaml(config.CATALOGO)
    csv_oro = config.ORO / "set_de_oro.csv"
    correcciones = (oro_correcciones.cargar(config.CORRECCIONES_ORO,
                                            oro_correcciones.reglas_de_criterios())
                    if config.CORRECCIONES_ORO.exists() else [])
    shas_corregidos = {c.sha256 for c in correcciones}
    resultados, costo, corregidos, ajustados = {}, {}, {}, {}
    for ruta in sorted(config.EXTRACCION.glob("extracciones_*.csv")):
        nombre = ruta.stem.removeprefix("extracciones_")
        grupo_corrida, _, estrategia = nombre.partition("_")
        for g in ("prueba", "ajuste"):
            if grupo_corrida not in (g, "todos"):
                continue
            if grupo_corrida == "todos" and f"{g}_{estrategia}" in resultados:
                continue  # la corrida propia del grupo manda sobre la del grupo "todos"
            res = evaluacion.evaluar(ruta, csv_oro, g, cat)
            if res["total"].bloques_encontrados or res["total"].bloques_ref:
                resultados[f"{g}_{estrategia}"] = res
                grupo_shas = {f["sha256"] for f in evaluacion._leer(ruta) if f["grupo"] == g}
                if shas_corregidos & grupo_shas:  # solo los grupos que tienen correcciones
                    registro: list[dict] = []
                    corregidos[f"{g}_{estrategia}"] = evaluacion.evaluar(
                        ruta, csv_oro, g, cat, correcciones, registro=registro)
                    log = config.CATALOGO.parent / f"oro_revision_{g}.csv"
                    if log.exists():
                        filas = revision_oro.cargar_revision(log)
                        k, n = revision_oro.tasa_acuerdo(filas)
                        aj = revision_oro.ajustar(registro, revision_oro.claves_revisadas(filas),
                                                  k, n)
                        if aj:
                            ajustados[f"{g}_{estrategia}"] = (aj, k, n)
            resumen = config.EXTRACCION / f"resumen_{nombre}.json"
            if g == grupo_corrida and resumen.exists():
                costo[f"{g}_{estrategia}"] = json.loads(resumen.read_text(encoding="utf-8"))
    ruta_part = config.EXTRACCION / "particion.csv"
    sin_ejemplos: list[str] = []
    if ruta_part.exists():
        part = muestras.leer_particion(ruta_part)
        refs, _ = muestras.referencias(csv_oro)
        sin_ejemplos = [b.key for b in cat.bloques if not muestras.ejemplos(refs, part, b.key)]
    reporte_rojos = None
    ruta_todos = config.EXTRACCION / "extracciones_todos_completa.csv"
    ruta_corpus = config.CORPUS / "corpus.csv"
    if ruta_todos.exists() and ruta_corpus.exists():
        reporte = rojos.clasificar(ruta_todos, ruta_corpus)
        rojos.escribir_csv(reporte, config.EXTRACCION / "rojos_todos_completa.csv")
        reporte_rojos = ("todos_completa", reporte)
    destino = informe_extraccion.escribir(
        resultados, costo, informe_extraccion.criterios_catalogo(cat),
        config.INFORMES / "extraccion-piloto.md", sin_ejemplos, reporte_rojos, corregidos,
        ajustados)
    print(f"Informe: {destino}")


def _semaforo(archivos: list[str] | None) -> int:
    from motor import catalogo, corpus, semaforo_estricto

    cat = catalogo.cargar_yaml(config.CATALOGO)
    rutas = ([config.EXTRACCION / a for a in archivos] if archivos
             else sorted(config.EXTRACCION.glob("extracciones_*.csv")))
    for ruta in rutas:
        if not ruta.exists():
            print(f"No existe {ruta}", file=sys.stderr)
            return 2
        cuentas = semaforo_estricto.recalcular_csv(ruta, cat, corpus.paginas_con_texto)
        print(f"{ruta.name}: " + ", ".join(f"{k} {v}" for k, v in sorted(cuentas.items())))
    return 0


def _verde_valor(grupo: str, estrategia: str) -> int:
    from motor import catalogo, corpus, tarifas_ciiu, verde_verificado

    origen = config.EXTRACCION / f"extracciones_{grupo}_{estrategia}.csv"
    if not origen.exists():
        print(f"No existe {origen}", file=sys.stderr)
        return 2
    destino = config.EXTRACCION / f"valores_{grupo}_{estrategia}.csv"
    ciiu = tarifas_ciiu.cargar_ciiu(config.CIIU)
    cuentas = verde_verificado.recalcular_csv(
        origen, destino, catalogo.cargar_yaml(config.CATALOGO), corpus.paginas_con_texto,
        grupo=grupo,
        tablas_de=lambda sha, pags: tarifas_ciiu.leer_tabla(corpus.ruta_pdf(sha), pags, ciiu,
                                                            corpus.paginas_digitales(sha)))
    print(f"{destino.name}: " + ", ".join(f"{k} {v}" for k, v in sorted(cuentas.items())))
    return 0


def _tabla_tarifas(grupo: str) -> int:
    from motor import tabla_tarifas

    origen = config.EXTRACCION / f"extracciones_{grupo}_completa.csv"
    if not origen.exists():
        print(f"No existe {origen}", file=sys.stderr)
        return 2
    destino = config.EXTRACCION / f"tabla_tarifas_{grupo}.csv"
    cuenta = tabla_tarifas.tablas_del_grupo(origen, destino)
    print(f"{destino.name}: " + ", ".join(f"{k} {v}" for k, v in sorted(cuenta.items())))
    return 0


def _evaluar_valor(grupo: str, estrategia: str) -> int:
    from motor import catalogo, eval_valor, oro_correcciones

    ruta = config.EXTRACCION / f"valores_{grupo}_{estrategia}.csv"
    if not ruta.exists():
        print(f"No existe {ruta}: corre antes `motor verde-valor`", file=sys.stderr)
        return 2
    corr = (oro_correcciones.cargar(config.CORRECCIONES_ORO, oro_correcciones.reglas_de_criterios())
            if config.CORRECCIONES_ORO.exists() else [])
    res = eval_valor.evaluar_valores(ruta, config.ORO / "set_de_oro.csv", grupo,
                                     catalogo.cargar_yaml(config.CATALOGO), corr)
    print(eval_valor.resumen_texto(res))
    errados = config.EXTRACCION / f"verdes_errados_{grupo}_{estrategia}.csv"
    eval_valor.escribir_verdes_errados(res, errados)
    print(f"{len(res.verdes_errados)} verdes errados -> {errados}")
    return 0


def _revision_verdes_armar(grupo: str, estrategia: str, n: int, forzar: bool,
                           base: str | None = None, n_por_estrato: int = 50) -> int:
    from pathlib import Path

    from motor import catalogo, revision_ciega, revision_verde

    valores = config.EXTRACCION / f"valores_{grupo}_{estrategia}.csv"
    faltan = [p for p in [valores, *([Path(base)] if base else [])] if not p.exists()]
    if faltan:
        print(f"No existe {', '.join(map(str, faltan))}: corre antes "
              f"`motor verde-valor --grupo {grupo}` (y guarda el de la regla congelada)",
              file=sys.stderr)
        return 2
    delta = base is not None
    lista = revision_verde.ruta_lista(grupo, delta=delta)
    clave = revision_verde.ruta_clave(grupo, delta=delta)
    if lista.exists() and not forzar:
        print(f"Ya existe {lista}; usa --forzar para rehacerla.", file=sys.stderr)
        return 2
    import csv

    docs = revision_ciega.nombres_documentos(config.ORO / "set_de_oro.csv",
                                             config.CORPUS / "corpus.csv")
    with open(config.CORPUS / "corpus.csv", newline="", encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):  # documentos fuera del set de oro (holdout)
            docs.setdefault(r["sha256"], r["archivo_estandar"])
    cat = catalogo.cargar_yaml(config.CATALOGO)
    if delta:
        k = revision_verde.armar_delta(Path(base), valores, grupo, n_por_estrato, cat, lista,
                                       clave, docs)
    else:
        k = revision_verde.armar(valores, grupo, n, cat, lista, clave, docs)
    print(f"{k} ítems -> {lista} (clave aparte: {clave})")
    return 0


def _revision_verdes_medir(grupo: str, archivos: list[str] | None, delta: bool = False,
                           a: list[str] | None = None, b: list[str] | None = None,
                           adjudicacion: list[str] | None = None) -> int:
    from pathlib import Path

    from motor import revision_verde

    clave = revision_verde.ruta_clave(grupo, delta=delta)
    if bool(a) != bool(b):
        print("Con dos revisores hay que dar --a y --b.", file=sys.stderr)
        return 2
    if a:
        rutas = [Path(x) for x in [*a, *b, *(adjudicacion or [])]]
    else:
        rutas = ([Path(x) for x in archivos] if archivos
                 else [revision_verde.ruta_lista(grupo, delta=delta)])
    faltan = [str(p) for p in [clave, *rutas] if not p.exists()]
    if faltan:
        print(f"No existe: {', '.join(faltan)}", file=sys.stderr)
        return 2
    if a:
        m = revision_verde.medir_doble([Path(x) for x in a], [Path(x) for x in b], clave,
                                       [Path(x) for x in adjudicacion or []])
    else:
        m = revision_verde.medir(rutas, clave)
    sys.stdout.reconfigure(encoding="utf-8")
    print(revision_verde.informe(m))
    return 0


GRUPOS_CON_ORO = ("ajuste", "prueba")


def _diagnostico(grupos: list[str], estrategia: str, salida: str) -> int:
    from pathlib import Path

    from motor import catalogo, diagnostico, eval_valor, oro_correcciones

    cat = catalogo.cargar_yaml(config.CATALOGO)
    rutas = {g: config.EXTRACCION / f"valores_{g}_{estrategia}.csv" for g in grupos}
    faltan = [str(p) for p in rutas.values() if not p.exists()]
    if faltan:
        print(f"No existe: {', '.join(faltan)}: corre antes `motor verde-valor --grupo …`",
              file=sys.stderr)
        return 2
    diags = {}
    for g, ruta in rutas.items():
        ok = None
        if g in GRUPOS_CON_ORO:
            corr = (oro_correcciones.cargar(config.CORRECCIONES_ORO,
                                            oro_correcciones.reglas_de_criterios())
                    if config.CORRECCIONES_ORO.exists() else [])
            ok = eval_valor.evaluar_valores(ruta, config.ORO / "set_de_oro.csv", g, cat,
                                            corr).ok_por_valor
        diags[g] = diagnostico.resumir(ruta, g, cat, ok)
    texto = diagnostico.informe(diags)
    Path(salida).parent.mkdir(parents=True, exist_ok=True)
    Path(salida).write_text(texto, encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(texto)
    print(f"-> {salida}")
    return 0


def _revision_armar(forzar: bool) -> int:
    from motor import catalogo, revision_ciega

    destino = config.CATALOGO.parent
    clave = revision_ciega.ruta_clave()
    existentes = list(destino.glob(f"revision_{revision_ciega.GRUPO_REVISION}_*.csv"))
    if (existentes or clave.exists()) and not forzar:
        print("Ya hay una lista de revisión; use --forzar para rehacerla "
              "(se pierden las decisiones ya escritas).", file=sys.stderr)
        return 2
    cuentas = revision_ciega.armar(
        config.EXTRACCION / f"extracciones_prueba_{config.ESTRATEGIA_ELEGIDA}.csv",
        config.ORO / "set_de_oro.csv", "prueba", catalogo.cargar_yaml(config.CATALOGO),
        destino, clave)
    for hoja, n in cuentas.items():
        print(f"{hoja}: {n} ítems")
    print(f"Total: {sum(cuentas.values())} ítems")
    return 0


def _revision_fusionar() -> int:
    from motor import oro_correcciones, revision_ciega

    destino = config.CATALOGO.parent
    archivos = sorted(p for p in destino.glob(f"revision_{revision_ciega.GRUPO_REVISION}_*.csv"))
    try:
        n_corr, n_filas = revision_ciega.fusionar(
            archivos, revision_ciega.ruta_clave(), config.ORO / "set_de_oro.csv",
            config.CORRECCIONES_ORO, destino / f"oro_revision_{revision_ciega.GRUPO_REVISION}.csv",
            oro_correcciones.reglas_de_criterios())
    except oro_correcciones.CorreccionInvalida as exc:
        print(exc, file=sys.stderr)
        return 3
    print(f"Fusionado: {n_filas} ítems revisados, {n_corr} correcciones.")
    return 0


def _exportar_ejemplos() -> int:
    import json
    from dataclasses import asdict

    from motor import catalogo, muestras

    csv_oro = config.ORO / "set_de_oro.csv"
    ruta_part = config.EXTRACCION / "particion.csv"
    faltan = [str(p) for p in (csv_oro, ruta_part) if not p.exists()]
    if faltan:
        print(f"Faltan archivos para exportar ejemplos: {', '.join(faltan)}", file=sys.stderr)
        return 2
    cat = catalogo.cargar_yaml(config.CATALOGO)
    refs, _ = muestras.referencias(csv_oro)
    part = muestras.leer_particion(ruta_part)
    salida = {
        b.key: [asdict(e) for e in muestras.ejemplos(refs, part, b.key)]
        for b in cat.bloques
        if b.hoja in config.HOJAS_FICHA_APP
    }
    config.EJEMPLOS_PRODUCCION.parent.mkdir(parents=True, exist_ok=True)
    config.EJEMPLOS_PRODUCCION.write_text(
        json.dumps(salida, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    total = sum(len(v) for v in salida.values())
    print(f"{len(salida)} bloques, {total} ejemplos -> {config.EJEMPLOS_PRODUCCION}")
    return 0


def _localizar_eval() -> None:
    from motor import eval_localizar

    eval_localizar.imprimir(eval_localizar.evaluar_localizacion(config.EXTRACCION))


def _verificar() -> None:
    from motor import informe, oro

    ruta = oro.construir(config.ORO)
    informe.escribir(ruta, config.INFORMES / "set-de-oro-resumen.md")


def _servir(host: str, port: int) -> int:
    import uvicorn

    from motor.api import crear_app

    uvicorn.run(crear_app(), host=host, port=port)
    return 0


PASOS = {
    "inventario": _inventario,
    "corpus": _corpus,
    "matriz": _matriz,
    "identidad": _identidad,
    "catalogo": _catalogo,
    "verificar": _verificar,
}


def _grupo(valor: str) -> str:
    """Grupo de la línea de comandos: ajuste, prueba, todos o un holdout (nuevos, nuevos2…)."""
    from motor.corrida import es_holdout

    if valor in ("ajuste", "prueba", "todos") or es_holdout(valor):
        return valor
    raise argparse.ArgumentTypeError(
        f"grupo inválido: {valor!r} (ajuste, prueba, todos, nuevos, nuevos2…)")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="motor", description="Motor del set de oro.")
    sub = parser.add_subparsers(dest="comando", required=True, metavar="COMANDO")
    for nombre, ayuda in SUBCOMANDOS.items():
        p = sub.add_parser(nombre, help=ayuda)
        if nombre == "catalogo":
            p.add_argument("--enriquecer", action="store_true",
                           help="Además genera palabras clave y criterios con el modelo.")
        if nombre == "extraer":
            p.add_argument("--grupo", type=_grupo, required=True,
                           help="ajuste, prueba, todos o un holdout: nuevos, nuevos2…")
            p.add_argument("--estrategia", choices=["localizada", "completa"], required=True)
            p.add_argument("--limite", type=int, default=None, help="Máximo de documentos.")
            p.add_argument("--si", action="store_true", help="No pedir confirmación.")
            p.add_argument("--segundo-intento-rojos", action="store_true",
                           help="Re-pregunta los bloques que el modelo dio por no encontrados "
                                "(solo estrategia completa; cuesta llamadas extra).")
        if nombre == "semaforo":
            p.add_argument("archivos", nargs="*",
                           help="CSV de datos/extraccion (por defecto, todos los extracciones_*.csv).")
        if nombre == "tabla-tarifas":
            p.add_argument("--grupo", type=_grupo, default="ajuste",
                           help="ajuste o un holdout: nuevos, nuevos2…")
        if nombre in ("verde-valor", "evaluar-valor"):
            # por defecto ajuste: el grupo de prueba no se mira mientras se calibra
            p.add_argument("--grupo", type=_grupo, default="ajuste",
                           help="ajuste, prueba o un holdout: nuevos, nuevos2…")
            p.add_argument("--estrategia", choices=["localizada", "completa"], default="completa")
        if nombre == "revision-verdes-armar":
            p.add_argument("--grupo", default="nuevos")
            p.add_argument("--estrategia", choices=["localizada", "completa"], default="completa")
            p.add_argument("--n", type=int, default=150, help="Valores verdes a revisar.")
            p.add_argument("--forzar", action="store_true", help="Rehacer una lista existente.")
            p.add_argument("--base", default=None,
                           help="CSV de valores con la regla congelada: arma solo el delta "
                                "(lo que pasó a verde), estratificado por motivo.")
            p.add_argument("--n-por-estrato", type=int, default=50,
                           help="Con --base: valores por estrato (los chicos entran enteros).")
        if nombre == "revision-verdes-medir":
            p.add_argument("--grupo", default="nuevos")
            p.add_argument("--delta", action="store_true", help="Mide la lista del delta.")
            p.add_argument("--a", nargs="+", default=None, help="Decisiones del revisor A.")
            p.add_argument("--b", nargs="+", default=None, help="Decisiones del revisor B.")
            p.add_argument("--adjudicacion", nargs="+", default=None,
                           help="Decisiones que resuelven los desacuerdos entre A y B.")
            p.add_argument("archivos", nargs="*",
                           help="CSV con item_id, valor_correcto y decision (por defecto, la "
                                "lista llenada).")
        if nombre == "diagnostico":
            p.add_argument("--grupos", nargs="+", type=_grupo, default=["ajuste", "nuevos"])
            p.add_argument("--estrategia", choices=["localizada", "completa"], default="completa")
            p.add_argument("--salida", default=str(config.RAIZ / "docs/informes/"
                                                   "diagnostico-amarillos.md"))
        if nombre == "revision-armar":
            p.add_argument("--forzar", action="store_true", help="Rehacer una lista existente.")
        if nombre == "servir":
            p.add_argument("--host", default="127.0.0.1", help="Dirección de escucha.")
            p.add_argument("--port", type=int, default=8000, help="Puerto HTTP.")
    args = parser.parse_args(argv)
    if args.comando == "todo":
        for paso in PASOS.values():
            paso()
    elif args.comando == "extraer":
        return _extraer(args.grupo, args.estrategia, args.limite, args.si,
                        args.segundo_intento_rojos)
    elif args.comando == "revision-armar":
        return _revision_armar(args.forzar)
    elif args.comando == "semaforo":
        return _semaforo(args.archivos)
    elif args.comando == "verde-valor":
        return _verde_valor(args.grupo, args.estrategia)
    elif args.comando == "tabla-tarifas":
        return _tabla_tarifas(args.grupo)
    elif args.comando == "evaluar-valor":
        return _evaluar_valor(args.grupo, args.estrategia)
    elif args.comando == "revision-verdes-armar":
        return _revision_verdes_armar(args.grupo, args.estrategia, args.n, args.forzar,
                                      args.base, args.n_por_estrato)
    elif args.comando == "revision-verdes-medir":
        return _revision_verdes_medir(args.grupo, args.archivos, args.delta, args.a, args.b,
                                      args.adjudicacion)
    elif args.comando == "diagnostico":
        return _diagnostico(args.grupos, args.estrategia, args.salida)
    elif args.comando == "revision-fusionar":
        return _revision_fusionar()
    elif args.comando == "exportar-ejemplos":
        return _exportar_ejemplos()
    elif args.comando == "localizar-eval":
        _localizar_eval()
    elif args.comando == "evaluar":
        _evaluar()
    elif args.comando == "catalogo":
        _catalogo(enriquecer=args.enriquecer)
    elif args.comando == "servir":
        return _servir(args.host, args.port)
    else:
        PASOS[args.comando]()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
