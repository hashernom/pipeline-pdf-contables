import csv
import json

import pytest

from motor import catalogo, config
from motor.catalogo import Bloque, Campo, Catalogo
from motor.cli import main
from motor.corrida import COLUMNAS_EXTRACCION
from motor.evaluacion import (SIN_EXTRACCION, Metricas, comparar_estrategias, evaluar,
                             precision_por_color)
from motor.informe_extraccion import escribir

H = "Tarifas"
B1, B2, B3, B4 = (f"tarifas.b{i}" for i in range(1, 5))
COLS_ORO = ["sha256", "hoja", "bloque_key", "campo_key", "valor", "veredicto", "pag",
            "pagina_encontrada", "cita", "check_cita"]


def oro_csv(path, filas):
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS_ORO, restval="")
        w.writeheader()
        w.writerows(filas)
    return path


def ext_csv(path, filas):
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNAS_EXTRACCION, restval="")
        w.writeheader()
        w.writerows(filas)
    return path


def ref(bloque, campo, valor, pag="5", pe="5", veredicto="confiable", sha="s1", hoja=H):
    return {"sha256": sha, "hoja": hoja, "bloque_key": bloque, "campo_key": campo,
            "valor": valor, "veredicto": veredicto, "pag": pag, "pagina_encontrada": pe,
            "cita": "cita ref", "check_cita": "pasa"}


def fila(bloque, campo, valor, estado="ENCONTRADO", semaforo="verde", pagina="5", pe="5",
         sha="s1", hoja=H, rol="campo", grupo="prueba", cita="cita motor",
         detalle=""):
    return {"sha256": sha, "grupo": grupo, "hoja": hoja, "bloque_key": bloque,
            "campo_key": campo, "rol": rol, "estado": estado, "pagina": pagina,
            "pagina_encontrada": pe, "cita": cita, "valor": valor, "semaforo": semaforo,
            "check_cita": "pasa", "detalle_cita": detalle}


@pytest.fixture
def cat(tmp_path, monkeypatch):
    c = Catalogo(version="t", fuente="t", bloques=[Bloque(
        key=B1, nombre="Uno", hoja=H, columnas={"art": "G", "pag": "H", "cita": "I"},
        presencia_key=B1 + ".pres", criterio_presencia="hay tarifa",
        campos=[Campo(key=B1 + ".tasa", nombre="Tasa", columna="K", tipo="numero",
                      criterio="la tarifa"),
                Campo(key=B1 + ".nota", nombre="Nota", columna="L", tipo="texto_libre",
                      criterio="texto de la nota")]),
        Bloque(key=B2, nombre="Dos", hoja=H, columnas={"art": "G", "pag": "H", "cita": "I"},
               presencia_key=B2 + ".pres", criterio_presencia="hay otra", campos=[])])
    catalogo.guardar_yaml(c, tmp_path / "v.yaml")
    monkeypatch.setattr(config, "CATALOGO", tmp_path / "v.yaml")
    return c


def test_metricas_basicas(tmp_path, cat):
    oro = oro_csv(tmp_path / "oro.csv", [
        ref(B1, B1 + ".pres", "si"), ref(B1, B1 + ".tasa", "4.5"),
        ref(B2, B2 + ".pres", "si"), ref(B3, B3 + ".pres", "si"), ref(B4, B4 + ".pres", "no")])
    ext = ext_csv(tmp_path / "ext.csv", [
        fila(B1, B1 + ".pres", "si", rol="presencia"), fila(B1, B1 + ".tasa", "4.5"),
        fila(B2, B2 + ".pres", "no", semaforo="amarillo", rol="presencia"),
        fila(B3, B3 + ".pres", "si", semaforo="verde", rol="presencia"),
        fila(B4, B4 + ".pres", "", estado="NO_ENCONTRADO", semaforo="rojo", pagina="", pe="",
             rol="presencia")])
    r = evaluar(ext, oro, None)
    m = r["total"]
    # 3 de 4 bloques confiables encontrados; todas las citas encontradas son reales
    assert m.bloques_ref == 4 and m.bloques_encontrados == 3
    assert m.cobertura == pytest.approx(3 / 4)
    assert m.citas_verdes == 2 and m.citas_amarillas == 1 and m.citas_rojas == 0
    assert m.citas_reales == pytest.approx(1.0)
    # valores: pres B1 ok, tasa ok, B2 mal, B3 ok, B4 ok (NO_ENCONTRADO = "no") -> 4/5
    assert m.valores_comparables == 5 and m.acierto == pytest.approx(4 / 5)
    assert r["bloque:" + B1].acierto == pytest.approx(1.0)
    assert r["hoja:" + H].valores_ok == 4
    assert r["campo:" + B1 + ".tasa"].valores_ok == 1


def test_tasa_de_citas_rechazadas(tmp_path, cat):
    oro = oro_csv(tmp_path / "oro.csv", [ref(B1, B1 + ".pres", "si")])
    rojo = dict(estado="NO_ENCONTRADO", semaforo="rojo", pagina="", pe="", rol="presencia")
    ext = ext_csv(tmp_path / "ext.csv", [
        fila(B1, B1 + ".pres", "si", rol="presencia"),
        # el modelo dio cita y el verificador la rechazó: cuenta
        fila(B2, B2 + ".pres", "", cita="inventada", detalle="La cita no aparece en el documento", **rojo),
        # el modelo dijo que no estaba, sin cita; con cita pero declarando no encontrado; sin respuesta
        fila(B3, B3 + ".pres", "", cita="", detalle="El modelo no encontró el bloque", **rojo),
        fila(B4, B4 + ".pres", "", cita="algo", detalle="El modelo no encontró el bloque", **rojo),
        fila(B4, B4 + ".x", "", sha="s2", cita="", detalle="El modelo no devolvió una respuesta válida", **rojo),
        fila(B4, B4 + ".y", "", sha="s3", cita="", detalle="El documento no tiene páginas con texto", **rojo)])
    m = evaluar(ext, oro, None)["total"]
    assert m.citas_rechazadas == 1 and m.bloques_encontrados == 1
    assert m.tasa_citas_rechazadas == pytest.approx(0.5)
    assert m.citas_reales == pytest.approx(1.0)  # siempre 100 %: lo rechazado no entra
    assert Metricas().tasa_citas_rechazadas is None


def test_citas_reales_dos_de_tres(tmp_path, cat):
    oro = oro_csv(tmp_path / "oro.csv", [ref(B1, B1 + ".pres", "si")])
    ext = ext_csv(tmp_path / "ext.csv", [
        fila(B1, B1 + ".pres", "si", rol="presencia"),
        fila(B2, B2 + ".pres", "si", semaforo="amarillo", rol="presencia"),
        fila(B3, B3 + ".pres", "si", semaforo="rojo", rol="presencia")])
    m = evaluar(ext, oro, None)["total"]
    assert m.citas_reales == pytest.approx(2 / 3)
    assert m.hallazgos_sin_referencia == 2


@pytest.mark.parametrize("extraido", ["no_aplica", "6", "0"])
def test_cero_de_matriz_no_es_dato_de_referencia(tmp_path, cat, extraido):
    oro = oro_csv(tmp_path / "oro.csv", [ref(B1, B1 + ".tasa", "0")])
    ext = ext_csv(tmp_path / "ext.csv", [fila(B1, B1 + ".tasa", extraido)])
    r = evaluar(ext, oro, None)
    m = r["total"]
    assert m.valores_comparables == 0 and m.valores_ok == 0
    assert m.revisar_comparables == 0 and m.desacuerdos == []
    assert r.get("campo:" + B1 + ".tasa", Metricas()).valores_comparables == 0


def test_cero_de_matriz_no_aplica_solo_a_numeros(tmp_path, cat):
    oro = oro_csv(tmp_path / "oro.csv", [ref(B1, B1 + ".nota", "0")])
    ext = ext_csv(tmp_path / "ext.csv", [fila(B1, B1 + ".nota", "6")])
    assert evaluar(ext, oro, None)["total"].texto_libre_comparables == 1


def test_numeros_con_tolerancia(tmp_path, cat):
    oro = oro_csv(tmp_path / "oro.csv", [ref(B1, B1 + ".tasa", "4,5")])
    ext = ext_csv(tmp_path / "ext.csv", [fila(B1, B1 + ".tasa", "4.5000000001")])
    assert evaluar(ext, oro, None)["total"].valores_ok == 1


def test_pagina_mas_menos_uno(tmp_path, cat):
    def prueba(pagina_motor, pe_motor):
        oro = oro_csv(tmp_path / "oro.csv", [ref(B1, B1 + ".pres", "si", pe="10")])
        ext = ext_csv(tmp_path / "ext.csv", [
            fila(B1, B1 + ".pres", "si", pagina=pagina_motor, pe=pe_motor, rol="presencia")])
        m = evaluar(ext, oro, None)["total"]
        return m.pagina_correcta, m.pagina_comparable
    assert prueba("11", "11") == (1, 1)
    assert prueba("9", "9") == (1, 1)
    assert prueba("12", "12") == (0, 1)
    assert prueba("12", "") == (0, 1)  # cae a `pagina` cuando falta pagina_encontrada


def test_pagina_de_referencia_ambigua_no_se_compara(tmp_path, cat):
    oro = oro_csv(tmp_path / "oro.csv", [ref(B1, B1 + ".pres", "si", pag="10-11", pe="")])
    ext = ext_csv(tmp_path / "ext.csv", [fila(B1, B1 + ".pres", "si", rol="presencia")])
    assert evaluar(ext, oro, None)["total"].pagina_comparable == 0


def test_hallazgo_sin_referencia_no_es_error(tmp_path, cat):
    oro = oro_csv(tmp_path / "oro.csv", [ref(B1, B1 + ".pres", "si")])
    ext = ext_csv(tmp_path / "ext.csv", [
        fila(B1, B1 + ".pres", "si", rol="presencia"),
        fila(B2, B2 + ".pres", "si", rol="presencia")])
    m = evaluar(ext, oro, None)["total"]
    assert m.hallazgos_sin_referencia == 1
    assert m.valores_comparables == 1 and m.acierto == pytest.approx(1.0)
    assert m.bloques_encontrados == 2 and m.cobertura == pytest.approx(1.0)  # cobertura no cuenta hallazgos


def test_revisar_no_cuenta_en_el_acierto(tmp_path, cat):
    oro = oro_csv(tmp_path / "oro.csv", [ref(B1, B1 + ".tasa", "9", veredicto="revisar")])
    ext = ext_csv(tmp_path / "ext.csv", [fila(B1, B1 + ".tasa", "1")])
    m = evaluar(ext, oro, None)["total"]
    assert m.valores_comparables == 0 and m.acierto is None
    assert m.revisar_comparables == 1 and m.revisar_ok == 0


def test_texto_libre_aparte(tmp_path, cat):
    oro = oro_csv(tmp_path / "oro.csv",
                  [ref(B1, B1 + ".nota", "Se aplica a todos los sujetos pasivos")])
    ext = ext_csv(tmp_path / "ext.csv", [
        fila(B1, B1 + ".nota", "se aplica a todos los sujetos pasivos del impuesto")])
    m = evaluar(ext, oro, None)["total"]
    assert m.texto_libre_ok == 1 and m.texto_libre_comparables == 1
    assert m.valores_comparables == 0


def test_solo_grupo_y_claves_excluidas(tmp_path, cat):
    oro = oro_csv(tmp_path / "oro.csv", [
        ref(B1, B1 + ".pres", "si"), ref(B1, B1 + ".pres", "no"),  # conflicto: se excluye
        ref(B2, B2 + ".pres", "si", sha="s2")])
    ext = ext_csv(tmp_path / "ext.csv", [
        fila(B1, B1 + ".pres", "si", rol="presencia", grupo="ajuste"),
        fila(B2, B2 + ".pres", "si", rol="presencia", sha="s2", grupo="prueba")])
    r = evaluar(ext, oro, "prueba")
    assert r["total"].claves_excluidas == 1
    assert r["total"].bloques_ref == 1 and r["total"].valores_ok == 1


def metricas(cr, ac):
    v = 100
    return {"total": Metricas(bloques_encontrados=v, citas_verdes=int(cr * v),
                              valores_comparables=v, valores_ok=int(ac * v))}


def test_comparar_estrategias_desempata_localizada():
    assert comparar_estrategias(metricas(.9, .5), metricas(.9, .5)) == "localizada"
    assert comparar_estrategias(metricas(.9, .5), metricas(.95, .1)) == "completa"
    assert comparar_estrategias(metricas(.95, .5), metricas(.9, .9)) == "localizada"
    assert comparar_estrategias(metricas(.9, .5), metricas(.9, .6)) == "completa"


def test_informe_determinista(tmp_path, cat):
    oro = oro_csv(tmp_path / "oro.csv", [ref(B1, B1 + ".pres", "si"), ref(B1, B1 + ".tasa", "4")])
    ext = ext_csv(tmp_path / "ext.csv", [
        fila(B1, B1 + ".pres", "no", rol="presencia"), fila(B1, B1 + ".tasa", "4")])
    r = {"prueba_localizada": evaluar(ext, oro, None)}
    costo = {"prueba_localizada": {"documentos": 2, "costo_usd_real": 0.2, "segundos_total": 10.0}}
    crit = [("tarifas.b1.tasa", "la tarifa")]
    a = escribir(r, costo, crit, tmp_path / "a.md").read_bytes()
    b = escribir(r, costo, crit, tmp_path / "b.md").read_bytes()
    assert a == b
    t = a.decode("utf-8")
    assert "Criterios definidos por el equipo de desarrollo" in t and "la tarifa" in t
    assert "0.10 USD" in t
    assert "Citas rechazadas" in t and "garantía del sistema" in t
    assert "Documentos que fallaron" in t and "`prueba_localizada`: 0" in t
    assert "cita motor" in t  # ejemplo de desacuerdo con su cita
    nuevo = {"prueba_localizada": {"documentos": 4, "costo_usd_real": 0.0, "costo_usd_piloto": 1.0,
                                   "segundos_total": 1.0, "segundos_piloto": 20.0,
                                   "documentos_fallidos": [{"sha256": "x", "error": "e"}] * 2}}
    t2 = escribir(r, nuevo, crit, tmp_path / "d.md").read_text(encoding="utf-8")
    assert "0.25 USD por documento (1.00 USD en 4 documentos), 5.0 s por documento" in t2
    assert "`prueba_localizada`: 2" in t2
    sin = escribir(r, {}, crit, tmp_path / "c.md").read_text(encoding="utf-8")
    assert "sin datos de costo" in sin


def test_cli_evaluar(tmp_path, cat, monkeypatch):
    oro_dir = tmp_path / "oro"
    oro_dir.mkdir()
    oro_csv(oro_dir / "set_de_oro.csv", [ref(B1, B1 + ".pres", "si")])
    exdir = tmp_path / "extraccion"
    exdir.mkdir()
    ext_csv(exdir / "extracciones_prueba_localizada.csv",
            [fila(B1, B1 + ".pres", "si", rol="presencia")])
    (exdir / "resumen_prueba_localizada.json").write_text(
        json.dumps({"documentos": 1, "costo_usd_real": 0.05, "segundos_total": 3.0}),
        encoding="utf-8")
    monkeypatch.setattr(config, "ORO", oro_dir)
    monkeypatch.setattr(config, "EXTRACCION", exdir)
    monkeypatch.setattr(config, "INFORMES", tmp_path / "informes")
    assert main(["evaluar"]) == 0
    t = (tmp_path / "informes" / "extraccion-piloto.md").read_text(encoding="utf-8")
    assert "prueba_localizada" in t and "0.05 USD" in t


def test_presencia_no_encontrada_cuenta_como_no(tmp_path, cat):
    oro = oro_csv(tmp_path / "oro.csv", [
        ref(B1, B1 + ".pres", "no"), ref(B2, B2 + ".pres", "si")])
    ext = ext_csv(tmp_path / "ext.csv", [
        fila(B1, B1 + ".pres", "", estado="NO_ENCONTRADO", semaforo="rojo", rol="presencia"),
        fila(B2, B2 + ".pres", "", estado="NO_ENCONTRADO", semaforo="rojo", rol="presencia")])
    m = evaluar(ext, oro, None)["total"]
    assert m.valores_comparables == 2 and m.valores_ok == 1
    assert m.desacuerdos[0][3:5] == ("si", "no")


def test_cobertura_ignora_hallazgos_sin_referencia(tmp_path, cat):
    oro = oro_csv(tmp_path / "oro.csv", [ref(B1, B1 + ".pres", "si"), ref(B2, B2 + ".pres", "si")])
    ext = ext_csv(tmp_path / "ext.csv", [
        fila(B1, B1 + ".pres", "si", rol="presencia"),
        fila(B2, B2 + ".pres", "si", rol="presencia"),
        fila(B3, B3 + ".pres", "si", rol="presencia")])  # hallazgo sin referencia
    m = evaluar(ext, oro, None)["total"]
    assert m.bloques_encontrados == 3 and m.hallazgos_sin_referencia == 1
    assert m.cobertura == pytest.approx(1.0)  # 2 de 2, no 3 de 2
    assert m.citas_reales == pytest.approx(1.0)


def _preparar_cli(tmp_path, monkeypatch, filas, grupo_csv="todos", particion=None):
    oro_dir = tmp_path / "oro"
    oro_dir.mkdir()
    oro_csv(oro_dir / "set_de_oro.csv", [
        ref(B1, B1 + ".pres", "si", sha="a1"), ref(B1, B1 + ".pres", "si", sha="p1"),
        ref(B2, B2 + ".pres", "si", sha="p1")])
    exdir = tmp_path / "extraccion"
    exdir.mkdir()
    ext_csv(exdir / f"extracciones_{grupo_csv}_localizada.csv", filas)
    if particion:
        with open(exdir / "particion.csv", "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.writer(fh)
            w.writerow(["sha256", "grupo"])
            w.writerows(particion)
    monkeypatch.setattr(config, "ORO", oro_dir)
    monkeypatch.setattr(config, "EXTRACCION", exdir)
    monkeypatch.setattr(config, "INFORMES", tmp_path / "informes")
    assert main(["evaluar"]) == 0
    return (tmp_path / "informes" / "extraccion-piloto.md").read_text(encoding="utf-8")


def test_informe_separa_prueba_de_ajuste(tmp_path, cat, monkeypatch):
    filas = [fila(B1, B1 + ".pres", "si", sha="a1", grupo="ajuste", rol="presencia"),
             fila(B1, B1 + ".pres", "no", sha="p1", grupo="prueba", rol="presencia"),
             fila(B2, B2 + ".pres", "no", sha="p1", grupo="prueba", rol="presencia")]
    t = _preparar_cli(tmp_path, monkeypatch, filas)
    assert t.index("## Corrida prueba_localizada") < t.index("## Corrida ajuste_localizada")
    assert "referencia de ajuste, no es la medición final" in t
    prueba = t.split("## Corrida prueba_localizada")[1].split("## Corrida ajuste")[0]
    assert "0.0 % (0/2)" in prueba  # solo los documentos de prueba, ambos errados


def test_evaluar_solo_grupo_prueba_no_mezcla_ajuste(tmp_path, cat):
    oro = oro_csv(tmp_path / "oro.csv", [ref(B1, B1 + ".pres", "si", sha="a1"),
                                         ref(B1, B1 + ".pres", "si", sha="p1")])
    ext = ext_csv(tmp_path / "ext.csv", [
        fila(B1, B1 + ".pres", "si", sha="a1", grupo="ajuste", rol="presencia"),
        fila(B1, B1 + ".pres", "no", sha="p1", grupo="prueba", rol="presencia")])
    m = evaluar(ext, oro, "prueba")["total"]
    assert m.valores_comparables == 1 and m.valores_ok == 0


def test_informe_lista_bloques_sin_ejemplos(tmp_path, cat, monkeypatch):
    filas = [fila(B1, B1 + ".pres", "si", sha="p1", grupo="prueba", rol="presencia")]
    # B1 tiene ejemplo en el documento de ajuste a1; B2 no tiene ninguno
    t = _preparar_cli(tmp_path, monkeypatch, filas, grupo_csv="prueba",
                      particion=[("a1", "ajuste"), ("p1", "prueba")])
    limitaciones = t.split("## Limitaciones")[1].split("## Criterios")[0]
    assert f"`{B2}`" in limitaciones and f"`{B1}`" not in limitaciones


# --- Tarifas: referencias planas no entran al acierto ---------------------------
BT = config.BLOQUES_TABLA[0]
SECCIONES = ["industrias", "comercio", "servicios", "financieras"]


def _tarifas(sha, valores):
    """valores: {seccion: (minimo, maximo)} -> (filas del oro, filas de extracción con '9')."""
    oro, ext = [], []
    for sec, (mn, mx) in valores.items():
        for suf, v in (("minimo", mn), ("maximo", mx)):
            k = f"{BT}.{sec}_{suf}"
            oro.append(ref(BT, k, str(v), sha=sha))
            ext.append(fila(BT, k, "9", sha=sha))
    return oro, ext


def _evaluar_tarifas(tmp_path, cat, **docs):
    oro, ext = [], []
    for sha, valores in docs.items():
        o, e = _tarifas(sha, valores)
        oro += o
        ext += e
    return evaluar(ext_csv(tmp_path / "e.csv", ext), oro_csv(tmp_path / "o.csv", oro), None)


def test_tarifa_plana_se_excluye(tmp_path, cat):
    plana = {s: (8, 8) for s in SECCIONES}
    m = _evaluar_tarifas(tmp_path, cat, d1=plana)["total"]
    assert m.valores_comparables == 0 and m.valores_excluidos_tarifas == 8


def test_tarifa_no_plana_se_incluye(tmp_path, cat):
    variada = {"industrias": (5, 7), "comercio": (4, 10), "servicios": (6, 6), "financieras": (5, 5)}
    m = _evaluar_tarifas(tmp_path, cat, d1=variada)["total"]
    assert m.valores_comparables == 8 and m.valores_excluidos_tarifas == 0


def test_tarifa_plana_necesita_minimo_de_secciones(tmp_path, cat):
    m = _evaluar_tarifas(tmp_path, cat, d1={"industrias": (8, 8), "comercio": (8, 8)})["total"]
    assert m.valores_comparables == 4 and m.valores_excluidos_tarifas == 0


def test_minimo_igual_maximo_con_valores_distintos_no_se_excluye(tmp_path, cat):
    colapsada = {"industrias": (5, 5), "comercio": (7, 7), "servicios": (6, 6),
                 "financieras": (10, 10)}
    m = _evaluar_tarifas(tmp_path, cat, d1=colapsada)["total"]
    assert m.valores_comparables == 8 and m.valores_excluidos_tarifas == 0


def test_tarifa_tipo_chinavita_con_ceros_no_se_excluye(tmp_path, cat):
    # 5 por mil en las categorías con tarifa y 0 en las demás: matriz correcta, no plana
    chinavita = {"industrias": (5, 5), "comercio": (5, 5), "servicios": (0, 0),
                 "financieras": (0, 0)}
    m = _evaluar_tarifas(tmp_path, cat, d1=chinavita)["total"]
    assert m.valores_excluidos_tarifas == 0 and m.valores_comparables == 8


def test_tarifa_toda_en_cero_no_se_excluye(tmp_path, cat):
    m = _evaluar_tarifas(tmp_path, cat, d1={s: (0, 0) for s in SECCIONES})["total"]
    assert m.valores_excluidos_tarifas == 0


def test_exclusion_es_por_documento_y_el_cero_cuenta_como_valor(tmp_path, cat):
    plana = {s: (8, 8) for s in SECCIONES}
    # d2 no es plana (valores distintos); d3 mezcla 5 y 0, tampoco es plana
    variada = {"industrias": (5, 7), "comercio": (5, 5)}
    ceros = {"industrias": (5, 5), "comercio": (5, 5), "servicios": (0, 0), "financieras": (0, 0)}
    m = _evaluar_tarifas(tmp_path, cat, d1=plana, d2=variada, d3=ceros)["total"]
    assert m.valores_excluidos_tarifas == 8 and m.valores_comparables == 4 + 8


def test_exclusion_no_toca_otros_bloques_ni_el_resto_del_documento(tmp_path, cat):
    oro, ext = _tarifas("d1", {s: (8, 8) for s in SECCIONES})
    oro.append(ref(B1, B1 + ".pres", "si", sha="d1"))
    ext.append(fila(B1, B1 + ".pres", "si", sha="d1", rol="presencia"))
    m = evaluar(ext_csv(tmp_path / "e.csv", ext), oro_csv(tmp_path / "o.csv", oro), None)["total"]
    assert m.valores_comparables == 1 and m.valores_ok == 1 and m.valores_excluidos_tarifas == 8


def test_informe_muestra_exclusiones_de_tarifas(tmp_path, cat):
    oro, ext = _tarifas("d1", {s: (8, 8) for s in SECCIONES})
    r = {"prueba_completa": evaluar(ext_csv(tmp_path / "e.csv", ext),
                                    oro_csv(tmp_path / "o.csv", oro), None)}
    a = escribir(r, {}, [], tmp_path / "a.md").read_bytes()
    assert a == escribir(r, {}, [], tmp_path / "b.md").read_bytes()
    t = a.decode("utf-8")
    assert "excluidas de la métrica" in t and "`prueba_completa`: 8" in t


def test_evaluar_prefiere_la_corrida_propia_del_grupo(tmp_path, cat, monkeypatch):
    oro_dir = tmp_path / "oro"
    oro_dir.mkdir()
    oro_csv(oro_dir / "set_de_oro.csv", [ref(B1, B1 + ".pres", "si")])
    exdir = tmp_path / "extraccion"
    exdir.mkdir()
    # la corrida propia acierta (si) y la del grupo "todos" falla (no) para el mismo documento
    ext_csv(exdir / "extracciones_prueba_completa.csv",
            [fila(B1, B1 + ".pres", "si", rol="presencia")])
    ext_csv(exdir / "extracciones_todos_completa.csv",
            [fila(B1, B1 + ".pres", "no", rol="presencia", grupo="todos")])
    monkeypatch.setattr(config, "ORO", oro_dir)
    monkeypatch.setattr(config, "EXTRACCION", exdir)
    monkeypatch.setattr(config, "CORPUS", tmp_path / "sin_corpus")  # sin corpus.csv: sin sección de rojos
    monkeypatch.setattr(config, "INFORMES", tmp_path / "informes")
    capturado = {}
    real = __import__("motor.informe_extraccion", fromlist=["escribir"]).escribir

    def espia(resultados, *a, **k):
        capturado.update(resultados)
        return real(resultados, *a, **k)

    monkeypatch.setattr("motor.informe_extraccion.escribir", espia)
    assert main(["evaluar"]) == 0
    m = capturado["prueba_completa"]["total"]
    assert m.valores_comparables == 1 and m.valores_ok == 1


# --- referencia que contradice su propia cita ---
BC = "elementos_del_tributo.sujeto_pasivos"
HC = "Elementos del tributo"


@pytest.fixture
def cat_si_no(tmp_path, monkeypatch):
    campos = [Campo(key=f"{BC}.{k}", nombre=n, columna="K", tipo="si_no", criterio="c")
              for k, n in (("uniones_temporales", "Uniones Temporales"), ("nacion", "Nación"),
                           ("otra", "¿Otra?"), ("persona", "Persona"))]
    c = Catalogo(version="t", fuente="t", bloques=[Bloque(
        key=BC, nombre="Sujetos", hoja=HC, columnas={"art": "G"}, presencia_key=BC + ".pres",
        criterio_presencia="x", campos=campos)])
    catalogo.guardar_yaml(c, tmp_path / "v.yaml")
    monkeypatch.setattr(config, "CATALOGO", tmp_path / "v.yaml")
    return c


def _oro_cita(campo, valor, cita, veredicto="confiable"):
    r = ref(BC, f"{BC}.{campo}", valor, hoja=HC, veredicto=veredicto)
    r["cita"] = cita
    return r


def test_referencia_no_que_contradice_su_cita_se_excluye(tmp_path, cat_si_no):
    cita = "a través de consorcios, uniones temporales y patrimonios; la Nación y otra más"
    oro = oro_csv(tmp_path / "o.csv", [
        _oro_cita("uniones_temporales", "no", cita),   # nombre literal de 2 palabras: se excluye
        _oro_cita("nacion", "no", cita),               # una sola palabra: no se mira
        _oro_cita("otra", "no", cita),                 # campo genérico: no se mira
        _oro_cita("persona", "no", "las personas naturales")])  # nombre no está literal
    ext = ext_csv(tmp_path / "e.csv", [fila(BC, f"{BC}.{k}", "si", hoja=HC)
                                       for k in ("uniones_temporales", "nacion", "otra", "persona")])
    m = evaluar(ext, oro, None, cat_si_no)["total"]
    assert m.valores_excluidos_cita_contradice == 1
    assert m.valores_comparables == 3 and m.valores_ok == 0


def test_exclusion_por_cita_solo_con_referencia_no_y_confiable(tmp_path, cat_si_no):
    cita = "consorcios y uniones temporales"
    oro = oro_csv(tmp_path / "o.csv", [_oro_cita("uniones_temporales", "si", cita)])
    ext = ext_csv(tmp_path / "e.csv", [fila(BC, f"{BC}.uniones_temporales", "si", hoja=HC)])
    m = evaluar(ext, oro, None, cat_si_no)["total"]
    assert m.valores_excluidos_cita_contradice == 0 and m.valores_ok == 1
    oro = oro_csv(tmp_path / "o2.csv", [_oro_cita("uniones_temporales", "no", cita, "revisar")])
    m = evaluar(ext, oro, None, cat_si_no)["total"]
    assert m.valores_excluidos_cita_contradice == 0 and m.revisar_comparables == 1


def test_nombre_literal_exige_palabra_completa(tmp_path, cat_si_no):
    oro = oro_csv(tmp_path / "o.csv", [_oro_cita("uniones_temporales", "no", "desuniones temporalesx")])
    ext = ext_csv(tmp_path / "e.csv", [fila(BC, f"{BC}.uniones_temporales", "si", hoja=HC)])
    assert evaluar(ext, oro, None, cat_si_no)["total"].valores_excluidos_cita_contradice == 0


@pytest.mark.parametrize("cita,excluye", [
    ("los consorcios y las uniones temporales no son sujeto pasivo del impuesto", False),
    ("no serán sujetos pasivos los consorcios y uniones temporales", False),
    ("no tendrán la calidad de sujeto pasivo las uniones temporales", False),
    ("salvo las uniones temporales, todos son sujetos pasivos", False),
    ("excepto los consorcios y las uniones temporales", False),
    # una aparición negada basta, aunque otra no lo esté
    ("las uniones temporales no son sujeto pasivo; los miembros de uniones temporales deducen", False),
    # la negación está lejos del nombre (más de 8 palabras): no cuenta
    ("no es sujeto pasivo la persona natural que ejerza actividades gravadas en el municipio "
     "de Chima pero también son sujetos pasivos las uniones temporales", True),
    ("a través de consorcios, uniones temporales y patrimonios autónomos", True),
])
def test_exclusion_por_cita_respeta_la_negacion(tmp_path, cat_si_no, cita, excluye):
    oro = oro_csv(tmp_path / "o.csv", [_oro_cita("uniones_temporales", "no", cita)])
    ext = ext_csv(tmp_path / "e.csv", [fila(BC, f"{BC}.uniones_temporales", "si", hoja=HC)])
    m = evaluar(ext, oro, None, cat_si_no)["total"]
    assert m.valores_excluidos_cita_contradice == int(excluye)
    assert m.valores_comparables == int(not excluye)


def test_informe_muestra_exclusion_por_cita_contradictoria(tmp_path, cat_si_no):
    oro = oro_csv(tmp_path / "o.csv", [_oro_cita("uniones_temporales", "no", "uniones temporales")])
    ext = ext_csv(tmp_path / "e.csv", [fila(BC, f"{BC}.uniones_temporales", "si", hoja=HC)])
    r = {"prueba_completa": evaluar(ext, oro, None, cat_si_no)}
    t = escribir(r, {}, [], tmp_path / "a.md").read_text(encoding="utf-8")
    assert "contradice su propia cita" in t and "`prueba_completa`: 1" in t


# --- texto libre normalizado ---
@pytest.mark.parametrize("ref_v,mot_v,ok", [
    ("No aplique", "no_aplica", True),
    ("1UVT", "Impuesto mínimo de tres (3,0) UVT, una (1) UVT en el sector rural", False),
    ("Presupuesto", "no_aplica", False),
    ("Presupuesto", "", False),
    ("proyectos energéticos", "las profesiones liberales", False),
])
def test_texto_libre_normalizado(tmp_path, cat, ref_v, mot_v, ok):
    oro = oro_csv(tmp_path / "oro.csv", [ref(B1, B1 + ".nota", ref_v)])
    ext = ext_csv(tmp_path / "ext.csv", [fila(B1, B1 + ".nota", mot_v)])
    m = evaluar(ext, oro, None)["total"]
    assert (m.texto_libre_comparables, m.texto_libre_ok) == (1, int(ok))


@pytest.mark.parametrize("a,b,ok", [
    ("30 %", "40 %", False), ("15%", "10%", False), ("20 %", "25 %", False),
    ("1 uvt", "3 uvt", False), ("3", "30", False), ("100 uvt", "10 uvt", False),
    ("2 SMMLV", "3 SMMLV", False), ("3 x mil", "5 x mil", False),
    ("Impuesto del 30 % sobre los ingresos", "Impuesto del 40 % sobre los ingresos", False),
    ("1UVT", "una (1) UVT", True), ("No aplique", "no_aplica", True),
    ("30 %", "treinta por ciento", True), ("3 x 1000", "tres por mil", True),
    ("1UVT", "Impuesto mínimo de tres (3,0) UVT, una (1) UVT en el sector rural", False),
])
def test_texto_libre_compara_las_cifras_aparte(a, b, ok):
    from motor.evaluacion import _texto_libre_igual
    assert _texto_libre_igual(a, b) is ok


@pytest.mark.parametrize("ref_v,mot_v,encontrado,comparable,ok", [
    ("No aplique", "no_aplica", True, True, True),     # el motor dijo "no aplica" explícito
    ("no_aplica", "", True, False, False),             # vacío dentro de un bloque: sin respuesta
    ("no_aplica", "", False, False, False),            # bloque rojo: sin respuesta
    ("no_aplica", "Presupuesto", True, True, False),   # el motor inventó un valor
    ("Presupuesto", "no_aplica", True, True, False),
    ("Presupuesto", "", False, True, False),           # referencia real y bloque rojo: error
])
def test_texto_libre_no_aplica_sin_respuesta_no_es_acierto(tmp_path, cat, ref_v, mot_v,
                                                           encontrado, comparable, ok):
    oro = oro_csv(tmp_path / "oro.csv", [ref(B1, B1 + ".nota", ref_v)])
    estado = "ENCONTRADO" if encontrado else "NO_ENCONTRADO"
    ext = ext_csv(tmp_path / "ext.csv", [fila(B1, B1 + ".nota", mot_v, estado=estado)])
    m = evaluar(ext, oro, None)["total"]
    assert (m.texto_libre_comparables, m.texto_libre_ok) == (int(comparable), int(ok))


def _res_por_color(tmp_path, cat):
    """B1 verde (pres ok + tasa mal), B2 amarillo (pres ok), B3 rojo (pres mal),
    B4 sin extracción (ref `no`, motor NO_ENCONTRADO)."""
    oro = oro_csv(tmp_path / "oro.csv", [
        ref(B1, B1 + ".pres", "si"), ref(B1, B1 + ".tasa", "4.5"),
        ref(B2, B2 + ".pres", "si"), ref(B3, B3 + ".pres", "si"), ref(B4, B4 + ".pres", "no")])
    ext = ext_csv(tmp_path / "ext.csv", [
        fila(B1, B1 + ".pres", "si", rol="presencia"), fila(B1, B1 + ".tasa", "9"),
        fila(B2, B2 + ".pres", "si", semaforo="amarillo", rol="presencia"),
        fila(B3, B3 + ".pres", "no", semaforo="rojo", rol="presencia"),
        fila(B4, B4 + ".pres", "", estado="NO_ENCONTRADO", semaforo="rojo", pagina="", pe="",
             rol="presencia")])
    return evaluar(ext, oro, None)


def test_precision_por_color_separa_valores_y_bloques(tmp_path, cat):
    filas = {(c, h): m for c, h, m in precision_por_color(_res_por_color(tmp_path, cat))}
    v = filas[("verde", None)]
    assert (v.bloques, v.bloques_con_valor, v.bloques_todo_ok) == (1, 1, 0)
    assert (v.valores_ok, v.valores_comparables) == (1, 2)
    a = filas[("amarillo", None)]
    assert (a.bloques_con_valor, a.bloques_todo_ok, a.valores_ok) == (1, 1, 1)
    r = filas[("rojo", None)]
    assert (r.bloques_con_valor, r.bloques_todo_ok, r.valores_ok, r.valores_comparables) == (1, 0, 0, 1)
    s = filas[(SIN_EXTRACCION, None)]
    assert (s.bloques, s.bloques_con_valor, s.bloques_todo_ok) == (1, 1, 1)
    assert filas[("verde", H)].valores_comparables == 2


def test_precision_por_color_concilia_con_el_total(tmp_path, cat):
    res = _res_por_color(tmp_path, cat)
    por_color = [m for c, h, m in precision_por_color(res) if h is None]
    assert sum(m.valores_ok for m in por_color) == res["total"].valores_ok
    assert sum(m.valores_comparables for m in por_color) == res["total"].valores_comparables
    assert sum(m.bloques for m in por_color) == 4  # los 4 bloques del fixture


def test_informe_incluye_precision_por_color(tmp_path, cat):
    destino = escribir({"prueba_completa": _res_por_color(tmp_path, cat)}, {}, [],
                       tmp_path / "i.md")
    texto = destino.read_text(encoding="utf-8")
    assert "Precisión por color del semáforo" in texto
    assert "| verde |" in texto and "sin extracción" in texto
