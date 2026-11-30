import csv

import pytest

from motor import catalogo, config
from motor.catalogo import Bloque, Campo, Catalogo
from motor.corrida import COLUMNAS_EXTRACCION
from motor.oro_correcciones import COLUMNAS, CorreccionInvalida, cargar
from motor.revision_ciega import (COLUMNAS_CIEGO, COLUMNAS_LOG, armar, buscar_item, contexto,
                                  fusionar, ruta_hoja, slug_hoja)

H = "Elementos del tributo"
B = "elementos_del_tributo.sujeto_pasivos"
COLS_ORO = ["dane", "municipio", "sha256", "hoja", "bloque_key", "campo_key", "valor",
            "veredicto", "pag", "pagina_encontrada", "cita", "check_cita"]
SECRETO = "CITA_SECRETA_DEL_MODELO"
TEXTO = ("ARTICULO 5. SUJETOS PASIVOS. Son sujetos pasivos las personas naturales, las "
         "personas juridicas, las sociedades de hecho, los consorcios y las uniones temporales "
         "que realicen el hecho generador del impuesto de industria y comercio.")
EVIDENCIA = "los consorcios y las uniones temporales que realicen el hecho generador"
REGLAS = {"R01", "R02"}


def _csv(path, columnas, filas):
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=columnas, restval="")
        w.writeheader()
        w.writerows(filas)
    return path


def _leer(path):
    with open(path, newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def paginas_de(sha):
    return {1: TEXTO, 2: "otra pagina"}


@pytest.fixture
def cat(tmp_path, monkeypatch):
    campos = [Campo(key=f"{B}.c{i}", nombre=f"Campo {i}", columna="K", tipo="si_no",
                    criterio=f"criterio {i}") for i in range(8)]
    c = Catalogo(version="t", fuente="t", bloques=[
        Bloque(key=B, nombre="Sujetos pasivos", hoja=H, columnas={"art": "G"},
               presencia_key=B + ".pres", criterio_presencia="x", campos=campos,
               palabras_clave=["sujetos", "pasivos"])])
    catalogo.guardar_yaml(c, tmp_path / "v.yaml")
    monkeypatch.setattr(config, "CATALOGO", tmp_path / "v.yaml")
    return c


@pytest.fixture
def datos(tmp_path, cat):
    """4 documentos x 8 campos; el oro dice `no` y el modelo `si` en 6 de 32 valores."""
    oro, ext = [], []
    for d in range(4):
        sha = f"sha{d}"
        for i in range(8):
            campo = f"{B}.c{i}"
            oro.append({"dane": "05001", "municipio": f"Muni{d}", "sha256": sha, "hoja": H,
                        "bloque_key": B, "campo_key": campo, "valor": "no",
                        "veredicto": "confiable", "pag": "1", "pagina_encontrada": "1",
                        "cita": f"cita oro {d}{i}"})
            ext.append({"sha256": sha, "grupo": "prueba", "hoja": H, "bloque_key": B,
                        "campo_key": campo, "rol": "campo", "estado": "ENCONTRADO",
                        "pagina": "1", "pagina_encontrada": "1", "cita": SECRETO,
                        "valor": "si" if (d, i) in {(0, 0), (1, 1), (2, 2), (3, 3), (0, 4), (1, 5)}
                        else "no", "semaforo": "verde", "check_cita": "pasa",
                        "detalle_cita": ""})
    return (_csv(tmp_path / "oro.csv", COLS_ORO, oro),
            _csv(tmp_path / "ext.csv", COLUMNAS_EXTRACCION, ext))


def _armar(tmp_path, cat, datos):
    oro, ext = datos
    out = tmp_path / "out"
    cuentas = armar(ext, oro, "prueba", cat, out, tmp_path / "priv" / "clave.csv",
                    docs={f"sha{d}": f"Doc {d}" for d in range(4)}, semilla=3)
    return cuentas, out


def test_armar_no_filtra_nada_del_modelo(tmp_path, cat, datos):
    cuentas, out = _armar(tmp_path, cat, datos)
    assert cuentas == {H: 12}  # 6 desacuerdos + 6 acuerdos pareados
    archivo = ruta_hoja(out, H)
    assert archivo.name == "revision_prueba_elementos_del_tributo.csv"
    filas = _leer(archivo)
    assert list(filas[0]) == COLUMNAS_CIEGO
    texto = archivo.read_text(encoding="utf-8-sig").lower()
    for prohibido in (SECRETO.lower(), "semaforo", "verde", "acuerdo", "desacuerdo", "tipo_item"):
        assert prohibido not in texto
    f = filas[0]
    assert f["doc"].startswith("Doc ") and f["criterio"].startswith("criterio ")
    assert f["oro_original"] == "no" and f["oro_cita"].startswith("cita oro")
    assert all(not f[c] for c in ("decision", "oro_corregido", "regla", "pagina", "evidencia",
                                  "revisor_nota"))
    # la clave privada sí trae la etiqueta, mezclada y sin fugas en el orden de los ids
    clave = _leer(tmp_path / "priv" / "clave.csv")
    assert {c["item_id"] for c in clave} == {f["item_id"] for f in filas}
    assert sorted(c["tipo_item"] for c in clave) == ["acuerdo"] * 6 + ["desacuerdo"] * 6
    assert [c["tipo_item"] for c in clave] != sorted(c["tipo_item"] for c in clave)


def test_armar_es_determinista(tmp_path, cat, datos):
    _, out = _armar(tmp_path, cat, datos)
    antes = ruta_hoja(out, H).read_bytes()
    _armar(tmp_path, cat, datos)
    assert ruta_hoja(out, H).read_bytes() == antes


def test_slug():
    assert slug_hoja("Actividades No Sujetas") == "actividades_no_sujetas"
    assert slug_hoja("Elementos del tributo") == "elementos_del_tributo"


def _llenar(out, **por_id):
    """Llena decision y campos extra de cada item_id; el resto queda sin_cambio."""
    path = ruta_hoja(out, H)
    filas = _leer(path)
    for f in filas:
        f.update({"decision": "sin_cambio", **por_id.get(f["item_id"], {})})
    _csv(path, COLUMNAS_CIEGO, filas)
    return path, filas


def _fusion(tmp_path, out, **kw):
    corr = tmp_path / "corr.csv"
    log = tmp_path / "log.csv"
    args = dict(archivos=[ruta_hoja(out, H)], clave_path=tmp_path / "priv" / "clave.csv",
                set_csv=tmp_path / "oro.csv", correcciones_path=corr, log_path=log,
                reglas=REGLAS, paginas_de=paginas_de)
    args.update(kw)
    return fusionar(**args), corr, log


def test_fusion_agrega_correcciones_y_log_con_etiqueta(tmp_path, cat, datos):
    _, out = _armar(tmp_path, cat, datos)
    ids = [f["item_id"] for f in _leer(ruta_hoja(out, H))]
    tipo = {c["item_id"]: c["tipo_item"] for c in _leer(tmp_path / "priv" / "clave.csv")}
    _llenar(out, **{ids[0]: {"decision": "corregir", "oro_corregido": "si", "regla": "R01",
                             "pagina": "1", "evidencia": EVIDENCIA, "revisor_nota": "ok"},
                    ids[1]: {"decision": "duda", "revisor_nota": "ambiguo"},
                    ids[2]: {"decision": "corregir", "oro_corregido": "no", "regla": "R02"}})
    # ids[2] ya vale `no`: corregir a lo mismo es inválido
    with pytest.raises(CorreccionInvalida, match="igual al original"):
        _fusion(tmp_path, out)
    assert not (tmp_path / "corr.csv").exists() and not (tmp_path / "log.csv").exists()
    _llenar(out, **{ids[0]: {"decision": "corregir", "oro_corregido": "si", "regla": "R01",
                             "pagina": "1", "evidencia": EVIDENCIA, "revisor_nota": "ok"},
                    ids[1]: {"decision": "duda", "revisor_nota": "ambiguo"}})
    (n_corr, n_log), corr, log = _fusion(tmp_path, out)
    assert (n_corr, n_log) == (1, 12)
    c = cargar(corr, REGLAS)
    assert len(c) == 1 and c[0].oro_corregido == "si" and c[0].regla == "R01"
    assert list(_leer(corr)[0]) == COLUMNAS
    filas = {r["id"]: r for r in _leer(log)}
    assert list(_leer(log)[0]) == COLUMNAS_LOG
    assert filas[ids[0]]["decision"] == "corregido" and filas[ids[0]]["tipo_item"] == tipo[ids[0]]
    assert filas[ids[1]]["decision"] == "duda" and filas[ids[1]]["nota"] == "ambiguo"
    assert filas[ids[0]]["doc"].startswith("Doc ")
    # una segunda fusión de los mismos ítems no duplica nada
    with pytest.raises(CorreccionInvalida, match="ya está en el registro"):
        _fusion(tmp_path, out)


@pytest.mark.parametrize("extra,patron", [
    ({"decision": ""}, "decisión"),
    ({"decision": "corregir", "oro_corregido": "si", "regla": "R99", "pagina": "1",
      "evidencia": EVIDENCIA}, "regla"),
    ({"decision": "corregir", "oro_corregido": "si", "regla": "R01", "pagina": "1"},
     "sin evidencia solo se corrige"),
    ({"decision": "corregir", "oro_corregido": "si", "regla": "R01", "pagina": "1",
      "evidencia": "texto que no esta en el acuerdo de ninguna manera posible"},
     "no aparece en el folio"),
    ({"decision": "sin_cambio", "oro_original": "si"}, "oro_original no coincide"),
])
def test_fusion_rechaza(tmp_path, cat, datos, extra, patron):
    _, out = _armar(tmp_path, cat, datos)
    primero = _leer(ruta_hoja(out, H))[0]["item_id"]
    _llenar(out, **{primero: extra})
    with pytest.raises(CorreccionInvalida, match=patron):
        _fusion(tmp_path, out)
    assert not (tmp_path / "corr.csv").exists()


def test_corregir_a_no_sin_evidencia_vale(tmp_path, cat, datos):
    # un oro `si` corregido a `no`: concepto ausente, sin evidencia
    oro, ext = datos
    filas = _leer(oro)
    for f in filas:
        f["valor"] = "si"
    _csv(oro, COLS_ORO, filas)
    _, out = _armar(tmp_path, cat, datos)
    primero = _leer(ruta_hoja(out, H))[0]["item_id"]
    _llenar(out, **{primero: {"decision": "corregir", "oro_corregido": "no", "regla": "R02"}})
    (n, _), corr, _ = _fusion(tmp_path, out)
    assert n == 1 and cargar(corr, REGLAS)[0].oro_corregido == "no"


def test_fusion_no_duplica_celdas_del_overlay(tmp_path, cat, datos):
    _, out = _armar(tmp_path, cat, datos)
    item = _leer(ruta_hoja(out, H))[0]
    _csv(tmp_path / "corr.csv", COLUMNAS, [{
        "sha256": item["sha256"], "bloque": item["bloque"], "campo": item["campo"],
        "oro_original": "no", "oro_corregido": "si", "regla": "R01", "pagina": "1",
        "evidencia": EVIDENCIA, "revisor_nota": "previa"}])
    _llenar(out, **{item["item_id"]: {"decision": "corregir", "oro_corregido": "si",
                                      "regla": "R01", "pagina": "1", "evidencia": EVIDENCIA}})
    with pytest.raises(CorreccionInvalida, match="ya tiene una corrección"):
        _fusion(tmp_path, out)


def test_herramienta_del_revisor_no_muestra_al_modelo(tmp_path, cat, datos):
    _, out = _armar(tmp_path, cat, datos)
    item = buscar_item("P0001", out)
    texto = contexto(item, cat, paginas_de(item["sha256"]))
    assert "folio 1" in texto and "consorcios" in texto  # las palabras clave ubican la página
    for esperado in ("criterio", "Oro original: no", "Sujetos pasivos"):
        assert esperado in texto
    for prohibido in (SECRETO, "semáforo", "acuerdo de", "modelo"):
        assert prohibido not in texto
    assert "folio 2" in contexto(item, cat, paginas_de("x"), folios=[2])
    with pytest.raises(KeyError):
        buscar_item("P9999", out)
