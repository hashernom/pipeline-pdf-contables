import csv

import pytest

from motor import catalogo, config
from motor.catalogo import Bloque, Campo, Catalogo
from motor.cli import main
from motor.corrida import COLUMNAS_EXTRACCION
from motor.evaluacion import evaluar
from motor.informe_extraccion import escribir
from motor.muestras import referencias
from motor.oro_correcciones import (COLUMNAS, Correccion, CorreccionInvalida, aplicar, cargar,
                                    contar_por_regla, reglas_de_criterios)

H = "Elementos del tributo"
B = "elementos_del_tributo.sujeto_pasivos"
EC = config.BLOQUE_ECOMMERCE
COLS_ORO = ["sha256", "hoja", "bloque_key", "campo_key", "valor", "veredicto", "pag",
            "pagina_encontrada", "cita", "check_cita"]
TEXTO = ("ARTICULO 5. SUJETOS PASIVOS. Son sujetos pasivos las personas naturales, las "
         "personas juridicas, las sociedades de hecho, los consorcios y las uniones temporales "
         "que realicen el hecho generador del impuesto de industria y comercio.")
EVIDENCIA = "los consorcios y las uniones temporales que realicen el hecho generador"


def _escribir(path, columnas, filas):
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=columnas, restval="")
        w.writeheader()
        w.writerows(filas)
    return path


def ref(campo, valor, sha="s1", bloque=B, hoja=H, veredicto="confiable"):
    return {"sha256": sha, "hoja": hoja, "bloque_key": bloque, "campo_key": campo,
            "valor": valor, "veredicto": veredicto, "pag": "1", "pagina_encontrada": "1",
            "cita": "cita ref", "check_cita": "pasa"}


def fila(campo, valor, bloque=B, hoja=H, sha="s1", grupo="ajuste", semaforo="verde"):
    return {"sha256": sha, "grupo": grupo, "hoja": hoja, "bloque_key": bloque,
            "campo_key": campo, "rol": "campo", "estado": "ENCONTRADO", "pagina": "1",
            "pagina_encontrada": "1", "cita": "cita motor", "valor": valor,
            "semaforo": semaforo, "check_cita": "pasa", "detalle_cita": ""}


def corr(campo, original, nuevo, regla="R01", evidencia="", pagina="1", sha="s1", bloque=B):
    return Correccion(sha, bloque, campo, original, nuevo, regla, pagina, evidencia, "nota")


def paginas_de(sha):
    return {1: TEXTO, 2: "Otra pagina sin relacion con el tema de los sujetos pasivos."}


@pytest.fixture
def cat(tmp_path, monkeypatch):
    campos = [Campo(key=f"{B}.{k}", nombre=n, columna="K", tipo="si_no", criterio="c")
              for k, n in (("consorcios", "Consorcios"), ("fiducias", "Fiducias"))]
    ecom = [Campo(key=f"{EC}.{k}", nombre=k, columna="K", tipo="numero", criterio="c")
            for k in ("comercio_de_datos", "publicidad_online")]
    c = Catalogo(version="t", fuente="t", bloques=[
        Bloque(key=B, nombre="Sujetos", hoja=H, columnas={"art": "G"}, presencia_key=B + ".pres",
               criterio_presencia="x", campos=campos),
        Bloque(key=EC, nombre="E-commerce", hoja="Tarifas", columnas={"art": "G"},
               presencia_key=EC + ".pres", criterio_presencia="x", campos=ecom)])
    catalogo.guardar_yaml(c, tmp_path / "v.yaml")
    monkeypatch.setattr(config, "CATALOGO", tmp_path / "v.yaml")
    return c


def _oro(tmp_path, *filas):
    return _escribir(tmp_path / "oro.csv", COLS_ORO, list(filas))


def _ext(tmp_path, *filas):
    return _escribir(tmp_path / "ext.csv", COLUMNAS_EXTRACCION, list(filas))


def test_overlay_se_aplica_y_cambia_el_acierto(tmp_path, cat):
    oro = _oro(tmp_path, ref(f"{B}.consorcios", "no"), ref(f"{B}.fiducias", "no"))
    ext = _ext(tmp_path, fila(f"{B}.consorcios", "si"), fila(f"{B}.fiducias", "no"))
    original = evaluar(ext, oro, "ajuste", cat)["total"]
    corregido = evaluar(ext, oro, "ajuste", cat,
                        [corr(f"{B}.consorcios", "no", "si", evidencia=EVIDENCIA)],
                        paginas_de)["total"]
    assert (original.valores_ok, original.valores_comparables) == (1, 2)
    assert (corregido.valores_ok, corregido.valores_comparables) == (2, 2)
    # el modelo discrepaba del oro original: es una corrección "en desacuerdo"
    assert corregido.correcciones == {("R01", "desacuerdo"): 1}


def test_correccion_que_voltea_un_acuerdo_se_cuenta_aparte(tmp_path, cat):
    oro = _oro(tmp_path, ref(f"{B}.consorcios", "si"), ref(f"{B}.fiducias", "si"))
    ext = _ext(tmp_path, fila(f"{B}.consorcios", "si"), fila(f"{B}.fiducias", "si"))
    c = [corr(f"{B}.fiducias", "si", "no", regla="R02")]
    m = evaluar(ext, oro, "ajuste", cat, c)["total"]
    assert (m.valores_ok, m.valores_comparables) == (1, 2)
    assert m.correcciones == {("R02", "acuerdo"): 1}


def test_el_original_no_se_modifica(tmp_path, cat):
    oro = _oro(tmp_path, ref(f"{B}.consorcios", "no"))
    antes = oro.read_bytes()
    refs, _ = referencias(oro)
    nuevas, aplicadas = aplicar(
        refs, [corr(f"{B}.consorcios", "no", "si", evidencia=EVIDENCIA)], paginas_de)
    clave = ("s1", H, f"{B}.consorcios")
    assert refs[clave].valor == "no" and nuevas[clave].valor == "si" and clave in aplicadas
    assert oro.read_bytes() == antes


def test_oro_original_distinto_falla_fuerte(tmp_path, cat):
    refs, _ = referencias(_oro(tmp_path, ref(f"{B}.consorcios", "si")))
    with pytest.raises(CorreccionInvalida, match="el oro vigente es"):
        aplicar(refs, [corr(f"{B}.consorcios", "no", "si", evidencia=EVIDENCIA)], paginas_de)


def test_celda_inexistente_falla_fuerte(tmp_path, cat):
    refs, _ = referencias(_oro(tmp_path, ref(f"{B}.consorcios", "no")))
    with pytest.raises(CorreccionInvalida, match="no hay una celda"):
        aplicar(refs, [corr(f"{B}.fiducias", "no", "si")], paginas_de)


def test_evidencia_literal_en_la_pagina_pasa(tmp_path, cat):
    refs, _ = referencias(_oro(tmp_path, ref(f"{B}.consorcios", "no")))
    aplicar(refs, [corr(f"{B}.consorcios", "no", "si",
                        evidencia="las sociedades de hecho, los consorcios y las uniones temporales")],
            paginas_de)


def test_evidencia_que_no_esta_falla_fuerte(tmp_path, cat):
    refs, _ = referencias(_oro(tmp_path, ref(f"{B}.fiducias", "no")))
    inventada = "las fiducias y los patrimonios autonomos son sujetos pasivos del impuesto"
    with pytest.raises(CorreccionInvalida, match="evidencia no aparece"):
        aplicar(refs, [corr(f"{B}.fiducias", "no", "si", evidencia=inventada)], paginas_de)


def test_evidencia_en_otra_pagina_falla_fuerte(tmp_path, cat):
    refs, _ = referencias(_oro(tmp_path, ref(f"{B}.consorcios", "no")))
    with pytest.raises(CorreccionInvalida, match="evidencia no aparece"):
        aplicar(refs, [corr(f"{B}.consorcios", "no", "si", pagina="2",
                            evidencia="las sociedades de hecho, los consorcios y las uniones")],
                paginas_de)


def test_evidencia_demasiado_corta_falla_fuerte(tmp_path, cat):
    refs, _ = referencias(_oro(tmp_path, ref(f"{B}.consorcios", "no")))
    with pytest.raises(CorreccionInvalida):
        aplicar(refs, [corr(f"{B}.consorcios", "no", "si", evidencia="consorcios")], paginas_de)


def test_cargar_valida_columnas_reglas_y_evidencia_vacia(tmp_path):
    def csv_(*filas, columnas=COLUMNAS):
        return _escribir(tmp_path / "c.csv", columnas, list(filas))

    base = dict(sha256="s1", bloque=B, campo=f"{B}.consorcios", oro_original="si",
                oro_corregido="no", regla="R02", pagina="", evidencia="", revisor_nota="n")
    assert cargar(csv_(base), {"R02"})[0].oro_corregido == "no"
    with pytest.raises(CorreccionInvalida, match="columnas"):
        cargar(csv_({k: v for k, v in base.items() if k != "revisor_nota"},
                    columnas=COLUMNAS[:-1]))
    with pytest.raises(CorreccionInvalida, match="regla"):
        cargar(csv_({**base, "regla": "R99"}), {"R02"})
    with pytest.raises(CorreccionInvalida, match="sin evidencia"):
        cargar(csv_({**base, "oro_original": "no", "oro_corregido": "si"}), {"R02"})
    with pytest.raises(CorreccionInvalida, match="dos veces"):
        cargar(csv_(base, base), {"R02"})
    with pytest.raises(CorreccionInvalida, match="igual al original"):
        cargar(csv_({**base, "oro_corregido": "si"}), {"R02"})


def test_reglas_de_criterios_lee_los_encabezados(tmp_path):
    p = tmp_path / "c.md"
    p.write_text("### R01. Uno\n\ntexto\n\n### R02. Dos\n", encoding="utf-8")
    assert reglas_de_criterios(p) == {"R01", "R02"}
    assert "R01" in reglas_de_criterios()  # el criterios-oro.md real del repo


def test_contar_por_regla():
    cs = [corr("a", "si", "no", "R02"), corr("b", "si", "no", "R02"),
          corr("c", "no", "si", "R01", sha="s2")]
    assert contar_por_regla(cs) == {"R01": 1, "R02": 2}
    assert contar_por_regla(cs, {"s1"}) == {"R02": 2}


def test_ecommerce_se_compara_por_presencia(tmp_path, cat):
    oro = _oro(tmp_path,
               ref(f"{EC}.comercio_de_datos", "si", bloque=EC, hoja="Tarifas"),
               ref(f"{EC}.publicidad_online", "no", bloque=EC, hoja="Tarifas"))
    # el modelo da una tarifa donde el oro dice si y deja vacío donde dice no: coincide
    ext = _ext(tmp_path, fila(f"{EC}.comercio_de_datos", "4", bloque=EC, hoja="Tarifas"),
               fila(f"{EC}.publicidad_online", "", bloque=EC, hoja="Tarifas"))
    m = evaluar(ext, oro, "ajuste", cat)["total"]
    assert (m.valores_ok, m.valores_comparables) == (2, 2)
    ext2 = _ext(tmp_path, fila(f"{EC}.comercio_de_datos", "", bloque=EC, hoja="Tarifas"),
                fila(f"{EC}.publicidad_online", "3", bloque=EC, hoja="Tarifas"))
    m2 = evaluar(ext2, oro, "ajuste", cat)["total"]
    assert (m2.valores_ok, m2.valores_comparables) == (0, 2)


def test_ecommerce_con_oro_numerico_compara_el_numero(tmp_path, cat):
    oro = _oro(tmp_path, ref(f"{EC}.comercio_de_datos", "4", bloque=EC, hoja="Tarifas"))
    ext = _ext(tmp_path, fila(f"{EC}.comercio_de_datos", "5", bloque=EC, hoja="Tarifas"))
    assert evaluar(ext, oro, "ajuste", cat)["total"].valores_ok == 0


def test_informe_muestra_ambas_cifras_y_las_reglas(tmp_path, cat):
    oro = _oro(tmp_path, ref(f"{B}.consorcios", "no"), ref(f"{B}.fiducias", "si"))
    ext = _ext(tmp_path, fila(f"{B}.consorcios", "si"), fila(f"{B}.fiducias", "si"))
    cs = [corr(f"{B}.consorcios", "no", "si", evidencia=EVIDENCIA),
          corr(f"{B}.fiducias", "si", "no", regla="R02")]
    orig = evaluar(ext, oro, "ajuste", cat)
    nuevo = evaluar(ext, oro, "ajuste", cat, cs, paginas_de)
    t = escribir({"ajuste_completa": orig}, {}, [], tmp_path / "i.md",
                 corregidos={"ajuste_completa": nuevo}).read_text(encoding="utf-8")
    assert "Cifras con el oro original de la matriz." in t
    assert "### Oro original frente a oro corregido" in t
    assert "| Total | 50.0 % (1/2) | 50.0 % (1/2) |" in t
    assert "| R01 | 1 | 0 | 1 |" in t and "| R02 | 0 | 1 | 1 |" in t
    assert "| Total | 1 | 1 | 2 |" in t
    # sin overlay no aparece la sección
    sin = escribir({"ajuste_completa": orig}, {}, [], tmp_path / "j.md").read_text(encoding="utf-8")
    assert "Oro original frente a oro corregido" not in sin


def test_cli_evaluar_con_overlay_escribe_ambas_cifras(tmp_path, cat, monkeypatch):
    oro_dir = tmp_path / "oro"
    oro_dir.mkdir()
    _escribir(oro_dir / "set_de_oro.csv", COLS_ORO, [ref(f"{B}.consorcios", "no")])
    exdir = tmp_path / "extraccion"
    exdir.mkdir()
    _escribir(exdir / "extracciones_ajuste_completa.csv", COLUMNAS_EXTRACCION,
              [fila(f"{B}.consorcios", "si")])
    over = _escribir(tmp_path / "over.csv", COLUMNAS, [dict(
        sha256="s1", bloque=B, campo=f"{B}.consorcios", oro_original="no", oro_corregido="si",
        regla="R01", pagina="1", evidencia=EVIDENCIA, revisor_nota="n")])
    monkeypatch.setattr(config, "ORO", oro_dir)
    monkeypatch.setattr(config, "EXTRACCION", exdir)
    monkeypatch.setattr(config, "INFORMES", tmp_path / "informes")
    monkeypatch.setattr(config, "CORRECCIONES_ORO", over)
    monkeypatch.setattr("motor.oro_correcciones._paginas", paginas_de)
    assert main(["evaluar"]) == 0
    t = (tmp_path / "informes" / "extraccion-piloto.md").read_text(encoding="utf-8")
    assert "0.0 % (0/1) | 100.0 % (1/1)" in t and "| R01 | 1 | 0 | 1 |" in t


@pytest.mark.datos
def test_toda_evidencia_del_overlay_real_aparece_en_su_folio():
    # una evidencia demasiado corta o mal copiada hace fallar `motor evaluar` entero
    from motor.oro_correcciones import reglas_de_criterios, verificar_evidencia
    malas = []
    for c in cargar(config.CORRECCIONES_ORO, reglas_de_criterios()):
        try:
            verificar_evidencia(c)
        except CorreccionInvalida as exc:
            malas.append(str(exc))
    assert not malas, "\n".join(malas)
