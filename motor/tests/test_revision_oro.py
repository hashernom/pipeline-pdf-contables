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
