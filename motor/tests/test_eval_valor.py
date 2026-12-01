import csv

from motor import eval_valor
from motor.catalogo import Catalogo


def test_evaluar_valores_usa_el_color_de_cada_valor(tmp_path, monkeypatch):
    ruta = tmp_path / "valores.csv"
    filas = [
        {"sha256": "s", "grupo": "ajuste", "campo_key": "a", "semaforo_valor": "verde",
         "motivo_valor": "", "cita_valor": "cita a", "fuente_cita": "propia",
         "pagina_valor_encontrada": "3"},
        {"sha256": "s", "grupo": "ajuste", "campo_key": "b", "semaforo_valor": "verde",
         "motivo_valor": "", "cita_valor": "cita b", "fuente_cita": "bloque",
         "pagina_valor_encontrada": "4"},
        {"sha256": "s", "grupo": "ajuste", "campo_key": "c", "semaforo_valor": "amarillo",
         "motivo_valor": "concepto_en_documento:2;sin_soporte", "cita_valor": "",
         "fuente_cita": "bloque", "pagina_valor_encontrada": ""},
    ]
    with open(ruta, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)

    def falso(_csv, _oro, _grupo, _cat, _corr, _pag, registro):
        registro += [
            {"sha256": "s", "hoja": "H", "campo": "a", "tipo": "si_no", "oro": "si",
             "modelo": "si", "ok": True},
            {"sha256": "s", "hoja": "H", "campo": "b", "tipo": "si_no", "oro": "no",
             "modelo": "si", "ok": False},
            {"sha256": "s", "hoja": "H", "campo": "c", "tipo": "si_no", "oro": "si",
             "modelo": "no", "ok": False},
            {"sha256": "s", "hoja": "H", "campo": "d", "tipo": "numero", "oro": "5",
             "modelo": "", "ok": False},
        ]
        return {}

    monkeypatch.setattr(eval_valor.evaluacion, "evaluar", falso)
    res = eval_valor.evaluar_valores(ruta, tmp_path / "oro.csv", "ajuste",
                                     Catalogo(version="1", fuente="t", bloques=[]))
    verde = res.por_color[("verde", None)]
    assert (verde.ok, verde.n) == (1, 2)
    assert res.por_color[("sin_extraccion", "H")].n == 1  # sin fila en el CSV
    assert res.cobertura() == 0.5 and res.cobertura("H") == 0.5
    assert [e["campo"] for e in res.verdes_errados] == ["b"]
    assert res.verdes_errados[0]["cita"] == "cita b"
    assert set(res.motivos_amarillo) == {"concepto_en_documento", "sin_soporte"}
    assert res.por_clase[("verde", "si")].n == 2
    assert "| Total |" in eval_valor.resumen_texto(res)
    eval_valor.escribir_verdes_errados(res, tmp_path / "e.csv")
    assert (tmp_path / "e.csv").read_text(encoding="utf-8-sig").count("\n") == 2
