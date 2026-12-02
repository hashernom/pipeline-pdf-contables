import csv

from motor import diagnostico
from motor.catalogo import Bloque, Campo, Catalogo

PRE = "elementos_del_tributo.sujeto_pasivos"
TAR = "tarifas.actividades"
CAT = Catalogo(version="1", fuente="t", bloques=[
    Bloque(key=PRE, nombre="Sujeto pasivo", hoja="Elementos del tributo",
           columnas={}, presencia_key=f"{PRE}.presencia_ausencia", criterio_presencia="x",
           campos=[Campo(key=f"{PRE}.persona_natural", nombre="PN", columna="X", tipo="si_no",
                         criterio="x"),
                   Campo(key=f"{PRE}.monto", nombre="Monto", columna="Y", tipo="numero",
                         criterio="x"),
                   Campo(key=f"{PRE}.cuales", nombre="Cuáles", columna="Z",
                         tipo="texto_libre", criterio="x")]),
    Bloque(key=TAR, nombre="Tarifas", hoja="Tarifas", columnas={}, presencia_key=None,
           criterio_presencia="", campos=[Campo(key=f"{TAR}.comercio_min", nombre="Min",
                                                columna="T", tipo="numero", criterio="x")])])


def _f(sha, campo, color, motivo="", grupo="nuevos", hoja="Elementos del tributo"):
    return {"sha256": sha, "grupo": grupo, "hoja": hoja, "bloque_key": campo.rsplit(".", 1)[0],
            "campo_key": campo, "semaforo_valor": color, "motivo_valor": motivo}


def _csv(path, filas):
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)


def test_clase_de_campo():
    assert diagnostico.clase(f"{PRE}.presencia_ausencia", "Elementos del tributo", CAT) == "presencia"
    assert diagnostico.clase(f"{PRE}.persona_natural", "Elementos del tributo", CAT) == "si_no"
    assert diagnostico.clase(f"{PRE}.monto", "Elementos del tributo", CAT) == "numero"
    assert diagnostico.clase(f"{PRE}.cuales", "Elementos del tributo", CAT) == "texto_libre"
    assert diagnostico.clase(f"{TAR}.comercio_min", "Tarifas", CAT) == "tarifa"


def test_resumen_cuenta_cobertura_motivos_y_verdes_numericos(tmp_path):
    filas = [
        _f("a", f"{PRE}.persona_natural", "verde"),
        _f("a", f"{PRE}.monto", "verde"),
        _f("b", f"{PRE}.monto", "verde"),
        _f("a", f"{PRE}.cuales", "amarillo", "texto_libre"),
        _f("a", f"{TAR}.comercio_min", "amarillo", "tarifa_sin_recalculo", hoja="Tarifas"),
        _f("b", f"{PRE}.persona_natural", "amarillo",
           "concepto_en_documento:4;cita_no_verificada"),
        _f("c", f"{PRE}.persona_natural", "amarillo", "concepto_en_documento:9"),
        _f("c", f"{PRE}.monto", "sin_extraccion"),
        _f("z", f"{PRE}.monto", "verde", grupo="ajuste"),
    ]
    _csv(tmp_path / "v.csv", filas)
    d = diagnostico.resumir(tmp_path / "v.csv", "nuevos", CAT)
    assert d.total == 8 and d.colores["verde"] == 3
    assert d.cobertura() == 3 / 8
    assert d.por_clase["numero"]["verde"] == 2 and d.por_clase["tarifa"]["amarillo"] == 1
    assert d.por_hoja["Tarifas"]["amarillo"] == 1
    # motivo único: solo filas con un motivo; cualquiera: todas las que lo traen
    assert d.motivo_unico == {"texto_libre": 1, "tarifa_sin_recalculo": 1,
                              "concepto_en_documento": 1}
    assert d.motivo_cualquiera["concepto_en_documento"] == 2
    assert d.motivo_cualquiera["cita_no_verificada"] == 1
    assert d.verdes_numericos == {f"{PRE}.monto": 2}
    md = diagnostico.informe({"nuevos": d})
    assert "nuevos" in md and "concepto_en_documento" in md and "37.5 %" in md


def test_correctos_por_motivo_unico_con_oro(tmp_path):
    filas = [_f("a", f"{PRE}.persona_natural", "amarillo", "concepto_en_documento:1"),
             _f("b", f"{PRE}.persona_natural", "amarillo", "concepto_en_documento:2"),
             _f("c", f"{PRE}.persona_natural", "amarillo", "concepto_en_documento:2")]
    _csv(tmp_path / "v.csv", filas)
    ok = {("a", f"{PRE}.persona_natural"): True, ("b", f"{PRE}.persona_natural"): False}
    d = diagnostico.resumir(tmp_path / "v.csv", "nuevos", CAT, ok)
    assert d.motivo_unico_ok == {"concepto_en_documento": [1, 2]}  # c no tiene oro
    assert "50.0 % (1/2)" in diagnostico.informe({"ajuste": d})


def test_cli_diagnostico_escribe_el_informe(tmp_path, monkeypatch):
    from motor import cli, config
    _csv(tmp_path / "valores_nuevos_completa.csv",
         [_f("a", f"{PRE}.persona_natural", "verde")])
    monkeypatch.setattr(config, "EXTRACCION", tmp_path)
    import motor.catalogo as catalogo
    monkeypatch.setattr(catalogo, "cargar_yaml", lambda p: CAT)
    salida = tmp_path / "diag.md"
    assert cli.main(["diagnostico", "--grupos", "nuevos", "--salida", str(salida)]) == 0
    assert "## nuevos" in salida.read_text(encoding="utf-8")
    assert cli.main(["diagnostico", "--grupos", "nuevos3", "--salida", str(salida)]) == 2
