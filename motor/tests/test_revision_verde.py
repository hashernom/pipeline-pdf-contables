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
