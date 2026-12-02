import csv

import pytest

from motor import revision_ciega, revision_verde
from motor.catalogo import Bloque, Campo, Catalogo

PRE = "elementos_del_tributo.sujeto_pasivos"
CAT = Catalogo(version="1", fuente="t", bloques=[Bloque(
    key=PRE, nombre="Sujeto pasivo", hoja="Elementos del tributo",
    columnas={"art": "A", "pag": "B", "cita": "C"}, presencia_key=f"{PRE}.presencia_ausencia",
    criterio_presencia="si define sujetos",
    campos=[Campo(key=f"{PRE}.persona_natural", nombre="Persona natural", columna="X",
                  tipo="si_no", criterio="si nombra personas naturales")])])


def _valores(path, n=6):
    cols = ["sha256", "grupo", "hoja", "bloque_key", "campo_key", "valor", "cita_valor",
            "pagina_valor_encontrada", "semaforo_valor"]
    filas = [{"sha256": f"s{i}", "grupo": "nuevos", "hoja": "Elementos del tributo",
              "bloque_key": PRE, "campo_key": f"{PRE}.persona_natural", "valor": "si",
              "cita_valor": f"cita secreta {i}", "pagina_valor_encontrada": str(i),
              "semaforo_valor": "verde" if i % 2 == 0 else "amarillo"} for i in range(n)]
    filas.append(dict(filas[0], grupo="ajuste", sha256="aj"))
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows(filas)


def _leer(p):
    with open(p, newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def test_armar_lista_ciega_sin_valor_ni_cita(tmp_path):
    _valores(tmp_path / "v.csv")
    lista, clave = tmp_path / "revision_nuevos_verdes.csv", tmp_path / "clave.csv"
    n = revision_verde.armar(tmp_path / "v.csv", "nuevos", 2, CAT, lista, clave, semilla=1)
    assert n == 2
    filas = _leer(lista)
    texto = lista.read_text(encoding="utf-8-sig")
    assert "cita secreta" not in texto and "valor_modelo" not in texto
    assert all(f["sha256"] in ("s0", "s2", "s4") for f in filas)  # solo verdes del grupo
    assert filas[0]["criterio"] == "si nombra personas naturales"
    assert set(_leer(clave)[0]) >= {"valor_modelo", "cita"}
    # reproducible con la misma semilla
    revision_verde.armar(tmp_path / "v.csv", "nuevos", 2, CAT, tmp_path / "l2.csv",
                         tmp_path / "c2.csv", semilla=1)
    assert _leer(tmp_path / "c2.csv") == _leer(clave)


def test_medir_precision_wilson_regla_de_3_y_errores(tmp_path):
    clave = tmp_path / "clave.csv"
    with open(clave, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=revision_verde.COLUMNAS_CLAVE)
        w.writeheader()
        for i, v in enumerate(["si", "no", "si", "7"]):
            w.writerow({"item_id": f"N00{i}", "sha256": "s", "campo": "c", "tipo":
                        "numero" if v == "7" else "si_no", "valor_modelo": v, "cita": "x",
                        "pagina": "1", "hoja": "h", "bloque": "b"})
    dec = tmp_path / "dec.csv"
    with open(dec, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=["item_id", "valor_correcto", "decision"])
        w.writeheader()
        w.writerows([{"item_id": "N000", "valor_correcto": "si", "decision": "valor"},
                     {"item_id": "N001", "valor_correcto": "si", "decision": "valor"},
                     {"item_id": "N002", "valor_correcto": "", "decision": "duda"}])
    m = revision_verde.medir([dec], clave)
    assert (m.aciertos, m.n, m.dudas) == (1, 2, 1)
    assert m.pendientes == ["N003"] and [e["item_id"] for e in m.errores] == ["N001"]
    assert m.regla_de_3 is None
    assert "Errores" in revision_verde.informe(m)


def test_wilson_y_regla_de_3():
    lo, hi = revision_verde.wilson(150, 150)
    assert hi == 1.0 and 0.97 < lo < 0.98
    m = revision_verde.Medicion(n=150, aciertos=150)
    assert m.regla_de_3 == pytest.approx(0.98)


def test_contexto_del_revisor_funciona_sin_oro():
    item = {"item_id": "N001", "doc": "d", "hoja": "Elementos del tributo", "bloque": PRE,
            "campo": f"{PRE}.persona_natural", "tipo": "si_no", "criterio": "crit"}
    txt = revision_ciega.contexto(item, CAT, {1: "texto del folio"}, [1])
    assert "Oro original" not in txt and "texto del folio" in txt


def test_buscar_item_de_la_lista_de_nuevos(tmp_path):
    _valores(tmp_path / "v.csv")
    revision_verde.armar(tmp_path / "v.csv", "nuevos", 2, CAT,
                         revision_verde.ruta_lista("nuevos", tmp_path), tmp_path / "c.csv")
    assert revision_ciega.buscar_item("N001", tmp_path, "nuevos")["campo"].endswith(
        "persona_natural")


# ---- muestra del delta: solo lo que pasó a verde con la regla nueva, por estrato ----

def _escribir_valores(path, filas):
    cols = ["sha256", "grupo", "hoja", "bloque_key", "campo_key", "valor", "cita_valor",
            "pagina_valor_encontrada", "semaforo_valor", "motivo_valor"]
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(filas)


def _fila(sha, color, motivo="", valor="si", grupo="nuevos2"):
    return {"sha256": sha, "grupo": grupo, "hoja": "Elementos del tributo", "bloque_key": PRE,
            "campo_key": f"{PRE}.persona_natural", "valor": valor, "cita_valor": "c",
            "pagina_valor_encontrada": "1", "semaforo_valor": color, "motivo_valor": motivo}


def _base_y_nuevo(tmp_path):
    base = ([_fila(f"cita{i}", "amarillo", "cita_no_verificada") for i in range(10)]
            + [_fila(f"conc{i}", "amarillo", "concepto_en_documento:3", "no") for i in range(3)]
            + [_fila("igual", "verde"), _fila("cambia", "verde", valor="si"),
               _fila("sigue", "amarillo", "tarifa_sin_recalculo"),
               _fila("otro_grupo", "amarillo", "cita_no_verificada", grupo="ajuste")])
    nuevo = ([_fila(f"cita{i}", "verde") for i in range(10)]
             + [_fila(f"conc{i}", "verde", valor="no") for i in range(3)]
             + [_fila("igual", "verde"), _fila("cambia", "verde", valor="no"),
                _fila("sigue", "amarillo", "tarifa_sin_recalculo"),
                _fila("otro_grupo", "verde", grupo="ajuste")])
    _escribir_valores(tmp_path / "base.csv", base)
    _escribir_valores(tmp_path / "nuevo.csv", nuevo)


def test_delta_toma_solo_lo_que_paso_a_verde_o_cambio_de_valor(tmp_path):
    _base_y_nuevo(tmp_path)
    d = revision_verde.delta(tmp_path / "base.csv", tmp_path / "nuevo.csv", "nuevos2")
    por_sha = {f["sha256"]: f["estrato"] for f in d}
    assert "igual" not in por_sha and "sigue" not in por_sha and "otro_grupo" not in por_sha
    assert por_sha["cita0"] == "cita_no_verificada"
    assert por_sha["conc0"] == "concepto_en_documento"  # sin el detalle tras ":"
    assert por_sha["cambia"] == "valor_cambiado"
    assert len(d) == 14


def test_armar_delta_estratificado_y_ciego(tmp_path):
    _base_y_nuevo(tmp_path)
    lista, clave = tmp_path / "lista.csv", tmp_path / "clave.csv"
    n = revision_verde.armar_delta(tmp_path / "base.csv", tmp_path / "nuevo.csv", "nuevos2", 4,
                                   CAT, lista, clave, semilla=3)
    filas_clave = _leer(clave)
    estratos = [f["estrato"] for f in filas_clave]
    # hasta 4 por estrato: los estratos chicos entran enteros
    assert estratos.count("cita_no_verificada") == 4
    assert estratos.count("concepto_en_documento") == 3
    assert estratos.count("valor_cambiado") == 1
    assert n == 8
    texto = lista.read_text(encoding="utf-8-sig")
    # la lista no delata el estrato (el motivo de la base sugiere el valor) ni el valor
    assert "estrato" not in texto and "concepto_en_documento" not in texto
    assert "valor_modelo" not in texto
    assert all(f["item_id"].startswith("D") for f in _leer(lista))
    # el orden de la lista no agrupa por estrato: mismo resultado con la misma semilla
    revision_verde.armar_delta(tmp_path / "base.csv", tmp_path / "nuevo.csv", "nuevos2", 4,
                               CAT, tmp_path / "l2.csv", tmp_path / "c2.csv", semilla=3)
    assert _leer(tmp_path / "c2.csv") == filas_clave


# ---- medición con dos revisores independientes ----

def _clave_y_decisiones(tmp_path, items, rev_a, rev_b):
    clave = tmp_path / "clave.csv"
    with open(clave, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=revision_verde.COLUMNAS_CLAVE)
        w.writeheader()
        for item, (valor, estrato) in items.items():
            w.writerow({"item_id": item, "sha256": "s", "campo": "c", "tipo": "si_no",
                        "valor_modelo": valor, "cita": "x", "pagina": "1", "hoja": "h",
                        "bloque": "b", "estrato": estrato})
    rutas = []
    for nombre, dec in (("a", rev_a), ("b", rev_b)):
        p = tmp_path / f"dec_{nombre}.csv"
        with open(p, "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, fieldnames=["item_id", "valor_correcto", "decision"])
            w.writeheader()
            for item, v in dec.items():
                w.writerow({"item_id": item, "valor_correcto": "" if v == "duda" else v,
                            "decision": "duda" if v == "duda" else "valor"})
        rutas.append(p)
    return clave, rutas


def test_medir_doble_solo_cuenta_lo_que_confirman_los_dos(tmp_path):
    items = {"D001": ("si", "e1"), "D002": ("si", "e1"), "D003": ("no", "e2"),
             "D004": ("si", "e2"), "D005": ("si", "e2"), "D006": ("no", "e2")}
    a = {"D001": "si", "D002": "no", "D003": "no", "D004": "si", "D005": "duda"}
    b = {"D001": "si", "D002": "no", "D003": "si", "D004": "si", "D005": "duda"}
    clave, (ra, rb) = _clave_y_decisiones(tmp_path, items, a, b)
    m = revision_verde.medir_doble([ra], [rb], clave)
    # D001 y D004: consenso correcto; D002: consenso contra el modelo (error)
    assert (m.aciertos, m.n) == (2, 3)
    assert [e["item_id"] for e in m.errores] == ["D002"]
    assert [d["item_id"] for d in m.desacuerdos] == ["D003"]  # se adjudica aparte
    assert m.dudas == 1 and m.pendientes == ["D006"]
    assert m.acuerdo == (3, 4)  # D001, D002, D004 iguales; D003 distinto (sin contar dudas)
    assert m.por_estrato["e1"] == [1, 2] and m.por_estrato["e2"] == [1, 1]
    txt = revision_verde.informe(m)
    assert "Desacuerdos" in txt and "D003" in txt and "incompleta" in txt


def test_adjudicacion_resuelve_los_desacuerdos(tmp_path):
    items = {"D001": ("si", "e1"), "D002": ("no", "e1")}
    clave, (ra, rb) = _clave_y_decisiones(tmp_path, items, {"D001": "si", "D002": "no"},
                                          {"D001": "si", "D002": "si"})
    adj = tmp_path / "adj.csv"
    with open(adj, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=["item_id", "valor_correcto", "decision"])
        w.writeheader()
        w.writerow({"item_id": "D002", "valor_correcto": "si", "decision": "valor"})
    m = revision_verde.medir_doble([ra], [rb], clave, adjudicacion=[adj])
    assert not m.desacuerdos and (m.aciertos, m.n) == (1, 2)
    assert [e["item_id"] for e in m.errores] == ["D002"]
    assert "incompleta" not in revision_verde.informe(m)


def test_cli_medir_con_dos_revisores(tmp_path, monkeypatch, capsys):
    from motor import cli, config
    monkeypatch.setattr(config, "EXTRACCION", tmp_path)
    items = {"D001": ("si", "e1"), "D002": ("no", "e1")}
    _, (ra, rb) = _clave_y_decisiones(tmp_path, items, {"D001": "si", "D002": "no"},
                                      {"D001": "si", "D002": "si"})
    (tmp_path / "clave.csv").rename(revision_verde.ruta_clave("nuevos2", delta=True))
    assert cli.main(["revision-verdes-medir", "--grupo", "nuevos2", "--delta",
                     "--a", str(ra), "--b", str(rb)]) == 0
    out = capsys.readouterr().out
    assert "Desacuerdos sin adjudicar: 1" in out and "Acuerdo entre revisores: 50.0 %" in out
    assert cli.main(["revision-verdes-medir", "--grupo", "nuevos2", "--a", str(ra)]) == 2
