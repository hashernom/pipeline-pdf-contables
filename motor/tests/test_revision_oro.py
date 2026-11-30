from motor.revision_oro import armar_lista


def _r(i, campo, ok, bloque="b1", hoja="h"):
    return {"sha256": f"s{i}", "hoja": hoja, "bloque": bloque, "campo": campo, "ok": ok}


def test_lista_simetrica_y_determinista():
    reg = ([_r(i, "b1.a", False) for i in range(3)] + [_r(i + 10, "b1.a", True) for i in range(10)]
           + [_r(1, "b2.c", False, "b2")] + [_r(i + 20, "b2.d", True, "b2") for i in range(5)])
    a, b = armar_lista(reg, 7), armar_lista(reg, 7)
    assert a == b
    des = [x for x in a if x["tipo_item"] == "desacuerdo"]
    acu = [x for x in a if x["tipo_item"] == "acuerdo"]
    assert len(des) == len(acu) == 4
    assert sum(x["campo"] == "b1.a" for x in acu) == 3        # mismo campo
    assert sum(x["campo"] == "b2.d" for x in acu) == 1        # sin acuerdos de b1.c: mismo bloque
    assert len({(x["sha256"], x["campo"]) for x in acu}) == 4  # sin repetir
    assert armar_lista(reg, 8) != a


# ---- acierto corregido ajustado (sesgo por acuerdos no revisados) ----
import pytest

from motor.revision_oro import (Ajuste, ajustar, claves_revisadas, intervalo_wilson,
                                tasa_acuerdo)


def _fila(sha, hoja, campo, tipo, decision):
    return {"sha256": sha, "hoja": hoja, "campo": campo, "tipo_item": tipo, "decision": decision}


def test_tasa_acuerdo_cuenta_solo_acuerdos_corregidos():
    filas = [_fila("a", "h", "c1", "acuerdo", "corregido"), _fila("a", "h", "c2", "acuerdo", "duda"),
             _fila("a", "h", "c3", "acuerdo", "sin_cambio"),
             _fila("a", "h", "c4", "acuerdo", "corregido"),
             _fila("a", "h", "c5", "desacuerdo", "corregido")]
    assert tasa_acuerdo(filas) == (2, 4)
    assert claves_revisadas(filas) == {("a", "h", f"c{i}") for i in range(1, 6)}


def test_wilson():
    lo, hi = intervalo_wilson(15, 414)
    assert 0.021 < lo < 0.024 and 0.058 < hi < 0.062
    assert intervalo_wilson(0, 0) == (0.0, 0.0)
    assert intervalo_wilson(0, 50)[0] == 0.0


def _reg(sha, campo, ok, hoja="h", color="verde"):
    return {"sha256": sha, "hoja": hoja, "bloque": "b", "campo": campo, "ok": ok, "color": color}


def test_ajustar_resta_error_esperado_de_acuerdos_no_revisados():
    # 10 valores: 2 revisados (1 acierto corregido, 1 fallo corregido), 8 no revisados, todos aciertos
    reg = [_reg("s", f"c{i}", True) for i in range(1, 9)] + [_reg("s", "r1", True),
                                                             _reg("s", "r2", False)]
    revisadas = {("s", "h", "r1"), ("s", "h", "r2")}
    aj = ajustar(reg, revisadas, 1, 10)  # p = 0.1
    t = aj["total"]
    assert isinstance(t, Ajuste)
    assert (t.ok, t.n, t.no_revisados) == (9, 10, 8)
    assert t.acierto == pytest.approx(0.9)
    assert t.ajustado == pytest.approx((9 - 0.1 * 8) / 10)
    assert t.lo < t.ajustado < t.hi
    assert t.hi < t.acierto  # incluso la cota alta de p resta algo; la baja resta menos pero > 0


def test_ajustar_por_hoja_y_color():
    reg = [_reg("s", "a", True, "h1", "verde"), _reg("s", "b", True, "h2", "rojo"),
           _reg("s", "c", True, "h2", "verde")]
    aj = ajustar(reg, set(), 5, 100)
    assert set(aj) == {"total", "hoja:h1", "hoja:h2", "color:verde", "color:rojo"}
    assert aj["hoja:h2"].n == 2 and aj["color:verde"].n == 2
    assert aj["hoja:h1"].ajustado == pytest.approx(1 - 0.05)


def test_ajustar_none_si_hay_desacuerdos_sin_revisar():
    reg = [_reg("s", "a", True), _reg("s", "b", False)]
    assert ajustar(reg, {("s", "h", "a")}, 1, 10) is None  # el fallo "b" no se revisó
    assert ajustar(reg, set(), 0, 0) is None               # sin muestra de acuerdos


def test_informe_muestra_el_acierto_ajustado(tmp_path):
    from motor.evaluacion import Metricas
    from motor.informe_extraccion import escribir

    reg = [_reg("s", f"c{i}", True) for i in range(1, 9)] + [_reg("s", "r1", False)]
    aj = ajustar(reg, {("s", "h", "r1")}, 2, 20)
    m = {"total": Metricas(valores_ok=8, valores_comparables=9)}
    destino = escribir({"ajuste_completa": m}, {}, [], tmp_path / "i.md",
                       corregidos={"ajuste_completa": m},
                       ajustados={"ajuste_completa": (aj, 2, 20)})
    texto = destino.read_text(encoding="utf-8")
    assert "### Acierto corregido ajustado" in texto
    assert "2 de 20 acuerdos" in texto and "| Total |" in texto
