from motor import muestras


def _fila(sha, dane, anio, tipo="Acuerdo", mod="False", digital="10", corrupto="0"):
    return {"sha256": sha, "dane": dane, "anio": anio, "tipo_doc": tipo, "es_modificacion": mod,
            "digital": digital, "texto_corrupto": corrupto}


FILAS = [
    _fila("oro1", "100", "2020"),
    _fila("a_viejo", "200", "2015"), _fila("a_nuevo", "200", "2022"),
    _fila("a_mod", "200", "2022", mod="True"),
    _fila("b", "300", "2019"), _fila("c", "400", "2018", tipo="Decreto"),
    _fila("d", "500", "2021", digital="0"), _fila("e", "600", "2021", corrupto="3"),
    _fila("f", "100", "2023"),  # municipio del set de oro
    _fila("g", "700", "2017"),
]


def test_toma_el_acuerdo_vigente_y_excluye_el_oro():
    sel = muestras.seleccionar_nuevos(FILAS, {"oro1"}, n=10)
    assert "oro1" not in sel and "a_nuevo" in sel
    assert not {"a_viejo", "a_mod", "c", "d", "e"} & set(sel)
    assert set(sel) == {"a_nuevo", "b", "f", "g"}


def test_prioriza_municipios_fuera_del_oro_y_es_reproducible():
    sel = muestras.seleccionar_nuevos(FILAS, {"oro1"}, n=3, semilla=7)
    assert "f" not in sel and len(sel) == 3
    assert sel == muestras.seleccionar_nuevos(FILAS, {"oro1"}, n=3, semilla=7)


def test_salta_documentos_que_no_tratan_el_ica():
    sel = muestras.seleccionar_nuevos(FILAS, {"oro1"}, n=10, menciona_ica=lambda s: s != "b")
    assert "b" not in sel


def test_nuevos_se_elige_una_vez_y_queda_fijo(tmp_path, monkeypatch):
    from motor import corrida
    llamadas = []

    def sel(filas, excluir, **kw):
        llamadas.append(excluir)
        return ["x2", "x1"]

    monkeypatch.setattr(corrida.muestras, "seleccionar_nuevos", sel)
    monkeypatch.setattr(corrida, "_leer", lambda p: [{"sha256": "oro"}])
    monkeypatch.setattr(corrida, "particion", lambda: {"aj": "ajuste"})
    ruta = tmp_path / "nuevos.csv"
    assert corrida.nuevos(ruta) == ["x2", "x1"]
    assert corrida.nuevos(ruta) == ["x1", "x2"]  # leído del archivo
    assert len(llamadas) == 1 and llamadas[0] == {"oro", "aj"}


def test_documentos_objetivo_de_nuevos(monkeypatch):
    from motor import corrida
    monkeypatch.setattr(corrida, "nuevos", lambda: ["n1", "n2"])
    assert corrida.documentos_objetivo("nuevos", {"a": "ajuste"}) == ["n1", "n2"]


def test_menciona_ica_cuenta_el_nombre_del_impuesto(monkeypatch):
    from motor import corrida
    monkeypatch.setattr(corrida.corpus, "paginas_con_texto", lambda sha: {
        1: "Impuesto de Industria y Comercio. " * 3, 2: None})
    assert corrida.menciona_ica("x")
    monkeypatch.setattr(corrida.corpus, "paginas_con_texto", lambda sha: {
        1: "Impuesto predial; industria y comercio una vez"})
    assert not corrida.menciona_ica("x")


def test_regex_de_titulo_de_exclusion():
    from motor.verde_verificado import _TITULO_EXCLUSION
    assert _TITULO_EXCLUSION.search("actividades no sujetas")
    assert not _TITULO_EXCLUSION.search("sujetos pasivos")
